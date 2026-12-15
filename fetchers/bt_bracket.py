"""ブルテリア（浜松）の大会のトーナメント表（PDF）と公式結果から、試合を入れる（作業G 2026-12-15）

出典：大会の前に公開されるトーナメント表（http://www.bullterrier.co.jp/copabullterrier/○○chave.pdf。ブルテリアブログの
「トーナメント表公開しました」の記事にリンクがある）と、大会の後の公式結果の記事（bjj.livedoor.biz）。

決まり：
- 表の線のつながりと順位の両方から勝ち負けがはっきり決まる試合だけを入れる。
    決勝＝優勝と準優勝、準決勝＝決勝に出た選手と3位の選手。3人の区分（1試合目の敗者が2試合目に出る形）は、
    3位が1試合目の選手のときだけ1試合目・2試合目も決まる。
- 順位に名前の無い選手の試合（1回戦など）は、欠場だったかもしれないので入れない。
- 同じ所属どうしの試合は、試合をせずに順位を決めることがあるので入れない。
- 表の形と順位が食い違う区分は、区分ごと入れない。決まり手は出典に無いので空にする。
- 名前は、入賞者（data/podium.tsv・data/auto/bullterrier/podium.tsv）にある人はその表記、無い人は記事か表の表記のまま。漢字は足さない。
確認：試合の写真の記事から別に入れてあった29試合と、勝者が29試合とも同じだった。

出す所：data/auto/bullterrier_bracket/（events・bouts・gyms・mats・done.tsv）。build.py は data/bjj_reports と同じように読む。
自動：GitHub Actions の bullterrier.yml（公式結果の取り込みのすぐ後）。pdfplumber が要る。
使い方：python3 fetchers/bt_bracket.py            一覧の1〜3ページ目から、まだ入れていない表を探して入れる
        python3 fetchers/bt_bracket.py --dry      書かずに表示（もう入れた表も読み直して数を出す）
"""
import collections, csv, difflib, hashlib, io, os, re, sys, unicodedata, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'data', 'auto', 'bullterrier_bracket')
nk = lambda s: unicodedata.normalize('NFKC', s or '')


def divs(path):
    """PDF を読んで、区分ごとの（見出し・人数・選手・試合番号の位置）を返す"""
    import pdfplumber, statistics
    out=[]
    for pn,pg in enumerate(pdfplumber.open(path).pages):
        W=pg.extract_words(keep_blank_chars=True,x_tolerance=2,y_tolerance=2)
        hd=[w for w in W if re.fullmatch(r'\s*\d+\s*名\s*',nk(w['text']))]
        hd.sort(key=lambda w:w['top'])
        R=pg.rects+pg.lines
        for i,h in enumerate(hd):
            y0=h['bottom'];y1=hd[i+1]['top'] if i+1<len(hd) else pg.height
            mid=(h['top']+h['bottom'])/2
            title=' '.join(w['text'] for w in sorted((w for w in W if w is not h and abs((w['top']+w['bottom'])/2-mid)<5),key=lambda w:w['x0']))
            # 選手の枠の横線（左の列）
            x0=min((r['x0'] for r in R if r['top']>y0 and r['bottom']<y1 and r['x1']-r['x0']>60),default=None)
            if x0 is None: out.append(dict(page=pn+1,title=nk(title),n=int(re.match(r'\s*(\d+)',nk(h['text']))[1]),ent=[],bad='枠なし')); continue
            hs=[r for r in R if y0<r['top']<y1 and r['bottom']-r['top']<2.5 and abs(r['x0']-x0)<3 and r['x1']-r['x0']>60]
            xr=statistics.median([r['x1'] for r in hs]) if hs else 0
            ys=sorted((r['top']+r['bottom'])/2 for r in R if y0<r['top']<y1 and r['bottom']-r['top']<2.5 and abs(r['x0']-xr)<3 and r['x1']-r['x0']>15)
            yy=[]
            for y in ys:
                if not yy or y-yy[-1]>6: yy.append(y)
            ws=[w for w in W if w['x1']<xr+8 and w['x0']>x0-8]
            ct=lambda w:(w['top']+w['bottom'])/2
            ent=[(d,nk(' '.join(w['text'] for w in ws if d-14<ct(w)<d)).strip(),nk(' '.join(w['text'] for w in ws if d<ct(w)<d+11)).strip()) for d in yy]
            nodes=[((w['x0']+w['x1'])/2,(w['top']+w['bottom'])/2) for w in W if y0<w['top']<y1 and re.fullmatch(r'[A-Z]{0,2}\s*\d{1,3}',nk(w['text']).strip()) and w['x0']>xr]
            out.append(dict(page=pn+1,title=nk(title),n=int(re.match(r'\s*(\d+)',nk(h['text']))[1]),ent=ent,nodes=nodes))
    return out


