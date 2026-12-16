"""キックボクシング直心会（大阪・平野区）の公式サイトから、直心会のアマチュア大会・KAKUMEI KICKBOXING・BORDER の全試合の結果を取り込む（作業A 127回目）。

出典：https://chokushinkai.com/ （WordPress。検索 ?s=結果&paged=N で題名の一覧、記事は ?p=番号）。2014年4月〜今。
書く所（k1group と同じ形。最後に rule の列）：
  data/mh_chokushin_ama/  直心会アマチュアキックボクシング交流大会・KAKUMEI のアマチュア大会・KAKUMEIチャレンジ・BORDERチャレンジ（ルールは全部「アマチュア（立ち技）」）
  data/mh_kakumei/        KAKUMEI KICKBOXING・BORDER のプロの大会（ジュニアの試合は「アマチュア（立ち技）」）
大会の番号は「日付＋a（アマ）/p（プロ）」。ジュニアと一般が別の記事の大会は、日付で1つにまとめる。

記事の形は年で違う（どれも読む）：
  2014〜2018年：印 → 名前(ｶﾅ)[ジム] → 【判定3-0】 → 名前(ｶﾅ)[ジム] → 印
  2019〜2020年：印 → 名前(ｶﾅ)[ジム] → 印 → 名前(ｶﾅ)[ジム] → 判定3-0（…）
  2021年：「× 名前 ｶﾅ ジム」の1行
  2022年〜：印・名前・かな・ジムが1行ずつ
  プロ：「○名前（ジム/肩書き）」、2014年は「○ 名前[ジム] 【判定3-0】 名前[ジム] ×」
ほかの団体の大会（NEXT☆LEVEL・S-1・どついたるねん など）の記事は、直心会の選手の試合だけで、主催者の結果から入っているので読まない。
判定の数字と○×が合わない試合は勝者を空にする。

使い方: python3 fetchers/chokushinkai.py [--all]        （ふだんは新しい2ページの一覧だけ）
        python3 fetchers/chokushinkai.py --dir フォルダ  （保存した index.txt と 番号.html を読む）
"""
import csv
import datetime
import html as H
import os
import re
import sys
import time
import unicodedata
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://chokushinkai.com/'
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video', 'rule']
AMA, PRO = 'mh_chokushin_ama', 'mh_kakumei'
WANT = re.compile(r'直心会.*(?:アマキック|アマチュア)|KAKUME|BORDER|BODER|BOREDER', re.I)
SKIP = re.compile(r'映像|動画|カード|募集|開催|見所|ランキング|チケット|スケジュール|VERSUS|ﾅｺﾞﾔ|ナゴヤ|名古屋|無名塾|出場|獲得')
MARK = '◎○×△▲?'
KANA = re.compile(r'^[ぁ-ゖァ-ヺー゛゜・\s]+$')


def norm(s):
    s = re.sub('[​-‏﻿]', '', s)
    s = s.replace('✕', '×').replace('✖', '×').replace('〇', '○').replace('◯', '○').replace('⭕', '○').replace('❌', '×')
    return re.sub(r'[ \t　\xa0]+', ' ', s).strip()


def z(s):
    return unicodedata.normalize('NFKC', s)


