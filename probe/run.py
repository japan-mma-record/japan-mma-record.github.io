import json, os, re, time, urllib.request, urllib.parse
UA = 'Mozilla/5.0 (compatible; research-bot)'
os.makedirs('probe/out', exist_ok=True)
def get(u):
    for i in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60).read().decode('utf-8', 'replace')
        except Exception as e:
            time.sleep(3)
    return ''
API='https://ja.wikipedia.org/w/api.php?'
def members(cat):
    r=[];cont=''
    while True:
        js=json.loads(get(API+urllib.parse.urlencode({'action':'query','list':'categorymembers','cmtitle':cat,'cmlimit':500,'format':'json','cmcontinue':cont})) or '{}')
        r+= [m['title'] for m in js.get('query',{}).get('categorymembers',[])]
        cont=js.get('continue',{}).get('cmcontinue')
        if not cont: return r
out=open('probe/out/cats.txt','w')
seen=set()
todo=['Category:日本の格闘技団体','Category:総合格闘技団体','Category:キックボクシング団体','Category:日本の格闘技イベント','Category:総合格闘技イベント','Category:格闘技イベント','Category:キックボクシングの大会','Category:日本の総合格闘技','Category:日本のキックボクシング']
depth={t:0 for t in todo}
while todo:
    c=todo.pop(0)
    if c in seen: continue
    seen.add(c)
    ms=members(c)
    out.write(f'## {c} ({len(ms)})\n')
    for m in ms:
        out.write(m+'\n')
        if m.startswith('Category:') and depth[c]<2 and m not in depth:
            depth[m]=depth[c]+1; todo.append(m)
    time.sleep(0.3)
out.close()
for t in ['キングダムエルガイツ','BreakingDown','日本の格闘技団体一覧','総合格闘技団体の一覧','キックボクシング団体の一覧']:
    s=get(API+urllib.parse.urlencode({'action':'parse','page':t,'prop':'wikitext','format':'json','formatversion':2}))
    open('probe/out/wt_'+t+'.txt','w').write(json.loads(s)['parse']['wikitext'] if s and '"parse"' in s else 'NONE '+s[:300])
