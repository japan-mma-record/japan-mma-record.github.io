"""J-NETWORK のアマチュア大会（J-GROW・アマチュア全日本選手権・アマチュアチャンピオンシップ）の主催者のブログの試合結果を読む（作業B 20回目。一度だけ）。

読む所：https://ameblo.jp/jgrow-kickboxing/entry-番号.html（2010年11月〜2014年8月の結果の記事。2014年11月からの大会は data/mh_jgrow に前からある〔作業E〕）。
書く所：data/mh_jgrow_old/events.tsv・bouts.tsv（団体 j_network_ama）。
形（大会ごとに違う）：「第1試合 Bリーグ 1分30秒2R フェザー級」の見出しと、「○A［ジム］VS ×B［ジム］」の1行か、選手ごとの2行。結果は見出しの後ろか、次の行。
勝者は ○×△ の印だけで決める（印の無い試合・片方だけの印で決まらない試合は、決まらないまま入れる）。点と印が合わない試合は勝者を空にする。
判定の R・時間は、見出しに「1分30秒2R」と書いてあり、延長でない試合だけに入れる。

使い方: python3 fetchers/jgrow_blog.py 保存したページのフォルダ（index.txt と out/番号.html）
"""
import html
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'mh_jgrow_old')
GG, SF = '東京・ゴールドジムサウス東京アネックス', '東京・新宿FACE'
# 記事の番号 → 日付・大会名・会場（記事の題と本文から。2つの記事に分かれた大会は同じ日付）
# 2012年8月19日（J-GROW42）・10月7日（第6回全日本）・2013年5月4日（第7回全日本）は、eFight などの記事から全試合が前からあるので読まない（この読み方と勝者・点が全部合うことを確かめた）
# 2010年11月14日の第4回全日本の記事は入賞者だけ（全試合は www.j-grow.jp。今は無い）
EV = {
    '10957318065': ('2011-07-17', 'J-GROW39', GG),
    '11015157330': ('2011-09-11', '第5回J-NETWORKアマチュア全日本選手権大会', GG),
    '11104857614': ('2011-12-11', 'PRE J-FIGHT', SF),
    '11156928337': ('2012-02-05', 'アマチュアチャンピオンシップトーナメント', GG),
    '11251146051': ('2012-05-13', 'J-GROW40', SF),
    '11251148333': ('2012-05-13', 'J-GROW40', SF),
    '11309802574': ('2012-07-22', 'J-GROW41～大森サバイバル～', GG),
    '11424796574': ('2012-12-09', 'J-GROW in SHINJUKU～vol.1～', SF),
    '11497848310': ('2013-03-24', '第2回アマチュアチャンピオンシップトーナメント', SF),
    '11559701004': ('2013-06-23', 'J-GROW in SHINJUKU～vol.2～', SF),
    '11586949582': ('2013-08-04', 'J-GROW43～ザ☆スクールウォーズ2～', GG),
    '11671860306': ('2013-11-03', '第8回J-NETWORKアマチュア全日本選手権大会～秋の陣～', GG),
    '11729791286': ('2013-12-14', 'J-GROW in SHINJUKU～vol.3～', SF),
    '11769105359': ('2014-02-09', '第9回J-NETWORKアマチュア全日本選手権大会～冬の陣～', GG),
    '11822515440': ('2014-04-13', '第3回アマチュアチャンピオンシップトーナメント', SF),
    '11882902933': ('2014-06-22', 'J-GROW in SHINJUKU～vol.4～', SF),
    '11915411355': ('2014-08-24', 'J-GROW44～大森サバイバル2014～', GG),
}
MARK = str.maketrans({'◯': '○', '〇': '○', '◎': '○', '☓': '×', '✕': '×', '✖': '×', '╳': '×', '△': '△', '▲': '△', '‐': '-', '−': '-', '–': '-', '—': '-', '㎏': 'kg', '［': '[', '］': ']', '（': '(', '）': ')', '【': '[', '】': ']'})
NAME = r"(?P<n%d>[^\[\]()○×△]+?)"
FI = r"(?P<a%d>[○×△])?\s*※?\s*" + NAME + r"\s*[\[(](?P<g%d>[^\[\]()]+)[\])]?\s*※?\s*(?P<b%d>[○×△])?"
PAIR = re.compile((FI % (1, 1, 1, 1)) + r"\s*(?:VS|vs|Vs|判定|KO|/)\s*" + (FI % (2, 2, 2, 2)))
HEAD = re.compile(r'^第\s*(\d+)\s*試合\s*(.*)$')
STOP = re.compile(r'^(?:ブログトップ|AD$|次へ$|いいね|コメント|リブログ|テーマ：|同じテーマ|以上(?:です|、)|※当日|記事一覧$)')
RT = re.compile(r"(?:(\d)\s*R)?\s*(\d)\s*['‘’`´′分:]\s*(\d\d?)\s*(?:[\"”“″秒]|''|’’)?")


