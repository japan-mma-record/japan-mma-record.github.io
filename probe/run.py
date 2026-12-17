import sys,subprocess,os,time
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0'
os.makedirs('out',exist_ok=True)
us=[l.strip() for l in open(sys.argv[1][5:]) if l.strip()]
T=time.time();bad=0
with open('out/index.tsv','w') as f:
    for i,u in enumerate(us):
        if time.time()-T>510: break
        for k in range(2):
            r=subprocess.run(['curl','-sL','--max-time','40','-A',UA,'-w','%{http_code} %{url_effective}','-o',f'out/{i}.bin',u],capture_output=True,text=True).stdout
            if r[:3] in('200','404'): bad=0;break
            bad+=1; time.sleep(30)
        f.write(f'{i}\t{u}\t{r}\n');f.flush()
        if bad>=6: break
        time.sleep(4)
