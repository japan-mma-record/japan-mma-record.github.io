#!/usr/bin/env python3
"""JJFJ（全日本柔術連盟）の閉じた公式サイト jjfj.org の公式結果の記事（web.archive.org の保存）を data/podium.tsv に入れる（2026-12-17 作業3）。
1. 調べもの用の枝（probe-web-3）の peek.yml で記事の保存を読み、out の index.tsv と N.bin のフォルダを作る
2. python3 fetchers/jjfj_merge.py <フォルダ>…            … 記事を読み（jjfj_articles.py）、大会ごとに今ある入賞と照らして件数と食い違いを出す
   python3 fetchers/jjfj_merge.py <フォルダ>… --write    … data/podium.tsv を書き直す
   今ある入賞（ブログなど）と同じ人は、行を残してローマ字の名前・公式の区分と順位を書き足す（二重にしない）。無い入賞は足す。
   FORCE は手で確かめた同じ人、DROP は公式結果と食い違うので消した行。新しい記事は EV に「記事番号 → 大会」を書く
3. python3 fetchers/en_links.py → python3 build.py → python3 fetchers/test_all.py
要：pip install pykakasi
"""
import sys,csv,json,re,collections,difflib,unicodedata
sys.path[:0]=['.','fetchers']
from divja import div_ja
import pykakasi
EV={}
def e(ids,d,n,v):
    for i in ids: EV[i]=(d,n,v)