def tree(d):
    """選手の木。3人の区分は '3'"""
    E=[e for e in d['ent']]
    if d['n']==3 and len(E)==4 and '敗者' in E[3][1]: return ('3',[E[0],E[1],E[2]])
    E=[e for e in E if e[1]]
    if any('敗者' in e[1] for e in E): return None
    if len(E)!=d['n']: return None
    if d['n']==1: return None
    if d['n']==2: return ('T',(0,1),E)
    pool=[(e[0],k) for k,e in enumerate(E)]
    N=sorted(d['nodes'],key=lambda n:(n[0],n[1]))
    if len(N)!=len(E)-1: return None
    # 列ごと（x の近いもの）にまとめて、上下の真ん中に来る隣どうしをつなぐ
    cols=[]
    for x,y in N:
        if cols and x-cols[-1][0]<12: cols[-1][1].append(y)
        else: cols.append([x,[y]])
    for x,ysx in cols:
        np=[]
        for y in ysx:
            c=sorted((abs((pool[i][0]+pool[i+1][0])/2-y),i) for i in range(len(pool)-1))
            if not c or c[0][0]>d.get('tol',6) or (len(c)>1 and c[1][0]-c[0][0]<d.get('gap',2)): return None
            np.append((c[0][1],y))
        ix=[i for i,_ in np]
        if len(set(ix))!=len(ix) or any(i+1 in ix for i in ix): return None
        for i,y in sorted(np,reverse=True): pool[i:i+2]=[(y,(pool[i][1],pool[i+1][1]))]
    return ('T',pool[0][1],E) if len(pool)==1 else None

key=lambda s: re.sub(r"[\s・･=＝.\-ー'`’,]",'',nk(s)).lower()


def rom(s): # ローマ字：語の順を問わない
    s=unicodedata.normalize('NFD',nk(s)); s=''.join(c for c in s if not unicodedata.combining(c)).lower()
    return ' '.join(sorted(re.findall('[a-z]+',s)))


def keys(e):
    n=e[1]; ks=set()
    m=re.match(r'^(.*?)\s*\[(.*?)\]?\s*$',n)
    if m: 
        if m[1].strip(): ks.add(key(m[1])); ks.add('r:'+rom(m[1])) if rom(m[1]) else 0
        if rom(m[2]): ks.add('r:'+rom(m[2])); ks.add('c:'+rom(m[2]).replace(' ',''))
    else: ks.add(key(n)); ks.add('r:'+rom(n))
    ks.discard('r:'); ks.discard('')
    return ks


def pkeys(r):
    ks=set()
    for n in(r['name_ja'],r['name_en']):
        if n: ks.add(key(n)); 
        if n and rom(n): ks.add('r:'+rom(n)); ks.add('c:'+''.join(re.findall('[a-z]+',rom(n)))) 
    ks.discard('r:'); return ks


