"""空道（北斗旗・大道塾）の大会の入賞者（1〜3位）と、ワンマッチ交流戦などの勝敗の分かる試合を、全日本空道連盟の公式の「大会結果」から自動で取り込む（作業E 19回目）。

読む所：https://ku-do.or.jp/tournament-results/ の一覧（1ページ20大会。1981年〜。2026年12月16日に全690大会を読んだ）と、大会ごとのページ。
書く所：data/kudo/podium.tsv（data/podium.tsv と同じ形）、data/kudo/events.tsv（読んだ大会）、data/kudo/seen.tsv（入賞者も試合も無かったページの住所）、data/mh_kudo/（試合）。団体は daidojuku。
ページの形：「優勝」「準優勝」「第3位」「1位／」などの順位と、「名前（支部）」が同じ行か次の行。新しいページは 名前・空道協会の地名・道場 が1行ずつ。
  区分は、順位でも名前でもない行のいちばん近いもの。「-230」「軽量級」のように男女・年齢の分からない区分には、その上の見出し（女子の部・シニアなど）を付ける。
  支部だけの書き方（「長岡」）は「大道塾長岡支部」にする（同じ公式サイトに「大道塾長岡支部」という書き方があるものだけ。無いものは「大道塾早稲田」のように大道塾だけを付ける）。
入れないもの：4位から下・敢闘賞・団体戦・優秀道場賞・「勝利者」だけで相手の分からない試合・エキシビション。THE WARS は前から全試合があるので読まない。

使い方: python3 fetchers/kudo.py          一覧の新しい2ページから、まだ読んでいない大会だけ
        python3 fetchers/kudo.py 一覧.json   {住所: 保存したファイル} から全部
"""
import datetime
import html
import json
import os
import re
import sys
import unicodedata
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shinkarate as K

OUT = os.path.join(K.ROOT, 'data', 'kudo')
MH = os.path.join(K.ROOT, 'data', 'mh_kudo')
TOP = 'https://ku-do.or.jp/tournament-results/'
PKEY = 'daidojuku'
# 前から手で入れてある大会（BOUTREVIEW の全試合）。入賞者も同じ大会に付くように名前をそろえる
SAME = {'2001-11-17': '2001北斗旗オープントーナメント 第1回世界空道選手権大会', '2002-11-17': '2002オープントーナメント 北斗旗全日本空道無差別選手権大会',
        '2003-05-11': '2003オープントーナメント 北斗旗全日本空道体力別選手権大会', '2004-11-27': '2004北斗旗オープントーナメント 全日本空道無差別選手権大会'}
PREF = '北海道 青森 岩手 宮城 秋田 山形 福島 茨城 栃木 群馬 埼玉 千葉 東京 神奈川 新潟 富山 石川 福井 山梨 長野 岐阜 静岡 愛知 三重 滋賀 京都 大阪 兵庫 奈良 和歌山 鳥取 島根 岡山 広島 山口 徳島 香川 愛媛 高知 福岡 佐賀 長崎 熊本 大分 宮崎 鹿児島 沖縄'.split()
RK = re.compile(r'^[【\[]?\s*(優\s*勝|準\s*優\s*勝|第?\s*([1-9]|[一二三四五六七八])\s*位)(?:\s*\(?同率\)?)?\s*[】\]]?\s*[/:・]?\s*(.*)$')
KJ = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8}
STOP = re.compile(r'^[【◆《●■]*\s*(敢\s*闘\s*賞|技能賞|最優秀|優秀|特別賞|MVP|MIP|各賞|.{0,8}支部賞|ベストファイ|.*道場賞|大会レポート|予選動画|.{0,12}団体戦|.*勝利者賞|選手宣誓|審判|.{1,10}賞$)')
FEW = re.compile(r'^(大会特設サイト|観客動員数|.{0,4}\d+名参加|全日本予選の部 優勝|大会結果|主\s*催|主\s*管|主観|後\s*援|協\s*賛|協\s*力|\(氏名|画像提供|※|試合結果|【試合結果】.*|.*入賞者.*クリック.*|.{0,30}入賞者$|予選参考$|参考試合$)')


