"""livedoor ブログの月別のページ・「?p=N」のページ（textdump.yml を links=html で取ったフォルダ）を、記事1本ずつの JSON に分ける（作業6 2026-12-21）。
gym_articles.py・gym_adjacent.py は1ページに1つの日付しか見ないので、たくさんの記事が並んだページはこれで分けてから読む。
記事の中に大会の日付（2012年8月19日・2012.0819・8月19日）があれば、その日付の記事としても出す（住所の後ろに #1 などが付く。gyms.tsv に足すときは #… を消す）。

使い方: python3 fetchers/livedoor_split.py 出す先のフォルダ textdump のフォルダ…
        python3 fetchers/gym_articles.py out --no-history 出す先のフォルダ > 足す行.tsv
"""
import re,html,json,glob,os,sys,unicodedata
out=[]
for f in sorted(x for d in sys.argv[2:] for x in glob.glob(d+'/http_blog_livedoor*.html')):
    b=open(f,'rb').read();m=re.search(rb'charset=["\']?([\w-]+)',b);e=(m[1].decode().lower() if m else 'euc_jp').replace('euc-jp','euc_jp')
    try: t=b.decode('utf-8')
    except UnicodeDecodeError: t=b.decode('euc_jisx0213' if 'euc' in e else e,'replace')
    ps=re.split(r'(?=20\d\d年\d\d月\d\d日\s*<)',t)
    for p in ps[1:]:
        d=p[:4]+'-'+p[5:7]+'-'+p[8:10]
        l=re.search(r'href="(http://blog.livedoor.jp/[a-z0-9_-]+/archives/\d+.html)"',p); 
        x=html.unescape(re.sub(r'<[^>]+>','',re.sub(r'(?i)<br[^>]*>|</(p|div|h\d|li|tr)>','\n',p)))
        x=re.sub(r'[\u3000]',' ',x)
        ds=[]
        for m in re.finditer(r'20(\d\d)\s*[年./]\s*(\d{1,2})\s*[月./]?\s*(\d{2}|\d)(?!\d)',unicodedata.normalize('NFKC',x[11:900])):
            if 1<=int(m[2])<=12 and 1<=int(m[3])<=31: ds.append('20%s-%02d-%02d'%(m[1],int(m[2]),int(m[3])))
        for m in re.finditer(r'(?<!\d)(\d{1,2})月(\d{1,2})日',unicodedata.normalize('NFKC',x[11:900])):
            if 1<=int(m[1])<=12 and 1<=int(m[2])<=31: ds.append('%s-%02d-%02d'%(d[:4],int(m[1]),int(m[2])))
        u=l[1] if l else f
        for k,dd in enumerate(dict.fromkeys([d]+ds)):
            out.append(dict(id=0,link=u+('#%d'%k if k else ''),date=dd,title=x[11:80],content='<pre>'+html.escape(x)+'</pre>'))
os.makedirs(sys.argv[1],exist_ok=True);open(sys.argv[1]+'/urls.txt','w').write('')
json.dump(out,open(sys.argv[1]+'/a.json','w'),ensure_ascii=False);print(len(out))
