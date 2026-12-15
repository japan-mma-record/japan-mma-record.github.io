"""ブラジルブログ（btbrasil.livedoor.biz）の「【結果】…」の記事から、6団体（JBJJF・ASJJF・SJJJF・IBJJF・SJJIF・JJFJ）以外の
日本の柔術・グラップリングの興行と大会（ART・KIT・ADCC JAPAN・PEACE CUP・COPA ALMA・UNRIVALED・IRE・FINISH・白帯カーニバル など）の
試合と入賞者を自動で取り込む（作業F 2026-12-15）。年明けから Claude が手で入れなくなるので、GitHub Actions（btbrasil_local.yml）で毎週動かす。

ブラジルブログは準一次情報として扱う（管理者の指示 2026-12-15）。

やること：
  1. 今月と先月の月の一覧（ldblog_titles.py）から、題名に「【結果】」があり、下の PROMO の言葉が入った記事を探す。
     どの団体か決まっていない「【結果】」の記事は、題名だけログに出す（取り込まない）。
  2. data/auto/btbrasil_local/done.tsv にある記事、SINCE より前の記事、手で入れた大会（data/core/events.tsv・data/podium.tsv に同じ団体・同じ日付がある）は読まない。
  3. 大会の日付は本文の最初の「11/1(日)、」の月日と、記事の日付の年で決める（記事の月より大会の月が大きいときは前の年）。曜日が合わなければ入れない。
     会場は「、愛知碧南の碧南芸術ホールで開催された」から、最後の「の」より後ろを読む。大会名は題名の「 」の中か「【結果】…：」の間。
  4. 試合：「■区分」「○ 名前 / 所属」「vs」「× 名前 / 所属」「決まり手」。○ と × の印が1つずつある試合だけ入れる（中止・印の無い試合は入れない）。
  5. 入賞者：「区分」「優　勝　名前 / 所属」…（btbrasil_podium.py の読み方）。団体戦（所属の無い優勝）は入れない。
  6. data/auto/btbrasil_local/ の events・bouts・gyms（data/core と同じ列）と podium（data/podium.tsv と同じ列）、done（記事の番号）に書く。
使い方: python3 fetchers/btbrasil_local.py [記事の住所 …]  （--dry なら書かずに表示する。住所を渡すと SINCE と done を見ずに読む）
"""
import csv
import datetime
import hashlib
import html as H
import os
import re
import sys
import unicodedata

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
sys.path.insert(0, os.path.dirname(here))
import methods   # noqa: E402
import btbrasil_podium as bp   # noqa: E402
from common import fetch   # noqa: E402

ROOT = os.path.dirname(here)
OUT = os.path.join(ROOT, 'data', 'auto', 'btbrasil_local')
BASE = 'https://btbrasil.livedoor.biz/archives/'
SINCE = '2026-12-01'   # これより前の大会は手で入れてある
PROMO = [(r'ADCC\s*(ALL\s*)?JAPAN', 'adcc', 'グラップリング'), (r'(?<![A-Z])ART\s*[.．]\s*\d|ART(チャレンジ|フィリピン)', 'art', '柔術'),
         (r'(?<![A-Z])KIT\s*\d|KIT\s*SHOWDOWN', 'kit', '柔術'), (r'PEACE\s*CUP|ピースカップ', 'peace_cup', '柔術'), (r'COPA\s*ALMA', 'alma', '柔術'),
         (r'UNRIVALED', 'unrivaled', 'グラップリング'), (r'(?<![A-Z])IRE(?![A-Z])', 'ire', 'グラップリング'), (r'(?<![A-Z])FINISH\s*\d', 'finish', 'グラップリング'),
         (r'GLADIATOR\s*CUP', 'gladiator_cup', 'グラップリング'), (r'MATSURI', 'matsuri', '柔術'), (r'[白色青紫]帯カーニバル', 'newaza_world', '柔術')]
