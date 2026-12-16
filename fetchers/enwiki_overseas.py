"""英語版 Wikipedia の日本のキックボクシング・ムエタイの選手の記事の戦績表から、日本の外での試合を集める（2026-12-16・作業A 124回目）。

GitHub Actions（.github/workflows/enwiki_overseas.yml、毎月2日）で動かす。
data/enwiki_kick/overseas.tsv（page, ja_title, date, result, opponent, opponent_ja, event, location, method, round, time）に書く。
ja_title・opponent_ja は、その選手の日本語版の記事の名前（言語間リンク。無ければ空）。
build.py の add_overseas_kick が、日本語版の戦績表（data/sb_wiki/rows.tsv）と合わせて団体 overseas_kick の大会にする。
英語版の戦績表には会場（Location）の欄があるので、海外の試合かどうかがはっきり分かる。
"""
import csv
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from enwiki_kick import MON, api, walk   # noqa: E402
import common   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'enwiki_kick', 'overseas.tsv')
COLS = ['page', 'ja_title', 'date', 'result', 'opponent', 'opponent_ja', 'event', 'location', 'method', 'round', 'time']
JPLOC = re.compile(r'Japan|Tokyo|Osaka|Nagoya|Yokohama|Sapporo|Korakuen|Budokan|Kawasaki|Chiba|Fukuoka|Hiroshima|Sendai|Saitama|Kobe|Kyoto|Shinjuku|Differ Ariake|Okinawa', re.I)


def date(s):
    m = re.search(r'\b((?:19|20)\d\d)[-/.](\d{1,2})[-/.](\d{1,2})', s)
    if m:
        return f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
    m = re.search(r'\{\{dts\|(?:format=\w+\|)?((?:19|20)\d\d)\|(\w+)\|(\d{1,2})', s, re.I)
    if m:
        mo = int(m[2]) if m[2].isdigit() else MON.get(m[2][:3].lower(), 0)
        return f'{m[1]}-{mo:02d}-{int(m[3]):02d}' if mo else ''
    m = re.search(r'\b([A-Z][a-z]{2,8})\.? (\d{1,2}),? ((?:19|20)\d\d)', s)
    if m and m[1][:3].lower() in MON:
        return f'{m[3]}-{MON[m[1][:3].lower()]:02d}-{int(m[2]):02d}'
    m = re.search(r'\b(\d{1,2}) ([A-Z][a-z]{2,8})\.?,? ((?:19|20)\d\d)', s)
    if m and m[2][:3].lower() in MON:
        return f'{m[3]}-{MON[m[2][:3].lower()]:02d}-{int(m[1]):02d}'
    return ''


def plain(s):
    """セルの文字だけにする（リンク・脚注・旗・書式を外す）。"""
    s = re.sub(r'<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->', '', s, flags=re.S)
    s = re.sub(r'\{\{(?:abbr|nowrap|small|nobreak)\|([^{}|]*)(?:\|[^{}]*)?\}\}', r'\1', s, flags=re.I)
    for _ in range(3):
        s = re.sub(r'\{\{[^{}]*\}\}', '', s)
    s = re.sub(r'<br\s*/?>', ' ', s, flags=re.I)
    s = re.sub(r'<[^>]+>', '', s)
    s = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', s)
    s = re.sub(r'\[https?:\S+\s*([^\]]*)\]', r'\1', s)
    return re.sub(r'\s+', ' ', s.replace("'''", '').replace("''", '')).strip()


def cells(row):
    """表の1行（「| a || b || c」か1行1セル）をセルの元の文字の一覧にする。書式（align=left など）は外す。"""
    row = re.sub(r'<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->', '', row, flags=re.S)
    out = []
    for line in re.split(r'\n(?=\s*[|!])|\|\|', row):
        line = re.sub(r'^\s*[|!]', '', line).strip('\n')
        m = re.match(r'\s*(?:(?:align|style|bgcolor|colspan|rowspan|class|valign|width|scope|data-sort-value)\s*=\s*(?:"[^"]*"|\'[^\']*\'|[^\s|]+)\s*)+\|(?!\|)', line, re.I)
        out.append(line[m.end():] if m else line)
    return out


