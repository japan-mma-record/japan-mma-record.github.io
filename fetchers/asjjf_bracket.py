"""ASJJF・SJJJF（日本の大会）の公開のトーナメント表（asjjf.org/public/brackets/<大会番号>）から、全試合（勝者・負けた選手・所属・区分）を
自動で取り込む（作業G 2026-12-15）。GitHub Actions（asjjf_bracket.yml、毎週と土・日・祝日の夜）で動かす。

分かったこと（2026-12-15）：
  - asjjf.org/public/brackets/<番号> は、2026年の大会（番号 1780 ごろから）なら誰でも見られる。区分の一覧は
    /public/bracketsList/<番号>?gender=MALE|FEMALE&age=ADULT|KIDS、区分ごとの表は /public/bracketsView/<表の番号>（SVG の絵）。
  - それより前の大会は同じ住所へ戻され続ける（302 の繰り返し）か、notfound に移る。これからの大会は大会情報（eventInfo）に移る。
  - 表の絵には、試合ごとに「Fight N」「Mat N」「日付」「時刻」と2人の名前・所属があり、勝った選手は次の試合の枠（決勝の勝者は「win」の枠）に書かれる。
    勝ち負けの印そのものは無いので、「その試合の2人のうち、ちょうど1人だけが、あとの時刻の試合（または優勝の枠）に名前がある」ときだけ、その選手を勝者にする。
    区分の中の1試合でも勝者が決まらない（総当たりで2人ともあとに出てくる など）か、負けた選手があとの試合に出てくる区分は、まるごと入れない（推測しない）。
  - 決まり手は書かれていないので空のまま。
やること：
  1. 大会：BJJ MATCH LOG の一覧（data/matchlog/tournaments.tsv）の ASJJF/SJJJF（日本の大会）と data/bjj_official/asjjf.tsv の大会番号で、
     data/auto/asjjf_bracket/done.tsv にまだ無いもの（状態が notyet・partial のものは読み直す）。新しい番号から。
  2. 選手名は表の書き方（「名 姓」のローマ字）を、同じ大会の入賞者（data/matchlog/podium.tsv。「姓 名」）と語の組が同じなら入賞者の書き方に、
     無ければ ASJJF のほかの大会の入賞者で語の組が同じ書き方が1つだけのときそれに合わせる（同じ人のページにまとまるように）。どちらも無ければ表のまま。
  3. 優勝の選手（表の決勝の勝者）が、同じ大会・同じ区分の入賞者の1位と違う区分は入れない。
  4. data/auto/asjjf_bracket/events.tsv・bouts.tsv・gyms.tsv・mats.tsv（jbjjf_auto.py と同じ列）、done.tsv（id, status, divisions, bouts, checked）に書く。
     大会の番号は as＋ASJJF の番号。出典に https://www.asjjf.org/main/eventResults/<番号> を入れるので、build.py が入賞者と同じ大会にまとめる。
  - 2026-12-15（4回目）：asjjf.org で見られない大会は sjjif.com/public/brackets/<同じ番号> で読む（出典もその住所）。
  - 3人の区分（1試合目の敗者が残りの1人と戦い、その勝者が1試合目の勝者と決勝を戦う形。3試合）は、決勝に「Final」と書かれ、優勝の枠の名前があるものだけ、
    1試合目の勝者＝直接決勝に進んだ選手、2試合目の勝者＝決勝のもう1人、として入れる。入賞者の2位・3位とも合うときだけ（trio_ok）。
使い方: python3 fetchers/asjjf_bracket.py   （ASJJF_BRACKET_IDS="2035 1849" で番号を指定。ASJJF_BRACKET_MAX_MIN で1回に使う分数〔ふだん 95〕）
"""
import collections
import csv
import datetime
import difflib
import html as H
import http.cookiejar
import os
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

here = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(here)
DATA = os.path.join(ROOT, 'data')
OUT = os.path.join(DATA, 'auto', 'asjjf_bracket')
BASE = 'https://asjjf.org'
BASE2 = 'https://sjjif.com'   # 上の団体 SJJIF の公式サイト。同じ番号・同じ形の表で、asjjf.org で見られない2025年以前の大会の表も公開している（2026-12-15 作業G 4回目）
UA = 'Mozilla/5.0 (compatible; JapanMMARecordBot/1.0; +https://japan-mma-record.github.io/)'
COLS = {
    'events.tsv': ['event_id', 'promotion', 'date', 'name', 'venue', 'sources'],
    'bouts.tsv': ['event_id', 'match_no', 'fighter1_id', 'fighter1', 'fighter2_id', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'note', 'rule'],
    'gyms.tsv': ['event_id', 'match_no', 'name', 'gym', 'source'],
    'mats.tsv': ['date', 'fighter1', 'fighter2', 'division', 'label', 'event_id'],   # event_id：同じ日の別の大会（ギ・ノーギ）の同じ2人の試合と分けるため（作業8 2026-12-31）
    'done.tsv': ['id', 'status', 'divisions', 'bouts', 'checked'],
}
MON = {m: i + 1 for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])}
_op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def norm(s):
    return re.sub(r'\s+', ' ', H.unescape(s or '')).strip()


def get(url, tries=3):
    """(本文, 最後の住所)。同じ所へ戻され続ける（302 の繰り返し）ときは ('', 'loop')。"""
    last = None
    for i in range(tries):
        try:
            with _op.open(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r:
                b = r.read().decode('utf-8', 'replace')
                u = r.geturl()
            time.sleep(0.7)
            return b, u
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307):
                return '', 'loop'
            if e.code == 404:
                return '', '404'
            last = e
        except Exception as e:
            last = e
        time.sleep(5 * (i + 1))
    raise last


def read(name):
    p = os.path.join(OUT, name)
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def write(name, rows):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLS[name], delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        for r in rows:
            w.writerow(r)


def tkey(n):
    return ' '.join(sorted(re.findall(r'[a-z]+', norm(n).lower())))


def when_key(day, tm):
    """「22 Nov」「13:19PM」→ (11, 22, 799)。"""
    d = re.match(r'(\d{1,2})\s+([A-Z][a-z]{2})', day or '')
    t = re.match(r'(\d{1,2}):(\d\d)\s*([AP]M)?', tm or '')
    if not (d and t):
        return None
    h = int(t.group(1))
    if t.group(3) == 'PM' and h < 12:
        h += 12
    if t.group(3) == 'AM' and h == 12:
        h = 0
    return (MON.get(d.group(2), 0), int(d.group(1)), h * 60 + int(t.group(2)))


def _texts(el):
    out = []
    for t in el.iter():
        if t.tag.endswith('text'):
            s = norm(''.join(t.itertext()))
            if s:
                out.append((t.get('id') or '', s))
    return out


