"""Level-G（グラップリング。Level-G実行委員会）のオープン大会（東京・北信越・中部地方・中国四国 など）の公式結果から、
入賞者を自動で取り込む（作業F 2026-12-14）。年明けから Claude が手で入れなくなるので、GitHub Actions（levelg.yml）で動かす。

やること：
  1. 公式の結果の一覧（https://levelggrappling.com/results/ と /results/page/2/）から、題名に「オープン」と「結果」のある記事を探す。
     （プロの大会・アマチュアのワンマッチの記事は KROSS×OVER の大会に入っているので読まない）
  2. data/auto/levelg/done.tsv にある記事と、大会の日付が data/podium.tsv の Level-G（level_g）の入賞と同じ日の記事
     （Claude が手で入れた大会）は読まない。
  3. 大会の日付は題名の「11／2中部地方オープン大会結果」の月日と、記事の投稿日（<time datetime="2025-11-03…">）の年で決める
     （投稿日の月より大会の月が大きいときは前の年）。題名に月日が無い記事は入れない。
  4. 区分の見出し（<h2>男子アダルト/-61.2kg/中級</h2>）と、順位の行（<b>優勝：</b>矢野暢広（ALIVE）・準優勝・第3位）を読む。
     名前と所属の切れ目は全角または半角の（ ）で決める。（ ）の無い行は入れない（推測しない）。
     名前の後ろの「/キョウイアキト」のようなカタカナの読みは外す。同じ記事に同じ見出しが2回ある区分は、どちらが正しいか分からないので入れない。
  5. data/auto/levelg/podium.tsv（data/podium.tsv と同じ列）に書き、done.tsv に記事の住所を書く。
使い方: python3 fetchers/levelg.py [記事の住所 …]   （住所を渡すとその記事だけ読み、--dry なら書かずに表示する）
"""
import collections
import csv
import os
import re
import sys
import html as H
import unicodedata

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from common import fetch   # noqa: E402

ROOT = os.path.dirname(here)
OUT = os.path.join(ROOT, 'data', 'auto', 'levelg')
LISTS = ['https://levelggrappling.com/results/', 'https://levelggrappling.com/results/page/2/']
COLS = ['promotion', 'date', 'event_name_ja', 'division', 'place', 'name_ja', 'name_en', 'team', 'source_url', 'venue', 'entrants']
PLACE = {'優勝': '1', '準優勝': '2', '第3位': '3', '3位': '3', '第三位': '3', '三位': '3'}


def article_links(page):
    out = []
    for m in re.finditer(r'<a[^>]+href="(https://levelggrappling\.com/results/[^"/]+/)"[^>]*>(.*?)</a>', page, re.S):
        u = m.group(1)
        t = H.unescape(re.sub(r'<[^>]+>', ' ', m.group(2)))
        t = re.sub(r'\s+', ' ', t).strip()
        if 'オープン' in t and '結果' in t and u not in [x[0] for x in out]:
            out.append((u, t))
    return out


def title_of(page):
    m = re.search(r'<h1[^>]*p-article__header-title[^>]*>([^<]+)', page) or re.search(r'<title>([^<|｜]+)', page)
    return unicodedata.normalize('NFKC', H.unescape(m.group(1))).strip() if m else ''


def event_date(title, page):
    m = re.search(r'(\d{1,2})\s*[/／]\s*(\d{1,2})', title)
    p = re.search(r'<time datetime="(20\d\d)-(\d\d)-(\d\d)', page)
    if not m or not p:
        return None
    mo, d = int(m.group(1)), int(m.group(2))
    y = int(p.group(1)) - (1 if mo > int(p.group(2)) else 0)
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return None
    return '%d-%02d-%02d' % (y, mo, d)


def event_name(title):
    m = re.search(r'([^\s\d/／]*オープン)', title)
    return 'Level-G ' + m.group(1) if m else ''


def split_name(s):
    """「矢野暢広（ALIVE）」→ (名前, 所属)。（ ）が無ければ None。"""
    s = unicodedata.normalize('NFKC', s).strip().replace('☆', '')
    m = re.match(r'^(.+?)\s*\(([^()]*)\)\s*$', s)
    if not m:
        return None
    nm, team = m.group(1).strip(), m.group(2).strip().rstrip(')').strip()
    nm = re.sub(r'\s*/\s*[゠-ヿ\s　]+$', '', nm).strip()   # 名前の後ろのカタカナの読み
    if re.search(r'[一-鿿぀-ゟ]', nm):
        nm = re.sub(r'\s+', '', nm)
    elif re.fullmatch(r'[゠-ヿ ]+', nm):
        nm = nm.replace(' ', '・')
    if team in ('フリー', 'Free', 'FREE', '無所属'):
        team = ''
    return nm, team


