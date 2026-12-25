#!/usr/bin/env python3
"""再確認係（作業11〜15）用：1つの大会について、このサイトの試合と、
海外の記録サイトの取り込み（data/sherdog/）・日本語版 Wikipedia の選手の戦績表（data/wiki/bouts.tsv）を並べて、
食い違い・抜けを出す。ビルドのあと（_site/data/ がある状態）で動かす。

使い方: python3 fetchers/recheck_compare.py <団体キー> [始めの大会id] [大会の数]
  例: python3 fetchers/recheck_compare.py pride e01109 5
（作業15 2026-12-25）
"""
import csv, json, sys, os, re
from collections import defaultdict

csv.field_size_limit(10**9)
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tsv(p):
    with open(os.path.join(R, p), encoding='utf-8') as f:
        return list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))


def main():
    promo = sys.argv[1]
    start = sys.argv[2] if len(sys.argv) > 2 else None
    num = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    ev = json.load(open(os.path.join(R, '_site/data/events.json')))
    bouts = json.load(open(os.path.join(R, '_site/data/bouts.json')))
    evs = sorted([e for e in ev if e[2] == promo], key=lambda e: (e[1], e[0]))
    if start:
        i = [e[0] for e in evs].index(start)
        evs = evs[i:]
    evs = evs[:num]
    ids = {e[0] for e in evs}
    bmap = defaultdict(list)
    for r in tsv('data/sherdog/bout_map.tsv'):
        if r['event_id'] in ids:
            bmap[r['event_id']].append(r)
    sdev = {e: {r['sd_event'] for r in rs} for e, rs in bmap.items()}
    want = set().union(*sdev.values()) if sdev else set()
    sdf = defaultdict(list)
    for r in tsv('data/sherdog/fights.tsv'):
        if r['event_url'] in want:
            sdf[r['event_url']].append(r)
    dates = {e[1] for e in evs}
    wk = defaultdict(list)
    for r in tsv('data/wiki/bouts.tsv'):
        if r['date'] in dates:
            wk[(r['fighter_id'], r['date'])].append(r)
    wc = defaultdict(list)
    for r in tsv('_site/data/wiki_check.tsv'):
        if r['event_id'] in ids:
            wc[r['event_id']].append(r)
    for e in evs:
        eid = e[0]
        print('=' * 70)
        print(eid, e[1], e[3], '|', e[4], '|', ' '.join(e[5]))
        bl = bouts.get(eid, [])
        mapped = {}
        for r in bmap.get(eid, []):
            mapped[r['match_no']] = r
        for b in bl:
            mn = str(b[0])
            res = {1: '○', 2: '●', 'd': '△', 'n': 'NC'}.get(b[5], str(b[5]))
            print(f"  #{mn} {b[2]}({b[1]}) {res} {b[4]}({b[3]}) | {b[6]} | {b[7]}R {b[8]} | {b[9]} | rule={b[11] if len(b)>11 else ''} gym={b[16] if len(b)>16 else ''}/{b[17] if len(b)>17 else ''}")
            for fid, opp in ((b[1], b[4]), (b[3], b[2])):
                for w in wk.get((fid, e[1]), []):
                    print(f"      wiki[{fid}] {w['result']} vs {w['opponent']} | {w['method']}")
        used = {(r['f1_url'], r['f2_url']) for r in bmap.get(eid, [])}
        used |= {(b, a) for a, b in used}
        for se in sdev.get(eid, []):
            print('  海外:', se)
            for f in sdf.get(se, []):
                tag = '  ' if (f['f1_url'], f['f2_url']) in used else '★未対応'
                print(f"   {tag} {f['match_no']} {f['f1_name']} {f['winner']} {f['f2_name']} | {f['method']} | {f['round']}R {f['time']}")
        for r in wc.get(eid, []):
            print('  wiki_check:', r)


if __name__ == '__main__':
    main()
