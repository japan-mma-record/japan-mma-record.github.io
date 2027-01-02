"""KOK PROMOTION（キッズの柔術大会。埼玉県草加市・三郷市）の公式結果から、入賞者を自動で取り込む（作業F 2026-12-15）。
年明けから Claude が手で入れなくなるので、GitHub Actions（kok.yml）で動かす。

やること：
  1. 公式結果の一覧（https://king-of-kids.com/result.html）から、大会名・日時・会場・大会のページ（comp/…/）を読む。
  2. data/auto/kok/done.tsv にある大会と、日付が data/podium.tsv の KOK（kok）の入賞と同じ大会（Claude が手で入れた分）は読まない。
  3. 大会のページの「公式結果」から、区分・順位・名前・所属を読む。書き方は2通りある。
     A（2026年5月まで）：「■ティーン３｜白帯｜ルースター級（-44.30kg/4分）」の次に
        「【優　勝】内住 奏太 ウチズミ ソウタ（ジャンプファイトクラブ）」。（「女 子」「男 子」「ノーギ」の見出しが上にある）
     B（2026年9月から）：<div class="fjtitks">▼ピーウィー１｜灰帯｜ヘビー級（-36.20kg/3分）</div> の次に、
        選手の札（🥇🥈🥉 のしるし、女子/男子、<h1>名前</h1><h2>よみ</h2><span>所属</span>）。
     C（2026年12月のキッズフェスティバル2026から）：大会のページの公式結果は読まず、「トーナメント結果」の公開ページ
        （comp/<大会>/tournament/?view=public）の区分ごとの表彰者を fetchers/kok_public.py で読む（作業8 2027-01-02）。
     名前の後ろのカタカナの読みは外す。所属の（ ）が無い行・しるしの無い札は入れない（推測しない）。
  4. 「一人優勝」と書かれた入賞（相手のいない区分）は入れない。
  5. data/auto/kok/podium.tsv（data/podium.tsv と同じ列）に書き、done.tsv に大会のページの住所を書く。
     入賞者が1人も読めないときは done.tsv に書かず、次の回にまた読む（結果がまだ載っていないとき）。
使い方: python3 fetchers/kok.py [大会のページの住所 …]   （--dry なら書かずに表示する。住所を渡すと done.tsv を見ずに読む）
"""
import csv
import html as H
import os
import re
import sys
import unicodedata

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from common import fetch   # noqa: E402
import kok_public   # noqa: E402

ROOT = os.path.dirname(here)
OUT = os.path.join(ROOT, 'data', 'auto', 'kok')
LIST = 'https://king-of-kids.com/result.html'
COLS = ['promotion', 'date', 'event_name_ja', 'division', 'place', 'name_ja', 'name_en', 'team', 'source_url', 'venue', 'entrants']
MARK = {'🥇': '1', '🥈': '2', '🥉': '3'}
PLACE = {'優勝': '1', '準優勝': '2', '3位': '3', '三位': '3'}


def nfkc(s):
    return unicodedata.normalize('NFKC', s).strip()


def plain(s):
    s = re.sub(r'(?s)<!--.*?-->|<(script|style)\b.*?</\1>', ' ', s)
    s = re.sub(r'(?i)<br\s*/?>|</?(p|div|li|h\d|tr|dl|dd|dt|span)\b[^>]*>', '\n', s)
    return [nfkc(x) for x in H.unescape(re.sub(r'<[^>]+>', '', s)).split('\n') if x.strip()]


def events(page):
    """公式結果の一覧 → [(日付, 大会名, 会場, 住所)]"""
    out = []
    page = re.sub(r'(?s)<!--.*?-->', '', page)
    for b in re.split(r'<div class="class_title">', page)[1:]:
        u = re.findall(r'href="(?:https://king-of-kids\.com/|\./)?(comp/[\w-]+/)', b)   # 写真のリンクは別の大会を指していることがあるので、後ろの「公式結果」のリンクを使う
        n = [x for x in plain(b.partition('</div>')[0]) if x != 'RESULT']
        t = '\n'.join(plain(b))
        d = re.search(r'日時\s*(20\d\d)年(\d{1,2})月(\d{1,2})日', t)
        v = re.search(r'会場\s*([^\n]+)', t)
        if u and n and d:
            out.append(('%s-%02d-%02d' % (d[1], int(d[2]), int(d[3])), n[0], v[1].strip() if v else '', 'https://king-of-kids.com/' + u[-1]))
    return out


