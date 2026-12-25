"""海外の記録サイトにしか無い大会（sd…）の英字の名前の選手ページと、同じ団体のカタカナの名前のページで、ローマ字に直した読みが近い組を出す（作業4 2026-12-25。調べもの用。build のあとに実行。要 pykakasi）。
出力：近さ・英字ID・カナID・英字・カナ・試合数・試合数・団体・英字の試合の日・カナの試合の期間。KSW・OKTAGON・Cage Warriors・ACA・LFA の外国人の名前は 0.7 くらいまでほぼ同じ人。overseas_mma（アジアの名前）は別の人が多いので使わない。"""
import json,re,collections,difflib,sys
import pykakasi
kk=pykakasi.kakasi()
F=json.load(open('_site/data/fighters.json'));B=json.load(open('_site/data/bouts.json'))
EV={e[0]:e for e in json.load(open('_site/data/events.json'))}
pages=collections.defaultdict(list)
for k,bs in B.items():
    e=EV.get(k)
    if not e: continue
    for b in bs:
        for i,n,o in ((1,2,4),(3,4,2)):
            if b[i]: pages[b[i]].append((e[1],e[2],k,b[o],b[9]))
def rom(s):
    r=''.join(x['hepburn'] for x in kk.convert(s))
    return re.sub('[^a-z]','',r.lower())
def lat(s): return re.sub('[^a-z]','',s.lower())
byorg=collections.defaultdict(list)
for pid,rs in pages.items():
    nm=F.get(pid,[''])[0]
    if re.search('[ァ-ヶ]',nm) and not re.search('[一-龥ぁ-ん]',nm):
        for o in {r[1] for r in rs}: byorg[o].append(pid)
romc={}
for pid,rs in pages.items():
    nm=F.get(pid,[''])[0]
    if not re.fullmatch(r"[A-Za-z .'\-]+",nm): continue
    if len(rs)>3 or not all(r[2].startswith("sd") for r in rs): continue
    orgs={r[1] for r in rs}
    L=lat(nm); best=[]
    for o in orgs:
        for q in byorg.get(o,[]):
            if q==pid: continue
            if q not in romc: romc[q]=rom(F[q][0])
            s=difflib.SequenceMatcher(None,L,romc[q]).ratio()
            if s>=0.6: best.append((s,q))
    # also reversed name order
    if best:
        best.sort(reverse=True)
        s,q=best[0]
        # same date clash check
        d1={r[0] for r in rs}; d2={r[0] for r in pages[q]}
        if d1&d2: continue
        print(f'{s:.2f}\t{pid}\t{q}\t{nm}\t{F[q][0]}\t{len(rs)}\t{len(pages[q])}\t{",".join(sorted(orgs))}\t{min(d1)}\t{min(d2)}〜{max(d2)}')
