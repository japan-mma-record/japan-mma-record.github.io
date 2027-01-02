"""柔術・グラップリングの入賞の所属の空きを、同じ人（同じ選手ページ）の前後1年の大会の所属ではさんで埋める候補を出す（作業10 2027-01-02。欄の3.）。

・入賞の所属の空いた大会のうち、所属を書いた入賞が8割未満の大会だけ（8割以上の大会の空きは ASJJF・SJJIF の「Other」「Free」＝本人が所属を選んでいない）。
・その選手の前（365日以内）の最後の記録と、後（365日以内）の最初の記録の所属が同じ（gym_aliases でそろえて）ときだけ。
・空手・空道・キック・MMA の大会は見ない（区分か大会名に 柔術・グラップ・帯・ノーギ・サブミッション・コンバットレスリング・QUINTET のあるもの）。
・QUINTET の団体戦（チーム名だけ）は入れない。
使い方：build のあとに python3 fetchers/podium_gym_sandwich.py > 出力（data/podium_gyms.tsv の形：event_id, name, gym, source）。目で見て足す。
"""
import sys, os, json, collections, re, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path[:0] = [ROOT, os.path.join(ROOT, 'fetchers')]
import en_links as EL
ev = {e[0]: e for e in json.load(open('_site/data/events.json'))}
BJ = re.compile('柔術|グラップ|帯|ノーギ|サブミッション|コンバットレスリング|QUINTET|ADCC|寝技|jiu|Jiu|JIU|grappl|Grappl')
NG = {'', 'フリー', 'Other', 'FREE', 'Free', '無所属', 'other', 'OTHER', 'free', 'なし', '-', '―'}
day = lambda s: datetime.date.fromisoformat(s[:10]).toordinal() if len(s) >= 10 else None
done = {(l.split('\t')[0], l.split('\t')[1]) for l in open('data/podium_gyms.tsv', encoding='utf-8') if '\t' in l}
rec = collections.defaultdict(list)   # id → (day, date, event, gym)
blanks = []
for fn in sorted(os.listdir('_site/pd')):
    k = fn[:-5]; e = ev.get(k)
    if not e:
        continue
    P = json.load(open('_site/pd/' + fn))
    filled = sum(1 for p in P if (p[3] or '').strip() not in NG)
    for p in P:
        if len(p) > 5 and p[5] and day(e[1]):
            if (p[3] or '').strip() not in NG:
                rec[p[5]].append((day(e[1]), e[1], k, p[3]))
            elif filled < 0.8 * len(P) and (BJ.search(p[0] or '') or BJ.search(e[3] or '')) and not re.search('団体', p[0] or ''):
                blanks.append((k, e, p))
for k, bs in json.load(open('_site/data/bouts.json')).items():
    e = ev.get(k)
    if not e or not day(e[1]):
        continue
    for b in bs:
        for n, g in ((1, 16), (3, 17)):
            if b[n] and len(b) > g and (b[g] or '').strip() not in NG:
                rec[b[n]].append((day(e[1]), e[1], k, b[g]))
n = 0
for k, e, p in blanks:
    i = p[5]; d = day(e[1])
    if (k, p[2]) in done:
        continue
    same = [r for r in rec.get(i, ()) if r[0] == d]
    bef = sorted(r for r in rec.get(i, ()) if d - 365 <= r[0] < d)
    aft = sorted(r for r in rec.get(i, ()) if d < r[0] <= d + 365)
    if not bef or not aft:
        continue
    a, b = bef[-1], aft[0]
    if EL.canon(a[3]) != EL.canon(b[3]) or any(EL.canon(r[3]) != EL.canon(a[3]) for r in same):
        continue
    src = lambda x: (ev[x[2]][5] or [''])[0] if len(ev[x[2]]) > 5 and ev[x[2]][5] else ''
    s0 = (e[5] or [''])[0] if len(e) > 5 and e[5] else ''
    n += 1
    print('\t'.join([k, p[2], EL.canon(a[3]), f'{s0}（前後1年の大会 {a[1]}（{src(a)}）・{b[1]}（{src(b)}）で同じ所属。作業10 2027-01-02）', e[1], e[3], p[0]]))
print(n, file=sys.stderr)