def join_name(s, kana=True):
    s = re.sub(r'\s+', ' ', s).strip()
    # 後ろのカタカナの読みを外す（「小西 アンナ コニシ アンナ」は半分ずつ、「浅沼 一 アサヌマハジメ」は漢字・ひらがなの後ろのカタカナ）
    w = s.split(' ')
    h = len(w) // 2
    kata = [bool(re.fullmatch(r'[゠-ヿ・]+', x)) for x in w]
    if kana and len(w) % 2 == 0 and all(kata[h:]) and (not all(kata[:h]) or h > 1 and w[:h] == w[h:]):
        s = ' '.join(w[:h])
    elif kana and len(w) % 2 and len(w) > 2 and kata[-1] and not any(kata[:-1]):
        s = ' '.join(w[:-1])
    if re.search(r'[一-鿿ぁ-ゟ]', s):
        return s.replace(' ', '')
    if re.fullmatch(r'[゠-ヿ・ ]+', s):
        return s.replace(' ', '・')
    return s


def division(s, sex, nogi):
    s = nfkc(s).lstrip('■▼').strip()
    if re.match(r'\(?女子\)?', s):
        sex = '女子'
    s = re.sub(r'\(?[男女]子\)?\s*', '', s)
    s = re.sub(r'/\s*\d+分\s*\)', ')', s)
    f = [x.strip() for x in s.split('|') if x.strip()]
    if len(f) < 2:
        return None
    age, rest = f[0].replace(' ', ''), [x.replace(' ', '') for x in f[1:]]
    belt = rest[0] if '帯' in rest[0] else ''
    cls = rest[1:] if belt else rest
    d = ('女子' if sex == '女子' else '') + age + belt + (' ' + ' '.join(cls) if cls else '')
    d = re.sub(r'\(([^()]*)\)', r'（\1）', d)
    return ('ノーギ ' if nogi else '') + d


def parse(page):
    """大会のページ → [(区分, 順位, 名前, 所属)]"""
    rows = []
    page = re.sub(r'(?s)<!--.*?-->', '', page)
    if 'class="fjtitks"' in page:      # 書き方B
        for b in re.split(r'<div class="fjtitks">', page)[1:]:
            b = re.split(r'<h1 class="fjsss_h1"', b)[0]
            hd, _, rest = b.partition('</div>')
            title = ''.join(plain(hd))
            sx = [nfkc(x).replace(' ', '') for x in re.findall(r'class="jjsijf_\w">([^<]*)', rest)]
            sex = '女子' if sx and all(x == '女子' for x in sx) else ''   # 男女まざった区分には「女子」を付けない
            for c in re.split(r'<div class="marumaru">', rest)[1:]:
                pl = MARK.get(c[:1])
                n = re.search(r'<h1>(.*?)</h1>', c, re.S)
                t = re.search(r'<span class="dsdfdsdfd">(.*?)</span>', c, re.S)
                if not pl or not n or not t or '一人優勝' in c:
                    continue
                d = division(title, sex, 'ノーギ' in title)
                nm = join_name(nfkc(H.unescape(re.sub(r'<[^>]+>', '', n[1]))), kana=False)   # 読みは別の欄
                if d and nm:
                    rows.append((d, pl, nm, re.sub(r'\s+', ' ', nfkc(H.unescape(re.sub(r'<[^>]+>', '', t[1]))))))
        return rows
    i = page.find('公式結果</div>')       # 書き方A
    div, sex, nogi = None, '', False
    for ln in plain(page[max(i, 0):]):
        k = ln.replace(' ', '')
        if k in ('女子', '男子', '女子(GI)', '男子(GI)'):
            sex, div = k[:2], None; continue
        if re.fullmatch(r'[【■▼]*(ノーギ|NO-?GI)(の部|部門)?(\(ギなし\))?】?', k, re.I):
            nogi, sex, div = True, '', None; continue
        if re.fullmatch(r'[【■▼]*(道着|道衣|ギ|GI)(の部|部門)(\(ギあり\))?】?', k, re.I):
            nogi, sex, div = False, '', None; continue
        if ln.startswith('■'):
            div = division(ln, sex, nogi or 'ノーギ' in ln) if '|' in ln else None
            continue
        m = re.match(r'^【\s*(準?\s*優\s*勝|[3三]\s*位)\s*】\s*(.+)$', ln)
        if not m or not div:
            continue
        g = re.match(r'^(.+?)\s*\((.+)\)\s*$', m[2])
        if not g or '一人優勝' in ln or '※' in m[2]:
            continue
        rows.append((div, PLACE[m[1].replace(' ', '')], join_name(g[1]), re.sub(r'\s+', ' ', g[2]).strip()))
    return rows