def norm(s):
    s = unicodedata.normalize('NFKC', html.unescape(s).translate(MARK)).translate(MARK)
    return re.sub(r'\s+', ' ', s).strip()


def lines(p):
    s = open(p, encoding='utf-8', errors='replace').read()
    s = re.sub(r'(?is)<(script|style).*?</\1>', '', s)
    s = re.sub(r'(?i)<(?:br|/p|/div|/li|/h\d)[^>]*>', '\n', s)
    ls = [x for x in (norm(x) for x in re.sub(r'<[^>]+>', '', s).split('\n')) if x]
    # 記事の書き落とし（かっこ・「試」の字）を補う
    return [re.sub(r'^第\s*(\d+)\s*合 ', r'第\1試合 ', x).replace('山下 敦ルートキックボクシングスタジオ]', '山下 敦[ルートキックボクシングスタジオ]').replace('「KIBAマーシャルアーツクラブ」', '[KIBAマーシャルアーツクラブ]') for x in ls]


def nm(s):
    s = re.sub(r'^[※\s]+|[※\s]+$', '', s)
    return re.sub(r'\s+', '', s) if re.search(r'[ぁ-んァ-ヶ一-龥]', s) else s


def result(t, w, clock):
    """結果の文 → 決まり手, R, 時間, 勝者（点と印が合わないときは空）"""
    t = t.replace('判 定', '判定')
    d = re.search(r'延長.*?(\d)\s*-\s*(\d)', t)
    m = re.search(r'判定(?:ドロー)?\s*(\d)\s*-\s*(\d)', t)
    if d:
        a, b = int(d[1]), int(d[2])
        if w in '12' and w and (a > b) != (w == '1') and a != b:
            w = ''
        return '延長判定%d-%d' % (max(a, b), min(a, b)), '', '', w
    if '反則' in t:
        return '反則', '', '', w
    k = re.search(r'T?KO', t)
    if k and not m:
        x = RT.search(t)
        r = re.search(r'(\d)\s*R', t)
        return k[0] + (clean if (clean := paren(t)) else ''), r[1] if r else '', '%d:%02d' % (int(x[2]), int(x[3])) if x and int(x[3]) < 60 else '', w
    p = re.search(r'(?<!\d)(\d\d?)\s*-\s*(\d\d?)(?!\d)', t)
    if p and 'ポイント先取' in t:
        a, b = int(p[1]), int(p[2])
        if w in ('1', '2') and (a > b) != (w == '1'):
            w = ''
        x, r = RT.search(t), re.search(r'(\d)\s*R', t)
        if max(a, b) >= 10:
            return 'ポイント先取（%d-%d）' % (max(a, b), min(a, b)), r[1] if r else '', '%d:%02d' % (int(x[2]), int(x[3])) if x else '', w
        return 'ポイント判定%d-%d' % (max(a, b), min(a, b)), clock[0], clock[1], w
    if m:
        a, b = int(m[1]), int(m[2])
        if w == 'draw' or a == b or 'ドロー' in t or max(a, b) < 2:
            s = '引き分け（判定%d-%d）' % (max(a, b), min(a, b))
            return s, clock[0], clock[1], 'draw' if w in ('draw', '') else ''
        if w in ('1', '2') and (a > b) != (w == '1'):
            w = ''
        return '判定%d-%d' % (max(a, b), min(a, b)), clock[0], clock[1], w
    if w == 'draw' or re.search('引き?分け|ドロー', t):
        return '引き分け', clock[0] if '延長' not in t else '', clock[1] if '延長' not in t else '', w
    if '判定' in t:
        return '判定', clock[0] if '延長' not in t else '', clock[1] if '延長' not in t else '', w
    return '', '', '', w