R=range
e([414],'2008-05-05','ヒクソン・グレイシー杯国際柔術大会2008','浜松アリーナ')
e([1187],'2009','イースト・ジャパン2009','')
e([1462],'2010','ジャパン・オープン国際柔術大会2010','')
e([1628],'2010','サウス・ジャパン2010','')
e([1642],'2010-08-01','全日本柔術選手権大会2010','埼玉武道館（埼玉県上尾市）')
e(R(1735,1772),'2010-11-20','ヒクソン・グレイシー杯国際柔術大会2010','川崎市とどろきアリーナ')
e([1924],'2011','ウェスト・ジャパン2011','')
e(R(2180,2195),'2012-03-24','ウェスト・ジャパン2012','愛知県武道館')
e(R(2275,2286),'2012-08-04','ヒクソン・グレイシー杯国際柔術大会2012','町田市体育館')
e(R(2435,2446),'2013-05-19','イースト・ジャパン2013','墨田区総合体育館')
e(R(2515,2526),'2013','ALL JAPAN 2013（全日本柔術選手権2013）','町田市総合体育館')
e(R(2568,2577),'2013-11-17','ヒクソン・グレイシー杯国際柔術大会2013','愛知県武道館')
e(R(2638,2650),'2014-02-08','WORLD PRO JAPAN TRIAL 2014（アブダビワールドプロ柔術 日本予選 2014）','武蔵野総合体育館')
e([2734,2735],'2014','イースト・ジャパン・キッズ2014','')
e(R(2824,2836),'2014-11-24','ヒクソン・グレイシー杯国際柔術大会2014','東京体育館')
e([2848],'2015-01-11','ジャパン・ナショナル・プロ 2015','埼玉県立武道館')
e(R(2899,2908),'2015-05-31','ウェスト・ジャパン2015','愛知県武道館')
e(R(3010,3022),'2015-12-19','ALL JAPAN 2015（JJFJ全日本選手権大会2015）','横須賀アリーナ')
e(R(3094,3104),'2016-07-10','ヒクソン・グレイシー杯国際柔術大会2016','千葉ポートアリーナ')
e([1598,1601],'2010-07-11','ウェスト・ジャパン2010','愛知県武道館')
e([2080,2081,2082,2083,2084,2085,2086,2087,2088,2089,2090,2091,2092,2093,2094,2095,2096],'2011-10-23','ヒクソン・グレイシー杯国際柔術大会2011','駒沢体育館')
e(R(2223,2232),'2012-06-24','イースト・ジャパン2012','千葉ポートアリーナ')
e(R(2332,2343),'2012-11-03','全日本柔術選手権2012','浜北グリーンアリーナ（浜北総合体育館）')
e(R(2372,2381),'2013-02-03','アブダビワールドプロ柔術 日本予選 2013','駒沢オリンピック総合運動場屋内球技場')
e(R(2762,2779),'2014-08-24','全日本柔術選手権2014','墨田区総合体育館')
e([1334],'2009-11-15','全日本柔術選手権大会2009','川崎市とどろきアリーナ')
e([1342],'2009-11-15','全日本柔術選手権大会2009','川崎市とどろきアリーナ')
e([2068],'2011-10-08','ワールドプロ日本予選2012','町田市総合体育館')
e([1459],'2010-03-21','アブダビプロ柔術アジア予選 2010','駒沢オリンピック公園総合運動場体育館')
FORCE=[
('2009-11-15', 'ポール・シュライナー', 'アダルト黒帯 アブソルート', '2', 'PRETA/ADULTO/ABSOLUTO', 'Schriner Paul', '2'),
('2009-11-15', '松村威', 'アダルト茶帯 メイオペサード(アダルト&マスター混合)', '1', 'MARROM/MASTER/MEIO-PESADO', 'Matsumura Takeshi', '1'),
('2011-10-08', 'ジョセフィーナ・ヨコヤマ・ヴィレイラ', '女子紫茶黒帯 アブソルート', '3', 'FEMALE PURPE + BROWN + BLACK ABSOLUTO', 'Vieirayokoyama Josefina', '3'),
('2012-11-03', 'エジムンド・カバウカンチ', '黒帯 無差別級', '2', 'MALE-PRETA-ADULTO-ABSOLUTO', 'Junior Cavalcante', '2'),
('2012-11-03', 'ボヤデーロ・サンタナ', '青帯 階級別', '1', 'MALE-AZUL-ADULTO-PESADISSIMO', 'Ota Giedre', '1'),
('2012-11-03', 'フジタ・ヨウヘイ', '白帯 階級別', '1', 'MALE-BRANCA-ADULTO-LEVE', 'Fujita Yohei', '2'),
('2012-11-03', 'ホドリゴ・ヒベイロ', '白帯 階級別', '2', 'MALE-BRANCA-ADULTO-LEVE', 'Ribeiro Da Silva Rodrigo', '1'),

('2010-11-20','ハファエル・メンデス','アダルト黒帯 ペナ','1','MALE-PRETA-ADULTO-PENA','Rafael Mendes','2'),
('2010-11-20','ギリャルミ・メンデス','アダルト黒帯 ペナ','2','MALE-PRETA-ADULTO-PENA','Guilherme Mendes','1'),
('2012-08-04','アンデルソン高橋','アダルト茶帯 メジオ','2','MALE_BROWN_ADULTO_MEDIO','Takahashi Anderson','3'),
('2012-08-04','高橋実','アダルト茶帯 メジオ','3','MALE_BROWN_ADULTO_MEDIO','Takahashi Minoru','2'),
('2010-07-11', 'ボヤデーロ・サンタナ', '白帯 階級別', '1', 'WHITE / ADULTO / PESADO', 'Ota Giedre', '1'),
('2010-07-11', 'ボヤデーロ・サンタナ', '白帯 無差別級', '2', 'WHITE / ADULTO / ABSOLUTO', 'Ota Giedre', '2'),
('2010-11-20', 'シェイン・ライス', 'アダルト黒帯 ペナ', '3', 'MALE-PRETA-ADULTO-PENA', 'Shane Rice', '3'),
('2010-11-20', 'ミャオ・ジン', '青帯オープンクラス', '1', 'FEMALE-AZUL-ADULTO-ABSOLUTO', 'Miao Jie', '1'),
('2010-11-20', 'ミャオ・ジン', '青帯 階級別', '1', 'FEMALE-AZUL-ADULTO-LEVE', 'Miao Jie', '1'),
('2011-10-23', 'ヒロ・ヤマニハ', 'アダルト紫帯 アブソルート', '3', 'MALE_PURPLE_ADULTO_ABSOLUTO', 'Yamaniha Alan', '3'),
('2012-08-04', 'ボヤデーロ・サンタナ', '青帯 階級別', '1', 'MALE_BLUE_ADULTO_PESADISSIMO', 'Ota Giedre', '1'),
('2012-08-04', 'ボヤデーロ・サンタナ', '青帯 無差別級', '2', 'MALE_BLUE_ADULTO_ABSOLUTO', 'Ota Giedre', '1'),
('2013-02-03', 'ボヤデーロ・サンタナ', '青帯 ペサディシモ級（第1部）', '1', 'MALE_AZUL_ADULTO_PESADISSIMO', 'Ota Giedre', '1'),
('2013-02-03', 'ボヤデーロ・サンタナ', '青帯 無差別級', '1', 'MALE_BLUE_HEAVY_OPEN', 'Ota Giedre', '1'),
('2013-11-17', 'アンソニー', 'アダルト白帯 プルーマ級', '3', 'BRANCA_ADULTO_PLUMA', 'Contestabile Anthony', '3'),
('2013-11-17', '平野勤也', 'シニア1白帯 プルーマ級', '3', 'BRANCA_SENIOR I_PLUMA', 'Hirano Kinya', '3'),

('2008-05-05','クロン・グレイシー','茶帯 メジオ級','1','BROWN / ADULTO / MEDIO','Kron Gracie','1'),
('2008-05-05','マックス・フェルナンデス','茶帯 メジオ','3','BROWN / ADULTO / MEDIO','Max Fernandes','3'),
('2010','松村威','アダルト茶帯 階級別','1','MASTER / BROWN / MEIO-PESADO','Takeshi Matsumura','1'),
('2010','松村威','アダルト茶帯 無差別級','1','MASTER / BROWN / ABSLUTO','Takeshi Matsumura','1'),
('2012-08-04','タイアニ・サカモト','女子白帯 階級別','1','FEMALE_WHITE_ADULTO_PENA','Dias Taiane','1'),
('2012-08-04','タイアニ・サカモト','女子白帯 無差別級','1','FEMALE_WHITE_ADULTO_ABSOLUTO','Dias Taiane','1'),
('2012-08-04','ルーカス・タカノ','青帯 無差別級','1','MALE_BLUE_ADULTO_ABSOLUTO','Takano Lucas','2'),
('2013-11-17','イ・ヒテ','アダルト黒帯 ペナ','3','PRETA_ADULTO_PENA','Lee Hee Tae','3'),
('2016-07-10','金城ノア','キッズ 階級別','2','MALE GREY PRE-MIRIM PENA','Kanashiro Noah','2'),
('2016-07-10','金城ノア','キッズ 無差別級','1','MALE PRE-MIRIM LIGHT OPEN','Kanashiro Noah','1'),
('2016-07-10','タイ・ルオトロ','インファンティウ2オレンジ帯 ペサード級','1','MALE GREEN INFANTIL2 PESADO','Ruotolo Tye','1'),
('2016-07-10','ケイド・ルオトロ','インファントジュベニウ緑帯 ペナ級','1','MALE GREEN INFANTO-JUVENIL PLUMA','Ruotolo Kade','1'),
]
DROP=[
('2011-10-23','ヒロ・ヤマニハ','アダルト紫帯オープンクラス','3'),
('2013-02-03','永尾文博','紫帯 ライトオープン級','3'),   # 公式結果ではこの区分の3位が別の2人（公式を優先）
('2013-11-17','イ・ヒテ','アダルト黒帯 アブソルート','3'),
('2016-07-10','高橋昌史','アダルト茶帯 ミドル','3'),
('2016-07-10','ヒビキモトヒロアキ','アダルト紫帯 フェザー','3'),
]
K=pykakasi.kakasi()
from jjfj_articles import parse
import os
A={}; TM=set()
for ps in (0,1):   # 2回目は、1回目に集めた所属の名前で、区切りの無い行を分ける
    for o in [x for x in sys.argv[1:] if not x.startswith('--')]:
        for i,l in enumerate(open(f'{o}/index.tsv')):
            c=l.split('\t'); n=re.search(r'/article/(\d+)',c[1]); f=f'{o}/{i}.bin'
            if not n or not os.path.exists(f) or not c[2].startswith('200'): continue
            d,t,r,bad=parse(open(f,'rb').read(),TM); TM|={x[4].upper() for x in r if x[4] and len(x[4])>2}
            A[n[1]]=dict(rows=[list(x) for x in r])
