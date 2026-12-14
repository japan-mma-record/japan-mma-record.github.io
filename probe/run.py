import json, os, re, time, urllib.request, html
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
os.makedirs('probe/out', exist_ok=True)
def get(u):
    for i in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60).read().decode('utf-8', 'replace')
        except Exception as e:
            time.sleep(5)
    return ''
out = open('probe/out/result_titles.tsv', 'w')
for n in range(1, 120):
    s = get(f'https://efight.jp/wp-json/wp/v2/posts?categories=4&per_page=100&page={n}&_fields=date,link,title,tags')
    if not s.strip().startswith('['): print('stop', n); break
    js = json.loads(s)
    if not js: break
    for p in js:
        out.write(f"{p['date'][:10]}\t{p['link']}\t{','.join(map(str,p.get('tags') or []))}\t{html.unescape(p['title']['rendered'])}\n")
    time.sleep(0.5)
out.close()