def public_rows(page):
    """「トーナメント結果」の公開ページの表彰者 → [(区分, 順位, 名前, 所属)]（試合の無い一人優勝の区分は入れない）"""
    rows = []
    for sec in kok_public.sections(page):
        for pl, nm, t in sec['awards']:
            if nm:
                rows.append((('ノーギ ' if sec['nogi'] else '') + sec['division'], pl, nm, t))
    return rows


def read(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8') as f:
        return list(csv.reader(f, delimiter='\t'))


def write(path, head, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(head)
        w.writerows(rows)


def main():
    dry = '--dry' in sys.argv
    want = [a for a in sys.argv[1:] if a.startswith('http')]
    os.makedirs(OUT, exist_ok=True)
    pp, dp = os.path.join(OUT, 'podium.tsv'), os.path.join(OUT, 'done.tsv')
    oldp, oldd = read(pp)[1:], read(dp)[1:]
    done = {r[0] for r in oldd}
    manual = {r[1] for r in read(os.path.join(ROOT, 'data', 'podium.tsv'))[1:] if r and r[0] == 'kok'}
    evs = events(fetch(LIST))
    print('公式結果の一覧の大会:', len(evs))
    if not evs:
        sys.exit('公式結果の一覧が読めない（ページの書き方が変わったかもしれない）')
    for date, name, venue, url in evs:
        if want and url not in want or not want and (url in done or date in manual):
            continue
        page = fetch(url)
        rows = parse(page)
        if not rows and kok_public.link(page):   # 2026年12月からの「トーナメント結果」の公開ページ（fetchers/kok_public.py。作業8 2027-01-02）
            rows = public_rows(fetch(url.rstrip('/') + '/tournament/?view=public'))
        print(date, name, venue, '入賞', len(rows), url)
        if dry:
            for r in rows:
                print('\t'.join(r))
            continue
        if not rows or date in manual:
            continue
        nm = name if name.startswith('KOK') else 'KOK ' + name
        oldp = [r for r in oldp if r[8] != url]
        for d, pl, n, t in rows:
            ja, en = (n, '') if re.search(r'[^\x00-\x7f]', n) else ('', n)
            en_, d = (nm + '（ノーギ）', d[4:]) if d.startswith('ノーギ ') else (nm, d)   # ノーギの部は別の大会名（手で入れた2025年と同じ）
            oldp.append(['kok', date, en_, d, pl, ja, en, '' if t in ('無所属', 'フリー') else t, url, venue, ''])
        oldd = [r for r in oldd if r[0] != url] + [[url, date, nm, str(len(rows))]]
    if not dry:
        write(pp, COLS, oldp)
        write(dp, ['url', 'date', 'name', 'rows'], oldd)


if __name__ == '__main__':
    main()
