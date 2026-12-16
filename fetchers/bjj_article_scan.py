"""柔術のブログの記事の「名前（所属）／VS／名前（所属）／文」から、サイトに無い試合と、決まり手の空いた試合を探す（調べもの用。作業G 10回目 2026-12-16）。
担当が記事を目で読むと抜けが出る（「全部読んだ」ブラジルブログから、この道具で約250試合と決まり手190が見つかった）ので、機械で照らす。
  1. peek.yml の enc=ldcat（urls に月の一覧の住所と all）で記事の本文を全部出し、ログの時刻を消して保存する
  2. python3 build.py のあと、python3 fetchers/bjj_article_scan.py 保存したファイル …
     → 候補を「大会番号 勝者 敗者 区分 回戦 決まり手 時間 記事番号 文の終わり」で出す。勝者は、文（「〜選手が勝利」）か ○× の印で決まったものだけ。
  3. 出た行を必ず目で確かめてから data/bjj_reports/ か data/fixes.tsv に入れる。気をつけること：
     ・前に戦った話（「前回は〜が勝利」）や、次の試合の話を、その試合の結果と取り違えることがある
     ・大会は、記事の日付の前75日で名前がいちばん多く重なる大会を選ぶので、別の大会（プロ柔術の興行など）のことがある
     ・2017年ごろからの大会は、同じ試合がローマ字の名前で入っていることがある（トーマス・ミツ＝Thomas Mietz など）
     ・「クローズアウト」「勝ちを譲る」「同門のため」は試合をしていないので入れない
"""
import json,os,re,sys,collections,unicodedata,datetime
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
nz=lambda s: re.sub(r'[\s・･　=＝]','',unicodedata.normalize('NFKC',s or ''))
site=json.load(open('data/site.json')); bjj=set(site['bjj_promotions'])
ev=json.load(open('_site/data/events.json')); bo=json.load(open('_site/data/bouts.json'))
EV=[]
def load():
    for e in ev:
        if e[2] not in bjj or len(e[1])<10: continue
        p='_site/pd/%s.json'%e[0]
        pod=json.load(open(p)) if os.path.exists(p) else []
        bl=bo.get(e[0]) or []
        N={};D=collections.defaultdict(lambda:collections.defaultdict(dict))
        for r in pod:
            n=nz(r[2])
            if re.search(r'[぀-ヿ一-鿿]',n) and len(n)>=3: N[n]=r[5]; D[n][r[0]]=r[1]
        have=set()
        for b in bl:
            have.add(frozenset((nz(b[2]),nz(b[4])))); have.add(frozenset((b[1],b[3])))
            for k in(2,4):
                n=nz(b[k])
                if re.search(r'[぀-ヿ一-鿿]',n) and len(n)>=3: N.setdefault(n,b[k-1])
        EV.append((datetime.date.fromisoformat(e[1]),e[0],e[3],e[2],N,D,have))
def arts(files):
    for f in files:
        cur=None
        for l in open(f,encoding='utf-8',errors='replace'):
            l=l.rstrip('\n')
            m=re.match(r'=== (\d+)\t([\d\-/年月日. ]+)[^\t]*\t(.*)',l)
            if m:
                if cur: yield cur
                d=re.findall(r'\d+',m.group(2)); cur=[m.group(1),datetime.date(int(d[0]),int(d[1]),int(d[2])) if len(d)>=3 else None,m.group(3),[]]
            elif cur: cur[3].append(l)
        if cur: yield cur

EVD={e[1]:e for e in EV}
PODN={}
def pod(e):
    if e not in PODN:
        p=f'_site/pd/{e}.json'; PODN[e]=json.load(open(p)) if os.path.exists(p) else []
    return PODN[e]
