"""JBJJF の大会のトーナメント表のうち、参加2人の区分の試合（決勝の1試合だけ）を足す（作業G 2026-12-15）。

jbjjf_auto.py・手で入れた大会は、参加3人以下の区分を表の形が違うので入れていない（2026年11月30日に一部の大会だけ2人・3人の区分を足した）。
キッズの大会など（全日本キッズ柔術選手権 2022〜2026 など）で、2人の区分の試合が数百抜けていたので、【公式結果】の記事を指定して
2人の区分の試合だけを読む。勝者は表の勝ち上がりの印（1/2）と名前が合い、さらに記事の表彰台の優勝の名前と同じときだけ入れる。
「欠場」「棄権」「不戦」「失格」の付いた試合・同じ2人が2回ある区分は入れない。
2026-12-15（作業G）：参加3人の区分も足す（trios。1・2試合目と、その勝者どうしの決勝。どの試合にも勝ち上がりの印と名前があるので表どおり。決勝の勝者が記事の優勝者と同じ区分だけ）。
書くもの：data/auto/jbjjf_small/events.tsv（event_id＝jb＋記事の番号, sources＝記事の住所）・bouts.tsv・gyms.tsv。
build.py は、出典に同じ記事の住所がある大会（手で入れた大会・自動の大会）に試合を足す（同じ区分・同じ2人の試合がすでにあれば足さない）。
2026-12-16（作業G 10回目）：参加4人以上の区分で、今までの取り込みに抜けていた試合も足す（rest）。抜けていたのは、①勝ち上がりの印が空でも、表の見出しの
  「優勝」「準優勝」で勝者が分かる決勝、②空白のあるローマ字の名前の外国の選手が優勝した決勝、③前に読んだあとで表に書き足された区分。
  優勝の照らし合わせは、記事の表彰台か、表の区分の見出しの「優勝」のどちらかと同じならよい。すでにある試合は書かない。
  urls を渡さないとき（毎日の jbjjf.yml の2つ目の手順）は、jbjjf_auto.py が読んだ記事（data/auto/jbjjf/done.tsv）のうち、まだ読んでいないものと、
  大会から21日以内のもの（表があとで書き足されるため）を読む。年明けからも2人・3人の区分が自動で入る。
2027-01-01（作業8）：道着とノーギで表が別の大会（ヒカルド･デラヒーバ杯 2026 など）は、表の題に「ノーギ部門」があれば区分の頭に「ノーギ」を付ける（前は道着の区分に入っていた）。
使い方: JBJJF_SMALL_URLS="https://www.jbjjf.com/2024/08/42129/ ..." python3 fetchers/jbjjf_small.py（GitHub Actions の jbjjf_small.yml）
"""
import collections
import concurrent.futures
import csv
import os
import re
import sys
import tempfile
import unicodedata

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from common import fetch   # noqa: E402
import jbjjf_bracket as jb   # noqa: E402
import jbjjf_auto as ja   # noqa: E402

OUT = os.path.join(os.path.dirname(here), 'data', 'auto', 'jbjjf_small')
COLS = {
    'events.tsv': ['event_id', 'promotion', 'date', 'name', 'venue', 'sources'],
    'bouts.tsv': ['event_id', 'match_no', 'fighter1_id', 'fighter1', 'fighter2_id', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'note', 'rule'],
    'gyms.tsv': ['event_id', 'match_no', 'name', 'gym', 'source'],
}


def read(name):
    p = os.path.join(OUT, name)
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def write(name, rows):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLS[name], delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        for r in rows:
            w.writerow({k: str(r.get(k) or '') for k in COLS[name]})


BAD = re.compile('欠場|棄権|不戦|失格|キャンセル|の勝者|の敗者')   # 「2-44の勝者」は相手がまだ決まっていない欄（作業8 2026-12-30）


def pairs_only(bouts):
    by = collections.defaultdict(list)
    for b in bouts:
        by[b['division']].append(b)
    out = []
    for d, l in by.items():
        if l[0]['n'] != 2 or len(l) != 1:
            continue
        b = l[0]
        if b['winner'] in ('1', '2') and b['f1'] and b['f2'] and b['f1'] != b['f2'] and not BAD.search(b['f1'] + b['f2']):
            b['final'] = True
            out.append(b)
    return out


