#!/usr/bin/env python3
"""全日本柔術連盟（JJFJ）の閉じた公式サイト jjfj.org の公式結果の記事（article/番号。web.archive.org の保存）を読む（2026-12-17 作業3）。
記事は「区分の行」のあとに「1. 名前 (所属)」か「1／名前／所属」が並ぶ。1つの大会が帯ごと・キッズなど何本かの記事に分かれている。
使い方：parse(HTML のバイト列) → (更新日, 題名, [(元の区分, サイトの書き方の区分, 順位, 名前, 所属)…], 読めなかった行)
"""
import html, re, unicodedata

nk = lambda s: re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', s or '')).strip()
BELT = [('PRETA|PRETO|BLACK', '黒'), ('MARROM|MARRON|BROWN', '茶'), ('ROXA|PURPLE', '紫'), ('AZUL|BLUE', '青'), ('VERDE|GREEN', '緑'), ('LARANJA|ORANGE', '橙'),
        ('AMARELA|YELLOW', '黄'), ('CINZA|GR[AE]Y', '灰'), ('BRANCA|WHITE', '白')]
WT = [(r'ABS\w*|OPEN(?:\s*CLASS)?', 'アブソルート'), (r'SUPER[\s_-]*PESADO', 'スーパーペサード'), (r'MEIO[\s_-]*PESADO', 'メイオペサード'), (r'PESAD[IÍ]S+IMO', 'ペサディシモ'),
      (r'PESADO', 'ペサード'), (r'M[EÉ]DIO', 'メジオ'), (r'LEVE', 'レーヴィ'), (r'PENA', 'ペナ'), (r'PLUMA', 'プルーマ'), (r'GALO', 'ガロ')]
# 所属の（ ）が落ちている行（ジャパン・オープン2010 の青帯）の所属
BARE = r'(?:Nova uniao japan|Rb academy|Axis(?: kamakura - tc| fukuoka| yokohama)?|Ko shooto gym|Grabaka jiu-jitsu club|Pogona club gym|Uprising jiu-jitsu|Foreign athletes|Soujiukai sendai|Gracie barra yamanashi)'
ROM = {'I': '1', 'II': '2', 'III': '3', 'IV': '4', 'V': '5'}


def text(b):
    t = b.decode('utf-8', 'replace')
    t = re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>|<!--.*?-->', '', t)
    t = re.sub(r'(?i)</span>\s*<span[^>]*font-size: 9(?:\.\d+)?pt[^>]*>', ' (', t)   # 2015年の全日本：名前（10pt）と所属（9pt）が字の大きさだけで分かれている
    t = re.sub(r'(?i)<br\s*/?>|</(p|div|li|tr|h\d|dt|dd|t[dh])>', '\n', t)
    t = html.unescape(re.sub(r'<[^>]+>', '', t))
    return [x for x in (nk(l) for l in t.split('\n')) if x]


def head(raw):
    """「WHITE / ADULT :」のような、階級の無い見出し（あとの「GALO」「PENA」の行にかかる）"""
    s = nk(raw).upper().rstrip(': ')
    return len(s) < 45 and bool(re.fullmatch(r'(?:WHITE|BLUE|PURPLE|BROWN|BLACK|YELLOW|ORANGE|GREEN|GR[AE]Y|ADULTO?|MASTER|SENIOR|S[EÊ]NIOR|FEMALE|MALE|FEMININO|MASCULINO|KIDS|JUVENI?LE?|INFANTO-JUVENIL|INFANTIL|PRE-MIRIM|MIRIM|BELTS?|[1-5]|I{1,3}|[/&+,\s-])+', s))


WONLY = re.compile(r'(GALO|PLUMA|PENA|LEVE|M[EÉ]DIO|MEIO[\s-]*PESADO|PESADO|SUPER[\s-]*PESADO|PESAD[IÍ]SSIMO|ABSOLUT[OE]|[-+~]?\s*\d{2,3}(\.\d)?\s*KG)', re.I)


