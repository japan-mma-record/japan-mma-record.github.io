# 読む前に robots.txt を見て、Claude（または全部の機械）を断っているサイトは読まない
import sys,os,time,urllib.request,urllib.parse,urllib.robotparser,ssl,threading,collections,gzip,re
UA='Mozilla/5.0 (compatible; japan-mma-record-bot; +https://japan-mma-record.github.io/)'
BOTS=['ClaudeBot','Claude-User','anthropic-ai','Claude-Web','japan-mma-record-bot']
os.makedirs('probe/out',exist_ok=True)
L=threading.Lock();idx=open('probe/index.txt','w')
def get(u,t=50):
    u=urllib.parse.quote(u,safe=":/?&=%#,+~@!$'()*;[]")
    r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':UA,'Accept-Language':'ja,en;q=0.8'}),timeout=t)
    return r.status,r.read()
def host(h,items):
    sch=items[0][1].split(':')[0]
    rp=urllib.robotparser.RobotFileParser()
    try: rp.parse(get(f'{sch}://{h}/robots.txt')[1].decode('utf-8','replace').splitlines())
    except urllib.error.HTTPError as e:
        rp.allow_all=e.code in(404,410); rp.disallow_all=not rp.allow_all; rp.modified()
    except Exception as e: rp.disallow_all=True
    for n,u in items:
        st,b='ROBOTS',b''
        if all(rp.can_fetch(x,u) for x in BOTS):
            for k in range(2):
                try: st,b=get(u);break
                except urllib.error.HTTPError as e: st=e.code;break
                except Exception as e: st=type(e).__name__;time.sleep(3)
            time.sleep(0.8)
        open(f'probe/out/{n}.html','wb').write(b)
        with L: idx.write(f'{n} {st} {len(b)} {u}\n');idx.flush()
d=collections.OrderedDict()
for n,u in enumerate([l.strip() for l in open('probe/urls.txt') if l.strip()],1): d.setdefault(urllib.parse.urlparse(u).netloc,[]).append((n,u))
T=[threading.Thread(target=host,args=x) for x in d.items()]
[t.start() for t in T];[t.join() for t in T]