def lines_of(page):
    t = re.sub(r'(?is)<(script|style|noscript).*?</\1>', '', page)
    t = re.sub(r'(?i)<br\s*/?>|</(p|div|li|tr|h\d|td|th)>', '\n', t)
    t = H.unescape(re.sub(r'<[^>]+>', '', t))
    ls = [norm(x) for x in t.split('\n')]
    ls = [x for x in ls if x]
    # 記事の始まり（「2026年05月27日」→題名）から「一覧に戻る」まで
    end = next((i for i, x in enumerate(ls) if x.startswith('一覧に戻る')), len(ls))
    st = next((i for i in range(end) if re.match(r'^\d{4}年\d{1,2}月\d{1,2}日$', ls[i]) and i + 1 < end and not re.match(r'^\d{4}年', ls[i + 1])), None)
    if st is None:
        return '', []
    body = '\n'.join(ls[st + 2:end])
    body = re.sub(r'第\s*\n?\s*(\d+)\s*\n?\s*試合', r'第\1試合', body)           # 「第／1／試合」と3行に分かれた記事
    body = re.sub(r'^■\n(?=第\d+試合)', '', body, flags=re.M)
    if '試合\n' not in body and len(re.findall(r'^\d{1,3}\n.*(?:kg|㎏|級)', body, re.M)) > 5:      # 2022年1月23日だけ「第N試合」でなく番号だけの行
        body = re.sub(r'^▼\n(.*クラス.*)$', r'≪\1≫', body, flags=re.M)
        body = re.sub(r'^(\d{1,3})\n(?=.*(?:kg|㎏|級))', r'第\1試合\n', body, flags=re.M)
    return ls[st + 1], body.split('\n')


def post_date(page):
    m = re.search(r'>\s*(20\d\d)年(\d{1,2})月(\d{1,2})日\s*<', page)
    return tuple(map(int, m.groups())) if m else None


def person(s, loose=False):
    s = re.sub(r'([\]］])\s*(?:[①-⑳]|[*＊].*|不戦勝|[%s])\s*$' % MARK, r'\1', s)      # 「[直心会]①」＝その日の何試合目、「]＊敢闘賞」
    """「名前(ｶﾅ)[ジム]」「名前 ｶﾅ ジム」「名前（ジム/肩書き）」→ (名前, ジム)。読めなければ None"""
    m = re.match(r'^(.+?)\s*[(（][^)）]*[)）]?\s*[\[［](.*?)[\]］]?$', s)
    if m and re.search(r'[\[［]', s):
        return clean(m[1]), gym_of(m[2])
    m = re.match(r'^(.+?)\s*[\[［](.+?)[\]］]$', s)
    if m:
        return clean(m[1]), gym_of(m[2])
    m = re.match(r'^(.+?)\s+([ｦ-ﾟ･][ｦ-ﾟ･ ]*)(?:\s+(.+))?$', s)
    if m:
        return clean(m[1]), z(m[3] or '').strip()
    m = re.match(r'^(.+?)\s+([ぁ-ゖー]+(?: [ぁ-ゖー]+)*)\s+(.+)$', s)          # 「大山 美思 おおやま みこと MKHG」（2025年〜）
    if m and not re.search(r'[(（]', s):
        return clean(m[1]), z(m[3]).strip()
    m = re.match(r'^(.+?)\s*[(（](.+)[)）]', s)
    if m:
        g = re.split(r'[/／]', z(m[2]))[0].strip()
        return clean(m[1]), '' if re.search(r'王者|挑戦者|\d位', g) else g
    k = s.split(' ')                                       # かなの無い「上野 晃勢 魁塾中川道場」「マーク・チャディー シカGYM」
    if loose and len(k) == 2:
        return clean(k[0]), z(k[1])
    if loose and len(k) >= 3 and re.match(r'^[一-龥々ぁ-ヺー]+$', k[0] + k[1]):
        return clean(k[0] + ' ' + k[1]), z(' '.join(k[2:]))
    return None


def gym_of(g):
    return re.split(r'[/／](?=.*(?:王者|位|級))', z(g))[0].strip()


def clean(n):
    n = re.sub('[①-⑳]', '', n)                             # 「市南 寛太②」＝その日の2試合目
    n = re.sub(r'^(?:挑戦者|王者)\s*[:：]\s*', '', z(n).replace('･', '・'))
    if re.search(r'[A-Za-z]', n) and not re.search(r'[ぁ-ゖァ-ヺ一-龥]', n):
        return n.strip()
    return re.sub(r'\s+', '', n).strip('*＊').replace('!', '！').replace('~', '～')


