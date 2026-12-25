"""ブルテリア（浜松・（株）ムンディネロ）の大会の公式結果（ブルテリアブログ bjj.livedoor.biz）から、入賞者を自動で取り込む（作業F 2026-12-14）。
年明けから Claude が手で入れなくなるので、GitHub Actions（bullterrier.yml）で動かす。

やること：
  1. カテゴリー「コパブルテリア」の一覧（https://bjj.livedoor.biz/archives/cat_60241387.html）の1ページ目から、
     題名に「公式結果」のある記事を探す（ブルテリアオープン・ブルテリアキッズオープン・コパブルテリアJR など）。
  2. data/auto/bullterrier/done.tsv にある記事と、大会の日付が data/podium.tsv の ブルテリア（bullterrier）の入賞と同じ日の記事
     （Claude が手で入れた大会）は読まない。
  3. 記事の本文の最初の「2026年11月14日（土）静岡県浜松市・浜松市武道館にて」から日付と会場を取る。読めない記事は入れない。
  4. 「女子の部」「男子の部」、区分の見出し（「白帯 ジュニア3/ティーン1 / Branca … ライトフェザー級 / Light Feather / Pluma」）、
     順位の行（「優勝　鈴木 花楓 [Suzuki Kaede] ISHITSUNA MMA」「準優勝」「３位」）を読む。
     名前と所属の切れ目は「[ローマ字の読み]」で決める。[ ] の無い行（「Nubia Mitome Infight Shizuoka」など）は、後ろの部分が
     ほかの入賞で2回以上使われている所属の名前（data/podium.tsv・data/auto/bullterrier/podium.tsv）と同じときだけ、そこで切る
     （known_teams・split_known。作業F 2026-12-15）。分からない行は入れない（推測しない）。
     1行に2人以上書かれた行も入れない。
  5. data/auto/bullterrier/podium.tsv（data/podium.tsv と同じ列）に書き、done.tsv に記事の住所を書く。
使い方: python3 fetchers/bullterrier.py [記事の住所 …]   （住所を渡すとその記事だけ読み、--dry なら書かずに表示する）
"""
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
OUT = os.path.join(ROOT, 'data', 'auto', 'bullterrier')
LIST = 'https://bjj.livedoor.biz/archives/cat_60241387.html'
COLS = ['promotion', 'date', 'event_name_ja', 'division', 'place', 'name_ja', 'name_en', 'team', 'source_url', 'venue', 'entrants']
WT = r'(ルースター|ライトフェザー|フェザー|ライト|ミドル|ミディアムヘビー|ヘビー|スーパーヘビー|ウルトラヘビー)級|オープンクラス|無差別'


def _belt(b):
    """「黄橙緑帯」→「黄/橙/緑帯」（色が並ぶ合同の区分。divja.py が最後の色だけにしないように）"""
    cs = re.findall(r'オレンジ|白|灰|黄|橙|燈|緑|青|紫|茶|黒', b)
    return '/'.join(c.replace('燈', '橙') for c in cs) + '帯'


_TEAMS = None
EXTRA_TEAMS = ['Chita Team', 'EXCENSE ACADEMY JAPAN', 'Carlos Toyota Team', 'Carlos Toyota BJJ', 'MMA Studio A', 'Bonsai Jiujitsu Shizuoka', 'Infight Shizuoka',
               'KO GYM', 'Leos Jiujitsu', 'Ishiin JiuJitsu', 'Batore Team', 'ネワザワールド袋井', 'Uprising Jiu-Jitsu Academy']


def _nk(s):
    return re.sub(r'[\s\-‐]+', '', unicodedata.normalize('NFKC', s)).lower()


def known_teams():
    """ほかの入賞で2回以上使われている所属の名前（空白・ハイフン・大文字小文字を除いた形）"""
    global _TEAMS
    if _TEAMS is None:
        n = {}
        for path in (os.path.join(ROOT, 'data', 'podium.tsv'), os.path.join(OUT, 'podium.tsv')):
            for r in read(path):
                if len(r) > 7 and r[7] and r[0] in ('bullterrier', 'jbjjf', 'asjjf', 'sjjjf', 'las_conchas', 'splash'):
                    n[_nk(r[7])] = n.get(_nk(r[7]), 0) + 1
        _TEAMS = {k for k, v in n.items() if v >= 2 and len(k) > 1} | {_nk(x) for x in EXTRA_TEAMS}
    return _TEAMS


