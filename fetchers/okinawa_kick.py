"""沖縄県キックボクシング連盟（RKA）の公式ブログから、「琉球かきだみし」（プロ）と「全沖縄アマチュアキックボクシング大会」の試合結果を自動で取り込む（作業E 14回目）。

読む所：https://okinawakickboxing.livedoor.blog/?p=1〜 の記事のうち題名に「試合結果」があるもの
  ・「RKA86 試合結果」：本文に「第1試合 ／ 70kg級 2分3R … ／ A(ジム) vs B(ジム) ／ 判定3-0 A 勝利」
  ・「第55回アマ大会試合結果」：記事からリンクした PDF（名前・所属・結果の表。pdfplumber で読む。年齢・身長・体重は取り込まない）
書く所：data/mh_rka/（琉球かきだみし、団体 kakidamishi）・data/mh_rka_ama/（全沖縄アマ、団体 okinawa_ama_kick）
大会の日付：かきだみしは記事の題名の番号の案内の記事（「琉球かきだみし86」）の日付、アマは案内の記事の「7月26日(日)に第54回…」。見つからないときは DAYS に手で書く。

注意：公式ブログの PDF は、同じ名前で上げ直すと前の大会の記事のリンク先も新しい中身に変わる。第50回（2025年3月）の記事の「ジュニアワンマッチ試合結果.pdf」は
第53回（2026年3月）の表になっていたので、第50回のジュニアのワンマッチ57試合は消した（作業A 122回目）。第50回を読み直さないこと。

使い方: python3 fetchers/okinawa_kick.py   （新しい3ページだけ読む）
"""
import glob
import html as H
import io
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S
from mondomuyou import save

BASE = 'https://okinawakickboxing.livedoor.blog/'
DAYS = {'a50': '2025-03-30', 'a42': '2022-03-27', 'a43': '2022-06-05', 'a44': '2022-11-20', 'a45': '2023-03-21', 'a46': '2023-06-25', 'a47': '2023-09-24', 'a48': '2024-03-24', 'a49': '2024-07-28', 'a51': '2025-07-27', 'a52': '2025-10-12', 'a53': '2026-03-22', 'a54': '2026-07-26', 'a55': '2026-11-22'}   # 大会の案内の記事・AKC の予選の日程
KATA = r'[ァ-ヶー・･]+'


def z(s):
    return re.sub(r'[ \t　]+', ' ', unicodedata.normalize('NFKC', s.replace('～', '〜').replace('◯', '○').replace('〇', '○'))).strip()


