#!/usr/bin/env python3
"""全日本新人王戦を「ボクシングニュース Box-on!」（boxingnewsboxon.blogspot.com、2009年5月〜2013年8月）の結果の記事から読む（作業2 2026-12-21）。

  python3 fetchers/boxing_shinjinou_boxon.py parse <フォルダ>
      … textdump.yml（links=html）で取った feeds/posts/default?q=新人王&max-results=150&start-index={1,151} を読み、
        data/boxing_shinjinou/boxon.tsv を作る（merge は boxing_shinjinou_tk.py の merge が boxon.tsv も当てる）。

POSTS は人が記事を読んで書いた表（記事の URL の終わり, 試合の日, 会場, 地区, 回戦, 全部が新人王戦か）。
「全部」でない記事は、行に「新人王」と書いてある試合だけを読む。行の左が勝者（どの記事にもそう書いてある）。不戦・棄権は試合にしない。
"""
import csv, glob, html, os, re, sys, unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_shinjinou_jbc as JB
KO, KY, KU = '東京・後楽園ホール', '九電記念体育館', '刈谷市あいおいホール'
POSTS = [
    ('2009/05/blog-post_8585.html', '2009-05-22', KO, '東日本', '予選', 1),
    ('2009/05/25.html', '2009-05-25', KO, '東日本', '予選', 1),
    ('2009/06/blog-post_05.html', '2009-06-05', KO, '東日本', '予選', 1),
    ('2009/06/blog-post_1092.html', '2009-06-16', KO, '東日本', '予選', 0),
    ('2009/06/18.html', '2009-06-18', KO, '東日本', '予選', 1),
    ('2009/06/20.html', '2009-06-20', '', '東日本', '予選', 0),
    ('2009/06/blog-post_25.html', '2009-06-24', KO, '東日本', '予選', 0),
    ('2009/07/blog-post_03.html', '2009-07-02', KO, '東日本', '予選', 0),
    ('2009/07/blog-post_2582.html', '2009-07-03', KO, '東日本', '予選', 0),
    ('2009/07/blog-post_4651.html', '2009-07-06', KO, '東日本', '予選', 0),
    ('2009/07/21.html', '2009-07-21', KO, '東日本', '準々決勝', 1),
    ('2009/08/blog-post_6783.html', '2009-08-03', KO, '東日本', '準々決勝', 1),
    ('2009/08/4.html', '2009-08-04', KO, '東日本', '準々決勝', 1),
    ('2009/08/blog-post_19.html', '2009-08-19', KO, '東日本', '準々決勝', 1),
    ('2009/09/blog-post_25.html', '2009-09-24', KO, '東日本', '準決勝', 1),
    ('2009/09/66.html', '2009-09-25', KO, '東日本', '準決勝', 1),
    ('2009/09/blog-post_27.html', '2009-09-26', '福岡・クローバープラザ', '西日本・西部日本', '対抗戦', 1),
    ('2009/11/blog-post_04.html', '2009-11-03', KO, '東日本', '決勝', 1),
    ('2009/11/blog-post_5503.html', '2009-11-14', '', '全日本', '西軍代表決定戦', 1),
    ('2009/12/blog-post_20.html', '2009-12-20', KO, '全日本', '決定戦', 1),
    ('2010/08/blog-post_07.html', '2010-08-07', '名古屋市公会堂', '中日本', '決勝', 1),
    ('2010/08/blog-post_14.html', '2010-08-14', '大阪・大阪府立体育会館第2競技場', '西日本', '決勝', 1),
    ('2010/08/blog-post_7560.html', '2010-08-15', KY, '西部日本', '決勝', 1),
    ('2010/09/blog-post_28.html', '2010-09-27', KO, '東日本', '準決勝', 1),
    ('2010/09/blog-post_29.html', '2010-09-28', KO, '東日本', '準決勝', 1),
    ('2010/11/blog-post_5977.html', '2010-11-03', KO, '東日本', '決勝', 1),
    ('2010/12/blog-post_7331.html', '2010-12-19', KO, '全日本', '決定戦', 1),
    ('2011/07/blog-post_3649.html', '2011-07-31', '西日本総合展示場', '西部日本', '準決勝', 1),
    ('2011/09/blog-post_7429.html', '2011-09-19', '名古屋市公会堂', '中日本・西部日本', '対抗戦', 1),
    ('2011/09/blog-post_7387.html', '2011-09-27', KO, '東日本', '準決勝', 1),
    ('2011/09/blog-post_6445.html', '2011-09-28', KO, '東日本', '準決勝', 1),
    ('2011/10/mvp.html', '2011-10-29', '大阪・メルパルクホール', '全日本', '西軍代表決定戦', 1),
    ('2011/11/blog-post_7846.html', '2011-11-03', KO, '東日本', '決勝', 1),
    ('2011/12/blog-post_7354.html', '2011-12-18', KO, '全日本', '決定戦', 1),
    ('2012/10/34tkomvp.html', '2012-10-28', KU, '全日本', '西軍代表決定戦', 1),
    ('2012/11/blog-post_5096.html', '2012-11-04', KO, '東日本', '決勝', 1),
    ('2012/12/blog-post_3631.html', '2012-12-16', KO, '全日本', '決定戦', 1),
    ('2013/03/170.html', '2013-03-29', KO, '東日本', '予選', 1),
    ('2013/08/mvps.html', '2013-08-04', KU, '中日本', '決勝', 1),
]
AB = {'MM': 'ミニマム', 'LF': 'ライトフライ', 'F': 'フライ', 'SF': 'スーパーフライ', 'B': 'バンタム', 'SB': 'スーパーバンタム', 'FE': 'フェザー',
      'SFE': 'スーパーフェザー', 'L': 'ライト', 'SL': 'スーパーライト', 'W': 'ウェルター', 'SW': 'スーパーウェルター', 'M': 'ミドル'}
