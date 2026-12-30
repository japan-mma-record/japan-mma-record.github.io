"""IBJJF の日本の大会（アジア選手権・全日本〔Japanese National〕・マスター国際アジア・東京国際・東日本国際 など）の
トーナメント表（IBJJF の対戦表のサイト bjjcompsystem.com）から、全試合（勝者・負けた選手・所属・区分）を自動で取り込む（作業G 2026-12-15）。
GitHub Actions（ibjjf_bracket.yml、毎週と土・日・祝日の夜）で動かす。

なぜ自動か：bjjcompsystem.com の対戦表は、大会が終わって数週間〜数か月で消える（2026-12-15 に見ると、2026年12月の大会は残っていて、
2026年7月のアジア選手権・2025年12月のマスター国際アジアは区分の一覧が空）。消える前に読んでおくため、毎週見に行く。

やること：
  1. 大会を探す：IBJJF の結果の一覧（https://ibjjf.com/events/results）と bjjcompsystem.com のトップ（いま開かれている大会）から、
     名前で日本の大会と分かるもの（JAPAN）を選ぶ。大会の番号は ibjjf.com と bjjcompsystem.com で同じ。環境変数 IBJJF_BRACKET_IDS（空白区切り）で足せる。
  2. data/auto/ibjjf_bracket/done.tsv に無い大会（と、状態が「途中」の大会）について、/tournaments/<番号>/categories?gender_id=1・2 から区分のページを集め、
     区分ごとのページの試合（match-card）を読む。負けた選手には公式の印（match-competitor--loser）が付いている。
     2人がそろい、ちょうど1人に負けの印がある試合だけを入れる（印の無い試合・相手のいない試合・W.O.〔不戦〕・DQ の文字がある試合は入れない）。
     決まり手（一本の技・ポイント）は対戦表に書かれていないので空のまま。
  3. 区分のページの表彰台（podium）の1位と、決勝の勝者が違う区分は、試合を入れない（推測しない）。
  4. 大会の日付・名前は、data/podium.tsv に同じ番号の大会（source_url の ibjjf.com/events/<番号>）があればそれに、無ければ BJJ MATCH LOG の一覧
     （data/matchlog/tournaments.tsv・dates.tsv）の日付と名前に合わせる（build.py が入賞者を同じ大会にまとめられるように）。
     どちらも無ければ、対戦表のいちばん早い試合の日付と、IBJJF の一覧の名前。
  5. data/auto/ibjjf_bracket/events.tsv・bouts.tsv・gyms.tsv・mats.tsv（jbjjf_auto.py と同じ列）と done.tsv（tid, status, categories, bouts, checked）に書く。
     done.tsv の状態：done（読んだ）、empty（区分の一覧が空。対戦表がもう消えた大会・bjjcompsystem.com に無い大会）、
     partial（読めない区分があった・bjjcompsystem.com のトップにまだ出ている〔開かれている最中〕。次の回に読み直す）。
  6. グランドスラム大会（World・Pan・European・Brasileiro・World Master とノーギ版。去年と今年の大会だけ）も同じように読み、
     日本の所属の選手（ibjjf_gs.py の入賞者と同じ決まり：所属が data/ibjjf_gs/japan_teams.tsv の日本のジム、かつ名前が日本の大会の入賞者か日本語のローマ字の名前）
     が出た試合だけを入れる。日本の選手の名前は ibjjf_gs.py と同じ決まりで、漢字が1つに決まるときだけ漢字にする（作業G 2026-12-15）。
選手名は対戦表のとおり（ローマ字）。漢字の名前にはしない（推測で漢字にしない。build.py の data/aliases.tsv・same_person.tsv で人がそろえる）。
使い方: python3 fetchers/ibjjf_bracket.py   （IBJJF_BRACKET_IDS="3164 3165" で番号を指定、IBJJF_BRACKET_DRY=1 で書かずに数だけ出す）
"""
import collections
import csv
import datetime
import html as H
import os
import re
import sys
import time
import urllib.error
import urllib.request

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import ibjjf_gs  # noqa: E402  グランドスラム大会の名前・日本の所属の選手の決まり
ROOT = os.path.dirname(here)
DATA = os.path.join(ROOT, 'data')
OUT = os.path.join(DATA, 'auto', 'ibjjf_bracket')
LIST = 'https://ibjjf.com/events/results'
BASE = 'https://www.bjjcompsystem.com'
UA = 'Mozilla/5.0 (compatible; JapanMMARecordBot/1.0; +https://japan-mma-record.github.io/)'
COLS = {
    'events.tsv': ['event_id', 'promotion', 'date', 'name', 'venue', 'sources'],
    'bouts.tsv': ['event_id', 'match_no', 'fighter1_id', 'fighter1', 'fighter2_id', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'note', 'rule'],
    'gyms.tsv': ['event_id', 'match_no', 'name', 'gym', 'source'],
    'mats.tsv': ['date', 'fighter1', 'fighter2', 'division', 'label', 'event_id'],   # event_id：同じ日のギとノーギの大会で区分の名前が同じなので、どの大会の試合かを書く（作業8 2026-12-30）
    'done.tsv': ['tid', 'status', 'categories', 'bouts', 'checked'],
}
# 名前で日本の大会と分かるもの（アジア選手権・マスター国際アジア・アジアのキッズは東京で開かれる）
JAPAN = re.compile(r'\b(Japan|Japanese|Tokyo|Tokio|Osaka|Nagoya|Yokohama|Kyoto|Kobe|Fukuoka|Sapporo|Okinawa|Chiba|Saitama)\b'
                   r'|^Asian\b|^Asian Open\b|Master International.*\bAsia\b', re.I)


