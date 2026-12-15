"""ジムの大会結果のページ（漢字の名前）と、公式結果（ローマ字の名前）を突き合わせて、data/en_links_manual.tsv に足す候補を出す。（作業D 13回目 2026-12-16）

ASJJF・SJJJF・SJJIF の公式結果はローマ字の名前だけだが、ジムのブログの大会結果は漢字で「帯・年齢・階級・順位」まで書いてあることが多い。
同じ大会（日付が2日以内）・同じ区分・同じ順位・同じジムの入賞者が1人だけで、名字の読みも合うときだけ「同じ人」とする。

使い方（先に python3 build.py。pip install pykakasi）:
  1. .github/workflows/textdump.yml を links=html で動かし、ジムの WordPress の記事（wp-json/wp/v2/posts?search=ASJJF&per_page=100&
     _fields=id,date,link,title,content）を取って、出た tar.gz をフォルダに開く。
  2. python3 fetchers/gym_links.py <フォルダ> <ファイル名に入っている語> '<公式の所属の正規表現>'
     例: python3 fetchers/gym_links.py /tmp/d10 splash 'splash|スプラッシュ'
  → 標準出力に en_links_manual.tsv の形の行（もうつながっている人は出ない）。見て確かめてから足し、fetchers/en_links.py → build.py。
     標準エラーに、公式の結果に見つからなかった入賞（大会の入賞者が一部だけのときは足す候補）。
"""
import collections, csv, datetime, difflib, glob, html, json, os, re, sys, unicodedata
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import divja
NM = re.compile(r'^[・■●▼◆\s]*([一-龥ぁ-んァ-ヶ々ー]{1,8})[ 　]+([一-龥ぁ-んァ-ヶ々ー]{1,8}?)(?:[ 　]*選手)?\s*[:：]?((?:\s.*)?)$')
PLR = re.compile(r'(準優勝|優勝|第?[123]位)')
BAD = re.compile('道場|大会|柔術|部門|入賞|選手権|スケジュール|会場|日時|開催|一般|キッズ|アダルト|マスター|ジュ|級|帯|クラス|ティーン|ユース|教則|セミナー|チーム|優勝|初戦|敗退|女子|男子|公式|結果|武道館')


def canon(d):
    """区分 → (女子か, 帯, 年齢, 階級, ノーギか)"""
    d = d.replace('ジュヴ', 'ジュブ').replace('ガーデン', 'ガーテン')
    ng = bool(re.search('NO-?GI|ノーギ', d, re.I))
    d = re.sub(r'NO-?GI|ノーギ', '', d, flags=re.I)
    b = (re.search('(白|灰|黄|橙|オレンジ|緑|青|紫|茶|黒)', d) or [''])[0].replace('橙', 'オレンジ')
    m = re.search(r'マスター\s*(\d+)', d)
    if m:
        n = int(m[1])
        a = 'マスター%d' % (n if n < 10 else divja.MAGE.get(n, 0))
    else:
        m = re.search(r'(?:キッズ|KIDS)\s*(\d)|アダルト|ジュブナイル|プレティーン|ジュニアティーン|ティーン|ユース|キンダーガーテン|トドラー|シニア\d?|マスター', d, re.I)
        a = ('キッズ' + m[1] if m[1] else m[0]) if m else ''
    w = next((k for k, p in divja.JWT if re.search(p, d)), '')
    return ('女' in d, b, a, w, ng)


def parse(txt):
    """記事の文字 → [(日付, '姓 名', 区分, 順位)]"""
    out, date, name, buf, last = [], None, None, '', ''
    for ln in unicodedata.normalize('NFKC', txt).split('\n'):
        ln = ln.strip()
        m = re.search(r'(20\d\d)\s*[年/.]\s*(\d{1,2})\s*[月/.]\s*(\d{1,2})', ln) or re.search(r'令和(\d+)年(\d+)月(\d+)日', ln)
        if m:
            y = int(m[1]) + (2018 if int(m[1]) < 100 else 0)
            try:
                date = datetime.date(y, int(m[2]), int(m[3]))
            except ValueError:
                pass
            name, buf = None, ''
            continue
        m = NM.match(ln)
        if m and not BAD.search(m[1] + m[2]):
            name, buf, last, ln = m[1] + ' ' + m[2], '', '', m[3] or ''
        if not name or not date:
            continue
        pos = 0
        for q in PLR.finditer(ln):
            d = buf + ' ' + ln[pos:q.start()]
            pos, buf = q.end(), ''
            c = canon(d)
            if last:   # 「白帯マスター3フェザー級 優勝／オープンクラス 3位」の後ろは、帯・年齢を前から
                k = canon(last)
                c = (c[0] or k[0], c[1] or k[1], c[2] or k[2], c[3], c[4])
            if canon(d)[1] and (not last or canon(d)[2]):
                last = d
            out.append((date, name, c, {'優': '1', '準': '2'}.get(q[0][0]) or re.sub(r'\D', '', q[0])))
        buf = '' if re.search('敗退|欠場|・|。', ln[pos:]) else (buf + ' ' + ln[pos:])[-60:]
    return out


