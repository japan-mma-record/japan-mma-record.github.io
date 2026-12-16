"""アマチュアキック NEXT☆LEVEL の公式サイト（nextlevel-toprun.info）の大会ページから、試合結果を自動で取り込む（作業A 125回目）。

読む所：トップページの目次にある /kansai/…（関西1〜）・/chushikoku/…（中四国1〜）・/japan/…（ジュニア日本統一王座決定戦）の大会ページ。
書く所：data/mh_next_level_off/events.tsv・bouts.tsv（mh_* と同じ形。団体 next_level_kick）。大会の番号は「k114」「c57」「j16」。
前からある取り込み（fetchers/next_level.py の BOUTREVIEW の記事・週刊ファイト：data/mh_next_level*）に同じ日の大会が半分より多く入っていれば、書かない（同じ試合が名前の書き方違いで二重になるため）。
形は2つ：
  ① 第1試合 ２５キロ以下 ／ ○佐武 廉（NJKF誠至会） ／ ×白坂尚己（M―BLOW） ／ 判定3-0（20-19…）
  ② 第1試合 ×（テツジム）松田 侑女 VS 松浦 幸祐（誠剛館）○ -25kg 0-3     （中四国 1〜10）
勝者は○◎×△の印だけで決める。印が合わない試合は入れない。ジュニア日本統一は NJKF・DEEP☆KICK の大会の中の試合なので、日付だけ分かっても書かない（j は読まない）。

使い方: python3 fetchers/next_level_official.py [--all] [--dir 本文のフォルダ]   （ふだんは新しい6大会だけ読む）
"""
import csv
import glob
import html
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'mh_next_level_off')
TOP = 'https://www.nextlevel-toprun.info'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video', 'rule']
DAYS = {'k56': '2019-06-16'}   # ページの日付の間違い（関西56 は「2018年」と書かれているが2019年。55 が2019年4月、57 が2019年7月）
VENUE = [(r'大浜体育館', '大阪・堺市立大浜体育館'), (r'初芝体育館', '大阪・堺市立初芝体育館'), (r'はびきのコロセアム', '大阪・はびきのコロセアム'), (r'FIGHT ?CLUB', '岡山・倉敷 FIGHT CLUB'), (r'倉敷スポーツ公園|マスカットスタジアム', '岡山・倉敷スポーツ公園 武道場')]


def norm(s):
    s = unicodedata.normalize('NFKC', s).replace('️', '')
    s = re.sub('[◯〇⚪⭕]', '○', s)
    s = re.sub('[✕✖☓●]', '×', s)
    return re.sub(r'\s+', ' ', s).strip()


def name(s):
    s = re.sub(r'\s*(?:※.*|、.*)$', '', s).strip(' ・')
    return re.sub(r'(?<=[一-龥\uf900-\ufaffぁ-んァ-ヶ々ー])\s+(?=[一-龥\uf900-\ufaffぁ-んァ-ヶ々])', '', s)


def gym(s):
    s = re.sub(r'※.*$', '', s)
    for p in re.split(r'[/、]', s):
        p = re.sub(r'^NJKF・(?=.)', 'NJKF', p.strip())
        if p and not re.search(r'王者|挑戦者|推薦|\d位|^フリー$|代表$', p):
            return p
    return ''


def text(page):
    """大会ページの HTML → 本文の文字"""
    m = re.search(r'id="content_area"[^>]*>(.*?)(?:<footer|id="cc-footer|Copyright|$)', page, re.S)
    b = re.sub(r'<script.*?</script>|<style.*?</style>|<!--.*?-->', '', m[1] if m else '', flags=re.S)
    b = re.sub(r'<(br|/p|/div|/li|/h\d|/td|/tr)[^>]*>', '\n', b)
    b = html.unescape(re.sub(r'<[^>]+>', '', b))
    return re.sub(r'\n\s*\n+', '\n', re.sub(r'[ \t　\xa0​]+', ' ', b)).strip()


def result(t, w, cls):
    """決まり手の文・クラスの見出し → (method, round, time)"""
    ko = re.search(r'T\s*KO|KO', t)
    r = re.search(r'(\d)\s*R', t)
    tm = re.search(r'(\d)\s*分\s*(\d{1,2})\s*秒', t)
    if ko and w != 'draw':
        return 'TKO' if 'T' in ko[0] else 'KO', r[1] if r else '', f'{tm[1]}:{int(tm[2]):02d}' if tm else ''
    if re.search('反則|失格', t):
        return '反則', '', ''
    t2 = re.sub(r'\([^()]*\)', '', t)
    ex = [(int(a), int(b)) for a, b in re.findall(r'(?:ex|EX|延長)\s*(?:判定)?\s*([0-3])\s*-\s*([0-3])', t2)]
    s = [(int(a), int(b)) for a, b in re.findall(r'(?<![\d-])([0-3])\s*-\s*([0-3])(?![\d-])', t2)]
    if ex and w != 'draw' and max(ex[-1]) >= 2:
        return f'延長判定{max(ex[-1])}-{min(ex[-1])}', '', ''
    c = re.search(r'(\d)\s*分\s*(?:(\d\d)\s*秒|半)?\s*[×x]?\s*(\d)\s*(?:R|ラウンド)', cls)   # 「1分半2R」もある
    rd, ti = (c[3], f'{c[1]}:{c[2] or ("30" if "分半" in re.sub(r"\s", "", c[0]) else "00")}') if c and not ex else ('', '')
    if w == 'draw':
        return (f'判定{max(s[0])}-{min(s[0])}' if s and max(s[0]) < 2 else '引き分け'), rd, ti
    if s and max(s[0]) >= 2:
        return f'判定{max(s[0])}-{min(s[0])}', rd, ti
    return ('判定' if '判定' in t else ''), '', ''


