import csv,re,sys,difflib,unicodedata
import pykakasi
kks=pykakasi.kakasi()
def rom(s): return ''.join(x['hepburn'] for x in kks.convert(s)).lower()
def simp(s): 
    s=unicodedata.normalize('NFKC',s).lower()
    s=re.sub(r'ou|oo','o',s); s=re.sub(r'uu','u',s); s=s.replace('ee','e').replace('ii','i').replace('aa','a')
    s=s.replace('si','shi').replace('ti','chi').replace('tu','tsu').replace('hu','fu').replace('zi','ji').replace('l','r').replace('v','b')
    return re.sub(r'[^a-z]','',s)
AL={}
for r in csv.DictReader(open('data/gym_aliases.tsv'),delimiter='\t'):
    AL[re.sub(r'[\W_]','',unicodedata.normalize('NFKC',r['name']).lower())]=r['to']
def gnorm(g):
    k=re.sub(r'[\W_]','',unicodedata.normalize('NFKC',g).lower())
    g=AL.get(k,g)
    return simp(rom(g))
for l in open(sys.argv[1]):
    u,pr,d,dv,p,en,tm,ja,gj=l.rstrip('\n').split('\t')[:9]
    jr=[simp(rom(x)) for x in re.split(r'[・\s　]+',ja) if x]
    er=[simp(x) for x in re.split(r'[\s.]+',en) if x and len(x)>1]
    ns=max((difflib.SequenceMatcher(None,a,b).ratio() for a in jr for b in er if a and b),default=0)
    gs=difflib.SequenceMatcher(None,gnorm(gj),gnorm(tm)).ratio()
    if ns>=0.75 and gs>=0.45:
        print(f'{ns:.2f}\t{gs:.2f}',u,pr,d,dv,p,en,tm,ja,gj,sep='\t')