for a in A.values():
    for r in a['rows']:   # 公式の記事の書き間違い
        r[3]=r[3].replace('VINICIUS GUSHIKEN ON GUERRERO KAMERON','VINICIUS GUSHIKEN')
        if r[3]=='VITOR DE SOUZAGRACIE BARRA AICHI)': r[3],r[4]='VITOR DE SOUZA','GRACIE BARRA AICHI'
import io
P='data/podium.tsv'
COL=open(P,encoding='utf-8').readline().rstrip('\n').split('\t')
lines=open(P,encoding='utf-8',newline='').read().split('\n')
rows=list(csv.DictReader(open(P,encoding='utf-8',newline=''),delimiter='\t'))
ex=collections.defaultdict(list)
for i,r in enumerate(rows):
    if r['promotion']=='jjfj': ex[(r['date'],r['event_name_ja'])].append(i)
def nrm(t):
    t=unicodedata.normalize('NFKD',t.lower()); t=re.sub(r'[^a-z ]','',t)
    for a,b in (('shi','si'),('chi','ti'),('tsu','tu'),('cchi','tti'),('ou','o'),('oo','o'),('oh','o'),('uu','u'),('ji','zi'),('fu','hu'),('l','r'),('v','b'),('ph','h'),('th','t'),('c','k'),('q','k'),('sh','sy'),('j','zy')): t=t.replace(a,b)
    return t
