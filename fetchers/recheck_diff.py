#!/usr/bin/env python3
"""再確認係（作業11〜15）用：団体の大会を古い順に、このサイトの試合と
海外の記録サイトの取り込み（data/sherdog/）・日本語版 Wikipedia の選手の戦績表（data/wiki/bouts.tsv）を
比べて、食い違いだけを出す（recheck_compare.py は全部を並べる。こちらは食い違いの一覧）。
ビルドのあと（_site/data/ がある状態）で動かす。

使い方: python3 fetchers/recheck_diff.py <団体キー> [始めの大会id] [大会の数]
出るもの（1行1件）：
  COUNT   試合の数が違う（海外の記録にあって、このサイトの試合と結ばれていない試合 ★）
  WIN     勝敗が違う
  KIND    決まりの種類（一本・KO/TKO・判定・引き分け・無効）が違う
  TECH    一本の技が違う（腕十字と膝十字 など、はっきり違うものだけ）
  RT      ラウンド・時間が違う
  WIKI*   日本語版 Wikipedia の戦績表と違う
（作業11 2026-12-25）
"""
import csv, json, sys, os, re
from collections import defaultdict

csv.field_size_limit(10**9)
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tsv(p):
    with open(os.path.join(R, p), encoding='utf-8') as f:
        return list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))


def kind(m):
    m = (m or '').strip()
    if not m:
        return ''
    l = m.lower()
    if 'no contest' in l or '無効' in m or 'ノーコンテスト' in m:
        return 'NC'
    if 'draw' in l or '引き分け' in m or 'ドロー' in m:
        return 'DRAW'
    if 'dq' in l or 'disqualif' in l or '反則' in m or '失格' in m:
        return 'DQ'
    if 'submission' in l or '一本' in m or 'タップ' in m:
        return 'SUB'
    if 'decision' in l or '判定' in m:
        return 'DEC'
    if 'ko' in l or 'stoppage' in l or 'ストップ' in m or 'ＫＯ' in m:
        return 'KO'
    for w in ('十字', '絞め', 'チョーク', 'ロック', 'ホールド', '固め', 'スリーパー', 'ギロチン', '三角', 'アキレス', 'キムラ'):
        if w in m:
            return 'SUB'
    return '?'


TECHS = [
    ('TRIARM', ['triangle armbar', 'triangle arm', '腕ひしぎ三角', '三角絞めからの腕ひしぎ', '三角腕']),
    ('ARMBAR', ['armbar', 'arm bar', '腕ひしぎ十字', '腕十字', '腕挫十字', '十字固め', '裏十字']),
    ('KNEEBAR', ['kneebar', 'knee bar', '膝十字']),
    ('HEEL', ['heel hook', 'ヒールホールド', 'ヒールフック']),
    ('ANKLE', ['ankle lock', 'achilles', 'toe hold', 'toehold', 'トーホールド', 'アキレス腱', 'アンクルホールド', 'アンクルロック']),
    ('RNC', ['rear-naked', 'rear naked', 'チョークスリーパー', 'リアネイキッド', '裸絞め', 'rnc']),
    ('TRIANGLE', ['triangle', '三角絞め', '三角締め', '三角']),
    ('GUILLOTINE', ['guillotine', 'ギロチン', 'フロントスリーパー', 'フロントチョーク', 'front choke']),
    ('KIMURA', ['kimura', 'キムラ', 'vクロス', 'ｖクロス', '腕がらみ', 'チキンウィング']),
]


def tech(m):
    l = (m or '').lower()
    out = set()
    for k, ws in TECHS:
        for w in ws:
            if w in l:
                out.add(k)
                break
    if 'ARMBAR' in out and 'KNEEBAR' in out and '膝十字' in l and '腕' not in l:
        out.discard('ARMBAR')
    if 'TRIARM' in out:
        out = {'TRIARM', 'TRIANGLE', 'ARMBAR'}
    return out


def norm_time(t):
    t = (t or '').strip()
    m = re.match(r'^(\d+):(\d\d)$', t)
    if not m:
        return ''
    return f'{int(m.group(1))}:{m.group(2)}'


def wiki_rt(s):
    m = re.search(r'(\d+)R\s*(\d+:\d\d)?', s or '')
    if not m:
        return '', ''
    return m.group(1), norm_time(m.group(2) or '')


