"""2人の名前が書いてある動画の題名・説明 → 公式の順位で勝者が分かる試合（作業G）。 yt_pairs.py out tsv...（ID、チャンネル、題名、説明）。out は bjj_reports_add.py の形"""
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
VS=re.compile(r'^(.*?)\s*(?:vs\.?|VS\.?|ｖｓ|対|[×xX✕])\s*(.*)$',re.I)
cnt=collections.Counter(); seen=set(); o=open(sys.argv[1],'w')
for f in sys.argv[2:]:
    for l in open(f,encoding='utf-8',errors='replace'):
        p=l.rstrip('\n').split('\t')
        if len(p)<3 or 'フルフォース' in p[1]: continue
        dd=N(p[3]) if len(p)>3 and p[3]!='NA' and 'youtube.com' not in p[3] else ''
        t=N(p[2]); al=t+' '+dd
        if not re.search(r'vs|対|[×✕]| x ',al,re.I): continue
        ds=dates(t) or dates(dd); yr=re.findall(r'20[0-2]\d',al)
        if ds: C=[e for k in range(0,3) for e in byd.get((ds[0]-datetime.timedelta(k)).isoformat(),[])]
        elif yr:
            K=kw(t)-{'選手権','オープン','マスター','GI'}; C=[e for e in EV if e[1][:4]==yr[0] and K and K<=kw(e[3])]
            m=re.search(r'第(\d+)回',nz(al))
            if m: C=[e for e in C if '第%s回'%m[1] in nz(e[3])]
            if len(C)>1: C=[e for e in C if nz(e[3])[:12] in nz(al)] or C
        else:
            m=re.search(r'第(\d+)回',nz(al))
            K=kw(al)
            C=[e for e in EV if m and '第%s回'%m[1] in nz(e[3]) and K and K==kw(e[3])]
        if not C: continue
        T=nz(al).lower(); w,b,a=weight(al),belts(al),age(al)
        res=[]
        for e in C:
            ps=collections.defaultdict(dict)
            for r in pod(e[0]): ps[r[0]][nz(r[2])]=r
            for dv,rs in ps.items():
                if w and weight(dv.split('（')[0])!=w: continue
                if b and not b<=belts(dv): continue
                h=[r for n,r in rs.items() if n.lower() in T]
                if len(h)>=1: res.append((e,dv,h))
        two=[x for x in res if len(x[2])==2 and x[2][0][1]!=x[2][1][1]]
        for e,dv,h in two[:3]:
            x,y=sorted(h,key=lambda r:r[1])
            ex=[z for z in bo.get(e[0]) or [] if {z[1],z[3]}=={x[5],y[5]} or {nz(z[2]),nz(z[4])}=={nz(x[2]),nz(y[2])}]
            if ex or (e[0],dv,x[2],y[2]) in seen: cnt['ある']+=1; continue
            seen.add((e[0],dv,x[2],y[2])); cnt['新']+=1
            rr=re.search(r'準々決勝|準決勝|決勝|[1-4]回戦|一回戦|二回戦',al); rr=rr[0].replace('一','1').replace('二','2') if rr else ''
            print('#',al[:170],file=o); print('|'.join([e[0],x[2],x[3] or '',y[2],y[3] or '','1','','',dv,rr,'グラップリング' if 'グラップリング' in dv+e[3] else '','https://www.youtube.com/watch?v='+p[0]]),file=o)
        if not two and res and len(res)<4:
            cnt['片方']+=1; print('?',al[:200],'→',[(e[3][:20],dv,[(r[1],r[2]) for r in h]) for e,dv,h in res],file=o)
print(cnt)
