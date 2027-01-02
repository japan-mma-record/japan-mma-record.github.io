# 作業1 2027-01-03 44回目：キックの「KO」「TKO」だけの試合に、出典の結果の行の決まり手の中身（「KO（右ハイキック）」）を足すための突き合わせ。
# 2人の名前の行が近く（3行以内）にあり、そこから次の試合の前までに KO・TKO の行が1つだけあるもの。
# ○×（または「勝者：」）の勝者・KO/TKO の別・R がサイトと同じで、両方に時間があれば時間も同じものだけ。
# 中身は KO/TKO のすぐ後ろのかっこの中か「※」の後ろ。ジム名・人の名前・数字の入ったもの、長いもの（20字より上）は入れない。
import re,unicodedata
from score_match2_sagyo1 import nz,norm,mark_at,NEXT
BADK=re.compile(r'反則|失格|無効|没収|裁定|訂正|変更|ノーコンテスト|延長')
KOL=re.compile(r'(?<![A-Za-z])(T?KO)(?![A-Za-z])')
RR=re.compile(r'(?:第\s*)?(\d{1,2})\s*(?:R|Ｒ|ラウンド|回)(?!\s*制)')
TT=re.compile(r"(\d{1,2})\s*(?:分|'|’|′|:|：)\s*(\d{1,2})\s*(?:秒|\"|”|″)?")
TECH=re.compile(r'(?:右|左|ヒザ|膝|ハイ|ロー|ミドル|キック|パンチ|ストレート|フック|アッパー|ボディ|ヒジ|肘|前蹴り|テンカオ|カット|ドクター|タオル|レフェリー|ノックダウン|ダウン|蹴り|打撃|連打|後ろ回し|バックブロー|バックハンド|ジャブ|カウンター|ラッシュ|棄権|ギブアップ|フライング|飛び|首相撲|負傷|出血|セコンド|スピニング|回転|三日月|跳び)')
def detail_of(L,pos):
    s=L[pos:]
    m=re.match(r'T?KO\s*(?:勝ち)?\s*[（(]([^（()）○●×◯〇]{1,24})[）)]',s)
    d=None
    if m: d=m.group(1)
    else:
        m=re.search(r'[※＊]\s*([^\s※（()）、，,。/／○●×◯〇△▼]{1,24})',s)
        if m: d=m.group(1)
    if not d: return None
    d=d.strip(' 　:：')
    d=re.sub(r'[【】「」『』\[\]]','',d); d=re.sub(r'[:：]+','：',d).strip('：')
    if re.search(r'[:：]',d):   # 「レフェリーストップ：梅田」のようにレフェリーの名前が続くものは、名前を落とす
        h,tl=re.split(r'[:：]',d,1)
        if not TECH.search(tl): d=h.strip()
    if re.search(r'[\d○●×◯]',d): return None   # 「2R 1分」などは中身でない
    if not TECH.search(d): return None
    if len(d)>20: return None
    return d
