"""JBJJF の【公式結果】の記事にあるトーナメント表（Google スプレッドシート）から、柔術の試合を自動で取り込む（2026-12-09・66回目）。
年明けから Claude が手で入れなくなるので、GitHub Actions（jbjjf.yml）で毎週動かす。

やること：
  1. https://www.jbjjf.com/category/news/result/ の1ページ目の【公式結果】の記事のうち、data/auto/jbjjf/done.tsv に無いものを読む。
  2. 記事の「【公式結果】大会名 記事の日付 大会の日付 会場 …」から大会の日付・会場を取る。2日に分かれた大会（「2026年11月7-8日」）は、
     リンクの文字が「11.7トーナメント表」「11.8トーナメント表」のように日ごとに表が1つずつあるときだけ、両日の試合を初日の大会に入れる
     （2日目の試合番号には 10000 を足す）。それ以外の2日の大会と、1日の大会で表が2つ以上ある記事も、表ごとに試合番号に 10000 ずつ足して全部の表を初日の大会に入れる
     （同じ区分・同じ2人の試合は1つだけ。記事の優勝者が表の選手に1人もいない表は別の大会の表なので入れない。作業G 2026-12-15。年明けからは手で入れないため）。
  3. スプレッドシートの pubhtml からタブ（「１マット」など）の gid を読み、各タブの CSV を jbjjf_bracket.parse・usable・teams で読む。
  4. 決勝の勝者は、記事の表彰台の「区分 優 勝 名前 (所属)」と照らし、合わない・見つからない決勝は入れない（推測しない）。
  5. data/auto/jbjjf/events.tsv・bouts.tsv・gyms.tsv・mats.tsv に書き、done.tsv に記事の住所を書く。
  6. 入賞者（表彰台）も、記事の本文を fetchers/jbjjf_podium.py の parse で読み、data/auto/jbjjf/podium.tsv（data/podium.tsv と同じ列）に書く
     （podium_done.tsv に記事の住所。2026-12-14 作業D。BJJ MATCH LOG の毎週の取り込みを待たずに、大会の翌日には入賞者が出る）。
     2日に分かれた大会も初日の日付で入れる。トーナメント表が入らない記事（表が2つ以上など）でも入賞者は入れる。
build.py は、同じ日・同じ名前の JBJJF の大会が data/core にあれば（Claude が手で入れたもの）こちらを使わない。
大会の日付が FROM（環境変数 JBJJF_AUTO_FROM、ふだんは 2026-12-10）より前の記事は、手で入れてあるので読まない。
使い方: python3 fetchers/jbjjf_auto.py
"""
import csv
import datetime
import os
import re
import sys
import tempfile
import unicodedata
import html as H

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from common import fetch   # noqa: E402
import jbjjf_bracket as jb   # noqa: E402
import jbjjf_podium as jp   # noqa: E402

ROOT = os.path.dirname(here)
OUT = os.path.join(ROOT, 'data', 'auto', 'jbjjf')
LIST = 'https://www.jbjjf.com/category/news/result/'
FROM = os.environ.get('JBJJF_AUTO_FROM', '2026-12-10')
COLS = {
    'events.tsv': ['event_id', 'promotion', 'date', 'name', 'venue', 'sources'],
    'bouts.tsv': ['event_id', 'match_no', 'fighter1_id', 'fighter1', 'fighter2_id', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'note', 'rule'],
    'gyms.tsv': ['event_id', 'match_no', 'name', 'gym', 'source'],
    'mats.tsv': ['date', 'fighter1', 'fighter2', 'division', 'label'],
    'done.tsv': ['url', 'status'],
    'readings.tsv': ['name_ja', 'reading', 'source_url'],   # 表の「漢字 ローマ字」
    'podium.tsv': ['promotion', 'date', 'event_name_ja', 'division', 'place', 'name_ja', 'name_en', 'team', 'source_url', 'venue', 'entrants'],
    'podium_done.tsv': ['url', 'status'],
}


def text(h):
    h = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', h, flags=re.S)
    return re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', h))).strip()