def parse_view(page):
    """区分の表（1つ以上の SVG）から (区分名, [試合], 優勝の名前)。試合は dict(no, mat, day, tm, key, a, ateam, b, bteam, winner)。
    勝者が決まらない試合のある区分は (区分名, [], '') を返す。"""
    div = ''
    fights = []      # (順番, dict)
    standing = []    # (ページ, 順番, 名前) 試合でない枠の名前（不戦の枠・優勝の枠）
    order = 0
    for pi, svg in enumerate(re.findall(r'<svg\b.*?</svg>', page, re.S)):
        try:
            root = ET.fromstring(re.sub(r'xlink:href="[^"]*"', '', svg))
        except ET.ParseError:
            return div, [], ''
        for ch in list(root):
            order += 1
            ts = _texts(ch) if ch.tag.endswith('g') else ([(ch.get('id') or '', norm(''.join(ch.itertext())))] if ch.tag.endswith('text') else [])
            if (ch.get('id') or '') == 'header':
                for i, s in ts:
                    if i == 'bldn' and not div:
                        div = s
                continue
            fno = next((re.match(r'Fight\s*(\d+)$', s).group(1) for i, s in ts if re.match(r'Fight\s*\d+$', s)), None)
            names = [s for i, s in ts if 'name' in i]
            teams = [s for i, s in ts if 'team' in i]
            if fno:
                if len(names) < 2:
                    continue
                for n in names[2:]:   # 試合の枠の中の3人目は、その試合の勝者が進んだ先（決勝なら優勝）の名前
                    standing.append((pi, order + 0.5, n))
                mat = next((s for i, s in ts if re.match(r'Mat\s*\d+$', s)), '')
                day = next((s for i, s in ts if re.match(r'\d{1,2}\s+[A-Z][a-z]{2}$', s)), '')
                tm = next((s for i, s in ts if re.match(r'\d{1,2}:\d\d', s)), '')
                k = when_key(day, tm)
                if not k:
                    return div, [], ''
                fights.append(dict(no=fno, mat=mat, day=day, tm=tm, key=k, page=pi, order=order, a=names[0], b=names[1],
                                   ateam=teams[0] if len(teams) > 0 else '', bteam=teams[1] if len(teams) > 1 else ''))
            else:
                for n in names:
                    standing.append((pi, order, n))
    if not fights:
        return div, [], ''
    fights.sort(key=lambda f: (f['key'], int(f['no'])))
    last = fights[-1]
    champ = [n for pi, o, n in standing if pi == last['page'] and o > last['order']]
    champ = champ[-1] if champ else ''
    if champ not in (last['a'], last['b']):
        return div, [], ''
    if len(fights) == 3 and len({n for f in fights for n in (f['a'], f['b'])}) == 3 and _trio(fights, champ, page):
        return div, fights, champ
    for i, f in enumerate(fights):
        if f['a'] == f['b']:
            return div, [], ''
        later = {n for g in fights[i + 1:] for n in (g['a'], g['b'])}
        if f is last:
            w = champ
        else:
            ina, inb = f['a'] in later, f['b'] in later
            if ina == inb:
                return div, [], ''   # 2人ともあとに出てくる（総当たりなど）か、どちらも出てこない：勝者が決められない
            w = f['a'] if ina else f['b']
        f['winner'] = '1' if w == f['a'] else '2'
    # 負けた選手が、あとの試合に出ていないこと（勝ち抜きのトーナメントであること）
    for i, f in enumerate(fights):
        loser = f['b'] if f['winner'] == '1' else f['a']
        if any(loser in (g['a'], g['b']) for g in fights[i + 1:]):
            return div, [], ''
    return div, fights, champ


def _trio(F, champ, page):
    """3人の区分（1試合目の敗者が残りの1人と戦う形）なら、3試合の勝者を入れて True。3人の総当たりと見分けるため、決勝の見出し「Final」があるものだけ。"""
    s1, s2, s3 = ({f['a'], f['b']} for f in F)
    both = s1 & s2
    if len(both) != 1 or len(s1) != 2 or len(s2) != 2 or len(s3) != 2 or not re.search(r'>\s*Final\s*<', page):
        return False
    y = next(iter(s1 - both))          # 1試合目だけに出て、次は決勝に出る選手＝1試合目の勝者
    z = s3 - {y}
    if y not in s3 or not z or not z <= s2 or champ not in s3:
        return False
    z = next(iter(z))
    for f, w in zip(F, (y, z, champ)):
        f['winner'] = '1' if w == f['a'] else '2'
        f['trio'] = True
    return True


def trio_ok(F, second, same):
    """3人の区分の決勝の敗者が、公式の入賞者の2位と同じ人か（2位が分からなければ入れない）"""
    f = F[-1]
    return bool(second) and same(f['b'] if f['winner'] == '1' else f['a'], second)


def division_links(page):
    return list(dict.fromkeys(re.findall(r'href="(?:https?://[\w.]+)?/public/bracketsView/(\d+)"', page)))


def lists(base, aid):
    """大会の区分の表の番号（男女・大人とキッズの4つの一覧）"""
    v = []
    for g in ('MALE', 'FEMALE'):
        for a in ('ADULT', 'KIDS'):
            p, u = get(f'{base}/public/bracketsList/{aid}?gender={g}&age={a}')
            v += division_links(p)
    return list(dict.fromkeys(v))


