"""eFight の何ページかに分かれた試合結果の記事（2013〜2019年ごろ。「1 2 3 … 次のページへ」）の2ページ目以降を、probe-web の履歴から読んで
data/efh_<団体>/bouts.tsv に足す（94回目。一度だけ動かす。fetchers/boutreview_old_kick.py は1ページ目しか読んでいなかった）。

1) probe-web の履歴の全「probe results」のコミットの probe/index.txt から、URL → (コミット, 番号) の表を作る（/tmp/claude-0/w/idx.json）
2) efh_* の大会の出典の記事の1ページ目に「/2/」などのリンクがあれば、2ページ目以降を履歴から読み、efight_kick.parse でまとめて読む
3) まだ無い組み合わせの試合だけ足す（オヤジファイト・中学生・U-15・ジュニア・キッズ・アマチュア・エキシビションは入れない）
履歴に無いページは /tmp/claude-0/w/miss.txt に書くので、probe-web で取ってからもう一度動かす。

使い方: python3 fetchers/efh_paged.py --index   （表を作る）
        python3 fetchers/efh_paged.py [--write]
"""
import sys
if '--index' in sys.argv:
    import subprocess,sys,json
    r=subprocess.run(['git','log','--format=%H %s','origin/probe-web'],capture_output=True,text=True).stdout.split('\n')
    cs=[l.split(' ',1)[0] for l in r if 'probe results' in l]
    p=subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    idx={}
    for c in reversed(cs):
        p.stdin.write(f'{c}:probe/index.txt\n'.encode()); p.stdin.flush()
        h=p.stdout.readline().split()
        if h[1]==b'missing': continue
        d=p.stdout.read(int(h[2])); p.stdout.read(1)
        for line in d.decode('utf-8','replace').splitlines():
            a=line.split(' ',3)
            if len(a)==4 and a[1]=='200': idx[a[3].strip()]=(c,a[0])
    json.dump(idx,open('/tmp/claude-0/w/idx.json','w'))
    print(len(cs),len(idx))
    sys.exit(0)
import json,subprocess,sys,os,csv,re,glob
sys.path.insert(0,'fetchers')
import efight_kick as EK
os.makedirs('/tmp/claude-0/w',exist_ok=True)
idx=json.load(open('/tmp/claude-0/w/idx.json'))
p=subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
def page(u):
    k=idx.get(u) or idx.get(u.rstrip('/')) or idx.get(u.rstrip('/')+'/')
    if not k: return None
    p.stdin.write(f'{k[0]}:probe/out/{k[1]}.html\n'.encode()); p.stdin.flush()
    h=p.stdout.readline().split()
    if h[1]==b'missing': return None
    d=p.stdout.read(int(h[2])); p.stdout.read(1)
    return d.decode('utf-8','replace')
WRITE='--write' in sys.argv
tot=0; miss=[]; REV=open('/tmp/claude-0/w/rev.tsv','w')
for folder in sorted(glob.glob('data/efh_*')):
    E=list(csv.DictReader(open(folder+'/events.tsv',encoding='utf-8'),delimiter='\t'))
    B=list(csv.DictReader(open(folder+'/bouts.tsv',encoding='utf-8'),delimiter='\t'))
    added=0
    for e in E:
        u=e['url'].rstrip('/')
        m=re.match(r'(https://efight\.jp/result-\d+_\d+)',u)
        if not m: continue
        u=m[1]
        t=page(u)
        if not t: continue
        ks=[k for k in range(2,12) if f'{u}/{k}/' in t or f'{u}/{k}"' in t]
        if not ks: continue
        lines=EK.body_lines(t)
        ok=True
        for k in ks:
            t2=page(f'{u}/{k}')
            if not t2: ok=False; miss.append(f'{u}/{k}'); continue
            lines+=EK.body_lines(t2)
        ev,bs=EK.parse(lines,e['sb_id'])
        prev=[b for b in B if b['sb_id']==e['sb_id']]
        have={frozenset((b['fighter1'],b['fighter2'])) for b in prev}
        add=[b for b in bs if not re.search(r'オヤジ|おやじ|中学生|小学|U-?1[0-9]|ジュニア|キッズ|アマチュア|エキシ|JUNIOR|一般|[A-CＡ-Ｃ]クラス|セミプロ|空手マッチ|防具|ヘッドギア|ワンキャッチ|1R2分2R1分|NEW AGE',b['label']+b['title']) and b['fighter1'] and b['fighter2'] and frozenset((b['fighter1'],b['fighter2'])) not in have]
        if add:
            print(folder,e['sb_id'],e['name'],len(prev),'+',len(add), '' if ok else 'MISSING PAGES')
            added+=len(add)
            for b in add: b['sb_id']=e['sb_id']; B.append(b); REV.write('\t'.join([folder,e['sb_id'],b['label'],b['title'],b['fighter1'],b['fighter2'],b['winner'],b['method']])+'\n')
    tot+=added
    if WRITE and added:
        # renumber per event: keep existing numbering if unique, else assign by order
        from collections import defaultdict
        g=defaultdict(list)
        for b in B: g[b['sb_id']].append(b)
        out=[]
        for sid in sorted(g):
            bb=g[sid]; nums=[b['match_no'] for b in bb]
            if not all(nums) or len(set(nums))<len(nums):
                for i,b in enumerate(bb): b['match_no']=str(len(bb)-i)
            out+=bb
        with open(folder+'/bouts.tsv','w',encoding='utf-8',newline='') as fp:
            w=csv.DictWriter(fp,['sb_id','match_no','label','title','fighter1','gym1','fighter2','gym2','winner','method','round','time','video'],delimiter='\t',lineterminator='\n',extrasaction='ignore')
            w.writeheader(); w.writerows(out)
print('total',tot,'missing pages',len(miss)); open('/tmp/claude-0/w/miss.txt','w').write('\n'.join(miss)+'\n')
