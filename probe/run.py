import json, os, re, time, urllib.request, html
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
os.makedirs('probe/out', exist_ok=True)
def get(u):
    err=''
    for i in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60).read().decode('utf-8', 'replace')
        except Exception as e:
            err = str(e); time.sleep(5)
    return 'ERR ' + err
for kind in ('tags', 'categories'):
    out = open(f'probe/out/efight_{kind}.tsv', 'w')
    for n in range(1, 200):
        s = get(f'https://efight.jp/wp-json/wp/v2/{kind}?per_page=100&page={n}&_fields=id,name,slug,count')
        if not s.strip().startswith('['): print(kind, 'stop', n, s[:100]); break
        js = json.loads(s)
        if not js: break
        for t in js: out.write(f"{t['id']}\t{t['count']}\t{t['slug']}\t{html.unescape(t['name'])}\n")
        time.sleep(0.5)
    out.close()
