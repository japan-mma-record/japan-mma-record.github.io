"""ローマ字のままの柔術の選手ページと、日本語の名前のページで、同じ人のものを出す道具（作業4 2026-12-21）。

IBJJF などのトーナメント表（ローマ字）と公式の入賞（漢字のページ）が、同じ大会・同じ区分・同じジムに別々に出ていて、
公式の読み（data/bjj_readings.tsv・data/auto/jbjjf/readings.tsv・data/en_links.tsv）が同じ組だけを出す。
build のあとに python3 fetchers/bjj_romaji_pages.py（_site を読むだけ。要 pykakasi）。
出た行（ローマ字の名前|日本語の名前|ローマ字側の件数|日本語側の件数|…）を目で見て data/bjj_same_page.tsv に「ローマ字、日本語、理由」で足す。
"""
import sys,os,json,collections,re
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path[:0]=[ROOT,os.path.join(ROOT,'fetchers')]
import bjj_same_candidates as C, en_links as EL
F,by=C.load(); ev={e[0]:e for e in json.load(open('_site/data/events.json'))}
JP=re.compile('[ぁ-んァ-ヶ一-龥]')
def key(n): return tuple(sorted(EL.rn(x) for x in re.split(r'[\s　]+',n) if EL.rn(x)))
nz=lambda s:re.sub(r'[\s　]','',s)
R=collections.defaultdict(set)
for f in ('bjj_readings.tsv','auto/jbjjf/readings.tsv'):
    for r in EL.tsv(f): R[nz(r['name_ja'])].add(key(r['reading']))
for r in EL.tsv('en_links.tsv'): R[nz(r['name_ja'])].add(key(r['name_en']))
rec=collections.defaultdict(set); vs=set()
def dv(d): return re.sub(r'（[^）]*）|\s|級','',d or '')
for k,bs in json.load(open('_site/data/bouts.json')).items():
    for b in bs:
        if len(b)>17 and '帯' in str(b[9]):
            vs|={(b[1],b[3]),(b[3],b[1])}
            for n,g in((1,16),(3,17)):
                if b[n]: rec[b[n]].add((ev[k][1],k,b[9],b[g] or ''))
for i,v in by.items():
    for r in v: rec[i].add((r[1],r[2],r[3],r[6]))
S=collections.defaultdict(set)
for i,v in rec.items():
    if i in F and JP.search(F[i][0]):
        for d,k,x,g in v: S[k,dv(x)].add((i,EL.canon(g)))
old={l.split('\t')[0] for l in open('data/bjj_same_page.tsv')}
NG={'','フリー','Other','FREE','Free','無所属'}
OK=[];part=[]
for i,v in rec.items():
    n=F.get(i,[''])[0]
    if not n or JP.search(n) or n in old: continue
    kn=key(n)
    if len(kn)<2: continue
    full=collections.Counter()
    for d,k,x,g in v:
        g=EL.canon(g)
        if g in NG: continue
        for j,gj in S[k,dv(x)]:
            if gj!=g or (i,j) in vs: continue
            if kn in R[nz(F[j][0])]: full[j]+=1
    if len(full)==1:
        j=next(iter(full))
        a=[(j,)+(r[0],r[1],r[2],1,'',r[3]) for r in rec[j]]; b=[(i,)+(r[0],r[1],r[2],1,'',r[3]) for r in v]
        z,x,y=C.bad(a+b),C.bad(a),C.bad(b)
        conf=[k for k in {r[2] for r in a}&{r[2] for r in b} if not {dv(r[3]) for r in a if r[2]==k and 'オープン' not in r[3]}&{dv(r[3]) for r in b if r[2]==k and 'オープン' not in r[3]} and any('オープン' not in r[3] for r in b if r[2]==k) and any('オープン' not in r[3] for r in a if r[2]==k)]
        good=not any(y) and z[0]<=x[0] and z[1]<=x[1] and not conf
        (OK if good else part).append((n,F[j][0],i,j,len(v),len(rec[j]),sorted(v)[-1],z,conf))
print(len(OK),len(part))
for r in OK: print(*r[:2],r[4],r[5],r[6][0],r[6][2],r[6][3],sep='|')
print('--- 帯・年齢・同じ大会の区分が食い違うもの（足さない）')
for r in part: print(*r[:2],r[4],r[5],r[7],r[8],sep='|')
