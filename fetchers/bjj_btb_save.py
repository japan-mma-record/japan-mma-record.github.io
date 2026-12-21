"""bjj_btb_match.py の結果を data/bjj_reports と data/fixes.tsv に入れる（手で動かす。作業3 2026-12-21）。
使い方：python3 fetchers/bjj_btb_save.py 候補.txt.m 外す.txt 足す.txt 新しい大会.txt [--save]（ファイルは絶対パス）
外す：勝者の正規表現|敗者の正規表現|区分や大会番号の正規表現（省いてよい）
足す：大会番号|勝者|所属|敗者|所属|区分|決まり手|時間|回戦|記事番号（回戦が「別」なら、同じ2人の2つ目の試合として足す）
新しい大会：@しるし|団体|日付|大会名|会場
順位と逆の試合・勝者が食い違う試合は「!!」と出して入れない。
"""
import sys,re,json,os,csv,collections
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
bo=json.load(open('_site/data/bouts.json')); ev={e[0]:e for e in json.load(open('_site/data/events.json'))}
nz=lambda s:re.sub(r'[\s・]','',s)
rj=[l.rstrip('\n').split('|') for l in open(sys.argv[2]) if l.strip()]
rows=[]
for l in open(sys.argv[1]):
    e,a,b,d,m,t,lb,aid,fl,w,s=l.rstrip('\n').split('|')
    if any(re.search(x[0],w) and re.search(x[1],s) and (len(x)<3 or re.search(x[2],d+e)) for x in rj): continue
    rows.append((e,a,'',b,'',d,m,t,lb,aid,0))
for l in open(sys.argv[3]):
    if l.strip(): rows.append(tuple(l.rstrip('\n').split('|'))+(1,))   # e|勝|所属|敗|所属|区分|決まり手|時間|回戦|記事
import hashlib
NE={}
for l in open(sys.argv[4]):
    k,pr,d,n,v=l.rstrip('\n').split('|'); i='j'+hashlib.md5(f'{pr}|{d}|{n}'.encode()).hexdigest()[:8]; NE[k]=i; ev.setdefault(i,[i,d,pr,n,v])
rows=[(NE.get(r[0],r[0]),)+r[1:] for r in rows]
B=[l.rstrip('\n').split('\t') for l in open('data/bjj_reports/bouts.tsv')]; have={l.split('\t')[0] for l in open('data/bjj_reports/events.tsv')}
FX={tuple(l.split('\t')[:3]) for l in open('data/fixes.tsv')}
mx=collections.Counter()
for r in B[1:]:
    if r[1].isdigit(): mx[r[0]]=max(mx[r[0]],int(r[1]))
o={k:[] for k in('bouts','gyms','mats','events','fixes')}; same=0; used=set()
for e,a,ga,b,gb,d,m,t,lb,aid,new in rows:
    src='https://btbrasil.livedoor.biz/archives/%s.html'%aid
    p='_site/pd/%s.json'%e; pd=json.load(open(p)) if os.path.exists(p) else []
    rk={nz(r[2]):r for r in pd if r[0]==d}; ra,rb=rk.get(nz(a)),rk.get(nz(b))
    if a==b: print('!!同じ人',e,a,d); continue
    if ra and rb and int(ra[1])>=int(rb[1]): print('!!順位',e,a,b,d,ra[1],rb[1]); continue
    ex=[x for x in bo.get(e,[]) if {nz(x[2]),nz(x[4])}=={nz(a),nz(b)} and x[9]==d and (e,x[0]) not in used]
    if ex and not (new and lb=='別'):
        x=ex[0]; used.add((e,x[0])); wn=x[2] if x[5]==1 else x[4]
        if nz(wn)!=nz(a): print('!!勝者が逆',e,a,b,d); continue
        if m and not x[6] and (e,str(x[0]),'method') not in FX:
            o['fixes'].append([e,str(x[0]),'method',m,src]); print('決',ev[e][1],a,b,d,m,t)
            if t and not x[8]: o['fixes'].append([e,str(x[0]),'time',t,src])
        else: same+=1
        continue
    if not mx[e]: mx[e]=max([int(x[0]) for x in bo.get(e,[]) if str(x[0]).isdigit() and int(x[0])<900],default=0)
    else: mx[e]=max([mx[e]]+[int(x[0]) for x in bo.get(e,[]) if str(x[0]).isdigit() and int(x[0])<900])
    mx[e]+=1; n=str(mx[e]); lb='' if lb=='別' else lb
    o['bouts'].append([e,n,'',a,'',b,'draw' if m=='引き分け' else '1',m,'',t,d,'','グラップリング' if re.search(r'NO-?GI|ノーギ',ev[e][3],re.I) and e not in('x',) else '柔術'])
    G={nz(r[2]):r[3] for r in pd}
    for x,g in((a,ga),(b,gb)):
        g=g or G.get(nz(x),'')
        if g: o['gyms'].append([e,n,x,g,src])
    if lb: o['mats'].append([ev[e][1],a,b,d,lb])
    if e not in have: have.add(e); x=ev[e]; o['events'].append([e,x[2],x[1],x[3],x[4] or '',src])
    print('足',ev[e][1],a,'>',b,d,m,t,lb)
print({k:len(v) for k,v in o.items()},'変わらず',same)
if '--save' in sys.argv:
    for k,v in o.items():
        f='data/fixes.tsv' if k=='fixes' else 'data/bjj_reports/%s.tsv'%k
        with open(f,'a') as h:
            for r in v: h.write('\t'.join(r)+'\n')
