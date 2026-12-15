"""柔術の試合レポートの記事から試合を作る（作業G 2026-12-15）。手で一度だけ動かした道具（毎週は動かさない）。
出典：ブラジルブログ（btbrasil.livedoor.biz）の「試合レポート」「大会結果」などの記事と、柔術ナビ（jiujitsunavi.com/article/）のレポート。
記事の形は「区分・何回戦」「選手（所属）」「vs」「選手（所属）」「決まり手・感想の文」の繰り返し。○×の印がある記事と、無い記事（2014年ごろまで・2020年からの一部）がある。
取り方：GitHub Actions の textdump.yml（カテゴリーのページ cat_<番号>.html?p={1-60} を links=1 で取って記事の番号を集め、記事のページを取る）。
勝者の決まり（どれにも当たらない試合は入れない）：
  1. ○× の印。印と公式の入賞の順位が食い違うときは入れない。
  2. 印が無いときは、記事の文（「〜選手が…で勝利」）の勝者と公式の入賞の順位（同じ区分で上の順位の選手）が同じもの。決勝は公式の優勝・準優勝の2人のとき。
  3. 文の終わりが「〜が勝利／一本勝ち／優勝」で主語が1人だけのもの（strict。○×のある記事で確かめて約98.5%）と、担当が1件ずつ読んで決めたもの（約600試合）。
  不戦勝・クローズアウト（同門で試合をしない決勝）は入れない。
ここには、記事の行を試合のかたまりに分ける関数（blocks）と、文から勝者を読む関数（vote・strict）だけを残してある。
"""
import re
import unicodedata


def nk(s):
    return unicodedata.normalize('NFKC', s or '')


MARK='○◯〇×✕●'
DW=re.compile(r'帯|決勝|回戦|級|ルースター|フェザー|ライト|ミドル|ヘビー|プルーマ|ペナ|レーヴィ|レーヴェ|メジオ|メイオ|ペサ|ガロ|アブソ|オープンクラス|無差別|[-−－]?\d+(?:\.\d+)?kg|巴戦|トーナメント|順位|シニア|マスター|アダルト|ノーギ|NO-?GI|キッズ|ジュブナイル|女子|エキスパート|アドバンス|ビギナー|ワンマッチ|試合',re.I)
def name_team(l):
    """選手の行：印・名前・所属。"""
    l=l.strip().rstrip('。')
    mk=''
    if l[:1] in MARK: mk='W' if l[0] in '○◯〇' else 'L'; l=l[1:].strip()
    elif l[-1:] in MARK: mk='W' if l[-1] in '○◯〇' else 'L'; l=l[:-1].strip()
    m=re.match(r'^([^（()）]{2,30}?)(?:選手)?\s*[（(](.+?)[）)]+\s*(?:選手)?$',l)
    if m: n,t=m.group(1),m.group(2)
    elif mk and len(l)<=24 and not re.search(r'[。、]',l): n,t=re.sub(r'選手$','',l),''
    else: return None
    side=''
    m=re.match(r'^(左|右|上|下|青|白|黒|手前|奥|青帯|黒帯|茶帯|白帯|紫帯)(?:の選手)?\s*[/／・、]\s*(.+)$',t)
    if m: side,t=m.groups()
    m=re.match(r'^(.+?)\s*[/／・、]\s*(左|右|上|下|手前|奥)$',t)
    if m: t,side=m.groups()
    if t in('左','右','上','下','手前','奥'): t=''
    if re.search(r'[。！!？?]|しました|選手が|試合',n) : return None
    n=re.sub(r'^(?:VS|vs)\s*','',n.strip())
    return dict(m=mk,n=n.strip(' 　'),t=t.strip(),side=side)
