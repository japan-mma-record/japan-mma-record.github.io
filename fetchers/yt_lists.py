"""動画の説明文・DVD の収録内容などから書き写した「区分・回戦・A vs B」の表 → 勝者の分かる試合（作業G 12回目 2026-12-16）。
使い方：python3 fetchers/yt_lists.py 入力 出力 → 出力は python3 fetchers/bjj_reports_add.py 出力 [--save] で data/bjj_reports/ に足す。
入力：「=大会id,大会id|出典の住所|」の行のあとに「区分§回戦 TAB A TAB Aのジム TAB B TAB Bのジム」。大会が2日に分かれるときは id を並べる（合う方を選ぶ）。
勝者：あとの回戦にも出ている方、または公式の順位が上の方。両方が食い違うとき・分からないときは入れない。
ビルドしたあとの _site を見るので、先に build.py を動かす。「決勝の相手から」と出た名前は、読みが合うか目で確かめる（合わなければ入れない）。"""
import sys,re,json,unicodedata,collections,os
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N=lambda s: unicodedata.normalize('NFKC',s or '')
nz=lambda s: re.sub(r'[\s・･　=＝“”"\'’.]','',N(s)).lower().replace('髙','高').replace('﨑','崎').replace('澤','沢').replace('齋','斉').replace('齊','斉').replace('斎','斉').replace('邊','辺').replace('邉','辺').replace('濵','浜').replace('濱','浜').replace('廣','広').replace('國','国').replace('眞','真')
ev={e[0]:e for e in json.load(open(R+'/_site/data/events.json'))}; bo=json.load(open(R+'/_site/data/bouts.json'))
pod=lambda i: json.load(open(R+'/_site/pd/%s.json'%i)) if os.path.exists(R+'/_site/pd/%s.json'%i) else []
ids=collections.defaultdict(collections.Counter)
for L in bo.values():
    for x in L: ids[nz(x[2])][x[1]]+=1; ids[nz(x[4])][x[3]]+=1
for f in os.listdir(R+'/_site/pd'):
    try:
        for r in json.load(open(R+'/_site/pd/'+f)): ids[nz(r[2])][r[5]]+=1
    except Exception: pass
K=dict(zip('アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲンガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ','a i u e o ka ki ku ke ko sa si su se so ta ti tu te to na ni nu ne no ha hi hu he ho ma mi mu me mo ya yu yo ra ri ru re ro wa o n ga gi gu ge go za zi zu ze zo da di du de do ba bi bu be bo pa pi pu pe po b'.split()))
K.update(dict(zip('ァィゥェォャュョッー',['a','i','u','e','o','a','u','o','',''])))
def sk(s): # 子音の骨組み
    s=N(s); s=''.join(K.get(c,c) for c in s).lower()
    if re.search('[一-鿿ぁ-ん]',s): return set()
    o=set()
    for w in re.split(r'[^a-z]+',s.replace('・',' ').replace('=',' ')):
        pass
    T=[w for w in re.split(r'[^a-z]+',''.join(K.get(c,' ' if c in '・･= ' else c) for c in N(s)).lower()) if len(w)>2]
    for w in T:
        w=w.replace('ph','f').replace('sh','s').replace('ch','t').replace('th','t').replace('ts','t').replace('l','r').replace('v','b').replace('c','k').replace('q','k').replace('j','z').replace('w','').replace('x','k').replace('z','s').replace('f','h')
        o.add(re.sub(r'(.)\1+',r'\1',re.sub('[aeiouy]','',w)))
    return {x for x in o if len(x)>1}
def sim(a,b):
    if nz(a)==nz(b): return 3
    if set(ids[nz(a)])&set(ids[nz(b)]): return 3
    x,y=sk(N(a)),sk(N(b)); c=x&y
    return 2 if len(c)>=2 else 1 if c else 0
