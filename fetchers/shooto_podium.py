"""アマチュア修斗・キッズ修斗・修斗グラップリングの入賞者（優勝・準優勝・第3位）を、日本修斗協会（j-shooto.com）の
「結果速報」「試合結果」の記事から自動で取り込む（作業F 2026-12-16）。

fetchers/ama_shooto.py は ○×の試合だけを読むので、入賞者だけが書かれた「結果速報」の記事（地区選手権・全日本キッズ/ジュニア修斗選手権・
各地のフリーファイトのグラップリングトーナメントなど）が抜けていた。2018〜2026年の分は data/podium.tsv に入れてある（約2,150件）。
ここでは、そのあとに出た記事だけを読む。ama_shooto.yml で ama_shooto.py のあとに動く。

書く場所：data/auto/shooto_podium/podium.tsv（data/podium.tsv と同じ列）・seen.tsv（読んだ記事と入賞者の数）。
大会名・会場は、同じ日の同じ大会（data/core/events.tsv・data/ama_shooto/events.tsv）があればそちらの書き方にそろえる（毎回そろえ直す）。

記事の形：
  ［大会名］… ［日　程］2026年9月27日（日） ［会　場］…
  ◎第8回アマチュア修斗・山口オープントーナメント   ← 部（◎◆★●【 で始まる行か、階級の無い「…トーナメント」の行）
  ■フライ級/6名参加                              ← 区分
  優勝 名前（県/所属）  準優勝 …  第3位 …
1つの区分に優勝が2人出た記事（部の読み落とし）は、その区分を入れない。1名参加の区分も入れない。

使い方: python3 fetchers/shooto_podium.py [保存した記事のファイル…]   （ファイルを渡すと表示だけ）
"""
import collections
import datetime
import difflib
import html
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ama_shooto import get, read, write   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
OUT = os.path.join(DATA, 'auto', 'shooto_podium')
COLS = ['promotion', 'date', 'event_name_ja', 'division', 'place', 'name_ja', 'name_en', 'team', 'source_url', 'venue', 'entrants']
LISTS = ['https://j-shooto.com/category/amateur/amateur-result/', 'https://j-shooto.com/category/amateur/amateur-result/kids-result/']
PREF = ('北海道 青森 岩手 宮城 秋田 山形 福島 茨城 栃木 群馬 埼玉 千葉 東京 神奈川 新潟 富山 石川 福井 山梨 長野 岐阜 静岡 愛知 三重 滋賀 京都 '
        '大阪 兵庫 奈良 和歌山 鳥取 島根 岡山 広島 山口 徳島 香川 愛媛 高知 福岡 佐賀 長崎 熊本 大分 宮崎 鹿児島 沖縄').split()
PLACE = re.compile(r'^[・◎○●※☆]?\s*(優\s*勝|準\s*優\s*勝|第?\s*[3三]\s*位)\s*[:・…]*\s*([^\s:┛┓┏┗━─┫┤│┃].*)$')   # 「優勝━┛判定2-1」はトーナメント表の線
NINZU = re.compile(r'[\s/(]*(\d+)\s*[名人]')


def lines_of(page):
    s = re.sub(r'(?s)<(script|style).*?</\1>', '', page)
    t = html.unescape(re.sub(r'<[^>]*>', '', re.sub(r'<br.*?>|</p>|</div>|</li>|</tr>|</h\d>', '\n', s)))
    k = t.find('HOME')
    e = t.find('\nTweet', max(k, 0))
    t = t[max(k, 0):e if e > 0 else None]
    t = unicodedata.normalize('NFKC', t.replace('髙', '').replace('﨑', '')).replace('', '髙').replace('', '﨑')
    return [x for x in (re.sub(r'\s+', ' ', x).strip() for x in t.split('\n')) if x]


