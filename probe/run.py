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

for t in ['月闘','我道会館RofC','格闘王国','禅道会','日本総合格闘技協会','日本格闘競技連盟','FIGHT FOR JAPAN','空道','新☆四角いジャングル','RISINGON','ワールド・シリーズ・オブ・ファイティング (日本)','タイタンファイト']:
    s2=get(API+urllib.parse.urlencode({'action':'parse','page':t,'prop':'wikitext','format':'json','formatversion':2,'redirects':1}))
    open('probe/out/wt_'+t.replace('/','_')+'.txt','w').write(json.loads(s2)['parse']['wikitext'] if s2 and '"parse"' in s2 else 'NONE')
for q in ['キングダムエルガイツ','A-Toys','格闘技のおもちゃ箱']:
    s2=get(API+urllib.parse.urlencode({'action':'query','list':'search','srsearch':q,'srlimit':20,'format':'json'}))
    open('probe/out/sr_'+q+'.txt','w').write(s2)
