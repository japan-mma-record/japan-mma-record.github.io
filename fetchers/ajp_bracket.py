"""AJP（ajptour.com）の対戦表のページ（web.archive.org に残る /event/<番号>/bracket/<番号>）から試合を読む（作業4 2026-12-18）

使い方: python3 fetchers/ajp_bracket.py <大会番号> <サイトの大会id> <日付> <html のフォルダ> [--save]
付けないと、足す試合を出すだけ。--save で data/bjj_reports/ の bouts.tsv・gyms.tsv・mats.tsv に足す。
- すでに試合が入っている区分（公式の区分 → サイトの区分が同じ）は飛ばす。不戦勝・不戦敗（walkover・bye）は入れない。
- 名前は公式のローマ字。data/podium.tsv の同じ日・同じ区分に、その人の行（name_en が同じ）があれば、その書き方（漢字があれば漢字）にそろえる。
"""
import csv
import glob
import json
import os
import re
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ajp_wayback import clean, div, load  # noqa: E402
REP = os.path.join(os.path.dirname(HERE), 'data', 'bjj_reports')
ROUND = {'final': '決勝', 'finals': '決勝', 'semifinals': '準決勝', 'semifinal': '準決勝', 'quarterfinals': '準々決勝', 'quarterfinal': '準々決勝', 'bronze match': '3位決定戦'}


def method(m):
    """公式の勝ち方 → (決まり手, 時間)"""
    sc = m.get('score') or {}
    if not isinstance(sc, dict):
        sc = {}
    f = lambda k: re.sub(r'\s', '', str(sc.get(k) or '')).replace('\u2013', '-')  # noqa: E731
    p, a = f('score'), f('advantage')
    big = lambda s: '-'.join(sorted(s.split('-'), key=int, reverse=True)) if re.fullmatch(r'\d+-\d+', s) else ''  # noqa: E731
    p, a = big(p), big(a)
    same = lambda s: not s or len(set(s.split('-'))) == 1  # noqa: E731
    w = m.get('wonBy')
    if w == 'submission':
        return '一本', re.sub(r'^0(\d:)', r'\1', m.get('timePassed') or '')
    if w == 'disqualification':
        return '反則', ''
    det = '・'.join(x for x in ('ポイント' + p if p and p != '0-0' else '', 'アドバンテージ' + a if a and a != '0-0' else '') if x)
    if w == 'decision':
        return 'レフェリー判定' + (f'（{det}）' if det and same(p) and same(a) else ''), ''
    if w == 'points':
        if not same(p):
            return 'ポイント' + p, ''
        if not same(a):
            return ('ポイント' + p + '・' if p and p != '0-0' else '') + 'アドバンテージ' + a, ''
        return (det + '（ペナルティ差）' if det else 'ポイント'), ''
    return None, ''


def read(t):
    """(公式の区分, [(試合番号, 回戦, (名前1, 所属1, 国1), (名前2, 所属2, 国2), 勝者, 決まり手, 時間)])"""
    h = re.search(r'(?s)<h1[^>]*>(.*?)</h1>', t)
    info = {}
    for m in re.finditer(r'"(\d+)":(?=\{"id":\1,)', t):
        try:
            info[m[1]] = json.JSONDecoder().raw_decode(t, m.end())[0]
        except ValueError:
            pass
    out = []
    for b in re.split(r'<div class="teamContainer" ', t)[1:]:
        k = re.match(r'data-match="(\d+)"', b)
        side = re.split(r'<div class="flex-center team ', b)[1:3]
        if not k or len(side) < 2:
            continue
        p, win, wo = [], 0, False
        for i, s in enumerate(side, 1):
            n = re.search(r'(?s)<span class="name">(.*?)</span>\s*<br', s)
            c = re.search(r'(?s)<span class="club">(.*?)</span>', s)
            fl = re.search(r'flag-icon-([a-z]{2})', s)
            nm = clean(n[1]) if n else ''
            wo = wo or nm.startswith('WO ') or nm == 'Unknown User'   # 計量・試合に来なかった人、名前の分からない人
            p.append((re.sub(r'^(WO|DQ|DNS|INJ)\s+', '', nm), clean(c[1]) if c else '', fl[1] if fl else ''))
            if re.search(r'\bwin\b', s.split('"')[0]):
                win = i
        i = info.get(k[1])
        if not i or not p[0][0] or not p[1][0] or not win or wo:
            continue
        me, tm = method(i)
        if me is None:   # 不戦勝
            continue
        out.append((int((re.findall(r'\d+', str(i.get('nr') or '')) or ['0'])[-1]), i.get('name') or '', p[0], p[1], win, me, tm))
    return clean(h[1]) if h else '', out