CL=[('メイオ.?ペサード','ミディアムヘビー級'),('ミディアム.?ヘビー','ミディアムヘビー級'),('スーパー.?(?:ペサード|ヘビー)','スーパーヘビー級'),('ペサディ?ッ?シモ|ウルトラ.?ヘビー','ウルトラヘビー級'),('ペサード|ヘビー','ヘビー級'),('ライト.?フェザー|プルーマ','ライトフェザー級'),('ガロ|ルースター','ルースター級'),('ペナ(?!ル)|フェザー','フェザー級'),('レーヴィ|レーヴェ|ライト','ライト級'),('メジオ|ミドル','ミドル級'),('アブソ|オープンクラス|無差別','オープンクラス')]
def hdr(s,st):
    s0=unicodedata.normalize('NFKC',s)
    m=re.search(r'(女子)?\s*(?:の)?\s*(アダルト|マスター&シニア|マスター\s*\d?|シニア\s*\d?|ジュブナイル|ジュベニール)',s0)
    if m: st['age']=(m.group(1) or '')+re.sub(r'\s','',m.group(2)).replace('ジュベニール','ジュブナイル')
    elif '女子' in s0: st['age']='女子アダルト'
    m=re.search(r'([白青紫茶黒])(?:帯|・|(?=ガロ|プルーマ|ペナ|レーヴ|メジオ|メイオ|ペサ|アブソ|スーパー))',s0)
    if m: st['belt']=m.group(1)+'帯'
    for p,c in CL:
        if re.search(p,s0): st['cls']=c; break
    m=re.search(r'準々決勝|準決勝|決勝|[1-5一二三四]回戦|敗者復活',s0); 
    if m: st['rd']=m.group(0).replace('一回','1回').replace('二回','2回').replace('三回','3回').replace('敗者復活','敗者復活戦')
TECH=[('腕ひしぎ|腕十字|アームバー','腕ひしぎ十字固め'),('膝十字|ヒザ十字|ひざ十字','膝十字固め'),('三角絞|三角締|三角じめ|三角チョーク|三角で|三角を極|トライアングル','三角絞め'),('肩固','肩固め'),('送り襟|送りえり','送り襟絞め'),('十字絞|十字締','十字絞め'),('裸絞|裸締|リアネイキ|RNC|スリーパー','裸絞め'),('アームロック|キムラ|腕がらみ|腕絡','アームロック'),('オモプラッタ','オモプラッタ'),('アンクル','アンクルホールド'),('アキレス','アキレス腱固め'),('フットロック','フットロック'),('ブラボーチョーク','ブラボーチョーク'),('ベースボールチョーク','ベースボールチョーク'),('ボーアンドアロー|ボウアンドアロー','ボーアンドアローチョーク'),('ラペラチョーク','ラペラチョーク'),('ループチョーク','ループチョーク'),('クロックチョーク|時計絞','クロックチョーク'),('ギロチン|フロントチョーク','ギロチンチョーク'),('パンチョーク|エゼキエル|袖車','袖車絞め'),('手首固め|モンジバカ|コムロック|リストロック','手首固め'),('バックチョーク|チョーク','チョーク'),('絞め','絞め技')]
def parts(raw):
    n=re.sub(r'[（(].*?[）)]|[”“"〝〟].*?[”“"〝〟]','',raw).replace('選手','').strip('　 ○●◎')
    ps=[x for x in re.split(r'[\s・･　=＝]',n) if len(x)>1]
    q=nz(n); c=set(ps)|{q}
    if re.fullmatch(r'[一-鿿々ヶ]{3,5}',q): c|={q[:2],q[-2:]} if len(q)>=4 else {q[:2]}
    elif len(q)>=4 and re.match(r'[一-鿿々]{2}',q): c.add(q[:2])
    elif re.match(r'[ァ-ヶー]+[一-鿿]',q): c|=set(re.findall(r'[ァ-ヶー]{2,}|[一-鿿]{2,}',q))
    return q,{x for x in c if len(x)>1}
