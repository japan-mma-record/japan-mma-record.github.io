import sys,subprocess,os,hashlib,concurrent.futures as cf
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0'
os.makedirs('out',exist_ok=True)
us=sys.argv[1:]
if us[0].startswith('file:'): us=[l.strip() for l in open(us[0][5:]) if l.strip()]
def g(a):
    i,u=a
    r=subprocess.run(['curl','-sL','--max-time','60','-A',UA,'-w','%{http_code} %{url_effective}','-o',f'out/{i}.bin',u],capture_output=True,text=True).stdout
    return i,u,r
with cf.ThreadPoolExecutor(16) as ex:
    with open('out/index.tsv','w') as f:
        for i,u,r in ex.map(g,enumerate(us)):
            f.write(f'{i}\t{u}\t{r}\n'); print(i,u,r)