def result(txt):
    """→ (決まり手, R, 時間, 点1, 点2, 引き分け?)"""
    t = z(txt).replace(';', ':').replace('：', ':').replace('−', '-').replace('‐', '-').replace('―', '-').replace('–', '-')
    ext = '延長' if '延長' in t else ''
    if re.search(r'ノーコンテスト|N\.?C\.?(?![A-Za-z])|無効', t):
        m = re.search(r'(\d)\s*R\s*(\d+):(\d\d)', t)
        return 'ノーコンテスト', m[1] if m else '', '%d:%s' % (int(m[2]), m[3]) if m else '', None, None, None
    m = re.search(r'(\d)\s*R\s*(\d+)\s*[:分]\s*(\d{1,2})\s*秒?\s*[,、 ]*(T?KO|反則|失格|負傷判定)', t)
    if m:
        return m[4], m[1], '%d:%02d' % (int(m[2]), int(m[3])), None, None, False
    m = re.search(r'(\d)\s*R\s*(\d{1,2})\s*秒\s*(T?KO)', t)
    if m:
        return m[3], m[1], '0:%02d' % int(m[2]), None, None, False
    m = re.search(r'(T?KO)\s*[:(]?\s*(\d)\s*R\s*(?:(\d+)\s*[:分])?\s*(\d{1,2})?\s*秒?', t)
    if m:
        tm = '%d:%02d' % (int(m[3] or 0), int(m[4])) if m[4] else ''
        return m[1], m[2], tm, None, None, False
    m = re.search(r'(\d)\s*R\s*(?:終了)?\s*(T?KO)(?![A-Za-z])', t)
    if m:
        return m[2], m[1], '', None, None, False
    m = re.search(r'(T|テクニカル|負傷)?\s*判定\s*[:(]?\s*(\d)\s*[-:]\s*(\d)', t)
    if m:
        return ext + ('負傷' if m[1] else '') + '判定%s-%s' % tuple(sorted((m[2], m[3]), reverse=True)), '', '', int(m[2]), int(m[3]), False
    m = re.search(r'判定\s*\(((?:\d\d-\d\d/?){3})\)', t)          # 「判定(30-27/30-27/29-27)」
    if m:
        q = [tuple(map(int, y.split('-'))) for y in m[1].strip('/').split('/')]
        a, b = sum(x > y for x, y in q), sum(x < y for x, y in q)
        return '判定%d-%d' % (max(a, b), min(a, b)), '', '', a, b, False
    m = re.search(r'ドロー\s*[:(]?\s*(?:(\d)\s*[-:]\s*(\d))?', t)
    if m:
        return '引き分け（%s判定%s-%s）' % ((ext,) + tuple(sorted((m[1], m[2]), reverse=True))) if m[1] else '引き分け', '', '', None, None, True
    m = re.search(r'不戦勝|不戦敗', t)
    if m:
        return '不戦勝', '', '', None, None, False
    m = re.search(r'反則|失格|棄権|(?<![A-Za-z])T?KO(?![A-Za-z])', t)
    if m:
        return m[0], '', '', None, None, False
    return None


ISRES = re.compile(r'^[【\[*＊ ]*(?:ノーコン|\d\s*R|T?判定|テクニカル|負傷判定|ﾄﾞﾛｰ|ドロー|引き?分|T?KO(?![A-Za-z])|延長|反則|失格|不戦|【)|^本戦')