BELT=[('白','白帯'),('灰','灰帯'),('黄','黄帯'),('橙','橙帯'),('オレンジ','橙帯'),('燈','橙帯'),('緑','緑帯'),('青','青帯'),('紫','紫帯'),('茶','茶帯'),('黒','黒帯')]
WT=['ライトフェザー','フェザー','ルースター','ミディアムヘビー','スーパーヘビー','ウルトラヘビー','ライト','ミドル','ヘビー']


def feat(t):
    t=nk(t); b=frozenset(v for k,v in BELT if re.search(k+r'(?:帯|[・/]|$)',t)) 
    w='オープン' if re.search('オープン|アブソ|Absoluto|無差別',t) else next((x for x in WT if x+'級' in t),'')
    return b,w,'女' in t


def leaves(t): return [t] if isinstance(t,int) else leaves(t[0])+leaves(t[1])


KA=dict(zip('アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲンガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ','a i u e o ka ki ku ke ko sa shi su se so ta chi tsu te to na ni nu ne no ha hi fu he ho ma mi mu me mo ya yu yo ra ri ru re ro wa o n ga gi gu ge go za ji zu ze zo da ji zu de do ba bi bu be bo pa pi pu pe po vu'.split()))
def kr(s):
    s=nk(s); s=''.join(chr(ord(c)+96) if 'ぁ'<=c<='ゖ' else c for c in s); o=''
    for c in s:
        if c in KA: o+=KA[c]
        elif c in 'ァィゥェォ': o=o[:-1]+dict(zip('ァィゥェォ','aiueo'))[c]
        elif c in 'ャュョ': o=o[:-1]+dict(zip('ャュョ',('ya','yu','yo')))[c]
        elif c in 'ーッ': pass
        else: o+=' ' if c in '・ ' else c
    return o
def simp(s):
    s=''.join(c for c in unicodedata.normalize('NFD',s) if not unicodedata.combining(c)).lower()
    s=re.sub('[^a-z ]','',s)
    for a,b in(('ph','f'),('th','t'),('sh','s'),('ch','s'),('ts','s'),('tsu','s'),('l','r'),('v','b'),('c','k'),('w','u'),('y','i'),('x','s'),('z','s'),('j','s'),('h',''),('q','k')): s=s.replace(a,b)
    return sorted(re.sub(r'(.)\1','\\1',t) for t in s.split() if t)
def sim(a,b):
    """ローマ字どうし（語ごと）の似かた"""
    A,B=simp(a),simp(b)
    if not A or not B: return 0
    if len(A)>len(B): A,B=B,A
    B=list(B);t=0
    for x in sorted(A,key=len,reverse=True):
        if not B: break
        r,y=max((difflib.SequenceMatcher(None,re.sub('[aiueo]','',x),re.sub('[aiueo]','',y)).ratio()*.5+difflib.SequenceMatcher(None,x,y).ratio()*.5,y) for y in B); t+=r;B.remove(y)
    return t/len(A)
def names(e):
    n=e[1]; m=re.match(r'^(.*?)\s*\[(.*?)\]?\s*$',n)
    return (m[1].strip(),m[2].strip()) if m else (n,'')
def score(e,r):
    """r=dict(line=…)（記事の行） または name_ja/name_en"""
    J,Rm=names(e)
    if 'line' in r:
        l=key(r['line'])
        for x in(e[1],J): 
            if key(x) and len(key(x))>=(2 if re.search('[一-龥]',x) else 5) and l.startswith(key(x)): return 1.0
        nm=r['line']; m=re.match(r'^(.*?)\s*\[(.*?)\]',nm)
        if m and rom(m[2]) and rom(m[2])==rom(Rm or J): return .98
        nm=m[1] if m else re.split(r'[(]',nm)[0] if '(' in nm else nm
        toks=nm.split(); cand=[nm]+[' '.join(toks[:k]) for k in range(1,len(toks))]
    else:
        if keys(e)&pkeys(r): return 1.0
        cand=[x for x in(r['name_ja'],r['name_en']) if x]
    b=0
    for c in cand:
        for t in(J,Rm):
            if not t: continue
            if key(c)==key(t): return 1.0
            x,y=kr(c),kr(t)
            if re.search('[一-龥]',x) or re.search('[一-龥]',y):
                if re.search('[一-龥]',x) and re.search('[一-龥]',y):
                    s=difflib.SequenceMatcher(None,key(c),key(t)).ratio(); b=max(b,s*.95 if s>=.66 else 0)
                continue
            if len(x.split())<2 and len(y.split())>1: 
                s=difflib.SequenceMatcher(None,''.join(sorted(simp(x))),''.join(simp(y))).ratio()
            else: s=sim(x,y)
            b=max(b,s*.95)
    return b