def trios(bouts):
    """参加3人の区分（2026-12-15 作業G で追加）。JBJJF の3人の区分の表は「A 対 B」「B 対 C」（または「A 対 B」「A 対 C」）の2試合のあと、
    その2試合の勝者どうしの決勝（3試合目）。どの試合にも勝ち上がりの印（1/2）と勝ち上がった名前が書かれているので、表どおりに入れる。
    3試合がそろい、1・2試合目の勝者が決勝の2人と同じで、決勝の2人が別の人の区分だけ。欠場・棄権・不戦・失格の付いた試合は入れない（区分のほかの試合は入れる）。"""
    by = collections.defaultdict(list)
    for b in bouts:
        by[b['division']].append(b)
    out = []
    for d, l in by.items():
        if l[0]['n'] != 3 or len(l) != 3:
            continue
        fin = [b for b in l if b['round'] == '決勝']
        pre = [b for b in l if b['round'] != '決勝']
        if len(fin) != 1 or len(pre) != 2:
            continue
        # 1回戦の1試合が「欠場」「棄権」などのとき（相手は不戦で決勝へ）は、その試合は入れず、のこりの2試合を入れる。1回戦と決勝が同じ2人の再戦になる
        # （e08497 PANCRASE JIU-JITSU CUP 2022 マスター4青帯フェザー級：大石 vs 加藤〔加藤の勝ち〕、吉永 欠場、決勝 加藤 vs 大石〔大石の勝ち・優勝〕。作業8 の受け箱 659。作業5 2026-12-31）
        bad = lambda x: bool(BAD.search(x or ''))
        if bad(fin[0]['f1'] + fin[0]['f2']):
            continue
        if any(bad(b['f1']) == bad(b['f2']) for b in pre if bad(b['f1'] + b['f2'])):
            continue
        if any(b['winner'] not in ('1', '2') or not b['f1'] or not b['f2'] or b['f1'] == b['f2'] for b in l if not bad(b['f1'] + b['f2'])):
            continue
        win = lambda b: (b['f2'] if bad(b['f1']) else b['f1']) if bad(b['f1'] + b['f2']) else b['f1'] if b['winner'] == '1' else b['f2']
        f = fin[0]
        if {win(pre[0]), win(pre[1])} != {f['f1'], f['f2']}:
            continue
        nb = sum(bad(b['f1'] + b['f2']) for b in l)
        # 欠場のある区分は、のこりの名前が決勝の2人だけのとき（再戦・決勝だけ）に限る（表の読み違いで所属の名前「アクシス柔術アカデミー」が選手の欄に入る区分があった。jb44190）
        if len({x for b in l for x in (b['f1'], b['f2']) if not bad(x)}) != (2 if nb else 3):
            continue
        for b in l:
            if not BAD.search(b['f1'] + b['f2']):
                b['final'] = b is f
                out.append(b)
    return out


