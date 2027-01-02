"""作業4 の「入賞だけのページと1字違いで同じ所属のページ」の表（data/team/work/podium_page_1char_sagyo4.tsv）のうち、
柔術・グラップリングだけのページの組を出す（作業10 2027-01-02。決め事(ch)）。

柔術・グラップリングだけ＝両方のページの入賞と試合が、区分に「帯」があるか、試合のルールが柔術・グラップリングのものだけ。
各組に、帯・年齢・男女の食い違い（bjj_same_candidates.bad）、同じ日の大会に両方の名前があるか、pykakasi の読みが同じか、を付ける。
使い方：build のあとに python3 fetchers/podium_1char_bjj.py > 出力。目で見て data/bjj_same_page.tsv に足す。
"""
import sys, os, json, collections, re, csv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path[:0] = [ROOT, os.path.join(ROOT, 'fetchers')]
import bjj_same_candidates as C
import pykakasi
kk = pykakasi.kakasi()
F, by = C.load()
ev = {e[0]: e for e in json.load(open('_site/data/events.json'))}
BJ = re.compile('柔術|グラップ|ノーギ|サブミッション|ADCC|帯')
rec = collections.defaultdict(list)   # id → (id, date, event, division, place, name, gym, bjj?)
for k, bs in json.load(open('_site/data/bouts.json')).items():
    if k not in ev:
        continue
    for b in bs:
        rule = str(b[11] if len(b) > 11 else '') + ' ' + str(b[9] or '')
        for n, g in ((1, 16), (3, 17)):
            if b[n]:
                rec[b[n]].append((b[n], ev[k][1], k, str(b[9] or ''), 'bout', b[n + 1], (b[g] if len(b) > g else '') or '', bool(BJ.search(rule)), ev[k][2]))
for i, v in by.items():
    for r in v:
        e = ev.get(r[2])
        rec[i].append(r + (bool(BJ.search(r[3]) or BJ.search(str(e[2] if e else '') + str(e[3] if e else ''))), e[2] if e else ''))


def yomi(n):
    return ''.join(x['hepburn'] for x in kk.convert(re.sub(r'[\s　]', '', n)))


old = {l.split('\t')[0] for l in open('data/bjj_same_page.tsv', encoding='utf-8')}
rows = list(csv.DictReader(open('data/team/work/podium_page_1char_sagyo4.tsv', encoding='utf-8'), delimiter='\t'))
print('\t'.join(['判定', 'a', 'a_id', 'b', 'b_id', 'a数', 'b数', '所属', 'bad_a+b', 'bad_a', 'bad_b', '同じ日', '読みa', '読みb', 'a区分', 'b区分', '団体']))
for r in rows:
    i, j = r['podium_only_id'], r['other_id']
    a, b = rec.get(i, []), rec.get(j, [])
    if not a or not b:
        print('ページ無し', r['podium_only_name'], i, r['other_id'], sep='\t'); continue
    allbjj = all(x[7] for x in a + b)
    if not allbjj:
        continue
    na, nb = F.get(i, [r['podium_only_name']])[0], F.get(j, ['?'])[0]
    z, x, y = C.bad(a + b), C.bad(a), C.bad(b)
    sameday = sorted({p[1] for p in a} & {p[1] for p in b})
    ya, yb = yomi(na), yomi(nb)
    ok = (z[0] <= x[0] + y[0] and z[1] <= max(x[1], y[1]) and not (z[2] and not (x[2] or y[2])) and not sameday)
    tag = ('OK' if ok else 'NG') + ('・読み同じ' if ya == yb else '')
    da = ' / '.join(sorted({f'{p[1][:7]} {p[3]}' for p in a}))[:200]
    db = ' / '.join(sorted({f'{p[1][:7]} {p[3]}' for p in b}))[:300]
    pr = ' '.join(sorted({str(p[8]) for p in a + b}))
    print('\t'.join(map(str, [tag, na, i, nb, j, len(a), len(b), r['same_gym'], z, x, y, ','.join(sameday), ya, yb, da, db, pr])))