def lines(t):
    m = re.search(r'(?s)<(?:main|article)\b.*?</(?:main|article)>', t)
    t = m[0] if m else t
    t = re.sub(r'(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->', '', t)
    t = re.sub(r'(?i)<br[^>]*>|</p>|</div>|</tr>|</li>|</h\d>|</dd>|</dt>|</td>|</th>', '\n', t)
    t = html.unescape(re.sub(r'<[^>]+>', '', t))
    L = [re.sub(r'\s+', ' ', K.nfkc(x).replace('／', '/')).strip() for x in t.split('\n')]
    L = [y.strip() for x in L for y in re.sub(r'(?<=\))\s*(?=(?:優\s*勝|準\s*優\s*勝|第?\s*[1-8三]\s*位)[\s/:]?)', '\n', re.sub(r'(勝|位)\s*/\s*\d(?:st|nd|rd|th)(?!\w)', r'\1 ', x)).split('\n') if y.strip()]
    M = []
    for x in L:
        x = re.sub(r'\)\s*(?:\d+級|[初二三四五]段|無級|MVP|\.\.\.相手なし.*)$', ')', x)
        x = re.sub(r'(?<=\))\s*x(?=\s)', ' ×', x).replace('((', '(').replace('))', ')')
        m = re.match(r'^(\S.{0,40}?)\s+((?:優\s*勝|準\s*優\s*勝|[1-3]\s*位|勝利者|勝者)\s*[: ].*)$', x)   # 「U11男子 優勝:名前(支部)」
        if m and len(x) < 80 and '(' in m[2] and '(' not in m[1] and not RK.match(x) and re.search(r'U-?\d|級|部|男|女|以下|超|\d|クラス|シニア|混合', m[1]):
            M += [m[1], m[2]]
            continue
        m = re.match(r'^(【?(?:第\s*)?[3三]\s*位】?\s*[:/]?)\s*([^()]+\([^()]*\))\s*[、,]?\s*([^()]+\([^()]*\))$', x)   # 3位の2人が1行
        if m:
            M += [m[1] + ' ' + m[2], m[1] + ' ' + m[3]]
            continue
        M.append(x)
    L = M
    if '大会結果' in L[1:]:
        L = L[:len(L) - 1 - L[::-1].index('大会結果')]   # 後ろの「大会の種類」の一覧と、前後の大会のリンクを外す
    return L


def dojo(g, known):
    g = re.sub(r'\s+', '', g).strip()
    g = re.sub(r'[,、].*$', '', g)
    g = re.sub(r'^(日本|[初二三]段|\d級)・|・日本$', '', g)
    g = re.sub(r'^(大道塾)?(?:北海道|東京都|大阪府|京都府|(?:' + '|'.join(x for x in PREF if x not in ('北海道', '東京', '大阪', '京都')) + r')県)(?=.)', r'\1', g)
    if re.fullmatch(r'(大道塾)?総本部(道場)?', g):
        return '大道塾総本部'
    if g in known or g.startswith('大道塾'):
        return g
    if not g or re.fullmatch(r'[ァ-ヶー]{2,}(連邦)?|[A-Z]{2,3}', g) or re.search(r'^\d|級$|段$|歳$|[区市]$|学校|年生|^(日本|アメリカ|ブラジル|イタリア|韓国)$|/', g):
        return ''
    if re.search(r'道場|塾|館|会|ジム|クラブ|GYM|高校|チーム|[A-Za-z]{3}|流|無所属|フリー|拳|キック', g):
        return g
    s = re.sub(r'(支部|教室)$', '', g)
    for x in (f'大道塾{g}', f'大道塾{s}支部', f'大道塾{s}本部', f'大道塾{s}'):
        if x in known:
            return x
    return f'大道塾{g}'