def meth(t,win):
    tm=''
    m=re.search(r"(?<!\d)(\d{1,2})[:：'′](\d\d)(?!\d)",t); 
    if m: tm=f'{int(m.group(1))}:{m.group(2)}'
    s=[x for x in re.split(r'[。！!]|\n',t)]
    fin=[x for x in s if re.search(r'一本|タップ|極め|極ま|絞め落|失神',x) and not re.search(r'狙|外|逃|耐え|エスケープ|凌|しのぐ|ならず',x)]
    for x in reversed(fin):
        if re.search(r'一本|タップ|勝利|勝ち|優勝|制',x) :
            for p,n in TECH:
                if re.search(p,x): return f'一本（{n}）',tm
    if any('一本' in x and re.search('勝',x) for x in fin):
        for x in reversed(s):
            for p,n in TECH[:-1]:
                if re.search(p,x) and re.search('極|決ま|タップ|絞',x): return f'一本（{n}）',tm
        return '一本',tm
    u=unicodedata.normalize('NFKC',t).replace('−','-').replace('ー','-').replace('―','-').replace('–','-')
    if re.search(r'レフ[ェリ]?[リェ]?[ー-]?判定|レフ.{0,4}判定',t): return 'レフェリー判定',''
    P=re.findall(r'(?<![:\d])(\d{1,2})\s*-\s*(\d{1,2})(?!\d)',u)
    A=re.findall(r'(?:アドバン[テ]?[ージ-]*|A|AD|ADV)\D{0,3}(\d{1,2})\s*-\s*(\d{1,2})',u)
    if P:
        pp=[p for p in P if p not in A] or []
        if pp and pp[-1][0]!=pp[-1][1]:
            a,b=sorted(map(int,pp[-1]),reverse=True); return f'ポイント{a}-{b}',''
        if A and A[-1][0]!=A[-1][1]:
            a,b=sorted(map(int,A[-1]),reverse=True); return f'アドバンテージ{a}-{b}',''
    return '',''
def run(files):
    R=[]
    for aid,d,t,L in arts(files):
        if not d or not re.search('(?i)vs|ＶＳ',''.join(L)): continue
        full=nz(t+''.join(L)); best=(0,None)
        for e in EV:
            if 0<=(d-e[0]).days<=75:
                n=sum(1 for x in e[4] if x in full)-(d-e[0]).days/30
                if n>best[0]: best=(n,e)
        if best[0]<1.5: continue
        e=best[1]; st={}; hdr(t,st); base=dict(st)
        i=0; V=[]
        for i,l in enumerate(L):
            if re.fullmatch(r'(?i)\s*[<＜]?v\.?s\.?[>＞]?\s*|\s*ＶＳ\s*',l) and 0<i<len(L)-1: V.append((i-1,i+1,L[i-1],L[i+1]))
            elif len(l)<130 and re.search(r'(?i)\S\s*(?:vs\.?|ＶＳ|ｖｓ)\s*\S',l):
                m=re.split(r'(?i)\s*(?:vs\.?|ＶＳ|ｖｓ)\s*',l)
                if len(m)==2: V.append((i,i,m[0],m[1]))
        pos=0
        for k,(i0,i1,a,b) in enumerate(V):
            for l in L[pos:i0]+([a] if i0==i1 else []):
                if len(l)<45 and re.search('決勝|回戦|級|帯|アブソ|ガロ|プルーマ|ペナ|レーヴ|メジオ|メイオ|ペサ',l) and not re.search('優勝|準優勝|３　位|選手(?:が|は|の)',l): 
                    if re.search('アダルト|マスター|シニア|女子',l) : st.pop('cls',None) if re.search('級|帯',l) else None
                    hdr(l,st)
            j=V[k+1][0] if k+1<len(V) else min(len(L),i1+22)
            D=[]
            for l in L[i1+1:j]:
                if re.search(r'^[＜<【■]|表彰台|^優\s*勝|^準優勝|^[1-3１-３一二三四]回戦|^準決勝$|^準々決勝$|^決勝戦?$',l) or (len(l)<30 and re.search('級.*(?:決勝|回戦)|(?:決勝|回戦)[戦＞>]?$',l)): break
                D.append(l)
            pos=i1+1
            a=re.sub(r'^.*(?:戦|級|は|：|:|、)(?=[^（(]*[（(])','',a); 
            if i0==i1: b=re.sub(r'(?<=[）)]).*$','',b)
            x,px=parts(a); y,py=parts(b)
            if not(2<len(x)<20 and 2<len(y)<20): continue
            N=e[4]
            if not(x in N or y in N): continue
            if frozenset((x,y)) in e[6] or (x in N and y in N and frozenset((N[x],N[y])) in e[6]): continue
            desc='\n'.join(D); dn=desc
            cx=px-py; cy=py-px; W=set()
            for s in re.split(r'[。！!？?\n]',desc):
                if not re.search(r'勝利|勝ち|優勝|進出|制し|制す|一本|突破|撃破|下し|降し|降す|コマを進',s) : continue
                for nm,w in [(q,'x') for q in cx]+[(q,'y') for q in cy]:
                    if re.search(re.escape(nm)+r'(?:選手)?(?:が|は|の(?:一本)?勝)[^、]*',s) and re.search(r'勝利|勝ち|優勝|制し|制す|一本|突破|進出|下し|降|進め',s.split(nm)[-1]) and not re.search('敗|負',s.split(nm)[-1]): W.add(w)
            if re.search('不戦|欠場|同門のため|譲|中止',desc): W=set()
            w=W.pop() if len(W)==1 else ''
            mt=meth(desc,w)
            G=lambda s:(re.search(r'[（(](.*?)[）)]',s) or [0,''])[1]
            R.append(dict(e=e[1],d=str(e[0]),en=e[2],aid=aid,t=t,x=x,y=y,a=a,b=b,ga=G(a),gb=G(b),w=w,m=mt[0],tm=mt[1],st=dict(st),desc=desc,inx=x in N,iny=y in N))
    return R

