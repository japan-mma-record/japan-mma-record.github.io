#!/usr/bin/env python3
"""再確認係（作業12）用：団体の大会を古い順に並べ、このサイトの試合と海外の記録サイト（data/sherdog/）・日本語版 Wikipedia の戦績表（data/wiki/bouts.tsv）の
食い違い（勝敗・R・時間）・海外に無い試合・海外にあってこのサイトに無い試合（★）だけを出す。ビルドのあとに動かす。
使い方: python3 fetchers/recheck_diff.py <団体キー> <始めの番号（古い順で0から）> <大会の数>
注意：bout_map の試合番号で当てるので、同じ大会に同じ試合番号が2つある大会（昼・夜をまとめた大会）は食い違いが出たように見える。（作業12 2026-12-25）
"""
import csv, json, sys, os, re
from collections import defaultdict
csv.field_size_limit(10**9)
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def tsv(p):
    with open(os.path.join(R,p),encoding='utf-8') as f: return list(csv.DictReader(f,delimiter='\t',quoting=csv.QUOTE_NONE))
promo=sys.argv[1]; a=int(sys.argv[2]); n=int(sys.argv[3])
ev=json.load(open(R+'/_site/data/events.json')); bouts=json.load(open(R+'/_site/data/bouts.json'))
evs=sorted([e for e in ev if e[2]==promo],key=lambda e:(e[1],e[0]))[a:a+n]
ids={e[0] for e in evs}
bmap=defaultdict(dict)
for r in tsv('data/sherdog/bout_map.tsv'):
    if r['event_id'] in ids: bmap[r['event_id']][r['match_no']]=r
want={r['sd_event'] for d in bmap.values() for r in d.values()}
sdf=defaultdict(list)
for r in tsv('data/sherdog/fights.tsv'):
    if r['event_url'] in want: sdf[r['event_url']].append(r)
# also sherdog events by date for unmapped events
sdev=tsv('data/sherdog/events.tsv')
dates={e[1] for e in evs}
wk=defaultdict(list)
for r in tsv('data/wiki/bouts.tsv'):
    if r['date'] in dates: wk[(r['fighter_id'],r['date'])].append(r)
def tnorm(t): 
    t=(t or '').strip()
    m=re.match(r'^0?(\d+):(\d\d)',t); return f"{int(m.group(1))}:{m.group(2)}" if m else t
for i,e in enumerate(evs):
    eid=e[0]; bl=bouts.get(eid,[]); out=[]
    sds={r['sd_event'] for r in bmap[eid].values()}
    fl={}
    for se in sds:
        for f in sdf[se]: fl[(se,f['f1_url'],f['f2_url'])]=f
    used=set()
    for b in bl:
        mn=str(b[0]); m=bmap[eid].get(mn)
        rule=b[11] if len(b)>11 else ''
        if m:
            f=fl.get((m['sd_event'],m['f1_url'],m['f2_url'])) or fl.get((m['sd_event'],m['f2_url'],m['f1_url']))
            used.add((m['f1_url'],m['f2_url']));used.add((m['f2_url'],m['f1_url']))
            if f:
                flip = (m['flip']=='1')
                w=f['winner']; 
                sw={'1':2 if flip else 1,'2':1 if flip else 2}.get(w,w)
                if str(sw)!=str(b[5]) and not (w=='draw' and b[5]=='d') : out.append(f"  勝敗 #{mn} {b[2]} vs {b[4]} site={b[5]} 海外={w}{'(flip)' if flip else ''} {f['method']}")
                if str(f['round'])!=str(b[7]) or tnorm(f['time'])!=tnorm(b[8]): out.append(f"  R時間 #{mn} {b[2]} vs {b[4]} site={b[7]}R {b[8]} 海外={f['round']}R {f['time']}")
        else:
            out.append(f"  海外なし #{mn} {b[2]} vs {b[4]} {b[5]} {b[6]} {b[7]}R {b[8]} rule={rule}")
        for fid,opp in ((b[1],b[4]),(b[3],b[2])):
            for w in wk.get((fid,e[1]),[]):
                me = 1 if fid==b[1] else 2
                exp={'win':me,'loss':3-me,'draw':'d'}.get(w['result'])
                if exp is not None and str(exp)!=str(b[5]) and w['opponent'][:2]==opp[:2]:
                    out.append(f"  wiki勝敗 #{mn} [{fid}] {w['result']} vs {w['opponent']} site={b[5]} | {w['method']}")
                mt=re.match(r'(\d+R\s*)?(\d+:\d\d)',w['method'])
                if mt and w['opponent'][:2]==opp[:2] and tnorm(mt.group(2))!=tnorm(b[8]):
                    out.append(f"  wiki時間 #{mn} {b[2]} vs {b[4]} site={b[7]}R {b[8]} wiki={w['method']}")
    for se in sds:
        for f in sdf[se]:
            if (f['f1_url'],f['f2_url']) not in used:
                out.append(f"  ★サイトに無い? {se} #{f['match_no']} {f['f1_name']} {f['winner']} {f['f2_name']} | {f['method']} | {f['round']}R {f['time']}")
    nsd=sum(len(sdf[se]) for se in sds)
    print(f"[{a+i}] {eid} {e[1]} {e[3]} | {e[4]} | 試合{len(bl)} 海外{nsd} {' '.join(sds) if sds else '海外の大会なし'}")
    for o in out: print(o)