def section(x):
    if re.search('グラップリング|寝試合|組技', x):
        a = re.search('ビギナー|エキスパート|アドバンス', x)
        return 'グラップリング' + (' ' + a[0] if a else '')
    for k, v in (('キッズ', 'キッズ修斗'), ('ジュニア', 'ジュニア修斗'), ('ルーキー', 'ルーキートーナメント'), ('新人戦', '新人戦'),
                 ('オープン', 'オープントーナメント'), ('ビギナー', 'ビギナー修斗'), ('エキスパート', 'エキスパート')):
        if k in x:
            return v
    return None


def team(g):
    g = re.sub(r'^[ぁ-んァ-ヶー・\s同左]+[)(]', '', g)   # 読みがなの（ ）が先にある書き方
    for p in PREF:
        if g.startswith(p + '/'):
            g = g[len(p) + 1:]
        g = re.sub('/' + p + '[県府都]?$', '', g)
    g = re.sub(r'\)(?:※.*|.?)$', '', g) if '(' not in g else g
    return '' if g == '無所属' else g.strip()


def division(h):
    m = NINZU.search(h)
    n = m[1] if m and '生' not in h else ''
    if n:
        h = h[:m.start()]
    h = re.sub(r'^[◾️\s]+|[:※\s/(]+$', '', h)
    return re.sub(r'キッズ (\d)', r'キッズ\1', h).replace('( ', '('), n


def parse(page):
    """記事 → (大会名, 日付, 会場, [(区分, 順位, 名前, 所属, 参加人数)])。読めなければ入賞者は空"""
    L = lines_of(page)
    name = date = ven = head = sec = ''
    got = []
    for q, x in enumerate(L):
        m = re.match(r'^[\[【]\s*(大会名称?|日\s*程|日\s*時|開催日|会\s*場|場\s*所)\s*[\]】]\s*(.*)$', x)
        if m:
            k, v = re.sub(r'\s', '', m[1]), m[2].strip() or (L[q + 1] if q + 1 < len(L) else '')
            if k.startswith('大会'):
                name = re.sub(r'\[会 ?場\].*', '', v).strip()
            elif k in ('会場', '場所'):
                ven = re.sub(r'\[所在地\].*|〒.*|住所.*', '', v).strip()
            else:
                g = re.search(r'(20\d\d)\s*年\s*(\d+)\s*月\s*(\d+)\s*日', v)
                date = '%s-%02d-%02d' % (g[1], int(g[2]), int(g[3])) if g else ''
            continue
        m = PLACE.match(x)
        if m:
            g = re.match(r'^([^(/]+?)\s*[(/]\s*(.*?)\)*$', m[2])
            nm, gy = (g[1], team(g[2])) if g else (m[2], '')
            nm = re.sub(r'\s', '', nm) if re.search(r'[぀-ヿ㐀-鿿]', nm) else nm.strip()
            if head and re.match(r'^[぀-ヿ㐀-鿿々ーA-Za-z・.\'\s豈-﫿]{2,30}$', nm) and nm not in ('該当者なし', 'なし'):
                d, n = division(head)
                if d and n != '1':
                    got.append((d, {'優': 1, '準': 2}.get(m[1][0], 3), nm, gy, n))
        elif x in ('ビギナー修斗', 'アマチュア修斗', '修斗グラップリング'):
            sec, head = {'ビギナー修斗': 'ビギナー修斗', 'アマチュア修斗': '', '修斗グラップリング': 'グラップリング'}[x], ''
        elif (len(x) < 70 and not re.match(r'^[\[【]\s*(大会|主|協|認|後|特別)', x) and not re.search(r'\d\s*kg|級', x) and section(x) is not None
              and (x[0] in '◎◆★●【' or ('トーナメント' in x and '名' not in x))):
            sec, head = section(x), ''
        elif (x[0] == '■' and len(x) < 60) or (len(x) < 70 and re.search(r'級|契約|部門|kg|トーナメント|無差別', x)):
            h = re.sub(r'^[■◆●◇□★・\[【]+|[\]】]$', '', x).strip()
            own = section(h)
            head = h if not sec or (own and (own[:3] == 'グラップ'[:3] or sec[:3] != 'グラップ'[:3])) else sec + ' ' + h
    c = collections.Counter((d, p) for d, p, *_ in got)
    bad = {d for (d, p), n in c.items() if (p < 3 and n > 1) or n > 2}
    return name, date, ven, [r for r in got if r[0] not in bad]


