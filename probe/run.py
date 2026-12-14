import os, re, time, urllib.request, html
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
os.makedirs('probe/out/br', exist_ok=True)
def get(u):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60).read()
    except Exception as e: return ('ERR '+str(e)).encode()
U=['https://www.boutreview.com/3/reports/item_1960.html','https://www.boutreview.com/3/reports/item_50902.html','https://www.boutreview.com/3/news/item_15592.html',
'https://www.boutreview.com/3/search?q=ACF','https://www.boutreview.com/3/?s=ACF','https://www.boutreview.com/3/tag/ACF','https://www.boutreview.com/3/reports/','https://www.boutreview.com/3/events/','https://www.boutreview.com/3/sitemap.xml','https://www.boutreview.com/sitemap.xml','https://www.boutreview.com/robots.txt']
with open('probe/out/br/index.txt','w') as idx:
    for i,u in enumerate(U):
        b=get(u); open(f'probe/out/br/{i}.html','wb').write(b); idx.write(f'{i}\t{len(b)}\t{u}\t{b[:80]!r}\n')