def assign(E,rs):
    S=[[score(e,r) for e in E] for r in rs]; pl={}; used=set()
    for lim in(.97,.66,):
        for ri in range(len(rs)):
            if ri in used: continue
            c=sorted(((S[ri][i],i) for i in range(len(E)) if i not in pl),reverse=True)
            if c and c[0][0]>=lim and (len(c)<2 or c[0][0]-c[1][0]>.12): 
                # ほかの行のほうが合うなら見送る
                if any(S[q][c[0][1]]>c[0][0]+.05 for q in range(len(rs)) if q not in used and q!=ri): continue
                pl[c[0][1]]=ri; used.add(ri)
    if len(E)==2 and len(rs)==2 and len(pl)==1: pl[1-next(iter(pl))]=1-next(iter(pl.values()))
    return pl
def bonsai(t): t=key(t); return 'bonsai' if re.search('bonsai|ボンサイ',t) else t
def divname(t):
    t=nk(t); m=re.match(r'^(女子|男子)?\s*(.*?)\s*([ぁ-んァ-ヶ一-龥・/]+帯)',t)
    b,w,f=feat(t); belt='/'.join(v.replace('帯','') for k,v in BELT if v in b and k!='オレンジ' and k!='燈')+'帯'
    m=re.search(r'(マーティーマイト|ピーウィー|ジュニア|ティーン|ジュブナイル|トドラー|プレティーン|アダルト|マスター|シニア|プレミリン)\s*[\d-]*(?:/[ァ-ヶー]+\s*[\d-]*)?',t)
    if not m: return ''
    return ('女子' if f else '')+re.sub(r'\s','',m[0]).replace('/','・')+belt+' '+('オープンクラス' if w=='オープン' else w+'級')


