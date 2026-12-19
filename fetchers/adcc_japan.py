"""ADCC の公式サイト（adcombat.com）の大会結果から、日本で開かれた ADCC JAPAN の大会の入賞者を自動で取り込む（作業F 2026-12-16）。
年明けから Claude が手で入れなくなるので、GitHub Actions（adcc_japan.yml）で毎週動かす。

やること：
  1. 公式の結果の一覧（https://adcombat.com/adcc-events/results/ と page/2〜3）から、「Organized By: ADCC JAPAN」か会場の国が Japan の大会を探す。
     大会のページの日付がまだ来ていないもの（次の大会の案内）は読まない。
  2. 大会のページの「OFFICIAL RESULTS」から、区分（MEN MASTERS BEGINNERS +35: -76KG など）と、その下の「名前, 国, 所属」を1・2・3位の順に読む
     （公式のページは順位の番号を書かず、上から1位・2位・3位の順に並べている）。4人目からは入れない。
     国が書かれていない行・区分の書き方が分からないものは入れない（推測しない）。
  3. 同じ日付の ADCC の入賞者が data/podium.tsv（手で入れた分）・data/auto/btbrasil_local/（ブラジルブログ）にあれば、その大会名を使い、
     そこに無い区分だけを足す（日本語の名前のある方を優先する）。
  4. data/auto/adcc_japan/podium.tsv（data/podium.tsv と同じ列。名前はローマ字）に書く。漢字は build.py と data/en_links.tsv が、
     このサイトの選手と名前・所属が合うときだけつなぐ。入賞者が1人も読めない大会は書かず、次の回にまた読む。
使い方: python3 fetchers/adcc_japan.py [大会のページの住所 …]   （--dry なら書かずに表示する）
"""
import csv
import datetime
import html as H
import os
import re
import sys
import time
import unicodedata
import urllib.error

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from common import fetch as _fetch   # noqa: E402


class Refused(Exception):
    pass


def fetch(url):
    """公式サイトに断られた（403・429）ページは取り直さず、警告を出して飛ばす（作業1 2026-12-20。12-19 に 403 で止まったため）。"""
    try:
        t = _fetch(url, tries=1)
        if 'Organized By' not in t and re.search(r'リクエストが確認されるまで|少々お待ちください|Just a moment|challenge-platform|cf-chl', t):
            # 12-20 からは 403 でなく「確認されるまでお待ちください」のページ（ロボットの確かめ）が返る。これも断られたとみなす
            print('::warning::公式サイトがロボットの確かめのページを返した（断られた）ので飛ばす:', url)
            raise Refused(url)
        return t
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            print(f'::warning::公式サイトに断られた（HTTP {e.code}）ので飛ばす:', url)
            raise Refused(url)
        time.sleep(10)
        return _fetch(url, tries=2)

ROOT = os.path.dirname(here)
OUT = os.path.join(ROOT, 'data', 'auto', 'adcc_japan', 'podium.tsv')
LIST = ['https://adcombat.com/adcc-events/results/', 'https://adcombat.com/adcc-events/results/page/2/', 'https://adcombat.com/adcc-events/results/page/3/']
COLS = ['promotion', 'date', 'event_name_ja', 'division', 'place', 'name_ja', 'name_en', 'team', 'source_url', 'venue', 'entrants']
MON = {m: i + 1 for i, m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())}
LAND = ('Japan|South Korea|Korea|China|Taiwan|Hong Kong|Macau|Mongolia|Philippines|Thailand|Vietnam|Singapore|Malaysia|Indonesia|India|Nepal|Sri Lanka|'
        'United States|USA|Guam|Canada|Mexico|Brazil|Peru|Chile|Colombia|Argentina|Paraguay|Uruguay|Bolivia|Venezuela|Ecuador|Cuba|Jamaica|Puerto Rico|'
        'United Kingdom|England|Scotland|Wales|Ireland|France|Germany|Italy|Spain|Portugal|Netherlands|Belgium|Switzerland|Austria|Sweden|Norway|Finland|'
        'Denmark|Iceland|Poland|Czech Republic|Czechia|Slovakia|Hungary|Romania|Bulgaria|Greece|Croatia|Serbia|Slovenia|Ukraine|Russia|Belarus|Lithuania|Latvia|'
        'Estonia|Georgia|Armenia|Azerbaijan|Kazakhstan|Uzbekistan|Kyrgyzstan|Turkey|Iran|Iraq|Israel|Lebanon|Jordan|Saudi Arabia|United Arab Emirates|UAE|Kuwait|'
        'Qatar|Bahrain|Egypt|Morocco|Tunisia|Algeria|Nigeria|Ghana|Cameroon|South Africa|Australia|New Zealand|Fiji|Samoa|Tonga|Afghanistan|Pakistan|Bangladesh|Myanmar|Cambodia|Laos')