HEAD = re.compile(r'^\W{0,3}第\s*(\d+)\s*試合\s*(.*)$')
ONE = re.compile(r'^([○×△◎])\s*\(([^()]*)\)\s*(.+?)\s*VS\s*(.+?)\s*\(([^()]*)\)\s*([○×△◎])\s*(.*)$')
WIN = {'○×': '1', '×○': '2', '△△': 'draw'}


def parse(txt):
    """本文 → (大会名, 日付, 会場, 試合の一覧)"""
    L = [norm(x) for x in txt.split('\n')]
    L = [x for x in L if x]
    nm = next((x for x in L if re.search(r'NEXT ?☆? ?LEVEL', x)), '')
    d = next((m[-1] for m in (list(re.finditer(r'(20\d\d)\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})', x)) for x in L[:60]) if m), None)   # 「6月20日 → 7月23日」と書かれた延期は後ろ
    date = '%s-%02d-%02d' % (d[1], int(d[2]), int(d[3])) if d else ''
    ven = next((v for x in L for p, v in VENUE if re.search(p, x)), '')
    rows, cls, cur = [], '', None
    blocks = []
    for x in L:
        m = HEAD.match(x)
        if m:
            cur = {'no': m[1], 'head': m[2], 'cls': cls, 'L': []}
            blocks.append(cur)
            continue
        if re.match(r'^[【■▼◆▽◎〈<].{0,60}$', x) and not re.match(r'^[◎]\s*\S+.*\(', x) and not re.search('試合結果|最優秀|BEST|優秀選手', x):
            cls, cur = re.sub(r'\s*【\s*赤コーナー.*$', '', x).replace('】', ' ').strip('【■▼◆▽◎〈〉<> '), None
            cls = '' if re.search('アクセス|計量|計 量|注意|お知らせ', cls) else re.sub(r'\s+', ' ', cls)
        elif cur is not None:
            cur['L'].append(x)
    for b in blocks:
        head, L2 = b['head'], b['L']
        one = ONE.match(head)
        if one:
            k = (one[1] + one[6]).replace('◎', '○')
            f = [(one[3], one[2]), (one[4], one[5])]
            t, ttl = one[7], ''
            kg = re.search(r'-?[\d.]+\s*kg\S*', t)
            if kg:
                ttl, t = kg[0], t.replace(kg[0], '')
            if '◎' in one[1] + one[6] and 'KO' not in t:
                t += ' KO'
        else:
            f, mk, rest = [], [], []
            for x in L2:
                m = re.match(r'^([○×△◎])\s*([^()]+?)\s*(?:\(\s*(.*?)\s*\)?)?\s*(?:※.*)?$', x)
                if m and len(f) < 2:
                    f.append((m[2], m[3] or ''))
                    mk.append(m[1])
                elif not x.startswith('※'):
                    rest.append(x)
                elif re.search(r'^※\s*本戦', x):
                    pass
            t = ' '.join(rest[:3])
            ttl = head
            if len(f) != 2:
                if f and not re.search('中止|欠場|不戦|エキシ|変更|休憩', head + ' '.join(L2)):
                    print('  読めない', b['no'], head[:40], '|', ' / '.join(L2)[:90])
                continue
            k = (mk[0] + mk[1]).replace('◎', '○')
        if re.search('中止|不戦|エキシ|エクシ', head + t + b['cls']):
            continue
        w = WIN.get(k)
        n1, n2 = name(f[0][0]), name(f[1][0])
        if not w or not n1 or not n2:
            print('  印が合わない', b['no'], k, f)
            continue
        title = ' '.join(v for v in (b['cls'], ttl) if v)
        me, rd, tm = result(t, w, title)
        title = re.sub(r'\s*\(\d{1,2}:\d\d\)', '', title)
        s = re.search(r'判定\s*([0-3])\s*-\s*([0-3])\s*(?:\(([^()]*)\))?', t)
        if w in '12' and s and not re.search('ex|EX|延長', t) and max(s[1], s[2]) >= '2' and (s[1] > s[2]) != (w == '1'):   # 印と判定の数字が合わない：採点で確かめ、合わなければ勝者を空にする
            c = [(int(x), int(y)) for x, y in re.findall(r'(\d\d)-(\d\d)', s[3] or '')]
            c = sum((x > y) - (x < y) for x, y in c)
            if not c or (c > 0) != (w == '1'):
                print('  印と判定が合わない（勝者は空）', b['no'], n1, n2, t[:60])
                w = ''
        rows.append({'match_no': b['no'], 'label': '', 'title': title, 'fighter1': n1, 'gym1': gym(f[0][1]), 'fighter2': n2, 'gym2': gym(f[1][1]), 'winner': w, 'method': me, 'round': rd, 'time': tm, 'video': '', 'rule': 'アマチュア（立ち技）'})
    seen = set()
    for i, r in enumerate(rows):   # 番号が重なる大会（午前の部・午後の部）は後ろを 200 番台から
        n = int(r['match_no'])
        while n in seen:
            n += 200
        seen.add(n)
        r['match_no'] = str(n)
    return nm, date, ven, rows


