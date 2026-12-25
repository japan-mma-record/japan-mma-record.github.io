"""gidstats の選手ページを Actions の textdump.yml（links=html）で読んだログから、data/sns/gidstats.tsv に行を足す（作業9 2026-12-26）。
使い方: python3 fetchers/sns_gidstats_textdump.py <textdump のジョブのログ> <読んだ住所の一覧（1行1つ）>
ログは gh api repos/<owner>/<repo>/actions/jobs/<ジョブ番号>/logs で取る。前からある行は変えない。"""
import sys,os,re,csv,io,base64,tarfile
HERE=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import importlib.util
spec=importlib.util.spec_from_file_location('g',os.path.join(HERE,'fetchers','sns_gidstats.py')); g=importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
log,urls_file=sys.argv[1],sys.argv[2]
L=open(log,encoding='utf-8',errors='replace').read().split('\n')
i=max(k for k,l in enumerate(L) if l.rstrip().endswith(' BEGIN'))
s=''
for l in L[i+1:]:
    t=l.rstrip('\r').split(' ',1)[1] if ' ' in l else ''
    if t=='END': break
    s+=t.strip()
tf=tarfile.open(fileobj=io.BytesIO(base64.b64decode(s)))
files={m.name:tf.extractfile(m).read().decode('utf-8','replace') for m in tf.getmembers()}
urls=[u.strip() for u in open(urls_file) if u.strip()]
OUT=os.path.join(HERE,'data','sns','gidstats.tsv')
rows={}
for r in csv.DictReader(open(OUT,encoding='utf-8'),delimiter='\t'):
    rows[r['url']]=r
new=sns=0
for u in urls:
    fn=re.sub(r'[^A-Za-z0-9]+','_',u)[-120:]+'.html'
    if fn not in files or u in rows: continue
    name,x,ig,fights=g.parse(files[fn])
    if not name: continue
    rows[u]={'url':u,'name':name,'x':x,'instagram':ig,'fights':';'.join(f'{d}:{o}' for d,o in fights)}
    new+=1; sns+=bool(x or ig)
with open(OUT,'w',encoding='utf-8',newline='') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow(['url','name','x','instagram','fights'])
    for u in sorted(rows):
        r=rows[u]; w.writerow([u,r['name'],r['x'],r['instagram'],r['fights']])
print('files',len(files),'new',new,'sns',sns)
