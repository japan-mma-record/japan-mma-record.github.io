"""JMMAF（アマチュアパンクラス）の公式の結果の PDF（jmmaf.org の記事からつながる seesaawiki の PDF）のトーナメント表を、線の太さで読む（作業A 121回目。手で、一度だけ。2019〜2026年のパンクラス公式のアマチュアのページの PDF も読める）。
勝った方の線が太い（線の幅 2.0 と 0.75）。1つの縦の線のまとまり＝1試合で、上半分・下半分のどちらが太いかで勝者が分かる。
決まり手は、区分ごとに上から順に並べた文字を、上から順の試合に当てる（数が合わないときは「?」を付けて、読めた文字を全部出すので目で確かめる）。
121回目に6つの大会（150試合）を読み、別の出典（パラエストラのブログ）にある45試合の勝者・時間と全部一致した。パンクラス公式の44の PDF でも736試合が一致し、違った2試合（2026年12月6日）は絵を見てサイトの方を直した。
使い方: pip install pdfplumber → python3 fetchers/jmmaf_pdf.py 保存したファイル.pdf
出る形: (ページ, x, y, 区分, (上の選手, 所属), (下の選手, 所属), 勝者 1/2, [決まり手], 線の太さ)
"""
import pdfplumber,sys,re,unicodedata,collections
def lines(p):
    """文字の行：(x0,x1,y中心,文字)。横に離れた字は分ける"""
    rows=collections.defaultdict(list)
    for c in p.chars:
        if c['text'].strip()=='' : continue
        rows[round((c['top']+c['bottom'])/2/3)].append(c)
    out=[]
    ks=sorted(rows); m=[]
    for k in ks:
        if m and k-m[-1][0]<=1: m[-1][1].extend(rows[k]); m[-1][0]=k
        else: m.append([k,list(rows[k])])
    for k,cs in m:
        cs.sort(key=lambda c:c['x0']); cur=[cs[0]]
        for c in cs[1:]:
            g=c['x0']-cur[-1]['x1']
            if g>13: out.append(cur);cur=[c]
            else:
                if g>2.5 and re.match('[A-Za-z]',c['text']+''): c=dict(c); c['text']=' '+c['text']
                cur.append(c)
        out.append(cur)
    return [(min(c['x0'] for c in r),max(c['x1'] for c in r),sum((c['top']+c['bottom'])/2 for c in r)/len(r),''.join(c['text'] for c in r).strip()) for r in out if ''.join(c['text'] for c in r).strip()]
