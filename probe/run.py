import json, os, re, time, urllib.request, urllib.parse, html
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
os.makedirs('probe/out', exist_ok=True)
def get(u):
    for i in range(2):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=90).read().decode('utf-8', 'replace')
        except Exception as e:
            err=str(e); time.sleep(3)
    return 'ERR '+err
out=open('probe/out/acf_search.tsv','w')
for q in ['ACF','おもちゃ箱','A-Toys','Anybody Challenge']:
    for n in range(1,6):
        s=get('https://miruhon.net/wp-json/wp/v2/posts?'+urllib.parse.urlencode({'search':q,'per_page':100,'page':n,'_fields':'date,link,title'}))
        if not s.strip().startswith('['): out.write(f'#miruhon {q} {n} {s[:200]}\n'); break
        js=json.loads(s)
        for p in js: out.write(f"miruhon\t{q}\t{p['date'][:10]}\t{p['link']}\t{html.unescape(p['title']['rendered'])}\n")
        if len(js)<100: break
for q in ['ACF','おもちゃ箱']:
    s=get('https://efight.jp/wp-json/wp/v2/posts?'+urllib.parse.urlencode({'search':q,'per_page':100,'_fields':'date,link,title'}))
    try:
        for p in json.loads(s): out.write(f"efight\t{q}\t{p['date'][:10]}\t{p['link']}\t{html.unescape(p['title']['rendered'])}\n")
    except Exception: out.write('#efight '+s[:200]+'\n')
out.close()