def load_matchlog():
    """{ASJJF の大会番号: (tid, 日付, 名前)}、{tid: {区分のキー: 1位の名前}}、{tid: {語の組: 名前}}、{語の組: {名前}}（ASJJF の全大会）。"""
    ev, champs, byev, allk = {}, collections.defaultdict(dict), collections.defaultdict(dict), collections.defaultdict(set)
    mt = os.path.join(DATA, 'matchlog', 'tournaments.tsv')
    md = os.path.join(DATA, 'matchlog', 'dates.tsv')
    dates = {}
    if os.path.exists(md):
        with open(md, encoding='utf-8') as f:
            dates = {r['tid']: r['date'] for r in csv.DictReader(f, delimiter='\t') if r.get('date')}
    tids = set()
    if os.path.exists(mt):
        with open(mt, encoding='utf-8') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                m = re.search(r'asjjf\.org/main/event(?:Results|Info)/(\d+)', r.get('official_url') or '')
                if m and (r.get('federation') or '').startswith('ASJJF'):
                    tids.add(r['tid'])
                    # 日本の大会と、data/bjj_official/asjjf.tsv にある大会（SJJIF 世界選手権・アジアンオープン）。ほかのアジアの大会は読まない
                    ev[m.group(1)] = (r['tid'], r.get('date') or dates.get(r['tid']) or '', norm(r.get('name')), r.get('federation') == 'ASJJF/SJJJF')
    mp = os.path.join(DATA, 'matchlog', 'podium.tsv')
    if os.path.exists(mp):
        with open(mp, encoding='utf-8') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                if r['tid'] not in tids:
                    continue
                k = tkey(r.get('name'))
                if not k:
                    continue
                byev[r['tid']][k] = norm(r['name'])
                allk[k].add(norm(r['name']))
                if r.get('place') in ('1', '2'):
                    champs[r['tid']][dkey(r.get('division')) + ('' if r['place'] == '1' else '#2')] = norm(r['name'])
    return ev, champs, byev, allk


def resolve_trunc(n, cands):
    """表の絵で長い名前が「Sayyid Wan Nirwanudd..」のように切れているとき、入賞者の名前（cands）から、見えている語をすべて含み、
    最後の切れた語で始まる語のある名前が1つだけならその名前。決まらなければ ''。切れていない名前はそのまま。"""
    if not norm(n).endswith('..'):
        return n
    ws = re.findall(r'[a-z]+', norm(n)[:-2].lower())
    if not ws:
        return ''
    full, part = ws[:-1], ws[-1]
    hit = set()
    for c in cands:
        cw = re.findall(r'[a-z]+', c.lower())
        if all(w in cw for w in full) and any(w.startswith(part) for w in cw if w not in full):
            hit.add(c)
    if not hit:   # 入賞者の名前も切れているとき（「Gray Murphy Nikki M..」）は、両方の見えている語が食い違わないものだけ
        hit = {c for c in cands if norm(c).endswith('..') and trunc_same(n, c)}
    return next(iter(hit)) if len(hit) == 1 else ''


def _tw(n):
    """名前の語（小文字）と、切れた最後の語（切れていなければ None）。"""
    s = norm(n)
    cut = s.endswith('..')
    ws = re.findall(r'[a-z]+', s[:-2].lower() if cut else s.lower())
    if cut and ws:
        return set(ws[:-1]), ws[-1]
    return set(ws), None


def _toks(n):
    """語の並び（小文字）。切れた名前なら最後の語に印 True。"""
    s = norm(n)
    cut = s.endswith('..')
    ws = re.findall(r'[a-z]+', s[:-2].lower() if cut else s.lower())
    return [(w, cut and i == len(ws) - 1) for i, w in enumerate(ws)]


def _tok_eq(x, y):
    (a, pa), (b, pb) = x, y
    return a == b or (pa and b.startswith(a)) or (pb and a.startswith(b))


def _rot_same(a, b):
    """A＝（名…＋姓…）の頭、B＝（姓…＋名…）の頭、と読める並べ方があるか（合う語が2つ以上）。
    A の名の部分を A の頭の k 語とし、残り（姓の頭）が B の頭と合い、B のそのあと（A で隠れた姓の続きは A が切れているときだけ飛ばせる）が A の名の頭と合うこと。"""
    LA, LB = _toks(a), _toks(b)
    acut = bool(LA) and LA[-1][1]
    bcut = bool(LB) and LB[-1][1]
    if not (acut or bcut):
        return False
    for k in range(1, len(LA) + 1):
        G, F = LA[:k], LA[k:]
        if len(F) > len(LB) or not all(_tok_eq(x, y) for x, y in zip(F, LB)):
            continue
        for j in range(len(F), len(LB) + 1):
            if j > len(F) and not acut:
                break   # A が切れていなければ、A に無い姓の語は B に入れられない
            rest = LB[j:]
            if len(rest) > len(G):
                continue
            if len(rest) < len(G) and not bcut and j < len(LB):
                continue
            if not all(_tok_eq(x, y) for x, y in zip(rest, G)):
                continue
            if len(rest) < len(G) and not bcut:
                continue
            if len(F) + len(rest) >= 2:
                return True
    return False


