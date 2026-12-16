"""BJJ Heroes（www.bjjheroes.com）の選手のページの戦績表から、IBJJF・ADCC 予選・アブダビ系の大会の黒帯の試合を足す（作業G 2026-12-16）。
毎週自動（.github/workflows/bjjheroes.yml）。2026年12月16日に全2,906記事（約6万5千試合）を読んで、日本の選手の試合と日本の大会の試合を
data/bjj_reports/ に入れた。ここで読むのは、そのあとに書き足された分（去年と今年の試合）だけ。

読み方：サイトの WordPress の一覧（wp-json/wp/v2/posts?orderby=modified）で、新しく直された記事の本文を100件ずつ PAGES ページ取る（robots.txt は管理画面だけを断っている）。
  戦績表の列は「番号・相手・W/L・決まり手・大会の略称・階級・回戦・年」。相手の名前は2回続けて書かれていることがある。
入れる試合：
  - 選手の片方が data/bjjheroes/names.tsv の「日本」の人（名前の漢字を確かめた選手だけ）のもの。日本の大会（Asian・Japanese National）は外国の選手どうしも入れる。
  - 名前が names.tsv に無い日本の選手は、data/en_links.tsv でローマ字が1人だけに決まり、その人が黒帯の一覧（data/bjj_blackbelts.tsv）にいるときだけ漢字にする。決まらない人はローマ字のまま。
  - 大会は、入賞者のある大会（data/podium.tsv・data/auto/ibjjf_gs/podium.tsv）か、試合のもう入っている大会の中から、年と名前で1つに決まるものだけ。決まらない試合は入れない（画面に出すだけ）。
  - 同じ大会に同じ2人の試合がもうあれば入れない。同じ階級の同じ回戦に同じ人が2回出てくるもの・勝ち抜きで2回負けているものも入れない。
書く所：data/auto/bjjheroes/（events・bouts・mats。data/bjj_reports と同じ形で build.py が読む）。前の回の試合は消さずに足すだけ。
手で試す：BJJHEROES_DIR=<wp-json を保存したフォルダ> python3 fetchers/bjjheroes.py --dry（BJJHEROES_SINCE=<年> で、その年からの試合を全部見る）
"""
import collections
import csv
import datetime
import difflib
import glob
import hashlib
import html
import json
import os
import re
import sys
import unicodedata
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
DATA = os.path.join(ROOT, 'data')
OUT = os.path.join(DATA, 'auto', 'bjjheroes')
PAGES = 5
EV = ['event_id', 'promotion', 'date', 'name', 'venue', 'sources']
BO = ['event_id', 'match_no', 'fighter1_id', 'fighter1', 'fighter2_id', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'note', 'rule']
MA = ['date', 'fighter1', 'fighter2', 'division', 'label']

# 大会の略称 → （サイトの大会名の形, ノーギか）
COMP = [
    (r'^World Champ\.?$', r'^World (IBJJF )?Jiu-Jitsu', 0), (r'^(NoGi Worlds?|World NoGi|No Gi Worlds)$', r'^World .*No[- ]Gi', 1),
    (r'^(Pan American|Pan Champ\.?)$', r'^Pan (IBJJF )?Jiu-Jitsu', 0), (r'^(European Open|European|European Champ)$', r'^European', 0),
    (r'^Euro(pean)? (NoGi|NOGI|NG)$', r'^European', 1), (r'^(NoGi Pan|Pan NoGi)$', r'^Pan (IBJJF )?Jiu-Jitsu', 1), (r'^Brasileiro$', r'^Campeonato Brasileiro de Jiu-Jitsu|^Campeonato Brasileiro IBJJF', 0),
    (r'^(Asian Open|Asian Champ)$', r'^Asian (Jiu-Jitsu )?IBJJF|^Asian Jiu-Jitsu', 0), (r'^Japan(ese)? Nat.*$', r'^Japanese National', 0),
    (r'^American Nat(s|\.)$', r'^American National', 0), (r'^American N(GN|NG)$', r'^American National', 1),
    (r'^Pan Pac(ific)?$', r'^Pan Pacific', 0), (r'^Pan Pac(ific)? (NoGi|NG)$', r'^Pan Pacific', 1),
    (r'^ADCC (AO Trials|AOT 2|Trials AO|AUS Trials|AU TRL|Asia Trials)$', r'^ADCC アジア', 0),
    (r'^World Pro\.?$|^AJP World Pro$', r'^アブダビ・ワールドプロ柔術 20', 0), (r'^(ADGS|Grand Slam) TYO$', r'^アブダビグランドスラム東京', 0),
]
# IBJJF の都市ごとのオープン（「LA Winter O」「Houston FNGO」など）の略称
CITY = {'NY': 'New York', 'NYC': 'New York', 'SD': 'San Diego', 'SDiego': 'San Diego', 'SP': 'São Paulo', 'LA': 'Los Angeles', 'OC': 'Orange County', 'OCounty': 'Orange County', 'SJose': 'San Jose', 'S Jose': 'San Jose',
        'N. Haven': 'New Haven', 'NHaven': 'New Haven', 'NJersey': 'New Jersey', 'NOrleans': 'New Orleans', 'N. Orleans': 'New Orleans', 'Rio': 'Rio de Janeiro', 'Sacramento': 'Sacramento'}