def read(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp, delimiter='\t', quoting=csv.QUOTE_NONE))


def key(u):
    u = urllib.parse.unquote(u)
    m = re.search(r'/(kansai|chushikoku)/\d{4}/(?:\D*?)([\d-]+)/?$', u)
    return ('k' if m[1] == 'kansai' else 'c') + m[2].strip('-') if m else ''


def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60).read().decode('utf-8', 'replace')


def main():
    evs = {r['sb_id']: r for r in read(os.path.join(OUT, 'events.tsv'))}
    bts = {}
    for r in read(os.path.join(OUT, 'bouts.tsv')):
        bts.setdefault(r['sb_id'], []).append(r)
    had = {}   # 日付 → ほかの取り込みにある試合数
    for p in glob.glob(os.path.join(ROOT, 'data', 'mh_next_level*', 'events.tsv')):
        if 'mh_next_level_off' in p:
            continue
        n = {}
        for r in read(p.replace('events.tsv', 'bouts.tsv')):
            n[r['sb_id']] = n.get(r['sb_id'], 0) + 1
        for r in read(p):
            for area in ('中四国',) if '中四国' in r['name'] else ('関西',):
                had[(r['date'], area)] = max(had.get((r['date'], area), 0), n.get(r['sb_id'], 0))
    pages = []
    if '--dir' in sys.argv:
        for p in glob.glob(os.path.join(sys.argv[sys.argv.index('--dir') + 1], '*.txt')):
            with open(p, encoding='utf-8') as fp:
                u, _, t = fp.read().partition('\n')
            pages.append((u, t))
    else:
        top = get(TOP + '/')
        us = [u for u in dict.fromkeys(html.unescape(x) for x in re.findall(r'href="(/(?:kansai|chushikoku)/\d{4}/[^"]+)"', top)) if key(u)]
        if not us:
            sys.exit('大会の一覧が読めない')
        area = {c: [u for u in us if key(u)[0] == c] for c in 'kc'}
        for u in us if '--all' in sys.argv else area['k'][:4] + area['c'][:3]:   # 目次は新しい順
            pages.append((TOP + urllib.parse.quote(urllib.parse.unquote(u)), text(get(TOP + urllib.parse.quote(urllib.parse.unquote(u))))))
            time.sleep(1)
    n = 0
    for u, t in pages:
        k = key(u)
        if not k:
            continue
        nm, date, ven, rows = parse(t)
        date = DAYS.get(k) or date
        if not rows or not date:
            print('試合が無い（これからの大会・中止・日付なし）', k, nm, date, len(rows))
            continue
        if had.get((date, '中四国' if k[0] == 'c' else '関西'), 0) > len(rows) * 0.5:
            continue
        if len(rows) < len(bts.get(k, [])) * 0.8:
            print('前より試合が減った（前のまま）', k, len(rows), len(bts[k]))
            continue
        evs[k] = {'sb_id': k, 'date': date, 'name': ('NEXT☆LEVEL ' + ('中四国' if k[0] == 'c' else '関西') + k[1:]) if '-' not in k else 'NEXT☆LEVEL 関西（' + date + '）', 'venue': ven, 'url': u}
        bts[k] = [dict(r, sb_id=k) for r in rows]
        n += 1
        print(date, evs[k]['name'], ven, len(rows))
    os.makedirs(OUT, exist_ok=True)
    order = sorted(evs.values(), key=lambda e: (e['date'], e['sb_id']))
    for fn, cols, rs in (('events.tsv', EV, order), ('bouts.tsv', BT, [r for e in order for r in bts.get(e['sb_id'], [])])):
        with open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='') as fp:
            fp.write('\t'.join(cols) + '\n')
            for r in rs:
                fp.write('\t'.join(re.sub(r'[\t\r\n]', ' ', r.get(c) or '') for c in cols) + '\n')
    print('書いた大会', n, '全部', len(order), '試合', sum(len(v) for v in bts.values()))


if __name__ == '__main__':
    main()