def posts(h):
    """結果一覧のページから【公式結果】の記事の住所と題名を取る。"""
    out = []
    for u, t in re.findall(r'<a[^>]+href="(https://www\.jbjjf\.com/20\d\d/\d\d/\d+/)"[^>]*>(.*?)</a>', h, re.S):
        t = text(t)
        if t.startswith('【公式結果】') and u not in [x[0] for x in out]:
            out.append((u, t[len('【公式結果】'):].strip()))
    return out


def post_info(h):
    """記事から大会名・日付・会場・スプレッドシートの番号・優勝者（区分→名前）を取る。2日の大会は date を空にする。"""
    s = text(h)
    m = re.search(r'【公式結果】\s*(.+?)\s+\d{4}年\d{1,2}月\d{1,2}日\s+(\d{4})年(\d{1,2})月(\d{1,2})(?:\s*[-－～〜・,、]\s*(\d{1,2}))?日\S*\s+(.+?)\s+\1', s)
    if not m:
        return None
    name, y, mo, d, d2, venue = m.group(1), m.group(2), int(m.group(3)), int(m.group(4)), m.group(5), m.group(6).strip()
    date = '' if d2 else f'{y}-{mo:02d}-{d:02d}'
    sheets = sorted(set(re.findall(r'docs\.google\.com/spreadsheets/d/(?:e/)?([\w-]{20,})/pub', h)))
    # 2日の大会：リンクの文字が「11.7トーナメント表」「11.8トーナメント表」のように、日ごとに表が1つずつあるときだけ、日ごとの表を覚えておく
    days = []
    if d2:
        for sid, lab in re.findall(r'<a[^>]+href="[^"]*docs\.google\.com/spreadsheets/d/(?:e/)?([\w-]{20,})/pub[^"]*"[^>]*>(.*?)</a>', h, re.S):
            dm = re.match(r'\s*(\d{1,2})[./](\d{1,2})\s*トーナメント表', re.sub(r'<[^>]+>', '', lab))
            if dm and int(dm.group(1)) == mo and (sid, int(dm.group(2))) not in days:
                days.append((sid, int(dm.group(2))))
        if not (len(days) == len(sheets) == int(d2) - d + 1 and sorted(x[1] for x in days) == list(range(d, int(d2) + 1))):
            days = []
    champ = {}
    for div, nm in re.findall(r'(\S+?(?:級|クラス|オープン))\s*優\s*勝\s*(\S+?)\s*[（(]', s):
        champ.setdefault(norm(div), norm(nm))
    return {'name': name, 'date': date, 'day1': f'{y}-{mo:02d}-{d:02d}', 'days': sorted(days, key=lambda x: x[1]), 'venue': venue, 'sheets': sheets, 'champ': champ}


def norm(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s or ''))


def dd(sid):
    """スプレッドシートの住所の番号の部分。「ウェブに公開」した表は d/e/2PACX-…、ふつうの番号のまま公開した表（2024年の第16回全日本キッズ など）は d/<番号>。"""
    return 'e/' + sid if sid.startswith('2PACX') else sid


def tabs(h):
    """pubhtml のページから（タブの名前, gid）を取る。"""
    out = []
    for nm, gid in re.findall(r'items\.push\(\{name:\s*"((?:[^"\\]|\\.)*)".{0,400}?gid[=:]\s*"?(\d+)', h, re.S):
        nm = nm.encode().decode('unicode_escape').encode('latin-1', 'ignore').decode('utf-8', 'ignore') if '\\u' in nm or '\\x' in nm else nm
        if (nm, gid) not in out:
            out.append((nm, gid))
    return out


def read(name):
    p = os.path.join(OUT, name)
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp, delimiter='\t'))


def add(name, rows):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name)
    new = not os.path.exists(p)
    with open(p, 'a', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, fieldnames=COLS[name], delimiter='\t', lineterminator='\n', extrasaction='ignore')
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: str(r.get(k) or '') for k in COLS[name]})