def match(pdf,rows,pod):
    """pdf＝表のファイル、rows＝記事の（区分の見出し, 順位, 行）の一覧、pod＝その大会の入賞者（podium.tsv の行）。試合の一覧と数を返す"""
    st=collections.Counter(); out=[]; bad=[]
    R_=collections.OrderedDict()
    for dv,p,l in rows: R_.setdefault(('記事',dv),[]).append(dict(line=l,place=p))
    for r in pod: R_.setdefault(('入賞',r['division']),[]).append(dict(r,place=int(r['place']) if (r['place'] or '').isdigit() else 9))
    site=[(r['division'],r) for r in pod]
    for d in divs(pdf):
        if d['n']==1 or not d['ent']: st['1人']+=1; continue
        t=tree(d)
        if not t: st['読めない']+=1; continue
        E=t[1] if t[0]=='3' else t[2]; f=feat(d['title']); c=[]
        for (src,dv),rs in R_.items():
            g=feat(dv)
            if g[1]!=f[1] or g[2]!=f[2] or (f[0] and g[0] and not(f[0]&g[0])): continue
            pl=assign(E,rs)
            if pl: c.append((round(len(pl)/len(rs),3),len(pl),src=='記事',dv,rs,pl))
        c.sort(key=lambda x:(-x[1],-x[0],-x[2]))
        if not c: st['結果と結べない']+=1; bad.append(('NO',d['title'],[e[1] for e in E])); continue
        c2=[x for x in c if x[:2]==c[0][:2] and x[2]==c[0][2]]
        if len(c2)>1:
            ag=lambda s:(re.search(r'マーティーマイト|ピーウィー|ジュニア|プレティーン|ティーン|ジュブナイル|トドラー|アダルト|マスター|シニア|プレミリン',nk(s)) or [''])[0]+''.join(re.findall(r'(?:マスター|シニア|ジュニア|ティーン|ピーウィー|マイト)\s*([\d-]+)',nk(s)))
            c2=[x for x in c2 if ag(x[3])==ag(d['title'])] or c2
        if len(c2)>1: st['あいまい']+=1; bad.append(('あいまい',d['title'],c2[0][3],c2[1][3])); continue
        q,_,_,dv,rs,pl=c2[0]; st['区分']+=1
        place=lambda i: rs[pl[i]]['place'] if i in pl else 9
        B=[]
        if t[0]=='3':
            o={place(i):i for i in range(3)}
            if {1,2}<=set(o):
                B.append((o[1],o[2],'決勝'))
                if o.get(3) in(0,1): l=o[3]; B+= [(1-l,l,'1回戦'),(2,l,'準決勝')]
            else: st['1・2位がそろわない']+=1; bad.append(('12',d['title'],[(e[1],place(i)) for i,e in enumerate(E)],[r.get('line') or r['name_ja'] for r in rs]))
        else:
            def win(x):
                if isinstance(x,int): return x
                L=leaves(x); m=min(place(i) for i in L); z=[i for i in L if place(i)==m]
                return z[0] if m<9 and len(z)==1 else None
            conf=[]
            def walk(x,dep):
                if isinstance(x,int): return
                a,b=win(x[0]),win(x[1])
                if a is not None and b is not None:
                    pa,pb=place(a),place(b)
                    if (dep==0 and {pa,pb}=={1,2}) or (dep==1 and {pa,pb} in({1,3},{2,3})): B.append((a,b,'決勝' if dep==0 else '準決勝') if pa<pb else (b,a,'決勝' if dep==0 else '準決勝'))
                    elif pa!=9 and pb!=9: conf.append((dep,pa,pb))
                    else: st['相手が入賞に無い%d'%dep]+=1 if dep<2 else 0
                walk(x[0],dep+1);walk(x[1],dep+1)
            walk(t[1],0)
            if any(x[0]==0 or (x[0]==1) for x in conf): st['表と順位が合わない']+=1; bad.append(('食い違い',d['title'],conf,[(e[1],place(i)) for i,e in enumerate(E)],[r.get('line') or r['name_ja'] for r in rs])); continue
        def who(i):
            r=rs[pl[i]]; J,Rm=names(E[i])
            if 'line' not in r: return (r['name_ja'] or r['name_en']),r['team'] or E[i][2],1
            c=[r2 for dv2,r2 in site if int(r2['place'] or 9)==r['place'] and (feat(dv2)[1:]==f[1:]) and (feat(dv2)[0]&f[0] or not f[0])
               and any(x and len(key(x))>1 and key(r['line']).startswith(key(x)) for x in(r2['name_ja'],r2['name_en']))]
            if c: return c[0]['name_ja'] or c[0]['name_en'],c[0]['team'] or E[i][2],1
            # サイトの入賞者に無い人：表の名前（日本語があれば日本語）
            x=re.sub(r'\s+','',J) if re.search('[一-龥ぁ-ん]',J) else (re.sub(r'\s+','・',J) if re.search('[ァ-ヶ]',J) else J)
            return x,E[i][2],0
        sd=[dv2 for dv2,r2 in site if feat(dv2)==f or (feat(dv2)[1:]==f[1:] and feat(dv2)[0]&f[0])]
        nmset={key(who(i)[0]) for i in pl}
        sd=collections.Counter(dv2 for dv2,r2 in site if dv2 in sd and key(r2['name_ja'] or r2['name_en']) in nmset).most_common(2)
        dn=sd[0][0] if sd and (len(sd)<2 or sd[0][1]>sd[1][1]) else divname(d['title'])
        if not dn: st['区分名なし']+=1; continue
        for w,l,lab in B:
            (a,ta,s1),(b,tb,s2)=who(w),who(l)
            if bonsai(E[w][2])==bonsai(E[l][2]) or bonsai(ta)==bonsai(tb): st['同門']+=1; continue
            st['試合']+=1; st['新しい名前']+=(not s1)+(not s2)
            out.append(dict(div=dn,lab=lab,a=a,b=b,ta=ta,tb=tb,title=d['title'],src=dv,ea=E[w][1],eb=E[l][1],la=rs[pl[w]].get('line',''),lb=rs[pl[l]].get('line','')))
    return st,out,bad


