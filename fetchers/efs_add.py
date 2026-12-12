"""eFight の試合結果の記事（何ページかに分かれていれば全部）を probe-web の履歴から読み、data/<フォルダ>/ に1大会として書く（94回目。手で一度だけ動かす。
先に python3 fetchers/efh_paged.py --index で probe-web の履歴の表を作っておく）。オヤジファイト・ジュニア・アマチュア・セミプロなどの試合は入れない。"""
# usage: efs.py folder url[,url2...] [name_override]  -> appends event to data/<folder>
import json,subprocess,sys,csv,os,re
sys.path.insert(0,'fetchers'); import efight_kick as EK
idx=json.load(open('/tmp/claude-0/w/idx.json'))
def pg(u):
    k=idx.get(u) or idx.get(u+'/')
    return subprocess.run(['git','show',f'{k[0]}:probe/out/{k[1]}.html'],capture_output=True,text=True).stdout if k else None
folder='data/'+sys.argv[1]; urls=sys.argv[2].split(','); name=sys.argv[3] if len(sys.argv)>3 else ''
SK=r'セミプロ|MMA|総合|DEMOLITIONルール|ヤングファイト|チャレンジマッチ|オヤジ|中学生|小学|U-?1[0-9]|ジュニア|キッズ|アマチュア|エキシ|JUNIOR|一般|[A-C]クラス|セミプロ|空手マッチ|防具|ヘッドギア|ワンキャッチ|NEW AGE'
def vert(lines):
    """2021年ごろの eFight の記事の縦の形（名前／(所属)／◯／決まり手／※…／【写真…】／●／名前／(所属)）を「◯名前(所属)」の行にする（96回目）"""
    L=[l for l in lines if not re.match(r'^【写真',l)]
    out=[]; i=0; pend=None
    while i<len(L):
        x=L[i]
        if re.fullmatch(r'[○〇◯◎●×✕△]',x):
            if pend is not None:                     # 名前・所属のあとに印
                out[pend]=x+out[pend]; pend=None
            elif i+1<len(L) and not L[i+1].startswith('▼'):   # 印のあとに名前・所属
                g=L[i+2] if i+2<len(L) and re.match(r'^\(.*\)$',L[i+2]) else ''
                out.append(x+L[i+1]+g); i+=2+(1 if g else 0); continue
            i+=1; continue
        if i+2<len(L) and re.match(r'^\(.*\)$',L[i+1]) and re.fullmatch(r'[○〇◯◎●×✕△]',L[i+2]) and not x.startswith('▼'):
            out.append(x+L[i+1]); pend=len(out)-1; i+=2; continue
        out.append(x); i+=1
    return out
ev=None; bouts=[]
for u in urls:
    t=pg(u); lines=EK.body_lines(t)
    for k in range(2,12):
        if f'{u}/{k}/' in t:
            t2=pg(f'{u}/{k}')
            if not t2: print('missing',f'{u}/{k}'); continue
            lines+=EK.body_lines(t2)
    if any(re.fullmatch(r'[○〇◯◎●×✕△]',l) for l in lines): lines=vert(lines)
    e,b=EK.parse(lines,'')
    if not e['date']:   # 「9月23日(木・祝)テクスピア大阪」のように年の無い日付の行（年は記事の住所の日付から。記事は大会の数日後。95回目）
        for l in lines[:15]:
            m=re.match(r'^(?:\d{4}年\s*)?(\d{1,2})月(\d{1,2})日[（(][^)）]*[)）]\s*(.*)$',l)
            uy=re.search(r'result-(\d{4})(\d{2})(\d{2})_',u)
            if m and uy:
                y=int(uy[1])-(1 if int(m[1])>int(uy[2]) else 0)
                e=dict(e,date=f'{y}-{int(m[1]):02d}-{int(m[2]):02d}',venue=e['venue'] or m[3].strip())
                if not e['name']:
                    nm=[x for x in lines[:lines.index(l)] if re.match(r'^[『「].*[』」]',x)]
                    e['name']=re.sub(r'^[『「]|[』」].*$','',nm[-1]) if nm else ''
                break
    if ev is None: ev=dict(e,url=u+'/')
    have={frozenset((x['fighter1'],x['fighter2'])) for x in bouts}
    for x in b:   # 同じ記事の中で同じ試合が2回出ることがある（1ページ目と2ページ目に同じ試合。95回目）
        k=frozenset((x['fighter1'],x['fighter2']))
        if k not in have and not re.search(SK,x['label']+x['title']):
            have.add(k); bouts.append(x)
sid=ev['date'].replace('-','')
ev['sb_id']=sid; ev['name']=name or ev['name']
nums=[x['match_no'] for x in bouts]
if not all(nums) or len(set(nums))<len(nums):
    for i,x in enumerate(bouts): x['match_no']=str(len(bouts)-i)
for x in bouts: x['sb_id']=sid
os.makedirs(folder,exist_ok=True)
E=list(csv.DictReader(open(folder+'/events.tsv'),delimiter='\t')) if os.path.exists(folder+'/events.tsv') else []
B=list(csv.DictReader(open(folder+'/bouts.tsv'),delimiter='\t')) if os.path.exists(folder+'/bouts.tsv') else []
E=[x for x in E if x['sb_id']!=sid]+[{k:ev[k] for k in ['sb_id','date','name','venue','url']}]
B=[x for x in B if x['sb_id']!=sid]+bouts
F=['sb_id','match_no','label','title','fighter1','gym1','fighter2','gym2','winner','method','round','time','video']
with open(folder+'/events.tsv','w',newline='') as f:
    w=csv.DictWriter(f,['sb_id','date','name','venue','url'],delimiter='\t',lineterminator='\n'); w.writeheader(); w.writerows(sorted(E,key=lambda x:x['sb_id']))
with open(folder+'/bouts.tsv','w',newline='') as f:
    w=csv.DictWriter(f,F,delimiter='\t',lineterminator='\n',extrasaction='ignore'); w.writeheader(); w.writerows(sorted(B,key=lambda x:x['sb_id']))
print(ev); 
for x in bouts: print(x['match_no'],x['label'],x['title'][:40],'|',x['fighter1'],x['gym1'],'vs',x['fighter2'],x['gym2'],x['winner'],x['method'],x['round'],x['time'])