def one(url, info):
    """1つの記事の大会を取り込む。戻り値は done.tsv に書く状態。"""
    if not info:
        return 'skip:記事の形が読めない'
    if (info['date'] or info['day1']) < FROM:
        return 'skip:手で入れる期間'
    if not info['sheets']:
        return 'skip:トーナメント表が無い'
    # 2日の大会は、両日の試合を1つの大会（初日の日付）に入れる（手で入れてきた大会と同じ。2日目の試合番号には 10000 を足す）。
    # 日ごとの表が分からない2日の大会や、1日で表が2つ以上の大会も、表ごとに試合番号に 10000 ずつ足して全部の表を読む
    # （年明けからは手で入れないため。同じ区分・同じ2人の試合が2つの表にあれば1つだけ。作業G 2026-12-15）
    if info['days']:
        plan = [(sid, k) for k, (sid, _d) in enumerate(info['days'])]
    else:
        plan = [(sid, k) for k, sid in enumerate(info['sheets'])]
    date = info['date'] or info['day1']
    eid = 'jb' + re.search(r'/(\d+)/$', url).group(1)
    bouts, gyms, mats, pubs = [], [], [], []
    used = set()
    champs = {norm(v) for v in info['champ'].values()}
    for sid, dayk in plan:
        pub = f'https://docs.google.com/spreadsheets/d/{dd(sid)}/pubhtml'
        ts = tabs(fetch(pub) or '')
        if not ts:
            if len(plan) == 1:
                return 'skip:タブが読めない'
            continue
        n0, g0, m0 = len(bouts), len(gyms), len(mats)
        bouts, gyms, mats = sheet(info, eid, date, sid, pub, ts, dayk, used, bouts, gyms, mats)
        if len(plan) > 1 and len(champs) >= 3 and not champs & {norm(b[k]) for b in bouts[n0:] for k in ('fighter1', 'fighter2')}:
            print(url, '表の選手に記事の優勝者がいないので入れない', pub)   # 別の大会の表
            del bouts[n0:], gyms[g0:], mats[m0:]
            continue
        pubs.append(pub)
    seen = set()
    keep = []
    for b in bouts:
        k = (b['weight'], b['fighter1'], b['fighter2'])
        if k not in seen:
            seen.add(k)
            keep.append(b)
    if len(keep) != len(bouts):
        ok = {(b['event_id'], b['match_no']) for b in keep}
        bouts = keep
        gyms = [g for g in gyms if (g['event_id'], g['match_no']) in ok]
    if not bouts:
        return 'skip:使える試合なし'
    # 記事からつながる表が別の大会の表のことがある（修斗杯柔術選手権2023 大阪の表は第2回横浜柔術オープンの表だった）。
    # 優勝者が3人以上書かれているのに、表の選手に優勝者が1人もいなければ入れない（作業G 2026-12-15）
    champs = {norm(v) for v in info['champ'].values()}
    if len(champs) >= 3 and not champs & {norm(b[k]) for b in bouts for k in ('fighter1', 'fighter2')}:
        return 'skip:表の選手に記事の優勝者がいない（別の大会の表）'
    add('events.tsv', [{'event_id': eid, 'promotion': 'jbjjf', 'date': date, 'name': info['name'], 'venue': info['venue'], 'sources': ' '.join([url] + pubs)}])
    add('bouts.tsv', bouts)
    add('gyms.tsv', gyms)
    add('mats.tsv', mats)
    print(f'取り込んだ: {date} {info["name"]} {len(bouts)}試合', flush=True)
    return f'ok:{len(bouts)}'


def romaji(raw):
    """トーナメント表の「関原翔 Sho Sekihara」から（漢字の名前, 読み〔小文字のローマ字〕）を取る。入賞していない選手も全員いる（作業2 2026-12-17）。
    data/auto/jbjjf/readings.tsv に書き、fetchers/en_links.py がローマ字の選手を日本語の名前につなぐのに使う"""
    out = []
    J = 'ぁ-んァ-ヶ一-鿿々ー﨑𠮷'
    for row in csv.reader(raw.splitlines()):
        for c in row:
            m = re.fullmatch(rf"([{J}][{J}・ ]*[{J}]) ([A-Za-z][A-Za-z'\-.]*(?: [A-Za-z'\-.]+)+)", re.sub(r'^(?:※|＊|\*|キャンセル|欠場|失格|棄権|\s)+', '', unicodedata.normalize('NFKC', c)).strip())
            if m:
                x = (re.sub(r'\s', '', m[1]), m[2].lower())
                if len(x[0]) >= 3 and x not in out:
                    out.append(x)
    return out