def parse_ko(lines,NL,i,j,n1,n2,r):
    s,e=min(i,j),max(i,j)
    win=list(range(s,e+1)); k=e+1
    while k<len(lines) and k<=e+4 and not NEXT.search(lines[k]) and n1 not in NL[k] and n2 not in NL[k]:
        win.append(k); k+=1
    wtext='\n'.join(lines[x] for x in win)
    if BADK.search(wtext): return None
    kl=[x for x in win if KOL.search(norm(lines[x]))]
    if len(kl)!=1: return None
    L=norm(lines[kl[0]])
    ms=list(KOL.finditer(L))
    if not ms or len({x.group(1) for x in ms})!=1: return None   # 「TKO 4R 2’45″ TKO (タオル投入)」のように同じ語が2つ並ぶ書き方も読む
    m=ms[-1]; kind=m.group(1)
    if kind!=r[6]: return None
    # R と時間（KO の行の中、無ければ窓の中の1つだけ）
    # R・時間は KO の語のすぐ後ろ（無ければすぐ前）から読む。「3分3R」などの試合の形は除く
    RULE=re.compile(r'\d+\s*分\s*\d+\s*R|\d+\s*R\s*制|\d+分|\d+\s*戦|延長\s*\d*\s*R')
    aft=L[m.end():m.end()+28]; bef=L[max(0,ms[0].start()-24):ms[0].start()]
    bef=re.split(r'[）)]',bef)[-1]
    rs=set(RR.findall(RULE.sub(' ',aft))); ts=set(TT.findall(aft))
    if not rs:
        rs=set(RR.findall(RULE.sub(' ',bef))); ts=set(TT.findall(bef))
    if not rs and len(kl)==1:
        rs=set(x for y in win if y!=kl[0] for x in RR.findall(RULE.sub(' ',norm(lines[y]))) )
    if len(rs)!=1: return None
    R=int(rs.pop())
    if str(R)!=str(r[7]): return None
    if not ts:   # 「1R42秒」のように分の無い時間
        ss=set(re.findall(r'(?<![\d分:：\'’′])(\d{1,2})\s*秒', aft if RR.findall(RULE.sub(' ',aft)) else bef))
        ts={('0',x) for x in ss}
    if len(ts)>1: return None
    tsrc=''
    if ts:
        a,b=ts.pop()
        if int(b)>=60 or int(a)>5: return None
        tsrc=f'{int(a)}:{int(b):02d}'
    if tsrc and r[9] and tsrc!=r[9]: return None
    d=detail_of(L,m.start())
    if d:
        if any(nz(n) in nz(d) or nz(n)[:2] in nz(d) for n in (r[4],r[5])): d=None   # 「高芝がミドル級暫定王座に」のような文は入れない
    if d and re.search(r'なし|あり|ルール|王座|王者|タイトル|防衛|獲得|優勝|級|トーナメント|決勝|勝ち|デビュー|引退|[がはをにで]$',d): d=None
    m1=mark_at(NL[i],n1,n2); m2=mark_at(NL[j],n2,n1)
    mw=re.search(r'勝者[:：]?([^/／|｜]{2,30})',nz(wtext)); ww=None
    if mw:
        wn=mw.group(1)
        if n1 in wn and n2 not in wn: ww=1
        elif n2 in wn and n1 not in wn: ww=2
        else: return None
    if m1 and m2 and (m1=='W')==(m2=='W'): return None
    wm=(1 if (m1=='W' or m2=='L') else 2) if (m1 or m2) else None
    if wm and ww and wm!=ww: return None
    w=wm or ww
    if not w: return None
    q=re.sub(r'\s+',' ',lines[kl[0]].strip())[:80]
    if w!=int(r[8]): return ('bad','winner',q)
    if MODE=='time':
        if r[9] or not tsrc: return None
        return ('ok',tsrc,q)
    if not d: return None
    return ('ok',f'{kind}（{d}）',q)
MODE='method'
def find_ko(text, rows, src, note, tag, mode='method'):
    global MODE; MODE=mode
    lines=[l.strip() for l in text.split('\n') if l.strip()]
    NL=[nz(l) for l in lines]
    out=[];bad=[]
    for r in rows:
        if r[6] not in ('KO','TKO'): continue
        n1,n2=nz(r[4]),nz(r[5])
        if len(n1)<2 or len(n2)<2 or n1 in n2 or n2 in n1: continue
        i1=[i for i,l in enumerate(NL) if n1 in l]; i2=[i for i,l in enumerate(NL) if n2 in l]
        pairs=[(i,j) for i in i1 for j in i2 if abs(i-j)<=3]
        if not pairs or len(pairs)>8: continue
        res=[x for x in (parse_ko(lines,NL,i,j,n1,n2,r) for i,j in pairs) if x]
        oks={x[1] for x in res if x[0]=='ok'}
        if len(oks)==1 and not any(x[0]=='bad' for x in res):
            val=oks.pop(); q=next(x[2] for x in res if x[0]=='ok')
            if mode=='time':
                out.append((r[2],f'name:{r[4]} {r[5]}','time',val,f'{src}（{note}「{q}」。勝者・{r[6]}・R はサイトと同じ。前は時間が空。{tag}）'))
            else:
                out.append((r[2],f'name:{r[4]} {r[5]}','method',val,f'{src}（{note}「{q}」。勝者・KO/TKO・R{"・時間" if r[9] else ""}はサイトと同じ。前は「{r[6]}」。{tag}）'))
        elif res and not oks:
            x=res[0]; bad.append((r,x[1],x[2]))
    return out,bad
