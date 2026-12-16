"""JAKF（日本アマチュアキックボクシング連盟）の SMASHERS（アマチュアキック）の試合結果を公式サイトから自動で取り込む（作業E 15回目）。

読む所：https://kick-innovation.com/download.php（アマチュア大会の記事の一覧）と、そこの ama_detail.php?id=番号 の「試合結果」の記事
書く所：data/mh_smashers/events.tsv・bouts.tsv（mh_* と同じ形、団体 smashers）。大会の番号は「s＋記事の番号」。
記事の書き方は年によって違う：○×の行が2つで1試合、決まり手は「第N試合」の行か、2人の間か、後ろの行にある。「A×vs○B」の1行の形もある。
「判定3-0」は赤-青の順の大会と、勝った方を先に書く大会がある。印と点が逆の試合は、その大会に「0-3」の形がほかにあるときだけ
食い違いとみなして勝者を空にする（「勝者 ○○」の行が印と合えばそのまま）。中止・不戦勝・はじめてのガチスパー（非公式戦）は入れない。

使い方: python3 fetchers/smashers.py [--all] [保存したページ…（ファイル名に id_番号 が入っていること）]
"""
import glob
import os
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S
from mondomuyou import save

OUT = os.path.join(S.ROOT, 'data', 'mh_smashers')
SITE = 'https://kick-innovation.com/'
W, L, D = '〇○◯◎⚪◉●', '×✕✖☓Ｘ✗', '△▲'
MK = W + L + D
GYM = re.compile(r'ジム|道場|GYM|Gym|gym|[A-Za-z]{3,}|会$|塾|館|支部|クラブ|キック|フリー|スピリッツ|総本部|連盟|格闘|シェイプ')
# 記事に日付や会場がはっきり書かれていない大会（題名の日付は記事の日付のことがある）
OM, SJ, SN, YN = '東京・ゴールドジムサウス東京アネックス', '東京・新宿FACE', '東京・品川インターシティホール', '山梨・山梨県流通センター流通会館'
FIX = {'s27': {'date': '2015-04-19', 'name': 'SMASHERS ウィングス'}, 's36': {'date': '2015-05-31', 'name': 'SMASHERS 山梨', 'venue': ''}, 's46': {'venue': YN},
       's56': {'name': "SMASHERS Champion's Carnival 2015", 'venue': '東京・ディファ有明'}, 's65': {'venue': OM},
       's194': {'name': 'SMASHERS 2021 ゴールドジムサウス東京ANNEX大会', 'venue': OM}, 's195': {'name': 'SMASHERS 2021 ゴールドジムサウス東京ANNEX大会', 'venue': OM},
       's119': {'date': '', 'name': '第188回 SMASHERS＆第17回全日本アマチュアキックボクシング選手権'}, 's168': {'name': '第1回 SMASHERS SAITAMA', 'venue': '埼玉・WINGSキックボクシングジム'},
       's204': {'name': '第212回 SMASHERS 千葉大会', 'venue': '千葉・TKPガーデンシティ千葉'}, 's217': {'name': '第216回 SMASHERS 埼玉・所沢大会', 'venue': '埼玉・WINGSキックボクシングジム'},
       's218': {'venue': SJ}, 's223': {'venue': '群馬・ストライフキックボクシングジム'}, 's229': {'name': '第220回 SMASHERS 群馬・前橋大会', 'venue': ''},
       's96': {'date': '2016-11-20', 'venue': YN}, 's178': {'venue': YN}, 's286': {'date': '2025-09-14'}}


def z(s):
    s = unicodedata.normalize('NFKC', s)
    s = re.sub(r'(?<=[ァ-ヶ])[-‐‑–—―－−](?=[ァ-ヶ群塾]|$)', 'ー', s)   # 長音を横棒で書いた「サ-」「ヒ‐ル」
    s = re.sub(r'(?<=\d)\s*[‐‑‒–—―ー−ｰ-]\s*(?=\d)', '-', s)
    return re.sub(r'\s+', ' ', s).strip()