def parse(text):
    """記事の文字 → [[date, result, opponent, opponent_link, event, location, method, round, time], …]（キックの戦績表の行だけ）"""
    out = []
    for r in re.split(r'\n\s*\|-[^\n]*', text):
        c = cells(r)
        for i, x in enumerate(c[:4]):
            d = date(x)
            if d and len(c) >= i + 6:
                break
        else:
            continue
        res = plain(c[i + 1]).lower()
        res = next((v for k, v in (('win', 'win'), ('loss', 'loss'), ('lost', 'loss'), ('draw', 'draw'), ('nc', 'nc'), ('no contest', 'nc')) if res.startswith(k)), '')
        if not res:
            continue
        op = c[i + 2]
        lk = re.search(r'\[\[(?!File|Image)([^\]|#]+)', op)
        v = [plain(x) for x in c[i + 2:i + 8]] + [''] * 6
        out.append([d, res, v[0], lk[1].strip() if lk else '', v[1], v[2], v[3], v[4], v[5]])
    return out


def run():
    pages = sorted(x for x in walk('en', ['Category:Japanese male kickboxers', 'Category:Japanese female kickboxers', 'Category:Japanese kickboxers',
                                          'Category:Japanese Muay Thai practitioners', 'Category:Female Muay Thai practitioners from Japan'], 2) if ':' not in x)
    print('記事', len(pages))
    rows, dom, n = [], [], 0
    for i in range(0, len(pages), 25):
        j = api('en', action='query', prop='revisions|langlinks', rvprop='content', rvslots='main', lllang='ja', lllimit='max', titles='|'.join(pages[i:i + 25]), redirects=1)
        for pg in (j.get('query') or {}).get('pages', []):
            if not pg.get('revisions'):
                continue
            t = pg['revisions'][0]['slots']['main'].get('content', '')
            ja = (pg.get('langlinks') or [{}])[0].get('title', '')
            for x in parse(t):
                n += 1
                (dom if not x[5] or JPLOC.search(x[5]) else rows).append([pg['title'], ja, *x])
        time.sleep(0.3)
    links = sorted({r[5] for r in rows if r[5]})
    l2ja = {}
    for i in range(0, len(links), 50):
        j = api('en', action='query', prop='langlinks', lllang='ja', lllimit='max', titles='|'.join(links[i:i + 50]), redirects=1)
        q = j.get('query') or {}
        back = {}
        for k in ('normalized', 'redirects'):
            for x in q.get(k, []):
                back.setdefault(x['to'], []).append(x['from'])
        for pg in q.get('pages', []):
            ja = (pg.get('langlinks') or [{}])[0].get('title', '')
            todo = [pg['title']]
            while todo and ja:
                a = todo.pop()
                if a not in l2ja:
                    l2ja[a] = ja
                    todo += back.get(a, [])
        time.sleep(0.3)
    out = [[p, ja, d, res, op, l2ja.get(lk, ''), ev, loc, me, rd, tm] for p, ja, d, res, op, lk, ev, loc, me, rd, tm in rows]
    print('戦績表の行', n, '海外の試合', len(out))
    old = common.read_tsv(OUT)
    if len(out) < len(old) / 2:
        sys.exit('!!! 読めた行が前より大きく少ないので書き込まない')
    with open(OUT, 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(COLS)
        w.writerows(sorted(out, key=lambda r: (r[2], r[0])))
    # 日本での試合・会場の分からない試合（サイトには入れない。抜けを調べるときの突き合わせ用）
    with open(OUT.replace('overseas.tsv', 'domestic.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(COLS)
        w.writerows(sorted(([p, ja, d, res, op, '', ev, loc, me, rd, tm] for p, ja, d, res, op, lk, ev, loc, me, rd, tm in dom), key=lambda r: (r[2], r[0])))


if __name__ == '__main__':
    run()