VS=re.compile(r'(?i)^\s*[vｖ][sｓ][.．]?\s*$')
def lines(a): return [re.sub(r'\s+',' ',x.replace('　',' ')).strip() for x in a['full'].split('\n') if x.strip()]
def blocks(a):
    L=lines(a); out=[]
    # 1行に「vsＢ（…）」と書かれたものを分ける
    M=[]
    for x in L:
        m=re.match(r'(?i)^([vｖ][sｓ][.．]?)\s*(\S.*[）)])$',x)
        if m: M+= [m.group(1),m.group(2)]
        else:
            m=re.match(r'(?i)^(\S.*[）)])\s*([vｖ][sｓ][.．]?)\s*(\S.*[）)])$',x)
            if m: M+=[m.group(1),m.group(2),m.group(3)]
            else: M.append(x)
    L=M
    idx=[i for i in range(1,len(L)-1) if VS.match(L[i]) and name_team(L[i-1]) and name_team(L[i+1])]
    for j,i in enumerate(idx):
        end=(idx[j+1]-1) if j+1<len(idx) else len(L)
        lab=[]; h=i-2; lo=(idx[j-1]+2) if j else 0
        while h>=lo and len(lab)<3 and len(L[h])<=46 and DW.search(L[h]) and not re.search(r'[。！!]|ました|です|優\s*勝\s|準優勝|^P\d|レフ',L[h]): lab.insert(0,L[h]); h-=1
        out.append(dict(a=name_team(L[i-1]),b=name_team(L[i+1]),lab=lab,txt=L[i+2:end],pre=L[lo:h+1]))
    # 次の試合の見出しが前の試合の文に入っているので外す
    for j in range(len(out)-1):
        n=len(out[j+1]['lab'])
        if n: out[j]['txt']=out[j]['txt'][:-n] if out[j]['txt'][-n:]==out[j+1]['lab'] else out[j]['txt']
    return out

def keys(n,o):
    """文の中で選手を指す書き方（相手とまぎれないもの）"""
    n=nk(n).replace(' ',''); ks=[n]
    if '・' in n: ks+=[p for p in n.split('・') if len(p)>=3]
    elif re.match(r'^[一-龥々ヶ]{3,}',n) or re.search('[ぁ-んァ-ン]',n): ks+=[n[:i] for i in (3,2) if len(n)>i]
    elif len(n)>=3: ks+=[n[:2]]
    o=nk(o).replace(' ','')
    return [k for k in dict.fromkeys(ks) if k==n or (k not in o and len(k)>=2)]
WIN=r'(?:勝利|一本勝|完勝|圧勝|快勝|辛勝|判定勝|勝ち|勝って|勝った|優勝|を制し|が制し|制覇|戴冠|下し|退け|破り|破って|破った|を極めて|を極め|決勝(?:戦)?(?:へ|に)?進出|勝ち上が|勝ち名乗り|一本！|で一本|タップを奪|タップアウトさせ|金メダル|２連覇|連覇|逃げ切)'
LOS=r'(?:敗れ|敗退|敗戦|敗北|負け|涙を(?:飲|呑)|準優勝|惜敗|完敗|タップした|がタップ|はタップ|無念の|及ばず|一歩及ば|一本負)'
def vote(a,b,txt):
    ka,kb=keys(a,b),keys(b,a); va=vb=0
    t=nk('\n'.join(txt)).replace(' ','')
    t=re.sub(r'選手','',t)
    for s in re.split(r'[。\n!！?？]',t):
        if re.search(r'準決勝で|[1-9]回戦で|前(?:の|回)|昨年|去年|過去|先月|先週|かつて|以前|これまで|次戦|次の試合|雪辱|リベンジ|だろう|ではなく|戦では|ながら',s): continue
        ia=min([s.find(k) for k in ka if k in s] or [-1]); ib=min([s.find(k) for k in kb if k in s] or [-1])
        w=list(re.finditer(WIN,s)); l=list(re.finditer(LOS,s))
        if not (w or l): continue
        if w and l: continue
        if ia>=0 and ib>=0:
            # ＡがＢを…下し
            m=re.search(r'(%s)(?:が|は)(?:[^がは]{0,30})(%s)(?:を|に|から|相手に)'%('|'.join(map(re.escape,ka)),'|'.join(map(re.escape,kb))),s)
            n=re.search(r'(%s)(?:が|は)(?:[^がは]{0,30})(%s)(?:を|に|から|相手に)'%('|'.join(map(re.escape,kb)),'|'.join(map(re.escape,ka))),s)
            if m and not n: x=1
            elif n and not m: x=2
            else: continue
            # 主語が勝ち／負け。「〜に敗れ」
            if w: 
                if x==1: va+=1
                else: vb+=1
            else:
                if x==1: vb+=1
                else: va+=1
        elif ia>=0 or ib>=0:
            k=ka if ia>=0 else kb
            p=(w or l)[-1].start()
            m=list(re.finditer(r'(?:%s)(が|は|の|、|も|を)?'%'|'.join(map(re.escape,k)),s))
            part=m[-1].group(1)
            if part=='を' : continue
            if re.search(r'(?:%s)(?:に|から)'%'|'.join(map(re.escape,k)),s): continue
            good=bool(w)
            if (ia>=0)==good: va+=1
            else: vb+=1
    if va and not vb: return 1,va
    if vb and not va: return 2,vb
    return 0,0