def gymof(s):
    """「みやぎ ひろし／Freedom@OZ／126cm」「橋本道場/148cm/中2」→ 所属だけ"""
    for x in re.split(r'[/／]', z(s)):
        x = x.strip(' ・、')
        if not x or re.fullmatch(r'[ぁ-んー・ ]+', x) or re.search(r'\d\s*(?:cm|歳|才|kg|戦)|^(?:小|中|高|大)(?:学生?)?\s*\d|^\d+年?$|^一般$|年生$', x, re.I):
            continue
        return re.sub(r'\s*\d{3}\s*cm.*$', '', x)
    return ''


def who(s, ruby=False):
    """印の付いた1人分の行 →（印, 名前, 所属）"""
    s = re.sub(r'中野かずおなかのかずお', '中野かずお', re.sub(r'(?<![\s　\xa0])\xa0(?![\s　\xa0])', '  ', s))
    t = re.sub(r'[※＊*★☆]\s*\d*\s*$|[※★☆]', '', re.sub('[　\xa0]', ' ', s)).strip()
    t = re.sub(r"^([%s]?\s*\S{1,3} \S{1,3}?)(?=(?:Refre'K|OZジム|伊原道場|日本空手道))" % MK, r'\1  ', t)
    k = ''
    if t and t[0] in MK:
        k, t = t[0], t[1:].strip()
    elif t and t[-1] in MK:
        k, t = t[-1], t[:-1].strip()
    t = re.sub(r'[(（][ぁ-ん]{1,6}[)）](?=\s*[一-龥(（])', '', t)
    m = re.match(r'^(.*?)\s*[(（](.*?)(?:[)）]|$)(.*)$', t)
    if not re.search('[(（]', t) and re.search(r'[/／]', t):   # 「名前/所属」
        n, g = re.split(r'\s*[/／]\s*', t, maxsplit=1)
    elif m and m[1].strip():
        n, g = m[1], gymof(re.split(r'[)）]', t[m.end(1):].strip()[1:])[0]) or gymof(m[2])
        g = g if '(' not in m[2] and '（' not in m[2] else gymof(m[2] + '）')
    elif m and m[3].strip():   # （所属）名前
        n, g = m[3], gymof(m[2])
    else:
        p = re.split(r'\s{2,}', t)
        t1 = [x for x in t.split(' ') if x]
        if len(p) >= 3 and len(p[0]) <= 2:
            n, g = p[0] + ' ' + p[1], ' '.join(p[2:])
        elif len(p) >= 2 and len(re.sub(r'\s', '', p[0])) >= 3:
            n, g = p[0], ' '.join(p[1:])
        else:
            t1 = [x for x in re.sub(r'(?<=[一-龥ぁ-んァ-ヶ])(?=[A-Z]{3})', ' ', t).split(' ') if x]
            if len(t1) >= 3 and len(t1[0]) <= 3 and not GYM.search(t1[1]):
                n, g = t1[0] + ' ' + t1[1], ' '.join(t1[2:])
            elif len(t1) == 2 and (GYM.search(t1[1]) or len(t1[0]) >= 4):
                n, g = t1
            elif len(t1) >= 3:
                n, g = t1[0], ' '.join(t1[1:])
            else:
                n, g = t, ''
        g = z(g)
    n = re.sub(r'\s*[/／]\s*$', '', z(n))
    if re.search('[一-龥]', n):   # 漢字の名前の後ろに読みが続いている
        n = re.sub(r'(?<=[一-龥々])(?:\s*[ぁ-んー]+){2}$', '', n) if re.search(r'[一-龥] *[ぁ-ん]+ [ぁ-ん]+$', n) else re.sub(r'(?<=[一-龥々])\s*[ぁ-んー]{4,}$', '', n)
    g = re.sub(r'^\W*MWS$', 'マイウェイスピリッツ', g)
    return k, S.name(n), g