EV = ['event_id', 'promotion', 'date', 'name', 'venue', 'sources']
BO = ['event_id', 'match_no', 'fighter1_id', 'fighter1', 'fighter2_id', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'note', 'rule']
GY = ['event_id', 'match_no', 'name', 'gym', 'source']
PO = ['promotion', 'date', 'event_name_ja', 'division', 'place', 'name_ja', 'name_en', 'team', 'source_url', 'venue', 'entrants']
SUB = re.compile(r'十字|絞|締|チョーク|三角|ロック|ヒール|キムラ|アメリカーナ|オモプラッタ|アームバー|固め|タップ|RNC|カラー|ツイスター|スライサー|ギロチン|ノースサウス|ダース')
ALIAS = {'腕十字': '腕ひしぎ十字固め', '十字固め': '腕ひしぎ十字固め', 'RNC': 'リアネイキッドチョーク', '腕ひしぎ腕固め': '腕ひしぎ腕固め'}


def nfkc(s):
    return unicodedata.normalize('NFKC', s).strip()


def promo_of(title):
    t = nfkc(title)
    for pat, key, rule in PROMO:
        if re.search(pat, t, re.I):
            return key, rule
    return None


def body_of(page):
    m = re.search(r'(?s)<div class="mainbody">(.*?)</div>', page)
    b = m.group(1) if m else ''
    b = re.sub(r'(?s)<(script|style)\b.*?</\1>', '', b)
    b = re.split(r"【Today.s\s*Pick", H.unescape(re.sub(r'<[^>]+>', '', re.sub(r'<br\s*/?>', '\n', b))))[0]
    return [x.strip(' \t　\xa0') for x in b.split('\n') if x.strip(' \t　\xa0')]


def event_of(title, lines, posted):
    """(日付, 大会名, 会場)。読めなければ None"""
    head = nfkc(' '.join(lines[:3]))
    m = re.search(r'(\d{1,2})/(\d{1,2})\s*\(([月火水木金土日])[^)]*\)\s*、?\s*(.*?)(?:にて|で)開催', head)
    if not m:
        return None
    y = int(posted[:4]) - (1 if int(m[1]) > int(posted[5:7]) else 0)
    try:
        d = datetime.date(y, int(m[1]), int(m[2]))
    except ValueError:
        return None
    if '月火水木金土日'[d.weekday()] != m[3]:
        return None
    t = nfkc(title)
    n = re.search(r'「([^」]+)」', t) or re.search(r'【結果】\s*(.+?)(?:\s*[::]\s*|\s*主な結果|\s*公式結果|\s*【|$)', t)
    name = re.sub(r'^(ASJJF|プロ柔術|プロアママッチ|.*presents)\s*', '', n[1].strip()).strip()
    name = re.sub(r'^(プロ柔術|プロアママッチ)\s*', '', name)
    v = m[4].rsplit('の', 1)[-1].strip()
    return d.isoformat(), name, v


def method_of(s):
    """(決まり手, 時間)"""
    s = nfkc(s)
    tm = ''
    m = re.match(r'^(\d{1,2})(?::|分)(\d{2})秒?\s*[・、]?\s*(.*)$', s)
    if m:
        tm, s = f'{int(m[1])}:{m[2]}', m[3].strip()
    s = re.sub(r'\s*OT$', '（延長）', s)
    if re.fullmatch(r'-?\d+\s*-\s*\d+(\s*\(?A.*|（延長）)?', s):
        return 'ポイント ' + re.sub(r'\s', '', s).lstrip('-'), tm
    m = re.match(r'^レ[フェ]*リー判定\s*(.*)$', s)
    if m:
        return ('判定 ' + m[1]).strip(), tm
    if re.search(r'反則|DQ|失格', s):
        return '反則', tm
    m = re.match(r'^(サドンデス|ゴールデンスコア)[\s・]*(.*)$', s)
    if m:
        return m[1] + (f'（{m[2]}）' if m[2] else ''), tm
    if SUB.search(s) and len(s) <= 25:
        return f'一本（{ALIAS.get(s, s)}）', tm
    return (s if len(s) <= 20 else ''), tm