def person(x):
    """「名前(支部)」→（名前, ローマ字, 所属の元の字）。名前でなければ None"""
    x = re.sub(r'\s*※.*$', '', x).strip(' ・:/')
    m = re.match(r'^([^()]{2,16}?)\((?:小|中|高|大)\d\)\s*([^()\d]{1,10})$', x) or re.match(r'^([^()/]{2,16}?)\s*/\s*([^()/\d]{1,12})$', x)
    m = m or re.match(r'^([^()\s]{2,10})\s+([^()\s\d]{1,4}?)(?:\d+級|無級|初段)$', x)
    if m:   # 「西野綾人 帯広10級」「菊池逸斗(高1)仙南」「恒川 賢人/大田」
        x = f'{m[1]}({m[2]})'
    m = re.match(r'^([^()]{2,40}?)\s*((?:\([^()]*\)\s*)*)$', x)
    if not m:
        m = re.match(r'^([^()]{2,24}?)\s*\(([^()]*)$', x)
        if not m:
            return None
        n, ps = m[1], [m[2]]
    else:
        n, ps = m[1].strip(), re.findall(r'\(([^()]*)\)', m[2])
    en = ''
    if len(ps) >= 2:   # 国際大会：名前（ローマ字）（国）／ローマ字（カタカナ）（国）
        if re.search(r'[A-Za-z]', n) and not re.search(r'[A-Za-z]', ps[0]):
            n, en = ps[0], n
        elif re.search(r'[A-Za-z]', ps[0]):
            en = ps[0]
        ps = []
    n = re.sub(r'\s+', ' ', n.replace('\u200b', '').lstrip('*＊')).strip()
    z = re.match(r'^([A-Za-z .-]+)\[([^\]]+)\]$', n)
    if z:
        n, en = z[2], z[1].strip()
    z = re.match(r"^([A-Za-z][A-Za-z .'-]+?)\s+([^A-Za-z]{2,})$", n)   # 「Roberto Medina ロベルト・メディナ」
    if z:
        n, en = z[2], z[1]
    if re.search('先鋒|次鋒|中堅|大将', x) or n in ('塩釜', '帯広', '新潟', '泉訓', '大友', '阿部', '稲井', '佐藤', '神田'):   # 団体戦・名字だけ
        return None
    if re.search(r'[!?\d:/「」【】《》]|該当|なし$|級$|の部|^優勝|チーム$|支部$|大道塾', n) or len(n) < 2:
        return None
    return n, en, (ps[0] if ps else '')


INC = re.compile(r'^(?:体力指数)?\s*[-+~]?\s*\d{3}\s*(?:[-+~]?\s*\d{0,3}\s*)(?:以下|以上|超|未満|クラス)*\s*(?:クラス|級|の部)?$|^(?:超?軽|軽中|中|軽重|重|超重)量(?:級)?(?:の部)?\s*[A-Z]?(?:グループ|ブロック)?$|^無差別(?:級)?(?:の部)?$|^[-+]?\s*\d{2}(?:\.\d)?kg\s*(?:以下|以上|超|未満|クラス|級)*$')