RC={}
def rom(s):
    if s not in RC:
        s2=re.sub('[・=＝]',' ',s); RC[s]=nrm(' '.join(x['hepburn'] for x in K.convert(s2)) if re.search('[ぁ-ヿ一-龥]',s) else s2)
    return RC[s]
import functools
def sim(a,b): return sim0(rom(a),rom(b))
@functools.lru_cache(None)
def sim0(a,b):
    a,b=a,b; x=a.replace(' ',''); 
    T=b.split(); best=difflib.SequenceMatcher(None,x,''.join(T)).ratio()
    if len(T)>1: best=max(best,difflib.SequenceMatcher(None,x,''.join(T[1:]+T[:1])).ratio(),difflib.SequenceMatcher(None,x,''.join(T[-1:]+T[:-1])).ratio())
    ta=a.split()
    if len(ta)>1 and T:   # 片方の名前だけ一致
        best=max(best,max(difflib.SequenceMatcher(None,u,v).ratio() for u in ta for v in T if min(len(u),len(v))>2) -0.15 if any(min(len(u),len(v))>2 for u in ta for v in T) else 0)
    # 漢字は読みが外れやすいので、名字だけの一致も見る
    for v in T:
        if len(v)>3 and x.startswith(v): best=max(best,0.8)
    return best
@functools.lru_cache(None)
def full0(a,b):   # 名字と名前の両方がどれだけ合うか（同じ名字の2人を取り違えないため）
    ta,tb=a.replace(' ',''),b.split()
    if not tb: return 0
    return max(difflib.SequenceMatcher(None,ta,''.join(p)).ratio() for p in (tb,tb[::-1],tb[1:]+tb[:1]))
def cap(n): return ' '.join(w if len(w)<2 else '-'.join(p[:1].upper()+p[1:].lower() for p in w.split('-')) for w in n.split()) if n.upper()==n or n.lower()==n else n
BELT='[黒茶紫青緑白黄灰]|オレンジ'
def attrs(d):
    return (('女子' in d), ''.join(sorted(set(re.findall(BELT,d)))), (re.search('アダルト|マスター|シニア|ジュブナイル|ミリン|インファ|キッズ',d) or [''])[0])
def wt(d):
    return re.split(r'帯\s*',div_ja(d))[-1].strip()
new=[]; upd=0; log=open('/tmp/jjfj_merge.log','w'); stat=[]
G=collections.defaultdict(list)
for k,a in A.items():
    if int(k) in EV:
        for r in a['rows']: G[EV[int(k)]].append((int(k),*r))
