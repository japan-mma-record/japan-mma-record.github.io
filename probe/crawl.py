import sys,re,os,json,html,subprocess,urllib.parse as up,concurrent.futures as cf,time
sys.path.insert(0,'probe')
from common import decode_euc
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0'
KW=['優勝','準優勝','試合結果','大会結果','3位','ワンマッチ','グラップリング']
T0=time.time()
def get(u,n=2):
    b=b''
    for _ in range(n):
        b=subprocess.run(['curl','-sL','--max-time','45','-A',UA,u],capture_output=True).stdout
        if len(b)>200: break
        time.sleep(1)
    return b
def dec(b):
    m=re.search(rb'charset=["\']?([\w-]+)',b[:3000],re.I); e=(m.group(1).decode().lower() if m else 'utf-8')
    if 'euc' in e: return decode_euc(b)
    if 'shift' in e or 'sjis' in e: e='cp932'
    try: return b.decode(e,'replace')
    except LookupError: return b.decode('utf-8','replace')
def text(t):
    t=re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>|<!--.*?-->','',t)
    t=re.sub(r'(?i)<br\s*/?>|</(p|div|li|tr|h\d|dt|dd)>','\n',t); t=re.sub(r'(?i)</t[dh]>','\t',t)
    t=html.unescape(re.sub(r'<[^>]+>','',t))
    return '\n'.join(x for x in (re.sub(r'[ \t　\xa0]+',' ',l).strip() for l in t.split('\n')) if x)
def wp(b):
    out={}
    for k in KW:
        for p in range(1,11):
            r=get(f'{b}/wp-json/wp/v2/posts?search={up.quote(k)}&per_page=100&page={p}&_fields=id,date,link,title,content',1)
            try: a=json.JSONDecoder().raw_decode(r.decode("utf-8","replace").lstrip("\ufeff \n\r"))[0]
            except Exception: a=None
            if not isinstance(a,list):
                if p==1 and k==KW[0]: return []
                break
            for x in a: out[x['id']]=(x['link'],x['date'][:10],html.unescape(x['title']['rendered']),text(x['content']['rendered']))
            if len(a)<100: break
    return list(out.values())
def art(u,pats):
    t=dec(get(u)); ti=re.search(r'(?is)<title>(.*?)</title>',t); ti=html.unescape(ti.group(1).strip()) if ti else ''
    for p in pats:
        m=re.search(p,t)
        if m: break
    d=re.search(r'(20\d\d)[年/.-](\d\d?)[月/.-](\d\d?)',text(t))
    dd=re.search(r'"datePublished":\s*"(\d{4}-\d\d-\d\d)',t)
    return (u,dd.group(1) if dd else ('%s-%02d-%02d'%(d.group(1),int(d.group(2)),int(d.group(3))) if d else ''),ti,text(m.group(1)) if m else text(t)[:6000])
def ameblo(u):
    urls={}
    for p in range(1,200):
        t=dec(get(f'https://ameblo.jp/{u}/entrylist-{p}.html'))
        new={}
        for e,ti in re.findall(r'(?s)<a[^>]+href="(?:https://ameblo\.jp)?/%s/(entry-\d+\.html)[^"]*"[^>]*>(.*?)</a>'%re.escape(u),t):
            ti=re.sub(r'<[^>]+>','',ti).strip()
            if ti and e not in urls: new[e]=html.unescape(ti)
        if not new: break
        urls.update(new)
    pick=[e for e,ti in urls.items() if re.search(r'優勝|結果|入賞|メダル|試合|大会|カップ|杯|CUP|cup|OPEN|オープン|選手権|表彰|グラップ|ワンマッチ|金|銀|銅',ti)]
    return [art(f'https://ameblo.jp/{u}/{e}',[r'(?s)"entry_text":"(.*?)(?<!\\)"',r'(?s)<div[^>]*class="[^"]*skin-entryBody[^"]*"[^>]*>(.*?)<div[^>]*class="[^"]*(?:skin-entryFooter|articleFooter|js-entryFooter)',r'(?s)<div[^>]*id="entryBody"[^>]*>(.*?)<div class="(?:entryFooter|skin)']) for e in pick[:900]]
def srch(b):   # livedoor / hatena / fc2 / blogspot
    out={}
    if 'blogspot' in b:
        for k in KW:
            r=get(f'{b}/feeds/posts/default?alt=json&max-results=300&q={up.quote(k)}')
            try: es=json.loads(r)['feed'].get('entry',[])
            except Exception: continue
            for e in es:
                l=[x['href'] for x in e['link'] if x['rel']=='alternate']; l=l[0] if l else ''
                out[l]=(l,e['published']['$t'][:10],e['title']['$t'],text(e.get('content',e.get('summary',{'$t':''}))['$t']))
        return list(out.values())
    us=[]
    for k in KW:
        for enc in (['utf-8'] if 'haten' in b or 'hateblo' in b else ['utf-8','euc-jp']):
            got=0
            for p in range(1,30):
                q=up.quote(k.encode(enc)); pn='page' if 'haten' in b or 'hateblo' in b else 'p'
                t=dec(get(f'{b}/search?q={q}&{pn}={p}'))
                ls=[x for x in re.findall(r'href="((?:https?:)?[^"#?]*?/(?:archives/\d+\.html|entry/[^"#?]+))"',t) if b.split('//')[1] in x]
                n=[x for x in dict.fromkeys(ls) if x not in us]
                if not n: break
                us+=n; got+=len(n)
            if got: break
    return [art(u if u.startswith('http') else 'https:'+u,[r'(?s)<div class="article-body-inner">(.*?)<!-- /記事本文 -->',r'(?s)<div class="(?:article-body-inner|article-body|mainbody)">(.*?)(?:</article>|<div class="(?:article-footer|posted|related))',r'(?s)<div class="entry-content[^"]*">(.*?)<footer']) for u in us[:700]]