def part(t):
    t=N(t); f=bool(re.search('女子|Female|Women',t,re.I))
    b=''.join(k for k,p in(('白','白|White'),('青','青|Blue'),('紫','紫|Purple'),('茶','茶|Brown'),('黒','黒(?!茶)|Black'),('灰','灰|Gr[ae]y'),('オレンジ','オレンジ|Orange'),('黄','黄|Yellow'),('緑','緑|Green')) if re.search(p,t,re.I))
    a=re.search(r'(マスター|シニア|Master|Senior)\s*(\d?)',t,re.I); ag=''
    if a: ag={'master':'マスター','senior':'シニア'}.get(a[1].lower(),a[1])+(a[2] or '')
    elif re.search('プレミリン|ミリン|インファンティウ|インファント',t): ag=re.search(r'プレミリン|ミリン|インファンティウ|インファント\S*?(?=[白灰黄])',t)[0]
    elif re.search('ジュブナイル|Juvenile',t,re.I): ag='ジュブナイル'
    elif re.search('プレティーン|ジュニアティーン|Junior Teen',t,re.I): ag='ジュニアティーン'
    elif re.search('ティーン|Teen',t,re.I): ag='ティーン'
    else: ag='アダルト'
    w=''
    for k,p in(('ライトフェザー','ライトフェザー|プルーマ|Light ?Feather'),('ミディアムヘビー','ミディアムヘビー|メイオ ?[ペぺ]サード|Medium Heavy'),('スーパーヘビー','スーパーヘビー|スペルペサード|Super Heavy'),('ウルトラヘビー','ウルトラヘビー|ペサディ[シッ]+モ'),('ルースター','ルースター|ガロ|Rooster'),('フェザー','フェザー|ペナ|Feather'),('ライト','ライト|レーヴ[ィェ]|Light'),('ミドル','ミドル|メジオ|Middle'),('ヘビー','ヘビー|[ペぺ]サード|Heavy'),('オープンクラス','オープン|アブソ|無差別|Open|Absolute')):
        if re.search(p,t,re.I): w=k; break
    if not w:  # KGW
        m=re.search(r'[+＋]?\d+(?:\.\d+)?\s*kg',t,re.I); w=re.sub(r'\s','',m[0]).lower() if m else ''
    return f,ag,b,w
RN=lambda t:(lambda m:m[0] if m else '')(re.search(r'決勝戦?$|準々決勝|準決勝|[1-5]回戦|3位決定戦|Semi Final|Final|1st round|First Round',re.sub('決1回戦','1回戦',N(t).split('/')[0].strip().rstrip('戦')+('' )),re.I))
def rnd(t):
    t=N(t).split('§')[-1].split('/')[0]
    for p,k in(('準々決勝','準々決勝'),('準決勝|semi','準決勝'),(r'(\d)回戦',None),('first round|1st round','1回戦'),('決勝|final','決勝')):
        m=re.search(p,t,re.I)
        if m: return k or m[1]+'回戦'
    return '' 
ORD={'1回戦':1,'2回戦':2,'3回戦':3,'4回戦':4,'準々決勝':5,'準決勝':6,'決勝':9,'':0}
BAD=set();out=[];G=collections.OrderedDict()
for l in open(sys.argv[1]):
    l=l.rstrip('\n')
    if l.startswith('='): e,src=l[1:].split('|')[:2]; continue
    if not l or e[0]=='?': continue
    s,a,ga,b,gb=l.split('\t')
    if not a or not b or '?' in b: continue
    G.setdefault((e,src,part(s)),[]).append((rnd(s),a,ga,b,gb,s))