def known(r):
    """サイトの同じ大会に同じ2人の試合があれば、その試合（名前の書き方の違いは、頭の2〜3文字か名前の一部が同じなら同じ人とみる）"""
    def toks(n):
        n=unicodedata.normalize('NFKC',n); q=nz(n)
        return {x for x in re.split(r'[\s・･　]',n) if len(x)>1}|{q[:2],q[:3]}
    cl=lambda s:re.sub(r'^[×○●〇◯✕◎]+|[×○●〇◯✕]+$','',re.sub(r'[（(].*','',s).strip())
    x,y=toks(cl(r['a'])),toks(cl(r['b']))
    return [b for b in bo.get(r['e'],[]) if (x&toks(b[2]) and y&toks(b[4])) or (x&toks(b[4]) and y&toks(b[2]))]


def main(files):
    load(); EV.sort(key=lambda x:x[0])
    mark=lambda s:'L' if re.search(r'^\s*[×●✕]|[×●✕]\s*$',s) else 'W' if re.search(r'^\s*[○〇◯]|[○〇◯]\s*$',s) else ''
    for r in run(files):
        m=(mark(r['a']),mark(r['b'])); mk='x' if m in (('W',''),('','L'),('W','L')) else 'y' if m in (('','W'),('L',''),('L','W')) else ''
        w=mk or r['w']
        if not w or (mk and r['w'] and mk!=r['w']) or re.search('欠場|不戦|中止|譲|クローズアウト|同門のため',r['desc'][:80]): continue
        k=known(r); s=r['st']
        if k and (k[0][6] or not r['m']): continue
        p,q=(r['x'],r['y']) if w=='x' else (r['y'],r['x'])
        print('決まり手' if k else '試合',r['d'],r['e'],r['en'][:20],p,'>',q,s.get('age','')+s.get('belt','')+' '+s.get('cls',''),s.get('rd',''),r['m'],r['tm'],r['aid'],r['desc'].replace('\n',' ')[-100:],sep=' | ')


if __name__=='__main__':
    main(sys.argv[1:])
