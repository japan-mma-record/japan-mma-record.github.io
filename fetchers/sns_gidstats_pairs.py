"""gidstats の選手ページ（data/sns/gidstats.tsv）の SNS を、このサイトの試合と「試合の日（前後1日）と両方の選手の名前の組」で照らして、
SNS の無い選手ページの候補を出す（作業9 2026-12-30。調べもの用。自動では付けない。build のあとに実行。要 pykakasi）。
片仮名の名前はローマ字にして子音の並びで英字の名前と比べる（似た子音の短い名前は外れが多いので、出た行は目で見て data/sns/manual.tsv に書く）。
  TH=0.75 python3 fetchers/sns_gidstats_pairs.py lfa,cage_warriors,pfl 2025-01-01 > 候補.tsv   （団体のキー〔* で全部〕・この日から）
出力：選手番号・名前・gidstats の名前・X・Instagram・gidstats の住所・日・大会・近さ（両方の名前の近さの小さい方）・相手の名前の組・manual.tsv で同じアカウントを使っているページ。
gidstats の Instagram には別の人のものが混ざる（同じアカウントが2人以上の名前に付いている）ので、そういうアカウントは付けない。
"""
import json,csv,collections,datetime,os,sys,re,difflib,unicodedata
import pykakasi
K=pykakasi.kakasi()
csv.field_size_limit(10**9)
ev={e[0]:e for e in json.load(open('_site/data/events.json'))}
B=json.load(open('_site/data/bouts.json'))
cache={}
def has(fid):
    if fid in cache: return cache[fid]
    p='_site/pr/%s.json'%fid; r=('','')
    if os.path.exists(p):
        d=json.load(open(p))['p']; r=(d.get('x',''),d.get('ig',''))
    cache[fid]=r; return r
import functools
@functools.lru_cache(None)
def sk(s):
    s=unicodedata.normalize('NFKD',s)
    s=''.join(c for c in s if not unicodedata.combining(c))
    if re.search(r'[ァ-ヿ]',s):
        s=''.join(x['hepburn'] for x in K.convert(s))
    s=s.lower()
    for a,b in (('ph','f'),('th','s'),('ck','k'),('ch','c'),('sh','s'),('tsu','tu'),('l','r'),('v','b'),('c','k'),('q','k'),('x','ks'),('w','u'),('y','i'),('z','s'),('j','g'),('h','')):
        s=s.replace(a,b)
    s=re.sub(r'[^a-z]','',s)
    s=re.sub(r'[aeiou]+','',s)   # consonant skeleton
    s=re.sub(r'(.)\1+',r'\1',s)
    return s
def sim(a,b):
    a,b=sk(a),sk(b)
    if not a or not b: return 0
    return difflib.SequenceMatcher(None,a,b).ratio()
G=collections.defaultdict(list); name={}; rows=list(csv.DictReader(open('data/sns/gidstats.tsv'),delimiter='\t'))
for r in rows: name[r['url']]=r['name']
for r in rows:
    for f in (r['fights'] or '').split(';'):
        if ':' not in f: continue
        d,o=f.split(':',1)
        G[d].append((r['name'],r['x'],r['instagram'],name.get(o,o.split('/')[-1].replace('.html','').replace('_',' ')),r['url']))
used=collections.defaultdict(set)
for l in open('data/sns/manual.tsv'):
    p=l.rstrip('\n').split('\t')
    if len(p)>2:
        if p[1]: used['x',p[1].lower()].add(p[0])
        if p[2]: used['ig',p[2].lower()].add(p[0])
promos=set(sys.argv[1].split(',')); lo=sys.argv[2]
for eid,e in sorted(ev.items(),key=lambda x:x[1][1]):
    if (promos!={'*'} and e[2] not in promos) or e[1]<lo: continue
    bs=B.get(eid,[])
    need=[b for b in bs if (b[1] and not any(has(b[1]))) or (b[3] and not any(has(b[3])))]
    if not need: continue
    try: d0=datetime.date.fromisoformat(e[1])
    except ValueError: continue
    gs=[]
    for dd in (-1,0,1): gs+=G.get(str(d0+datetime.timedelta(dd)),[])
    if not gs: continue
    for b in need:
        sc=[]
        for g in gs:
            a1,a2=sim(b[2],g[0]),sim(b[4],g[3]); c1,c2=sim(b[2],g[3]),sim(b[4],g[0])
            s1=min(a1,a2); s2=min(c1,c2)
            sc.append((max(s1,s2),s1>=s2,g))
        sc.sort(key=lambda x:-x[0])
        if not sc or sc[0][0]<float(os.environ.get('TH','0.75')): continue
        best=sc[0]; second=[x for x in sc[1:] if {x[2][0],x[2][3]}!={best[2][0],best[2][3]}]
        if second and second[0][0]>best[0]-0.15: continue
        g=best[2]; me_is_A=best[1]
        for idx,nm in ((1,2),(3,4)):
            fid=b[idx]
            if not fid or any(has(fid)): continue
            Aname = g[0] if (idx==1)==me_is_A else g[3]
            # find gidstats entry for Aname with sns on this date
            cand=[x for x in gs if x[0]==Aname and (x[1] or x[2])]
            if not cand: continue
            c=cand[0]
            print('\t'.join([fid,b[nm],Aname,c[1],c[2],c[4],e[1],e[3],'%.2f'%best[0],'opp='+(b[4] if idx==1 else b[2])+'~'+(g[3] if Aname==g[0] else g[0]),'usedX='+','.join(used.get(('x',c[1].lower()),())) if c[1] else '','usedIG='+','.join(used.get(('ig',c[2].lower()),())) if c[2] else '']))