def split_known(rest):
    """[読み] の無い「名前 所属」を、知っている所属の名前で切る。ローマ字の名前は2語以上あるときだけ。分からなければ None"""
    w = rest.split()

    def two(n):
        # 名前のはずの部分の途中に所属がある（「永井獅竜 Carpe Diem Mita 木津統真 …」のように1行に2人いる）
        x = n.split()
        return any(_nk(' '.join(x[a:b])) in known_teams() and (b - a >= 2 or re.search(r'パラエストラ|道場|ジム|塾|館|柔術', x[a]) or (x[a].isupper() and len(x[a]) >= 4 and re.search(r'[一-鿿]', n)))
                   for a in range(1, len(x)) for b in range(a + 1, len(x)))
    for i in range(1, len(w)):
        n, t = ' '.join(w[:i]), ' '.join(w[i:])
        if _nk(t) in known_teams() and _nk(n) not in known_teams() and (i >= 2 or re.search(r'[一-鿿぀-ヿ]', n)) and not two(n):
            return n, '', t
    return None


def article_links(page):
    out = []
    for m in re.finditer(r'<a[^>]+href="(https?://bjj\.livedoor\.biz/archives/\d+\.html)"[^>]*>([^<]*)</a>', page):
        u, t = m.group(1).replace('http://', 'https://'), H.unescape(m.group(2)).strip()
        if '公式結果' in t and u not in [x[0] for x in out]:
            out.append((u, t))
    return out


def body_lines(page):
    m = re.search(r'class="article-body-inner"[^>]*>(.*?)(?:class="article-footer|<!--\s*/article-body|class="article-option)', page, re.S)
    s = m.group(1) if m else ''
    s = re.sub(r'<br\s*/?>', '\n', s, flags=re.I)
    s = re.sub(r'<[^>]+>', '', s)
    s = H.unescape(s)
    return [unicodedata.normalize('NFKC', x).strip() for x in s.split('\n')]


def title_of(page):
    m = re.search(r'<h1[^>]*class="article-title"[^>]*>(?:\s*<a[^>]*>)?([^<]+)', page) or re.search(r'<title>([^<]+)', page)
    return H.unescape(m.group(1)).strip() if m else ''


def event_name(title):
    t = re.split(r'\s*公式結果', title)[0].strip()
    t = re.sub(r'^[【\[].*?[】\]]', '', t).strip()
    t = re.sub(r'^\d{1,2}/\d{1,2}\s*', '', t)   # 「5/16コパブルテリア2026マスター」の頭の日付
    return t