def norm(s):
    return re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', s or ''))).strip()


def get(url, tries=3):
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r:
                b = r.read().decode('utf-8', 'replace')
            time.sleep(1)
            return b
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return ''   # bjjcompsystem.com に無い大会（2017年より前など）は読み直さない
            last = e
            time.sleep(5 * (i + 1))
        except Exception as e:
            last = e
            time.sleep(5 * (i + 1))
    raise last


def read(name):
    p = os.path.join(OUT, name)
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def write(name, rows):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLS[name], delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        for r in rows:
            w.writerow(r)


def list_events(page):
    """IBJJF の結果の一覧から {番号: (名前, 年)}（日本の大会だけ）。"""
    out = {}
    for a in re.findall(r'<a[^>]*class="event-year-result"[^>]*>', page):
        n = re.search(r'data-n="([^"]*)"', a)
        y = re.search(r'data-y="(\d{4})"', a)
        u = re.search(r'href="(?:https://ibjjf\.com)?/events/(\d+)/results"', a)
        if n and y and u and JAPAN.search(norm(n.group(1))):
            out.setdefault(u.group(1), (norm(n.group(1)), y.group(1)))
    return out


def home_events(page):
    """bjjcompsystem.com のトップ（いま開かれている大会）から {番号: (名前, '')}（日本の大会だけ）。"""
    out = {}
    for tid, alt in re.findall(r"id='tournament-display-(\d+)'>\s*<img alt=\"([^\"]*)\"", page):
        if JAPAN.search(norm(alt)):
            out[tid] = (norm(alt), '')
    return out


def gs_events(page, this_year):
    """IBJJF の結果の一覧から、去年と今年のグランドスラム大会 {番号: (名前, 年)}（古い大会の対戦表は消えている）。"""
    return {n: (nm, y) for n, nm, y in ibjjf_gs.events(page) if int(y) >= this_year - 1 and not ibjjf_gs.other_open(nm) and not ibjjf_gs.kids(nm)}   # アメリカ・ヨーロッパのオープンは数が多いので読まない


def gs_home_events(page):
    """bjjcompsystem.com のトップから、グランドスラム大会の番号。"""
    return {tid for tid, alt in re.findall(r"id='tournament-display-(\d+)'>\s*<img alt=\"([^\"]*)\"", page)
            if ibjjf_gs.GS.match(re.sub(r'\s*(19|20)\d\d$', '', norm(alt)))}