def parse(t, known=frozenset()):
    L = lines(t)
    if '大会結果' == L[0]:
        L = L[1:]
    name, d, ven = L[0], '', ''
    for x in L[1:6]:
        m = re.match(r'^日時\s*:?\s*(\d{4})年(\d{1,2})月(\d{1,2})日', x)
        if m:
            d = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
        m = re.match(r'^会場\s*:?\s*(.+)$', x)
        if m:
            ven = m[1]
    body = L[1:]
    while body and re.match(r'^(日時|会場)', body[0]):
        body = body[1:]
    pod, bouts = [], []
    sec = cls = prev = ''
    i, off, lab = 0, False, ''
    while i < len(body):
        x = body[i]
        i += 1
        if re.match(r'^大会レポート', x) and i > 3:
            if any(RK.match(y) for y in body[i:]) and len(pod) == 0:
                continue
            break
        # 試合：「名前(所属…)○ 決まり手 × 名前(所属…)」「○名前(所属)― ●名前(所属)」
        mk = re.findall(r'[○〇◯×✕●△]', x)
        ps = re.findall(r'\([^()]*\)', x)
        if len(mk) == 2 and len(ps) >= 2 and len(x) < 160:
            b = bout(x, lab or cls, known)
            if b:
                bouts.append(b)
                continue
        m = re.match(r'^[《〈【]?\s*第?\s*(\d+)\s*試合\s*[》〉】]?\s*[::]?\s*(.*?)\s*[》〉】]?$', x)
        if m:
            lab = m[2]
            prev = ''
            continue
        m = RK.match(x)
        if m and not re.match(r'^(優勝者|準優勝者|優勝候補|優勝決定)', x) and len(x) < 90:
            r = 1 if re.match(r'優', m[1]) else 2 if re.match(r'準', m[1]) else int(KJ.get(m[2], m[2]))
            rest = m[3].strip()
            p = None
            g = ''
            if rest:
                p = person(rest)
            elif i < len(body) and not RK.match(body[i]):
                p = person(body[i])
                if p:
                    i += 1
                    DJ = r'(支部|道場|塾|館|本部|同好会|ジム|GYM|クラブ)$|^大道塾'
                    nx = [y if len(y) < 30 and not RK.match(y) and not STOP.match(y) else '' for y in (body[i:i + 2] + ['', ''])[:2]]
                    if not p[2] and nx[0] and re.search(DJ, nx[0]) and not re.search(DJ, nx[1]):   # 名前・道場
                        g, i = nx[0], i + 1
                    elif not p[2] and nx[0] and re.search(DJ, nx[1]) and not re.search(r'級|の部|以下|以上|超|U-?\d', nx[0]):   # 名前・空道協会の地名・道場
                        g, i = nx[1], i + 2
                    elif not p[2] and nx[0] and (re.match('|'.join(PREF), nx[0]) or re.search(r'[市区町村郡]$', nx[0])) and len(nx[0]) < 20:
                        i += 1
            if p and r <= 3 and not off and cls and '団体' not in cls:
                pod.append((cls, r, p[0], p[1], dojo(g or p[2], known)))
            elif rest and not p and r <= 3 and not off:
                print('読めない入賞', d, name[:20], cls, x[:60])
            prev = ''
            continue
        if STOP.match(x):
            off = True
            prev = ''
            continue
        if re.search(r'ワンマッチ 勝利者', x) and i < len(body) and re.match(r'^【?優\s*勝', body[i]):
            cls, prev = '無差別' if '無差別' in name else '', ''
            continue
        if FEW.match(x) or len(x) > 60 or re.match(r'^(http|・|→|＊|\*)', x) or x.endswith('。'):
            continue
        q = person(x)
        if q and q[2] and not re.search(r'級|部|U-?\d|クラス|\d|男子|女子|ルール|以下|以上', re.sub('支部|本部', '', x)):
            prev = ''   # 敢闘賞・勝利者の名前の行
            continue
        if re.match(r'^【?\s*勝\s*[利者]', x) or re.search('先鋒|次鋒|大将', x):
            prev = ''
            if i < len(body) and re.match(r'^【?優\s*勝', body[i]):   # 見出しが無いまま次の区分の優勝が来るとき（2019年9月15日の無差別の男子）
                cls = '無差別' if '無差別' in name else ''
            continue
        c = re.sub(r'^[◆■●◇〇○☆★・\s]+', '', x).strip('【】《》〈〉<>[] ')
        c = re.split(r'/(?=Male|Female|Men|Women)', c)[0].strip()
        c = re.sub(r'\s*\(\s*\d+\s*名.*?\)', '', c).strip(' :')
        c = re.sub(r'^(選手:?|出場者)\s*\d+名\s*|\s*※.*$', '', c)
        if not c or re.search(r'[市区]\(|優勝 ', c):
            continue
        if re.match(r'^\d+名\s*\d+(階級|ブロック)$', c):   # 昔の大会の「52名4ブロック」（無差別）・「86名4階級」
            c = '無差別' if 'ブロック' in c else ''
            if not c:
                continue
        c = re.sub(r'^(?:\d{4})?\s*北斗旗.{0,30}予選$', '北斗旗予選', c)
        if not c or re.match(r'^\(?[^()]*\)?$', c) and len(c) < 2:
            continue
        off = False
        if prev and prev != c:
            sec = prev if len(prev) <= 24 else ''
        prev = c
        if INC.match(c) and sec and not INC.match(sec) and c != sec:
            cls = f'{sec} {c}'
        else:
            cls = c
        lab = ''
    for j, (c, r, n, en, g) in enumerate(pod):   # 「岩崎大河 新潟」（（ ）の無い支部名）
        z = re.match(r'^(\S{3,6}) (\S{2,4})$', n)
        if not g and z and f'大道塾{z[2]}支部' in known:
            pod[j] = (c, r, z[1], en, f'大道塾{z[2]}支部')
    out, done = [], set()
    for c, r, n, en, g in pod:
        if re.search(r'最優秀|成績優秀|挌技会|腕十字|年長|^\(|\d級\(|^(塩釜|帯広|三沢|木町)$', c):   # 区分ではない行
            continue
        c = re.sub(r'\s*勝利者.*$', '', c)
        if (c, n) in done:
            continue
        done.add((c, n))
        out.append((c, r, n, en, g))
    return d, name, ven, out, bouts