def person(s):
    """「名前 / 所属」「名前（所属）」→ (名前, 所属)"""
    s = s.strip(' 　')
    m = (re.match(r'^(.+?)\s+[/／]\s*(.*)$', s) or re.match(r'^(.+?)\s*[（(]([^（()）]*)[)）]\s*$', s)
         or re.match(r'^(.+?)\s*[/／]\s*(.*)$', s))
    n, t = (m[1], m[2]) if m else (s, '')
    n, t = n.strip(' 　'), t.strip(' 　')
    if re.search(r'[一-鿿ぁ-ゟ]', n):
        n = re.sub(r'[\s　]+', '', n)
    elif re.fullmatch(r'[゠-ヿ\s　]+', n):
        n = re.sub(r'[\s　]+', '・', n)
    return n, ('' if t in ('フリー', '無所属', 'Free') else t)


def bouts_of(lines):
    """[(番号, 区分, 名前1, 所属1, 名前2, 所属2, 勝者, 決まり手, 時間)]"""
    out, div, no = [], '', None
    i = 0
    while i < len(lines):
        ln = lines[i]
        m = re.match(r'^第\s*([0-9０-９]+)\s*試合(.*)$', ln)
        if m:
            no, div = int(nfkc(m[1])), ''
            i += 1; continue
        if i + 2 < len(lines) and re.fullmatch(r'(?i)vs\.?', nfkc(lines[i + 1])) and re.match(r'^[○〇◯×✕☓xX△]', ln) and re.match(r'^[○〇◯×✕☓xX△]', lines[i + 2]):
            a, b = ln, lines[i + 2]
            w = ''.join('o' if x[0] in '○〇◯' else 'x' if x[0] in '×✕☓xX' else 'd' for x in (a, b))
            me = lines[i + 3] if i + 3 < len(lines) and not re.match(r'^(■|第\s*[0-9０-９]+\s*試合|【|※)', lines[i + 3]) and not re.match(r'^[○〇◯×]', lines[i + 3]) else ''
            if w in ('ox', 'xo', 'dd'):
                (n1, g1), (n2, g2) = person(a[1:]), person(b[1:])
                mt, tm = method_of(me) if me else ('', '')
                if w == 'dd' and not mt:
                    mt = '引き分け'
                if n1 and n2:
                    out.append([no, div, n1, g1, n2, g2, {'ox': '1', 'xo': '2', 'dd': 'draw'}[w], mt, tm])
            i += 4 if me else 3
            continue
        if not re.fullmatch(r'(?i)vs\.?', nfkc(ln)) and len(ln) <= 45 and not re.search(r'[。！？]', ln):
            div = ln.lstrip('■').strip(' 　')
        i += 1
    if any(x[0] is None for x in out):   # 番号が無い記事はメインから順に書かれている
        for k, x in enumerate(out):
            x[0] = len(out) - k
    return sorted(out, key=lambda x: x[0])


def podium_of(lines):
    rows = []
    for d, pl, n, t in bp.parse(lines):
        if not t or re.match(r'団体', d):
            continue
        rows.append((nfkc(d.lstrip('■')), pl, person(n)[0], t.strip(' 　')))
    return rows


def titles(months):
    import ldblog_titles as lt
    out = []
    for ym in months:
        out += lt.month(BASE + ym + '.html')
    return out


def read(name, root=OUT):
    p = os.path.join(root, name)
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8') as f:
        return list(csv.reader(f, delimiter='\t'))[1:]


