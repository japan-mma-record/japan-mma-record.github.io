import json, os, re, time, urllib.request, urllib.parse, html
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
os.makedirs('probe/out', exist_ok=True)
def get(u):
    for i in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=90).read().decode('utf-8','replace')
        except Exception as e: err=str(e); time.sleep(3)
    return 'ERR '+err
out=open('probe/out/br_titles.tsv','w')
t0=time.time()
for q in ['ACF','（結果）']:
    for n in range(1,200):
        if time.time()-t0>45*60: break
        s=get('https://www.boutreview.com/3/wp-json/wp/v2/posts?'+urllib.parse.urlencode({'search':q,'per_page':100,'page':n,'_fields':'date,link,title'}))
        if not s.strip().startswith('['): out.write(f'#{q} {n} {s[:200]}\n'); break
        js=json.loads(s)
        for p in js: out.write(f"{q}\t{p['date'][:10]}\t{p['link']}\t{html.unescape(p['title']['rendered'])}\n")
        out.flush()
        if len(js)<100: break
out.close()
