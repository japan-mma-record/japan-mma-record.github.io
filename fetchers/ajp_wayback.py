"""AJP（UAEJJF）の公式の結果ページ（ajptour.com・events.uaejjf.org・uaejjf.org。web.archive.org に残る）から、入賞者を data/podium.tsv に入れる（作業4 2026-12-17）

使い方: python3 fetchers/ajp_wayback.py japan  <html のフォルダ>...  … 日本の大会（JAPAN）：1〜3位の全員
        python3 fetchers/ajp_wayback.py world  <html のフォルダ>...  … 海外の大会：国が日本の選手だけ
--save を付けると data/podium.tsv を書き換える。付けないと、合った数と合わなかった行だけを出す。
html は textdump.yml（links=html、delay=9 以上。速いと 429 で止められる）で取る。ファイル名に event_<番号>_results か ajaxResults_<番号> が入っていること。
日本の大会では、前から入っていた記事の漢字・カタカナの名前を、同じ区分・同じ順位で読みが合う人（AUTO）だけ公式の行に移す。合わない行は標準出力に出して、手で PAIRS に書く。
"""
import collections
import csv
import difflib
import glob
import gzip
import html
import os
import re
import sys
import unicodedata
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import divja  # noqa: E402
POD = os.path.join(os.path.dirname(HERE), 'data', 'podium.tsv')
COLS = ['promotion', 'date', 'event_name_ja', 'division', 'place', 'name_ja', 'name_en', 'team', 'source_url', 'venue', 'entrants']


