"""トイカツファイト（トイカツ道場の会員のアマチュア大会。年4回ほど）の公式結果を自動で取り込む（作業F 14回目・2026-12-16）。

読む所：トイカツ道場のサイトの「お知らせ」の一覧（tkdj.net/update_info/ と、前のサイトの tkdj.net/blog/archives/category/information）から、
  題名に「トイカツファイト」と「結果」のある記事を探す。VOL.1〜27・グランプリ2022〜2025 は手で入れた（data/core/events.tsv の e24165〜e24190）。
書く所：data/mh_toikatsu/（団体 toikatsu_fight）。大会の番号は日付。
記事の形は2通り：
  「1試合」「キックボクシング Cクラス 男子60kg以下」「○A/店舗 vs B/店舗 判定」（VOL.16〜）
  「1.キック男子55kg以下トーナメント1回戦」「A/店舗×」「VS」「B/店舗〇 KO」（グランプリ）
大会の日：題名の「12/6(土)」。無いときは、お知らせの一覧に出ている同じ回の対戦カードの記事「9/12(土)ファイティングラボ大宮東口トイカツファイトvol.27 …」の日と会場。
  どちらも無いときは入れない（推測しない）。
入れない試合：ボクシング、中止・不戦勝、勝ち負けの印の無いもの、リングネーム・名字だけの選手の試合（ほかの選手と区別できないため）。
同じ名前の別の人と混ざらないように、はじめて出る選手は data/split_person.tsv に「名前・トイカツ道場」で足して、別のページに分ける。

使い方: python3 fetchers/toikatsu.py [記事の住所 …] [--dry]
"""
import csv
import datetime
import html
import os
import re
import sys
import unicodedata

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import tempest as T   # noqa: E402
from common import fetch   # noqa: E402

ROOT = os.path.dirname(here)
LISTS = ['https://tkdj.net/update_info/', 'https://tkdj.net/update_info/page/2/', 'https://tkdj.net/update_info/page/3/', 'https://tkdj.net/blog/archives/category/information'] + ['https://tkdj.net/blog/archives/category/information/page/%d' % i for i in (2, 3, 4)]
VENUE = {'ファイティングラボ大宮東口': '埼玉・ファイティングラボ大宮東口', 'ファイティングラボ国分寺': '東京・ファイティングラボ国分寺'}
MK = '[○〇◯◎×✕❌△⚪●]'
WIN = '[○〇◯◎⚪]'
LAB = re.compile(r'キック|ボクシング|MMA|総合|グラップリング|柔術|ノーギ')


