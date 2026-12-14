import json, os, re, time, urllib.request, html
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
os.makedirs('probe/out', exist_ok=True)
def get(u):
    for i in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60).read().decode('utf-8', 'replace')
        except Exception as e:
            err = str(e); time.sleep(5)
    return 'ERR ' + err
def text(h):
    h = re.sub(r'<script.*?</script>|<style.*?</style>', '', h, flags=re.S)
    h = re.sub(r'<br\s*/?>|</p>|</div>|</h\d>|</li>|</td>|</tr>', '\n', h)
    return html.unescape(re.sub(r'<[^>]+>', '', h))
out = open('probe/out/efight.jsonl', 'w')
for n in range(1, 60):
    s = get(f'https://efight.jp/wp-json/wp/v2/posts?tags=809&per_page=100&page={n}&_fields=id,date,link,title,content')
    if s.startswith('ERR') or not s.strip().startswith('['):
        print('stop', n, s[:200]); break
    js = json.loads(s)
    if not js: break
    for p in js:
        out.write(json.dumps({'date': p['date'], 'link': p['link'], 'title': html.unescape(p['title']['rendered']), 'text': text(p['content']['rendered'])}, ensure_ascii=False) + '\n')
    print(n, len(js)); time.sleep(1)
out.close()
