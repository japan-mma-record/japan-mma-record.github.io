"""フルフォース・チャンネルの説明文（区分 → 00:00 回戦 A vs B）→ 勝者の分かる試合。 ff.py out json..."""
import sys,json,re,os,unicodedata,collections,difflib
import os as _o; R=_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__)))
N=lambda s: unicodedata.normalize('NFKC',s or '')
nz=lambda s: re.sub(r'[\s・･　=＝]','',N(s)).replace('髙','高').replace('﨑','崎').replace('澤','沢').replace('齋','斉').replace('齊','斉').replace('斎','斉').replace('邊','辺').replace('邉','辺').replace('濵','浜').replace('濱','浜').replace('廣','広').replace('國','国').replace('眞','真')
ev={e[0]:e for e in json.load(open(R+'/_site/data/events.json'))}; bo=json.load(open(R+'/_site/data/bouts.json'))
pod=lambda i: json.load(open(R+'/_site/pd/%s.json'%i)) if os.path.exists(R+'/_site/pd/%s.json'%i) else []
EVS=[('第17回全日本柔術','j5f7c42e2'),('フルフォースカップ01','j1a14d4dd'),('フルフォースカップ02','jf5635bd4'),('フルフォースカップ03','jdf0f5def'),('フルフォースカップ04','j4f431ddb'),('フルフォースカップ05','j8742bb2d'),
('全日本マスターオープン2017','j4bc275bc'),('全日本マスターオープン2018','j6507909b'),('全日本マスターオープン2019','jb6a103cd'),('全日本マスター2017','j6bfae162'),('全日本マスター2019','j7a44b099'),('全日本マスター2020','j17d81a73'),('全日本マスター柔術2021','e08544'),
('全日本ブラジリアン柔術選手権2020','j7458d315'),('全日本ブラジリアン柔術選手権2021','jed121736'),('全日本柔術2021','jed121736'),('全日本柔術2019','jb3af3764'),('全日本選手権2017','jad5c015d'),('全日本選手権2018','j85a0edfa'),('全日本選手権2016','j5f7c42e2'),
('全日本オープン2019','j84ca8e8c'),('全日本ノーギ2019','j504350ca'),('全日本ノーギ柔術2021','jede04d39'),('GROUND IMPACT SOUTH 2017','jcc7c7825'),('GroundImpact2021WEST','e08541'),('関西柔術選手権2021','jf07df865'),('フルッタフルッタカップ2020','ja829eaa0'),
('アジア柔術選手権2016','jead54e2f'),('修斗杯柔術選手権2019関東','je9b8945d'),('修斗杯柔術選手権2019関西','jd7130301'),('修斗杯柔術選手権2019四国','j3a49f2a5'),('西日本選手権2017','j6b313ba8'),('西日本マスター2018','j63d0c1cb'),('西日本マスター2017','j148bba61'),('九州柔術選手権2017','j0c7e55e8'),('東京国際2016','jc1e0c10c'),
('東日本選手権2018','j13bafe77'),('東日本選手権2021','j7a1a7be1'),('関西選手権2017','j47798768'),('関西選手権2016','j29d4c937'),('2017柔術新聞杯マスター','jc35db805'),('2017柔術新聞杯','j03e63376'),('GI SOUTH 2018','j4378b453'),('GI WEST 2018','jb2f6d610'),('GI EAST 2018','jb6d9cb2f'),('関西オープン2017','jec00d50a'),('関西柔術オープン2019','j9c411a89'),('大阪国際2018','j81cea1b1'),('四国選手権2017','ja151891a'),('GROUND IMPACT WEST 2017','jd9a07ef4'),('GROUND IMPACT WEST JAPAN 2016','jc5be2891'),('GROUND IMPACT WEST OPEN 2016','jc5be2891'),
('西日本柔術選手権2021','e08543'),('西日本オープン2019','j1f5aec7f'),('愛知国際2018','j98b9ffe8'),('デラヒーバ杯2016','j77211853'),('東日本マスター2017','j2d2a2f31'),('中部柔術選手権2021','j1d822909'),('令和杯柔術選手権2019','j2745bd69'),('西日本新人選手権2017','j85f0e32c'),('WEST JAPAN 2015','jf272c0bb'),('GROUND IMPACT 2015',''),('DUMAU関西 2016.4.3','j74925388'),('KBJJA BJJ PRO JAPAN','j845d39ce'),('2016.3.13 台東リバーサイド','j750af4a0'),('GI NORTH','j85bd0adb')]
def find_ev(t):
    T=N(t)
    for k,i in EVS:
        if N(k) in T: return i or '?'+k
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
W=[('ライトフェザー','ライトフェザー'),('ミディアムヘビー','ミディアムヘビー'),('スーパーヘビー','スーパーヘビー'),('ウルトラヘビー','ウルトラヘビー'),('ルースター','ルースター'),('フェザー','フェザー'),('ライト','ライト'),('ミドル','ミドル'),('ヘビー','ヘビー'),('オープンクラス','オープン|アブソ|無差別')]
DV=re.compile(r'^[◎□■●・\s]*((?:NO-?GI|ノーギ)?\s*(?:女子)?\s*(?:アダルト|マスター\s*[1-7]?|シニア\s*\d?|ジュブナイル|ジュニア\d?|ティーン\d?|ピーウィー\d?|ジュベニウ)[^\d:vs]{0,26}?(?:級|クラス|ヘビー|オープン|ライト|フェザー))\s*(?:決勝|ワンマッチ.*)?$',re.I)
def key(d):
    d=N(d); w=next((k for k,p in W if re.search(p,d)),''); b=''.join(x for x in '白灰黄緑青紫茶黒' if x in re.sub('[^白灰黄緑青紫茶黒]','',d)); m=re.search(r'マスター\s*(\d)|アダルト|ジュブナイル|マスター',d)
    lv=next((x for x in('エキスパート','アドバンス','ビギナー') if x in d),'')
    return (('女' if '女子' in d else '')+(m[0].replace(' ','') if m else ''),b,lv,w)