def lines(page):
    b = re.sub(r'<script.*?</script>|<style.*?</style>|<!--.*?-->', '', page, flags=re.S)
    b = re.sub(r'<(br|/p|/div|/li|/h\d|/td|/tr|/dt|/dd|/a|/span)[^>]*>', '\n', b)
    t = html.unescape(re.sub(r'<[^>]+>', '', b))
    return [x for x in (re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', y)).strip() for y in t.split('\n')) if x]


def title_of(page):
    m = re.search(r'<title>([^<|｜]+)', page)
    return unicodedata.normalize('NFKC', html.unescape(m[1])).strip() if m else ''


def event_of(title, page, listing=''):
    """(日付, 大会名, 会場)。分からなければ None。"""
    p = re.search(r'(20\d\d)[.\-/](\d\d)[.\-/](\d\d)', ' '.join(lines(page)))
    m = re.search(r'"datePublished"\s*:\s*"(20\d\d)-(\d\d)-(\d\d)', page) or re.search(r'<time[^>]*datetime="(20\d\d)-(\d\d)-(\d\d)', page) or p
    if not m:
        return None
    pub = datetime.date(int(m[1]), int(m[2]), int(m[3]))
    g = re.search(r'グランプリ(20\d\d)', title)
    v = re.search(r'(?:VOL|vol|Vol)?\.?\s*(\d+)', re.sub(r'^.*?トイカツ\s*ファイト', '', title))
    if not g and not v:
        return None
    n = None if g else v[1]
    d = re.match(r'^\D{0,2}(\d{1,2})/(\d{1,2})', title)
    ven = ''
    if not g:   # 「9/12(土)ファイティングラボ大宮東口トイカツファイトvol.27 対戦カード…」（お知らせの一覧に出る、同じ回の前の記事）
        X = re.finditer(r'(\d{1,2})/(\d{1,2})\s*\([月火水木金土日祝・]+\)([^。\n/]{0,20}?)トイカツ\s*ファイト\s*(?:VOL|vol|Vol)?[.\s]*%s(?!\d)' % n, listing)
        x = max(X, key=lambda y: y[3].strip() in VENUE, default=None)
        if x:
            d = d or x
            ven = VENUE.get(x[3].strip(), '')
    if not d:
        return None
    day = datetime.date(pub.year - (1 if int(d[1]) > pub.month else 0), int(d[1]), int(d[2]))
    if not 0 <= (pub - day).days <= 31:
        return None
    return day.isoformat(), 'トイカツファイト ' + ('グランプリ' + g[1] if g else 'VOL.' + n), ven


def full(n):
    """姓と名がそろった名前か（リングネーム・名字だけは入れない）。"""
    s = re.sub(r'[\s・]', '', n)
    if re.search(r'[\d※/&!?]', s):
        return False
    if re.search('[一-龥]', s):
        return len(s) >= 3 and not re.fullmatch(r'[一-龥]{1,2}[ぁ-んァ-ヶーA-Za-z]?', s)
    if re.fullmatch(r"[A-Za-z .'-]+", n):
        return len(n.split()) >= 2
    return len(re.split(r'[\s・]', n.strip())) >= 2 and len(s) >= 6


def who(z):
    mk = ''.join(re.findall(MK, z))
    z = re.sub(MK, ' ', z).strip()
    pre = ''
    m = re.match(r'^(TKO|KO)\s*(?=\S)', z)
    if m:
        pre, z = m[1], z[m.end():]
    m = re.match(r'^(.+?)\s*[/(]\s*([^()/]+?)\s*(?:\)|(?=\s(?:判定|KO|TKO|ドロー|一本|不戦|\d?R|本戦|\d分|失格|反則|中止|無効|\(|※|延長|S |腕|チョーク|裸|三角))|(?=\()|(?=※)|$)(.*)$', z)
    return (mk, m[1].strip(), m[2].strip(), (pre + ' ' + m[3]).strip()) if m else (mk, z, '', pre)


def method(s, w):
    m = re.search(r'(?:(\d)R\s*)?(?:(\d+)分(\d+)秒|(\d):(\d\d))', s)
    rd = (m[1] or '1') if m else ''
    ti = (f'{int(m[2])}:{int(m[3]):02d}' if m[2] else f'{m[4]}:{m[5]}') if m else ''
    q = re.search(r'(?<!\d)([0-3])\s*-\s*([0-3])(?!\d)', s)
    if w == 'draw':
        me = '引き分け'
    elif 'KO' in s:
        me = 'TKO' if 'TKO' in s else 'KO'
    elif re.search('一本|チョーク|十字|三角|アームロック', s):
        me = '一本'
    elif '判定' in s:
        me = '判定' + (f'{max(q[1], q[2])}-{min(q[1], q[2])}' if q else '')
    else:
        me = ''
    return me, rd, ti


def label(s):
    s = re.sub(r'[【】]|\(?\d分\s*×?\s*\dR\)?', '', s)
    s = re.sub(r'\d*分(30秒)?×\d.*$|※.*$', '', s).strip()
    s = re.sub(r'^キック(?=男子|女子)', 'キックボクシング ', s)
    return re.sub(r'(キックボクシング|MMA|グラップリング)\s*(?=[男女CBシ])', r'\1 ', s)


def parse(L):
    """結果の記事の行 → [(試合番号, 区分, 名前1, 所属1, 名前2, 所属2, 勝ち, 決まり手, R, 時間, ルール)]"""
    F, cur = [], None
    for l in L:
        if l in ('関連記事', 'この記事を書いた人'):
            break
        m = re.match(r'^【?第?(\d+)試合】?\s*(.*)$', l) or re.match(r'^[^\d]?(\d+)\.\s*(\D.*)$', l)
        if m:
            if cur:
                F.append(cur)
                cur = None
            l = m[2]
            if not l:
                continue
        if LAB.search(l) and re.search(r'級|以下|以上|kg|トーナメント|\d{2}', l) and not re.search(r'vs|/', l, re.I) and not re.match('^' + MK, l):
            if cur:
                F.append(cur)
            cur = [l, []]
            continue
        if cur is not None:
            cur[1].append(l)
    if cur:
        F.append(cur)
    out = []
    for lab, body in F:
        s = re.split(r'※全試合|各賞|次回|\s以上(?:\s|$)', ' '.join(body))[0]
        p = re.split(r'\s*(?<![A-Za-z])[vV][sS]\.?(?![a-z])\s*', s, maxsplit=1)
        if len(p) != 2 or re.search('ボクシング', lab) and 'キック' not in lab:
            continue
        a, b = who(p[0]), who(p[1])
        if re.search('中止|不戦|欠場|棄権|無効', s) or not (a[2] and b[2] and full(a[1]) and full(b[1])):
            continue
        wa, wb = bool(re.search(WIN, a[0])), bool(re.search(WIN, b[0]))
        w = 1 if wa and not wb else 2 if wb and not wa else 'draw' if '△' in a[0] + b[0] or 'ドロー' in s else ''
        if not w:
            continue
        nm = [re.sub(r'\s+', '', z[1]) if re.search('[一-龥]', z[1]) else z[1] for z in (a, b)]
        rule = 'グラップリング' if re.search('グラップ|柔術|ノーギ', lab) else 'MMA' if re.search('MMA|総合', lab) else 'アマチュア（立ち技）'
        out.append((len(out) + 1, label(lab), nm[0], 'トイカツ道場 ' + a[2], nm[1], 'トイカツ道場 ' + b[2], w) + method(a[3] + ' ' + b[3], w) + (rule,))
    return out


def read(*p):
    f = os.path.join(ROOT, 'data', *p)
    if not os.path.exists(f):
        return []
    with open(f, encoding='utf-8') as h:
        return list(csv.reader(h, delimiter='\t', quoting=csv.QUOTE_NONE))


def main():
    dry = '--dry' in sys.argv
    urls = [a for a in sys.argv[1:] if a.startswith('http')]
    old = {r[2] for r in read('core', 'events.tsv') if len(r) > 2 and r[1] == 'toikatsu_fight'} | {r[1] for r in read('mh_toikatsu', 'events.tsv')[1:]}
    oldu = ' '.join(r[5] for r in read('core', 'events.tsv') if len(r) > 5 and r[1] == 'toikatsu_fight') + ' '.join(r[4] for r in read('mh_toikatsu', 'events.tsv')[1:])
    given = bool(urls)
    listing = ''
    for u in LISTS:
        try:
            page = fetch(u)
        except Exception as e:   # noqa: BLE001
            print('一覧が読めない', u, e)
            continue
        listing += '\n'.join(lines(page)) + '\n'
        if not given:
            for m in re.finditer(r'<a[^>]+href="(https://tkdj\.net/(?:[^"]*archives/(\d+)|update_info/[^"]+))"[^>]*>(.*?)</a>', page, re.S):
                t = unicodedata.normalize('NFKC', html.unescape(re.sub(r'<[^>]+>', ' ', m[3])))
                if re.search(r'トイカツ\s*ファイト', t) and '結果' in t and not (re.search(r'archives/%s\b' % m[2], oldu) if m[2] else m[1].lower() in oldu.lower()) and m[1] not in urls:
                    urls.append(m[1])
    got = []
    for u in urls:
        page = fetch(u)
        ev = event_of(title_of(page), page, listing)
        if not ev or '結果' not in title_of(page):
            print('大会の日か回が分からない（入れない）', u, title_of(page))
            continue
        if ev[0] in old and not given:
            print('もう入っている', ev, u)
            continue
        rows = parse(lines(page))
        print(ev, len(rows), '試合', u)
        if dry:
            for r in rows:
                print('  ', *r, sep=' | ')
        if rows:
            got.append(({'sb_id': ev[0].replace('-', ''), 'date': ev[0], 'name': ev[1], 'venue': ev[2], 'url': u}, rows))
    if dry or not got:
        return
    T.OUT = os.path.join(ROOT, 'data', 'mh_toikatsu')
    rows_of = lambda rows: [tuple(str(c) for c in r) for r in rows]   # noqa: E731
    T.save([(e, [{'match_no': r[0], 'label': '', 'title': r[1], 'fighter1': r[2], 'gym1': r[3], 'fighter2': r[4], 'gym2': r[5], 'winner': r[6], 'method': r[7],
                  'round': r[8], 'time': r[9], 'video': '', 'rule': r[10]} for r in rows_of(rows)]) for e, rows in got])
    # はじめて出る選手を分ける
    known = {r[i] for r in read('gap_bouts', 'bouts.tsv') if len(r) > 7 for i, g in ((4, 5), (6, 7)) if r[g].startswith('トイカツ道場 ')}
    known |= {r[0] for r in read('split_person.tsv') if len(r) > 1 and 'トイカツ道場' in r[1]}
    new = sorted({r[i] for _, rows in got for r in rows for i in (2, 4)} - known)
    if new:
        with open(os.path.join(ROOT, 'data', 'split_person.tsv'), 'a', encoding='utf-8') as h:
            for n in new:
                h.write(n + '\tトイカツ道場\tトイカツファイト（トイカツ道場の会員の大会）の選手。同じ名前のほかの選手と同じ人か確かめられないので分けておく（自動。fetchers/toikatsu.py）\n')
        print('分けた選手', len(new))


if __name__ == '__main__':
    main()