def gs_filter(ms, teams, jpnames, km):
    """日本の所属の選手が出た試合だけを残し、その選手の名前を ibjjf_gs.py と同じ決まりで漢字にする。"""
    out = []
    for m in ms:
        hit = False
        for k in 'ab':
            nm, tm = m[k], m[k + 'team']
            if ibjjf_gs.team_tier(tm, teams) and (ibjjf_gs.name_key(nm) in jpnames or ibjjf_gs.romaji_name(nm)):
                hit = True
                m[k] = ibjjf_gs.kanji_for(nm, tm, km) or nm
        if hit:
            out.append(m)
    return out


def category_links(page, tid):
    return list(dict.fromkeys(re.findall(r'href="/tournaments/%s/categories/(\d+)"' % tid, page)))


def parse_category(page):
    """区分のページから (区分名, [試合], 表彰台の1位の名前) を返す。
    試合は dict(no, mat, when, final, a, ateam, b, bteam, winner(1/2))。"""
    t = re.search(r"<div class='category-title__divisions'>(.*?)</div>\s*</div>", page, re.S)
    labels = [norm(x) for x in re.findall(r"<span class='category-title__label[^']*'>(.*?)</span>", t.group(1), re.S)] if t else []
    # 「Master 1 / Male / WHITE / Light Feather」→ BJJ MATCH LOG と同じ「Male / Master 1 / White / Light Feather」の順
    div = ''
    if len(labels) >= 4:
        age, gender, belt, weight = labels[0], labels[1], labels[2].title(), labels[3]
        div = ' / '.join([gender, age, belt, weight])
    elif labels:
        div = ' / '.join(labels)
    body = page.split("<div class='tournament-category__brackets'>", 1)[-1].split("<div class='podium'>", 1)[0]
    matches = []
    for blk in re.split(r"<div class='tournament-category__match'>", body)[1:]:
        hd = re.search(r"bracket-match-header__fight'>\s*FIGHT\s*(\d+):?\s*</span>\s*([^<]*)</div>", blk)
        when = re.search(r"bracket-match-header__when'>([^<]*)<", blk)
        comps = re.findall(r"<div class='match-card__competitor[^']*'[^>]*>(.*?)</span>\s*</div>", blk, re.S)
        m = dict(no=hd.group(1) if hd else '', mat=norm(hd.group(2)) if hd else '', when=norm(when.group(1)) if when else '',
                 final='tournament-category__final-label' in blk, bad=bool(re.search(r'\bW\.?\s?O\b|\bDQ\b|Disqualif|walkover', norm(blk), re.I)))
        cs = []
        for c in comps:
            nm = re.search(r"match-card__competitor-name'>(.*?)</div>", c, re.S)
            tm = re.search(r"match-card__club-name'>(.*?)</div>", c, re.S)
            cs.append((norm(nm.group(1)) if nm else '', norm(tm.group(1)) if tm else '', 'match-competitor--loser' in c))
        if len(cs) != 2 or not cs[0][0] or not cs[1][0]:
            continue
        losers = [i for i, c in enumerate(cs) if c[2]]
        if len(losers) != 1 or m['bad']:
            continue
        m.update(a=cs[0][0], ateam=cs[0][1], b=cs[1][0], bteam=cs[1][1], winner='2' if losers[0] == 0 else '1')
        matches.append(m)
    pod = re.search(r"podium__gold'>.*?podium__competitor-name'>(.*?)</div>", page, re.S)
    return div, matches, norm(pod.group(1)) if pod else ''


def when_key(when):
    """「Sun 12/06 at 10:24 AM」→ (12, 6, 624) で並べる。"""
    m = re.search(r'(\d{1,2})/(\d{1,2})\s*at\s*(\d{1,2}):(\d\d)\s*([AP]M)?', when or '')
    if not m:
        return (99, 99, 9999)
    h = int(m.group(3)) % 12 + (12 if m.group(5) == 'PM' else 0)
    return (int(m.group(1)), int(m.group(2)), h * 60 + int(m.group(4)))


def md_date(when, year):
    m = re.search(r'(\d{1,2})/(\d{1,2})', when or '')
    if not (m and year):
        return ''
    try:
        return datetime.date(int(year), int(m.group(1)), int(m.group(2))).isoformat()
    except ValueError:
        return ''