def side(s, left):
    """「所属　名前　vs　名前　所属」の片方 →（印, 名前, 所属）"""
    s = s.replace('　', ' ').replace('不死鳥道場田中', '不死鳥道場 田中').strip()
    k = ''
    if s and s[0] in MK:
        k, s = s[0], s[1:].strip()
    elif s and s[-1] in MK:
        k, s = s[-1], s[:-1].strip()
    if re.search('[(（]', s):
        f = who(s)
        return k, f[1], f[2]
    u = s.split()
    if len(u) == 1:
        return k, S.name(u[0]), ''
    if left:
        u = u[::-1]
    n = 1 if len(u[0]) >= 4 or len(u) == 2 and (GYM.search(u[1]) or len(u[0]) >= 3) else 2
    a, b = u[:n], u[n:]
    if left:
        a, b = a[::-1], b[::-1]
    return k, S.name(' '.join(a)), z(' '.join(b))


def method(s):
    t = z(s)
    t = t.replace('’', "'").replace('”', '"').replace('′', "'").replace('″', '"')
    r = re.search(r'([1-5])\s*(?:R|ラウンド)', t)
    if re.search(r'KO', t):
        m = re.search(r"(\d+)\s*(?:'|分|:)\s*(\d{1,2})", t)
        return ('TKO' if 'TKO' in t else 'KO'), (r[1] if r else ''), (f'{int(m[1])}:{int(m[2]):02d}' if m else ''), None
    p = re.search(r'(?<![\d.])([0-3])-([0-3])(?![\d.])', t)
    if p:
        return ('延長' if '延長' in t or 'EX' in t else '') + f'判定{max(p[1], p[2])}-{min(p[1], p[2])}', '', '', (p[1], p[2])
    for k in ('反則', '負傷', '棄権', 'ドクター'):
        if k in t:
            return k, (r[1] if r else ''), '', None
    return ('判定' if '判定' in t else ''), '', '', None


def isf(l):
    return bool(re.match(r'^[%s]\s*\S' % MK, l)) and not re.search(r'上側|下側|赤コーナー|青コーナー', l)