def key(s):
    return re.sub(r'アマチュア修斗|アマ修斗|選手権大会|選手権|大会|\W', '', s)


def same_event(date, name, evs):
    """同じ日の同じ大会（名前が半分以上同じ）"""
    best, bs = None, 0.6
    for e in evs.get(date, []):
        a, b = key(name), key(e['name'])
        s = 0.9 if a and b and (a in b or b in a) else difflib.SequenceMatcher(None, a, b).ratio()
        if s >= bs:
            best, bs = e, s
    return best


def run(getter=get):
    evs = collections.defaultdict(list)
    for e in read(os.path.join(DATA, 'core', 'events.tsv')):
        if e['promotion'] in ('shooto_ama', 'shooto'):
            evs[e['date']].append(e)
    for e in read(os.path.join(DATA, 'ama_shooto', 'events.tsv')):
        evs[e['date']].append(dict(e, promotion='shooto_ama'))
    rows, seen = read(os.path.join(OUT, 'podium.tsv')), read(os.path.join(OUT, 'seen.tsv'))
    with open(os.path.join(DATA, 'podium.tsv'), encoding='utf-8') as f:
        hand = [x.split('\t')[:9] for x in f if x.startswith('shooto')]
    done = {s['url'] for s in seen} | {h[8] for h in hand}
    have = {(h[1], re.sub(r'\s', '', h[5] or h[6])) for h in hand} | {(r['date'], re.sub(r'\s', '', r['name_ja'] or r['name_en'])) for r in rows}
    urls = []
    for u in LISTS:
        for x in re.findall(r'href="(https://j-shooto\.com/20\d\d/\d\d/\d\d/[^"#]+)"', getter(u) or ''):
            if x not in urls and x not in done and x >= 'https://j-shooto.com/2026/12/14/':   # それより前の記事は手で入れた
                urls.append(x)
    for u in urls:
        page = getter(u)
        if not page:
            continue
        name, date, ven, got = parse(page)
        m = re.match(r'https://j-shooto\.com/(\d+)/(\d+)/(\d+)', u)
        days = (datetime.date(*map(int, m.groups())) - datetime.date.fromisoformat(date)).days if date else 0
        if date and not 0 <= days <= 120:   # 年の書き間違い（2026年の記事の「2025年4月26日」）
            date = m[1] + date[4:]
        n = 0
        for d, p, nm, gy, en in got if name and date else []:
            if (date, re.sub(r'\s', '', nm)) in have:   # 速報と試合結果の両方の記事があるとき
                continue
            ja = bool(re.search(r'[぀-ヿ㐀-鿿]', nm))
            rows.append(dict(zip(COLS, ['shooto_ama', date, name, d, str(p), nm if ja else '', '' if ja else nm, gy, u, ven, en])))
            n += 1
        have |= {(date, re.sub(r'\s', '', g[2])) for g in got}
        seen.append({'url': u, 'date': date, 'title': name, 'n': str(n)})
        print(date, name, n, u)
    for r in rows:
        e = same_event(r['date'], r['event_name_ja'], evs)
        if e:
            r['promotion'], r['event_name_ja'], r['venue'] = e['promotion'], e['name'], e.get('venue') or r['venue']
    os.makedirs(OUT, exist_ok=True)
    write(os.path.join(OUT, 'podium.tsv'), COLS, rows)
    write(os.path.join(OUT, 'seen.tsv'), ['url', 'date', 'title', 'n'], seen)


if __name__ == '__main__':
    if sys.argv[1:]:
        for p in sys.argv[1:]:
            r = parse(open(p, encoding='utf-8', errors='replace').read())
            print(r[:3], len(r[3]))
            for x in r[3]:
                print('  ', *x)
    else:
        run()
