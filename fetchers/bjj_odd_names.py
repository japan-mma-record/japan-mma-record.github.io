"""ローマ字のままの柔術の選手と、辞書に無い読みの漢字の名前の選手を結ぶ候補を出す（作業H 2026-12-16 11回目）。

python3 build.py のあとに実行する（_site を読むだけ。自動では直さない）。
  python3 fetchers/bjj_odd_names.py mei  … 同じジムで、名の読みだけ合い、姓の読みは辞書（data/name_readings.tsv）と違う組（小花光広 Mitsuhirto Kohana など）
  python3 fetchers/bjj_odd_names.py sei  … 同じジムで、姓の読みだけ合い、名の読みは辞書と違う組（変わった読みの名・打ち間違い）
帯・年齢・階級・男女・時期に無理がなく、候補が1〜2人の組だけ。兄弟・親子も出るので、1組ずつ目で見て、
「fighter_id|漢字の名前|出典の URL」に書き、fetchers/gym_names.py の add で足す。読みが全然違うものは足さない。
"""
import sys, os, re, json, collections, csv, unicodedata, difflib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'fetchers')]
import bjj_same_candidates as C, en_links as EL
ev = {e[0]: e for e in json.load(open('_site/data/events.json'))}
F = json.load(open('_site/data/fighters.json'))
R = collections.defaultdict(list); B = collections.defaultdict(list)
for fn in os.listdir('_site/pd'):
    e = ev.get(fn[:-5])
    for p in json.load(open('_site/pd/' + fn)) if e else []:
        if p[5]: R[p[5]].append((e[1], e[2], e[3], p[0], p[1], p[2], p[3], p[4], fn[:-5]))
for k, bs in json.load(open('_site/data/bouts.json')).items():
    for b in bs:
        for n, g in ((1, 16), (3, 17)):
            if b[n]: B[b[n]].append((ev[k][1], k, b[9] or '', (b[g] if len(b) > g else '') or '', b[n+1]))
JA=re.compile('[一-龥]')
S=collections.defaultdict(set);M=collections.defaultdict(set)
for r in csv.DictReader(open('data/name_readings.tsv'),delimiter='\t'):
    (S if r['kind']=='姓' else M)[r['kanji']]|={EL.rn(x) for x in r['readings'].split()}
rows=lambda k:[(k,x[0],x[8],x[3] or '',x[4],x[5],x[6] or '') for x in R.get(k,[])]+[(k,x[0],x[1],x[2] or '','',x[4],x[3] or '') for x in B.get(k,[])]
gy=lambda k:{EL.canon(x[6]) for x in R.get(k,[]) if x[6]}|{EL.canon(x[3]) for x in B.get(k,[]) if x[3]}
G=collections.defaultdict(set)
# 全ローマ字（日本人らしいとは限らない2語の名前）
JP=re.compile('[一-龥ぁ-んァ-ヶ]')
allr=[k for k in set(R) if k in F and not JP.search(F[k][0]) and len(re.split(r'[\s,]+',F[k][0].strip()))==2]
for k in set(R)|set(B):
    if k in F and JA.search(F[k][0]): 
        for g in gy(k): G[g].add(k)
mode=sys.argv[1]
sh=lambda k:(lambda q:f"{F[k][0]} {k}[{len(q)} {q[0][1][:7]}~{q[-1][1][:7]} {q[0][3][:12]}→{q[-1][3][:14]}]")(sorted(rows(k),key=lambda x:x[1]))
n=0
for k in allr:
    w=[EL.rn(x) for x in re.split(r'[\s,]+',unicodedata.normalize('NFKD',F[k][0])) if x]
    if len(w)!=2 or min(map(len,w))<2: continue
    c={}
    for g in gy(k):
        if g in('フリー','Other'): continue
        for e in G[g]:
            m=re.sub(r'[\s　]','',F[e][0])
            for i in range(1,4):
                a,b=m[:i],m[i:]
                if not b: continue
                for s,t in (w,w[::-1]):
                    if mode=='mei' and t in M.get(b,()) and s not in S.get(a,()) and len(t)>=4: c[e]=(a,b)
                    if mode=='sei' and s in S.get(a,()) and t not in M.get(b,()): c[e]=(a,b)
    c={e:v for e,v in c.items() if C.fits(rows(k),rows(e))}
    if 1<=len(c)<=2:
        rk=rows(k); keep={}
        for e,(a,b) in c.items():
            re_=rows(e); gap=min(abs(C.day(x[1])-C.day(y[1])) for x in rk for y in re_)
            if gap>500: continue
            bl=lambda z:{C.BELT.search(q[3])[1] for q in z if C.BELT.search(q[3])}
            X=S.get(a,()) if mode=='mei' else M.get(b,())
            sim=max([difflib.SequenceMatcher(None,u,v).ratio() for u in w for v in X] or [0])
            K2=sum(1 for q in rk+re_)
            keep[e]=(round(sim,2),gap,bool(bl(rk)&bl(re_)))
        keep={e:v for e,v in keep.items() if v[0]>=0.55 or not (S.get(c[e][0]) if mode=='mei' else M.get(c[e][1]))}
        if not keep: continue
        c=keep
        n+=1; print(sh(k),'||',' | '.join(str(c[e])+sh(e) for e in c))
print(n,file=sys.stderr)