def main():
    promo = sys.argv[1]
    start = sys.argv[2] if len(sys.argv) > 2 else None
    num = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    ev = json.load(open(os.path.join(R, '_site/data/events.json')))
    bouts = json.load(open(os.path.join(R, '_site/data/bouts.json')))
    evs = sorted([e for e in ev if e[2] == promo], key=lambda e: (e[1], e[0]))
    if start:
        evs = evs[[e[0] for e in evs].index(start):]
    evs = evs[:num]
    ids = {e[0] for e in evs}
    bmap = defaultdict(list)
    for r in tsv('data/sherdog/bout_map.tsv'):
        if r['event_id'] in ids:
            bmap[r['event_id']].append(r)
    want = {r['sd_event'] for rs in bmap.values() for r in rs}
    sdf = {}
    sdl = defaultdict(list)
    for r in tsv('data/sherdog/fights.tsv'):
        if r['event_url'] in want:
            sdf[(r['event_url'], r['f1_url'], r['f2_url'])] = r
            sdl[r['event_url']].append(r)
    dates = {e[1] for e in evs}
    wk = defaultdict(list)
    for r in tsv('data/wiki/bouts.tsv'):
        if r['date'] in dates:
            wk[(r['fighter_id'], r['date'])].append(r)
    keep = set()
    for r in tsv('data/sherdog_keep.tsv'):
        keep.add((r.get('event_id') or list(r.values())[0], str(list(r.values())[1])))
    for e in evs:
        eid = e[0]
        bl = bouts.get(eid, [])
        out = []
        bym = defaultdict(list)
        for b in bl:
            bym[str(b[0])].append(b)
        used = set()
        sdevs = set()
        for r in bmap.get(eid, []):
            sdevs.add(r['sd_event'])
            f = sdf.get((r['sd_event'], r['f1_url'], r['f2_url'])) or sdf.get((r['sd_event'], r['f2_url'], r['f1_url']))
            if not f:
                continue
            used.add((r['sd_event'], f['f1_url'], f['f2_url']))
            cands = bym.get(r['match_no'], [])
            if not cands:
                continue
            def _sc(b):
                return (kind(b[6]) == kind(f['method'])) * 2 + (str(b[7] or '') == (f['round'] or '').strip()) + (norm_time(b[8]) == norm_time(f['time']))
            b = max(cands, key=_sc)
            flip = (r['flip'] == '1')
            if (r['f1_url'], r['f2_url']) != (f['f1_url'], f['f2_url']):
                flip = not flip
            sw = f['winner']
            sres = {'1': (2 if flip else 1), '2': (1 if flip else 2)}.get(sw, 'd' if sw == 'draw' else ('nc' if sw in ('nc', 'NC', 'n') else sw))
            lab = f"#{b[0]} {b[2]} vs {b[4]}" + (' [keep]' if (eid, str(b[0])) in keep else '')
            if str(b[5]).lower() not in (str(sres).lower(), 'n' if str(sres) == 'nc' else '#') and b[5] not in ('', None):
                out.append(f"  WIN  {lab}: site={b[5]} 海外={sres} ({f['f1_name']} {sw} {f['f2_name']} {f['method']})")
            ks, kf = kind(b[6]), kind(f['method'])
            if ks and kf and ks != kf and '?' not in (ks, kf):
                out.append(f"  KIND {lab}: site={b[6]} | 海外={f['method']}")
            ts, tf = tech(b[6]), tech(f['method'])
            if ts and tf and not (ts & tf):
                out.append(f"  TECH {lab}: site={b[6]} | 海外={f['method']}")
            rs, tsx = str(b[7] or ''), norm_time(b[8])
            rf, tfx = (f['round'] or '').strip(), norm_time(f['time'])
            if rs and rf and rs != rf:
                out.append(f"  RT   {lab}: site={rs}R {b[8]} | 海外={rf}R {f['time']}")
            elif tsx and tfx and tsx != tfx:
                out.append(f"  RT   {lab}: site={rs}R {b[8]} | 海外={rf}R {f['time']}")
        for se in sdevs:
            for f in sdl.get(se, []):
                if (se, f['f1_url'], f['f2_url']) not in used:
                    out.append(f"  COUNT ★海外だけ {se} #{f['match_no']} {f['f1_name']} {f['winner']} {f['f2_name']} | {f['method']} | {f['round']}R {f['time']}")
        for b in bl:
            if (eid, str(b[0])) in keep:
                continue
            for fid, opp, me in ((b[1], b[4], 1), (b[3], b[2], 2)):
                for w in wk.get((fid, e[1]), []):
                    if w['opponent'].replace(' ', '').replace('　', '')[:2] != opp.replace(' ', '').replace('　', '')[:2]:
                        continue
                    wres = {'win': me, 'loss': 3 - me, 'draw': 'd'}.get(w['result'], w['result'])
                    if str(wres) != str(b[5]) and w['result'] in ('win', 'loss', 'draw'):
                        out.append(f"  WIKIWIN #{b[0]} {b[2]} vs {b[4]}: site={b[5]} wiki[{fid}]={w['result']} {w['method']}")
                    ks, kw = kind(b[6]), kind(w['method'])
                    ts, tw = tech(b[6]), tech(w['method'])
                    if ts and tw and not (ts & tw):
                        out.append(f"  WIKITECH #{b[0]} {b[2]} vs {b[4]}: site={b[6]} | wiki={w['method']}")
                    wr, wt = wiki_rt(w['method'])
                    if wr and b[7] and str(b[7]) != wr:
                        out.append(f"  WIKIRT #{b[0]} {b[2]} vs {b[4]}: site={b[7]}R {b[8]} | wiki={w['method']}")
                    elif wt and norm_time(b[8]) and norm_time(b[8]) != wt:
                        out.append(f"  WIKIRT #{b[0]} {b[2]} vs {b[4]}: site={b[7]}R {b[8]} | wiki={w['method']}")
        nsd = sum(len(sdl.get(se, [])) for se in sdevs)
        print(f"{eid} {e[1]} {e[3]} | {e[4]} | site={len(bl)} 海外={nsd if sdevs else '-'}")
        for o in out:
            print(o)


if __name__ == '__main__':
    main()