RD=['1回戦','2回戦','3回戦','4回戦','5回戦','準々決勝','準決勝','決勝']
M=re.compile(r'^\s*(?:(?:[\dx]+:)?[\dx]+:[\dx]+)\s*(?:(\d)\s*回戦|(準\s*々\s*決\s*勝|準\s*決\s*勝|3位決定戦|決\s*勝(?:戦)?|ワンマッチ決勝|ワンマッチ)|[A-Za-z0-9ブロックリーグ戦]*)?\s*(.*?)\s*(?:vs\.?|VS\.?|ｖｓ)\s*(.+?)\s*$')
UN=[];MAP=[];GYD=collections.defaultdict(dict);seen2=set();out=[];log=collections.Counter();unk=collections.Counter()
D=collections.defaultdict(dict) # (ev,divkey)->{(round,frozenset)}:(a,b,vid,titleplayer)
for f in sys.argv[2:]:
    for l in open(f):
        d=json.loads(l); t=N(d.get('title') or ''); ds=N(d.get('desc') or '')
        if not ds: continue
        i=find_ev(t) or find_ev(ds)
        if not i or i[0]=='?': unk[(i or t)[:60]]+=1; continue
        pl=re.sub(r'【.*?】','',t).strip(); m=re.match(r'^([^\s].*?)\s+(?:NO-?GI|女子|アダルト|マスター|ジュ|ティーン|ピー)',pl); pl=m[1] if m and not re.match('女子|アダルト|マスター|NO',m[1]) else ''
        m=re.search(r'((?:NO-?GI\s*)?(?:女子)?\s*(?:アダルト|マスター\d?)[^\s&]*(?:\s*[^\s&]*(?:級|クラス))?)',t); cur=m[1] if m else ''; pend=''
        tv=re.search(r'】\s*(.+?)\s+vs\s+(.+?)\s*(?:【.*)?$',t) or re.match(r'^(.+?)\s+vs\s+(.+?)【',t)
        for q in re.finditer(r'(?m)^\s*([^\n（(※]{2,14}?)\s*[（(]([^）)\n]{2,30})[）)]\s*$',ds): GYD[i][nz(q[1])]=q[2]
        if tv and not any(M.match(x.strip()) for x in ds.split('\n')):
            for x in ds.split('\n'):
                pm=re.match(r'^\s*(?:[\dx]+:[\dx]+\s+)?[◎□■●]?\s*(.{4,30}?(?:級|クラス))\s*(決\s*勝|準\s*決\s*勝|\d回戦)(?:戦)?\s*$',x)
                if pm: r=re.sub(r'\s','',pm[2]); D[i,key(pm[1])].setdefault((r,frozenset((nz(tv[1]),nz(tv[2])))),(tv[1],tv[2],d['id'],r))
            log['1試合の動画']+=1; continue
        for x in ds.split('\n'):
            x=x.strip()
            pm=re.match(r'^[◎□■●]?\s*(.{4,30}?(?:級|クラス))\s*(決\s*勝|準\s*決\s*勝|\d回戦)(?:戦)?$',x)
            if pm: cur=pm[1]; pend=re.sub(r'\s','',pm[2]); continue
            mm=M.match(x)
            if not mm and pend and re.search(r'.{2,}\s+vs\.?\s+.{2,}',x) and len(x)<90:
                a,b=re.split(r'\s+vs\.?\s+',x,maxsplit=1); cl=lambda n: re.sub(r'[※(（].*','',n).strip()
                D[i,key(cur)].setdefault((pend,frozenset((nz(cl(a)),nz(cl(b))))),(cl(a),cl(b),d['id'],pend)); pend=''; continue
            if mm:
                r=(mm[1]+'回戦') if mm[1] else re.sub(r'\s','',mm[2] or ''); r=r.replace('決勝戦','決勝'); r='決勝' if r=='ワンマッチ決勝' else r
                a,b=mm[3].strip(),mm[4].strip()
                if not a: a=pl
                if re.search(r'不戦|棄権|欠場',b): log['不戦']+=1; continue
                a=re.sub(r'[※(（].*','',a).strip(); b=re.sub(r'[※(（].*','',b).strip()
                if not a or not b or not cur: log['名前/区分なし']+=1; continue
                D[i,key(cur)].setdefault((r,frozenset((nz(a),nz(b)))),(a,b,d['id'],r))
            else:
                q=re.sub(r'^[◎□■●・\s]+','',x)
                if len(q)<34 and re.search(r'(帯|エキスパート|アドバンス|ビギナー).*(級|クラス)$|(級|オープンクラス)$',q) and not re.search('選手権|大会',q): cur=q
        log['動画']+=1
