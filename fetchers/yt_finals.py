"""決勝の動画の題名 → 公式の優勝・準優勝がはっきりしている区分の決勝の試合（作業G。動画が、決勝が行われた証拠）。 yt_finals.py out tsv...（ytsearch.yml の出力）。out は bjj_reports_add.py の形"""
import sys,json,re,os,unicodedata,collections,datetime
import os as _o; R=_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__)))
N=lambda s: unicodedata.normalize('NFKC',s or '')
nz=lambda s: re.sub(r'[\s・･　=＝]','',N(s))
site=json.load(open(R+'/data/site.json')); bjj=set(site['bjj_promotions'])
EV=[e for e in json.load(open(R+'/_site/data/events.json')) if e[2] in bjj and len(e[1])==10]; bo=json.load(open(R+'/_site/data/bouts.json'))
byd=collections.defaultdict(list)
for e in EV: byd[e[1]].append(e)
F={f[0]:f for f in json.load(open(R+'/_site/data/fighters.json'))} if isinstance(json.load(open(R+'/_site/data/fighters.json')),list) else {}
W=[('ライトフェザー','ライトフェザー|プルーマ|light[- ]?feather'),('ミディアムヘビー','ミディアムヘビー|メイオペサード|メオペサード|medium[- ]?heavy'),('スーパーヘビー','スーパーヘビー|スーペルペサード|スーパーペサード|super[- ]?heavy'),('ウルトラヘビー','ウルトラヘビー|ペサディシモ|ペサディッシモ|ultra[- ]?heavy'),('ルースター','ルースター|ガロ|rooster'),('フェザー','フェザー|ペナ|feather'),('ライト','ライト|レーヴィ|レービィ|レーヴェ|light'),('ミドル','ミドル|メジオ|middle'),('ヘビー','ヘビー|ペサード|heavy'),('オープンクラス','アブソルート|アブソリュート|アブソ|無差別|オープンクラス|オープン級|open ?(?:class|weight)|absolute')]
def weight(t):
    for k,p in W:
        if re.search(p,t,re.I): return k
B=[('白','白帯|white'),('青','青帯|blue'),('紫','紫帯|purple'),('茶','茶帯|brown'),('黒','黒帯|black'),('灰','灰'),('黄','黄'),('緑','緑'),('オレンジ','オレンジ|橙')]
def belts(t): return {k for k,p in B if re.search(p,t,re.I)}
def age(t):
    m=re.search(r'(?:マスター|master)\s*([1-7])',t,re.I)
    if m: return 'マスター'+m[1]
    m=re.search(r'(?:シニア|senior)\s*([1-5])',t,re.I)
    if m: return 'シニア'+m[1]
    if re.search(r'アダルト|adult',t,re.I): return 'アダルト'
    if re.search(r'マスター(?!ズ|&|＆|オープン|柔術|シニア)|master(?!s)',t,re.I): return 'マスター'
    if re.search(r'ジュブナイル|juvenile',t,re.I): return 'ジュブナイル'
    for k in('ピーウィー','ジュニアティーン','ジュニア','ティーン','マイティ','インファンティウ'):
        if k in t: return k
def dates(t):
    o=[]
    for p in(r'(20[0-2]\d)\s*[./・年\-]\s*(\d{1,2})\s*[./・月\-]\s*(\d{1,2})',r'(?<!\d)(20[0-2]\d)([01]\d)([0-3]\d)(?!\d)',r'(20[0-2]\d)\s+(\d{1,2})/(\d{1,2})',r'(?<!\d)([01]\d)([01]\d)([0-3]\d)(?!\d)'):
        for m in re.finditer(p,t):
            y=int(m[1]); y+=2000 if y<100 else 0
            try: o.append(datetime.date(y,int(m[2]),int(m[3])))
            except ValueError: pass
        if o: return o[:1]
    return o
STOP=re.compile(r'準々?決|3位|semi|quarter|同門|不戦|サッカー|野球|柔道|バスケ|バドミントン|ラグビー|アマ修斗|パンクラス',re.I)
def kw(n): # 大会名の特徴語
    n=nz(n).upper(); s=set()
    for k in('全日本マスター','全日本','東日本','西日本','関東','関西','九州','北海道','東北','中国','四国','中部','沖縄','東京国際','大阪国際','広島国際','福岡国際','札幌国際','愛知国際','デラヒーバ','ブルテリア','ヒクソン','新人','ノービス','フレッシュマン','キッズ','DUMAU','GROUNDIMPACT','柔術FIGHTERS','ホーウス','リバーサル','ノーギ','チーム','オープン','選手権','ラスコン','FULLFORCE','フルッタ','修斗杯','新聞杯','群馬','千葉','マスター','白帯カーニバル','GI','IFPROJECT'):
        if k in n: s.add(k)
    return s
