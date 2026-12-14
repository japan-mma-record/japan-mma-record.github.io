"""デジタル鹿砦社通信の観戦記（fetchers/rokusaisha.py で読んだもの）を、団体ごとの data/roku_<団体>/events.tsv・bouts.tsv
（fetchers/k1group.py と同じ形）に書く（104回目）。build.py が同じ日の同じ団体の大会にまとめ、無い試合を足す。

  python3 fetchers/roku_add.py 記事のHTMLのフォルダ     … 一度だけ（data/roku_* を作り直す）
  python3 fetchers/roku_add.py --auto                 … 毎週（一覧の最初の3ページの、まだ読んでいない記事だけ足す。.github/workflows/rokusaisha.yml）

・試合の結果（勝者の行）が1つも無い記事（予告）は入れない。
・団体は大会名から決める（下の PROMO）。決まらない大会は入れず、画面に出す。
・アマチュア・ジュニアの大会（「アマチュア」「ジュニア」「EXPLOSION」の大会名）は入れない。
"""
import csv
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rokusaisha  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROMO = [
    (r'KICK ?Insist|Road to KING|^Challenger ?\d|ジャパンキック|JKA', 'japan_kickboxing_association'),
    (r'NJKF|DUEL|CHALLENGER|GODDESS|絆|KICK TO THE FUTURE|ミネルヴァ', 'njkf'),
    (r'Muay ?Thai ?Open|ムエタイオープン', 'muaythai_open'),
    (r'M-ONE|WPMF', 'wpmf_japan'), (r'NO KICK', 'no_kick_no_life'), (r'千葉キック', 'chiba_kick'),
    (r'MAGNUM|TITANS|BLADE|新日本キック', 'new_japan_kickboxing'),
    (r'SAMURAI|原点回帰|全日本キック', 'all_japan_kickboxing_association'),
    (r'冠鷲|野獣|喝采|鐵人|鉄人|交戦|必勝|NKB|日本キックボクシング連盟', 'nkb'),
]
SKIP = r'アマチュア|ジュニア|EXPLOSION|BOXING|AMATEUR|学生|オヤジ|TOYOTA'
BSKIP = r'アマ|ジュニア|キッズ|U-?1\d|エキシビ|女子高生'
DIRS = {'njkf': 'roku_njkf', 'muaythai_open': 'roku_mto', 'new_japan_kickboxing': 'roku_shinnihon',
        'all_japan_kickboxing_association': 'roku_ajka', 'nkb': 'roku_nkb', 'japan_kickboxing_association': 'roku_jka',
        'wpmf_japan': 'roku_wpmf', 'no_kick_no_life': 'roku_nknl', 'chiba_kick': 'roku_chiba'}
DRAW = {'引き分け三者三様': '引き分け（判定1-1）'}


NINTEI = [(r'ジャパンキックボクシング協会|JKA', 'japan_kickboxing_association'), (r'新日本キックボクシング協会', 'new_japan_kickboxing'),
          (r'全日本キックボクシング協会', 'all_japan_kickboxing_association'), (r'ニュージャパンキックボクシング連盟|NJKF', 'njkf'),
          (r'日本キックボクシング連盟|NKB', 'nkb')]


def promo_of(ev, page):
    # 認定の行（「認定：ジャパンキックボクシング協会（JKA）、WMO」）を先に見る。無ければ大会名
    m = re.search(r'認定[：:]([^\n]+)', page[page.find('◎'):][:600])
    if m:
        for pat, p in NINTEI:
            if re.search(pat, m.group(1)):
                return p
    for pat, p in PROMO:
        if re.search(pat, ev['name'], re.I):
            return p
    return ''


def fix_method(meth):
    m = re.match(r'引き分け(\d)-(\d)', meth)
    if m:
        return f'引き分け（判定{m.group(1)}-{m.group(2)}）'
    if meth.startswith('引き分け三者三様'):
        return '引き分け（判定1-1）'
    if meth.startswith('引き分け'):
        return '引き分け'
    return meth


ECOLS = ['sb_id', 'date', 'name', 'venue', 'url']
BCOLS = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']