PRI=re.compile(r'結果|大会|試合|優勝|入賞|実績|戦績|result|taikai|news|blog|info|report|shiai|match|game|お知らせ|活動|archive|entry|post|20[012]\d',re.I)
BAD=re.compile(r'\.(jpe?g|png|gif|pdf|zip|mp4|mov|css|js|ico|xml|webp|svg|docx?|xlsx?)($|\?)|mailto:|tel:|javascript:|/wp-(json|admin|login|content)|/feed|replytocom|share|#',re.I)
def site(b,cap=260):
    t0=time.time(); host=b.split('/')[2].replace('www.','')
    q=[(0,b)]; seen={b}; out=[]
    def locs(u,dep=0):
        x=get(u,1).decode('utf-8','replace'); r=[]
        for l in re.findall(r'<loc>\s*(.*?)\s*</loc>',x):
            l=html.unescape(l).replace('<![CDATA[','').replace(']]>','')
            if l.endswith('.xml') and dep<2: r+=locs(l,dep+1)
            else: r.append(l)
        return r
    r='/'.join(b.split('/')[:3])
    for l in locs(r+'/sitemap.xml')[:3000]:
        if host in l and not BAD.search(l) and l not in seen: seen.add(l); q.append((1 if PRI.search(up.unquote(l)) else 2,l))
    n=0
    while q and n<cap and time.time()-t0<900:
        q.sort(key=lambda x:x[0]); k,u=q.pop(0); n+=1
        t=dec(get(u,1))
        if len(t)<300: continue
        tx=text(t)
        if re.search('優勝|準優勝|3位|３位',tx) and re.search(r'柔術|グラップ|BJJ|ノーギ',tx):
            ti=re.search(r'(?is)<title>(.*?)</title>',t); ti=html.unescape(ti.group(1).strip()) if ti else ''
            d=re.search(r'"datePublished":\s*"(\d{4}-\d\d-\d\d)',t); out.append((u,d.group(1) if d else '',ti,tx[:60000]))
        for a,x in re.findall(r'(?is)<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',t):
            try: a=up.urljoin(u,html.unescape(a)).split('#')[0]
            except Exception: continue
            if host not in a.split('?')[0] or BAD.search(a) or a in seen: continue
            seen.add(a); x=re.sub(r'<[^>]+>','',x)
            q.append((0 if re.search('結果|優勝|入賞|実績|戦績|result',x+up.unquote(a),re.I) else 1 if PRI.search(x+up.unquote(a)) else 3,a))
    return out
def note(u):
    out=[]
    for p in range(1,60):
        try: c=json.loads(get(f'https://note.com/api/v2/creators/{u}/contents?kind=note&page={p}'))['data']
        except Exception: break
        for x in c.get('contents',[]):
            if re.search('優勝|結果|大会|試合|入賞|メダル|杯|カップ',x.get('name') or ''):
                try: y=json.loads(get(f'https://note.com/api/v3/notes/{x["key"]}'))['data']; bd=text(y.get('body') or '')
                except Exception: bd=x.get('body') or ''
                out.append((f'https://note.com/{u}/n/{x["key"]}',(x.get('publishAt') or '')[:10],x['name'],bd))
        if c.get('isLastPage',True): break
    return out
def wp2(b):
    r=wp(b)
    return r if r else site(b if b.count('/')>2 else b+'/')
def run(j):
    k,b=j
    try: r={'wp':wp2,'site':site,'note':note,'ameblo':ameblo,'blog':srch}[k](b)
    except Exception as e: return j,'ERR '+repr(e)
    return j,r
jobs=[l.split() for l in open('probe/jobs.txt') if l.strip()]
os.makedirs('out',exist_ok=True)
f=open('out/arts.jsonl','w'); ix=open('out/index.tsv','w')
with cf.ThreadPoolExecutor(40) as ex:
    fs=[ex.submit(run,j) for j in jobs]
    for q in cf.as_completed(fs):
        j,r=q.result(); ix.write('\t'.join(j)+'\t'+(r if isinstance(r,str) else str(len(r)))+'\n'); print(j,r if isinstance(r,str) else len(r),int(time.time()-T0),flush=True)
        if not isinstance(r,str):
            for x in r: f.write(json.dumps([j[1]]+list(x),ensure_ascii=False)+'\n')
f.close()
