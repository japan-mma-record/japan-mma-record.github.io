# 作業1 2027-01-03 43回目：試合の見出し（第N試合・▼）の無いページでも読める突き合わせ。
# 2人の名前の行が近く（3行以内）にあり、その直後（次の試合の○×の行・見出しの前まで）に「判定」の行（または採点だけの行）が1つだけあるものだけ。
# 名前の組が2つ以上あるとき（記事の文の中にも名前が出る）は、読めた組の答えが1つにそろうときだけ。
# 票の無い書き方（「判定(30-29 30-29 30-28)」「(29-27 29-27 29-27)」「副審：A30-29. B…」）は、採点から数えた票がサイトの票と同じときだけ（サイトが「判定」だけなら、引き分けの採点の無いときだけ）。
import re,unicodedata
DASH=str.maketrans({'−':'-','‐':'-','‑':'-','–':'-','—':'-','－':'-','ー':'ー'})
def norm(s): return unicodedata.normalize('NFKC',s).translate(DASH)
def nz(s):
    s=unicodedata.normalize('NFKC',s)
    return re.sub(r'[\s・=＝\.\-‐☆★･]','',s)
BAD=re.compile(r'延長|負傷|偶発|ドクター|減点|反則|失格|マスト|イエロー|レッド|無効|没収|裁定|訂正|変更')
NEXT=re.compile(r'^[○◯×●✕▼■◆【＜<]|第\s*\d+\s*試合|セミファイナル|メインイベント')
SC=re.compile(r'(?<![\d.\'"])(\d{1,2})\s*[-:]\s*(\d{1,2})(?![\d\'"])(?:\s*[x×]\s*([23])(?!\d))?')
def scores(s):
    s=norm(s)
    s=re.sub(r'(?:三者|3者|ジャッジ三者|ジャッジ3者|3人|三人)(?:とも|共)\s*(\d{1,2}\s*-\s*\d{1,2})(?![\d\s]*[x×])',lambda m:', '.join([m.group(1)]*3),s)
    out=[]
    for m in SC.finditer(s):
        x,y=int(m.group(1)),int(m.group(2))
        if not (5<=x<=50 and 5<=y<=50 and abs(x-y)<=6): return None
        out += [(x,y)]*(int(m.group(3)) if m.group(3) else 1)
    return out
def mark_at(line,name,other):
    i=line.find(name)
    pre=line[max(0,i-3):i]
    if other in pre: pre=pre[pre.rfind(other)+len(other):]
    for ch in pre[::-1]:
        if ch in '○◯〇': return 'W'
        if ch in '×●✕': return 'L'
    post=line[i+len(name):]
    post=re.sub(r'^[（(][^）)]*[）)]','',post)[:2]
    if other in post: return ''
    for ch in post:
        if ch in '○◯〇': return 'W'
        if ch in '×●✕': return 'L'
    return ''
