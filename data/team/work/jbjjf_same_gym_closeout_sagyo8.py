#!/usr/bin/env python3
"""決め事(cb)（リーダー 44回目）：JBJJF の同じジムどうしの決勝（jbjjf_same_gym_finals_sagyo8.tsv）を、
同じ大会のほかの（違うジムの）決勝の決まり手・ポイントの入り方で見分ける（作業8 2027-01-02）。
ビルドのあと: python3 data/team/work/jbjjf_same_gym_closeout_sagyo8.py
出力: jbjjf_same_gym_closeout_sagyo8.tsv（判定 = 外す／残す〔決まり手あり〕／残す〔見分けられない〕）
"""
import collections, glob, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SITE = os.path.join(ROOT, '_site')
HERE = os.path.dirname(os.path.abspath(__file__))
TH = float(os.environ.get('TH', '1.0'))
bouts = {}
for p in glob.glob(os.path.join(SITE, 'data', 'b', '*.json')):
    bouts.update(json.load(open(p, encoding='utf-8')))
rows = [l.rstrip('\n').split('\t') for l in open(os.path.join(HERE, 'jbjjf_same_gym_finals_sagyo8.tsv'), encoding='utf-8')][1:]
stat = {}
out = []
for r in rows:
    eid, date, evn, div, no, f1, f2, win, gym, meth, rnd = (r + [''] * 11)[:11]
    bs = bouts.get(eid) or []
    if eid not in stat:
        other = [b for b in bs if str(b[15]).endswith('決勝') and not str(b[15]).endswith('準決勝') and b[16] and b[17] and b[16] != b[17]]
        withm = [b for b in other if (b[6] or '').strip()]
        stat[eid] = (len(other), len(withm))
    n, m = stat[eid]
    cur = [b for b in bs if str(b[0]) == no and {b[2], b[4]} == {f1, f2}]
    curm = cur[0][6].strip() if cur else meth
    if not cur:
        v = '無い（もう消えた）'
    elif curm:
        v = '残す（決まり手あり）'
    elif n >= 2 and m / n >= TH:
        v = '外す'
    else:
        v = '残す（見分けられない）'
    out.append([eid, date, evn, div, no, f1, f2, gym, curm, str(n), str(m), v])
with open(os.path.join(HERE, 'jbjjf_same_gym_closeout_sagyo8.tsv'), 'w', encoding='utf-8') as f:
    f.write('event_id\tdate\tevent\tdivision\tmatch_no\tf1\tf2\tgym\tmethod\tother_finals\tother_with_method\tverdict\n')
    for o in out:
        f.write('\t'.join(o) + '\n')
print(collections.Counter(o[-1] for o in out))
ev = collections.Counter()
for o in out:
    ev[(o[0], o[2], o[9], o[10], o[-1])] += 1
for k, c in sorted(ev.items(), key=lambda x: x[0][0]):
    print(c, *k)