def sheet(info, eid, date, sid, pub, ts, dayk, used, bouts, gyms, mats):
    """1つのスプレッドシートの全タブを読み、試合・所属・マットを足す。"""
    for tname, gid in ts:
        raw = fetch(f'https://docs.google.com/spreadsheets/d/{dd(sid)}/pub?gid={gid}&single=true&output=csv')
        if not raw:
            continue
        have = {(r['name_ja'], r['reading']) for r in read('readings.tsv')}
        add('readings.tsv', [{'name_ja': n, 'reading': r, 'source_url': f'{pub}?gid={gid}&single=true'} for n, r in romaji(raw) if (n, r) not in have])
        with tempfile.NamedTemporaryFile('w', suffix='.csv', delete=False, encoding='utf-8') as fp:
            fp.write(raw)
            path = fp.name
        try:
            bb = jb.usable(jb.parse(path))
            tm = jb.teams(path)
        finally:
            os.unlink(path)
        mat = re.search(r'(\d+)\s*マット', unicodedata.normalize('NFKC', tname))
        for b in bb:
            if b['round'] == '決勝':   # 決勝の勝者は記事の表彰台と照らす
                w = b['f1'] if b['winner'] == '1' else b['f2']
                # 記事から優勝が読めない区分だけ、表の見出しの「優勝」と照らす（記事の読み方は空白のあるローマ字の名前を途中で切るので、外国の選手の決勝が抜けていた。作業G 2026-12-16）
                if norm(w) != (info['champ'].get(norm(b['division'])) or norm(b.get('champ'))):
                    continue
            div = b['division'] + (f"（{b['weight']}）" if b['weight'] else '')
            mno = int(b['match_no']) + 10000 * dayk
            if mno in used:   # 試合番号がマットどうしで重なるときは、マットの番号×1000 を足して分ける
                mno += 1000 * (int(mat.group(1)) if mat else len(used))
            if mno in used:
                continue
            used.add(mno)
            bouts.append({'event_id': eid, 'match_no': mno, 'fighter1': b['f1'], 'fighter2': b['f2'], 'winner': b['winner'],
                          'weight': div + '・柔術（JBJJFルール）', 'rule': '柔術'})
            for k in ('f1', 'f2'):
                g = tm.get((b['division'], b[k]))
                if g:
                    gyms.append({'event_id': eid, 'match_no': mno, 'name': b[k], 'gym': g, 'source': f'{pub}?gid={gid}&single=true'})
            if mat:
                mats.append({'date': date, 'fighter1': b['f1'], 'fighter2': b['f2'], 'division': div,
                             'label': f"MAT{mat.group(1)}-{b['match_no']}・{b['round']}"})
    return bouts, gyms, mats


def podium_one(url, h, info):
    """1つの記事の入賞者を data/auto/jbjjf/podium.tsv に書く。戻り値は podium_done.tsv に書く状態。"""
    if not info:
        return 'skip:記事の形が読めない'
    date = info['date'] or info['day1']
    if date < FROM:
        return 'skip:手で入れる期間'
    rows = jp.parse(jp.lines_of_html(h))
    if not rows:
        return 'skip:入賞者が読めない'
    add('podium.tsv', [{'promotion': 'jbjjf', 'date': date, 'event_name_ja': info['name'], 'division': r[0], 'place': r[1],
                        'name_ja': r[2], 'name_en': r[3], 'team': r[4], 'source_url': url, 'venue': info['venue'],
                        'entrants': r[5] if len(r) > 5 else ''} for r in rows])
    print(f'入賞者を取り込んだ: {date} {info["name"]} {len(rows)}件', flush=True)
    return f'ok:{len(rows)}'


