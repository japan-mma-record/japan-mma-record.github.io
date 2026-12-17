import sys,subprocess,os,hashlib,concurrent.futures as cf
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0'
os.makedirs('out',exist_ok=True)
us=sys.argv[1:]
if us[0].startswith('file:'): us=[l.strip() for l in open(us[0][5:]) if l.strip()]
if us[0].startswith('month:'):
    sys.path.insert(0,'probe'); from ldblog_titles import month
    with cf.ThreadPoolExecutor(10) as ex, open('out/titles.tsv','w') as f, open('out/index.tsv','w') as ix:
        for u,r in zip(us,ex.map(lambda u:month(u[6:]),us)):
            ix.write(f'0\t{u}\t{len(r)}\n')
            for x in r: f.write('\t'.join(x)+'\n')
    sys.exit()
def g(a):
    i,u=a
    if True:
        import time; time.sleep(2.5)
    r=subprocess.run(['curl','-sL','--max-time','180','--retry','3','--retry-delay','10','-A',UA,'-w','%{http_code} %{url_effective}','-o',f'out/{i}.bin',u],capture_output=True,text=True).stdout
    return i,u,r
with cf.ThreadPoolExecutor(1 if 'fc2.com' in us[0] or 'search.yahoo' in us[0] else 4) as ex:
    with open('out/index.tsv','w') as f:
        for i,u,r in ex.map(g,enumerate(us)):
            f.write(f'{i}\t{u}\t{r}\n'); print(i,u,r)