st=collections.Counter()
for (e,src,p),L in G.items():
    best=[]
    for i in e.split(','):
        D=collections.defaultdict(list)
        for r in pod(i): D[r[0]].append((r[2],r[1],r[5]))
        bd=collections.defaultdict(list)
        for x in bo.get(i,[]): bd[str(x[9])].append(x)
        for dv in set(D)|set(bd):
            q=part(dv)
            if q[0]!=p[0] or p[2] and not(set(p[2])&set(q[2])) and p[2]!=q[2] or q[3]!=p[3]: continue
            if not(q[1]==p[1] or q[1].rstrip('1234567')==p[1].rstrip('1234567') and (p[1][-1:] not in '1234567' or q[1][-1:] not in '1234567')): continue
            ro=[n for n,_,_ in D[dv]]+[n for x in bd[dv] for n in(x[2],x[4])]
            sc=sum(max([sim(y,n) for n in ro],default=0)>=2 for r in L for y in(r[1],r[3]))
            best.append((sc,i,dv,D[dv],bd[dv]))
    best.sort(key=lambda z:(-z[0],not z[3]))
    if not best and all(len(pod(i))<10 for i in e.split(',')) and p[2]:
        best=[(1,e.split(',')[0],('女子' if p[0] else '')+p[1]+p[2]+'帯 '+p[3]+('級' if p[3]!='オープンクラス' else ''),[],[])]
    if not best or best[0][0]==0 and len(best)!=1 or len(best)>1 and best[0][0]==best[1][0] and bool(best[0][3])==bool(best[1][3]):
        st['区分不明']+=len(L); print('? 区分',e,p,[(z[0],z[2]) for z in best[:3]],[(r[0],r[1],r[3]) for r in L]); continue
    sc,i,dv,D,bd=best[0]
    def can(y):
        c=sorted(((sim(y,n),n,rk) for n,rk,_ in D),key=lambda z:-z[0])
        if c and c[0][0]>=2 and (len(c)<2 or c[1][0]<c[0][0] or c[1][1]==c[0][1]): return c[0][1],int(c[0][2])
        c2=sorted(((sim(y,n),n) for x in bd for n in(x[2],x[4])),key=lambda z:-z[0])
        if c2 and c2[0][0]>=2: return c2[0][1],0
        return None,0
    r1=[n for n,k,_ in D if k=='1'];r2=[n for n,k,_ in D if k=='2']
    mp={}
    for r in L:
        for y in(r[1],r[3]): mp[y]=can(y)
    for r in L:   # 決勝の2人は1位と2位
        if r[0]=='決勝' and len(r1)==1 and len(r2)==1:
            a,b=r[1],r[3]
            for x,y in((a,b),(b,a)):
                if mp[x][1]in(1,2) and not mp[y][1] and sim(y,(r2 if mp[x][1]==1 else r1)[0])==0 and y not in('ヴァルマー・アルバカーキ','マユミ・ホドリゲス') and not(re.search('[一-鿿]',y)): print('  合わない',y,(r2 if mp[x][1]==1 else r1)[0]); BAD.add((i,dv,y)); continue
                if mp[x][1]in(1,2) and not mp[y][1]: mp[y]=((r2 if mp[x][1]==1 else r1)[0],3-mp[x][1]); print('  決勝の相手から',ev[i][3],dv,y,'=',mp[y][0])
    for r in L:
        rn,a,ga,b,gb,_=r; A,ka=mp[a];B,kb=mp[b]; A=A or a;B=B or b
        fx=lambda n,o: re.sub(r'\s','',N(n)) if re.search('[一-鿿]',o) and nz(n)==nz(o) else o if nz(n)==nz(o) else re.sub(r'\s','',N(o)) if re.search('[一-鿿]',o) and not re.search('[一-鿿]',n) else n
        A=fx(A,a);B=fx(B,b)
        ex=[x for x in bd if {1 if sim(A,n)>=2 or sim(a,n)>=2 else 2 if sim(B,n)>=2 or sim(b,n)>=2 else 0 for n in(x[2],x[4])}=={1,2}]
        w=0
        if rn=='決勝' and {ka,kb}=={1,2}: w=1 if ka==1 else 2
        else:
            la=any(ORD[q[0]]>ORD[rn] and a in(q[1],q[3]) for q in L); lb=any(ORD[q[0]]>ORD[rn] and b in(q[1],q[3]) for q in L)
            if la!=lb: w=1 if la else 2
            if ka and kb and ka!=kb and {ka,kb}!={3}:
                w2=1 if ka<kb else 2
                w=w2 if not w or w==w2 else 0
            elif (ka and not kb or kb and not ka) and D:
                w2=1 if ka else 2; w=w2 if not w or w==w2 else 0
        if ex: 
            wn=ex[0][2] if ex[0][5]==1 else ex[0][4]; ok=sim(wn,A if w==1 else B)>=2 if w else None; st['もうある '+str(ok)]+=1
            if ok is False: print('★',ev[i][3],dv,r[:4],ex[0][2:6])
            continue
        if (i,dv,a) in BAD or (i,dv,b) in BAD: continue
        if not w: st['勝者不明']+=1; print('? 勝者',ev[i][3],dv,rn,a,ka,b,kb); continue
        st['新']+=1
        ru='グラップリング' if re.search('グラップリング',dv) else '柔術'
        out.append('|'.join([i,A,ga,B,gb,str(w),'','',dv,rn,ru,src])); print('  新',ev[i][1],ev[i][3][:40],dv,rn,A,'('+a+')' if A!=a else '',ka,B,'('+b+')' if B!=b else '',kb,'勝',w)
print(st); open(sys.argv[2],'w').write('\n'.join(out)+'\n')
