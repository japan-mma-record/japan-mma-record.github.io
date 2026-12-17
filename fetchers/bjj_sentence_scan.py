"""柔術のブログの記事の「文の中」に書かれた勝敗（「A選手がB選手を腕十字で降し」）から、サイトに無い試合を探す（調べもの用。作業D 23回目 2026-12-17）。
bjj_article_scan.py（「名前／VS／名前」の形）では拾えないもの。
  1. peek.yml の enc=ldcat（urls に月の一覧の住所と all）で記事の本文を出し、ログの時刻を消して保存する（半年分で2分）
  2. python3 build.py のあと、python3 fetchers/bjj_sentence_scan.py 保存したファイル … → 記事ごとに、まだサイトに無い組の文を出す
  3. 文を目で確かめてから fetchers/bjj_reports_add.py で入れる。「過去に勝利した」のような前の試合の話も出るので気をつける。
     2016年からの ASJJF・IBJJF の大会は、同じ試合がローマ字の名前で入っていることが多い（入れる前に大会の入賞者を見る）
"""
import re,sys,json,collections,datetime,unicodedata,os
FILES=[os.path.abspath(f) for f in sys.argv[1:]]
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
nz=lambda s: re.sub(r'[\s・･　=＝‐\-]','',unicodedata.normalize('NFKC',s or ''))
ev=json.load(open('_site/data/events.json')); bo=json.load(open('_site/data/bouts.json'))
pairs=collections.defaultdict(list); names=collections.Counter()
for e in ev:
    d=e[1]
    for b in bo.get(e[0]) or []:
        a,c=nz(b[2]),nz(b[4]); pairs[frozenset((a,c))].append(d); names[a]+=1; names[c]+=1
    p='_site/pd/%s.json'%e[0]
    if os.path.exists(p):
        for r in json.load(open(p)): names[nz(r[2])]+=1
K=r'[一-鿿々ぁ-ヿー・]'
W=re.compile(r'勝利|勝ち|極め|降し|降す|破っ|破り|下し|下す|敗れ|敗退|負け|タップ|制し|快勝|辛勝|圧勝|完勝')
skip=re.compile(r'見所|注目|エントリーして|出場予定|参戦|優勝候補|発売|ＤＶＤ|DVD|セミナー|UFC|ＵＦＣ|過去|以前|前回|去年|昨年|来週|次回|予想|対戦予定|組まれ')
bypair=collections.defaultdict(set)
for p,ds in pairs.items():
    for x in p: bypair[x]|={(y,dd) for y in p for dd in ds if y!=x}
def near(dd,d):
    try: t=datetime.date.fromisoformat((dd+'-01-01')[:10] if len(dd)<10 else dd)
    except: return True
    return -5<=(d-t).days<=400
def ok(a,b,d):
    for x,y in((a,b),(b,a)):
        for full in [x]:
            for (z,dd) in bypair.get(full,()):
                if (z==y or (y and (z.startswith(y) or z.endswith(y)))) and near(dd,d): return True
    return False

BAD={'ブラジル','コブラ','コブリンヤ'}
BD=re.compile('帯|級|優勝|同門|日本|代表|強豪|所属|出場|出身|有名|外国|世界|大会|実績|参加|対戦|以外|年|候補|経験|男子|女子|注目|若手|最強|準決')
KJ=re.compile(r'[一-鿿々]')
good=lambda n: n not in BAD and len(n)>=3 and ((len(KJ.findall(n))>=2) or (re.fullmatch(r'[ァ-ヿー]{6,}',n)))
for f in FILES:
    cur=None;L=[]
    def flush():
        if not cur: return
        seen=set()
        hd='';art=0
        for l in L:
            if len(l)<40 and re.search('帯|級|回戦|決勝|[白青紫茶黒](?:ガロ|プルーマ|ペナ|レーヴ|メジオ|メイオ|ペサ|アブソ|スーパー)',l): hd=l
            if skip.search(l) : continue
            for sen in re.split(r'(?<=[。！？])',l):
                if not W.search(sen): continue
                c=unicodedata.normalize('NFKC',sen).replace(' ','').replace('・','').replace('　','')
                hit=[(m.start(),m.group(1)) for m in re.finditer(r'([一-鿿々]{3,5}|[ァ-ヿー]{5,14})選手',c) if good(m.group(1)) and not BD.search(m.group(1))]
                for m in re.finditer(r'[一-鿿々ぁ-ヿー]{3,20}',c):
                    t=m.group(0); j=0
                    while j<len(t):
                        for k in range(min(14,len(t)-j),2,-1):
                            if t[j:j+k] in names and good(t[j:j+k]): hit.append((m.start()+j,t[j:j+k])); j+=k; break
                        else: j+=1
                hit=[n for _,n in sorted(set(hit))]; H=[]
                for n in hit:
                    if not any(n!=o and n in o for o in hit) and n not in H: H.append(n)
                for a in range(len(H)-1):
                    x,y=H[a],H[a+1]
                    if not(KJ.search(x) or KJ.search(y)) or (x,y) in seen: continue
                    if ok(x,y,cur[1]): continue
                    seen.add((x,y))
                    if not art: print('##',cur[0],cur[1],cur[2][:60]); art=1
                    if sen!=art: print('  ['+hd[:30]+']',sen[:230]); art=sen
    for l in open(f,encoding='utf-8',errors='replace'):
        l=l.rstrip('\n'); m=re.match(r'=== (\d+)\t([^\t]+)\t(.*)',l)
        if m:
            flush(); d=re.findall(r'\d+',m.group(2)); cur=(m.group(1),datetime.date(*map(int,d[:3])),m.group(3)); L=[]
        elif cur: L.append(l)
    flush()
