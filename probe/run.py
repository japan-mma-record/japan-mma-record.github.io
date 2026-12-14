import json, os, re, time, urllib.request, html
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
os.makedirs('probe/out/mh2', exist_ok=True)
def get(u):
    for i in range(2):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=90).read().decode('utf-8', 'replace')
        except Exception as e:
            err=str(e); time.sleep(3)
    return 'ERR '+err
for u in open('probe/acf_urls.txt').read().split():
    pid=u.rstrip('/').split('/')[-1]
    s=get(f'https://miruhon.net/wp-json/wp/v2/posts/{pid}?_fields=date,link,title,content')
    try:
        js=json.loads(s); c=js['content']['rendered']
        c=re.sub(r'<br\s*/?>|</p>|</h\d>|</li>|</tr>|</div>','\n',c); c=html.unescape(re.sub(r'<[^>]+>','',c))
        c=re.sub(r'\n\s*\n+','\n',c)
        open(f'probe/out/mh2/{pid}.txt','w').write(js['date']+'\n'+u+'\n'+html.unescape(js['title']['rendered'])+'\n'+c)
    except Exception as e:
        open(f'probe/out/mh2/{pid}.txt','w').write('ERR '+s[:300])
