"""アマチュアキックボクシングの大会「NEXT☆LEVEL」（関西・中四国・関東など。2018年〜）の全試合を、BOUTREVIEW の試合結果の記事から取り込む（作業E 13回目）。

fetchers/boutreview_kick.py はアマチュア・ジュニアの試合と大会を入れない決まりなので、この大会だけ別に読む（読み方は boutreview_kick.parse をそのまま使う）。
書く所：data/mh_next_level_br/events.tsv・bouts.tsv（mh_* と同じ形。最後に rule の列。ルールは全部「アマチュア（立ち技）」）。大会の番号は BOUTREVIEW の記事の番号。
週刊ファイトから入れた大会（data/mh_next_level_kick）と同じ日のものは、build.py が1つの大会にまとめ、抜けた試合だけ足す。
毎週（.github/workflows/next_level.yml）新しい記事100本だけ読み、記事ごとに入れ替える。

記事の形：「第1試合 ジュニアD 35kg以下 1分2R」「○ 選手（所属）」「× 選手（所属）」「判定3-0」。
クラスは見出しに書くか、「▼ジュニア Cクラス1分2R」の区切りの行に書く（区切りの行は、その下の試合の見出しに足す）。

使い方: python3 fetchers/next_level.py [--all | 保存した記事の JSON]
"""
import csv
import html as H
import json
import os
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boutreview_kick as BK   # noqa: E402

OUT = os.path.join(BK.ROOT, 'data', 'mh_next_level_br')
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video', 'rule']
TITLE = re.compile(r'NEXT\s*[☆★]\s*LEVEL', re.I)
API = 'https://www.boutreview.com/3/wp-json/wp/v2/posts?{}&per_page=50&page={}&_fields=id,date,link,title,content'
SEC = re.compile(r'^[▼◆■●【〈<]?\s*((?:NEXT☆LEVEL)?\s*(?:ジュニア|Jr\.?|一般|キッズ|女子|マスターズ|中学|小学|TOP☆RUN|タイトルマッチ|プロ|アマチュア).{0,60})$', re.I)
NUM = re.compile(r'^[●■◆]?\s*(?:(?:\S{1,2}|[A-Z]コート)\s+)?第\s*(\d+)\s*試合\s*[:：]?\s*(.*)$')   # 「西 第1試合」「●剣 第1試合」「Aコート 第3試合」（リングが2つの大会）


def prep(lines):
    """区切りの行（クラス）を、その下の試合の見出しに足す"""
    out, sec, inbout, no = [], '', 0, 0
    nums = [m[1] for m in map(NUM.match, lines) if m and not re.search('VS', m[2])]
    renum = len(set(nums)) < len(nums) * 0.8   # リングが2つの大会は番号が重なるので、上から順に付け直す
    fs = []   # この試合の選手の行（印だけ）
    for x in lines:
        x = re.sub('[\u200b-\u200f\ufeff]', '', x).strip().replace('\ue020', '角')   # 「西角まりあ」の角だけ特別な文字で書かれている（item_83146 では「西角」）
        if inbout > 0:
            x = re.sub(r'^[×○]\s*(?=\d\s*R)', '', x)                                     # 「×2RTKO」
            x = re.sub(r'^([○◎×△])\s*\(([^()]+)\)\s*([^()]+)$', r'\1\3(\2)', x)       # 「×(岩崎道場)梼原健太」
            x = re.sub(r'^(?:ex|EX|延長)\s*(?:判定)?\s*(\d)\s*-\s*(\d).*$', r'延長判定\1-\2', x)   # 「ex判定0-3」「ex0-2」「延長3-0(…) 本戦1-1」
            x = re.sub(r'^(?:ex|EX)\s*(T?KO)', r'延長\1', x)
            x = re.sub(r'^チェアマン判定.*$', '判定', x)                                        # 「チェアマン判定 青」（勝者は印で決める）
            x = '反則' if len(fs) == 2 and x[:1] == '※' and re.search('失格|反則負け', x) else x   # 「※村田が…累積で失格、柚山の勝利」
            if len(fs) == 1 and fs[0] in '○◎×' and re.match(r'^[^○◎×△\d※★判延第][^()]{0,20}\([^()]+\)$', x):   # 片方だけ印の無い書き方
                x = ('×' if fs[0] in '○◎' else '○') + x
            if re.match(r'^[○◎×△]', x):
                fs.append(x[0])
        m = NUM.match(x)
        if m:
            head = m[2].strip()
            if sec and not re.search(r'ジュニア|Jr|一般|クラス|キッズ|[ABCD]級', head, re.I):
                head = (sec + ' ' + head).strip()
            no += 1
            fs = []
            out.append('第%s試合 %s' % (no if renum else m[1], head))
            inbout = 3
            continue
        s = SEC.match(x)
        if (s or x[:1] in '▼◆■') and not re.search(r'選手賞|BOUT賞|○|×|◎|。|VS', x) and len(x) <= 70 and (x[:1] in '▼◆■【〈<' or re.search('クラス', x)) and inbout <= 0:
            sec = re.sub(r'^[▼◆■●【〈<\s]+|[】〉>\s]+$', '', x)
            sec = '' if re.search(r'試合結果|受賞', sec) else sec
            out.append('')
            continue
        inbout -= 1
        out.append(x)
    return [x for x in out if x]