def parse(page):
    """記事 → {title, date, name, venue, pro, bouts[…]}（読めない記事は None）"""
    title, ls = lines_of(page)
    if not ls:
        return None
    head = '\n'.join(ls[:14])
    m = re.search(r'(20\d\d)年\s*(\d{1,2})月\s*(\d{1,2})日', head)
    if not m:
        return None
    mt = re.match(r'^(\d{1,2})\.(\d{1,2})', title)
    mo, da = int(m[2]), int(m[3])
    if mt and (int(mt[1]), int(mt[2])) != (mo, da):      # 記事の中の日付の書き間違い（2014年9月21日の BORDER が「8月21日」）。題名の日付は告知でも同じ
        mo, da = int(mt[1]), int(mt[2])
    pd = post_date(page)
    yy = int(z(m[1]))
    wd = re.search(r'月\s*\d{1,2}日\s*[(（]([月火水木金土日])', head)
    if pd and wd and pd[0] != yy:                       # 記事の中の年の書き間違い（2019年5月12日〔日〕の BORDER が「2018年」）。曜日が合うほうの年にする
        ok = lambda y: '月火水木金土日'[datetime.date(y, mo, da).weekday()] == wd[1]
        if not ok(yy) and ok(pd[0]):
            yy = pd[0]
    date = '%d-%02d-%02d' % (yy, mo, da)
    v = re.search(r'\d{1,2}月\s*\d{1,2}日\s*(?:[(（][^)）]*[)）])?[ ＠@]*([^\n]*)', head)
    vm = re.search(r'[［\[]?(?:場所|会場)[］\]]?\s*[:：]?\s*([^\n]+)', head)
    venue = z((vm or v)[1]).strip() if (vm or v) else ''
    venue = re.sub(r'^大阪市(?:立)?(?=.)', lambda k: k[0], venue)
    nm = re.search(r'[［\[]?大会名[］\]]?\s*[:：]?\s*([^\n]+)', head)
    name = nm[1] if nm else ''
    if not name:
        for x in ls[:8]:
            if re.search(r'交流大会|交流戦|KAKUMEIチャレンジ|BORDER', z(x)) and not re.search(r'主催|認定|主管|^\d{4}年', x):
                name = x
                break
    name = z(name or title)
    if re.match(r'^\d{1,2}\.\d', name):                 # 大会名の書かれていない記事は題名から
        name = 'KAKUMEI KICKBOXING' if re.search(r'KAKUMEI KICKBOXING', name) else '直心会アマチュアキックボクシング交流大会'
    name = name.replace('–', '-')
    for k, vv in (('TK68', '大阪・ファイティングスポーツジムTK68'), ('瓜破会館', '大阪・瓜破会館'), ('平野区民ホール', '大阪・平野区民ホール'), ('プラザ平野', '大阪・コミュニティプラザ平野')):
        if k in venue or (not venue and k in z(head)):
            venue = vv
    name = re.sub(r'^(KAKUMEI KICKBOXING)\1$', r'\1', name)
    pro = bool(re.search(r'KAKUMEI KICKBOXING|BORDER', z(title + name), re.I)) and not re.search(r'チャレンジ|直心会|交流', title + name)
    out, sec, cur = [], '', None
    for x in ls:
        zx = z(x)
        h = re.match(r'^[■●◆]?\s*第\s*(\d+)\s*試合\s*[:：]?\s*(.*)$', zx)
        if not h and re.match(r'^■', x):
            h = re.match(r'^■\s*()(.+)$', zx)
        if re.match(r'^[≪《<【]+[^】]*(?:クラス|ジュニア|一般|女子|オヤジ|マスターズ)[^】]*[≫》>】]', x) and not h:
            sec, cur = zx.strip(), None
            continue
        if h:
            cur = {'no': h[1], 'head': h[2].strip(), 'sec': sec, 'lines': []}
            out.append(cur)
        elif cur is not None:
            cur['lines'].append(x)
    bouts = []
    for i, c in enumerate(out):
        b = bout(c)
        if b:
            b['no'] = int(c['no']) if c['no'] else None
            bouts.append(b)
    return {'title': title, 'date': date, 'name': name, 'venue': venue, 'pro': pro, 'bouts': bouts, 'blocks': len(out)}


