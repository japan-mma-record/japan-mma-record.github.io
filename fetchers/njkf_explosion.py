"""NJKF のアマチュア大会「EXPLOSION」（2015年〜）の公式サイトの結果の PDF から、試合結果を自動で取り込む（作業E 14回目）。

読む所：https://www.njkf-explosion.com/results-試合結果/ に並ぶ PDF（「対戦結果」「試合結果」）。「トーナメント結果」の PDF は絵の表で、同じ試合が「対戦結果」にもあるので読まない
書く所：data/mh_njkf_explosion/events.tsv・bouts.tsv（mh_* と同じ形）。大会の番号は日付。毎週、一番上の3つの PDF だけ読む。
PDF の形（pdftotext -layout）：
  Ｕ15小学生低中学年 Cクラス １分×1Ｒ
                  オカ    ミオン                    シラカワ ガク        ← ふりがなの行は読まない
  第１試合    -２５kg           ※岡 心音（サクシード本厚木）        ○VS×   白川 雅空（VERTEX）
勝ち負けの印だけで、決まり手は書かれていない（空にする）。

使い方: python3 fetchers/njkf_explosion.py [--all] [PDF のファイル…]   （pdftotext が要る。apt の poppler-utils）
"""
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S
from mondomuyou import save

OUT = os.path.join(S.ROOT, 'data', 'mh_njkf_explosion')
TOP = 'https://www.njkf-explosion.com/results-%E8%A9%A6%E5%90%88%E7%B5%90%E6%9E%9C/'
P = r'[※*👑★☆\s]*([^()※👑]+?)\s*\(([^()]*(?:\([^()]*\)[^()]*)?)\)?'
BOUT = re.compile(r'^\s*第\s*(\d+)\s*試合\s*(.*)$')
VS = re.compile(r'\s*([○×△●◯]?)\s*VS\s*([○×△●◯]?)\s*')


def z(s):
    s = unicodedata.normalize('NFKC', s).replace('〇', '○').replace('◯', '○').replace('◎', '○').replace('✕', '×').replace('✖', '×').replace('➡', '').replace('↑', '')
    return re.sub(r'(?i)(?<![a-z])V\s?S(?![a-z])', 'VS', s)