JP = {'ミニマム', 'フライ', 'バンタム', 'フェザー', 'ライト', 'ウェルター', 'ミドル'}
P2 = r'\(((?:[^()]|\([^()]*\))*)\)'
LINE = re.compile(r'^(.*?)' + P2 + r'\s*(.*?)\s*([^\s\[\]()].*?)?' + P2 + r'(.*)$')


def weight(s):
    """行の頭・見出しの階級。(階級, 残りの文字)"""
    s = s.strip(' ◇◎*●■')
    s = re.sub(r'^\S*?新人王(?:戦)?(?:予選|準決勝|準々決勝|決勝)?\s*(?=[SLMFBWミフバラウス])', '', s)
    m = re.match(r'(S・?|L・?|スーパー・?|ライト・?(?=フライ))?\s*(ミニマム|フライ|バンタム|フェザー|ライト|ウェルター|ウエルター|ミドル)級(?:予選)?(?:戦)?\s*(?:\(?\d回戦\)?)?\s*', s)
    if m:
        w = m[2].replace('ウエルター', 'ウェルター')
        a = (m[1] or '').replace('・', '')
        return ({'S': 'スーパー', 'スーパー': 'スーパー', 'L': 'ライト', 'ライト': 'ライト'}.get(a, '') + w + '級', s[m.end():])
    m = re.match(r'(MM|LF|SFE|SF|SB|SL|SW|FE|F|B|L|W|M)(?:級|\s|(?=[\u3040-\u9fff]))\s*', s, re.I)
    if m and m[1].upper() in AB:
        return AB[m[1].upper()] + '級', s[m.end():]
    return '', s


def method(s):
    s = s.strip(' []').replace('―', '-').replace('ー', '-')
    if re.search('不戦|棄権|中止', s):
        return 'skip'
    m = re.search(r'(TKO|KO)?\s*(\d+)?\s*[R回]?\s*(?:(\d+)[分\'])?\s*(?:(\d+)["秒])?\s*(TKO|KO)?', s)
    t = re.search(r'(?:(\d+)[分\'])?\s*(\d+)["秒]', s)
    tm = f'{int(t[1] or 0)}:{int(t[2]):02d}' if t else ''
    r = re.search(r'(\d+)\s*[R回]', s)
    k = re.search(r'TKO|KO', s)
    pt = re.search(r'(?<!\d)([0-3])-([0-3])(?!\d)', s)
    if re.search('引き?分', s):
        if '負傷' in s:
            return '引き分け（負傷）', r[1] if r else '', tm, True
        return (f'引き分け（判定{pt[1]}-{pt[2]}）' if pt else '引き分け'), '', '', True
    if '負傷判定' in s:
        return '負傷判定' + (f'{pt[1]}-{pt[2]}' if pt else ''), r[1] if r else '', tm, False
    if k:
        return k[0], r[1] if r else '', tm, False
    if pt or '判定' in s:
        return '判定' + (f'{pt[1]}-{pt[2]}' if pt else ''), r[1] if r and '負傷' not in s else '', '', False
    return None


def score(a):
    """3人の採点（「40-37、39-39、38-38」「39-37×2、38-38」）から 3-0 など。"""
    pts = []
    for x, y, n in re.findall(r'(\d\d)-(\d\d)(?:×(\d))?', a):
        pts += [(int(x), int(y))] * int(n or 1)
    if len(pts) != 3:
        return ''
    return '%d-%d' % (sum(x > y for x, y in pts), sum(x < y for x, y in pts))