def parse(page, url):
    """記事を読んで (日付, 大会名, 行の一覧, 入れなかった行の数) を返す。読めなければ None。"""
    title = title_of(page)
    date, name = event_date(title, page), event_name(title)
    if not date or not name:
        return None
    m = re.search(r'class="post_content[^"]*"[^>]*>(.*?)(?:class="p-metabox|</article>)', page, re.S)
    body = m.group(1) if m else ''
    blocks = re.split(r'<h[2-4][^>]*>', body)[1:]
    divs = collections.Counter()
    parsed = []
    for b in blocks:
        hd, _, rest = b.partition('</h')
        div = unicodedata.normalize('NFKC', H.unescape(re.sub(r'<[^>]+>', '', hd))).strip()
        rest = re.sub(r'<br\s*/?>|</p>|<p[^>]*>', '\n', rest, flags=re.I)
        rest = H.unescape(re.sub(r'<[^>]+>', '', rest))
        lines = [unicodedata.normalize('NFKC', x).strip() for x in rest.split('\n') if x.strip()]
        divs[div] += 1
        parsed.append((div, lines))
    rows, skipped = [], 0
    for div, lines in parsed:
        for ln in lines:
            mp = re.match(r'^((?:(?:第?[3３三]位|準優勝|優勝)\s*[:：]\s*)+)(.*)$', ln)
            if not mp:
                continue
            key = re.sub(r'[:：\s]', ' ', mp.group(1)).split()[0]
            pl = PLACE.get(key) or ('3' if '3' in key or '三' in key else None)
            if not div or divs[div] > 1 or not pl:
                skipped += 1; continue
            rest = mp.group(2)
            parts = [x for x in re.split(r'(?<=[)）])\s*[、,，/／]?\s*(?=\S)', rest.strip()) if x.strip()] if pl == '3' else [rest]
            for part in parts:   # 3位が2人、1行に「A（所属）、B（所属）」と書かれていることがある
                g = split_name(part)
                if not g or not g[0]:
                    skipped += 1; continue
                nm, team = g
                ja, en = (nm, '') if re.search(r'[^\x00-\x7f]', nm) else ('', nm)
                rows.append(['level_g', date, name, 'グラップリング（サブミッションオンリー） ' + div.replace('/', ' '), pl, ja, en, team, url, '', ''])
    return date, name, rows, skipped


def read(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8') as f:
        return list(csv.reader(f, delimiter='\t'))


def main():
    dry = '--dry' in sys.argv
    urls = [a for a in sys.argv[1:] if a.startswith('http')]
    os.makedirs(OUT, exist_ok=True)
    done = {r[0] for r in read(os.path.join(OUT, 'done.tsv'))[1:] if r}
    manual = {r[1] for r in read(os.path.join(ROOT, 'data', 'podium.tsv'))[1:] if r and r[0] == 'level_g'}
    if not urls:
        for L in LISTS:
            try:
                urls += [u for u, t in article_links(fetch(L)) if u not in done and u not in urls]
            except Exception as e:
                print('一覧が読めない:', L, e)
    newrows, newdone = [], []
    for u in urls:
        p = parse(fetch(u), u)
        if not p:
            print('読めない:', u); continue
        date, name, rows, skipped = p
        print(date, name, '入賞', len(rows), '入れなかった行', skipped, u)
        if dry:
            for r in rows:
                print('\t'.join(r[3:8]))
            continue
        if date in manual:
            print('  手で入れた大会なので入れない'); newdone.append([u, date, name, '手で入れた大会']); continue
        if not rows:
            continue
        newrows += rows
        newdone.append([u, date, name, str(len(rows))])
    if dry:
        return
    pp = os.path.join(OUT, 'podium.tsv')
    old = read(pp)
    with open(pp, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(COLS)
        for r in old[1:] + newrows:
            w.writerow(r)
    dp = os.path.join(OUT, 'done.tsv')
    oldd = read(dp)
    with open(dp, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['url', 'date', 'name', 'rows'])
        for r in oldd[1:] + newdone:
            w.writerow(r)


if __name__ == '__main__':
    main()