pdc={}
def pod(i):
    if i not in pdc:
        p=R+'/_site/pd/%s.json'%i; pdc[i]=json.load(open(p)) if os.path.exists(p) else []
    return pdc[i]
NG=[]; done=set(); rej=collections.Counter(); out=[]
for f in sys.argv[2:]:
    for l in open(f,encoding='utf-8',errors='replace'):
        p=l.rstrip('\n').split('\t')
        if len(p)<3: continue
        dd=N(p[3]) if len(p)>3 and 5<len(p[3])<160 and p[3]!='NA' else ''; t=N(p[2])+(' '+re.sub('[・]','',dd) if dd and 'http' not in dd and 'UC' not in p[1][:3] else ''); d2=N(p[3]) if len(p)>3 and len(p[3])>5 else ''
        if not re.search(r'決勝|final',t,re.I) or STOP.search(t): continue
        ds=dates(t) or dates(d2); T=nz(t)
        yr=re.findall(r'20[0-2]\d',t)
        if ds: C=[e for k in range(0,3) for e in byd.get((ds[0]-datetime.timedelta(k)).isoformat(),[])]
        elif yr:
            K=kw(t)-{'選手権','オープン','マスター','GI'}; C=[e for e in EV if e[1][:4]==yr[0] and K and K<=kw(e[3])]
            m=re.search(r'第(\d+)回',T)
            if m: C=[e for e in C if '第%s回'%m[1] in nz(e[3])]
        else:
            m=re.search(r'第(\d+)回',T)
            if not m: rej['日付なし']+=1; continue
            K=kw(t); C=[e for e in EV if '第%s回'%m[1] in nz(e[3]) and K=={*()} or ('第%s回'%m[1] in nz(e[3]) and K and K==kw(e[3]))]
        if not C: rej['大会なし']+=1; NG.append(('大会なし',t)); continue
        w,b,a=weight(re.sub('オープントーナメント','',re.sub(r'(?<=帯)オープン(?=\s*決勝)|(?<=青|紫|白|茶|黒)オープン(?=決勝)','オープンクラス',t))),belts(t),age(t); fem=bool(re.search(r'女子|female|women',t,re.I)); ng=bool(re.search(r'ノーギ|no-?gi|グラップリング',t,re.I))
        cand=[]
        for e in C:
            ps=collections.defaultdict(list)
            for r in pod(e[0]): ps[r[0]].append(r)
            for dv,rs in ps.items():
                o1=[r for r in rs if r[1]=='1'];o2=[r for r in rs if r[1]=='2']
                if len(o1)!=1 or len(o2)!=1: continue
                if w and weight(dv.split('（')[0])!=w: continue
                if b and not b<=belts(dv): continue
                if b and len(belts(dv))>len(b) and len(b)==1 and 'キッズ' not in e[3] and not ({'茶','黒'}>=belts(dv)): continue
                if a and not (age(dv)==a or (a=='マスター' and (age(dv) or '').startswith(('マスター','シニア')))): continue
                if fem and '女子' not in dv: continue
                nm=0
                for r in(o1[0],o2[0]):
                    n=nz(r[2])
                    if n in T: nm=3
                    elif re.search(r'[一-鿿]',n):
                        for k in(3,2):
                            if len(n)>k and re.fullmatch(r'[一-鿿ヶ々]{%d}'%k,n[:k]) and n[:k] in re.sub(r'東日本|西日本|全日本|関東|関西|中国|四国|九州|中部|北海道|東京|大阪|福岡|広島|札幌|愛知|選手権|柔術|国際|東北','／',T): nm=max(nm,2 if k==2 else 3)
                    else:
                        tk=[x for x in re.findall(r'[A-Za-z]{4,}',N(r[2]))]
                        if sum(1 for x in tk if x.lower() in t.lower())>=2: nm=3
                cand.append((nm,e,dv,o1[0],o2[0]))
        full=[c for c in cand if c[0]>=2]
        if len(full)>1:   # 階級別／無差別の手がかり
            if re.search(r'階級',t): full=[c for c in full if weight(c[2])!='オープンクラス']
            elif not w: full=[c for c in full if True]
            mx=max([c[0] for c in full],default=0); full=[c for c in full if c[0]==mx]
        if not full and w and b and a and len(cand)==1: full=cand
        if len(full)!=1: rej['決まらない%d'%min(len(full),2)]+=1; NG.append(('?%d'%len(full),t,[c[3] for c in C][:3],w,sorted(b),a)); continue
        nm,e,dv,x,y=full[0]
        ch=p[1]
        if nm==2 and sum(1 for r in pod(e[0]) if re.search('[a-z]{3}',r[2]) and not re.search('[ぁ-鿿]',r[2]))>0.4*len(pod(e[0])): rej['ローマ字の大会']+=1; continue
        if ('SJJJF' in ch or 'UCSnb1fb' in ch) and e[2]!='sjjjf': rej['団体違い']+=1; continue
        KT=kw(re.sub(r'gi[ 2]*0?\d* ?(?=east|west|south|north)','GROUNDIMPACT ',t,flags=re.I).replace('全日本マスシニ','全日本マスター'))-{'選手権','オープン','GI'}; KE=kw(e[3])
        if KT and not KT&KE and any(KT&kw(c2[3]) for c2 in C): rej['別の大会']+=1; continue
        if nm==0:
            lo=re.sub(r'(?:全日本|東日本|西日本|関東|関西|九州|北海道|東北|中国|四国|中部|沖縄|東京|大阪|広島|福岡|札幌|愛知|国際|選手権|大会|柔術|新人戦?|決勝戦?|階級別?|無差別|帯|級|女子|男子|杯|連盟|第|回|年|月|日|白|青|紫|茶|黒|灰|黄|緑|橙|日本|三位|優勝|準|高画質|試合|戦|JBJJF|ASJJF|SJJJF|IBJJF|DUMAU|COPA|OPEN|EAST|WEST|SOUTH|NORTH|JAPAN|ALL|GROUND|IMPACT|FINALS?|MATCH|ADULT|MASTER|SENIOR|WHITE|BLUE|PURPLE|BROWN|BLACK|BELT|LIGHT|FEATHER|MIDDLE|HEAVY|WEIGHT|LIGHTWEIGHT|JIU|JITSU|CHAMPIONSHIP|TOURNAMENT|PRIEST|TOKYO|INTERNATIONAL|MALE|FEMALE|BRAZILIAN|OPENWEIGHT)','／',N(t).upper())
            if re.search(r'[一-鿿]{2,}|[A-Z]{4,}|さん|君|くん|選手',lo): rej['名前が合わない']+=1; NG.append((t,e[3],dv,x[2],y[2])); continue
            if not (KT&KE): rej['大会の手がかりなし']+=1; continue
        if nm==2 and not (w or b or a) and not ds: rej['手がかり少']+=1; continue
        if ng!=bool(re.search('ノーギ|グラップリング|エキスパート|アドバンス|No-?Gi',dv+e[3],re.I)) and ng: rej['ノーギ']+=1; continue
        ex=[z for z in bo.get(e[0]) or [] if {z[1],z[3]}=={x[5],y[5]} or {nz(z[2]),nz(z[4])}=={nz(x[2]),nz(y[2])} or (z[9]==dv and '決勝'==str(z[15]).split('・')[-1])]
        if ex: rej['もうある']+=1; continue
        if (e[0],dv) in done: continue
        if '一人優勝' in dv: continue
        done.add((e[0],dv)); out.append((nm,t,e,dv,x,y,p[0]))
print(rej,len(out),file=sys.stderr)
with open(sys.argv[1],'w') as o:
    for nm,t,e,dv,x,y,v in sorted(out,key=lambda z:z[2][1]):
        print('#',nm,t[:120],'→',e[1],e[3],file=o)
        ru='グラップリング' if re.search('グラップリング',dv+e[3]) else '柔術'
        print('|'.join([e[0],x[2],x[3] or '',y[2],y[3] or '','1','','',dv,'決勝',ru,'https://www.youtube.com/watch?v='+v]),file=o)

json.dump(NG,open(sys.argv[1]+'.ng','w'),ensure_ascii=False)