def parse(ls, sid, url):
    ls = [re.sub('[\ufe0e\ufe0f]', '', x).replace('　', '　').strip() for x in ls]
    i = next((k for k, x in enumerate(ls) if re.match(r'^［?20\d\d[./]\d+[./]\d+', x) and ('SMASH' in z(x).upper() or 'ＳＭＡＳ' in x)), None)
    if i is None:
        i = next((k for k, x in enumerate(ls) if 'SMASHERS' in z(x).upper() and '結果' in x), None)
    if i is None:
        return []
    e = next((k for k in range(i + 1, len(ls)) if re.match(r'^(一覧へ戻る|戻る|←|Copyright|PAGE TOP|©|お問い合わせ$|«)', ls[k])), len(ls))
    ttl, body = z(ls[i]), ls[i + 1:e]
    items = []
    nomark = sum('勝者' in x for x in body) > 15 and sum(isf(x) for x in body) < 10   # ○×の印が無く「勝者 名前」だけの記事
    for x in body:
        y = z(x)
        # 「◆第38試合」が前の行の後ろにつながっている形
        h = re.match(r'^.{0,3}?第?\s*(\d+)\s*(?:試\s*合|\))\s*(.*)$', y) if re.match(r'^[^\d第]{0,3}第\s*\d+\s*試\s*合|^\d+\)', y) else None
        if h:
            items.append(('H', int(h[1]), h[2]))
            rest = re.split(r'第?\s*[0-9０-９]+\s*(?:試\s*合|[)）])', x, maxsplit=1)[1].strip()
            if isf(rest) or re.search(r'[vVｖＶ][sSｓＳ]', rest) and (nomark or re.search('[%s]' % MK, rest)):
                items[-1] = ('H', int(h[1]), '')
                x = rest
            else:
                continue
        h = re.match(r'^◆[–-]?([^＝]{1,12}級?)＝\s*(?=[%s])(.+?)(?:\s+([０-９0-9][ＲR].*|[０-３]－[０-３].*))?$' % MK, x)   # 「◆-25kg＝◎A VS ×B 1RKO」
        if h:
            items.append(('H', 0, '決勝 -' + z(h[1]) + ' ' + z(h[3] or '')))
            x = h[2]
        x = re.sub(r'^[vVｖＶ][sSｓＳ][.．]?\s*(?=[%s])' % MK, '', x)
        q = re.split(r'\s*[vVｖＶ][sSｓＳ][.．]?\s*', x)
        if len(q) == 2 and re.search('[%s]' % MK, q[0]) and re.search('[%s]' % MK, q[1]):
            items.append(('P', q[0], q[1]))
        elif nomark and len(q) == 2 and len(q[0]) > 2 and len(q[1]) > 2 and items and items[-1][0] == 'H':
            items.append(('P', q[0], q[1]))
        elif nomark and re.search(r'[^\s(（]+\s*[(（].+[)）]$', x) and not re.search('判定|勝者|KO', y) and (items and items[-1][0] == 'H' or len(items) > 1 and items[-1][0] == 'F' and items[-2][0] == 'H'):
            items.append(('F', x, ''))
        elif isf(x):
            items.append(('F', x, ''))
        elif y and y.lower() not in ('vs', 'vs.'):
            items.append(('T', y, ''))
    ruby = len(re.findall(r'(?m)^[%s].*?[一-龥][ぁ-ん]{4,}[(（]' % MK, '\n'.join(body))) > 10
    bl, cur = [], None
    for it in items:
        if it[0] == 'H':
            cur = {'n': it[1] or None, 'c': it[2], 'f': [], 't': []}
            bl.append(cur)
        elif it[0] in 'FP':
            if cur is None or len(cur['f']) >= 2:
                c = ''
                if cur is not None and cur['t']:   # 「◆＜-25kg トーナメント＞」のような番号の無い見出し
                    c = ' '.join(x for x in cur['t'] if re.search(r'kg|㎏|級|トーナメント|回戦|決勝', x))[-40:]
                cur = {'n': None, 'c': c, 'f': [], 't': []}
                bl.append(cur)
            if it[0] == 'P':
                a, b = it[1], it[2]
                if not re.search('[(（]', a + b) or not re.search('[%s]' % MK, a + b):   # 「所属　名前×　VS　○名前　所属」
                    cur['f'] += [side(a, True), side(b, False)]
                else:
                    cur['f'] += [who(a, ruby), who(b, ruby)]
            else:
                cur['f'].append(who(it[1], ruby))
        elif cur is not None and len(cur['t']) < 8:
            cur['t'].append(it[1])
    rows, base, last, hf, bad = [], 0, 0, 0, []
    for c in bl:
        if len(c['f']) == 2 and re.search('MVP|賞|kg|=|調整中|^Tree|Tree$|岡山ジム', c['f'][0][1] + c['f'][1][1]):
            continue
        if len(c['f']) != 2:
            if c['f']:
                print('読めない試合', sid, c)
            continue
        a, b = c['f']
        tx = [x for x in c['t'] if not re.match(r'^[※*]', x) or re.search('判定|勝者|KO', x)]
        tx = [x for x in tx if re.search(r'判定|KO|勝者|\d-\d|draw|ドロー|引き?分|不戦|中止|欠場|反則|棄権|失格|ノーコン|NC|kg|級|回戦|決勝|クラス', x, re.I)][:4]
        s = c['c'] + ' ' + ' '.join(tx)
        if re.search(r'不戦|中止|エキシ|欠場', s):
            continue
        g = ['W' if f[0] in W else 'L' if f[0] in L else 'D' for f in (a, b) if f[0]]
        w = {'WL': '1', 'LW': '2', 'DD': 'draw'}.get(''.join(g), '')
        rt = re.sub(r'王座|[-+]?\d+(?:\.\d+)?\s*(?:kg|㎏|cm)', ' ', s)
        me, r, tm, p = method(rt)
        if not g and re.search(r'draw|ドロー|引き?分', s, re.I):
            w = 'draw'
        v = re.search(r'勝者\s*[:：]?\s*(.+?)(?:$| (?=判定|\d))', z(' '.join(tx)))
        ok = False
        if v:
            q = re.sub(r'[\s・]', '', v[1]).replace('﨑', '崎').replace('髙', '高')
            same = [re.sub(r'[\s・]', '', f[1]).replace('﨑', '崎').replace('髙', '高') == q for f in (a, b)]
            if not g and not any(same):
                print('勝者の名前が合わない', sid, c)
                if c['n'] is not None:
                    last = c['n']
                continue
            if any(same) and not all(same):
                y = '1' if same[0] else '2'
                if w and w != y:
                    print('印と勝者が違う', sid, c)
                    w = ''
                else:
                    w = y
                ok = True
        if not w:
            print('印が合わない', sid, c)
        if c['n'] is not None:
            if c['n'] + base <= last - 5:
                base += 200
            last = max(last, c['n'] + base)
            no = c['n'] + base
        else:
            last += 1
            no = last
        if w == 'draw':
            me, r, tm = '引き分け' + (f'（判定{p[0]}-{p[1]}）' if p else ''), '', ''
        elif not me and '◎' in (a[0], b[0]):
            me = 'KO'
        if p and w in ('1', '2') and p[0] < p[1]:
            hf += 1
        t = re.split(r'(?:[1-3]\s*R|延長)?\s*判定|[1-3]\s*R\s*(?:\d|T?KO|$)|T?KO|勝者|\d-\d|引き?分|draw|[・(]?上側|●上側', c['c'] or ' '.join(x for x in tx if re.search('kg|級|クラス', x)), flags=re.I)[0]
        t = re.sub(r'[※◆■＜＞<>【】●]|\(1[:\']30.*$|\(?1\'30".*$', ' ', t)
        if re.search(r'VS|❖', t):
            t = ''
        if sid == 's178' and c['n'] is None and not t.startswith('決勝'):
            t = '全日本選手権トーナメント 1回戦'
        row = {'sb_id': sid, 'match_no': str(no), 'title': z('アマチュア ' + t).rstrip(' /・-('), 'fighter1': a[1], 'gym1': a[2], 'fighter2': b[1], 'gym2': b[2],
               'winner': w, 'method': me, 'round': r, 'time': tm, 'rule': 'アマチュア（立ち技）'}
        if p and w in ('1', '2') and p[0] != p[1] and (p[0] > p[1]) != (w == '1') and not ok:
            bad.append(row)
        rows.append(row)
    if hf > 2:   # 「0-3」の形もある大会＝赤-青の順で書いている
        for row in bad:
            print('印と点が逆', sid, row['match_no'], row['fighter1'], row['fighter2'], row['winner'], row['method'])
            row['winner'] = ''
    a = z(' '.join([ls[i]] + body[:40]))
    m = re.match(r'^\[?(20\d\d)[./](\d+)[./](\d+)', ttl)
    d = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}' if m else ''
    for q in re.finditer(r'(20\d\d)\s*[年./]\s*(\d{1,2})\s*[月./]\s*(\d{1,2})', z(' '.join(body[:25]))):   # 本文の開催日（記事の日付の前40日まで）
        x = f'{q[1]}-{int(q[2]):02d}-{int(q[3]):02d}'
        if not d or x <= d and x[:4] == d[:4] and (int(d[5:7]) - int(q[2])) <= 1:
            d = x
            break
    n = re.search(r'第\s*(\d+)\s*回\s*(?:JAKF\S*\s*|定期戦\s*|日本アマ\S+?定期戦\s*「?|J(?=SMASH))*SMASH?ERS\s*(中国)?', z(ttl + ' ' + ' '.join(body[:12])))
    pl = re.search(r'(?:東京|山梨|群馬|千葉|埼玉|神奈川)\s*・\s*(?:大森|[^\s大/(「]+)', ttl)
    name = f'第{n[1]}回 SMASHERS' + ('中国地区大会' if '中国' in ttl else '') if n else z(re.sub(r'^\[?[\d/().\]日月火水木金土祝]+|試合結果.*$|[<>＜＞「」]', '', ttl))
    if pl and '中国' not in name:
        name += ' ' + pl[0].replace(' ', '') + '大会'
    v = re.search(r'(?:会場|場所)\s*[:/・]?\s*([^\s(/■]+(?:\s*(?:サウス東京|ANNEX|アネックス|FACE))*)', a)
    ev = {'sb_id': sid, 'date': d, 'name': name, 'venue': z(v[1]).strip('「」:') if v else '', 'url': url}
    ev['name'] = ev['name'].replace(')試合結果大会', '大会')
    if not ev['venue'] or re.search('ゴールドジム', ev['venue']):   # 「東京・大森大会」＝ゴールドジムサウス東京アネックス、「東京・新宿大会」＝新宿FACE、「東京・品川大会」＝品川インターシティホール（募集の記事に会場がある）
        ev['venue'] = next((v for k, v in (('大森', OM), ('ゴールドジム', OM), ('新宿', SJ), ('品川', SN)) if k in ttl + ev['name'] + ev['venue']), ev['venue'])
    ev['venue'] = {'新宿FACE': SJ, '品川インターシティホール': SN, '品川インターシティーホール': SN, 'ディファ有明': '東京・ディファ有明', 'マスターズピット': '千葉・マスターズピット', '岡山ジム水島道場': '岡山・岡山ジム水島道場',
                   '山梨県流通会館': YN, '山梨県流通センター': YN, 'ALSOKぐんま総合スポーツセンター': '群馬・ALSOKぐんま総合スポーツセンター', 'ダイケンウイングスジム': '山梨・ダイケンウイングスジム'}.get(ev['venue'], ev['venue'])
    ev.update(FIX.get(sid, {}))
    return [(ev, rows)] if rows else []