def table(f):
    p = os.path.join(REP, f)
    r = csv.DictReader(open(p, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE)
    rows = list(r)
    return p, r.fieldnames, rows


def main():
    save = '--save' in sys.argv
    ev, eid, date, d = [x for x in sys.argv[1:] if x != '--save']
    bp, bf, B = table('bouts.tsv')
    gp, gf, G = table('gyms.tsv')
    mp, mf, M = table('mats.tsv')
    have = {r['weight'] for r in B if r['event_id'] == eid}
    no = max([int(r['match_no']) for r in B if r['event_id'] == eid] or [0])
    pod = {}
    for r in csv.DictReader(open(os.path.join(os.path.dirname(REP), 'podium.tsv'), encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE):
        if r['date'] == date and r['name_en']:
            pod[r['division'], r['name_en'].lower()] = r['name_ja'] or r['name_en']
    add, done = [[], [], []], set()
    for f in sorted(glob.glob(os.path.join(d, f'*_event_{ev}_bracket_*.html'))):
        bid = re.search(r'bracket_(\d+)', f)[1]
        raw, ms = read(load(f))
        dv = div(raw)
        if bid in done:
            continue
        if dv in have or not ms:
            if '-v' in os.environ.get('AJP', ''):
                print('飛ばす', bid, raw, '→', dv, len(ms))
            continue
        done.add(bid)
        src = f'https://ajptour.com/en/event/{ev}/bracket/{bid}'
        print('##', bid, raw, '→', dv, len(ms))
        for nr, rd, a, b, win, me, tm in sorted(ms, key=lambda x: x[0]):
            no += 1
            n1, n2 = (pod.get((dv, x[0].lower()), x[0]) for x in (a, b))
            print(' ', rd, n1, 'vs', n2, win, me, tm)
            add[0].append(dict(zip(bf, [''] * len(bf)), event_id=eid, match_no=str(no), fighter1=n1, fighter2=n2, winner=str(win), method=me, time=tm, weight=dv, rule='柔術'))
            for n, x in ((n1, a), (n2, b)):
                if x[1]:
                    add[1].append(dict(event_id=eid, match_no=str(no), name=n, gym=x[1], source=src))
            early = sorted({x[1] for x in ms if re.match(r'(?i)(\d+th|eighth)-finals', x[1])}, key=lambda x: -int((re.findall(r'\d+', x) or ['8'])[0]))
            lb = ROUND.get(rd.lower()) or ('敗者復活戦' if rd.startswith('Repechage') else f'{early.index(rd) + 1}回戦' if rd in early else '')
            if lb:
                add[2].append(dict(date=date, fighter1=n1, fighter2=n2, division=dv, label=lb))
            else:
                print('   回戦の名前', rd)
    print('足す試合', len(add[0]))
    if save:
        for p, fl, rows in ((bp, bf, add[0]), (gp, gf, add[1]), (mp, mf, add[2])):
            with open(p, 'a', encoding='utf-8') as w:
                for r in rows:
                    w.write('\t'.join(r[c] for c in fl) + '\n')


if __name__ == '__main__':
    main()