def division(raw):
    """英語・ポルトガル語の区分を、サイトの書き方（女子アダルト青帯 ペナ）にする。読めなければ None"""
    y = re.match(r'KIDS ([\d, ]+) *YRS OLD ?/? ?([-+]\d+) ?KG', nk(raw).upper())   # ウェスト・ジャパン2010 のキッズは年齢と体重だけ
    if y:
        return 'キッズ' + re.sub(r'\s*,\s*', '-', y[1].strip()) + '歳 ' + y[2] + 'kg'
    s = ' ' + re.sub(r'[_/|,]+', ' ', nk(raw).upper()).replace('–', '-').replace('—', '-') + ' '
    s = re.sub(r'(?<![A-Z])PR[EÉ][\s-]*MIRIM', 'PREMIRIM', s)
    s = re.sub(r'INFANTO[\s-]*JUVENIL|INFANTIL[\s-]*JUVENIL', 'INFANTOJUVENIL', s)
    s = s.replace('SINIOR', 'SENIOR').replace('PURPE ', 'PURPLE ').replace('ABOSLUTO', 'ABSOLUTO').replace('ASULTO', 'ADULTO').replace('PEDADO', 'PESADO').replace('GALOABS', 'GALO ABS').replace('PUPER-PESASDO', 'SUPER-PESADO')
    s = re.sub(r'\b(KIDS|BOYS?)\b', ' MALE ', s)
    fem = bool(re.search(r'\bFEM\w*|\bWOMEN|\bGIRLS?', s))
    male = bool(re.search(r'\b(?<!FE)(MALE|MASC\w*|MEN)\b', s))
    belts = [j for p, j in reversed(BELT) if re.search(r'(?<![A-Z])(%s)(?![A-Z])' % p, s)]
    ages = []
    for m in re.finditer(r'(?<![A-Z])(ADULT\w*|MASTERS?|SENIORS?|S[EÊ]NIOR|INFANTOJUVENIL|JUVEN\w*|JUVENILE|INFANTIL|PREMIRIM|MIRIM)[\s-]*(III|II|IV|I|V|[1-7])?(?![A-Z0-9])', s):
        a, n = m[1], ROM.get(m[2], m[2] or '')
        j = 'アダルト' if a[0] == 'A' else 'マスター' if a.startswith('MAS') else 'シニア' if a[0] == 'S' else 'インファントジュベニウ' if a == 'INFANTOJUVENIL' else \
            'ジュブナイル' if a[0] == 'J' else 'インファンティウ' if a == 'INFANTIL' else 'プレミリン' if a == 'PREMIRIM' else 'ミリン'
        ages.append(j + n)
    w = ''
    k = re.search(r'([-+~]|UNDER |OVER )?\s*(\d{2,3}(?:\.\d)?)\s*KG', s)
    if k:
        w = ('アブソ' if re.search(r'ABSOLUT', s) else '') + {'+': '+', 'OVER ': '+'}.get(k[1], '-') + k[2] + 'kg'
    else:
        w = next((j for p, j in WT if re.search(r'(?<![A-Z])(?:%s)(?![A-Z])' % p, s)), '')
        if not w and re.search(r'\b(LIGHT|HEAVY)$', s.strip()):   # 「FEMALE MIRIM 1 LIGHT」＝軽い組のオープンクラス（ほかの年は LIGHT ABSOLUTO・LIGHT OPEN）
            w = 'アブソルート'
        if not w and not (belts and ages and nk(raw).upper().startswith('KIDS-')):
            return None
    if w == 'アブソルート':
        if re.search(r'\bLIGHT\b|ABSOLUTO[\s-]+LEVE', s): w = 'オープンクラス ライト'
        if re.search(r'\bHEAVY\b|ABSOLUTO[\s-]+PESADO', s): w = 'オープンクラス ヘビー'
    if not belts and not ages:
        return None
    sx = '男女混合 ' if fem and re.search(r'\bMALE *(?:[&+]|AND|FEM)|FEMALE *[&+] *MALE', s) else '女子' if fem else ''
    b = '・'.join(belts) + '帯' if belts else ''
    return sx + '・'.join(dict.fromkeys(ages)) + b + (' ' + w if w else '')


