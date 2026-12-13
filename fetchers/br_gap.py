"""公式の結果ページから入った大会に、BOUTREVIEW の試合結果の記事にある試合が足りないかを調べ、足りない試合を data/<フォルダ> に書く（97回目。手で動かす）。

使い方：
  1. BOUTREVIEW の「試合結果」の記事の一覧（/3/wp-json/wp/v2/posts?categories=2&per_page=100&page=N&_fields=link,title,date）から
     その団体の記事の住所を選び、probe-web で取る（取ったページを index.txt と N.html の形で PROBE_DIR に置く）。
  2. URLS=記事の住所の一覧のファイル PROBE_DIR=フォルダ python3 fetchers/br_gap.py 団体 で、足りない試合（MISS）を見る。
     その日の同じ団体の大会が1つのときだけ調べる（2つ以上の日は「##」と出るので目で見る）。
     名前の書き方が違うだけの試合（柿﨑瑠と柿崎瑠、井ノ本航希と煌貴、ソンプラユン・ヒロキとソンブランヒロキ など）も MISS に出るので、必ず目で見て、
     そういう日は4つ目の引数に「日付,日付」と書いて外す。
  3. URLS=… PROBE_DIR=… python3 fetchers/br_gap.py 団体 write フォルダ 外す日付 で data/<フォルダ> に足し、data/event_fixes.tsv に
     その大会の source の行を足す（build.py の一覧にフォルダが無ければ足す）。アマチュア・ジュニア・エキシビション・2分2R・特別試合は入れない。
"""
import os
import sys,re,json
sys.path.insert(0,'fetchers'); import boutreview_kick as BK
S=os.environ.get('PROBE_DIR', 'pr')   # probe-web で取ったページ（index.txt と 1.html, 2.html …）を置いたフォルダ
PROMO=sys.argv[1]; WRITE=len(sys.argv)>2 and sys.argv[2]=='write'; FOLDER=sys.argv[3] if WRITE else ''
SKIP=set(sys.argv[4].split(',')) if len(sys.argv)>4 else set()
E={e[0]:e for e in json.load(open('_site/data/events.json'))};B=json.load(open('_site/data/bouts.json'))
def n(x): return re.sub(r'[\s・･“”"\'’]','',x or '').replace('﨑','崎').replace('髙','高')
SK=r'アマ|ジュニア|キッズ|中学|小学|U-?1\d|エキシ|NEXT☆LEVEL|1分30秒|2分2R|オヤジ|OYAZI|ワンキャッチ|セミプロ|MMA|総合'
evrows=[];brows=[];fixes=[]
import os
ONLY=set(open(os.environ['URLS']).read().split()) if os.environ.get('URLS') else None
for l in open(f'{S}/index.txt'):
    k,code,sz,url=l.split()[:4]
    if ONLY is not None and url not in ONLY: continue
    t=open(f'{S}/{k}.html').read()
    lines=BK.body_lines(t)
    i = next((j for j, x in enumerate(lines) if re.match(r'^\d{4}年\s*\d{1,2}月\s*\d{1,2}日', x)), 0)
    ev,b=BK.parse(lines[max(0,i-2):])
    b=[x for x in b if not re.search(SK+r'|1分\d?R|一般|特別試合',re.sub(r'\s','',x['label']+x['title']))]
    evs=[kk for kk,e in E.items() if e[1]==ev['date'] and e[2]==PROMO]
    if len(evs)!=1 or ev['date'] in SKIP:
        if b: print('##',url.rsplit('_',1)[-1],ev['date'],'events',len(evs),'BR',len(b))
        continue
    names=set()
    for x in B[evs[0]]: names|={n(x[2]),n(x[4])}
    miss=[x for x in b if n(x['fighter1']) not in names and n(x['fighter2']) not in names and x['winner']]
    if not miss: continue
    print(url.rsplit('_',1)[-1],ev['date'],evs[0],'BR',len(b),'site',len(B[evs[0]]),'miss',len(miss))
    print('    site:',' / '.join(x[2]+'-'+x[4] for x in B[evs[0]]))
    for x in miss: print('   MISS',x['title'][:30],x['fighter1'],x['gym1'],'|',x['fighter2'],x['gym2'],x['winner'],x['method'],x['round'],x['time'])
    sid=ev['date'].replace('-','')
    evrows.append([sid,ev['date'],ev['name'],ev['venue'],url]); fixes.append((evs[0],url,len(miss)))
    for x in miss: brows.append([sid,'0',x['label'],x['title'],x['fighter1'],x['gym1'],x['fighter2'],x['gym2'],x['winner'],'引き分け' if x['winner']=='draw' else x['method'],x['round'],x['time'],''])
if WRITE:
    import os
    f='data/'+FOLDER; os.makedirs(f,exist_ok=True)
    H='sb_id\tmatch_no\tlabel\ttitle\tfighter1\tgym1\tfighter2\tgym2\twinner\tmethod\tround\ttime\tvideo\n'
    if not os.path.exists(f+'/events.tsv'): open(f+'/events.tsv','w').write('sb_id\tdate\tname\tvenue\turl\n'); open(f+'/bouts.tsv','w').write(H)
    with open(f+'/events.tsv','a') as o:
        for r in evrows: o.write('\t'.join(r)+'\n')
    with open(f+'/bouts.tsv','a') as o:
        for r in brows: o.write('\t'.join(r)+'\n')
    with open('data/event_fixes.tsv','a') as o:
        for eid,u,c in fixes: o.write(f'{eid}\tsource\t{u}\tBOUTREVIEW の結果記事（公式の結果ページに無い{c}試合）\n')
    print('wrote',len(evrows),len(brows))