for E,O in sorted(G.items()):
    seen=set(); off=[]
    for k,raw,dv,pl,nm,tm in O:
        dv=dv
        nm=cap(nm); tm=tm or ''
        if k==2068 and pl=='4': pl='3'   # ワールドプロ予選2012 は準決勝で負けた2人を3位・4位と書いている（ほかの出典は2人とも3位）
        if pl not in ('1','2','3'): continue
        key=(div_ja(dv),pl,nm.lower())
        if key in seen: continue
        seen.add(key); off.append(dict(k=k,raw=raw,d=dv,c=div_ja(dv),p=pl,n=nm,t=tm,m=None))
    c=collections.Counter((o['c'],o['p']) for o in off if o['p'] in '12')
    col=[x for x,n in c.items() if n>1]
    if col: print('  重なる区分',E[1],[(x,[o['raw'] for o in off if (o['c'],o['p'])==x]) for x in col][:8],file=log)
    xs=[i for i in ex.get((E[0],E[1]),[])]
    left=[]
    cand=[]
    for i in xs:
        r=rows[i]; c=div_ja(r['division']); who=r['name_ja'] or r['name_en']
        for oi,o in enumerate(off):
            _a1,_a2=attrs(c),attrs(o['c'])
            if _a1[0]!=_a2[0] and 'キッズ' not in r['division'] or _a1[1] and _a2[1] and not set(_a1[1])&set(_a2[1]): continue
            s=max(sim(who,o['n']), sim(r['name_en'],o['n']) if r['name_en'] else 0)
            a1,a2=attrs(c),attrs(o['c'])
            pts=s + (0.5 if c==o['c'] else 0.25 if wt(r['division'])==wt(o['d']) and a1[:2]==a2[:2] else 0.1 if a1[:2]==a2[:2] else -0.5) + (0.3 if o['p']==r['place'] else -0.2)
            pts+=0.3*full0(rom(who),rom(o['n']))
            cand.append((pts,s,i,oi,c==o['c'],o['p']==r['place']))
    cand.sort(reverse=True); ui=set(); uo=set()
    for pts,s,i,oi,same,sp in cand:
        if i in ui or oi in uo: continue
        uniq=same and sp and sum(1 for o in off if o['c']==off[oi]['c'] and o['p']==off[oi]['p'])==1
        o=off[oi]; r=rows[i]; g='階級別' in r['division'] or '無差別級' in r['division'] and '帯' not in r['division']
        A1,A2=attrs(div_ja(r['division'])),attrs(o['c'])
        kid=lambda a: a in ('ミリン','インファ','ジュブナイル','キッズ')
        bad=(A1[0]!=A2[0] and 'キッズ' not in r['division']) or (A1[1] and A2[1] and not set(A1[1])&set(A2[1])) or (A1[2] and A2[2] and A1[2]!='キッズ' and A1[2]!=A2[2] and (kid(A1[2]) or kid(A2[2]) or s<.88)) or (kid(A2[2]) and not A1[2] and A1[1] in('黒','茶','紫','青'))  or ('キッズ' in r['division'] and not kid(A2[2]))
        ok = same and sp and (s>=0.55 or uniq and s>=0.45) or not bad and (s>=0.8 and sp and g or s>=0.88 and (sp or same) or s>=0.8 and sp and wt(r['division'])==wt(o['d']))
        if not ok: continue
        ui.add(i); uo.add(oi); off[oi]['m']=i
        if not (same and sp) or s<0.7: print('  対応',E[1],E[0],rows[i]['division'],rows[i]['place'],rows[i]['name_ja'] or rows[i]['name_en'],rows[i]['team'],'<=>',off[oi]['raw'],off[oi]['p'],off[oi]['n'],off[oi]['t'],round(s,2),file=log)
    cov={attrs(o['c'])[:2] for o in off}
    nl=0
    for i in xs:
        if i not in ui:
            cc=attrs(div_ja(rows[i]['division']))[:2] in cov
            nl+=cc
            print('  残り' if cc else '  範囲外',E[1],i,rows[i]['division'],rows[i]['place'],rows[i]['name_ja'] or rows[i]['name_en'],rows[i]['team'],rows[i]['source_url'],'| 同じ区分:',[(o['p'],o['n']) for o in off if o['c']==div_ja(rows[i]['division'])],file=log)
    stat.append((E[0],E[1],len(off),len(xs),len(ui),nl,len(xs)-len(ui)-nl))
    G[E]=off