def podium_recheck(url, h):
    """読んだあとで記事の入賞者が直されることがある（Kingz Cup WEST 2026 のマスター2白帯オープンの優勝と準優勝、東日本2026 のマスター5黒帯オープンの優勝）。
    大会から21日のあいだは記事を読み直し、入賞者が前に読んだものと違えば、その記事の行を書き直す（作業8 2026-12-30）。"""
    rows = jp.parse(jp.lines_of_html(h)) if h else []
    if not rows:
        return
    allr = read('podium.tsv')
    old = [r for r in allr if r['source_url'] == url]
    if not old:
        return
    key = lambda r: (r['division'], str(r['place']), r['name_ja'], r['name_en'], r['team'])
    new = [dict(old[0], division=r[0], place=r[1], name_ja=r[2], name_en=r[3], team=r[4], entrants=r[5] if len(r) > 5 else '') for r in rows]
    if sorted(map(key, old)) == sorted(map(key, new)):
        return
    p = os.path.join(OUT, 'podium.tsv')
    os.remove(p)
    add('podium.tsv', [r for r in allr if r['source_url'] != url] + new)
    print(f'入賞者を読み直した（記事が直されていた）: {url} {len(old)}→{len(new)}件', flush=True)


def recent(url, days=21):
    """記事の月（住所の /年/月/）の終わりから days 日たっていないか。"""
    m = re.search(r'/(20\d\d)/(\d\d)/\d+/', url)
    if not m:
        return False
    y, mo = int(m.group(1)), int(m.group(2))
    end = datetime.date(y + mo // 12, mo % 12 + 1, 1)
    return datetime.date.today() < end + datetime.timedelta(days=days)


def main_urls(urls):
    """JBJJF_AUTO_URLS に書いた【公式結果】の記事だけを、日付（FROM）を問わずにトーナメント表から読む（入賞者は読まない）。
    手で入れたときに試合が抜けた大会を足すため（作業G 2026-12-15。修斗杯柔術選手権2023 大阪 など）。"""
    global FROM
    FROM = '0000-00-00'
    done = {r['url'] for r in read('done.tsv')}
    for url in urls:
        if url in done:
            print(url, 'すでに読んだ')
            continue
        h = fetch(url) or ''
        try:
            st = one(url, post_info(h))
        except Exception as e:
            print('[JBJJF] 失敗:', url, e)
            continue
        print(url, st, flush=True)
        if st.startswith('ok'):
            add('done.tsv', [{'url': url, 'status': st}])


def main():
    if os.environ.get('JBJJF_AUTO_URLS', '').strip():
        return main_urls(os.environ['JBJJF_AUTO_URLS'].split())
    done = {r['url'] for r in read('done.tsv')}
    pdone = {r['url'] for r in read('podium_done.tsv')}
    h = fetch(LIST)
    if not h:
        print('[JBJJF] 結果一覧が読めなかった')
        return
    ps = posts(h)
    if not ps:
        print('[JBJJF] 結果一覧に【公式結果】の記事が見つからない（ページの形が変わった可能性）')
        return
    for url, _t in ps:
        if url in done and url in pdone:
            if recent(url):
                try:
                    podium_recheck(url, fetch(url) or '')
                except Exception as e:
                    print('[JBJJF] 入賞者の読み直しに失敗:', url, e)
            continue
        h = fetch(url) or ''
        if url not in pdone:
            try:
                pst = podium_one(url, h, post_info(h))
            except Exception as e:
                print('[JBJJF] 入賞者の取り込みに失敗:', url, e)
                pst = ''
            if pst.startswith('ok') or pst.startswith('skip:手で入れる期間'):
                add('podium_done.tsv', [{'url': url, 'status': pst}])
        if url in done:
            continue
        try:
            st = one(url, post_info(h))
        except Exception as e:   # 1つの記事で失敗しても、ほかの記事は続ける（次の回にやり直す）
            print('[JBJJF] 失敗:', url, e)
            continue
        print(url, st, flush=True)
        # 記事が出たあとでトーナメント表のリンクが足されることがあるので、大会から21日は「表が無い」を済みにしない（作業G 2026-12-16）
        if st.startswith('skip:トーナメント表が') and recent(url):
            continue
        if st.startswith('skip:手で入れる期間') or st.startswith('ok') or st.startswith('skip:2日') or st.startswith('skip:トーナメント表が') or st.startswith('skip:表の選手'):
            add('done.tsv', [{'url': url, 'status': st}])


if __name__ == '__main__':
    main()