def parse(p):
    lines = prep(BK.body_lines(p['content']['rendered']))
    keep = BK.SKIP_HEAD
    BK.SKIP_HEAD = r'エキシ|柔術|グラップリング|MMA|総合|空手'
    try:
        ev, bouts = BK.parse(lines, loose=False)
    finally:
        BK.SKIP_HEAD = keep
    heads = {m[1]: m[2] for m in (NUM.match(x) for x in lines) if m}
    if ev['date']:
        ev['date'] = BK.fix_year(ev['date'], p['date'])
    t = unicodedata.normalize('NFKC', H.unescape(p['title']['rendered']))
    nm = re.search(r'(関西|中四国|関東|東海|九州|北陸|中部|近畿)\s*(?:&\s*\S+\s*)?(\d+)?', ev['name'] or '') or re.search(r'LEVEL.{0,4}(関西|中四国|関東|東海|九州|北陸|中部|近畿)\s*(\d+)?', t)
    kn = re.search(r'LEVEL\s*(\d{2,3})\b', ev['name'] or '')
    ev['name'] = 'NEXT☆LEVEL ' + (nm[1] + (nm[2] or '') if nm else ('関西' + kn[1] if kn else '')) if nm or kn else 'NEXT☆LEVEL'   # 番号だけの回（75・92・93・96 など）は関西の通し番号
    out = []
    for b in bouts:
        title = re.sub(r'\s+', ' ', heads.get(b['match_no'], b['title']) or b['title']).strip()
        b = dict(b, title=title, rule='アマチュア（立ち技）', sb_id=str(p['id']))
        if b['winner'] == 'draw' and re.match('判定', b['method']):
            b['method'] = '引き分け（%s）' % b['method']
        if not b['round'] and not re.search('延長|負傷', b['method']) and re.match(r'判定|引き分け', b['method']):
            q = re.search(r'(?:(\d)分)?(?:(\d\d)秒)?\s*[×x]?\s*(\d)\s*R', title)
            if q and (q[1] or q[2]):
                b['round'], b['time'] = q[3], '%d:%02d' % (int(q[1] or 0), int(q[2] or 0))
        if re.match(r'\d\s*R\b', b['method']):   # 「1R 0分11秒」とだけ書かれたもの（決まり手が分からない）
            b['method'] = ''
        out.append(b)
    ev.update(sb_id=str(p['id']), url=p['link'])
    return ev, out, len(heads)


def read(f):
    f = os.path.join(OUT, f)
    return list(csv.DictReader(open(f, encoding='utf-8', newline=''), delimiter='\t', quoting=csv.QUOTE_NONE)) if os.path.exists(f) else []


def main():
    a = sys.argv[1:]
    if a and not a[0].startswith('--'):
        posts = json.load(open(a[0]))
        posts = list(posts.values()) if isinstance(posts, dict) else posts
    else:
        posts = []
        for n in range(1, 10 if a else 3):
            page = BK.get(API.format('categories=2&search=NEXT%E2%98%86LEVEL', n))
            if not page or not page.strip().startswith('['):
                break
            d = json.loads(page)
            posts += d
            if len(d) < 50:
                break
            time.sleep(1)
    evs, bts = {r['sb_id']: r for r in read('events.tsv')}, {}
    for r in read('bouts.tsv'):
        bts.setdefault(r['sb_id'], []).append(r)
    n = 0
    for p in posts:
        if not TITLE.search(unicodedata.normalize('NFKC', H.unescape(p['title']['rendered']))):
            continue
        ev, b, heads = parse(p)
        if not ev['date'] or not b:
            print('読めない記事', p['link'], ev['date'], heads)
            continue
        if heads - len(b) >= 3:
            print('読めない試合が多い', p['link'], '見出し', heads, '試合', len(b))
        if len(b) < len(bts.get(ev['sb_id'], [])) * 0.9:
            continue
        evs[ev['sb_id']], bts[ev['sb_id']] = ev, b
        n += 1
    if not n:
        sys.exit('1つも読めなかった')
    os.makedirs(OUT, exist_ok=True)
    order = sorted(evs.values(), key=lambda e: (e['date'], e['sb_id']))
    for f, cols, rows in (('events.tsv', EV, order), ('bouts.tsv', BT, [r for e in order for r in bts[e['sb_id']]])):
        with open(os.path.join(OUT, f), 'w', encoding='utf-8', newline='') as fp:
            fp.write('\t'.join(cols) + '\n')
            for r in rows:
                fp.write('\t'.join(re.sub(r'[\t\r\n]', ' ', r.get(c) or '') for c in cols) + '\n')
    print('大会', len(evs), '試合', sum(len(v) for v in bts.values()))


if __name__ == '__main__':
    main()
