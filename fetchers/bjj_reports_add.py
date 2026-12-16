"""add.py file [--save]  行: eid|f1|g1|f2|g2|winner|method|time|division|label|rule|source"""
import sys,json,re,csv,unicodedata,collections,difflib
import os as _o; R=_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__)))
nz=lambda s: re.sub(r'[\s・･　=＝]','',unicodedata.normalize('NFKC',s or ''))
ev={e[0]:e for e in json.load(open(R+'/_site/data/events.json'))}; bo=json.load(open(R+'/_site/data/bouts.json'))
rd=lambda p:[l.rstrip('\n').split('\t') for l in open(R+'/data/bjj_reports/'+p)]
B=rd('bouts.tsv');E=rd('events.tsv');have=collections.Counter(r[0] for r in E)
mx=collections.Counter()
for r in B[1:]:
    if r[1].isdigit(): mx[r[0]]=max(mx[r[0]],int(r[1]))
upd={}
nb,ng,nm,ne,fx=[],[],[],[],[]
newk=collections.Counter((r[0],frozenset((nz(r[3]),nz(r[5]))),r[10]) for r in B[1:])
for l in open(sys.argv[1]):
    l=l.rstrip('\n')
    if not l or l[0]=='#': continue
    i,a,ga,b,gb,w,m,t,d,lb,ru,src=l.split('|')
    e=ev[i]; ex=[x for x in bo.get(i,[]) if {nz(x[2]),nz(x[4])}=={nz(a),nz(b)}]
    op=lambda v: 1 if re.search('オープン|無差別|アブソ',v or '') else 0
    ex=[x for x in ex if not d or not x[9] or op(str(x[9]))==op(d)]
    pd=json.load(open(R+'/_site/pd/%s.json'%i)) if __import__('os').path.exists(R+'/_site/pd/%s.json'%i) else []
    rk={nz(r[2]):r for r in pd if r[0]==d}; al={nz(r[2]) for r in pd}|{nz(x[k]) for x in bo.get(i,[]) for k in(2,4)}
    for x in(a,b):
        if nz(x) not in al: print('  名簿に無い',i,x,difflib.get_close_matches(nz(x),al,3,0.6))
    ra,rb=rk.get(nz(a)),rk.get(nz(b))
    if d and pd and not any(r[0]==d for r in pd): print('  区分が無い',i,d,[r[0] for r in pd if nz(r[2]) in(nz(a),nz(b))])
    if ra and rb and ra[1]!=rb[1] and w in'12' and (int(ra[1])<int(rb[1]))!=(w=='1'): print('!! 順位と逆',l,ra[1],rb[1])
    if ex:
        x=ex[0]; wn=x[2] if x[5]==1 else x[4] if x[5]==2 else ''
        ww=a if w=='1' else b if w=='2' else ''
        print('既にある',e[1],e[3],x[2],x[4],'勝',wn,'|',x[6],x[9],'| 新:',ww,m,'' if nz(wn)==nz(ww) else '★食い違い')
        if nz(wn)==nz(ww) and m and not x[6]: fx.append((i,x,m,t,src))
        continue
    if newk[(i,frozenset((nz(a),nz(b))),d)] and not (lb=='決勝' and any(r[0]==i and {nz(r[3]),nz(r[5])}=={nz(a),nz(b)} and r[10]==d for r in nb) and False):
        if m: upd[(i,frozenset((nz(a),nz(b))),d)]=(m,t)
        print('今回入れた',e[3],a,b,d); continue
    newk[(i,frozenset((nz(a),nz(b))),d+lb)]+=1
    mx[i]=max(mx[i],max([int(x[0]) for x in bo.get(i,[]) if str(x[0]).isdigit() and int(x[0])<900],default=0) if not mx[i] else mx[i])+1; n=str(mx[i])
    nb.append([i,n,'',a,'',b,w,m,'',t,d,'',ru or '柔術'])
    for x,g in((a,ga),(b,gb)):
        if g: ng.append([i,n,x,g,src])
    if lb: nm.append([e[1],a,b,d,lb])
    if not have[i]: have[i]=1; ne.append([i,e[2],e[1],e[3],e[4] or '',src])
    print('足す',e[1],e[3],a,b,w,m,d,lb)
print(len(nb),'試合',len(ne),'大会行',len(fx),'決まり手')
if '--save' in sys.argv:
    if upd:
        c=0
        for r in B[1:]:
            u=upd.get((r[0],frozenset((nz(r[3]),nz(r[5]))),r[10]))
            if u and not r[7]: r[7]=u[0]; r[9]=r[9] or u[1]; c+=1
        open(R+'/data/bjj_reports/bouts.tsv','w').write('\n'.join('\t'.join(r) for r in B)+'\n'); print('決まり手を書き足した',c)
    for p,rows in(('bouts.tsv',nb),('gyms.tsv',ng),('mats.tsv',nm),('events.tsv',ne)):
        with open(R+'/data/bjj_reports/'+p,'a') as f:
            for r in rows: f.write('\t'.join(r)+'\n')
    with open(R+'/data/fixes.tsv','a') as f:
        for i,x,m,t,src in fx: f.write('\t'.join([i,'name:%s %s'%(nz(x[2]),nz(x[4])),'method',m,src])+'\n')