def parse(page, url):
    """記事を読んで (日付, 大会名, 会場, 行の一覧, 入れなかった行の数) を返す。読めなければ None。"""
    lines = body_lines(page)
    head = ' '.join(lines[:8])
    m = re.search(r'(20\d\d)年(\d{1,2})月(\d{1,2})日', head)
    if not m:
        return None
    date = '%s-%02d-%02d' % (m.group(1), int(m.group(2)), int(m.group(3)))
    venue = ''
    mv = re.search(r'\d日\s*(?:[(（][^)）]*[)）])?\s*[、,]?\s*([^。]*?)(?:において|におきまして|にて|で開催|で行われ)', head)
    if mv:
        venue = re.split(r'[・]', mv.group(1).strip())[-1].strip()
    name = event_name(title_of(page))
    if not name:
        return None
    fem = False
    div = None
    rows, skipped = [], 0
    for ln in lines:
        if not ln:
            continue
        if re.search(r'女子の部|Feminino', ln) and '/' in ln and not re.search(WT, ln):
            fem = True; div = None; continue
        if re.search(r'男子の部|Masculino', ln) and not re.search(WT, ln):
            fem = False; div = None; continue
        mw = re.search(WT, ln)
        if mw and ' / ' not in ln and not re.match(r'(準\s*優\s*勝|優\s*勝|[123]\s*位|三\s*位)', ln) and re.match(r'^(男子|女子)?\S*帯\S*$', ln.replace(' ', '')):
            # 古い記事の「男子ジュブナイル白帯ルースター級」の見出し（2013年ごろ）
            t = ln.replace(' ', '')
            f2 = t.startswith('女子')
            t = re.sub(r'^(男子|女子)', '', t)
            mb = re.search(r'(?:白|灰|黄|橙|燈|オレンジ|緑|青|紫|茶|黒)(?:[/・]?(?:白|灰|黄|橙|燈|オレンジ|緑|青|紫|茶|黒))*帯', t)
            if not mb or not re.search(WT, t):
                div = None; continue
            age = re.sub(WT, '', t[:mb.start()] + t[mb.end():]).strip()
            div = ('女子' if f2 else '') + age + _belt(mb.group(0)) + ' ' + re.search(WT, t).group(0)
            continue
        if mw and ' / ' in ln and not re.match(r'(準\s*優\s*勝|優\s*勝|[123]\s*位|三\s*位)', ln):
            seg0 = ln.split(' / ')[0].strip()
            mb = re.search(r'(?:白|灰|黄|橙|燈|オレンジ|緑|青|紫|茶|黒)(?:[/・]?(?:白|灰|黄|橙|燈|オレンジ|緑|青|紫|茶|黒))*(?:帯|混合)', seg0)   # 「黄橙混合」（2024年）
            if not mb:
                div = None; continue
            belt = _belt(mb.group(0))
            age = seg0.replace(mb.group(0), '').replace('【', '').replace('】', '').strip()
            age = re.sub(r'\s+', '', age).replace('/', '・')
            wt = mw.group(0)
            div = ('女子' if fem else '') + age + belt + ' ' + wt
            continue
        mp = re.match(r'(準\s*優\s*勝|優\s*勝|[123]\s*位|三\s*位)', ln)
        if not mp:
            continue
        _k = re.sub(r'\s', '', mp.group(1))
        pl = {'準優勝': '2', '優勝': '1'}.get(_k) or ('3' if '三' in _k else _k[0])
        if div is None:
            skipped += 1; continue
        rest = ln[mp.end():].strip(' 　:：')
        if rest.count('[') == 1 and rest.count(']') == 1:
            mm = re.match(r'(.+?)\s*\[([^\]]*)\]\s*(.*)$', rest)
            g = (mm.group(1), mm.group(2), mm.group(3)) if mm else None
        elif rest.count('(') == 1 and rest.count(')') == 1 and '[' not in rest:
            # 古い記事の「名前（所属）」の書き方（2013年ごろまで）
            mm = re.match(r'(.+?)\s*\(([^()]*)\)\s*$', rest)
            g = (mm.group(1), '', mm.group(2)) if mm else None
        else:
            g = split_known(rest) if not re.search(r'[\[\]()]', rest) else None
        if not g or not g[0].strip():
            skipped += 1; continue
        mm = type('M', (), {'group': lambda self, i: g[i - 1]})()
        nm = mm.group(1).strip()
        nm = nm.replace(' ', '') if re.search(r'[一-鿿぀-ゟ]', nm) else nm.replace(' ', '・') if re.fullmatch(r'[゠-ヿ ]+', nm) else nm
        en = mm.group(2).strip()
        if re.fullmatch(r"[A-Za-z][A-Za-z .'-]*", nm) and re.fullmatch(r'[゠-ヿ ・]+', en):
            nm, en = en.replace(' ', '・'), nm   # 「Yuna Uehara [ウエハラ ユナ]」の形（作業5 2026-12-25）
        elif re.fullmatch(r"[A-Za-z][A-Za-z .'-]*", nm) and re.fullmatch(r"[A-Za-z][A-Za-z .'-]*", en) and not {w.lower() for w in nm.split()} & {w.lower() for w in en.split()}:
            # 名前もかっこの中もローマ字で、1語も同じでないもの（2025-07-27 マスター1白帯の3位「Rei Hisada [Kengo Omoto]」。かっこの中は同じ記事の
            # 黒帯の優勝者のローマ字）は、かっこの中を使わない（別の人のページにつながるため。作業10 が見つけた。作業5 2026-12-25）
            en = ''
        team = mm.group(3).strip()
        if team in ('フリー', 'Free', 'FREE', '無所属'):
            team = ''
        rows.append(['bullterrier', date, name, ('ノーギ ' if 'ノーギ' in name and 'ノーギ' not in div else '') + div, pl, nm, en, team, url, venue, ''])
    return date, name, venue, rows, skipped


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
    manual = {r[1] for r in read(os.path.join(ROOT, 'data', 'podium.tsv'))[1:] if r and r[0] == 'bullterrier'}
    if not urls:
        urls = [u for u, t in article_links(fetch(LIST)) if u not in done]
    newrows, newdone = [], []
    for u in urls:
        p = parse(fetch(u), u)
        if not p:
            print('読めない:', u); continue
        date, name, venue, rows, skipped = p
        print(date, name, venue, '入賞', len(rows), '入れなかった行', skipped, u)
        if dry:
            _bl = [x for x in body_lines(fetch(u)) if x]
            print('本文の最初:', ' / '.join(_bl[:6]))
            if not rows:
                for x in _bl[:40]:
                    print('  行:', x)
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