def nfkc(s):
    s = unicodedata.normalize('NFKC', s).replace('–', '-').replace('—', '-').replace('−', '-').replace('’', "'")
    return re.sub(r'\s+', ' ', s).strip()


def plain(s):
    s = re.sub(r'(?s)<!--.*?-->|<(script|style)\b.*?</\1>', ' ', s)
    s = re.sub(r'(?i)<br\s*/?>|</?(p|div|li|h\d|tr|td|dl|dd|dt|ul|ol|section|article)\b[^>]*>', '\n', s)
    return [x for x in (nfkc(H.unescape(y)) for y in re.sub(r'<[^>]+>', '', s).split('\n')) if x]


def division(s):
    """公式の区分の見出し → 今のサイトの書き方。分からなければ None"""
    t = nfkc(s).upper()
    sex = '女子' if re.search(r'\b(WOMEN|GIRLS|FEMALE)\b', t) else '男子' if re.search(r'\b(MEN|BOYS|MALE)\b', t) else ''
    if not sex:
        return None
    lv = 'ビギナー' if 'BEGINNER' in t else 'インターミディエイト' if 'INTERMEDIATE' in t else 'プロフェッショナル' if 'PROFESSIONAL' in t else ''
    age = re.search(r'(\d+)\s*-\s*(\d+)\s*(YRS|YEARS)', t)
    ag = f'{age[1]}〜{age[2]}歳' if age else '35歳以上' if re.search(r'MASTERS?\b|\+\s*35\b', t) else ''
    if not lv and not age:
        return None
    u = re.sub(r'\+\s*35\b|\d+\s*-\s*\d+\s*(YRS|YEARS)', '', t)
    if re.search(r'ABSOLUTE|OPEN\s*(WEIGHT|CLASS)', u):
        w = '体重無制限'
    else:
        m = re.search(r'([-+])\s*\+?\s*(\d+(?:\.\d+)?)\s*KG', u)
        if not m:
            return None
        sg = '+' if re.search(r'\+\s*' + re.escape(m[2]), u) else m[1]
        w = f'{sg}{m[2]}kg'
        if lv == 'プロフェッショナル' and m[2] == '9':
            w += '（公式の表記のまま）'   # -65.9kg の書き間違いらしいが、直さない
    return ' '.join(x for x in (sex, ag, lv, w) if x)


def person(s):
    """「Ryo Horikawa Japan, Carpe Diem Ashiya」「Mikihiro Morikawa, Japan, Paraestra Tenma」→ (名前, 所属)。国が無ければ None"""
    m = re.match(r'^(.+?)\s*,?\s+(' + LAND + r')\s*(?:,\s*(.*))?$', s) or re.match(r'^(.+?)\s*,\s*(' + LAND + r')\s*(.*)$', s)
    if not m or len(m[1]) > 60:
        return None
    return m[1].strip(' ,'), (m[3] or '').strip(' ,')


def listing(page):
    """結果の一覧 → [大会のページの住所]（日本の大会だけ。主催か会場で見分ける）"""
    out = []
    u = re.findall(r'href="(https://adcombat\.com/adcc-events/(?!results/|page/)[a-z0-9-]+/)"', page)
    for x in dict.fromkeys(u):
        for m in re.finditer(re.escape(x), page):
            seg = page[max(0, m.start() - 200):m.end() + 2500]
            nxt = re.search(r'href="https://adcombat\.com/adcc-events/(?!' + re.escape(x.split('/')[-2]) + r'/)[a-z0-9-]+/"', seg[200:])
            seg = seg[200:200 + nxt.start()] if nxt else seg[200:]
            if re.search(r'Organized By:\s*(<[^>]+>\s*)*ADCC JAPAN|,\s*(<[^>]+>\s*)*Japan\b', seg) or re.search(r'-japan-', x):
                out.append(x)
                break
    return out


