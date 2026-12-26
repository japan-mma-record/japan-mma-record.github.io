"""同じ所属の、片仮名の名前のページと英字（ローマ字）の名前のページの組を出す（作業4 2026-12-26。調べもの用。自動では直さない。build のあとに実行。要 pykakasi・rapidfuzz）。

  python3 fetchers/gym_latin_kana_pairs.py > 候補.tsv
所属の語（4字以上、bjj・team などのよくある語を除く）が重なるページだけを比べ、名前の読み（語順は問わない）の近さ 78 以上を出す。
出た組は1組ずつ、ジム・帯・年齢の区分・時期を見て、柔術は data/bjj_same_page.tsv、総合・キックは data/bout_ids.tsv（page_merge_rows.py）に書く。
名字だけ同じきょうだい・親子、名前の違う人（Riku / Rito など）はつながない。split_person.tsv にある名前は先に見る。
"""
import json,re,collections,os,unicodedata
from rapidfuzz import fuzz
import pykakasi
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
kk=pykakasi.kakasi()
F=json.load(open('_site/data/fighters.json'));B=json.load(open('_site/data/bouts.json'))
gy=collections.defaultdict(collections.Counter)
for eid,bs in B.items():
    for b in bs:
        for i,g in ((1,16),(3,17)):
            if b[i] and len(b)>g and b[g]: gy[b[i]][b[g]]+=1
import glob
for k in F:
    p=f'_site/pf/{k}.json'
    if os.path.exists(p):
        try:
            for x in json.load(open(p)).get('r',[]):
                if x[4]: gy[k][x[4]]+=1
        except: pass
def rom(s):
    s=unicodedata.normalize('NFKC',s)
    if re.search(r'[ぁ-んァ-ヶ一-龥]',s): s=' '.join(x['hepburn'] for x in kk.convert(s.replace('・',' ')))
    s=unicodedata.normalize('NFKD',s); s=''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z ]',' ',s.lower())
STOP={'bjj','jiu','jitsu','jujitsu','team','academy','gym','dojo','brazilian','japan','the','club','do','jo','jiujitsu','kai','fight','mma'}
def gtok(g):
    return {t for t in rom(g).split() if len(t)>=4 and t not in STOP}
kat=[k for k,v in F.items() if re.fullmatch(r'[ァ-ヶー・＝ 　]+',v[0]) and '・' in v[0]]
lat=[k for k,v in F.items() if re.fullmatch(r"[A-Za-zÀ-ÿ .'\-]+",v[0]) and ' ' in v[0].strip()]
idx=collections.defaultdict(list)
for k in lat:
    for g in gy[k]:
        for t in gtok(g): idx[t].append(k)
def nm(s):
    s=rom(s); return ' '.join(sorted(s.split()))
seen=set()
for k in kat:
    cand=set()
    for g in gy[k]:
        for t in gtok(g): cand.update(idx.get(t,[]))
    if not cand: continue
    a=nm(F[k][0])
    for j in cand:
        s=fuzz.token_sort_ratio(a,nm(F[j][0]))
        if s>=78 and (k,j) not in seen:
            seen.add((k,j))
            print(f'{s:.0f}',k,F[k][0],dict(gy[k].most_common(2)),j,F[j][0],dict(gy[j].most_common(2)),sep='\t')