def bout(x, lab, known):
    x = re.sub(r'^[・◎\s]+', '', x)
    m = re.match(r'^([○〇◯×✕●△])?\s*([^()○〇◯×✕●△]{2,20}?)\s*\(([^()]*)\)\s*(.*?)\s*([^()○〇◯×✕●△\s][^()○〇◯×✕●△]{1,20}?)\s*\(([^()]*)\)\s*([○〇◯×✕●△])?\s*$', x)
    if not m:
        return None
    mid, n2 = m[4], m[5]
    mm = re.findall(r'[○〇◯×✕●△]', mid)
    mk = [k for k in [m[1]] + mm + [m[7]] if k]
    if len(mk) != 2 or 'エキシビ' in lab or 'エキジビ' in lab:
        return None
    v = [{'○': 1, '〇': 1, '◯': 1, '△': 0}.get(k, -1) for k in mk]
    if sorted(v) not in ([-1, 1], [0, 0]):
        return None
    meth = re.sub(r'[○〇◯×✕●△\-ー―—─~〜]{1,}(?!\d)|^[\-―—─\s]+', ' ', mid).strip()
    z = re.match(r'^(.*?(?:勝ち|一本|判定\s*\d\s*-\s*\d|判定|固め|絞め|蹴り|KO|なし|\d-\d))\s+(\S.*)$', n2)   # 決まり手と名前の間に印が無い行
    if z:
        meth, n2 = (meth + ' ' + z[1]).strip(), z[2]
    f = []
    for n, g in ((m[2], m[3]), (n2, m[6])):
        n = re.sub(r'\s+', ' ', n).strip()
        if len(n) < 2 or re.search(r'\d|勝ち|判定|本戦|延長', n):
            return None
        f.append((n, dojo(re.split('[,、/]', g)[0], known)))
    meth = re.sub(r'\s+', '', meth).strip('○〇×')
    meth = re.sub(r'^\((.*)\)$', r'\1', meth).replace('本線', '本戦')
    meth = re.sub(r'^本戦(?=効果|有効|技有)', '', meth)
    meth = re.sub(r'^延長(?=\d-\d$)', '延長判定', meth)
    meth = re.sub(r'^(本戦|延長)?効果優勢勝ち$', lambda k: (k[1] if k[1] == '延長' else '') + '優勢勝ち（効果）', meth)
    meth = re.sub(r'^(本戦|延長)?(有効|技有り?)優勢勝ち$', lambda k: (k[1] if k[1] == '延長' else '') + f'優勢勝ち（{k[2]}）', meth)
    meth = re.sub(r'^本戦(?=判定)', '', meth)
    k = re.match(r'^(判定|本戦|延長判定|延長)?(\d)-(\d)$', meth)
    if k:
        a, b = sorted((int(k[2]), int(k[3])), reverse=True)
        meth = ('延長' if '延長' in (k[1] or '') else '') + f'判定{a}-{b}'
    k = re.match(r'^(延長)?判定(\d)-(\d)$', meth)
    if k:
        a, b = sorted((int(k[2]), int(k[3])), reverse=True)
        meth = f'{k[1] or ""}判定{a}-{b}'
    rd = ''
    k = re.match(r'^(\d)R(?=\D)', meth)
    if k:
        rd, meth = k[1], meth[2:]
    meth = re.sub(r'^(延長)?(効果|有効|技有り?)\d?優勢勝ち$', lambda k: (k[1] or '') + f'優勢勝ち（{k[2]}）', meth)
    lab = re.sub(r'^.*試合\s*》|^[、《》()\s:]+|[》]$', '', lab)
    if lab.count(')') > lab.count('('):
        lab = lab.rstrip(')')
    if re.search('[○●△×]', lab):
        lab = ''
    return lab[:40], f[0], f[1], {1: '1', -1: '2', 0: 'draw'}[v[0]], meth, rd