def bout(c):
    ls = c['lines']
    toks, res = [], None
    if any(re.search(r'^\W*中止|】?中止', x) for x in ls[:10]) and not any(x[0] in MARK for x in ls):
        return None
    if any(re.search(r'勝敗なし', x) for x in ls[:10]):      # エキシビション
        return None
    i = 0
    while i < len(ls):
        x = ls[i]
        one = re.match(r'^([%s])\s*(.+?[\]）)])\s*【(.+?)】\s*(.+?[\]）)])\s*([%s])$' % (MARK, MARK), x)
        if one:                                        # 2014年の1行の形
            p, q = person(one[2]), person(one[4])
            if p and q:
                toks = [('M', one[1]), ('P', p), ('P', q), ('M', one[5])]
                res = result(one[3])
                break
        one = re.match(r'^([%s]?)\s*([^\[]+\[[^\]]+\])\s*【?([^】]+)】\s*([^\[]+\[[^\]]+\])\s*([%s]?)$' % (MARK, MARK), z(x).replace('[', '[')) if i < 2 else None
        if one and not toks and bool(one[1]) == bool(one[5]):      # 「木島 蓮[VERSUS]【ﾄﾞﾛｰ0-1】木村 嶺男[G.O.S]」（引き分けは印が無い）
            p, q, res = person(one[2]), person(one[4]), result(one[3])
            if p and q and res:
                toks = [('M', one[1] or '?'), ('P', p), ('P', q), ('M', one[5] or '?')]
                break
        if x in ('–', '―', 'ー', '-') or re.match(r'^[–―ー-] \S', x):   # ノーコンテストの試合の印
            x = '?' + x[1:]
            ls[i] = x
        if x in MARK:
            toks.append(('M', x))
            j, grp = i + 1, []
            while j < len(ls) and ls[j] not in MARK and ls[j] not in ('–', '―', 'ー', '-') and not ISRES.match(z(ls[j])) and ls[j][0] not in '＊*※' and len(grp) < 4:
                grp.append(ls[j])
                j += 1
            if grp and sum(1 for t in toks if t[0] == 'P') < 2:
                p = person(grp[0]) if re.search(r'[\[［]|[ｦ-ﾟ]|^[^()（）]+[(（][^()（）]+[)）]$', grp[0]) else None
                if p:
                    if not p[1] and len(grp) > 1:
                        p = (p[0], z(grp[1]))
                    toks.append(('P', p))
                    i += 2
                    continue
                rest = grp[1:]
                if rest and KANA.match(z(rest[0])) and (len(rest) > 1 or not re.search('ジム|塾|会', rest[0])):
                    rest = rest[1:]
                toks.append(('P', (clean(grp[0]), z(rest[0]).strip() if rest else '')))
                i = j
                continue
            i += 1
            continue
        if x[0] in MARK and sum(1 for t in toks if t[0] == 'P') < 2:
            p = person(x[1:].strip(), x[1:2] == ' ')
            if p:
                toks += [('M', x[0]), ('P', p)]
                i += 1
                continue
        if re.search(r'[\[［].+[\]］]$', x) and sum(1 for t in toks if t[0] == 'P') < 2 and not re.match(r'^[【\[＊*]', x):
            p = person(x)
            if p:
                toks.append(('P', p))
                i += 1
                continue
        if res is None and x[0] not in '※' and len(x) < 80:
            res = result(re.sub(r'^[＊* ]+', '', x)) if ISRES.match(z(x)) or re.match(r'^[＊*]\s*(?:\d|判|ﾄ|ド|T|K|延)', x) else None
        i += 1
        if len(toks) >= 4 and res:
            break
    ps = [t[1] for t in toks if t[0] == 'P']
    if not ps and len(ls) >= 3 and all(re.search(r'[（(].+[)）]$', x) for x in ls[:2]):   # 印の無い「名前（ジム）」2行（判定の数字でだけ勝ち負けが分かる）
        ps = [person(ls[0]), person(ls[1])]
        res = result(ls[2])
        if not all(ps) or not res:
            return None
    ms = [t[1] for t in toks if t[0] == 'M']
    if not ps and not ms:                                # 印を書き忘れた試合（名前・かな・ジムが1行ずつ、または1行）
        q = ls[1:] if ls and re.search(r'kg|級|㎏', z(ls[0])) and len(ls[0]) < 25 else ls
        if len(q) >= 7 and KANA.match(z(q[1])) and KANA.match(z(q[4])):
            ps, res = [(clean(q[0]), z(q[2])), (clean(q[3]), z(q[5]))], next((result(x) for x in q[6:8] if ISRES.match(z(x))), None)
        elif len(q) >= 3 and ISRES.match(z(q[2])) and all(re.search(r'\s[ぁ-ゖー ]+\s', x) for x in q[:2]):
            ps, res = [person(q[0]), person(q[1])], result(q[2])
        if not res or not all(ps):
            return None
    if len(ps) == 2 and not ms and res:
        ms = ['?', '?']
    if len(ps) != 2 or len(ms) < 2:
        return None
    ps = [(n, '' if g in ('非公開', '-', '—') else g) for n, g in ps]
    a, b = ms[0], ms[1]
    if ps[0][0] == ps[1][0] or not ps[0][0] or not ps[1][0]:
        return None
    if res is None:
        res = ('', '', '', None, None, False)
    meth, r, tm, s1, s2, dr = res
    if a in '△▲' and b in '△▲':
        w = 'draw'
        if meth and not meth.startswith('引き分け'):
            meth = '引き分け（%s）' % meth if '判定' in meth else meth
        meth = meth or '引き分け'
    elif a in '◎○' and b == '×':
        w = '1'
    elif b in '◎○' and a == '×':
        w = '2'
    elif a == b == '?' and dr is None:
        w = 'nc'
    elif a == b == '?' and dr:
        w = 'draw'
    elif a == b == '?' and s1 is not None and s1 == s2:
        w, meth = 'draw', '引き分け（%s）' % meth
    elif a == b == '?' and s1 is not None:
        w = '1' if s1 > s2 else '2'
    else:
        w = ''
    if s1 is not None and w in ('1', '2') and ((s1 > s2) != (w == '1') or s1 == s2):
        w = ''
    if dr and w in ('1', '2'):
        w = ''
    if meth == '不戦勝':
        return None
    head = re.sub(r'\s+', ' ', c['head'])
    src = head + ' ' + c['sec']
    d = re.search(r'(\d)\s*分\s*(?:(\d{2})\s*秒)?\s*(\d)\s*R', head) or re.search(r'(\d)\s*分\s*(?:(\d{2})\s*秒)?\s*(\d)\s*R', c['sec'])
    if d and not r and '判定' in meth and '延長' not in meth and '負傷' not in meth:
        r, tm = d[3], '%s:%s' % (d[1], d[2] or '00')
    if not head and ls and ls[0][0] not in MARK and len(ls[0]) < 25:
        head = z(ls[0])
    sec = re.sub(r'[≪≫《》<>]|[:：].*$|\d分.*$|インターバル.*$', '', c['sec']).strip()
    label = re.sub(r'\s*\d\s*分.*$', '', head).strip() or head
    sec = re.sub(r'の?(?:試合)?結果\s*$', '', sec).strip()
    k = re.search(r'[A-D]クラス$', sec)
    if k and label.startswith(k[0]):
        label = label[len(k[0]):].strip()
    if sec and sec not in label:
        label = (sec + ' ' + label).strip()
    junior = bool(re.search(r'ジュニア|キッズ|少年|中学|小学|アマチュア', src))
    return {'label': label, 'f1': ps[0], 'f2': ps[1], 'w': w, 'm': meth, 'r': r, 't': tm, 'junior': junior}