def run(path):
    cls='';res=[]
    for pi,p in enumerate(pdfplumber.open(path).pages):
        L=lines(p); H=[];V=[]
        for l in p.lines+[r for r in p.rects if r['width']<3 or r['height']<3]:
            w=l['linewidth'] or 0.75
            if l in p.rects: w=min(l['width'],l['height'])
            if abs(l['x1']-l['x0'])>3 and abs(l['bottom']-l['top'])<3: H.append([l['x0'],l['x1'],l['top'],w])
            elif abs(l['bottom']-l['top'])>3: V.append([l['x0'],l['top'],l['bottom'],w])
        # 横の線をつなぐ
        H.sort(key=lambda h:(round(h[2]),h[0])); hh=[]
        for h in H:
            if hh and abs(hh[-1][2]-h[2])<2 and h[0]-hh[-1][1]<3 and h[0]>hh[-1][0]-1 and abs(hh[-1][3]-h[3])<.6 and not any(abs(v[0]-h[0])<2 and v[1]-2<h[2]<v[2]+2 for v in V): hh[-1][1]=max(h[1],hh[-1][1])
            else: hh.append(list(h))
        H=hh
        # 縦の線：同じ x で続くもの＝1試合
        V.sort(key=lambda v:(round(v[0]),v[1])); M=[]
        for v in sorted(V,key=lambda v:v[1]):
            g=[q for q in M if abs(q[0]-v[0])<2.5 and abs(v[1]-q[2])<3]
            if g: g[0][2]=max(g[0][2],v[2]); g[0][3].append(v)
            else: M.append([v[0],v[1],v[2],[v]])
        ms=[]
        for x,y0,y1,vs in sorted(M,key=lambda m:m[0]):
            o=[h for h in H if abs(h[0]-x)<3 and y0+2<h[2]<y1-2]
            oy=o[0][2] if o else (y0+y1)/2
            ms.append(dict(x=x,y0=y0,y1=y1,oy=oy,vs=vs))
        def child(m,y):
            h=[q for q in H if abs(q[1]-m['x'])<3 and abs(q[2]-y)<3.5]
            h=h[0] if h else None
            x0=h[0] if h else m['x']-5
            prev=[q for q in ms if q is not m and abs(q['x']-x0)<4 and q['y0']<y<q['y1'] and abs(q['oy']-y)<4]
            if prev: return ('m',prev[0],h)
            BAD=r'[(（]|\d[RＲ]|[ｦ-ﾟ]+$|判定|WO|TKO|KO|[\d:]+$'
            t=[l for l in L if l[0]<x0 and l[1]<x0+30 and -14.5<l[2]-y<9.5 and not re.match(BAD,l[3])]
            if not t: return ('?',None,h)
            JA=[l for l in t if re.search('[一-龥ぁ-んァ-ヶ]',l[3])]
            lx=min(l[0] for l in t)
            cols=[l for l in t if l[0]<lx+75]          # いちばん左の列が名前
            J2=[l for l in cols if re.search('[一-龥ぁ-んァ-ヶ]',l[3]) and l[2]<=y+9]
            t1=min(J2 or cols,key=lambda l:abs(l[2]-y+(5 if J2 and len(cols)>1 else 0)))
            rg=[l for l in L if l[0]>t1[1]+8 and l[1]<x0+30 and abs(l[2]-t1[2])<3 and not re.match(BAD,l[3])]
            t=t1; nx=[l for l in L if abs(l[0]-t[0])<12 and 4<l[2]-t[2]<19 and re.match(r'[(（]',l[3])]
            if rg and not nx: nx=[(0,0,0,'('+rg[0][3]+')')]
            return ('l',(t[3],nx[0][3] if nx else ''),h)
        def tw(m,c,y):
            w=c[2][3] if c[2] else 0
            v=[q for q in m['vs'] if abs((q[1] if y==m['y0'] else q[2])-y)<3]
            return max([w]+[q[3] for q in v]) if 0 else (w,max([q[3] for q in v] or [0]))
        def who(c):
            if c[0]=='l':
                nm,g=c[1]; z=re.match(r'^(.+?)\s*[(（](.*?)[)）]',nm)
                K=lambda t:re.sub(r'\s*[ｦ-ﾟ ]{3,}','',t).strip()
                if z: return (K(z[1]),unicodedata.normalize('NFKC',z[2]))
                nm=K(nm)
                return (z[1],z[2]) if z else (nm,re.sub(r'^[(（]|[)）].*$','',g))
            if c[0]=='m': return c[1].get('win',('??',''))
            return ('?','')
        for m in ms:
            a,b=child(m,m['y0']),child(m,m['y1'])
            wa,wb=tw(m,a,m['y0']),tw(m,b,m['y1'])
            ta=max(wa)>1.4; tb=max(wb)>1.4
            if len(m['vs'])>1 and abs(wa[1]-wb[1])>.5: ta,tb=wa[1]>wb[1],wb[1]>wa[1]
            w=1 if ta and not tb else 2 if tb and not ta else 0
            A,B=who(a),who(b); m['win']=(A if w==1 else B if w==2 else ('??',''))
            me=[l for l in L if l[1]<=m['x']+40 and l[0]>(min(m['x']-90,(a[2] or [m['x']])[0])-10) and m['y0']<l[2]<m['y1'] and abs(l[2]-m['oy'])<14 and re.search(r'\d|判定|勝|RNC|KO',l[3]) and l[0]<m['x']]
            me.sort(key=lambda l:abs(l[2]-m['oy']))
            ct=[l for l in L if l[2]<m['y0'] and re.search('級',l[3]) and not re.search('優勝',l[3])]
            c=max(ct,key=lambda l:l[2])[3] if ct else cls
            res.append((pi+1,round(m['x']),round(m['oy']),c,A,B,w,[q[3] for q in me[:2]],(wa,wb)))
        page=[r for r in res if r[0]==pi+1]
        heads=sorted([(l[2],l[3]) for l in L if '級' in l[3] and not re.search('優勝',l[3])])
        MT=r'(?:[123]R)?\s*\d?[:;]?\d*\s*(?:判定|不戦|[123]-0|[ァ-ヶ]|TKO|KO|RNC|腕|膝|肩|三角|チョーク)'
        for k,(hy,hn) in enumerate([(0,cls)]+heads):
            y2=heads[k][0] if k<len(heads) else 1e9
            mt=sorted([l for l in L if hy<l[2]<y2 and re.match(r'^(?:\dR|判定|不戦|\d-\d)',l[3]) and not re.search('優勝|賞',l[3])],key=lambda l:l[2])
            rs=sorted([r for r in page if hy<r[2]<y2],key=lambda r:r[2])
            ok=len(mt)==len(rs)
            for i,r in enumerate(rs): res[res.index(r)]=r[:7]+([mt[i][3]] if ok else ['?',[q[3] for q in mt]],)+r[8:]
        ct=[l for l in L if re.search('級',l[3]) and not re.search('優勝',l[3])]
        if ct: cls=max(ct,key=lambda l:l[2])[3]
    return res
if __name__=='__main__':
    for f in sys.argv[1:]:
        print('=====',f)
        for r in run(f): print(r)