def trunc_same(a, b, loose=False):
    """切れた名前どうし（「Nikki Marie Gray Mur..」と「Gray Murphy Nikki M..」）が同じ人と読めるか。
    両方の切れていない語が2つ以上共通で、どちらの切れていない語も、相手の切れていない語にあるか相手の切れた語で始まる（2026-12-15 作業G）。
    loose=True（同じ区分の優勝者どうしを比べるときだけ）：表は「名 姓」、入賞者は「姓 名」の順なので、名前を「名＋姓」と「姓＋名」に
    並べ替えた2つの書き方の、それぞれ頭から切れたものと読めて、合う語が2つ以上あれば同じ人とする（_rot_same。「Luiz Carlos Hiroshi ..」と「Tsukino Luiz Carlos..」）。"""
    wa, pa = _tw(a)
    wb, pb = _tw(b)
    if loose:
        return _rot_same(a, b) or _rot_same(b, a)
    if len(wa & wb) < 2:
        return False
    ok = lambda w, ws, p: w in ws or (p is not None and w.startswith(p))
    return all(ok(w, wb, pb) for w in wa) and all(ok(w, wa, pa) for w in wb) and \
        (pa is None or any(w.startswith(pa) for w in wb) or (pb is not None and (pa.startswith(pb) or pb.startswith(pa)))) and \
        (pb is None or any(w.startswith(pb) for w in wa) or (pa is not None and (pa.startswith(pb) or pb.startswith(pa))))


def spell_same(a, b):
    """同じ大会・同じ区分の優勝者どうしを比べるときだけ使う：1語が同じで、残りの1語もつづりの違いだけ（「Dai Goto」と「Gotou Dai」、「Chris」と「Christopher」）なら同じ人とみる。"""
    wa, wb = set(re.findall(r'[a-z]+', norm(a).lower())), set(re.findall(r'[a-z]+', norm(b).lower()))
    x, y = wa - wb, wb - wa
    if not (wa & wb) or len(x) != 1 or len(y) != 1:
        return False
    x, y = next(iter(x)), next(iter(y))
    return min(len(x), len(y)) >= 3 and (x.startswith(y) or y.startswith(x) or difflib.SequenceMatcher(None, x, y).ratio() >= 0.8)


def dkey(d):
    # 語の順はそろえない（入賞者の一覧は「Male Adult Blue Open Heavy」、表は「Male Blue Adult Open Heavy」のことがある。
    # 順が違うと優勝のくらべが効かず、2024 Marianas Pro Japan の青帯オープンヘビーで決勝の勝者と入賞の1位が逆のまま入っていた。作業8 2026-12-30）
    return ''.join(sorted(re.sub(r'[^a-z0-9]', '', w) for w in norm(d).lower().split()))


def official_list():
    out = {}
    p = os.path.join(DATA, 'bjj_official', 'asjjf.tsv')
    if os.path.exists(p):
        with open(p, encoding='utf-8') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                m = re.search(r'event(?:Info|Results)/(\d+)', r.get('url') or '')
                if m:
                    out[m.group(1)] = (r.get('date') or '', norm(r.get('name')), r.get('venue') or '', r.get('promotion') or 'asjjf')
    return out


def promo_of(name):
    if re.match(r'\s*sjjif\b', name or '', re.I):
        return 'sjjif'
    if re.search(r'sjjjf', name or '', re.I):
        return 'sjjjf'
    return 'asjjf'


def save(ev, bouts, gyms, mats, done):
    write('events.tsv', sorted(ev.values(), key=lambda r: (r['date'], r['event_id'])))
    write('bouts.tsv', sorted(bouts, key=lambda r: (r['event_id'], int(r['match_no']))))
    write('gyms.tsv', sorted(gyms, key=lambda r: (r['event_id'], int(r['match_no']))))
    write('mats.tsv', mats)
    write('done.tsv', sorted(done.values(), key=lambda r: int(r['id'])))