def known_event(tid):
    """data/podium.tsv か BJJ MATCH LOG の一覧にある同じ番号の大会の (日付, 名前)。"""
    pat = re.compile(r'ibjjf(?:db)?\.com/(?:events|ChampionshipResults)/%s\b' % tid)
    p = os.path.join(DATA, 'podium.tsv')
    if os.path.exists(p):
        with open(p, encoding='utf-8') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                if r.get('promotion') == 'ibjjf' and pat.search(r.get('source_url') or '') and re.match(r'\d{4}-\d\d-\d\d$', r.get('date') or ''):
                    return r['date'], r.get('event_name_ja') or ''
    mt = os.path.join(DATA, 'matchlog', 'tournaments.tsv')
    md = os.path.join(DATA, 'matchlog', 'dates.tsv')
    dates = {}
    if os.path.exists(md):
        with open(md, encoding='utf-8') as f:
            dates = {r['tid']: r['date'] for r in csv.DictReader(f, delimiter='\t') if r.get('date')}
    if os.path.exists(mt):
        with open(mt, encoding='utf-8') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                if pat.search(r.get('official_url') or ''):
                    d = r.get('date') or dates.get(r['tid']) or ''
                    if re.match(r'\d{4}-\d\d-\d\d$', d) and not d.endswith('-01'):
                        return d, r.get('name') or ''
                    return '', r.get('name') or ''
    return '', ''