def parse(page):
    """大会のページ → (日付, 大会名, 会場, [(区分, 順位, 名前, 所属)])"""
    L = plain(page)
    i = next((k for k, x in enumerate(L) if x == 'Past Events & Results'), 0)
    L = L[i:]
    date = name = venue = ''
    for k in range(len(L) - 3):
        if L[k] in MON and re.fullmatch(r'\d{1,2}', L[k + 1]) and re.fullmatch(r'20\d\d', L[k + 2]):
            date, name = '%s-%02d-%02d' % (L[k + 2], MON[L[k]], int(L[k + 1])), L[k + 3].replace(' - ', ' – ')
            break
    o = next((k for k, x in enumerate(L) if x.startswith('Organized By')), None)
    if o is not None and o + 1 < len(L):
        venue = L[o + 1].split(',')[0].strip()
    japan = o is not None and bool(re.search(r'ADCC JAPAN', L[o]) or any(re.fullmatch(r'Japan', x) or x.endswith(', Japan') for x in L[o + 1:o + 3]))
    rows, div, n, seen = [], None, 0, set()
    s = next((k for k, x in enumerate(L) if x == 'OFFICIAL RESULTS'), None)
    if s is None or not japan:
        return date, name, venue, []
    for x in L[s + 1:]:
        if re.match(r'(BEST TEAM|ORGANIZER|PHOTOS|TEAMS?\b|REFEREES|« Previous|About ADCC)', x):
            break
        if re.search(r'\b(WO)?MEN\b|\bBOYS\b|\bGIRLS\b|\b(FE)?MALE\b', x) and x.upper() == x:
            div, n = division(x), 0
            if div in seen:   # 同じ区分が2回ある（どちらが正しいか分からない）ときは後ろを入れない
                div = None
            seen.add(div)
            continue
        n += 1
        p = person(x)
        if div and n <= 3 and p:
            rows.append((div, str(n), p[0], p[1]))
    return date, name, venue, rows


def same(a, b):
    """同じ区分か（公式の書き間違い「-9kg」は -65.9kg、子どもの区分はビギナーなどの級の書かれていないものも同じとみる）"""
    def k(d):
        d = d.replace(' -9kg（公式の表記のまま）', ' -65.9kg')
        return re.sub(r'(?<=歳) (ビギナー|インターミディエイト)', '', d) if '歳 ' in d and '以上' not in d and loose else d
    loose = not all(re.search('ビギナー|インターミディエイト', x) for x in (a, b))
    return k(a) == k(b)


def read(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))


def main():
    dry = '--dry' in sys.argv
    urls = [a for a in sys.argv[1:] if a.startswith('http')]
    if not urls:
        ok = refused = 0
        for u in LIST:
            t = ''
            for k in range(3):   # ときどき中身の無いページが返るので、読み直す（断られたときは読み直さない）
                try:
                    t = fetch(u)
                except Refused:
                    refused += 1
                    t = ''
                    break
                if 'Organized By' in t:
                    break
                time.sleep(15)
            ok += 'Organized By' in t
            if 'Organized By' not in t:
                print('一覧が読めない:', u, len(t), repr(re.sub(r'\s+', ' ', ' '.join(plain(t)))[:300]))
            urls += [x for x in listing(t) if x not in urls]
        if not ok and refused:
            print('::warning::公式の結果の一覧が全部断られた。今回は何もしない（次の回にまた読む）')
            return
        if not ok:
            sys.exit('公式の結果の一覧が読めない（ページの書き方が変わったかもしれない）')
    print('日本の大会のページ:', len(urls))
    other = {}
    for r in read(os.path.join(ROOT, 'data', 'podium.tsv')) + read(os.path.join(ROOT, 'data', 'auto', 'btbrasil_local', 'podium.tsv')):
        if r['promotion'] == 'adcc':
            other.setdefault(r['date'], []).append(r)
    old = read(OUT)
    today = (datetime.datetime.utcnow() + datetime.timedelta(hours=9)).strftime('%Y-%m-%d')
    for u in urls:
        try:
            page = fetch(u)
        except Refused:
            continue   # 前に書いた分はそのまま残す
        date, name, venue, rows = parse(page)
        print(date, name, venue, '入賞', len(rows), u)
        if not rows or not date or date > today:
            continue
        old = [r for r in old if r['source_url'] != u]
        old += [dict(zip(COLS, ['adcc', date, name, d, pl, '', n, '' if re.fullmatch(r'(?i)none|n/?a|independent|-', t) else t, u, venue, ''])) for d, pl, n, t in rows]
    out = []
    for r in old:   # 手で入れた分・ブラジルブログにある区分は入れない。大会名・会場はそちらに合わせる
        o = other.get(r['date'])
        if o:
            if any(same(x['division'], r['division']) for x in o):
                continue
            r['event_name_ja'], r['venue'] = o[0]['event_name_ja'], o[0]['venue'] or r['venue']
        out.append(r)
    out.sort(key=lambda r: r['date'])   # 同じ大会の中は公式の順
    if dry:
        for r in out:
            print('\t'.join(r[c] for c in COLS))
        return
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        f.write('\t'.join(COLS) + '\n')
        for r in out:
            f.write('\t'.join(re.sub(r'[\t\n]', ' ', r[c] or '') for c in COLS) + '\n')
    print('書いた入賞:', len(out))


if __name__ == '__main__':
    main()