def paren(t):
    m = re.search(r'\(([^()\d]{2,14})\)', t)
    return '（%s）' % m[1].strip() if m and re.search('パンチ|キック|膝|ヒザ|ハイ|ロー|ミドル|フック|ストレート|ダウン|ボディ|タオル|レフェリー|連打', m[1]) else ''


def parse(ls):
    rows, sec, i, bad = [], '', 0, []
    while i < len(ls):
        x = ls[i]
        if re.match(r'^[◆■◇▼▽<\[]', x) and not HEAD.match(x):
            sec = x if re.search('リーグ|トーナメント|CUP|ワンマッチ', x) and not re.search('優勝|賞|結果は|勝者|入賞', x) else ''
        h = HEAD.match(x)
        if not h:
            i += 1
            continue
        j = i + 1
        while j < len(ls) and j < i + 8 and not HEAD.match(ls[j]) and not re.match(r'^[◆■◇▼▽<]', ls[j]) and not STOP.match(ls[j]):
            j += 1
        body = ' '.join(ls[i + 1:j])
        no, t = int(h[1]), h[2]
        q = PAIR.search(body)
        if not q and len(ls[i + 1:j]) >= 2:
            a, b = (re.match((FI % (1, 1, 1, 1)) + r'\s*(.*)$', ls[i + 1]), re.match((FI % (2, 2, 2, 2)) + r'\s*(.*)$', ls[i + 2]) if i + 2 < j else None)
            if a and b and a['a1'] and b['a2']:
                q, rest = dict(a.groupdict(), **b.groupdict()), ' '.join(ls[i + 3:j])
            else:
                q = None
        elif q:
            rest, q = body[:q.start()] + ' ' + body[q.end():], q.groupdict()
        if not q:
            bad.append((no, t, body[:120]))
            i = j
            continue
        a, b = q['a1'] or q['b1'] or '', q['a2'] or q['b2'] or ''
        w = 'draw' if '△' in a + b else '1' if a == '○' and b != '○' or b == '×' and a != '×' else '2' if b == '○' and a != '○' or a == '×' and b != '×' else ''
        c = re.search(r'(\d)\s*分\s*(30\s*秒)?\s*[×xX]?\s*(\d)\s*(?:R|ラウンド)', t)
        clock = (c[3], '%s:%s' % (c[1], '30' if c[2] else '00')) if c else ('', '')
        me = result(t.replace(c[0], ' ') + ' ' + rest if c else t + ' ' + rest, w, clock)
        ti = re.sub(r'\s*(?:T?KO|判定|引き?分け|ドロー)\s*$', '', re.sub(r'※.*$', '', t.replace(c[0], ' ') if c else t))
        if sec and not re.search('リーグ|CUP|トーナメント', ti):
            ti = re.sub(r'^[◆■◇▼▽<\[\s]+|[>\]\s]+$|\s*試合結果|\s*対戦結果', '', sec) + ' ' + ti
        ti = re.sub(r'\s+', ' ', ti).replace('バンダム', 'バンタム').replace('ウエルター', 'ウェルター').replace('女子 ', '女子').strip()
        for k in ('g1', 'g2'):
            q[k] = re.sub(r'\s*/\s*(?:小学|中学|高校|夷隅).*$', '', q[k])   # 学年は載せない
        rows.append(dict(match_no=no, label='', title=ti, fighter1=nm(q['n1']), gym1=nm(q['g1']), fighter2=nm(q['n2']), gym2=nm(q['g2']), winner=me[3], method=me[0], round=me[1], time=me[2], video='', rule='アマチュア（立ち技）'))
        i = j
    return rows, bad