def posts(src):
    for f in sorted(glob.glob(os.path.join(src, '*boxon*.html'))):
        for e in re.findall(r'<entry>(.*?)</entry>', open(f, encoding='utf-8', errors='replace').read(), re.S):
            u = re.search(r"rel='alternate' type='text/html' href='([^']+)'", e)[1]
            c = html.unescape(re.search('<content[^>]*>(.*?)</content>', e, re.S)[1])
            c = html.unescape(re.sub('<[^>]+>', '', re.sub(r'<br ?/?>|</(?:p|div|b|strong)>', '\n', c)))
            c = unicodedata.normalize('NFKC', c).replace('･', '・')
            yield u, [x.strip() for x in c.split('\n') if x.strip()]


def parse(src):
    PS, out = dict(posts(src)), []
    for key, date, ven, rg, st, alln in POSTS:
        u = next((u for u in PS if u.endswith(key)), None)
        if not u:
            print('記事が無い', key)
            continue
        w0, last = '', None
        for l in PS[u]:
            w, rest = weight(l)
            if w and '(' not in rest.replace('(4回戦)', '').replace('(5回戦)', ''):
                w0, last = w, None
                continue
            if last and last['winner'] == 'draw' and re.search('勝者扱い', l) and len(l) < 60:
                for c in ('fighter1', 'fighter2'):
                    if last[c][:2] in l:
                        last['tnote'] = f'規定により{last[c]}の勝者扱い'
                        break
                continue
            sc = score(l) if last and re.match(r'^(採点:|\()?\d\d-\d\d', l) else ''
            if sc:
                if last['method'] == '判定':
                    last['method'] = '判定' + sc
                elif last['method'] == '引き分け' and sc != '0-0' and sc[0] >= sc[2]:
                    last['method'] = f'引き分け（判定{sc}）'
                continue
            m = re.match(r'^([^()\[\]]+?)\s*' + P2 + r'\s*(\[.*?\]|)\s*([^()\[\]]+?)\s*' + P2 + r'(.*)$', rest)
            if len(l) > 110 or not m or not (alln or '新人王' in l) or re.match(r'※|注目|また', l):
                continue
            how, n2 = m[3], re.sub(r'^判定\s*', '', m[4])
            if not how:   # 決まり手と2人目の名前のあいだを切る
                q = re.match(r'^((?:[0-3]\s*[-―]\s*[0-3]\s*)?(?:負傷)?(?:判定・引き分け|引き?分け?|判定|TKO|KO|不戦勝?)?\s*(?:\d+\s*(?:[R回]終了|[R回]))?\s*(?:(?:\d+[分\'])?\s*\d+["秒])?)\s*(.+)$', m[4])
                if not q or not q[1].strip():
                    print('読めない', date, l[:90])
                    continue
                how, n2 = q[1], q[2]
            r = method(how)
            if r == 'skip':
                last = None
                continue
            if not r or re.search(r'\d|勝ち|判定|KO', n2):
                print('読めない', date, l[:90])
                continue
            n1 = JB.clean_name(m[1].strip(' *◎・/'))
            n2 = JB.clean_name(n2.strip())
            wt = w or w0
            if wt == 'スーパーウェルター級':   # 新人王戦に無い階級。2010-12-19 の山田智也 vs 岡本和泰は「SL」の書き誤り（同じ年の東日本・名鑑はスーパーライト級）
                wt = 'スーパーライト級'
            if not wt:
                print('階級が無い', date, l[:80])
            me = r[0]
            if m[3].startswith('['):
                s = score(m[3])
                if me == '判定' and s:
                    me += s
                if me == '引き分け' and s and s != '0-0' and s[0] >= s[2]:
                    me = f'引き分け（判定{s}）'
            tn = ''
            if r[3]:
                g = re.search(r'[※*](\S+?)の勝者扱い', m[6])
                if g:
                    tn = f'規定により{n1 if n1.startswith(g[1][:2]) else n2}の勝者扱い'
            y = date[:4]
            if rg == '全日本':
                title = f'全日本{wt}新人王{st}'
                ev = f'{y}年度 全日本新人王決定戦' + ('（西軍代表決定戦）' if st != '決定戦' else '')
            else:
                title = f'{rg}{wt}新人王{st}'
                ev = f'{y}年度 {rg}新人王' + ('対抗戦' if st == '対抗戦' else '')
            last = {'date': date, 'venue': ven, 'fighter1': n1, 'fighter2': n2, 'winner': 'draw' if r[3] else '1', 'method': me, 'round': r[1], 'time': r[2],
                    'weight': wt, 'title': title, 'tnote': tn, 'url': u, 'gym1': JB.clean_gym(m[2]).replace('西日本ボクシング協会', ''), 'gym2': JB.clean_gym(m[5]).replace('西日本ボクシング協会', ''), 'event': ev}
            out.append(last)
    with open(os.path.join(JB.D, 'boxon.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, JB.COLS, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    print('boxon.tsv', len(out))


if __name__ == '__main__':
    parse(sys.argv[2])