def get(u):
    for k in range(3):
        try:
            q = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36'})
            return urllib.request.urlopen(q, timeout=60).read().decode('utf-8', 'replace')
        except Exception as e:
            err = e
            if getattr(e, 'code', 0) == 404:
                return ''
            time.sleep(5)
    print('取れない', u, err)
    return ''


def posts(npages):
    out = {}
    for i in range(1, npages + 1):
        t = get(f'{BASE}?s=%E7%B5%90%E6%9E%9C&paged={i}')
        ms = re.findall(r'p=(\d+)" rel="bookmark">([^<]+)', t)
        if not ms:
            break
        for k, v in ms:
            out[int(k)] = H.unescape(v)
        time.sleep(1)
    return out


def wanted(title):
    return bool(WANT.search(title)) and not SKIP.search(title)


def load(d):
    E, B = {}, {}
    p = os.path.join(ROOT, 'data', d)
    if os.path.exists(p + '/events.tsv'):
        for r in csv.DictReader(open(p + '/events.tsv', encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE):
            E[r['sb_id']] = r
        for r in csv.DictReader(open(p + '/bouts.tsv', encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE):
            B.setdefault(r['sb_id'], []).append(r)
    return E, B


def save(new):
    for d, es in new.items():
        if not es:
            continue
        E, B = load(d)
        for sid, e in es.items():
            e['ev']['url'] = ' '.join(e['urls'])
            E[sid] = e['ev']
            B[sid] = e['bouts']
        p = os.path.join(ROOT, 'data', d)
        os.makedirs(p, exist_ok=True)
        with open(p + '/events.tsv', 'w', encoding='utf-8') as f:
            f.write('\t'.join(EV) + '\n')
            for s in sorted(E):
                f.write('\t'.join(E[s][c] for c in EV) + '\n')
        with open(p + '/bouts.tsv', 'w', encoding='utf-8') as f:
            f.write('\t'.join(BT) + '\n')
            for s in sorted(B):
                for r in sorted(B[s], key=lambda r: int(r['match_no'])):
                    f.write('\t'.join(re.sub(r'[\t\n]', ' ', r.get(c) or '') for c in BT) + '\n')


def main(argv):
    pages = []
    if '--dir' in argv:
        d = argv[argv.index('--dir') + 1]
        for l in open(os.path.join(d, 'index.txt')):
            r = l.split()
            k = re.search(r'[?&]p=(\d+)', r[3]) if len(r) > 3 else None
            if k and r[1] == '200':
                pages.append((int(k[1]), open(os.path.join(d, r[0] + '.html'), encoding='utf-8', errors='replace').read()))
    else:
        for k, v in sorted(posts(40 if '--all' in argv else 2).items()):
            if wanted(v):
                pages.append((k, get(f'{BASE}?p={k}')))
                time.sleep(1)
    new = {AMA: {}, PRO: {}}
    for k, t in sorted(pages):
        x = parse(t)
        if not x or not wanted(x['title']):
            continue
        if k == 566:                                        # BORDER-season7-The2nd は INNOVATION の公式（data/mh_innovation の ink68）で入っている
            continue
        if len(x['bouts']) < 3:
            print('試合が少ないので入れない', k, x['title'], len(x['bouts']), '/', x['blocks'])
            continue
        d = PRO if x['pro'] else AMA
        sid = x['date'].replace('-', '') + ('p' if x['pro'] else 'a')
        e = new[d].setdefault(sid, {'ev': {'sb_id': sid, 'date': x['date'], 'name': x['name'], 'venue': x['venue'], 'url': f'{BASE}?p={k}'}, 'bouts': [], 'urls': []})
        e['urls'].append(f'{BASE}?p={k}')
        used = {b['match_no'] for b in e['bouts']}
        n = 0
        tot = len(x['bouts'])
        for i, b in enumerate(x['bouts']):
            no = b['no'] if b['no'] is not None else (900 + tot - i if x['pro'] else 900 + i)
            while str(no) in used:
                no += 500
            used.add(str(no))
            n += 1
            rule = 'キック' if x['pro'] and not b['junior'] else 'アマチュア（立ち技）'
            e['bouts'].append(dict(zip(BT, [sid, str(no), b['label'], '', b['f1'][0], b['f1'][1], b['f2'][0], b['f2'][1], b['w'], b['m'], b['r'], b['t'], '', rule])))
        print(k, x['date'], x['name'], x['venue'], '試合', n, '/', x['blocks'], '' if n == x['blocks'] else '★')
    save(new)


if __name__ == '__main__':
    main(sys.argv[1:])