def main():
    d, key, gym = sys.argv[1:4]
    import pykakasi
    K = pykakasi.kakasi()
    rom = lambda h: ''.join(x['hepburn'] for x in K.convert(h))
    KR = {r['kanji']: r['readings'].split() for r in csv.DictReader(open(os.path.join(HERE, 'data', 'kanji_readings.tsv'), encoding='utf-8'), delimiter='\t')}

    def nz(s):
        s = re.sub(r'(.)\1', r'\1', re.sub('ou|oo|oh', 'o', s.lower()))
        for a, b in (('sy', 'sh'), ('ty', 'ch'), ('zy', 'j'), ('jy', 'j'), ('si', 'shi'), ('hu', 'fu'), ('tu', 'tsu'), ('mb', 'nb'), ('l', 'r')):
            s = s.replace(a, b)
        return s.replace('shhi', 'shi').replace('ttsu', 'tsu')

    def same_sei(sei, en):
        t = [nz(x) for x in re.findall('[a-z]+', unicodedata.normalize('NFKD', en).encode('ascii', 'ignore').decode().lower())]
        return max((difflib.SequenceMatcher(None, nz(rom(sei)), x).ratio() for x in t), default=0) >= .8 or any(
            x.startswith(nz(k)) for k in KR.get(sei[0], ()) if len(k) >= 3 for x in t)
    GY = re.compile(gym, re.I)
    day = collections.defaultdict(list)
    for e in json.load(open(os.path.join(HERE, '_site', 'data', 'events.json'), encoding='utf-8')):
        if e[2] in ('asjjf', 'sjjjf', 'sjjif', 'jjfj') and len(e[1]) == 10:
            day[e[1]].append(e)
    have = {(r['name_en'], re.sub(r'\s', '', r['name_ja'])) for r in csv.DictReader(open(os.path.join(HERE, 'data', 'en_links.tsv'), encoding='utf-8'), delimiter='\t')}
    posts = {}
    for f in glob.glob(os.path.join(d, f'*{key}*')):
        t = open(f, encoding='utf-8', errors='replace').read()
        if t[:1] == '[':
            for p in json.loads(t):
                posts[p['link']] = re.sub(r'\n+', '\n', html.unescape(re.sub(r'<[^>]+>', '\n', p['title']['rendered'] + '\n' + p['content']['rendered'])))
    link = collections.defaultdict(lambda: collections.defaultdict(list))
    for u, t in posts.items():
        for D, nm, c, pl in parse(t):
            evs = [e for k in range(-2, 3) for e in day.get((D + datetime.timedelta(k)).isoformat(), [])]
            hit = {}
            found = False
            for e in evs:
                P = os.path.join(HERE, '_site', 'pd', e[0] + '.json')
                eng = 'nogi' in re.sub('[^a-z]', '', e[3].lower()) or 'ノーギ' in e[3]
                for x in json.load(open(P, encoding='utf-8')) if os.path.exists(P) else []:
                    k = canon(x[0])
                    if x[1] == pl and k[:4] == c[:4] and (eng or k[4]) == c[4]:
                        found = found or re.sub(r'\s', '', x[2]) == nm.replace(' ', '')
                        if GY.search(x[3] or ''):
                            hit[x[5]] = x[2]
            if found:
                continue
            if len(hit) == 1:
                en = next(iter(hit.values()))
                if not re.search('[ぁ-んァ-ヶ一-龥]|\\.\\.', en) and same_sei(nm.split(' ')[0], en):
                    link[re.sub(r'\s+', ' ', en).strip()][nm.replace(' ', '')].append(u)
            elif not hit and evs and c[3]:
                print('結果に無い', D, nm, c, pl, [(e[0], e[3]) for e in evs][:3], u, file=sys.stderr)
    for en, v in link.items():
        ja, us = next(iter(v.items()))
        if len(v) == 1 and (en, ja) not in have:
            print(f'{en}\t{gym}\t{ja}\t同じ人（ジムの大会結果のページの漢字の名前と、公式結果の同じ大会・区分・順位・所属。名字の読みも同じ）{us[0]}')


if __name__ == '__main__':
    main()