OPEN = re.compile(r'^(.+?) ?(Winter|Spring|Summer|Fall|WI?|SP|SO?M|F)? ?(NGO?|No ?Gi Open|Open|O)$')
SEASON = {'W': 'Winter', 'WI': 'Winter', 'SP': 'Spring', 'SM': 'Summer', 'SOM': 'Summer', 'F': 'Fall'}
JAPAN = re.compile(r'^(Asian|Japanese National|アブダビグランドスラム東京)')
STAGE = {'F': '決勝', 'SF': '準決勝', '4F': '準々決勝', 'R1': '1回戦', 'R2': '2回戦', 'R3': '3回戦', 'RR': 'リーグ戦', '3RD': '3位決定戦', '3PLC': '3位決定戦', 'RPC': '敗者復活戦'}
MEN = {'57': 'ルースター級', '58': 'ルースター級', '64': 'ライトフェザー級', '70': 'フェザー級', '76': 'ライト級', '82': 'ミドル級', '88': 'ミディアムヘビー級', '94': 'ヘビー級', '100': 'スーパーヘビー級', 'O100': 'ウルトラヘビー級'}
WOMEN = {'49': 'ルースター級', '48': 'ルースター級', '53': 'ライトフェザー級', '58': 'フェザー級', '64': 'ライト級', '69': 'ミドル級', '74': 'ミディアムヘビー級', '79': 'ヘビー級', 'O79': 'スーパーヘビー級'}
TECH = {
    'choke from back': 'バックチョーク', 'armbar': '腕ひしぎ十字固め', 'triangle': '三角絞め', 'rnc': 'RNC', 'choke': '絞め', 'bow and arrow': 'ボーアンドアロー', 'toe hold': 'トーホールド',
    'arm in ezekiel': 'アームインエゼキエル', 'ezekiel': '袖車絞め', 'kimura': 'キムラ', 'katagatame': '肩固め', 'straight ankle lock': 'ストレートフットロック', 'paper cutter choke': 'ペーパーカッターチョーク',
    'brabo choke': 'ブラボーチョーク', 'triangle armbar': '三角腕', 'triangle/armbar': '三角腕', 'triangle armlock': '三角腕', 'omoplata': 'オモプラッタ', 'botinha': 'ボチーニャ', 'inside heel hook': 'インサイドヒールフック',
    'outside heel hook': 'アウトサイドヒールフック', 'heel hook': 'ヒールフック', 'cross choke': '十字絞め', 'kneebar': '膝十字固め', 'loop choke': 'ループチョーク', 'mounted triangle': 'マウント三角絞め',
    'baseball choke': 'ベースボールチョーク', 'baseball bat choke': 'ベースボールチョーク', 'wristlock': '手首固め', 'hashimoto choke': '橋本チョーク', 'darce choke': 'ダースチョーク', 'guillotine': 'ギロチンチョーク',
    'clock choke': 'クロックチョーク', 'collar choke': '襟絞め', 'estima lock': 'エスティマロック', 'flying armbar': '飛びつき腕十字', 'lapel choke': 'ラペルチョーク', 'footlock': 'フットロック', 'north south choke': 'ノースサウスチョーク',
    'americana': 'アメリカーナ', 'reverse triangle': '後ろ三角絞め', 'crucifix choke': 'クルシフィックスチョーク', 'aoki lock': 'アオキロック', 'calf slicer': 'カーフスライサー', 'anaconda choke': 'アナコンダチョーク',
}
KANA = dict((x[0], x[1:]) for x in ('アa イi ウu エe オo カka キki クku ケke コko サsa シshi スsu セse ソso タta チchi ツtsu テte トto ナna ニni ヌnu ネne ノno ハha ヒhi フfu ヘhe ホho マma ミmi ムmu メme モmo '
                                   'ヤya ユyu ヨyo ラra リri ルru レre ロro ワwa ヲo ンn ガga ギgi グgu ゲge ゴgo ザza ジji ズzu ゼze ゾzo ダda ヂji ヅzu デde ドdo バba ビbi ブbu ベbe ボbo パpa ピpi プpu ペpe ポpo ヴv ァa ィi ゥu ェe ォo ャya ュyu ョyo ーx ッx').split())