def convert(pages, out, seen):
    """記事の HTML の並び → out[フォルダ] = (大会の行, 試合の行) に足す"""
    for name, s in pages:
        ev = rokusaisha.parse(s)
        if not ev or not ev['bouts'] or not any(b['winner'] for b in ev['bouts']):
            continue
        if re.search(SKIP, ev['name']):
            continue
        mu = re.search(r'<link rel="canonical" href="([^"]+)"', s) or re.search(r'rokusaisha\.com/wp/\?p=(\d+)', s)
        url = mu.group(1) if mu and mu.group(1).startswith('http') else ''
        pid = re.search(r'p=(\d+)', url)
        if not pid:
            print('住所が読めない', name, file=sys.stderr)
            continue
        pr = promo_of(ev, rokusaisha.page_text(s))
        if not pr:
            print('団体が決まらない', ev['date'], ev['name'], url, file=sys.stderr)
            continue
        if (ev['date'], ev['name']) in seen or pid.group(1) in seen:
            continue
        seen.add((ev['date'], ev['name']))
        seen.add(pid.group(1))
        evs, bts = out[DIRS[pr]]
        evs.append({'sb_id': pid.group(1), 'date': ev['date'], 'name': ev['name'], 'venue': ev['venue'].rstrip('.．'), 'url': url})
        bl = ev['bouts']
        if all(b['match_no'].isdigit() for b in bl):
            bl = sorted(bl, key=lambda b: int(b['match_no']))   # 記事はメインから書くので、試合の順にする
        else:
            bl = bl[::-1]
        for b in bl:
            if re.search(BSKIP, b['title']):
                continue
            if not all(b[k] and len(b[k]) <= 25 and not re.search(r'kg|㎏|\d+戦|出身|^\d|[（(）)]|^女子$|級$', b[k]) for k in ('fighter1', 'fighter2')):
                continue
            bts.append({'sb_id': pid.group(1), 'match_no': b['match_no'], 'label': '', 'title': re.sub(r'^第\d+試合\s*', '', b['title']),
                        'fighter1': b['fighter1'].replace('･', '・'), 'gym1': b['gym1'].replace('･', '・'), 'fighter2': b['fighter2'].replace('･', '・'), 'gym2': b['gym2'].replace('･', '・'),
                        'winner': {'1': '1', '2': '2', 'd': 'draw', 'nc': 'nc'}.get(b['winner'], ''),
                        'method': fix_method(b['method']) if b['winner'] else '', 'round': b['round'] if b['winner'] else '',
                        'time': b['time'] if b['winner'] else '', 'video': ''})


def write(out):
    for d, (evs, bts) in out.items():
        os.makedirs(os.path.join(ROOT, 'data', d), exist_ok=True)
        for name, rows, cols in (('events.tsv', evs, ECOLS), ('bouts.tsv', bts, BCOLS)):
            with open(os.path.join(ROOT, 'data', d, name), 'w', encoding='utf-8', newline='') as fp:
                w = csv.DictWriter(fp, cols, delimiter='\t', lineterminator='\n')
                w.writeheader()
                w.writerows(sorted(rows, key=lambda r: (r.get('date', ''), r['sb_id'])) if name == 'events.tsv' else rows)
        print(d, len(evs), '大会', len(bts), '試合')


def main(folder):
    """一度だけ：probe-web で取った記事の HTML のフォルダから、data/roku_* を作り直す"""
    out = {d: ([], []) for d in DIRS.values()}
    pages = [(os.path.basename(p), open(p, encoding='utf-8', errors='replace').read()) for p in sorted(glob.glob(os.path.join(folder, '*.html')))]
    convert(pages, out, set())
    write(out)


def auto(npages=3):
    """毎週（.github/workflows/rokusaisha.yml）：格闘技のカテゴリの一覧の最初の数ページから、まだ読んでいない記事を読んで data/roku_* に足す"""
    import common
    out = {d: ([], []) for d in DIRS.values()}
    seen = set()
    for d in DIRS.values():
        for nm, idx in (('events.tsv', 0), ('bouts.tsv', 1)):
            pth = os.path.join(ROOT, 'data', d, nm)
            if os.path.exists(pth):
                with open(pth, encoding='utf-8') as fp:
                    out[d][idx].extend(csv.DictReader(fp, delimiter='\t'))
        for r in out[d][0]:
            seen.add(r['sb_id'])
            seen.add((r['date'], r['name']))
    urls = []
    for i in range(1, npages + 1):
        try:
            lst = common.fetch(f'https://www.rokusaisha.com/wp/?cat=17&paged={i}')
        except Exception as e:
            print('一覧が読めない', i, e, file=sys.stderr)
            continue
        for m in re.finditer(r'<h2[^>]*>\s*<a href="(https://www\.rokusaisha\.com/wp/\?p=(\d+))"', lst):
            if m.group(2) not in seen and m.group(1) not in urls:
                urls.append(m.group(1))
    pages = []
    for u in urls:
        try:
            pages.append((u, common.fetch(u)))
        except Exception as e:
            print('記事が読めない', u, e, file=sys.stderr)
    n0 = sum(len(v[0]) for v in out.values())
    convert(pages, out, seen)
    print('新しい記事', len(urls), '新しい大会', sum(len(v[0]) for v in out.values()) - n0)
    write(out)


if __name__ == '__main__':
    if sys.argv[1:] == ['--auto']:
        auto()
    else:
        main(sys.argv[1])