def res_rows(lines):
    """公式結果の記事の本文の行から（区分の見出し, 順位, 行）"""
    rows=[];div='';sex='';hd=''
    for l in lines:
        l=re.sub(r'\s+',' ',nk(l)).strip()
        if re.match(r'^■? ?女子',l) and len(l)<25: sex='女子 '
        elif re.match(r'^■? ?(男子|男女)',l) and len(l)<25: sex=''
        m=re.match(r'^(準優勝|優 ?勝|(\d) ?位)[ :：]*(.+)$',l)
        if m:
            p=2 if m[1]=='準優勝' else 1 if '優' in m[1] else int(m[2])
            if div:
                x=m[3].strip(); ps=[x]
                if len(re.findall(r'\(',x))>1: ps=[y.strip() for y in re.findall(r'[^()]+\([^()]*(?:\([^()]*\)[^()]*)*\)',x)] or [x]   # 3位が2人、1行に書いてある
                for y in ps: rows.append((sex+div,p,y))
        elif len(l)<130 and re.search('帯|Branca|Azul|Cinza',l) and re.search(r'級|オープン|アブソ|Absoluto|無差別',l): div=l
        elif len(l)<60 and re.search('帯',l) and not re.search('。|、',l): hd=l.strip('<>《》【】■● '); div=''; sex='女子 ' if '女' in hd else '' if re.search('男子',hd) else sex
        elif hd and len(l)<45:
            w=re.match(r'^[<【]?(ライトフェザー|フェザー|ルースター|ミディアムヘビー|スーパーヘビー|ウルトラヘビー|ライト|ミドル|ヘビー|オープンクラス|アブソルート|無差別)',l)
            if w: div=hd+' '+w[1]+('級' if not re.search('オープン|アブソ|無差別',w[1]) else '')
    return rows


def read(p):
    return list(csv.DictReader(open(p,encoding='utf-8'),delimiter='\t')) if os.path.exists(p) else []


def to_rows(bs,eid,date,name,src,have=(),en=False):
    """match の結果を4つの表の行にする"""
    bo=[];gy=[];mt=[];seen=set(have)
    for o in bs:
        a,b=o['a'],o['b']; p=(eid,frozenset((key(a),key(b))),o['div'],o['lab'])
        if not (en or re.search('[白灰黄橙緑青紫茶黒]帯',o['div'])) or len(key(a))<2 or len(key(b))<2 or len(p[1])<2 or p in seen or re.search('[?\ufffd]',a+b): continue
        seen.add(p); n=len(bo)+1
        bo.append(dict(event_id=eid,match_no=n,fighter1=a,fighter2=b,winner=1,weight=o['div'],rule='グラップリング' if re.search(r'ノーギ|no-?gi',name,re.I) else '柔術'))
        for x,t in((a,o['ta']),(b,o['tb'])):
            if t: gy.append(dict(event_id=eid,match_no=n,name=x,gym=t,source=src))
        mt.append(dict(date=date,fighter1=a,fighter2=b,division=o['div'],label=o['lab']))
    return bo,gy,mt