def clean(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def parse(t):
    """[(区分, 順位, 名前, 国, 所属)]。新しい形（ajptour.com・events.uaejjf.org）と、2017年までの形（uaejjf.org の表）"""
    out = []
    for blk in re.split(r'<div class="result ', t)[1:]:
        m = re.search(r'(?s)<h2[^>]*>(.*?)</h2>', blk)
        if not m:
            continue
        for it in re.split(r'<div class="place-wrapper', blk)[1:]:
            p = re.search(r'class="place[^"]*">\s*(\d+)', it)
            n = re.search(r'(?s)<h3 class="name">(.*?)</h3>', it)
            c = re.search(r'(?s)class="club">(.*?)</span>', it)
            if not (p and n):
                continue
            fl = re.search(r'flag-icon-([a-z]{2})', n[1])
            out.append((clean(m[1]), p[1], clean(re.sub(r'(?s)<small.*?</small>', '', n[1])), fl[1] if fl else '', clean(c[1]) if c else ''))
    if not out:
        for blk in re.split(r'(?=<th colspan)', t)[1:]:
            d = clean(re.search(r'(?s)<th colspan[^>]*>(.*?)</th>', blk)[1])
            for tr in re.findall(r'(?s)<tr>(.*?)</tr>', blk):
                td = [clean(x) for x in re.findall(r'(?s)<td[^>]*>(.*?)</td>', tr)]
                if len(td) >= 4 and re.match(r'([123])(st|nd|rd)?$', td[0]):
                    out.append((d, td[0][0], td[1].title() if td[1].islower() else td[1], {'JPN': 'jp'}.get(td[3], td[3].lower()), td[2].title() if td[2].islower() else td[2]))
    seen, res = set(), []
    for r in out:
        if r[2] and not re.match(r'(?i)(unknown user|anv[aä]ndare|deleted)', r[2]) and r not in seen:
            seen.add(r)
            res.append(r)
    return res


def title(t):
    m = re.search(r'(?s)<title>(.*?)</title>', t)
    return re.sub(r'^Results?,? ?(- )?|\s+- (Abu Dhabi Jiu Jitsu Pro|AJP Tour|UAE Jiu Jitsu Federation|Smoothcomp).*$', '', clean(m[1])) if m else ''


BELT = [('white', '白'), ('gr[ea]y', '灰'), ('yellow', '黄'), ('orange', 'オレンジ'), ('green', '緑'), ('blue', '青'), ('purple', '紫'), ('brown', '茶'), ('black', '黒')]
KIDS = [(r'kids ?(\d)', 'キッズ'), ('infant', 'インファント'), ('junior', 'ジュニア'), ('teen', 'ティーン'), (r'boys|girls|kids', '')]


def div(raw):
    """公式の区分 → このサイトの書き方（アダルト黒帯 62kg・女子アダルト茶/黒帯 70kg・キッズ（インファント）白帯 34kg）"""
    s = raw.lower()
    nogi = 'ノーギ ' if re.search(r'no[- ]?gi', s) else ''
    if re.search(r'para ?jiu|^special', s):
        m = re.search(r'class\s+([a-z0-9](?:[-/][a-z0-9]+)*)( \d)?', s)
        n = re.search(r'#(\d)', s)
        return nogi + 'パラ柔術' + (' クラス' + ('O' if m[1] == '0' else m[1].upper()) + (m[2] or '') if m else ' ' + n[1] if n else '') + (' ジュブナイル' if 'juvenile' in s else '')
    fem = '女子' if re.search(r'\b(female|women|girls|ladies)', s) else ''
    if s.startswith('legends'):
        w = re.search(r'(light|middle|heavy) ?weight', s)
        return nogi + 'レジェンド' + ('黒帯' if 'black' in s else '') + (' ' + {'light': 'ライト級', 'middle': 'ミドル級', 'heavy': 'ヘビー級'}[w[1]] if w else '')
    age = ''
    m = re.search(r'master ?(\d)', s)
    if m:
        age = 'マスター' + m[1]
    elif 'master' in s:
        age = 'マスター'
    elif 'juvenile' in s:
        age = 'ジュブナイル'
    elif 'adult' in s or 'amateur' in s or 'professional' in s:
        age = 'アダルト'
    else:
        for r, j in KIDS:
            m = re.search(r, s)
            if m:
                j = j + (m[1] if m.groups() and m[1] else '')
                age = 'キッズ' + (f'（{j}）' if j and j != 'キッズ' else '')
                break
    b = [j for r, j in BELT if re.search(r'\b' + r + r'\b', s)]
    w = re.search(r'([+-]?)\s*(\d+(?:\.\d+)?)\s*kg', s)
    wt = ' オープンクラス' if re.search(r'open|absolute', s) else ''
    if not wt and w:
        wt = ' ' + (f'{w[2]}kg超' if w[1] == '+' or re.search(r'over ' + re.escape(w[2]), s) else f'{w[2]}kg')
    if not wt and w is None and re.search(r'\d', s.split('/')[-1]):
        wt = ''
    return nogi + fem + age + ('/'.join(b) + '帯' if b else '') + wt


def canon(d):
    """突き合わせ用：（ノーギ, 女子, 年代, 帯, 体重の数字 か 'open' か ''）"""
    d = unicodedata.normalize('NFKC', divja.div_ja(d))
    m = re.search(r'(\d+(?:\.\d+)?) ?kg', d)
    w = 'open' if re.search(r'オープン|無差別', d) else (m[1] if m else '')
    a = re.search(r'マスター\d?|ジュブナイル|キッズ|パラ', d)
    return ('ノーギ' in d, '女子' in d, a[0] if a else 'アダルト', frozenset(x for x in ('白', '灰', '黄', '緑', '青', '紫', '茶', '黒') if x in d), w)


_K = None


def roma(s):
    global _K
    if _K is None:
        import pykakasi
        _K = pykakasi.kakasi()
    return ' '.join(x['hepburn'] for x in _K.convert(s))


def rn(s):
    s = unicodedata.normalize('NFD', s.lower())
    s = re.sub(r'[^a-z ]', '', ''.join(c for c in s if not unicodedata.combining(c)))
    for a, b in (('ou', 'o'), ('oh', 'o'), ('oo', 'o'), ('uu', 'u'), ('tsu', 'tu'), ('shi', 'si'), ('chi', 'ti'), ('sh', 's'), ('ch', 't'), ('j', 'z'), ('l', 'r'), ('v', 'b'), ('fu', 'hu'), ('ph', 'f'), ('c', 'k'), ('th', 't'), ('kk', 'k'), ('tt', 't'), ('ss', 's'), ('y', 'i')):
        s = s.replace(a, b)
    return s


def sim(ja, en):
    """漢字・カタカナの名前の読みと、ローマ字の名前の近さ（姓・名の順は問わない）"""
    a = rn(roma(re.sub(r'[・･=＝]', ' ', ja))).replace(' ', '')
    w = rn(en).split()
    c = [''.join(w), ''.join(w[::-1]), ''.join(w[-1:] + w[:-1])] + ([w[0] + w[-1], w[-1] + w[0]] if len(w) > 2 else [])
    return max([difflib.SequenceMatcher(None, a, x).ratio() for x in c] or [0])


def read(p):
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE))


def load(f):
    b = open(f, 'rb').read()
    return (gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b).decode('utf-8', 'replace')


def pages(dirs):
    """{大会の番号: (題, 入賞, もとの住所)}。同じ大会が2つあれば入賞の多い方"""
    out = {}
    for d in dirs:
        for f in sorted(glob.glob(os.path.join(d, '*'))):
            m = re.search(r'web_(\d+)id_(https?)_+(.*?)_(?:80_)?((?:[a-z]{2}(?:_[A-Z]{2})?_)?event_(\d+)_results|event_ajaxResults_(\d+))', f)
            if not m:
                continue
            t = load(f)
            r = parse(t)
            h = m[3].replace('_', '.')
            host = {'ajptour.com': 'a', 'events.uaejjf.org': 'a'}.get(h, 'u' if m[6] else 's')
            k = host + (m[5] or m[6])
            path = 'event/ajaxResults/' + m[6] if m[6] else re.sub(r'^([a-z]{2}(?:_[A-Z]{2})?)_event', r'\1/event', m[4]).replace('event_', 'event/').replace('_results', '/results')
            if r and len(r) > len(out.get(k, ('', [], ''))[1]):
                out[k] = (title(t), r, f'https://{h}/{path}', t)
    return out