END=r'(?:勝利|一本勝ち|判定勝ち|一本勝利|優勝|準?決勝(?:戦)?(?:に|へ)?進出|勝ち|完勝|快勝|辛勝|圧勝|制覇|一本)(?:です|でした|した|しました|を(?:収め|飾|決め|果た|おさめ|挙げ|上げ|掴|つか|もの)[^。]{0,8}|となりました|となった|に(?:成功|輝)[^。]{0,6}|を?達成)?'
NGS=r'準決勝で|[1-9]回戦で|前回|昨年|去年|過去|先月|先週|かつて|以前|これまで|次戦|だろう|ではなく|戦では|目指|狙|期待|かと|ものの|なら|勝利して(?:いる|きた|います|おり)|勝ち上が|している|していた|しており|今年の|ことが|同階級|階級別で|リベンジ|雪辱|なるか|でしょう|あと一歩|寸前|せず|できな|連勝|チーム|道場|前の試合|初戦は|相手は|以外|連破|負傷|終止符|仕掛け|きたところ'
def strict(a,b,txt,final=False):
    ka,kb=keys(a,b),keys(b,a)
    t=re.sub(r'選手|さん','',nk('\n'.join(txt)).replace(' ',''))
    res=[]
    for s in re.split(r'[。\n!！?？]',t):
        if len(s)>70 or re.search(NGS,s): continue
        m=re.search(END+r'$',s)
        if not m: continue
        if re.search(LOS,s[:m.start()]) : continue
        if final and '進出' in s: continue
        if '・' in a+b and re.search(r'[ァ-ヴー]{3,}',s) and not any(x in s for x in keys(a,b)+keys(b,a)): continue
        A_=[k for k in ka if k in s]; B_=[k for k in kb if k in s]
        if bool(A_)==bool(B_): 
            if A_ and B_:
                # ＡがＢに〜で勝利／ＡがＢを〜
                pa=max(A_,key=len);pb=max(B_,key=len)
                if re.match(r'^.{0,12}%s(?:が|は).{0,20}%s(?:に|を|から|相手)'%(re.escape(pa),re.escape(pb)),s): res.append(1)
                elif re.match(r'^.{0,12}%s(?:が|は).{0,20}%s(?:に|を|から|相手)'%(re.escape(pb),re.escape(pa)),s): res.append(2)
            continue
        k=max(A_ or B_,key=len)
        if re.search(re.escape(k)+r'[^、]{0,4}(?:を|に|から|相手|戦|の(?!一本|勝|優|完|判|快|圧|辛))',s): continue
        if not re.search(re.escape(k)+r'(?:の|が|は|、|$)?',s): continue
        if not re.search(re.escape(k)+r'(?:の|が|は|、|勝|優|一本|判定)',s): continue
        res.append(1 if A_ else 2)
    if not res or len(set(res))>1: return 0
    return res[0]