def write(name, head, rows):
    with open(os.path.join(OUT, name), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(head)
        w.writerows(rows)


def main():
    dry = '--dry' in sys.argv
    want = [a for a in sys.argv[1:] if a.startswith('http')]
    os.makedirs(OUT, exist_ok=True)
    ev, bo, gy, po, done = (read(x) for x in ('events.tsv', 'bouts.tsv', 'gyms.tsv', 'podium.tsv', 'done.tsv'))
    seen = {r[0] for r in done}
    hand = {(r[1], r[2]) for r in read('events.tsv', os.path.join(ROOT, 'data', 'core'))} | {(r[0], r[1]) for r in read('podium.tsv', os.path.join(ROOT, 'data'))}
    if want:
        arts = [(re.search(r'(\d+)\.html', u)[1], '', '') for u in want]
    else:
        today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date()
        prev = today.replace(day=1) - datetime.timedelta(days=1)
        arts = titles([prev.strftime('%Y-%m'), today.strftime('%Y-%m')])
        print('記事の題名:', len(arts))
    for aid, posted, title in arts:
        if not want and (aid in seen or '【結果】' not in title):
            continue
        if not want and not promo_of(title):
            if not re.search(r'IBJJF|JBJJF|ASJJF|SJJJF|SJJIF|JJFJ', title):
                print('団体が決まっていない結果の記事:', aid, title)
            continue
        url = BASE + aid + '.html'
        page = fetch(url)
        if want:
            m = re.search(r'ブラジルブログ:(.*?) - livedoor Blog', page)
            title = H.unescape(m[1]) if m else ''
            m = re.search(r'class="date[^>]*>\s*(20\d\d)年(\d\d)月(\d\d)日', page)
            posted = '-'.join(m.groups()) if m else ''
        pk = promo_of(title)
        lines = body_of(page)
        e = event_of(title, lines, posted) if pk and posted else None
        if not e:
            print('日付・大会名が読めない:', url, title); continue
        key, rule = pk
        date, name, venue = e
        bs, ps = bouts_of(lines), podium_of(lines)
        print(key, date, name, venue, '試合', len(bs), '入賞', len(ps), url)
        if dry:
            for x in bs:
                print('\t'.join(map(str, x)))
            for x in ps:
                print('\t'.join(x))
            continue
        if not (bs or ps):
            continue
        done.append([aid, posted, title, f'{len(bs)}試合・入賞{len(ps)}件'])
        if not want and date < SINCE or (key, date) in hand:
            done[-1][3] = '手で入れた大会なので入れない'; continue
        if bs:
            old = next((r for r in ev if r[1] == key and r[2] == date), None)
            if old:
                eid = old[0]
                if url not in old[5]:
                    old[5] += ' ' + url
            else:
                eid = 'j' + hashlib.md5(f'{key}|{date}|{methods.event_name(name)}'.encode()).hexdigest()[:8]   # 入賞者だけの大会と同じ番号の作り方（build.py）
                ev.append([eid, key, date, name, venue, url])
            used = {r[1] for r in bo if r[0] == eid}
            for no, d, n1, g1, n2, g2, w, mt, tm in bs:
                no = str(no)
                while no in used:   # 同じ大会の記事が2つに分かれているとき
                    no = str(int(no) + 100)
                used.add(no)
                r = 'グラップリング' if re.search(r'ノーギ|グラップリング|NO-?GI', d, re.I) else '柔術' if re.search(r'帯|道着|道衣', d) else rule
                bo.append([eid, no, '', n1, '', n2, w, mt, '', tm, d, '', r])
                gy += [[eid, no, n, g, url] for n, g in ((n1, g1), (n2, g2)) if g]
        for d, pl, n, t in ps:
            ja, en = (n, '') if re.search(r'[^\x00-\x7f]', n) else ('', n)
            po.append([key, date, name, d, pl, ja, en, t, url, venue, ''])
    if not dry:
        write('events.tsv', EV, ev); write('bouts.tsv', BO, bo); write('gyms.tsv', GY, gy); write('podium.tsv', PO, po)
        write('done.tsv', ['id', 'posted', 'title', 'note'], done)


if __name__ == '__main__':
    main()
