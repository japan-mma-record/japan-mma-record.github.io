"""JBJJF の大会前のエントリーリスト（2016〜2021年）から、出場した選手の漢字の名前・所属・区分の表を作る（作業H 2026-12-16 10回目）。

https://www.jbjjf.com/entrylist/<年>/<大会の略号>/entry_list2.htm（略号は data/jbjjf_old_bracket/done.tsv）に、区分ごとの全員の名前と所属が残っている。
この時期の大会は、入賞していない選手が【公式結果】に載っていないので、ASJJF などにローマ字で出ている選手の漢字の名前を調べる手がかりになる。
出場の記録（欠場もありうる）なので、試合や入賞としては使わない。fetchers/en_links.py だけが読む。

使い方：
  python3 fetchers/gym_names.py dump <フォルダ> "https://www.jbjjf.com/entrylist/2018/kyu_ch12/entry_list2.htm …"   （1回に100ページまで）
  python3 fetchers/jbjjf_entries.py <フォルダ>     → data/jbjjf_entries/entrants.tsv（date, name, gym, division, slug）に足す
  python3 fetchers/jbjjf_entries.py check <フォルダ>  → data/podium.tsv の JBJJF の入賞と照らし、区分の違い（区分）・名前の書き方の違い（名前）を出す。直すかは目で決める
     （2026-12-16 に全部照らした：31,298人中 31,075人が同じ。残りはノーギの区分名の違い・計量や当日の区分の変更・1人だけの食い違いで、公式結果のまま）
"""
import collections, csv, glob, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'jbjjf_entries', 'entrants.tsv')
COL = ['date', 'name', 'gym', 'division', 'slug']


def parse(t):
    """ページの文字 → [(区分, 名前, 所属)]"""
    out, div, name = [], '', ''
    for x in (re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', l)).strip() for l in t.split('\n')):
        m = re.fullmatch(r'(.+?) ?\((\d+)名\)', x)
        if m:
            div, name = m[1], ''
        elif not x or x == '※' or re.search(r'\(Total:\d+\)$', x):
            continue
        elif div and re.fullmatch(r'\(.*\)', x):
            if name:
                out.append((div, name, x[1:-1].strip()))
            name = ''
        elif div:
            name = re.sub(r'^※\s*', '', x)
    return out


def main(d):
    date = {}
    for r in csv.DictReader(open(os.path.join(ROOT, 'data', 'jbjjf_old_bracket', 'done.tsv'), encoding='utf-8'), delimiter='\t'):
        date.setdefault('/'.join(r['file'].split('/')[:2]), r['date'][:10])
    rows = {}
    if os.path.exists(OUT):
        for r in csv.DictReader(open(OUT, encoding='utf-8'), delimiter='\t'):
            rows[r['slug'], r['name'], r['gym']] = r
    n = 0
    for p in sorted(glob.glob(os.path.join(d, '*'))):
        t = open(p, encoding='utf-8', errors='replace').read()
        m = re.search(r'entrylist/(\d{4}/[^/\s]+)/', t)
        if not m:
            continue
        s = m[1]
        for div, nm, gym in parse(t):
            k = (s, nm, gym)
            if gym and k not in rows or (k in rows and 'オープン' in rows[k]['division'] and 'オープン' not in div):
                rows[k] = {'date': date.get(s) or s[:4], 'name': nm, 'gym': gym, 'division': div, 'slug': s}
                n += 1
    with open(OUT, 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, COL, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda r: (r['date'], r['slug'], r['division'], r['name'])))
    print(f'{n}人を足した（全部で {len(rows)}人分・{len({k[0] for k in rows})}大会）')


def check(d):
    sys.path.insert(0, os.path.join(ROOT, 'fetchers'))
    from jbjjf_old_bracket import dkey, nkey
    z = lambda x: dkey(x).replace('アブソリュート級', 'オープンクラス')
    belt = lambda x: (re.match('.*?帯', z(x)) or [''])[0]
    ent, raw = collections.defaultdict(lambda: collections.defaultdict(set)), {}
    for p in glob.glob(os.path.join(d, '*')):
        t = open(p, encoding='utf-8', errors='replace').read()
        m = re.search(r'entrylist/(\d{4}/[^/\s]+)/', t)
        for div, nm, gym in parse(t) if m else ():
            ent[m[1]][nkey(nm)].add((div, gym))
            raw[m[1], nkey(nm)] = nm
    ev = collections.defaultdict(list)
    for i, r in enumerate(csv.DictReader(open(os.path.join(ROOT, 'data', 'podium.tsv'), encoding='utf-8'), delimiter='\t'), 2):
        if 'jbjjf.com' in r['source_url'] and r['date'] < '2022':
            ev[r['date'], r['event_name_ja'], r['source_url']].append((i, nkey(r['name_ja'] or r['name_en']), r))
    n = 0
    for (dt, e, _), rows in ev.items():
        c, s = max(((sum(k in ent[s] for _, k, _ in rows), s) for s in ent if s[:4] == dt[:4]), default=(0, ''))
        if c < max(3, len(rows) / 2):   # 名前がいちばん合うリストを、その大会のものとする
            continue
        here = {k for _, k, _ in rows}
        for i, k, r in rows:
            x, dv, n = ent[s].get(k), r['division'], n + 1
            if x:
                if not any(z(a) == z(dv) or ('オープン' in z(dv) and belt(a) == belt(dv)) for a, _ in x):
                    print('区分', i, dt, e, dv, r['place'], r['name_ja'] or r['name_en'], r['team'], '表：', sorted(x), sep='\t')
            else:
                same = [raw[s, m] for m, v in ent[s].items() if m not in here and any(z(a) == z(dv) and nkey(g) == nkey(r['team']) for a, g in v)]
                if same:
                    print('名前', i, dt, e, dv, r['place'], r['name_ja'] or r['name_en'], r['team'], '表：', same[:3], sep='\t')
    print(n, '人の入賞を照らした')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__)
    elif sys.argv[1] == 'check':
        check(sys.argv[2])
    else:
        main(sys.argv[1])