def main():
    a, got = [x for x in sys.argv[1:] if x != '--all'], []
    if a:
        for p in sorted(a, key=lambda p: int(re.search(r'id_(\d+)', p)[1])):
            i = re.search(r'id_(\d+)', p)[1]
            got += parse(S.lines(open(p, encoding='utf-8', errors='replace').read()), 's' + i, SITE + 'ama_detail.php?id=' + i)
    else:
        t = S.get(SITE + 'download.php')
        ids = []
        for m in re.finditer(r'(?s)<a[^>]+href="(?:\./)?ama_detail\.php\?id=(\d+)"[^>]*>(.*?)</a>', t):
            if int(m[1]) not in ids:
                ids.append(int(m[1]))
        ids.sort(reverse=True)
        if not ids:
            sys.exit('記事の一覧が読めない')
        for i in ids if '--all' in sys.argv else ids[:6]:
            time.sleep(1)
            t = S.lines(S.get(f'{SITE}ama_detail.php?id={i}'))
            if sum(isf(x) for x in t) >= 10:
                got += parse(t, f's{i}', f'{SITE}ama_detail.php?id={i}')
        if not got:
            print('新しい結果の記事は無い')
            return
    one = {ev['sb_id']: (ev, rows) for ev, rows in got}
    if 's195' in one and 's194' in one:   # 同じ大会の前半戦・後半戦
        one['s194'][1].extend(dict(r, sb_id='s194', match_no=str(int(r['match_no']) + 100)) for r in one.pop('s195')[1])
    one.pop('s56', None)   # 2015-12-12 Champion's Carnival は eFight の結果（INNOVATION の大会）に全試合がある
    save(OUT, [x for x in one.values() if x[0]['date']])


if __name__ == '__main__':
    main()