def trios_nofinal(bouts):
    """参加3人の区分で、表から2試合（A 対 B、B 対 C）だけ読めて決勝が読めなかったもの（作業8 2027-01-01）。
    1試合目の敗者の欄に「3rd Place」と書かれた形（第6回全日本キッズオープン2023 など）では、決勝の下の選手が別の列にあり jbjjf_bracket.parse が決勝を読めない。
    2試合の2人と勝者が表どおりで、1試合目の敗者が2試合目に出ていて、2試合の勝者の2人が表の区分の見出しの「優勝」「準優勝」と同じときだけ、
    決勝（優勝 対 準優勝、勝者は優勝）を足す。決勝の勝者は、このあと one() で記事の表彰台の優勝とも照らす。欠場・棄権・不戦・失格の付いた区分は入れない。"""
    by = collections.defaultdict(list)
    for b in bouts:
        by[b['division']].append(b)
    out = []
    for d, l in by.items():
        if l[0]['n'] != 3 or len(l) != 2:
            continue
        if any(BAD.search((b['f1'] or '') + (b['f2'] or '')) or b['winner'] not in ('1', '2') or not b['f1'] or not b['f2'] or b['f1'] == b['f2'] for b in l):
            continue
        if len({x for b in l for x in (b['f1'], b['f2'])}) != 3:
            continue
        win = lambda b: b['f1'] if b['winner'] == '1' else b['f2']
        lose = lambda b: b['f2'] if b['winner'] == '1' else b['f1']
        order = [(x, y) for x, y in ((l[0], l[1]), (l[1], l[0])) if lose(x) in (y['f1'], y['f2'])]
        if not order:
            continue
        # 1試合目の敗者が2試合目も負けたときは、どちらを1試合目と見ても2試合と決勝の2人は同じ。試合番号の小さい方を1試合目にする
        order.sort(key=lambda t: int(re.sub(r'\D', '', str(t[0]['match_no'])) or 0))
        x, y = order[0]
        ch, se = (l[0].get('champ') or '').strip(), (l[0].get('second') or '').strip()
        if not ch or not se or BAD.search(ch + se) or ch == se or {win(x), win(y)} != {ch, se}:
            continue
        fin = dict(y, match_no=f"{y['match_no']}F", f1=win(x), f2=win(y), winner='1' if win(x) == ch else '2', round='決勝', by='podium')
        x['final'] = y['final'] = False
        fin['final'] = True
        out += [x, y, fin]
    return out


def divk(w):
    return re.sub(r'[（(][^）)]*[）)]|\s', '', re.sub(r'(?i)(?:ノーギ)?[（(]\s*no-?\s*gi\s*[）)]', 'ノーギ', unicodedata.normalize('NFKC', (w or '').split('・')[0])))