VOTE=re.compile(r'判定\s*[(（\[]?\s*(\d)\s*[-対]\s*(\d)(?!\d)(.*)')
def parse_pair(lines,NL,i,j,n1,n2,r):
    s,e=min(i,j),max(i,j)
    win=list(range(s,e+1))
    def sc3(x):
        L=norm(lines[x]); m=VOTE.search(L)
        if m: L=m.group(3)
        elif '判定' in L: L=L[L.find('判定'):]
        z=scores(L)
        return z is not None and len(z)>=3
    def has_res(x):
        L=norm(lines[x]); z=scores(L)
        return bool(re.search(r'判定',L)) or (z is not None and len(z)>=3)
    k=e+1
    got=[x for x in win if has_res(x)]
    # 採点が後ろの行に続く書き方（「判定3-0」の次の行に採点、「主審」「副審」の行）を読むため、結果の行のあとも2行まで見る
    done0=any(sc3(x) for x in got)
    while not done0 and k<len(lines) and k<=e+6 and not NEXT.search(lines[k]) and n1 not in NL[k] and n2 not in NL[k]:
        win.append(k)
        if has_res(k): got.append(k)
        k+=1
        if got:
            if any(sc3(x) for x in got): break
            if k-got[0]>3: break
    wtext='\n'.join(lines[x] for x in win)
    if BAD.search(wtext): return None
    jl=[x for x in win if '判定' in lines[x]]
    if len(jl)>1: return None
    sl=[x for x in win if (lambda z: z is not None and len(z)>=3)(scores(lines[x]))]
    a=b=None; vq=''; sq=''
    if jl:
        L=norm(lines[jl[0]]); vq=lines[jl[0]]
        m=VOTE.search(L)
        if m: a,b=int(m.group(1)),int(m.group(2))
    # 採点の行：票の行の残り、またはそのあとの行。名前の行なら名前を除く
    ss=None
    if jl and a is not None:
        rest=VOTE.search(norm(lines[jl[0]])).group(3)
        for n in (r[4],r[5]): rest=rest.replace(norm(n),' ')
        z=scores(rest)
        if z: ss=z; sq=''
        else:
            after=[x for x in sl if x>jl[0]]
            if len(after)>=1:
                x=after[0]
                if any(nz(n) in NL[x] for n in (r[4],r[5])): return None
                ss=scores(lines[x]); sq=lines[x]
    else:
        cands=[x for x in sl if not (n1 in NL[x] or n2 in NL[x]) or x in jl]
        if len(cands)!=1: return None
        x=cands[0]; L=norm(lines[x])
        if x in jl: L=L[L.find('判定'):]
        ss=scores(L); sq=lines[x]
    voteonly = (not ss) and a is not None and r[6]=='判定' and a!=b and a+b in (2,3,5)   # サイトが「判定」だけで、出典に票だけあるとき
    if not voteonly and (not ss or len(ss) not in (3,5)): return None
    m1=mark_at(NL[i],n1,n2); m2=mark_at(NL[j],n2,n1)
    mw=re.search(r'勝者[:：]?([^/／判|｜]{2,30})',nz(wtext))
    ww=None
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
    q=re.sub(r'\s+',' ',(vq+(' '+sq if sq and sq!=vq else '')).strip())[:90]
    if w!=int(r[8]): return ('bad','winner',q)
    if voteonly: return ('ok',f'判定{max(a,b)}-{min(a,b)}',q)
    sv=re.match(r'判定(\d)-(\d)$',r[6]); site=(int(sv.group(1)),int(sv.group(2))) if sv else None
    cand=[]
    if a is not None:
        if a+b>len(ss): return None
        for A,B,S in ((a,b,ss),(b,a,[(y,x) for x,y in ss])):
            wins=sum(1 for x,y in S if x>y); loss=sum(1 for x,y in S if x<y)
            if A>B and (wins,loss)==(A,B): cand.append((A,B,S))
    else:
        if site is None and any(x==y for x,y in ss): return None
        for S in (ss,[(y,x) for x,y in ss]):
            wins=sum(1 for x,y in S if x>y); loss=sum(1 for x,y in S if x<y)
            if wins>loss: cand.append((wins,loss,S))
    if len(cand)!=1: return ('bad','votes',q)
    A,B,S=cand[0]
    if site and site!=(A,B): return ('bad','sitevote',q)
    return ('ok',f'判定{A}-{B}（'+'・'.join(f'{x}-{y}' for x,y in S)+'）',q)
def find2(text, rows, src, note, tag):
    lines=[l.strip() for l in text.split('\n') if l.strip()]
    NL=[nz(l) for l in lines]
    out=[];bad=[]
    for r in rows:
        if r[6].startswith('延長'): continue   # 延長の試合は find_ext だけで読む（作業1 44回目）
        n1,n2=nz(r[4]),nz(r[5])
        if len(n1)<2 or len(n2)<2 or n1 in n2 or n2 in n1: continue
        i1=[i for i,l in enumerate(NL) if n1 in l]; i2=[i for i,l in enumerate(NL) if n2 in l]
        pairs=[(i,j) for i in i1 for j in i2 if abs(i-j)<=3]
        if not pairs or len(pairs)>8: continue
        res=[x for x in (parse_pair(lines,NL,i,j,n1,n2,r) for i,j in pairs) if x]
        oks={x[1] for x in res if x[0]=='ok'}
        if len(oks)==1 and not any(x[0]=='bad' for x in res):
            val=oks.pop(); q=next(x[2] for x in res if x[0]=='ok')
            out.append((r[2],f'name:{r[4]} {r[5]}','method',val,f'{src}（{note}「{q}」。採点の票と勝者はサイトと同じ。{tag}）'))
        elif res and not oks:
            x=res[0]; bad.append((r,x[1],x[2]))
    return out,bad

# 延長判定（作業1 43回目）：サイトが「延長判定2-1」などのとき、延長の判定の行（「延長判定2-1 ※10-9、9-10、10-9」）の1ラウンドの採点だけ。再延長・負傷・減点などは読まない。
BADX=re.compile(r'再延長|負傷|偶発|ドクター|減点|反則|失格|イエロー|レッド|無効|没収|裁定|訂正|変更')
def scores1(s):
    s=norm(s); s=re.sub(r'(?:三者|3者|ジャッジ三者|3人|三人)(?:とも|共)\s*(\d{1,2}\s*-\s*\d{1,2})(?![\d\s]*[x×])',lambda m:', '.join([m.group(1)]*3),s)
    out=[]
    for m in SC.finditer(s):
        x,y=int(m.group(1)),int(m.group(2))
        if not (6<=x<=10 and 6<=y<=10 and abs(x-y)<=3): return None
        out += [(x,y)]*(int(m.group(3)) if m.group(3) else 1)
    return out
