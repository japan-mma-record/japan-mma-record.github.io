"""出典の結果ページの「名前（所属）」から、名前の書き方がこのサイトと少し違う選手の所属の候補を出す（gym_paren.py の補い）。

使い方: python3 build.py のあと、python3 fetchers/gym_fuzzy.py [--date] DIR [DIR...] > 候補.tsv
  DIR は gym_paren.py と同じ形（index.txt と out/N.html）。
  出力: event_id, match_no, このサイトの名前, 所属, 出典URL, 出典の名前の組み合わせ, 似ている度合い
決まり:
  ・出典のページで続けて並ぶ2つの「名前（所属）」が、このサイトの1試合の2人と、どちらも似ている（字の重なり・difflib で 0.6 以上）とき。
    2人とも名前がそのまま同じものは gym_paren.py が拾うので出さない。
  ・--date を付けると、大会の出典に挙げていないページも、URL の日付（eFight の result-YYYYMMDD、GBR の速報、ゴング格闘技の大会ページの日付）
    と同じ日の大会と照らし合わせる。このときは、2人のうち片方は名前がそのまま同じであること。
  ・候補は必ず手で確かめる（2026年12月1日・26回目に使った。組み合わせの列の「vs」が無い行・＆のタッグ・国名や競技名（ブラジル国旗・モンゴル相撲・
    裸絞め など）・読み（ひらがな）は外し、名前の違いが大きいもの（与那城泰希／与那城JAPAN、長山景／長山裕美子 など）は入れなかった）。
"""
import sys, os, re, json, collections, difflib
sys.argv=[sys.argv[0]]+sys.argv[1:]
REPO=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO+'/fetchers')
import gym_paren as G
ev={e[0]:e for e in G.ev}
url2ev=G.url2ev
ENT=re.compile(r'(?:^|(?<=[\s〇○●◯×✕✖△▲]))([^\s（()（）〇○●◯×✕✖△▲▼■◆【】「」]{1,30})[ \t]*\n?[ \t]*[（(]([^（）()\n]{1,60})[)）]')
def strip_nick(s):
    return re.sub(r'[“"”][^“”"\n]{0,20}[”"“]','',s)
def norm(s): return G.vname(strip_nick(s)).replace('.','').replace('・','')
def sim(a,b):
    a,b=norm(a),norm(b)
    if not a or not b: return 0
    if a in b or b in a: return 1
    sa,sb=set(a),set(b)
    ov=len(sa&sb)/min(len(sa),len(sb))
    return max(ov, difflib.SequenceMatcher(None,a,b).ratio())
out=[]
DATE='--date' in sys.argv
sys.argv=[a for a in sys.argv if a!='--date']
for d in sys.argv[1:]:
    idx={}
    for line in open(os.path.join(d,'index.txt')):
        p=line.split()
        if len(p)>=4 and p[1]=='200': idx[p[0]]=p[3]
    for n,url in idx.items():
        path=os.path.join(d,'out',n+'.html')
        if not os.path.exists(path): continue
        text=G.page_text(path)
        eids=url2ev.get(url,[]); bydate=False
        if not eids and DATE:
            pdx=G.page_date(url,text) if 'gonkaku' in url else ''
            m=(re.search(r'(\d{8})',pdx) if pdx else None) or re.search(r'(?<!\d)(20[0-2]\d[01]\d[0-3]\d)(?!\d)',url) or re.search(r'result-(\d{8})',url) or re.search(r'result(\d{4})_\d\d/(\d{4})',url) or re.search(r'reports0?5?/(\d{6})',url)
            if m:
                ds=''.join(m.groups())
                if len(ds)==6: ds='20'+ds if ds[:2]<'50' else '19'+ds
                dd=ds[:4]+'-'+ds[4:6]+'-'+ds[6:8]
                eids=list(G.date2ev.get(dd,[])); bydate=True
        if not eids: continue
        ents=[]
        for m in ENT.finditer(text):
            nm=m.group(1).strip(); g=G.clean_gym(m.group(2))
            line=text.count('\n',0,m.start())
            ents.append((nm,g,line))
        for eid in eids:
            bs=G.bouts.get(eid,[])
            allnames={norm(x) for b in bs for x in (b[2],b[4])}
            for b in bs:
                if b[11]!='' : continue
                for ai,(A,ga,B) in enumerate(((b[2],b[16],b[4]),(b[4],b[17],b[2]))):
                    if ga: continue
                    no=str(b[0]) if b[0] else ''
                    if (eid,no,re.sub(r'\s','',A)) in G.have or (eid,'',re.sub(r'\s','',A)) in G.have: continue
                    nb=norm(B)
                    for i in range(len(ents)-1):
                        (p1,g1,l1),(p2,g2,l2)=ents[i],ents[i+1]
                        if abs(l2-l1)>8: continue
                        for (x,gx,y) in ((p1,g1,p2),(p2,g2,p1)):
                            if not gx: continue
                            sa,sb=sim(A,x),sim(B,y)
                            if sa>=0.6 and sb>=0.6 and (norm(x) not in allnames or norm(x)==norm(A)) and (norm(y) not in allnames or norm(y)==nb) and not (norm(x)==norm(A) and norm(y)==nb) and (not bydate or norm(y)==nb or norm(x)==norm(A)):
                                out.append((eid,no,A,gx,url,x+' vs '+y,'%.2f/%.2f'%(sa,sb)))
                    for i,(nm,g,ln) in enumerate(ents):
                        if bydate or norm(nm)!=nb: continue
                        for j in (i-1,i+1):
                            if not 0<=j<len(ents): continue
                            pn,pg,pl=ents[j]
                            if abs(pl-ln)>8 or not pg: continue
                            if norm(pn) in allnames and norm(pn)!=norm(A): continue
                            s=sim(A,pn)
                            if s>=0.5:
                                out.append((eid,no,A,pg,url,pn,'%.2f'%s))
seen=set()
for r in out:
    k=r[:3]
    if k in seen: continue
    seen.add(k); print('\t'.join(r))