# 見出しに試合時間の無い試合の R・時間（大会の募集の記事の表から）
#   ワンマッチ：男子A 2分2R・B 1分30秒2R・C 1分2R、女子A 1分30秒2R・B 1分2R（2011年7月〜2014年4月の募集の記事で同じ。延長なし）→ 見出しに時間の無い 2012年5月13日の大会に使う
#   トーナメント：男子A 3分1R・B 2分1R、女子A 2分1R・B 1分30秒1R、延長1分（entry-11610811363・11737356366・11775422121）→ 延長を「延長3-0」と書き分けている大会だけに使う
ONE = {('男子', 'A'): ('2', '2:00'), ('男子', 'B'): ('2', '1:30'), ('男子', 'C'): ('2', '1:00'), ('女子', 'A'): ('2', '1:30'), ('女子', 'B'): ('2', '1:00'), ('女子', 'C'): ('2', '1:00')}
TOUR = {('男子', 'A'): ('1', '3:00'), ('男子', 'B'): ('1', '2:00'), ('女子', 'A'): ('1', '2:00'), ('女子', 'B'): ('1', '1:30')}


def full_time(date, title, meth):
    g = re.findall(r'([A-C])リーグ', title)
    if len(g) != 1 or 'ジュニア' in title or not re.match(r'判定|引き分け', meth):
        return '', ''
    k = ('女子' if '女子' in title else '男子', g[0])
    if date == '2012-05-13' and 'トーナメント' not in title:
        return ONE.get(k, ('', ''))
    if date in ('2013-06-23', '2014-02-09', '2014-04-13') and 'トーナメント' in title and re.match(r'判定', meth):
        return TOUR.get(k, ('', ''))
    return '', ''


def main():
    d = sys.argv[1]
    ev, bt = {}, []
    for l in open(os.path.join(d, 'index.txt'), encoding='utf-8'):
        n, code, _, u = l.split(' ', 3)
        k = re.search(r'entry-(\d+)', u)
        if code != '200' or not k or k[1] not in EV:
            continue
        rows, bad = parse(lines(os.path.join(d, 'out', n + '.html')))
        dt, name, ven = EV[k[1]]
        sid = dt.replace('-', '')
        print(dt, name, len(rows), '試合', '読めない', bad)
        if not rows:
            continue
        ev.setdefault(sid, dict(sb_id=sid, date=dt, name=name, venue=ven, url=u.strip()))
        for r in rows:
            if not r['round'] and not r['time']:
                r['round'], r['time'] = full_time(dt, r['title'], r['method'])
        bt += [dict(r, sb_id=sid) for r in rows]
    os.makedirs(OUT, exist_ok=True)
    for fn, h, rs in (('events.tsv', 'sb_id date name venue url'.split(), sorted(ev.values(), key=lambda e: e['date'])), ('bouts.tsv', 'sb_id match_no label title fighter1 gym1 fighter2 gym2 winner method round time video rule'.split(), sorted(bt, key=lambda b: b['sb_id']))):
        with open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='') as f:
            f.write('\t'.join(h) + '\n' + ''.join('\t'.join(str(r.get(x, '') or '') for x in h) + '\n' for r in rs))
    print(len(ev), '大会', len(bt), '試合')


if __name__ == '__main__':
    main()