for s in stat: print(*s)
print('公式',sum(s[2] for s in stat),'一致',sum(s[4] for s in stat),'残り',sum(s[5] for s in stat),'範囲外',sum(s[6] for s in stat))

# ---- 書き込み（--write）
import os
if '--write' in sys.argv:
    byname=lambda i:(rows[i]['date'],rows[i]['name_ja'] or rows[i]['name_en'],rows[i]['division'],rows[i]['place'])
    tn=lambda t: re.sub(r'[^a-z]','',re.sub(r'(?i)jiu[- ]?jitsu|academy|brazilian|japan|bjj|team','',t).lower())
    nkey=lambda n: ' '.join(sorted(nrm(n).split()))
    drop=set()
    used={o['m'] for O in G.values() for o in O if o['m'] is not None}
    idx={byname(i):i for L in ex.values() for i in L}
    for f in FORCE:
        i=idx.get(f[:4]); 
        hit=[o for E,O in G.items() if E[0]==f[0] for o in O if o['raw']==f[4] and o['n'].lower()==f[5].lower() and o['p']==f[6]]
        if i is None or len(hit)!=1: print('FORCE 当たらない',f,i,len(hit)); continue
        for O in G.values():
            for o in O:
                if o['m']==i: o['m']=None
        if hit[0]['m'] is not None: print('FORCE 入れかえ',f[1],rows[hit[0]['m']]['name_ja'])
        for o in hit: o['m']=i
    for d in DROP:
        i=idx.get(d)
        if i is None: print('DROP 当たらない',d)
        else: drop.add(i)
    # 同じローマ字・同じ所属の日本語の名前（JJFJ の大会の中だけ）
    J=collections.defaultdict(collections.Counter)
    for E,O in G.items():
        for o in O:
            if o['m'] is not None:
                r=rows[o['m']]
                if r['name_ja'] and re.search('[ぁ-ヿ一-龥]',r['name_ja']) : J[(nkey(o['n']),tn(o['t'])[:6])][r['name_ja']]+=1
    n_new=n_up=n_ja=0; add=[]
    for E,O in sorted(G.items()):
        for o in O:
            if o['m'] is not None:
                r=rows[o['m']]
                if re.sub('級','',r['division'])!=o['d'] and (div_ja(r['division'])!=o['c']): r['division']=o['d']
                r['place']=o['p']
                if not r['name_en']: r['name_en']=o['n']
                if not r['team']: r['team']=o['t']
                if not r['venue']: r['venue']=E[2]
                n_up+=1; continue
            ja=''; en=o['n']
            if re.search('[ぁ-ヿ一-龥]',en): ja,en=en.replace(' ',''),''
            else:
                c=J.get((nkey(en),tn(o['t'])[:6]))
                if c and len(c)==1: ja=next(iter(c)); n_ja+=1
            add.append(dict(promotion='jjfj',date=E[0],event_name_ja=E[1],division=o['d'],place=o['p'],name_ja=ja,name_en=en,team=o['t'],source_url='http://jjfj.org/article/%d'%o['k'],venue=E[2],entrants=''))
    amb={k:dict(v) for k,v in J.items() if len(v)>1}; print('名前が2つ',amb)
    out=lines[:]
    # 行はそのまま残し、変えた行だけ書き直す（引用符の入った行が無いことを確かめる）
    body=[l for l in lines[1:] if l!='']; assert len(body)==len(rows),(len(body),len(rows))
    ch=0
    for L in ex.values():
        for i in L:
            nl='\t'.join(rows[i][c] or '' for c in COL)
            if nl!=body[i].rstrip('\r'): body[i]=nl; ch+=1
    body=[b for i,b in enumerate(body) if i not in drop]+['\t'.join(a[c] for c in COL) for a in add]
    open(P,'w',encoding='utf-8',newline='').write(lines[0]+'\n'+'\n'.join(body)+'\n')
    print('足した',len(add),'漢字・カナがついた',n_ja,'直した行',ch,'消した',len(drop))