def split_kana(s):
    """「神谷 一扇 カミヤ ヒトミ」→「神谷 一扇」"""
    s = re.sub(r'\s*(?:計量|女子|男子|減点|ワンマッチ希望|[-+]?\d|[(⭐]).*$', '', z(s.replace('\n', ' ')))   # 「… 計量オーバー減点1」「… -1」
    t = s.split(' ')
    n = len(t)
    if t[0].isascii() and s.isupper():   # 「MICHAEL VASQUEZ」→「Michael Vasquez」
        t = [x.title() if x.isascii() else x for x in t]
    c = [x for x in t if re.match('[㐀-鿿]', x)]
    if c and len(c) < n and t[:len(c)] == c and all(x.isascii() for x in t[len(c):]):   # 台湾の選手「謝耀鉎 Hsieh Yao Sheng」
        return ''.join(c)
    if n % 2 == 0 and all(re.fullmatch(KATA + '|[ぁ-ゔー]+', x) for x in t[n // 2:]) and not all(re.fullmatch('[ぁ-ゔー]+', x) for x in t):
        return S.name(' '.join(t[:n // 2]))
    k = n
    while k > 1 and re.fullmatch(KATA, t[k - 1]):
        k -= 1
    if k == n or re.fullmatch(KATA, t[k - 1]):
        return S.name(' '.join(t))
    return S.name(' '.join(t[:k]))


def verdict(a, b):
    """左右の結果の欄から（勝者・決まり手・R）"""
    a, b = z((a or '').replace('\n', ' ')), z((b or '').replace('\n', ' '))
    if re.search('不戦|欠場|中止|棄権|続行', a + b):
        return None
    j = a + ' ' + b
    p = re.search(r'([0-3])\s*-\s*([0-3])', j)
    pt = '%d-%d' % (max(int(p[1]), int(p[2])), min(int(p[1]), int(p[2]))) if p else ''
    ext = '延長' if '延長' in j else ''
    if '△' in j or 'ドロー' in j or '引' in j:
        return 'draw', '引き分け' + ('（%s判定%s）' % (ext, pt) if pt else ''), ''
    win = [bool(re.search('○|勝|◎', x)) or bool(x) and '×' not in x for x in (a, b)]
    lose = ['×' in x or '負' in x for x in (a, b)]
    if not any(win) and lose[0] != lose[1]:   # 負けの印だけで、勝った方が空
        return ('2' if lose[0] else '1'), '', ''
    w = '1' if win[0] and not win[1] else '2' if win[1] and not win[0] else ''
    if not w or lose[int(w) - 1]:
        return '', '', ''
    k = re.search('TKO|KO|RSC|反則|失格', j.replace('◎', 'KO'))
    r = re.search(r'(\d)\s*(?:R|ラウンド)', j)
    if k:
        return w, ext + k[0].replace('RSC', 'TKO'), r[1] if r else ''
    return w, ext + '判定' + pt, ''


def cell(x):
    """1つのますの「名前 フリガナ（改行）ジム/11才/142/38/…」を（名前 フリガナ, ジム）に分ける。名前だけのますは（そのまま, ''）"""
    STOP = r'\s*(?:/|／|\d+\s*(?:[才歳]|cm|㎝)|デビュー|\d+戦)'
    if '\n' in x and re.search(STOP, x[x.index('\n'):]):
        n, g = x.split('\n', 1)
        if re.search(STOP, n):   # 「… キズキ RIOT GYM宜野湾/」と途中で改行
            n, g = x.replace('\n', ' '), None
    else:
        n, g = x.replace('\n', ' '), None
    if g is None:
        n = z(n)
        if not re.search(STOP, n):
            return x, ''
        h = re.split(STOP, n)[0]
        m = re.match(r'^(\S+ \S+?) ?((?:[ァ-ヶー]+) [ァ-ヶー]+) ?(.*)$', h)
        if not m:
            return h, ''
        return m[1] + ' ' + m[2], m[3].strip()
    return n, re.split(STOP, z(g.replace('\n', ' ')))[0].strip()


def ama_pdf(data, label=''):
    """PDF の対戦表から試合の一覧"""
    import pdfplumber
    rows = []
    with pdfplumber.open(io.BytesIO(data)) as p:
        for pg in p.pages:
            for t in pg.extract_tables():
                for i, r in enumerate(t):
                    c = [k for k, x in enumerate(r) if x and re.search(r'第\s*\d+\s*試合', x)]
                    if not c or i + 1 >= len(t):
                        continue
                    k = c[0]
                    q = t[i + 1]
                    nm = [j for j, x in enumerate(r) if x and j not in (0, k)]
                    left = [j for j in nm if j < k]
                    right = [j for j in nm if j > k]
                    if not left or not right:
                        continue
                    n1, n2 = r[left[0]], r[right[0]]
                    res2 = next((r[j] for j in right[1:] if re.search(r'[○〇◯◎×△✕]|\d-\d|勝|KO|ドロー|延長|不戦', r[j])), '')
                    v = verdict((r[0] or '').replace('✕', '×'), res2.replace('✕', '×'))
                    m = re.match(r'第\s*(\d+)\s*試合\s*(.*)$', z(r[k].replace('\n', ' ')))
                    cls = (m[2] + ' ' + z((q[k] or '').replace('\n', ' '))).strip()
                    g1 = next((x for x in q[:k] if x), '')
                    g2 = next((x for x in q[k + 1:] if x), '')
                    (n1, h1), (n2, h2) = cell(n1), cell(n2)
                    g1, g2 = h1 or cell('x\n' + g1 + '/')[1], h2 or cell('x\n' + g2 + '/')[1]
                    cls = re.sub(r'#+|第\s*\d+\s*試合|\S*\d*敗\S*', '', re.sub(r'(?<=\s)け(?=\d)', '', cls))
                    if re.search(r'クラ(?=\s|$)', cls) and re.match('ス[一-龥]', z(n2)):   # 「…Cクラ」「ス瀬名波」
                        cls, n2 = re.sub(r'クラ(?=\s|$)', 'クラス', cls), n2.strip()[1:]
                    cls = re.sub(r'(?<!\d)\d分(?=\d\d\.\d)', '', cls)
                    cls = re.sub(r'\s+', ' ', cls).strip(' /')
                    g1, g2 = (re.sub(r'^エボリューションムエ\S*\d.*$', 'エボリューションムエタイジム', x) for x in (g1, g2))
                    if '第' in (z(n1), z(n2)):
                        continue
                    if re.search(r'^\d+[才歳]|cm|kg', z(g1) + '') or re.search(r'^\d+[才歳]', z(g2)):
                        g1, g2 = ('' if re.search(r'^\d+[才歳]|cm$', z(g1)) else g1), ('' if re.search(r'^\d+[才歳]', z(g2)) else g2)
                    if v is None:
                        continue
                    if not v[0]:
                        print('勝敗が読めない', label, [x for x in r if x])
                        continue
                    if 'エキシビ' in cls:
                        continue
                    rows.append({'no': int(m[1]), 'title': 'アマチュア ' + (label + ' ' if label else '') + cls, 'fighter1': split_kana(n1), 'gym1': z(g1.replace('\n', ' ')), 'fighter2': split_kana(n2),
                                 'gym2': z(g2.replace('\n', ' ')), 'winner': v[0], 'method': v[1], 'round': v[2], 'time': '', 'video': '', 'label': '', 'rule': 'アマチュア（立ち技）'})
    return rows


FG = r'([^()]+?)\s*\(([^()]+(?:\([^()]*\)[^()]*)*)\)'


def rka(ls):
    """「RKA86 試合結果」の本文から試合の一覧"""
    rows, no, t = [], 0, ''
    ls = [z(re.sub(r'\s*⟨[^⟩]*⟩\s*', '', re.sub('[①-⑨]', ' ', x)).replace('🆚', ' vs ').replace('#', '').replace('＃', '')) for x in ls]
    for i, x in enumerate(ls):
        if re.search(r'協賛社', x):
            break
        y = re.sub(r'^第\s*\d+\s*試合\s*', '', x)
        m = re.match(r'^%s\s*(?:vs\.?|VS|対)\s*%s\s*(.*)$' % (FG, FG), y)
        if m and y != x:
            no = int(re.search(r'\d+', x)[0])
        if m and re.search(r'級|\dR|ルール|契約', m[5]):   # 「A（ジム） vs B（ジム）2分3R　セミプロルール」
            t = m[5]
        if not m:
            h = re.search(r'第\s*(\d+)\s*試合', x)
            if h:
                no = int(h[1])
                t = ''
            elif re.search(r'級|\dR|ルール', x) and not re.search('勝利', x):
                t = x
            continue
        r = next((y for y in ls[i + 1:i + 4] if y and re.search(r'判定|KO|ドロー|コンテスト|反則|無効|一本|勝利', y)), '')
        n1, n2 = S.name(m[1]), S.name(m[3])
        if n1 == n2:
            continue
        key = lambda s: re.sub(r'[\s“”"・.-]', '', S.name(s)).lower()
        w, meth = '', ''
        pt = re.search(r'(\d)\s*-\s*(\d)', r)
        pt = '%d-%d' % (max(int(pt[1]), int(pt[2])), min(int(pt[1]), int(pt[2]))) if pt else ''
        if re.search('ノーコンテスト|無効', r):
            w, meth = 'nc', 'ノーコンテスト'
        elif re.search('ドロー|引き分け', r):
            w, meth = 'draw', '引き分け' + ('（判定%s）' % pt if pt else '')
        else:
            hit = [k for k, n in (('1', n1), ('2', n2)) if key(n) in key(r) or key(n)[:3] == key(re.sub(r'.*?(?:判定\s*\d\s*-\s*\d|T?KO|により)\s*', '', r))[:3]]
            if len(hit) == 1:
                w = hit[0]
            k = re.search('TKO|KO|反則|失格|一本', r)
            meth = ('延長' if '延長' in r else '') + (k[0] if k else '判定' + pt if '判定' in r else '')
        rd = re.search(r'(\d)\s*(?:ラウンド|R)\s*(?:T?KO|一本)', r)
        if not w:
            print('勝敗が読めない', x, r)
            continue
        rows.append({'no': no or len(rows) + 1, 'title': t, 'fighter1': n1, 'gym1': z(m[2]), 'fighter2': n2, 'gym2': z(m[4]), 'winner': w, 'method': meth, 'round': rd[1] if rd else '', 'time': '', 'video': '', 'label': '',
                     'rule': 'アマチュア（立ち技）' if re.search('セミプロ|ジュニア|アマ|オヤジ|おやじ|アニキ|あにき', t) else 'キック'})
        no = 0
    if len({r['no'] for r in rows}) != len(rows) or not any(re.search(r'第\s*\d+\s*試合', x) for x in ls):   # 番号の無い記事（RKA86）はメインから順
        for k, r in enumerate(rows):
            r['no'] = len(rows) - k
    return rows


def finish(rows, sid):
    return [dict(r, sb_id=sid, match_no=str(r['no'])) for r in rows]


def blob(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': S.UA}), timeout=60).read()


def article(page):
    t = re.sub(r'(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->', '', page)
    t = re.sub(r'(?is)<a\b[^>]*?href=["\']?([^"\' >]+)[^>]*>(.*?)</a>', r'\2 ⟨\1⟩ ', t)
    t = re.sub(r'(?i)<br\s*/?>|</p>|</div>|</tr>|</li>|</h\d>|</dd>|</dt>', '\n', t)
    t = H.unescape(re.sub(r'<[^>]+>', '', t))
    return [x.strip() for x in t.split('\n') if x.strip()]


def ama(pdfs, no):
    """[(題名, bytes)] → 試合の一覧（PDF ごとに番号が 1 から始まるので、続きの番号にする）"""
    rows = []
    for nm, data in pdfs:
        if 'トーナメント' in nm:   # 絵のトーナメント表。同じ試合がタイトルマッチの表にある
            continue
        rs = ama_pdf(data, ' '.join(x for x in ('フロア' if 'フロア' in nm else 'リング' if 'リング' in nm else '', 'ジュニア' if re.search('Jr|ジュニア', nm) else '') if x))
        base = max([r['no'] for r in rows] or [0])
        base = (base + 99) // 100 * 100
        rows += [dict(r, no=base + r['no']) for r in rs]
    return rows


def main():
    posts = {}
    txt = []
    for p in range(1, 4):
        ls = article(blob(BASE + '?p=%d' % p).decode('utf-8', 'replace'))
        txt += ls
        for x in ls:
            m = re.match(r'^(.*試合結果.*?)\s*⟨(%sarchives/\d+\.html)⟩$' % re.escape(BASE), x)
            if m:
                posts.setdefault(m[2], z(m[1]))
        time.sleep(1)
    whole = z(' '.join(txt))
    pro, am = [], []
    for u, t in posts.items():
        ls = article(blob(u).decode('utf-8', 'replace'))
        post = next((re.match(r'(\d{4})年', x)[1] for x in ls[:12] if re.match(r'\d{4}年\d+月\d+日$', x)), '')
        m = re.search(r'RKA\s*(\d+)', t)
        if m:
            d = next((x for x in ls[:12] if re.match(r'\d{4}年\d+月\d+日$', x)), '')   # 結果の記事は大会の日の夜に出る（RKA83〜86 の4回とも）
            q = re.match(r'(\d+)年(\d+)月(\d+)日', d)
            day = '%04d-%02d-%02d' % tuple(int(v) for v in q.groups())
            sid = 'rka' + m[1]
            pro.append(({'sb_id': sid, 'date': day, 'name': '琉球かきだみし' + m[1], 'venue': '', 'url': u}, finish(rka(ls), sid)))
            continue
        m = re.search(r'第\s*(\d+)\s*回', t + ' '.join(ls[:30]))
        if not m:
            continue
        no = m[1]
        day = DAYS.get('a' + no)
        if not day:
            q = re.search(r'(?:(\d{4})年)?\s*(\d+)月(\d+)日\s*\(.\)[^。]{0,20}第%s回全沖' % no, whole)
            if not q:
                print('大会の日が分からない（DAYS に足す）', no, u)
                continue
            day = '%04d-%02d-%02d' % (int(q[1] or post), int(q[2]), int(q[3]))
        pd = []
        for v in dict.fromkeys(re.findall(r'⟨(https?://[^⟩]+?\.pdf)⟩', ' '.join(ls))):
            pd.append((unicodedata.normalize('NFC', urllib.parse.unquote(v).split('/')[-1]), blob(v)))
            time.sleep(1)
        sid = 'a' + no
        am.append(({'sb_id': sid, 'date': day, 'name': '第%s回全沖縄アマチュアキックボクシング大会' % no, 'venue': '沖縄空手会館', 'url': u}, finish(ama(pd, no), sid)))
    if pro:
        save(os.path.join(S.ROOT, 'data', 'mh_rka'), pro)
    if am:
        save(os.path.join(S.ROOT, 'data', 'mh_rka_ama'), am)


if __name__ == '__main__':
    main()