def parse(text):
    """PDF の文字から（日付・会場・題名・試合の一覧）"""
    ls = [z(x).rstrip() for x in text.split('\n')]
    top = ' '.join(ls[:12])
    d = re.search(r'(20\d\d)\s*[年.]\s*(\d+)\s*[月.]\s*(\d+)', top)
    if not d:
        return None, []
    date = '%04d-%02d-%02d' % tuple(int(v) for v in d.groups())
    v = re.search(r'(?:東京・?新宿FACE|新宿FACE|GENスポーツパレス|サウス東京ANNEX|大森ゴールドジム|大森(?=大会)|E\.S\.G|ディファ有明|金田自治会体育館|金田体育館|レンブラントホテル|FANG-BASE|厚木萩野運動公園メインアリーナ)', top)
    ven = {'新宿FACE': '東京・新宿FACE', '東京・新宿FACE': '東京・新宿FACE', 'GENスポーツパレス': '東京・GENスポーツパレス', 'サウス東京ANNEX': '東京・ゴールドジムサウス東京ANNEX', '大森ゴールドジム': '東京・大森ゴールドジム',
           '大森': '東京・大森ゴールドジム', 'E.S.G': 'E.S.G', 'ディファ有明': '東京・ディファ有明', '金田自治会体育館': '神奈川・厚木市金田自治会体育館', '金田体育館': '神奈川・厚木市金田体育館',
           'レンブラントホテル': '神奈川・レンブラントホテル厚木', 'FANG-BASE': '千葉・FANG-BASE', '厚木萩野運動公園メインアリーナ': '神奈川・厚木市荻野運動公園メインアリーナ'}.get(v[0], v[0]) if v else ''
    n = re.search(r'(?i)EXPLOSION\s*(?:vol)?\s*\.?\s*(\d{1,2})(?![\d年])', top)
    rows, sec = [], ''
    used = set()
    for i, x in enumerate(ls):
        m = BOUT.match(x)
        if not m:
            y = re.sub(r'\s+', ' ', x).strip()
            if re.search(r'クラス|トーナメント|\dR|ワンマッチ|タイトル|王座', y) and 'VS' not in y and not re.search('※|数字は|ルール説明|大会', y) and len(y) < 90:
                sec = y
            continue
        body = m[2]
        if 'VS' not in body:   # 見出しと選手が2行に分かれたもの
            j = next((k for k in range(i + 1, min(i + 4, len(ls))) if 'VS' in ls[k] and not BOUT.match(ls[k])), None)
            if j is None or BOUT.match(' '.join(ls[i + 1:j])):
                continue
            bare = re.fullmatch(r'\s*([○×△])\s*VS\s*([○×△])\s*', ls[j])
            two = re.match(r'^(.*?\([^()]*\)?)(\s{2,}.*)$', body)
            if bare and two:   # 印の行が選手の行の下にあるもの（2021年10月31日）
                body = two[1] + ' ' + ls[j].strip() + ' ' + two[2].strip()
            else:
              body = re.sub(r'\s+[ァ-ヶー]+(?:\s+[ァ-ヶー]+)*\s*$', '', re.sub(r'(?<=\s)[ァ-ヶー]+ +[ァ-ヶー]+(?=\s{2,}[ァ-ヶー])', '', body)) + '   ' + ls[j].strip()
        k = VS.search(body)
        if not k:
            continue
        left, right = body[:k.start()], body[k.end():]
        m1, m2 = k[1], k[2]
        if not m1:
            q = re.search(r'([○×△●])\s*$', left)
            m1 = q[1] if q else ''
        if not m2:
            q = re.match(r'\s*([○×△●])', right)
            m2 = q[1] if q else ''
        left = re.sub(r'\s*[○×△●]\s*$', '', left)
        right = re.sub(r'^\s*[○×△●]\s*', '', right)
        if not re.sub(r'[○×△\s]', '', right):   # 青コーナーの選手が印の下の行にあるもの（2023年9月10日）
            b = i + next((k for k in range(0, 4) if i + k < len(ls) and 'VS' in ls[i + k]), 0)
            for y in ls[b + 1:b + 4]:
                if BOUT.match(y):
                    break
                if '(' in y:
                    right = y.strip()
                    break
        if re.search('欠場|キャンセル|中止|勝者', left + right):
            continue
        if '(' not in left:   # 所属の書かれていない選手（2017年）
            left += '()'
        if '(' not in right:
            right = re.split(r'\s{3,}', right.strip())[0] + '()'
        r = re.match(P, right)
        # 左は「-25kg 1回戦A1 渡辺 力槇(AXGYM)」。後ろの（ジム）の前の2語までを名前にする
        q = re.match(r'^(.*?)([^()]*)\(([^()]*(?:\([^()]*\)[^()]*)?)\)*\s*$', left)
        if not q or not r:
            print('読めない試合', date, x[:120])
            continue
        head = re.split(r'[※*👑★]', q[2])
        if len(head) > 1 and head[-1].strip():
            cls, n1 = head[0], head[-1]
        else:
            w = re.match(r'^(.*(?:kg以上|kg以下|kg|㎏|\d回戦\s*(?:\d組)?\s*[A-Z]?\d*|準決勝\s*[A-Z]?\d*|決勝戦?|決定戦|級|無差別|契約|ワンマッチ|フライ|バンタム|フェザー|ライト|ウェルター|ミドル|ヘビー|クラス|予選)\s*[①-⑨]?)(.*)$', q[2])
            if w and w[2].strip():
                cls, n1 = w[1], w[2]
            else:
                t = re.split(r'\s{2,}', q[2].strip())
                cls, n1 = (' '.join(t[:-1]), t[-1]) if len(t) > 1 else ('', q[2])
        n1 = re.sub(r'^\s*[A-Z]?\d*\s+(?=[^\x00-\x7f])', '', n1).strip()
        n2 = r[1].strip()
        g1, g2 = q[3].strip(), r[2].strip()
        W, L, D = '○', '×●', '△'
        w = 'draw' if m1 == m2 == '△' else '1' if m1 == '○' and m2 in L and m2 else '2' if m2 == '○' and m1 in L and m1 else ''
        n1, n2 = (re.sub(r'^(?:C?\s*\d?R\s+|王座認定試合|\d+試合目に)|第\d+試合(?:敗者|勝者).*$|^\d回戦\s*[A-Z]?\d*$', '', v.strip()).strip() for v in (n1, n2))
        if re.search('キャンセル|中止|不戦|エキシビ', x + sec) or not n1 or not n2:
            continue
        if not w:
            if m1 + m2:
                print('勝敗の印が合わない', date, x[:120])
            continue
        g = lambda s: re.sub(r'\s+', ' ', s).strip(' )')
        c = re.sub(r'\s+', ' ', re.sub(r'(?<=\S)\s*クラス', 'クラス', (sec + ' ' + cls))).strip()
        no = int(m[1])
        while no in used:
            no += 200
        used.add(no)
        rows.append({'match_no': str(no), 'label': '', 'title': 'アマチュア ' + c, 'fighter1': S.name(re.sub(r'\s+', ' ', n1)), 'gym1': g(g1), 'fighter2': S.name(re.sub(r'\s+', ' ', n2)), 'gym2': g(g2), 'winner': w, 'method': '',
                     'round': '', 'time': '', 'video': '', 'rule': 'アマチュア（立ち技）'})
    i = date.replace('-', '')
    no = n[1] if n else {'2015-04-29': '1', '2015-07-05': '2', '2015-11-01': '3'}.get(date, '')
    ev = {'sb_id': i, 'date': date, 'name': 'NJKF EXPLOSION' + ('.' + no if no else ''), 'venue': ven, 'url': TOP + '#' + i}
    return ev, [dict(r, sb_id=i) for r in rows]


