"""IBJJF の昔（1996〜2011年ごろ）の公式の結果ページ（https://ibjjf.com/events/results/<年>-<大会名>。番号の無い古い住所）を全部読み、
日本の選手かもしれない入賞（1〜3位）を data/auto/ibjjf_gs/old_candidates.tsv に書き出す（作業D 2026-12-16 18回目）。
結果は変わらないので、1回動かせばよい（ibjjf_gs.yml を old=1 で手動で動かす）。サイトには出さない。見て確かめたものを data/podium.tsv に手で入れる。
why の列：team＝所属が日本のジム、jp＝日本の大会の入賞者と同じ名前、romaji＝日本語のローマ字の名前（海外のジムの所属）。have＝1 はもう data/podium.tsv にある。
"""
import csv
import os
import re
import sys
import time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import ibjjf_gs as G  # noqa: E402

OUT = os.path.join(G.OUT, 'old_candidates.tsv')
COLS = ['slug', 'year', 'division', 'place', 'name_en', 'team', 'why', 'have']


def old_events(page):
    """結果の一覧から、番号の無い古い住所の大会の (住所の最後, 年)。"""
    out = []
    for a in re.findall(r'<a[^>]*class="event-year-result"[^>]*>', page):
        u = re.search(r'href="(?:https://ibjjf\.com)?/events/results/([^"/?#]+)"', a)
        y = re.search(r'data-y="(\d{4})"', a)
        if u and y and (u.group(1), y.group(1)) not in out:
            out.append((u.group(1), y.group(1)))
    return out


def rows(slug, year, page, teams, jpnames, have):
    out = []
    for div, pl, nm, tm in G.parse(page):
        k = G.name_key(nm)
        if set(k.split()) & G.KOREAN and not G.team_tier(tm, teams):
            continue
        why = 'team' if G.team_tier(tm, teams) else 'jp' if k in jpnames else 'romaji' if G.romaji_name(nm) else ''
        if why:
            out.append({'slug': slug, 'year': year, 'division': div, 'place': pl, 'name_en': nm, 'team': tm, 'why': why,
                        'have': '1' if (slug, div.lower(), pl, k) in have else ''})
    return out


def main():
    from common import fetch
    teams = G.load_teams()
    _, _, jpnames, _ = G.known(teams)
    have = set()
    for r in G.read_tsv(os.path.join(G.DATA, 'podium.tsv')):
        m = re.search(r'ibjjf\.com/events/results/([^\s/?#]+)', r.get('source_url') or '')
        if m:
            have.add((m.group(1), G.norm(r['division']).lower(), r['place'], G.name_key(r.get('name_en') or r.get('name_ja'))))
    lst = old_events(fetch(G.LIST))
    print(len(lst), 'old events')
    res, bad = [], 0
    for slug, year in lst:
        if re.search(r'asian', slug):   # 日本の大会（全区分が入っている）
            continue
        try:
            got = rows(slug, year, fetch(f'https://ibjjf.com/events/results/{slug}', tries=2), teams, jpnames, have)
        except Exception as e:   # noqa: BLE001
            print('skip', slug, e)
            bad += 1
            if bad > 10:
                break
            continue
        print(slug, len(got))
        res += got
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLS, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(sorted(res, key=lambda r: (r['year'], r['slug'], r['division'], r['place'])))


if __name__ == '__main__':
    main()
