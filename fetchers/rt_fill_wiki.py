"""KO・TKO・一本などで R・時間が空の試合に、Wikipedia の選手の記事の戦績表（data/sb_wiki/rows.tsv）の「2R 1:37 TKO」の R・時間を入れる
訂正の行（data/fixes.tsv の形、name: で試合を決める）を作る（調べもの用の手動の道具。作業B・2026-12-14 2回目）。

使い方（python3 build.py のあと）: python3 fetchers/rt_fill_wiki.py > /tmp/x.tsv   # 時間が「0:00」の行は除いてから data/fixes.tsv に足す
決まり：日付が同じで、記事名（括弧の中を除く）と相手の名前が、このサイトの試合の2人と同じ（空白・中黒を除いて）で、
Wikipedia の勝敗（○×）がこのサイトの勝者と合い、判定・延長・引き分けでない試合だけ。その大会に同じ2人の試合が2つ以上あれば入れない。
すでに R・時間が入っていて違うときも入れない（数を標準エラーに rdiff・tdiff として出す）。
"""
import json,csv,re,unicodedata,collections,sys
def nz(s): return re.sub(r'[\s・=＝\.　]','',unicodedata.normalize('NFKC',s or ''))
def pg(s): return nz(re.sub(r'\s*[\(（].*?[\)）]\s*$','',s or ''))
E=json.load(open('_site/data/events.json'));B=json.load(open('_site/data/bouts.json'))
W=collections.defaultdict(list)
for r in csv.DictReader(open('data/sb_wiki/rows.tsv'),delimiter='\t'):
    W[(r['date'],pg(r['page']),nz(r['opponent']))].append(r)
fx=set()
for r in csv.DictReader(open('data/fixes.tsv'),delimiter='\t'):
    fx.add((r['event_id'],r['match_no'],r['field']))
out=[];cnt=collections.Counter()
RT=re.compile(r'^(\d{1,2})R\s*(\d{1,2}):(\d{2})\s*(.*)$')
for e in E:
    if e[0].startswith(('j','m')): continue
    bl=B.get(e[0],[])
    pairs=collections.Counter(frozenset((nz(b[2]),nz(b[4]))) for b in bl)
    for b in bl:
        if b[11]=='柔術' or b[5] not in (1,2): continue
        if b[7] and b[8]: continue
        if pairs[frozenset((nz(b[2]),nz(b[4])))]>1: continue
        f1,f2=nz(b[2]),nz(b[4])
        cands=[]
        for me,op,side in ((f1,f2,1),(f2,f1,2)):
            for r in W.get((e[1],me,op),[]):
                cands.append((side,r))
        if not cands: continue
        vals=set()
        ok=True
        for side,r in cands:
            res=r['result']
            if res not in ('○','×'): ok=False;break
            won = (res=='○')
            if (b[5]==side)!=won: ok=False;break
            m=RT.match(unicodedata.normalize('NFKC',r['method']).strip())
            if not m: ok=False;break
            if re.search('判定|延長|ドロー|引',m.group(4)): ok=False;break
            vals.add((str(int(m.group(1))),'%d:%s'%(int(m.group(2)),m.group(3)),r['page']))
        if not ok or len({(a,b2) for a,b2,_ in vals})!=1: continue
        R,T,page=sorted(vals)[0]
        if b[7] and b[7]!=R: cnt['rdiff']+=1; continue
        if b[8] and b[8]!=T: cnt['tdiff']+=1; continue
        if b[6] and re.search('判定|延長',b[6]): cnt['dec']+=1; continue
        key='name:%s %s'%(b[2],b[4])
        src='https://ja.wikipedia.org/wiki/'+page.replace(' ','_')+' （戦績表。作業B）'
        if not b[7] and (e[0],key,'round') not in fx: out.append((e[0],key,'round',R,src))
        if not b[8] and (e[0],key,'time') not in fx: out.append((e[0],key,'time',T,src))
        cnt[e[2]]+=1
print(cnt.most_common(30),file=sys.stderr)
w=csv.writer(sys.stdout,delimiter='\t',lineterminator='\n')
for r in out: w.writerow(r)
