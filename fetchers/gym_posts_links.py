"""ジムや記事のサイトの WordPress の記事（wp-json の posts を textdump.yml で取ったもの）の本文にある漢字の名前と、
data/team/work/romaji_left.tsv の「まだつながっていないローマ字の名前」のうち所属が指定のジムのものを、読みで突き合わせて一覧にする。
（作業10 9回目 2026-12-25。パトスタジオ・パラエストラ小岩・パラエストラ岐阜・グラウンドコアの記事で試した）
一覧を出すだけ。つなぐのは、記事の大会・区分・順位と公式結果が同じことを1行ずつ確かめてから en_links_manual.tsv に足す。

使い方（pip install pykakasi。先に en_links.py と romaji_left.py を動かす）:
  textdump.yml の urls に「https://<サイト>/wp-json/wp/v2/posts?per_page=100&page={1-6}」を入れて動かし、取り出したフォルダを渡す。
  python3 fetchers/gym_posts_links.py <取り出したフォルダ> <ファイル名に入る語（patosbjj など）> <所属の正規表現（pato など）>
  → ローマ字の名前・所属・件数・帯・最初・最後・記事の名前・回数・日付・住所・前後の文
"""
import json,glob,re,html,sys,csv,collections,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import btb_links as B
Y=B.Yomi()
S,site,teamre=sys.argv[1],sys.argv[2],sys.argv[3]
HERE=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
ja=set(r['name_ja'].replace(' ','') for r in csv.DictReader(open('data/en_links.tsv'),delimiter='\t'))
left=[r for r in csv.DictReader(open('data/team/work/romaji_left.tsv'),delimiter='\t') if re.search(teamre,r['team'],re.I)]
idx=collections.defaultdict(list)
for r in left:
    for x in Y.words(r['name_en']): idx[x].append(r)
arts=[]
for f in sorted(glob.glob(os.path.join(S,'*'+site+'*'))):
    t=open(f,encoding='utf-8').read()
    for m in re.finditer(r'"date":"([^"]+)".*?"link":"([^"]+)".*?"content":\{"rendered":"(.*?)","protected"',t,re.S):
        try: c=json.loads('"'+m.group(3)+'"',strict=False)
        except Exception: c=m.group(3)
        arts.append((m.group(1)[:10],m.group(2).replace('\\/','/'),html.unescape(re.sub(r'<[^>]+>','',c))))
    if '"content":{"rendered"' not in t:
        # wp-json でない、textdump.yml で文字にしたふつうのページ（アメブロの記事など）。1行目が住所（作業10 2026-12-26 12回目）
        u=t.split('\n',1)[0].strip(); d=(re.search(r'(20\d\d)[-/年.](\d\d?)[-/月.](\d\d?)',t) or [''])[0]
        arts.append((d,u,re.sub(r'⟨[^⟩]*⟩','',t)))
print(len(left),len(arts),file=sys.stderr)
tok=re.compile(r'[一-龥々][一-龥々ぁ-んァ-ヶー]{1,6}')
where={};cnt=collections.Counter()
for d,u,txt in arts:
    # 「松本 英佑」のように姓と名のあいだに空白がある書き方もつなげて見る（作業10 2026-12-26 12回目）
    txt=txt+'\n'+re.sub(r'(?<![一-龥々])([一-龥々]{1,3})[ 　]([一-龥々][一-龥々ぁ-んァ-ヶ]{0,3})(?![一-龥々ぁ-んァ-ヶ])',r'\1\2',txt)
    for m in tok.finditer(txt):
        nm=m.group(0)
        for L in range(2,len(nm)+1):
            s=nm[:L]; cnt[s]+=1
            where.setdefault(s,(d,u,txt[max(0,m.start()-50):m.end()+60].replace('\n',' ')))
seen=set()
for s in cnt:
    if s in ja or len(s)<3: continue
    rom=Y.rom(s); c=set()
    for L in range(2,len(rom)):
        for r in idx.get(rom[:L],[]): c.add((r['name_en'],r['team'],r['count'],r['belts'],r['first'],r['last']))
    for x in c:
        if (x[0],x[1]) in seen: continue
        if Y.score(s,x[0])>=1:
            print('\t'.join([*x,s,str(cnt[s]),*where[s]]))