def ja_division(l):
    """「アダルト白帯プルーマ級（4名）」の形の日本語の区分"""
    l = re.sub(r'\(\d+名\)\s*$', '', nk(l)).strip()
    if re.search(r'(アダルト|マスター|シニア|ジュ[ベブ]|インファンティウ|ミリン).*(帯|級)|^(インファンティウ|ミリン|プレミリン)', l) and len(l) < 40 and not re.search(r'[。、,]', l):
        return re.sub(r'帯\s*', '帯 ', l).strip()


def parse(b, teams=()):
    """teams：ほかの記事に出てくる所属（英大文字）。名前と所属の間に区切りの無い行を、これで分ける"""
    L = text(b)
    up = next((i for i, l in enumerate(L) if re.match('更新日|Updated at|Atualizado em', l)), None)
    if up is None:
        return '', '', [], []
    m = re.search(r'(\d{4})年(\d\d?)月(\d\d?)日', L[up])
    date = '%s-%02d-%02d' % (m[1], int(m[2]), int(m[3])) if m else ''
    if not date:   # 英語・ポルトガル語の画面の保存（更新日は使わないので年だけ）
        m = re.search(r'20\d\d', L[up]); date = m[0] if m else ''
    end = next((i for i in range(up, len(L)) if re.match(r'(ビデオ|動画)[ーァ-ン]*覧|(VIDEO|PHOTO|FOTO|GALERIA)S? ?(LIST|GALL?ER|DE )|Copyright|フォトギャラリ', L[i])), len(L))
    B, title, out, bad = L[up + 1:end], L[up + 1] if up + 1 < len(L) else '', [], []
    div, sex, sbelt, i = None, '', '', 1
    kids = '子供の部の結果一覧' in title
    unnum = title.startswith('ウェスト・ジャパン2010結果一覧')   # 順位の番号が半分ほど落ちている記事（番号のある区分と同じく、上から1位・2位・3位・3位の順）
    raw, ctx = '', ''
    while i < len(B):
        l = B[i]
        if re.fullmatch(r'(MASCULINO|MALE|MEN|男子)', l, re.I): sex, i = '', i + 1; continue
        if re.fullmatch(r'(FEMININO|FEMALE|WOMEN|女子)', l, re.I): sex, sbelt, i = '女子', None, i + 1; continue
        m = re.match(r'^([1-4])\s*(?:[.．、)]|位|ST|ND|RD|TH|(?=[A-Z]{3})|$)\s*(.*)$', l, re.I)
        if m and not re.match(r'^\d+\s*\.?\s*\d', l):
            if div is None:
                i += 1; bad.append(l) if m[2] else None; continue
            rest, j = m[2].strip(), i + 1
            if not rest and j < len(B) and B[j] in ('.', '．'): j += 1
            if not rest and j < len(B):
                if re.fullmatch(r'[1-4]\.?', B[j]) or re.fullmatch(r'TEAM', B[j], re.I) or B[j].count('/') > 1 and division(B[j]) or division(B[j]) and re.search(r'_|MALE', B[j].upper()):   # 名前が空
                    i = j; continue
                rest = B[j]; j += 1
            p = re.match(r'^(.*?)\s*\((.*?)(?:\)[a-z]*)?$', rest)
            q = None if p else re.match(r'^(.*?) (' + BARE + r')$', rest)
            if p or q:
                nm, tm = (p or q)[1], (p or q)[2].strip(' )')
            else:
                nm, tm = rest, ''
                if j < len(B) and not re.match(r'^[1-4]\s*(\.|$)', B[j]) and not ((division(B[j]) or ja_division(B[j])) and re.search(r'_|MALE|帯|ABSOLUT|LIGHT|HEAVY', B[j].upper())):
                    x = B[j]
                    tm = x.strip('() '); j += 1
            if not tm:
                w = nm.split()
                for a in range(2 if len(w) > 2 else 1, len(w)):
                    if ' '.join(w[a:]).upper().strip(' .') in teams:
                        nm, tm = ' '.join(w[:a]), ' '.join(w[a:]); break
            if nm and not re.search(r'JIU-JITSU|\bBJJ\b|\bTEAM\b|ACADEMY', nm, re.I): out.append((raw, div, m[1], nm.strip(' .'), tm.strip()))
            i = j; continue
        if re.match(r'(FEMALE|WOMEN|FEMININO)\s+RESULTS?\s*:?$', l, re.I):
            sex, sbelt, ctx, div, i = '女子', '全部', '', None, i + 1; continue
        if ctx and WONLY.fullmatch(l):
            d = division(ctx + ' / ' + l) or ''; raw, div = ctx + ' / ' + l, ('' if d.startswith(('女子', '男女')) else sex) + d; i += 1; continue
        y = kids and re.match(r'^(ABSOLUTO|-\d+ ?KG)\s*(GIRLS)?\s*(\d[\d,. TO]*)?\s*(?:YEA\w*\s*T?OLD)?$', l.upper())   # 2009年の全日本の子供の部は「-40KG 9,10 YEARS OLD」
        if y:
            a = re.findall(r'\d+', y[3] or '')
            raw, div = l, ('女子' if y[2] else '') + 'キッズ' + ('-'.join([a[0], a[-1]] if len(a) > 1 else a) + '歳' if a else '') + ' ' + ('アブソルート' if y[1] == 'ABSOLUTO' else y[1].replace(' ', '').lower())
            i += 1; continue
        d = division(l) if re.search(r'[A-Z]{3}', l.upper()) else None
        d = d or ja_division(l)
        if d:
            bl = (re.search(r'[^\sぁ-んァ-ヶ0-9]+帯', d) or [''])[0]
            if sex and sbelt is None: sbelt = bl
            if sex and sbelt not in ('全部', bl): sex = ''   # 「FEMALE」の見出しは、その帯の終わりまで
            if re.match(r'^[A-Z0-9]+/', l): sex = ''   # 性別の見出し（FEMININO）は「MASTER / BLUE / …」の形の行にだけかかる
            raw, div = ('女子 ' if sex else '') + l, (sex if not d.startswith(('女子', '男女')) else '') + d
        elif head(l) and re.search(r'WHITE|BLUE|PURPLE|BROWN|BLACK|YELLOW', l.upper()):
            ctx, div = l.rstrip(': '), None
        elif unnum and div and re.match(r'^\.?[A-Z][A-Z .-]+\(.+\)?$', l) and (n := sum(1 for x in out if x[0] == raw)) < 4:
            p = re.match(r'^\.?\s*(.*?)\s*\((.*?)\)?$', l); out.append((raw, div, str(min(n + 1, 3)), p[1].strip(), p[2].strip()))
        elif out and div and out[-1][0] == raw and out[-1][2] == '3' and not re.match('TEAM', l) and re.match(r'^[A-ZÀ-Ý][A-Za-zÀ-ÿ .]+ ?\(.+\)$', l):   # もう1人の3位に番号が無い
            p = re.match(r'^(.*?)\s*\((.*)\)$', l); out.append((raw, div, '3', p[1].strip(), p[2].strip()))
        else:
            bad.append(l)
            if re.search(r'MALE|MIRIM|ADULTO|MASTER|SENIOR|INFANTIL|JUVENIL', l): div = None   # 読めない区分の下の入賞を、前の区分に入れない
            if re.search(r'^(KIDS TEAM|TEAM|団体|大会MVP|ACADEMY)', l, re.I): div = None
        i += 1
    return date, title, out, bad