def main():
    t0 = time.time()
    budget = float(os.environ.get('ASJJF_BRACKET_MAX_MIN') or 95) * 60
    today = datetime.date.today().isoformat()
    ml, champs, byev, allk = load_matchlog()
    off = official_list()
    want = (os.environ.get('ASJJF_BRACKET_IDS') or '').split()
    done = {r['id']: r for r in read('done.tsv')}
    ids = {i for i, v in ml.items() if v[3]} | set(off) | set(want)
    todo = [i for i in sorted(ids, key=int, reverse=True)
            if i in want or done.get(i, {}).get('status') not in ('done', 'none', 'none2')
            or (done.get(i, {}).get('status') == 'none' and int(i) >= 830)]
    if want:
        todo = [i for i in todo if i in want]   # 番号を指定したときは、その大会だけ
    todo = [i for i in todo if i in want or int(i) >= 830]   # none＝asjjf.org に無い（番号 830 ごろ〔2020年〕からは sjjif.com を見る）、none2＝どちらにも無い
    # 2026年より前の大会（番号 1700 より前）は公開の表が無いので、一度「none」と書いたら読み直さない。まだ書いていない古い番号は後回し
    todo.sort(key=lambda i: (i not in want, done.get(i, {}).get('status') == 'redo', -int(i)))   # redo＝3人の区分を足すために読み直す2026年の大会（まだ読んでいない大会のあと）
    print('ASJJF の日本の大会', len(ids), '件、読む大会', len(todo), '件')
    ev = {r['event_id']: r for r in read('events.tsv')}
    nev = 0
    bouts, gyms, mats = read('bouts.tsv'), read('gyms.tsv'), read('mats.tsv')
    for aid in todo:
        if time.time() - t0 > budget:
            print('時間切れ。残りは次の回に')
            break
        base, vids = BASE, []
        page, u = get(f'{BASE}/public/brackets/{aid}')
        if u in ('loop', '404') or '/notfound' in u or '/public/brackets/' not in u:
            v2 = lists(BASE2, aid)
            if v2:
                base, u, vids = BASE2, f'/public/brackets/{aid}', v2
        if u in ('loop', '404') or '/notfound' in u:
            done[aid] = dict(id=aid, status='none2', divisions='0', bouts='0', checked=today)
            continue
        if '/public/brackets/' not in u:
            dd = ml.get(aid, ('', '', ''))[1] or off.get(aid, ('',))[0]
            old = re.match(r'\d{4}-\d\d-\d\d$', dd) and dd < (datetime.date.today() - datetime.timedelta(days=14)).isoformat()
            done[aid] = dict(id=aid, status='none2' if old else 'notyet', divisions='0', bouts='0', checked=today)   # notyet＝これからの大会（大会情報に移る）
            continue
        vids = vids or lists(base, aid) or division_links(page)
        tid, mdate, mname = ml.get(aid, ('', '', ''))[:3]
        odate, oname, ovenue, _op2 = off.get(aid, ('', '', '', ''))
        name = mname or oname or norm(re.search(r'<title>(.*?)</title>', page, re.S).group(1) if '</title>' in page else '')
        eid = 'as' + aid
        rows, gy, mt = [], [], []
        alldays = []
        nskip = nbad = 0
        no = 0
        for vid in vids:
            url = f'{base}/public/bracketsView/{vid}'
            try:
                vp, _u = get(url)
            except Exception as e:
                print(aid, '区分が読めない', vid, e)
                nskip += 1
                continue
            div, fs, champ = parse_view(vp)
            if not fs:
                nskip += 1
                continue

            def fix(n):
                if norm(n).endswith('..'):   # 切れた名前：同じ大会の入賞者、なければ ASJJF の全大会の入賞者から1つに決まるときだけ
                    r = resolve_trunc(n, byev.get(tid, {}).values()) if tid else ''
                    return r or resolve_trunc(n, {x for v in allk.values() for x in v})
                k = tkey(n)
                if tid and k in byev.get(tid, {}):
                    return byev[tid][k]
                if len(allk.get(k, ())) == 1:
                    return next(iter(allk[k]))
                return n
            pc = champs.get(tid, {}).get(dkey(div)) if tid else None
            over = {}
            if pc and tkey(pc) != tkey(fix(champ) or champ):
                if ((norm(champ).endswith('..') or norm(pc).endswith('..')) and trunc_same(champ, pc, loose=True)) or spell_same(champ, pc):
                    over[champ] = pc   # 切れた名前どうしで同じ人と読める優勝者は、入賞者の書き方にそろえる
                else:
                    print(aid, vid, div, '優勝が入賞者の1位と違うので入れない', champ, '/', pc)
                    nbad += 1
                    continue
            if fs[0].get('trio') and not trio_ok(fs, champs.get(tid, {}).get(dkey(div) + '#2') if tid else '',
                                                 lambda x, y: tkey(fix(x) or x) == tkey(y) or ((norm(x).endswith('..') or norm(y).endswith('..')) and trunc_same(x, y, loose=True))):
                nskip += 1
                continue
            for f in fs:
                a, b = over.get(f['a']) or fix(f['a']), over.get(f['b']) or fix(f['b'])
                if not (a and b):
                    continue   # 名前が切れていて決まらない選手の試合は入れない（区分のほかの試合は入れる）
                no += 1
                rows.append(dict(event_id=eid, match_no=str(no), fighter1=a, fighter2=b, winner=f['winner'], weight=div, rule='柔術'))
                if f['ateam']:
                    gy.append(dict(event_id=eid, match_no=str(no), name=a, gym=f['ateam'], source=url))
                if f['bteam']:
                    gy.append(dict(event_id=eid, match_no=str(no), name=b, gym=f['bteam'], source=url))
                m = re.search(r'\d+', f['mat'])
                if m:
                    mt.append(dict(date='', fighter1=a, fighter2=b, division=div, label=f"MAT{m.group()}-{f['no']}", event_id=eid))
                alldays.append(f['key'])
        date = mdate if re.match(r'\d{4}-\d\d-\d\d$', mdate or '') and not mdate.endswith('-01') else (odate if re.match(r'\d{4}-\d\d-\d\d$', odate or '') else '')
        if not date and alldays:
            y = re.search(r'(20\d\d)', name or '')
            k = min(alldays)
            if y:
                date = f'{y.group(1)}-{k[0]:02d}-{k[1]:02d}'
        if not rows or not date:
            print(aid, name, '入れられる試合なし' if not rows else '日付が分からない', f'（区分 {len(vids)}、入れない区分 {nskip}）')
            done[aid] = dict(id=aid, status='done' if vids else 'notyet', divisions=str(len(vids)), bouts='0', checked=today)
            continue
        for r in mt:
            r['date'] = date
        ev[eid] = dict(event_id=eid, promotion=promo_of(name), date=date, name=name, venue=ovenue,
                       sources=f'https://www.asjjf.org/main/eventResults/{aid} {base}/public/brackets/{aid}')
        bouts = [r for r in bouts if r['event_id'] != eid] + rows
        gyms = [r for r in gyms if r['event_id'] != eid] + gy
        _mk = {(x['fighter1'], x['fighter2'], x['division']) for x in mt}   # 同じ日の別の大会（ノーギ・キッズ）の行は消さない
        mats = [r for r in mats if (r.get('event_id') != eid if r.get('event_id') else (r.get('date') != date or (r['fighter1'], r['fighter2'], r.get('division', '')) not in _mk))] + mt
        done[aid] = dict(id=aid, status='done', divisions=str(len(vids)), bouts=str(len(rows)), checked=today)
        nev += 1
        if nev % 10 == 0:
            save(ev, bouts, gyms, mats, done)
        print(f'{aid} {date} {name}: 区分 {len(vids)}、試合 {len(rows)}、勝者が決まらず入れない区分 {nskip}、優勝が入賞者と違う区分 {nbad}', flush=True)
    save(ev, bouts, gyms, mats, done)
    left = sum(1 for i in todo if (done.get(i, {}).get('status') in (None, 'none', 'redo')))
    print('まだ読んでいない大会', left)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            f.write(f'left={left}\n')


if __name__ == '__main__':
    main()