def add(f,rows):
    cols=open(os.path.join(ROOT,'data','bjj_reports',f+'.tsv'),encoding='utf-8').readline().rstrip('\n').split('\t')
    p=os.path.join(OUT,f+'.tsv'); new=not os.path.exists(p)
    with open(p,'a',encoding='utf-8',newline='') as h:
        w=csv.DictWriter(h,cols,delimiter='\t',lineterminator='\n',restval='',extrasaction='ignore')
        if new: w.writeheader()
        w.writerows(rows)


def stem(u): return re.sub(r'chave\.pdf$','',u.split('/')[-1])


def main():
    import tempfile
    import bullterrier as BT
    dry='--dry' in sys.argv
    done={r['stem'] for r in read(os.path.join(OUT,'done.tsv'))}
    charts={}; arts=[]
    for pg in(1,2,3):
        h=BT.fetch(BT.LIST+('?p=%d'%pg if pg>1 else ''))
        arts+=[x for x in BT.article_links(h) if x not in arts]
        for c in re.split(r'class="article-title',h)[1:]:
            d=re.search(r'(20\d\d)年\s*(\d{1,2})月\s*(\d{1,2})日\s*[(（]',re.sub('<[^>]+>','',c.split('article-body',1)[-1]))   # 本文の最初の開催日
            for u in re.findall(r'https?://www\.bullterrier\.co\.jp/[^"\'<> ]+chave\.pdf',c):
                if d: charts.setdefault(stem(u),(u,'%s-%02d-%02d'%(d[1],int(d[2]),int(d[3]))))
    pod=read(os.path.join(ROOT,'data','podium.tsv'))+read(os.path.join(ROOT,'data','auto','bullterrier','podium.tsv'))
    pod=[r for r in pod if r['promotion']=='bullterrier']
    res=None
    for s,(u,date) in sorted(charts.items(),key=lambda x:x[1][1]):
        if s in done and not dry: continue
        if res is None: res=[(BT.parse(h,a),BT.body_lines(h),a,t) for a,t in arts for h in [BT.fetch(a)]]
        c=[x for x in res if x[0] and x[0][0]==date]
        if len(c)>1:   # 同じ日に「キッズ」「マスター」「ノーギ」がある
            w={'kids':'キッズ','jr':'ジュニア','master':'マスター','nogi':'ノーギ'}
            c=[x for x in c if any(k in s and v in x[3] for k,v in w.items())]
        if len(c)!=1: print(s,date,'公式結果の記事が1つに決まらない（大会の前か、まだ記事が無い）',len(c)); continue
        (d,name,venue,_,_),lines,a,_=c[0]
        ps=[r for r in pod if r['date']==date and r['source_url'].split('/')[-1]==a.split('/')[-1]]
        if ps: name=ps[0]['event_name_ja']
        b=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=90).read()
        with tempfile.NamedTemporaryFile(suffix='.pdf',delete=False) as t: t.write(b)
        st,bs,bad=match(t.name,res_rows(lines),ps)
        eid='j'+hashlib.md5(f'bullterrier|{date}|{name}'.encode()).hexdigest()[:8]
        bo,gy,mt=to_rows(bs,eid,date,name,a)
        print(s,date,name,eid,'試合',len(bo),dict(st))
        if dry or not bo: continue
        add('events',[dict(event_id=eid,promotion='bullterrier',date=date,name=name,venue=venue,sources=u+' '+a)])
        add('bouts',bo); add('gyms',gy); add('mats',mt)
        p=os.path.join(OUT,'done.tsv'); new=not os.path.exists(p)
        with open(p,'a',encoding='utf-8') as h: h.write(('stem\tdate\tevent_id\tbouts\n' if new else '')+f'{s}\t{date}\t{eid}\t{len(bo)}\n')


if __name__=='__main__':
    main()