print(log,unk.most_common(12),file=sys.stderr)
ENT=collections.defaultdict(dict); EG=collections.defaultdict(dict)
import csv,datetime
for r in csv.DictReader(open(R+'/data/jbjjf_entries/entrants.tsv',encoding='utf-8'),delimiter='	'):
    ENT[r['date'],key(r['division'])][nz(r['name'])]=r['name']; EG[r['date']].setdefault(nz(r['name']),r['gym'])
KT=dict(zip('アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲンガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ','a i u e o ka ki ku ke ko sa shi su se so ta chi tsu te to na ni nu ne no ha hi fu he ho ma mi mu me mo ya yu yo ra ri ru re ro wa o n ga gi gu ge go za ji zu ze zo da ji zu de do ba bi bu be bo pa pi pu pe po v'.split()))
SM=dict(zip('ァィゥェォャュョ',['a','i','u','e','o','ya','yu','yo']))
def k2r(n):
    o=''
    for c in n:
        if c in SM: o=re.sub('[aiueo]$','',o)+SM[c]
        elif c in 'ーッ': pass
        else: o+=KT.get(c,c)
    return o
def sk(x): # 子音だけのならび
    x=re.sub('[^a-z]','',x.lower()); x=x.replace('ph','f').replace('th','t').replace('sh','s').replace('ch','t').replace('ts','t').replace('ck','k').replace('c','k').replace('q','k').replace('v','b').replace('l','r').replace('j','z').replace('x','s').replace('w','').replace('y','').replace('h','')
    return re.sub(r'(.)\1+',r'\1',re.sub('[aiueo]','',x))
