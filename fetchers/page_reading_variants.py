"""総合・キックの選手ページで、読みが同じなのに書き方（漢字の違い・かな・カタカナ）で2つに分かれている候補を出す（作業4 2026-12-25。調べもの用。自動では直さない）。

build のあとに実行する（_site を読むだけ。要 pykakasi）。
  python3 fetchers/page_reading_variants.py       … 同じ所属（page_variants.py の norm でそろえた所属）で読みが同じ・3年以内・同じ日に両方の名前で出ていない組
  python3 fetchers/page_reading_variants.py prom  … 同じ団体で読みが同じ・2年以内の組のうち、所属が重ならないもの（片方の所属が空のものを中心に目で見る。別の人が多い）
出た行を目で見て、data/bout_ids.tsv に試合ごとに書く（少ないページの試合を多いページの番号へ）。
よくある名前（中村ひろき など）・所属が離れる組・海外の記録サイトで別の選手番号になっている組（data/sherdog/fighter_map.tsv）はつながない。
柔術・グラップリング・空手・ボクシング・アマチュアの立ち技の試合は見ない。
"""
import json,collections,re,sys,os,pykakasi
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path[:0]=[ROOT,os.path.join(ROOT,'fetchers')]
from page_variants import norm
kk=pykakasi.kakasi()
def rd(s):
    r=''.join(x['hira'] for x in kk.convert(s)).replace(' ','').replace('　','').replace('・','')
    return ''.join(chr(ord(c)-0x60) if 'ァ'<=c<='ヶ' else c for c in r)
F=json.load(open('_site/data/fighters.json',encoding='utf-8'))
ev={e[0]:e for e in json.load(open('_site/data/events.json',encoding='utf-8'))}
rec=collections.defaultdict(list)
for k,bs in json.load(open('_site/data/bouts.json',encoding='utf-8')).items():
    e=ev.get(k)
    if not e: continue
    for b in bs:
        if re.search('柔術|グラップ|空手|ボクシング|アマチュア（立ち技）', str(b[11] or '')) or '帯' in str(b[9]): continue
        for n,g in ((1,16),(3,17)):
            if b[n]: rec[b[n]].append((e[1],k,e[2],norm(b[g] if len(b)>g else '')))
done={l.split('\t')[0] for l in open('data/split_person.tsv',encoding='utf-8')}
JP=re.compile(r'[ぁ-んァ-ヶ一-龥]')
mode=sys.argv[1] if len(sys.argv)>1 else 'gym'
grp=collections.defaultdict(set)
for i,rs in rec.items():
    if i in F and JP.search(F[i][0]) and len(norm(F[i][0]))>=3:
        for r in rs:
            key=r[2] if mode=='prom' else r[3]
            if key: grp[key].add(i)
seen=set()
for p,ids in grp.items():
    R=collections.defaultdict(list)
    for i in ids: R[rd(F[i][0])].append(i)
    for r,L in R.items():
        if len(L)<2 or len(r)<4: continue
        for x in range(len(L)):
            for y in range(x+1,len(L)):
                a,b=L[x],L[y]
                if (a,b) in seen or norm(F[a][0])==norm(F[b][0]) or F[a][0] in done or F[b][0] in done: continue
                seen.add((a,b))
                da={q[0] for q in rec[a]}; db={q[0] for q in rec[b]}
                if da&db: continue
                ga={q[3] for q in rec[a] if q[3]}; gb={q[3] for q in rec[b] if q[3]}
                if mode=='prom' and ga&gb: continue
                gap=min(abs(int(s[:4])-int(t[:4])) for s in da for t in db)
                if gap<=(2 if mode=='prom' else 3):
                    print(gap,F[a][0],a,len(rec[a]),'/'.join(sorted(ga))[:30],F[b][0],b,len(rec[b]),'/'.join(sorted(gb))[:30],p,min(da),max(da),min(db),max(db),sep=' | ')