def main():
    evs, pod = K.read(os.path.join(OUT, 'events.tsv'), K.EVH), K.read(os.path.join(OUT, 'podium.tsv'), K.POH)
    seen = K.read(os.path.join(OUT, 'seen.tsv'), ['url'])
    mev, mbt = K.read(os.path.join(MH, 'events.tsv'), K.EVH), K.read(os.path.join(MH, 'bouts.tsv'), K.BTH)
    nz = lambda u: urllib.parse.unquote(u).rstrip('/').replace('org//', 'org/').replace('jp//', 'jp/')
    have = {nz(e['url']) for e in evs} | {nz(e['url']) for e in seen}
    if len(sys.argv) > 1:
        src = [('https://ku-do.or.jp' + urllib.parse.quote(u) + '/', open(f, encoding='utf-8', errors='replace').read()) for u, f in json.load(open(sys.argv[1], encoding='utf-8')).items()]
    else:
        us = []
        for p in (TOP, TOP + 'page/2/'):
            for m in re.finditer(r'href="(https?://ku-do\.or\.jp/+tournament-results/(?!page/|feed/|\?)[^"#?]+)"', K.get(p)):
                if m[1] not in us:
                    us.append(m[1])
        print('一覧', len(us))
        if not us:
            raise SystemExit('大会の一覧が読めない')
        src = [(u, K.get(u)) for u in us if nz(u) not in have]
    known = set()
    for u, t in src:
        for x in lines(t):
            x = re.sub(r'\s+', '', x)
            if re.match(r'^大道塾[^\d()]{1,12}(支部|本部|道場|同好会)$', x):
                known.add(x)
        for x in re.findall(r'(?<![\w])(?:大道塾)?([一-龥ァ-ヶー]{2,6}支部)(?![\w])', '\n'.join(lines(t))):
            known.add('大道塾' + x)
    known |= {r['team'] for r in pod if r['team'].startswith('大道塾') and re.search('(支部|本部|道場|同好会)$', r['team'])}
    n = 0
    for u, t in src:
        if nz(u) in have or re.search(r'the-wars', u, re.I):
            continue
        d, name, ven, ps, bs = parse(t, known)
        if not d or not (ps or bs):
            print('入れない', d, name)
            if len(sys.argv) < 2 and (not d or (datetime.date.today() - datetime.date.fromisoformat(d)).days < 60):
                continue   # 結果がまだ載っていないかもしれないので、次の週にまた読む
            seen.append({'url': u})
            continue
        n += 1
        name = SAME.get(d, name)
        sid = 'kd' + d.replace('-', '') + '%02d' % (1 + sum(e['date'] == d for e in evs))
        evs.append({'sb_id': sid, 'date': d, 'name': name, 'venue': ven, 'url': u})
        for c, r, nm, en, g in ps:
            pod.append({'promotion': PKEY, 'date': d, 'event_name_ja': name, 'division': c, 'place': r, 'name_ja': nm, 'name_en': en, 'team': g, 'source_url': u, 'venue': ven})
        if bs:
            mev.append({'sb_id': sid, 'date': d, 'name': name, 'venue': ven, 'url': u})
            for k, (c, a, b, w, m, rd) in enumerate(bs, 1):
                mbt.append({'sb_id': sid, 'match_no': k, 'label': c, 'fighter1': a[0], 'gym1': a[1], 'fighter2': b[0], 'gym2': b[1], 'winner': w, 'method': m, 'round': rd, 'rule': '空道・その他'})
        print('入れた', d, name, '入賞', len(ps), '試合', len(bs))
    if n or len(seen):
        evs.sort(key=lambda e: e['date'])
        pod.sort(key=lambda r: r['date'])
        K.write(os.path.join(OUT, 'events.tsv'), K.EVH, evs)
        K.write(os.path.join(OUT, 'podium.tsv'), K.POH, pod)
        K.write(os.path.join(OUT, 'seen.tsv'), ['url'], seen)
        K.write(os.path.join(MH, 'events.tsv'), K.EVH, mev)
        K.write(os.path.join(MH, 'bouts.tsv'), K.BTH, mbt)
    print('足した大会', n)


if __name__ == '__main__':
    main()