def main():
    dry = os.environ.get('IBJJF_BRACKET_DRY') == '1'
    today = datetime.date.today().isoformat()
    cands, gs = {}, {}
    try:
        page = get(LIST)
        cands.update(list_events(page))
        gs = gs_events(page, datetime.date.today().year)
        cands.update(gs)
    except Exception as e:
        print('IBJJF の結果の一覧が読めない:', e)
    live = set()   # bjjcompsystem.com のトップに出ている（開かれている最中・これからの）大会は、読んでも「途中」にして次の回に読み直す
    try:
        page = get(BASE + '/tournaments')
        for k, v in home_events(page).items():
            cands.setdefault(k, v)
            live.add(k)
        live |= gs_home_events(page)
    except Exception as e:
        print('bjjcompsystem.com のトップが読めない:', e)
    for x in (os.environ.get('IBJJF_BRACKET_IDS') or '').split():
        cands.setdefault(x, ('', ''))
    done = {r['tid']: r for r in read('done.tsv')}
    todo = [t for t in sorted(cands, key=int, reverse=True) if done.get(t, {}).get('status') not in ('done', 'empty')
            or t in (os.environ.get('IBJJF_BRACKET_IDS') or '').split()]
    print('日本の大会の候補', len(cands), '件、読む大会', len(todo), '件:', ' '.join(todo))
    gsinfo = None
    if any(t in gs for t in todo):
        teams = ibjjf_gs.load_teams()
        gsinfo = (teams, ibjjf_gs.known(teams)[2], ibjjf_gs.kanji_names())
    ev = {r['event_id']: r for r in read('events.tsv')}
    bouts = [r for r in read('bouts.tsv')]
    gyms = [r for r in read('gyms.tsv')]
    mats = [r for r in read('mats.tsv')]
    for tid in todo:
        name0, year = cands[tid]
        links = []
        ok = True
        for g in ('1', '2'):
            try:
                links += category_links(get(f'{BASE}/tournaments/{tid}/categories?gender_id={g}'), tid)
            except Exception as e:
                print(tid, '区分の一覧が読めない', g, e)
                ok = False
        links = list(dict.fromkeys(links))
        if not links:
            st = 'empty' if ok else 'partial'
            print(tid, name0, '区分の一覧が空（対戦表は消えている）' if ok else '読めない')
            done[tid] = dict(tid=tid, status=st, categories='0', bouts='0', checked=today)
            continue
        eid = 'ib' + tid
        rows, gy, mt = [], [], []
        dates = []
        nbad = 0
        miss = 0
        no = 0
        for cid in links:
            url = f'{BASE}/tournaments/{tid}/categories/{cid}'
            try:
                div, ms, gold = parse_category(get(url))
            except Exception as e:
                print(tid, '区分が読めない', cid, e)
                miss += 1
                continue
            fin = [m for m in ms if m['final']]
            if fin and gold and (fin[0]['a'] if fin[0]['winner'] == '1' else fin[0]['b']) != gold:
                print(tid, cid, div, '決勝の勝者が表彰台の1位と違うので入れない', gold)
                nbad += 1
                continue
            if tid in gs:
                ms = gs_filter(ms, *gsinfo)
            for m in sorted(ms, key=lambda m: (when_key(m['when']), int(m['no'] or 0))):
                no += 1
                d = md_date(m['when'], year or (name0[-4:] if re.search(r'(19|20)\d\d$', name0) else ''))
                if d:
                    dates.append(d)
                rows.append(dict(event_id=eid, match_no=str(no), fighter1=m['a'], fighter2=m['b'], winner=m['winner'],
                                 weight=div, note='', rule='柔術'))
                gy.append(dict(event_id=eid, match_no=str(no), name=m['a'], gym=m['ateam'], source=url))
                gy.append(dict(event_id=eid, match_no=str(no), name=m['b'], gym=m['bteam'], source=url))
                matno = re.search(r'\d+', m['mat'] or '')
                if d and matno and m['no']:
                    mt.append(dict(event_id=eid, date=d, fighter1=m['a'], fighter2=m['b'], division=div,
                                   label=f'MAT{matno.group()}-{m["no"]}' + ('・決勝' if m['final'] else '')))
        if tid in gs and not rows:
            print(tid, name0, '日本の所属の選手の試合なし（区分', len(links), '読めない区分', miss, '）')
            done[tid] = dict(tid=tid, status='partial' if (miss or tid in live) else 'done', categories=str(len(links)), bouts='0', checked=today)
            continue
        kd, kn = known_event(tid)
        date = kd or (min(dates) if dates else '')
        if not date:
            print(tid, name0, '日付が分からないので入れない')
            done[tid] = dict(tid=tid, status='partial', categories=str(len(links)), bouts='0', checked=today)
            continue
        # 試合の日付は大会の初日で書く（build.py は大会の日付で試合番号のマットを引く）
        for r in mt:
            r['date'] = date
        name = kn or name0 or f'IBJJF {tid}'
        ev[eid] = dict(event_id=eid, promotion='ibjjf', date=date, name=name, venue='',
                       sources=f'https://ibjjf.com/events/{tid}/results https://www.ibjjfdb.com/ChampionshipResults/{tid}/PublicResults {BASE}/tournaments/{tid}/categories')
        bouts = [r for r in bouts if r['event_id'] != eid] + rows
        gyms = [r for r in gyms if r['event_id'] != eid] + gy
        # 前のこの大会の行を消す。大会の番号の無い古い行は日付と区分で消す（同じ日のギとノーギの大会は区分の名前が同じなので、ほかの大会の番号のある行は残す。作業8 2026-12-30）
        mats = [r for r in mats if r.get('event_id') != eid and (r.get('event_id') or r.get('date') != date or r.get('division', '') not in {x['division'] for x in mt})] + mt
        st = 'partial' if (miss or tid in live) else 'done'
        done[tid] = dict(tid=tid, status=st, categories=str(len(links)), bouts=str(len(rows)), checked=today)
        print(f'{tid} {date} {name}: 区分 {len(links)}、試合 {len(rows)}、決勝が表彰台と違う区分 {nbad}、読めない区分 {miss}')
    if dry:
        return
    write('events.tsv', sorted(ev.values(), key=lambda r: (r['date'], r['event_id'])))
    write('bouts.tsv', sorted(bouts, key=lambda r: (r['event_id'], int(r['match_no']))))
    write('gyms.tsv', sorted(gyms, key=lambda r: (r['event_id'], int(r['match_no']))))
    write('mats.tsv', mats)
    write('done.tsv', sorted(done.values(), key=lambda r: int(r['tid'])))


if __name__ == '__main__':
    main()