def pdftext(path):
    return subprocess.run(['pdftotext', '-layout', path, '-'], capture_output=True, text=True).stdout


def main():
    files = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not files:
        page = S.get(TOP)
        us = [u for u in dict.fromkeys(re.findall(r'href="(/app/download/[^"]+)"', page)) if 'トーナメント' not in urllib.parse.unquote_plus(u) and '1DAY' not in unicodedata.normalize('NFKC', urllib.parse.unquote_plus(u))]
        tmp = tempfile.mkdtemp()
        for k, u in enumerate(us if '--all' in sys.argv else us[:3]):
            b = urllib.request.urlopen(urllib.request.Request('https://www.njkf-explosion.com' + u.replace('&amp;', '&'), headers={'User-Agent': S.UA}), timeout=60).read()
            p = os.path.join(tmp, '%d.pdf' % k)
            open(p, 'wb').write(b)
            files.append(p)
            time.sleep(1)
    day = {}
    for p in files:
        ev, rows = parse(pdftext(p))
        if not ev:
            print('日付が読めない', p)
            continue
        if ev['sb_id'] in day:   # 第1部・第2部で PDF が分かれた大会
            e0, r0 = day[ev['sb_id']]
            have = {(r['fighter1'], r['fighter2'], r['title']) for r in r0}
            b = max([int(r['match_no']) for r in r0] or [0])
            r0 += [dict(r, match_no=str(b + int(r['match_no']))) for r in rows if (r['fighter1'], r['fighter2'], r['title']) not in have]
        else:
            day[ev['sb_id']] = (ev, rows)
    old = {}
    for r in S.read(os.path.join(OUT, 'bouts.tsv')):
        old.setdefault(r['sb_id'], []).append(r)
    for k, (ev, rows) in day.items():   # pdftotext の版によって読めない試合があるので、前に読めた試合番号は残す
        have = {r['match_no'] for r in rows}
        rows += [r for r in old.get(k, []) if rows and r['match_no'] not in have]
        rows.sort(key=lambda r: int(r['match_no']))
    save(OUT, [v for v in day.values() if v[1]])


if __name__ == '__main__':
    main()