def kana_off(n,cands):
    if not re.fullmatch('[ァ-ヶーヴ]+',n): return n
    a=sk(k2r(n)); L=[]
    for c in cands:
        if re.fullmatch(r"[A-Za-z.'\-]+",c):
            # 名の一部だけのこともあるので、語の並べ替えは見ない
            L.append((difflib.SequenceMatcher(None,a,sk(c)).ratio(),c))
    L.sort(reverse=True)
    if L and L[0][0]>=0.8 and (len(L)<2 or L[1][0]<0.65): return L[0][1]
    return n
C=collections.Counter()
for (i,k),ms in D.items():
    e=ev[i]; P=pod(i); dvs={r[0] for r in P if key(r[0])==k}
    if not dvs and e[2]=='jiujitsu_shinbun' and k[3] and k[1]: dvs={('女子' if k[0][0]=='女' else '')+k[0].replace('女','')+k[1]+'帯 '+k[3]+('' if k[3]=='オープンクラス' else '級')}
    if len(dvs)!=1: C['区分が決まらない']+=len(ms); print('  ?',e[3],k,dvs,len(ms),file=sys.stderr); continue
    dv=dvs.pop(); rk={nz(r[2]):r for r in P if r[0]==dv}
    sb=[b for b in bo.get(i) or [] if b[9]==dv or key(str(b[9]))==k]
    nm={n:r[2] for n,r in rk.items()}; gy={n:r[3] for n,r in rk.items()}
    for b in bo.get(i) or []:
        for x,g in((2,16),(4,17)): nm.setdefault(nz(b[x]),b[x]); gy.setdefault(nz(b[x]),b[g] if len(b)>g else '')
    for r in P: nm.setdefault(nz(r[2]),r[2]); gy.setdefault(nz(r[2]),r[3])
    en=ENT.get((e[1],k),{})
    for n,v in en.items(): nm.setdefault(n,v)
    for n,g in EG.get(e[1],{}).items():
        if not gy.get(n): gy[n]=g
    for n,g in GYD[i].items():
        if not gy.get(n): gy[n]=g
    allk=set(rk)|set(en)
    lim=lambda n: n if n in allk else (lambda c: c[0] if len(c)==1 else n)(difflib.get_close_matches(n,list(allk),2,0.75 if en else 0.82))
    MS=[]
    for (r,_),(a,b,v,_) in ms.items(): MS.append((r,kana_off(lim(nz(a)),allk),kana_off(lim(nz(b)),allk),a,b,v))
    mp={}
    for r,a,b,*_ in MS:
        if r!='決勝': continue
        for x,y in((a,b),(b,a)):
            if x in rk and y not in rk and rk[x][1] in'12' and re.fullmatch('[ァ-ヶーヴ]+',y):
                o=[n for n,q in rk.items() if q[1]==('2' if rk[x][1]=='1' else '1')]
                if len(o)==1 and re.search('[A-Za-z]{3}',o[0]): mp[y]=o[0]; MAP.append((e[3],dv,y,o[0]))
    MS=[(r,mp.get(a,a),mp.get(b,b),oa,ob,v) for r,a,b,oa,ob,v in MS]
    # 出てくる回戦（動画＋サイトの試合）
    ap=collections.defaultdict(set)
    for r,a,b,*_ in MS:
        if r in RD: ap[a].add(RD.index(r)); ap[b].add(RD.index(r))
    for b in sb:
        lb=str(b[15]).split('・')[-1]
        if lb in RD: ap[nz(b[2])].add(RD.index(lb)); ap[nz(b[4])].add(RD.index(lb))
    for r,a,b,oa,ob,v in MS:
        if a==b: continue
        w=None; ra,rb=rk.get(a),rk.get(b)
        if r=='決勝':
            if ra and rb and {ra[1],rb[1]}=={'1','2'}: w=1 if ra[1]=='1' else 2
            elif ra and not rb and ra[1] in'12' and not any(q[1]==('2' if ra[1]=='1' else '1') for q in rk.values()): w=1 if ra[1]=='1' else 2
            elif rb and not ra and rb[1] in'12' and not any(q[1]==('2' if rb[1]=='1' else '1') for q in rk.values()): w=2 if rb[1]=='1' else 1
        elif r=='3位決定戦':
            if ra and not rb and ra[1]=='3': w=1
            elif rb and not ra and rb[1]=='3': w=2
        elif r in RD:
            n=RD.index(r); la,lb=max(ap[a])>n,max(ap[b])>n
            if la!=lb: w=1 if la else 2
            elif not la and ra and not rb and ra[1]!='3': w=1
            elif not la and rb and not ra and rb[1]!='3': w=2
            if w and ra and rb and ra[1]!=rb[1] and (int(ra[1])<int(rb[1]))!=(w==1): C['順位と逆']+=1; print('  逆',e[3],dv,r,oa,ob,ra[1],rb[1],file=sys.stderr); w=None
            # 負けた側が上の順位・勝った側が順位なしは おかしい
            if w:
                l=rb if w==1 else ra; wi=ra if w==1 else rb
                if l and l[1] in'12' and not wi and r!='決勝': w=None; C['順位とおかしい']+=1
        if not w:
            
            if any({nz(b2[2]),nz(b2[4])}=={a,b} and (b2[9]==dv or key(str(b2[9]))==k) for b2 in bo.get(i) or []): C['もうある（動画では決まらず）']+=1; continue
            C['勝者が決まらない']+=1; UN.append((e[3],dv,r,oa,ra and ra[1],sorted(ap[a]),ob,rb and rb[1],sorted(ap[b]))); continue
        ex=[b2 for b2 in bo.get(i) or [] if {nz(b2[2]),nz(b2[4])}=={a,b} and (b2[9]==dv or key(str(b2[9]))==k)]
        if ex:
            x=ex[0]; wn=nz(x[2]) if x[5]==1 else nz(x[4]) if x[5]==2 else ''
            C['もうある（勝者同じ）' if wn==(a if w==1 else b) else 'もうある★違う']+=1
            if wn!=(a if w==1 else b): print('  ★',e[3],dv,r,oa,ob,w,wn,file=sys.stderr)
            continue
        C['新']+=1
        key2=(i,frozenset((a,b)),dv)
        if key2 in seen2: C['新']-=1; continue
        seen2.add(key2)
        A=(nm.get(a,re.sub(r'(?<=[一-鿿])\s+(?=[一-鿿])','',oa)),gy.get(a,'')); Bq=(nm.get(b,re.sub(r'(?<=[一-鿿])\s+(?=[一-鿿])','',ob)),gy.get(b,'')); 
        if w==2: A,Bq=Bq,A
        out.append('|'.join([i,A[0],A[1] or '',Bq[0],Bq[1] or '','1','','',dv,r,'','https://www.youtube.com/watch?v='+v]))
print(C,file=sys.stderr)
open(sys.argv[1],'w').write('\n'.join(out)+'\n')
json.dump(UN,open(sys.argv[1]+'.un','w'),ensure_ascii=False)

for m in MAP: print('   写した',*m)