def have(url, name, year):
    """今までに入っている試合（区分, 2人）。出典に同じ記事がある大会と、同じ年の同じ名前の JBJJF の大会（2日に分かれた大会）のもの。"""
    out = collections.Counter()   # 同じ2人が同じ区分で2回（3人の区分の1回戦と決勝の再戦）あるものは数で持つ（作業5 2026-12-31）
    for d in ('core', os.path.join('auto', 'jbjjf')):
        ids = set()
        base = os.path.join(os.path.dirname(here), 'data', d)
        with open(os.path.join(base, 'events.tsv'), encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                if url in (r.get('sources') or '').split() or (r.get('promotion') == 'jbjjf' and (r.get('date') or '')[:4] == year and ja.norm(r.get('name')) == ja.norm(name)):
                    ids.add(r['event_id'])
        with open(os.path.join(base, 'bouts.tsv'), encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                if r['event_id'] in ids:
                    out[(divk(r.get('weight')), frozenset((ja.norm(r['fighter1']), ja.norm(r['fighter2']))))] += 1
    return out


def same_name(a, b):
    """同じ名前か。ローマ字の名前は「名 姓」「姓 名」の順の違いも同じとみる。"""
    a, b = ja.norm(a).lower(), ja.norm(b).lower()
    return bool(a) and (a == b or (a.isascii() and b.isascii() and len(a) > 5 and sorted(a) == sorted(b)))


def champs(raw):
    """表の CSV の区分の見出しの下の「優勝」の名前。{区分: 名前}"""
    out, div = {}, ''
    for r in csv.reader(raw.splitlines()):
        if len(r) > 5 and re.fullmatch(r'\d+\s*人', r[5].strip() or 'x') and r[0].strip():
            div = ja.norm(r[0])
        elif div and len(r) > 1 and r[0].strip() == '優勝' and r[1].strip():
            out.setdefault(div, ja.norm(jb.jname(r[1])))
    return out


def rest(bouts):
    """参加4人以上の区分の試合（今までの取り込みに抜けていたものを足すため）。"""
    out = []
    for b in jb.usable(bouts):
        b['final'] = b['round'] == '決勝'
        b['rest'] = True
        out.append(b)
    return out


def one(url):
    h = fetch(url) or ''
    info = ja.post_info(h)
    if not info:
        return None, 'skip:記事の形が読めない'
    sheets = info['sheets'] or [s for s, _d in info['days']]
    if not sheets:
        return None, 'skip:トーナメント表なし'
    eid = 'jb' + re.search(r'/(\d+)/$', url).group(1)
    date = info['date'] or info['day1']
    rows, gy = [], []
    old = have(url, info['name'], date[:4])
    nrest = 0
    seen = set()
    nbad = 0
    # 同じ日の2つの大会が1つのスプレッドシートに入っていることがある（第8回全日本オープンと第13回全日本ノービスオープン 2022 など）。
    # 記事の表彰台にある区分だけを使う（作業G 2026-12-16。ほかの大会の試合が混ざるのを防ぐ）
    divs = {ja.norm(d) for d in re.findall(r'(\S+?(?:級|クラス|オープン))\s*優\s*勝', ja.text(h))}
    prow = ja.jp.parse(ja.jp.lines_of_html(h))
    divs |= {ja.norm(re.sub(r'[（(].*', '', r[0])) for r in prow}
    # 記事の表彰台の優勝（空白のあるローマ字の名前も全部）。表の「優勝」より記事（公式結果）を優先し、違う区分は入れない
    first = collections.defaultdict(set)
    for r in prow:
        if str(r[1]) == '1':
            first[ja.norm(re.sub(r'[（(].*', '', r[0]))] |= {ja.norm(x).lower() for x in (r[2], r[3]) if x}
    for sid in sheets:
        pub = f'https://docs.google.com/spreadsheets/d/{ja.dd(sid)}/pubhtml'
        _ph = fetch(pub) or ''
        ts = ja.tabs(_ph)
        # 道着とノーギで表が別の大会（ヒカルド･デラヒーバ杯 2026 の「［ノーギ部門］」の表など）は、ノーギの表の区分の名前に「ノーギ」が無いので
        # 道着の区分と同じ名前になり、道着の区分に入ってしまっていた。表の題に「ノーギ部門」があれば区分の頭に「ノーギ」を付ける（作業8 2027-01-01）
        nogi = bool(re.search(r'<title>[^<]*ノーギ部門', _ph))
        with concurrent.futures.ThreadPoolExecutor(4) as ex:
            raws = list(ex.map(lambda t: fetch(f'https://docs.google.com/spreadsheets/d/{ja.dd(sid)}/pub?gid={t[1]}&single=true&output=csv'), ts))
        csvs = [(t[0], t[1], raw) for t, raw in zip(ts, raws)]
        # 別の大会の表がつながっていることがある（修斗杯柔術選手権2023 大阪）。記事と表の両方に優勝がある区分の半分以上で、優勝の名前が同じ表だけを使う
        same = both = 0
        for _t, _g, raw in csvs:
            for d, c in champs(raw or '').items():
                if c and info['champ'].get(d):
                    both += 1
                    same += info['champ'][d] == c
        if both and same * 2 < both:
            print(url, f'表の優勝が記事と合わない（{same}/{both}）ので使わない', pub)
            continue
        for tname, gid, raw in csvs:
            if not raw:
                continue
            with tempfile.NamedTemporaryFile('w', suffix='.csv', delete=False, encoding='utf-8') as fp:
                fp.write(raw)
                path = fp.name
            try:
                pb = jb.parse(path)
                bb = pairs_only(pb) + trios(pb) + trios_nofinal(pb) + rest(pb)
                tm = jb.teams(path)
            except Exception as e:
                print('読めないタブ', url, tname, e)
                bb, tm = [], {}
            finally:
                os.unlink(path)
            for b in bb:
                if nogi and not re.match(r'(?i)\s*(ノーギ|[（(]\s*no-?\s*gi)', b['division']):
                    b['div0'] = b['division']
                    b['division'] = 'ノーギ' + b['division']
            badd = set()
            for b in bb:   # 決勝の勝者が記事の優勝者と合わない区分は、区分ごと入れない
                if b['final']:
                    w = b['f1'] if b['winner'] == '1' else b['f2']
                    art = first.get(ja.norm(b['division'])) or {ja.norm(info['champ'].get(ja.norm(b['division']), '')).lower()} - {''}
                    if not ja.norm(w) or (not any(same_name(w, x) for x in art) if art else ja.norm(w) != ja.norm(b.get('champ'))):
                        badd.add(b['division'])
            nbad += len(badd)
            # 表の中で同じ区分・同じ2人の試合が何回あるか。今までの取り込みにそれより少なく入っているときは、その区分の2人の試合を全部書く
            # （build.py が数で照らして、足りない分だけ足す。e08497 PANCRASE JIU-JITSU CUP 2022 マスター4青帯フェザー級 の決勝の再戦〔大石 vs 加藤〕が
            #   1回戦と同じ2人なので「すでにある」とされて落ちていた。作業8 の受け箱 659。作業5 2026-12-31）
            tcount = collections.Counter((divk(b['division']), frozenset((ja.norm(b['f1']), ja.norm(b['f2'])))) for b in bb if b.get('rest'))
            for b in bb:
                if divs and ja.norm(b['division']) not in divs:
                    continue
                if b['division'] in badd and (b['final'] or not b.get('rest')):
                    continue
                if b.get('rest'):
                    _k = (divk(b['division']), frozenset((ja.norm(b['f1']), ja.norm(b['f2']))))
                    if old[_k] >= tcount[_k]:
                        continue
                    nrest += 1
                k = (b['division'], b['match_no'], frozenset((b['f1'], b['f2'])))
                if k in seen:
                    continue
                seen.add(k)
                no = 35000 + nrest if b.get('rest') else 30000 + len(rows) - nrest + 1
                div = b['division'] + (f"（{b['weight']}）" if b['weight'] else '')
                rows.append({'event_id': eid, 'match_no': no, 'fighter1': b['f1'], 'fighter2': b['f2'], 'winner': b['winner'],
                             'weight': div + '・柔術（JBJJFルール）', 'rule': '柔術', 'note': f"参加{b['n']}人の区分" if not b.get('rest') else ''})
                for kk in ('f1', 'f2'):
                    g = tm.get((b.get('div0', b['division']), b[kk]))
                    if g:
                        gy.append({'event_id': eid, 'match_no': no, 'name': b[kk], 'gym': g, 'source': f'{pub}?gid={gid}&single=true'})
    ev = {'event_id': eid, 'promotion': 'jbjjf', 'date': date, 'name': info['name'], 'venue': info['venue'], 'sources': url}
    return (ev, rows, gy), f'ok:{len(rows)}（うち4人以上の区分 {nrest}、優勝が記事と合わない・記事に無い区分 {nbad}）'


def main():
    urls = (os.environ.get('JBJJF_SMALL_URLS') or ' '.join(sys.argv[1:])).split()
    evs = {r['event_id']: r for r in read('events.tsv')}
    if not urls:
        known = {r['sources'] for r in evs.values()}
        urls = [r['url'] for r in ja.read('done.tsv') if re.match('ok|skip:使える試合なし', r['status']) and (r['url'] not in known or ja.recent(r['url']))]
    bouts, gyms = read('bouts.tsv'), read('gyms.tsv')
    for url in urls:
        try:
            res, st = one(url)
        except Exception as e:
            print('失敗', url, e)
            continue
        print(url, st, flush=True)
        if not res:
            continue
        ev, rows, gy = res
        if not rows and any(r['event_id'] == ev['event_id'] for r in bouts):   # 表が一時的に読めなかったときに、前に読んだ試合を消さない
            print('試合が読めないので前のまま', url)
            continue
        evs[ev['event_id']] = ev
        bouts = [r for r in bouts if r['event_id'] != ev['event_id']] + rows
        gyms = [r for r in gyms if r['event_id'] != ev['event_id']] + gy
    write('events.tsv', sorted(evs.values(), key=lambda r: (r['date'], r['event_id'])))
    write('bouts.tsv', bouts)
    write('gyms.tsv', gyms)


if __name__ == '__main__':
    main()