def parse_ext(lines,NL,i,j,n1,n2,r):
    s,e=min(i,j),max(i,j)
    win=list(range(s,e+1)); k=e+1
    EXTR=re.compile(r'延長\s*(?:R\s*)?判定|延長[^判]{0,8}判定|延長\s*R?\s*\d\s*-\s*\d')   # 「本戦 1-0（…） 延長 3-0（10-9,…）」の形も読む（作業1 44回目）
    ext=[x for x in win if EXTR.search(norm(lines[x]))]
    while not ext and k<len(lines) and k<=e+6 and not NEXT.search(lines[k]) and n1 not in NL[k] and n2 not in NL[k]:
        win.append(k)
        if EXTR.search(norm(lines[k])): ext.append(k)
        k+=1
    if len(ext)!=1: return None
    x=ext[0]; L=norm(lines[x]); L=L[L.find('延長'):]
    if not re.match(r'延長[^判]{0,8}判定',L): L=re.sub(r'^延長\s*R?\s*','延長判定',L)
    # 延長の行のあと1行だけ採点の続きを見る
    wtext='\n'.join(lines[y] for y in win)
    if BADX.search(wtext): return None
    m=VOTE.search(L)
    if not m: return None
    a,b=int(m.group(1)),int(m.group(2)); rest=m.group(3)
    for n in (r[4],r[5]): rest=rest.replace(norm(n),' ')
    if '判定' in rest: return None
    ss=scores1(rest); sq=''
    if not ss and x+1<len(lines) and not NEXT.search(lines[x+1]) and n1 not in NL[x+1] and n2 not in NL[x+1] and '判定' not in lines[x+1] and not BADX.search(lines[x+1]):
        ss=scores1(lines[x+1]); sq=lines[x+1]
    if not ss or len(ss) not in (3,5) or a+b>len(ss): return None
    m1=mark_at(NL[i],n1,n2); m2=mark_at(NL[j],n2,n1)
    mw=re.search(r'勝者[:：]?([^/／判|｜]{2,30})',nz(wtext)); ww=None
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
    q=re.sub(r'\s+',' ',(lines[x]+(' '+sq if sq else '')).strip())[:90]
    if w!=int(r[8]): return ('bad','winner',q)
    cand=[]
    for A,B,S in ((a,b,ss),(b,a,[(y,x2) for x2,y in ss])):
        wins=sum(1 for p,q2 in S if p>q2); loss=sum(1 for p,q2 in S if p<q2)
        if A>B and (wins,loss)==(A,B): cand.append((A,B,S))
    if len(cand)!=1: return ('bad','votes',q)
    A,B,S=cand[0]
    sv=re.match(r'延長判定(\d)-(\d)$',r[6])
    if not sv or (int(sv.group(1)),int(sv.group(2)))!=(A,B): return ('bad','sitevote',q)
    return ('ok',f'延長判定{A}-{B}（'+'・'.join(f'{p}-{q2}' for p,q2 in S)+'）',q)
def find_ext(text, rows, src, note, tag):
    lines=[l.strip() for l in text.split('\n') if l.strip()]
    NL=[nz(l) for l in lines]
    out=[];bad=[]
    for r in rows:
        if not re.fullmatch(r'延長判定\d-\d',r[6]): continue
        n1,n2=nz(r[4]),nz(r[5])
        if len(n1)<2 or len(n2)<2 or n1 in n2 or n2 in n1: continue
        i1=[i for i,l in enumerate(NL) if n1 in l]; i2=[i for i,l in enumerate(NL) if n2 in l]
        pairs=[(i,j) for i in i1 for j in i2 if abs(i-j)<=3]
        if not pairs or len(pairs)>8: continue
        res=[x for x in (parse_ext(lines,NL,i,j,n1,n2,r) for i,j in pairs) if x]
        oks={x[1] for x in res if x[0]=='ok'}
        if len(oks)==1 and not any(x[0]=='bad' for x in res):
            val=oks.pop(); q=next(x[2] for x in res if x[0]=='ok')
            out.append((r[2],f'name:{r[4]} {r[5]}','method',val,f'{src}（{note}「{q}」。延長の採点の票と勝者はサイトと同じ。{tag}）'))
        elif res and not oks:
            x=res[0]; bad.append((r,x[1],x[2]))
    return out,bad
