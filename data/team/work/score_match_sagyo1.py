import re,csv,sys,json,unicodedata,collections,glob,os
def nz(s):
    s=unicodedata.normalize('NFKC',s)
    return re.sub(r'[\s・=＝\.\-‐]','',s)
SPLIT=re.compile(r'\n(?=\[?(?:第\s*[\d０-９]+\s*試合|セミファイナル|メインイベント|セミメイン|ダブルメイン|オープニングファイト|OF|▼|■))')
def judge(line):
    m=re.search(r'判定\s*(\d)\s*[-－ー対]\s*(\d)(.*)',line)
    if not m: return None
    a,b=int(m.group(1)),int(m.group(2))
    ss=re.findall(r'(?<![\d.])(\d{1,2})\s*[-－ー:：]\s*(\d{1,2})(?![\d])',unicodedata.normalize('NFKC',m.group(3)))
    return a,b,[(int(x),int(y)) for x,y in ss]
def find(text, rows, src, note):
    """rows: leftover rows for this event (promo,date,eid,no,f1,f2,method,title). text: page text. returns list of fixes"""
    out=[];bad=[]
    bl=SPLIT.split(text)
    for r in rows:
        n1,n2=nz(r[4]),nz(r[5])
        if len(n1)<2 or len(n2)<2: continue
        hits=[b for b in bl if n1 in nz(b) and n2 in nz(b)]
        if len(hits)!=1: continue
        b=hits[0]
        jl=[l for l in b.split('\n') if '判定' in l and judge(l) and len(judge(l)[2])>=3]
        alljl=[l for l in b.split('\n') if re.search(r'判定\s*\d',l)]
        if len(jl)!=1 or len(alljl)!=1: continue
        if re.search(r'延長|負傷|偶発|ドクター|減点|反則|失格|マスト',b): continue
        a,bb,ss=judge(jl[0])
        if len(ss)!=3: continue
        # who is first, and marks
        nb=nz(b)
        i1,i2=nb.find(n1),nb.find(n2)
        def mark(i):
            pre=nb[max(0,i-12):i]
            for o in (n1,n2):
                if o in pre: pre=pre[pre.rfind(o)+len(o):]
            pre=re.sub(r'^.*[)）]','',pre)
            for ch in pre[::-1]:
                if ch in '○◯': return 'W'
                if ch in '×●✕': return 'L'
            return ''
        m1,m2=mark(i1),mark(i2)
        site_w=int(r[8]) if len(r)>8 else None
        # site winner: rows carry winner flag at index 8
        if not m1 and not m2:
            mw=re.search(r'勝者[:：]?(.{2,20}?)判定',nb)
            if not mw: continue
            wn=mw.group(1)
            if n1 in wn and n2 not in wn: m1='W'
            elif n2 in wn and n1 not in wn: m2='W'
            else: continue
        w = 1 if (m1=='W' or m2=='L') else 2
        if (m1 and m2) and not ((m1=='W')!=(m2=='W')): continue
        if w!=site_w: bad.append((r,'winner',jl[0]));continue
        # 向き：勝者から見て票が勝ち越し、3人の採点の勝ち負けの数が票と同じになる向きを選ぶ（先に書かれた選手から見た書き方と、勝者から見た書き方の両方がある）
        cand=[]
        for A,B,S in ((a,bb,ss),(bb,a,[(y,x) for x,y in ss])):
            wins=sum(1 for x,y in S if x>y); loss=sum(1 for x,y in S if x<y)
            if A>B and (wins,loss)==(A,B): cand.append((A,B,S))
        if len(cand)!=1:
            bad.append((r,'votes',jl[0]));continue
        a,bb,ss=cand[0]
        sv=re.match(r'判定(\d)-(\d)$',r[6])
        if sv and (int(sv.group(1)),int(sv.group(2)))!=(a,bb): bad.append((r,'sitevote',jl[0]));continue
        if a<=bb: continue
        val=f'判定{a}-{bb}（'+'・'.join(f'{x}-{y}' for x,y in ss)+'）'
        q=re.sub(r'\s+',' ',jl[0].strip())[:80]
        out.append((r[2],f'name:{r[4]} {r[5]}','method',val,f'{src}（{note}「{q}」。3人の採点の票と勝者はサイトと同じ。作業1 2027-01-02 41回目）'))
    return out,bad
