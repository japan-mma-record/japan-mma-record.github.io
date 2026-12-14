"""JBJJF の大会のトーナメント表のうち、参加2人の区分の試合（決勝の1試合だけ）を足す（作業G 2026-12-15）。

jbjjf_auto.py・手で入れた大会は、参加3人以下の区分を表の形が違うので入れていない（2026年11月30日に一部の大会だけ2人・3人の区分を足した）。
キッズの大会など（全日本キッズ柔術選手権 2022〜2026 など）で、2人の区分の試合が数百抜けていたので、【公式結果】の記事を指定して
2人の区分の試合だけを読む。勝者は表の勝ち上がりの印（1/2）と名前が合い、さらに記事の表彰台の優勝の名前と同じときだけ入れる。
「欠場」「棄権」「不戦」「失格」の付いた試合・同じ2人が2回ある区分は入れない。3人の区分（総当たり・敗者復活）は入れない。
書くもの：data/auto/jbjjf_small/events.tsv（event_id＝jb＋記事の番号, sources＝記事の住所）・bouts.tsv・gyms.tsv。
build.py は、出典に同じ記事の住所がある大会（手で入れた大会・自動の大会）に試合を足す（同じ区分・同じ2人の試合がすでにあれば足さない）。
使い方: JBJJF_SMALL_URLS="https://www.jbjjf.com/2024/08/42129/ ..." python3 fetchers/jbjjf_small.py（GitHub Actions の jbjjf_small.yml）
"""
import collections
import csv
import os
import re
import sys
import tempfile
import unicodedata

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from common import fetch   # noqa: E402
import jbjjf_bracket as jb   # noqa: E402
import jbjjf_auto as ja   # noqa: E402

OUT = os.path.join(os.path.dirname(here), 'data', 'auto', 'jbjjf_small')
COLS = {
    'events.tsv': ['event_id', 'promotion', 'date', 'name', 'venue', 'sources'],
    'bouts.tsv': ['event_id', 'match_no', 'fighter1_id', 'fighter1', 'fighter2_id', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'note', 'rule'],
    'gyms.tsv': ['event_id', 'match_no', 'name', 'gym', 'source'],
}


def read(name):
    p = os.path.join(OUT, name)
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def write(name, rows):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLS[name], delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        for r in rows:
            w.writerow({k: str(r.get(k) or '') for k in COLS[name]})


def pairs_only(bouts):
    by = collections.defaultdict(list)
    for b in bouts:
        by[b['division']].append(b)
    out = []
    for d, l in by.items():
        if l[0]['n'] != 2 or len(l) != 1:
            continue
        b = l[0]
        if b['winner'] in ('1', '2') and b['f1'] and b['f2'] and b['f1'] != b['f2'] and not re.search('欠場|棄権|不戦|失格', b['f1'] + b['f2']):
            out.append(b)
    return out


def one(url):
    h = fetch(url) or ''
    info = ja.post_info(h)
    if not info:
        return None, 'skip:記事の形が読めない'
    sheets = info['sheets'] or [s for s, _d in info['days']]
    if not sheets:
        return None, 'skip:トーナメント表なし'
    eid = 'jb' + re.search(r'/(\d+)/$', url).group(1)
    date = info['date'] or info['day1']
    rows, gy = [], []
    seen = set()
    nbad = 0
    for sid in sheets:
        pub = f'https://docs.google.com/spreadsheets/d/e/{sid}/pubhtml'
        for tname, gid in ja.tabs(fetch(pub) or ''):
            raw = fetch(f'https://docs.google.com/spreadsheets/d/e/{sid}/pub?gid={gid}&single=true&output=csv')
            if not raw:
                continue
            with tempfile.NamedTemporaryFile('w', suffix='.csv', delete=False, encoding='utf-8') as fp:
                fp.write(raw)
                path = fp.name
            try:
                bb = pairs_only(jb.parse(path))
                tm = jb.teams(path)
            except Exception as e:
                print('読めないタブ', url, tname, e)
                bb, tm = [], {}
            finally:
                os.unlink(path)
            for b in bb:
                w = b['f1'] if b['winner'] == '1' else b['f2']
                if ja.norm(info['champ'].get(ja.norm(b['division']), '')) != ja.norm(w):
                    nbad += 1
                    continue
                k = (b['division'], frozenset((b['f1'], b['f2'])))
                if k in seen:
                    continue
                seen.add(k)
                no = 30000 + len(rows) + 1
                div = b['division'] + (f"（{b['weight']}）" if b['weight'] else '')
                rows.append({'event_id': eid, 'match_no': no, 'fighter1': b['f1'], 'fighter2': b['f2'], 'winner': b['winner'],
                             'weight': div + '・柔術（JBJJFルール）', 'rule': '柔術', 'note': '参加2人の区分'})
                for kk in ('f1', 'f2'):
                    g = tm.get((b['division'], b[kk]))
                    if g:
                        gy.append({'event_id': eid, 'match_no': no, 'name': b[kk], 'gym': g, 'source': f'{pub}?gid={gid}&single=true'})
    ev = {'event_id': eid, 'promotion': 'jbjjf', 'date': date, 'name': info['name'], 'venue': info['venue'], 'sources': url}
    return (ev, rows, gy), f'ok:{len(rows)}（優勝が記事と合わない・記事に無い区分 {nbad}）'


def main():
    urls = (os.environ.get('JBJJF_SMALL_URLS') or ' '.join(sys.argv[1:])).split()
    evs = {r['event_id']: r for r in read('events.tsv')}
    bouts, gyms = read('bouts.tsv'), read('gyms.tsv')
    for url in urls:
        try:
            res, st = one(url)
        except Exception as e:
            print('失敗', url, e)
            continue
        print(url, st, flush=True)
        if not res:
            continue
        ev, rows, gy = res
        evs[ev['event_id']] = ev
        bouts = [r for r in bouts if r['event_id'] != ev['event_id']] + rows
        gyms = [r for r in gyms if r['event_id'] != ev['event_id']] + gy
    write('events.tsv', sorted(evs.values(), key=lambda r: (r['date'], r['event_id'])))
    write('bouts.tsv', bouts)
    write('gyms.tsv', gyms)


if __name__ == '__main__':
    main()
