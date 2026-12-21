"""ブラジルブログのレポートの試合を、サイトの大会の名簿（ローマ字）と突き合わせる（手で動かす。作業3 2026-12-21）。
使い方：python3 build.py のあと python3 fetchers/bjj_btb_match.py 候補.txt（絶対パス）
候補の行：大会番号|勝者|敗者|区分（正規表現）|決まり手|時間|回戦|記事番号 。勝者・敗者に 1st・2nd と書くと公式の1位・2位。
「??」の付いた行は名前が似ていないので必ず目で確かめる。結果は 候補.txt.m に出る → bjj_btb_save.py へ。
"""
import json,re,sys,difflib,pykakasi,os,unicodedata,itertools
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
K=pykakasi.kakasi(); bo=json.load(open('_site/data/bouts.json'))
def rom(n):
    n=unicodedata.normalize('NFKC',n); s=' '.join(x['hepburn'] for x in K.convert(re.sub('[・･]',' ',n))) if re.search('[ぁ-鿿]',n) else n
    s=unicodedata.normalize('NFD',s.lower()); s=re.sub('[^a-z ]','',s)
    for a,b in(('l','r'),('v','b'),('ck','k'),('ph','f'),('th','t'),('x','sh'),('c','k'),('kh','ch'),('ou','o'),('oo','o'),('uu','u'),('oh','o'),('aa','a')): s=s.replace(a,b)
    return s.split()
def sim(a,b):
    if a==b: return 1
    A,B=rom(a),rom(b)
    j=lambda x:''.join(x)
    best=0
    for p in (itertools.permutations(B) if len(B)<4 else [B]):
        best=max(best,difflib.SequenceMatcher(None,j(A),j(p)).ratio())
    if len(B)>2: 
        for c in itertools.permutations(B,2): best=max(best,difflib.SequenceMatcher(None,j(A),j(c)).ratio()-.05)
    return best
out=open(sys.argv[1]+'.m','w')
for l in open(sys.argv[1]):
    evs,w,s,dv,m,t,lb,aid=l.rstrip('\n').split('|'); R=[]
    for e in evs.split(','):
        p='_site/pd/%s.json'%e; pd=json.load(open(p)) if os.path.exists(p) else []
        rows=[(r[0],int(r[1]) if str(r[1]).isdigit() else 9,r[2],r[3]) for r in pd]
        for b in bo.get(e,[]): rows+=[(b[9],0,b[2],b[16] if len(b)>16 else ''),(b[9],0,b[4],b[17] if len(b)>17 else '')]
        rows=[r for r in rows if re.search(dv,r[0].split(' ')[0]+' '+' '.join(r[0].split(' ')[1:]))]
        for d in sorted({r[0] for r in rows}):
            D=[r for r in rows if r[0]==d]
            def f(n):
                if n in('1st','2nd'): return max([(0.99,r) for r in D if r[1]==int(n[0])],default=(0,None))
                return max([(sim(n,r[2]),r) for r in D],key=lambda x:(x[0],x[1][1]),default=(0,None))
            a,b=f(w),f(s); R.append((a[0]+b[0],e,d,a,b))
    R.sort(key=lambda x:-x[0]); 
    if not R: print('×区分なし',l.strip()); continue
    _,e,d,a,b=R[0]; na,nb_=a[1][2],b[1][2]
    ex=[x for x in bo.get(e,[]) if {x[2],x[4]}=={na,nb_} and x[9]==d]
    fl='' if min(a[0],b[0])>=.75 else '??'
    xx=' | '.join(f"既:{x[2] if x[5]==1 else x[4]}勝 {x[6]} {x[15]}" for x in ex)
    print(f"{fl}{w}→{na}({a[1][1]},{a[0]:.2f}) / {s}→{nb_}({b[1][1]},{b[0]:.2f}) [{d}] {m} {t} {lb} {xx}")
    out.write('|'.join([e,na,nb_,d,m,t,lb,aid,fl,w,s])+'\n')