def read(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def clean(s):
    """名前：あだ名（“ ”の中）を除き、2回続けて書かれた名前（リンクの名前と文字）を1つにする。"""
    s = html.unescape(re.sub(r'<[^>]+>', '', s or ''))
    s = re.sub(r'\s+', ' ', re.sub(r'[“"„].*?[”"]', ' ', unicodedata.normalize('NFC', s))).strip()
    n = len(s)
    return s[:n // 2] if n and n % 2 == 0 and s[:n // 2] == s[n // 2:] else s


def parse(post):
    """記事1つの戦績表を (選手, 相手, W/L/D, 決まり手, 大会, 階級, 回戦, 年) の一覧にする。"""
    who = clean(post['title']['rendered'])
    out = []
    for tr in re.findall(r'(?s)<tr[^>]*>(.*?)</tr>', post['content']['rendered']):
        c = [html.unescape(re.sub(r'<[^>]+>', '', x)).strip() for x in re.findall(r'(?s)<t[dh][^>]*>(.*?)</t[dh]>', tr)]
        if len(c) == 8 and re.fullmatch(r'\d+', c[0]) and c[2] in ('W', 'L', 'D'):
            out.append((who, clean(c[1]), c[2], c[3], c[4], c[5], c[6], c[7]))
    return out


def method(m):
    """決まり手を日本語に。知らない書き方は空（試合は入れる）。"""
    k = m.lower().strip()
    fixed = {'submission': '一本', 'points': 'ポイント', 'adv': 'アドバンテージ', 'referee decision': 'レフェリー判定', 'injury': '負傷棄権', 'dq': '反則'}
    if k in fixed:
        return fixed[k]
    q = re.fullmatch(r'pts: ?(\d+)x(\d+)(, ?adv|, ?pen)?', k)
    if q:
        return f'ポイント{q[1]}-{q[2]}' + ('（アドバンテージ差）' if 'adv' in (q[3] or '') else '（ペナルティ差）' if 'pen' in (q[3] or '') else '')
    return f'一本（{TECH[k]}）' if k in TECH else ''


def division(w, sex, rule, nogi):
    """階級。IBJJF の道着の大会は公式の区分名（トーナメント表の試合と同じ区分として照らせるように）。"""
    w = w.upper()
    if w == 'ABS':
        return f'{sex}アダルト黒帯 オープンクラス' if rule == '柔術' else 'オープンクラス'
    m = re.fullmatch(r'(O?)(\d+)KG', w)
    if not m:
        return ''
    if rule == '柔術' and not nogi:
        n = (WOMEN if sex else MEN).get(m[1] + m[2])
        if n:
            return f'{sex}アダルト黒帯 {n}'
    return ('+' if m[1] else '-') + m[2] + 'kg' + ('' if rule == '柔術' else '級')


def lk(s):
    """ローマ字の名前を、語の順番とのばす音の書き方によらない形にする。"""
    return tuple(sorted(re.sub(r'[^a-z\s]', '', s.lower().replace('ou', 'o').replace('uu', 'u').replace('oo', 'o')).split()))


def bones(s):
    """名前の子音だけ（カタカナとローマ字を照らすため）。"""
    s = ''.join(KANA.get(c, c) for c in unicodedata.normalize('NFKC', s))
    s = re.sub(r'[^a-z\s・]', '', unicodedata.normalize('NFD', s.lower()))
    out = []
    for t in re.split(r'[\s・]+', s):
        for a, b in (('ph', 'f'), ('th', 't'), ('x', ''), ('l', 'r'), ('v', 'b'), ('q', 'k'), ('ch', 's'), ('sh', 's'), ('c', 'k'), ('z', 's'), ('j', 's'), ('w', ''), ('y', ''), ('ts', 's'), ('h', ''), ('g', 'k')):
            t = t.replace(a, b)
        t = re.sub(r'(.)\1', r'\1', re.sub(r'[aeiou]', '', t))
        if t:
            out.append(t)
    return out


class Names:
    def __init__(self, rows):
        self.ja = {r['name_en']: r['name'] for r in rows}
        self.kind = {r['name']: r['kind'] for r in rows}
        self.sex = {r['name']: r['sex'] for r in rows}
        self.rev = collections.defaultdict(set)
        for k, v in self.ja.items():
            self.rev[v].add(k)
        black = {r['name'] for r in read(os.path.join(DATA, 'bjj_blackbelts.tsv'))}
        link = collections.defaultdict(set)
        for f in ('en_links.tsv', 'en_links_manual.tsv'):
            for r in read(os.path.join(DATA, f)):
                link[lk(r['name_en'])].add(r['name_ja'])
        self.link = {k: next(iter(v)) for k, v in link.items() if len(v) == 1 and len(k) == 2 and next(iter(v)) in black and re.search('[一-龥]', next(iter(v)))}

    def get(self, n):
        if n in self.ja:
            return self.ja[n]
        j = self.link.get(lk(n))
        if j:
            self.kind.setdefault(j, '日本')
            self.rev[j].add(n)
            return j
        return n

    def japan(self, n):
        return self.kind.get(n) == '日本'

    def same(self, a, b):
        """同じ人の名前か（漢字・カタカナ・ローマ字の書き方違いをまたいで）。二重に入れないためなので、迷うときは同じとみる。"""
        if a == b:
            return True
        for p, q in ((a, b), (b, a)):
            if re.search('[一-龥]', p):
                if re.search('[一-龥]', q):
                    return difflib.SequenceMatcher(None, p, q).ratio() >= 0.75
                return lk(q) in {lk(x) for x in self.rev.get(p, ())}
        A = [bones(x) for x in {a} | self.rev.get(a, set())]
        C = [bones(x) for x in {b} | self.rev.get(b, set())]
        for x in A:
            for y in C:
                hit = sum(len(t) for t in x if any(difflib.SequenceMatcher(None, t, u).ratio() >= 0.7 for u in y))
                if x and y and hit >= min(3, sum(map(len, x)), sum(map(len, y))):
                    return True
        return False


def eid(r):
    import methods
    return 'j' + hashlib.md5(f"{r['promotion'] or 'jbjjf'}|{r['date']}|{methods.event_name(r['event_name_ja'], fix=False)}".encode()).hexdigest()[:8]


def events():
    """大会の一覧：番号 → {promotion, date, name, source}。入賞者から作る大会（番号 j…）を先に、試合のある大会を後に。"""
    out = {}
    for f in ('podium.tsv', os.path.join('auto', 'ibjjf_gs', 'podium.tsv')):
        for r in read(os.path.join(DATA, f)):
            if r['promotion'] in ('ibjjf', 'adcc', 'ajp_world', 'ajp_tokyo'):
                out.setdefault(eid(r), {'promotion': r['promotion'], 'date': r['date'], 'name': r['event_name_ja'], 'source': r['source_url']})
    for f in ('bjj_reports/events.tsv', 'auto/ibjjf_bracket/events.tsv', 'auto/bjjheroes/events.tsv'):
        for r in read(os.path.join(DATA, f)):
            if r['promotion'] in ('ibjjf', 'adcc', 'ajp_world', 'ajp_tokyo'):
                out.setdefault(r['event_id'], {'promotion': r['promotion'], 'date': r['date'], 'name': r['name'], 'source': (r['sources'].split() or [''])[0]})
    return out


def norm_name(n):
    return re.sub(r'ibjjf|championship|\s', '', n.lower())


def find(comp, year, evs):
    """大会の略称と年から、大会の番号の一覧（同じ大会の番号が2つあれば両方）と、ノーギかどうか。決まらなければ ([], 0)。"""
    for a, b, ng in COMP:
        if re.search(a, comp):
            c = [k for k, e in evs.items() if e['date'][:4] == year and re.search(b, e['name']) and bool(re.search(r'no[- ]gi', e['name'], re.I)) == bool(ng)
                 and not re.search(r'Master|マスター|Kids|キッズ|Novice|Crian|age 4|Sem Kimono|Para|Juvenile', e['name'])]
            return (c, ng) if c and len({norm_name(evs[k]['name']) for k in c}) == 1 else ([], ng)
    m = OPEN.match(comp)
    if m:   # 季節は、略称と大会名のどちらにも同じものがあるか、どちらにも無いときだけ（同じ年の別の季節の大会に付けないように）
        city, sea, ng = CITY.get(m[1], m[1]), SEASON.get(m[2], m[2]), int(m[3].startswith('N'))
        c = [k for k, e in evs.items() if e['promotion'] == 'ibjjf' and e['date'][:4] == year and re.match(re.escape(city) + r'\b', e['name'], re.I) and 'Open' in e['name'] and bool(re.search(r'no[- ]gi', e['name'], re.I)) == bool(ng)
             and not re.search(r'Master|Kids|Novice', e['name']) and (re.findall(r'Winter|Spring|Summer|Fall', e['name']) or [None])[0] == sea]
        return (c, ng) if c and len({norm_name(evs[k]['name']) for k in c}) == 1 else ([], ng)
    return [], 0


def build(posts, years, names, evs, have):
    """記事の一覧から、足す試合を作る。have：大会番号 → [(勝者, 敗者)]。"""
    got = collections.defaultdict(list)
    skip = collections.Counter()
    for p in posts:
        for who, opp, wl, m, comp, kg, st, y in parse(p):
            if y not in years:
                continue
            a, b = names.get(who), names.get(opp)
            jp = names.japan(a) or names.japan(b)
            if re.fullmatch(r'Unknown|N/?A|\S*', opp) or not (jp or re.search(r'^Asian|^Japan|TYO', comp)):
                continue
            ids, ng = find(comp, y, evs)
            if not ids:
                skip[(comp, y)] += 1
                continue
            if wl == 'L':
                a, b = b, a
            got[ids[0]].append(dict(ids=ids, w=a, l=b, d=wl == 'D', m=method(m), kg=kg, st=st, ng=ng, src=f"https://www.bjjheroes.com/?p={p['id']}"))
    res = []
    for k, L in got.items():
        e = evs[k]
        rule = 'グラップリング' if e['promotion'] == 'adcc' else '柔術'
        old = [x for i in L[0]['ids'] for x in have.get(i, [])]
        uniq = []
        for d in L:
            q = next((x for x in uniq if x['kg'] == d['kg'] and x['st'] == d['st'] and (names.same(x['w'], d['w']) and names.same(x['l'], d['l']))), None)
            if q:   # 2人の両方のページに同じ試合がある
                q['m'] = q['m'] or d['m']
                continue
            if not any(names.same(d['w'], p) and names.same(d['l'], q2) or names.same(d['w'], q2) and names.same(d['l'], p) for p, q2 in old):
                uniq.append(d)
        for i, d in enumerate(uniq):
            bad = False
            for j, x in enumerate(uniq):
                if i == j or x['kg'] != d['kg'] or {x['st'], d['st']} & {'RR', '3RD', 'RPC', '3PLC'}:
                    continue
                if x['st'] == d['st'] and {x['w'], x['l']} & {d['w'], d['l']} or x['l'] == d['l'] and not d['d']:
                    bad = True
            if bad:
                skip[('食い違い', e['name'])] += 1
                continue
            sex = '女子' if names.sex.get(d['w']) == '女' or names.sex.get(d['l']) == '女' else ''
            res.append((k, e, d, division(d['kg'], sex, rule, d['ng']), rule))
    return res, skip


def posts_from_web():
    from common import UA
    for n in range(1, PAGES + 1):
        u = f'https://www.bjjheroes.com/wp-json/wp/v2/posts?per_page=100&orderby=modified&order=desc&_fields=id,title,content&page={n}'
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=90) as r:
            yield from json.load(r)


def main():
    dry = '--dry' in sys.argv
    src = os.environ.get('BJJHEROES_DIR')
    posts = [p for f in glob.glob(os.path.join(src, '*')) for p in json.load(open(f, encoding='utf-8'))] if src else list(posts_from_web())
    n = sum(len(parse(p)) for p in posts)
    print('記事', len(posts), '戦績表の試合', n)
    assert n > 1000, '戦績表がほとんど読めない（サイトの形が変わった？）'
    y = datetime.date.today().year
    years = {str(x) for x in range(int(os.environ.get('BJJHEROES_SINCE') or y - 1), y + 1)}
    names, evs = Names(read(os.path.join(DATA, 'bjjheroes', 'names.tsv'))), events()
    have = collections.defaultdict(list)
    # 手で入れた大会（data/core）は番号が違うので、団体と日付が同じ大会の試合とも照らす（同じ試合を二重に入れないため）
    day = collections.defaultdict(list)
    for k, e in evs.items():
        if len(e['date']) == 10:
            day[(e['promotion'], e['date'])].append(k)
    core = {r['event_id']: day[(r['promotion'], r['date'])] for r in read(os.path.join(DATA, 'core', 'events.tsv')) if (r['promotion'], r['date']) in day}
    for r in read(os.path.join(DATA, 'core', 'bouts.tsv')):
        for k in core.get(r['event_id'], ()):
            have[k].append((names.get(r['fighter1']), names.get(r['fighter2'])))
    for f in ['bjj_reports/bouts.tsv', 'core/bouts.tsv'] + ['auto/%s/bouts.tsv' % d for d in ('ibjjf_bracket', 'btbrasil_local', 'bjjheroes', 'adcc_japan')]:
        for r in read(os.path.join(DATA, f)):
            if r['event_id'] in evs:
                have[r['event_id']].append((names.get(r['fighter1']), names.get(r['fighter2'])))
    res, skip = build(posts, years, names, evs, have)
    E, B, M = (read(os.path.join(OUT, x + '.tsv')) for x in ('events', 'bouts', 'mats'))
    byid = {r['event_id']: r for r in E}
    last = collections.Counter()
    for r in B:
        last[r['event_id']] = max(last[r['event_id']], int(r['match_no']))
    for k, e, d, dv, rule in res:
        r = byid.get(k)
        if not r:
            r = byid[k] = {'event_id': k, 'promotion': e['promotion'], 'date': e['date'], 'name': e['name'], 'venue': '', 'sources': e['source']}
            E.append(r)
        if d['src'] not in r['sources'].split():
            r['sources'] = (r['sources'] + ' ' + d['src']).strip()
        last[k] = max(last[k], 700) + 1   # 701〜（ほかの取り込みの試合番号と重ならないように）
        B.append(dict(zip(BO, [k, last[k], '', d['w'], '', d['l'], 'draw' if d['d'] else 1, d['m'], '', '', dv, '', rule])))
        if d['st'] in STAGE and len(e['date']) == 10:
            M.append(dict(zip(MA, [e['date'], d['w'], d['l'], dv, STAGE[d['st']]])))
        print('＋', e['date'], e['name'][:50], '|', d['w'], '>', d['l'], d['m'], dv, d['st'])
    print('足した試合', len(res), '入れなかった試合（大会が決まらない など）', dict(skip.most_common(40)))
    if dry:
        return
    os.makedirs(OUT, exist_ok=True)
    for name, cols, rows in (('events', EV, E), ('bouts', BO, B), ('mats', MA, M)):
        with open(os.path.join(OUT, name + '.tsv'), 'w', encoding='utf-8') as f:
            f.write('\t'.join(cols) + '\n')
            for r in rows:
                f.write('\t'.join(str(r[c]) for c in cols) + '\n')


if __name__ == '__main__':
    main()
