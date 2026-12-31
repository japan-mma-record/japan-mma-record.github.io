"""ブラジルブログ（btbrasil.livedoor.biz）の「【結果】…主な結果」の記事（月ごとの一覧のページを textdump で文字にしたもの）と、
入賞（data/podium.tsv・data/matchlog/podium.tsv）の同じ大会・区分・順位で、まだ日本語名につながっていないローマ字の名前を並べる（作業10 2026-12-31）。
使い方: python3 fetchers/btb_romaji_check.py <textdump を展開したフォルダ（ファイル名に archives_YYYY_MM を含む）> > 候補.tsv
        python3 fetchers/btb_romaji_check.py --filter 候補.tsv   … 名前の音と所属が近いものだけ（手で確かめて en_links_manual.tsv に足す）
"""
import sys
if len(sys.argv) > 2 and sys.argv[1] == '--filter':
    sys.argv = [sys.argv[0], sys.argv[2]]
    exec(open(__file__.replace('btb_romaji_check.py', 'btb_romaji_filter.py')).read())
    sys.exit()
import csv,re,sys,unicodedata,glob,os,datetime,collections
sys.path.insert(0,'.')
from divja import div_ja
import pykakasi
kks=pykakasi.kakasi()
def rom(s): return ''.join(x['hepburn'] for x in kks.convert(s)).lower()
N=lambda s: re.sub(r'[\s級・]','',re.sub(r'[（(][^）)]*[）)]','',unicodedata.normalize('NFKC',s or '').replace('オレンジ','橙').replace('アブソルート','オープンクラス')))
arts=[]
for fn in sorted(glob.glob(sys.argv[1]+'/*.txt')):
    txt=open(fn).read().split('\n'); cur=None
    m=re.search(r'archives_(\d{4})_(\d\d)',fn) or next((re.search(r'(\d{4})年(\d\d)月\d+日',l) for l in txt if re.search(r'(\d{4})年(\d\d)月\d+日',l)), None)
    if not m: continue
    ay,am=int(m[1]),int(m[2])
    for i,l in enumerate(txt):
        if l.startswith('【結果】'):
            mm=next((re.search(r'archives/(\d+)\.html',x) for x in (txt[i-1],txt[i-2],txt[i-3]) if re.search(r'Permalink.*archives/(\d+)\.html',x)),None)
            # 記事のページそのもの（2018年より前の月の一覧は本文が「続きを読む」で切れるので記事を読む）は、ファイル名の番号を記事の住所にする（作業10 2026-12-31）
            cur={'title':l,'lines':[],'y':ay,'m':am,'url':('https://btbrasil.livedoor.biz/archives/%s.html'%mm[1]) if mm else (('https://btbrasil.livedoor.biz/archives/%s.html'%re.search(r'archives_(\d+)_html',fn)[1]) if re.search(r'archives_(\d+)_html',fn) else None)}; arts.append(cur); continue
        if cur is None: continue
        if l.startswith('Comments(') or 'Today' in l: 
            cur=None; continue
        cur['lines'].append(l)
seen=set()
pod=list(csv.DictReader(open('data/podium.tsv'),delimiter='\t'))
TD={r['tid']:(r['federation'],r['date'],r['name']) for r in csv.DictReader(open('data/matchlog/tournaments.tsv'),delimiter='\t')}
JP=re.compile(r'[ぁ-んァ-ヶ一-龥々]')
for r in csv.DictReader(open('data/matchlog/podium.tsv'),delimiter='\t'):
    f,d,nm=TD.get(r['tid'],('','',''))
    if not d: continue
    pr='asjjf' if f.startswith('ASJJF') else 'jbjjf' if f=='JBJJF' else 'ibjjf'
    pod.append({'promotion':pr,'date':d,'event_name_ja':nm,'division':r['division'],'place':r['place'],'name_ja':r['name'] if JP.search(r['name']) else '','name_en':'' if JP.search(r['name']) else r['name'],'team':r['team']})
L={(r['promotion'],r['name_en'],r['team']):r['name_ja'] for r in csv.DictReader(open('data/en_links.tsv'),delimiter='\t')}
byd=collections.defaultdict(list)
for r in pod:
    if r['date'][:4].isdigit(): byd[r['date'][:10]].append(r)
for a in arts:
    if a.get('url') in seen or not a.get('url'): continue
    seen.add(a['url'])
    body='\n'.join(a['lines']); md=re.search(r'(\d{1,2})/(\d{1,2})(?=[\s\-(（〜~～の])',body)
    if not md: continue
    mo,dy=int(md[1]),int(md[2]); y=a['y'] if mo<=a['m'] else a['y']-1
    try: d0=datetime.date(y,mo,dy)
    except: continue
    rows=[r for k in range(-2,7) for r in byd.get(str(d0+datetime.timedelta(days=k)),[])]
    if not rows: continue
    div=None; ents=[]
    for l in a['lines']:
        l=re.sub(r'⟨[^⟩]*⟩','',l).strip()
        if not l: continue
        m=re.match(r'(優　?勝|準優勝|３　?位|3　?位)\s*(.*)',l)
        if m:
            pl='1' if '優' in m[1] and '準' not in m[1] else '2' if '準' in m[1] else '3'
            if '/' in m[2]:
                for part in re.split(r'　(?=[^　/]+ ?/)',m[2]):
                    if '/' in part:
                        n,g=part.rsplit('/',1); ents.append((div,pl,n.strip(),g.strip()))
            else:   # 昔の書き方「名前（所属）」（2019〜2022年ごろ）
                for n,g in re.findall(r'([^（）()　]+)[（(]([^）)]*)[）)]',m[2]):
                    ents.append((div,pl,n.strip(),g.strip()))
        elif len(l)<40 and not re.match(r'\d+/\d+',l): div=l
    for d,p,n,g in ents:
        if not d: continue
        c=[r for r in rows if N(div_ja(r['division']) or r['division'])==N(div_ja(d) or d) and r['place']==p]   # 記事の区分も div_ja を通す（「キッド6」→キッズ6。作業10 29回目)
        un=[r for r in c if not r['name_ja'] and r['name_en'] and (r['promotion'],r['name_en'],r['team']) not in L]
        ja=[r for r in c if r['name_ja'] or (r['promotion'],r['name_en'],r['team']) in L]
        # btbrasil の名前がもう公式の日本語名か、つながった名前にある？
        names={re.sub(r'[\s　・]','',r['name_ja'] or L.get((r['promotion'],r['name_en'],r['team']),'')) for r in ja}
        if re.sub(r'[\s　・]','',n) in names: continue
        if len(un)==1 and len(c)-len(ja)==1:
            r=un[0]
            print(a['url'],r['promotion'],r['date'],r['division'],p,r['name_en'],r['team'],n,g,rom(n),sep='\t')
