"""決まり手の書き方をそろえる（サイトを作るたびに、すべての試合に当てはめます）。

判定の書き方:
  判定3-0
  判定3-0（30-28・30-28・29-28）   … 採点が出典にあるとき
  延長判定2-1 / 本戦判定… / 負傷判定… / テクニカル判定… も同じ形
採点以外の言葉（「ドロー」「ページ表記」など）がついているものは、意味を変えないよう元のまま残します。
"""
import re
import unicodedata

_DASH = '-－ー−‐–—対:：'
_HEAD = re.compile(r'^\s*(延長|再延長|本戦|負傷|テクニカル)?\s*判定\s*[:：]?\s*'
                   r'[(（]?\s*(\d)\s*[' + _DASH + r']\s*(\d)\s*[)）]?\s*(.*)$')
_SCORE = r'([^\d\s()（）・、,，/／]*?)\s*(\d{1,3})\s*[' + _DASH + r']\s*(\d{1,3})'


def _scores(rest):
    """採点だけが書かれていれば、['30-28', …] を返す。それ以外の言葉があれば None。"""
    s = rest.strip()
    s = re.sub(r'^[※*:：\s]+', '', s)
    if s.startswith(('(', '（')) and s.endswith((')', '）')):
        s = s[1:-1].strip()
    if not s:
        return []
    out = []
    pos = 0
    pat = re.compile(r'\s*' + _SCORE + r'(?:\s*[x×]\s*(\d))?\s*[・、,，/／]?\s*')
    while pos < len(s):
        m = pat.match(s, pos)
        if not m or m.end() == pos:
            return None
        name, a, b, times = m.group(1), m.group(2), m.group(3), m.group(4)
        if name and not re.fullmatch(r'[ぁ-んァ-ヶ一-龥々A-Za-zＡ-Ｚａ-ｚー]+', name):
            return None
        out += [f'{name}{a}-{b}'] * (int(times) if times else 1)
        pos = m.end()
    return out


# 一本: 「一本（技の名前）」にそろえる。同じ技の書き方の違いだけを直す（別の呼び名は変えない）。
_SUB_WORDS = ('絞め', '締め', '固め', 'ロック', 'ホールド', 'チョーク', '十字', 'スリーパー', '腕がらみ', 'ひしぎ',
              'アームバー', 'ストレッチ', 'ツイスター', 'プラッタ', 'クランク', 'スライサー', 'クラッチ', 'ヒールフック', 'シザーズ', 'RNC')
_NOT_SUB = ('KO', 'Ko', 'ko', '判定', 'ストップ', 'パンチ', '蹴り', 'キック', '負傷', '打撃', 'カット', 'タオル', 'テクニカル', 'スラム')
_SPELL = {'三角締め': '三角絞め', 'ヒザ十字固め': '膝十字固め', 'ひざ十字固め': '膝十字固め', 'ヒザ十字': '膝十字固め', '膝十字': '膝十字固め',
          'うで十字': '腕ひしぎ十字固め', '腕十字固め': '腕ひしぎ十字固め', '腕十字': '腕ひしぎ十字固め', '腕挫十字固め': '腕ひしぎ十字固め',
          
          'ギロチン': 'ギロチンチョーク', 'チキンウィングアームロック': 'チキンウイングアームロック', 'Vワンアームロック': 'V1アームロック', 'アキレス腱固': 'アキレス腱固め'}
_TECH = re.compile(r'^[ァ-ヶー一-龥々ぁ-んA-Z0-9・\s]*[ァ-ヶー一-龥々ぁ-んA-Z]$')


_EN = {'armbar': '腕ひしぎ十字固め', 'arm bar': '腕ひしぎ十字固め', 'sleeper choke': 'RNC', 'front neck lock': 'フロントネックロック',
       'front headlock': 'フロントヘッドロック', 'guillotine choke': 'ギロチンチョーク', 'ankle lock': 'アンクルホールド',
       'kneebar': '膝十字固め', 'heel hook': 'ヒールホールド', 'kimura': 'アームロック', 'americana': 'アームロック',
       'keylock': 'アームロック', 'arm-triangle choke': '肩固め', 'arm triangle choke': '肩固め', 'achilles tendon hold': 'アキレス腱固め',
       'toe hold': 'トーホールド', 'omoplata': 'オモプラッタ', 'north-south choke': 'ノースサウスチョーク', 'anaconda choke': 'アナコンダチョーク',
       'straight armbar': 'ストレートアームバー', 'rnc': 'RNC', 'rear-naked choke': 'RNC'}
_SUB_HEAD = re.compile(r'^(?:一本|1本|ギブアップ|タップアウト|タップ|TO|SUB|S|TS|techsub|submission)(?=[\s(（:：=［\[]|$)\s*[:：=]?\s*(.*)$', re.I)


def _clean_body(body):
    """「一本」などの後ろの部分から、技の名前だけを取り出す。"""
    tag = ''
    mm = re.search(r'\s*(\[[^\]]*\]|(?<=[)）])※[^()（）]*)\s*$', body)   # [決勝] や後ろの※注記は後ろに残す
    if mm:
        tag, body = ' ' + mm.group(1), body[:mm.start()]
    for _ in range(4):
        b0 = body
        body = body.strip()
        body = re.sub(r'^[※*=＝\s]+|[※*\s]+$', '', body)
        body = re.sub(r'(?:本戦|延長R?|\d+R|\d+\s*分\s*[\d.]*\s*秒?|[\d.]+\s*秒|\d+[’\'.:]\d+”?|\bR\b)\s*', '', body)
        body = re.sub(r'[(（]\s*(?:延長R?|本戦)?\s*[)）]', '', body)
        body = re.sub(r'^[・･、,\s]+|[・･、,\s]+$', '', body)   # 「本戦・中段突き」の「本戦」を消したあとの頭の「・」（作業3 の受け箱 664。作業5 2026-12-31）
        body = _outer(body)
        body = re.sub(r'^[(（]?(?:テクニカル・?サブミッション|バーバルタップアウト|タップアウト|ギブアップ|一本|タップ)[)）]?\s*[:：;/／]?\s*', '', body)
        body = re.sub(r'^[(（](.*)[)）]$', r'\1', body) if re.fullmatch(r'[(（][^()（）]*[)）]', body) else body
        body = re.sub(r'による$|により$', '', body)
        if body == b0:
            break
    if re.search(r'[:：]', body):                       # 「アームバー：腕ひしぎ十字固め」→ 後ろ側
        body = re.split(r'[:：]', body)[-1]
    body = body.strip()
    body = _EN.get(body.lower(), body)
    if re.fullmatch(r'[ァ-ヶー・\s]+', body):
        body = re.sub(r'[\s・･]+', '', body)
    body = _SPELL.get(body, body)
    return body.replace('(', '（').replace(')', '）'), tag


def _outer(b):
    """全体を囲むかっこを1組はずす（中のかっこは残す）。"""
    if b[:1] not in '(（' or b[-1:] not in ')）':
        return b
    depth = 0
    for i, ch in enumerate(b):
        depth += ch in '(（'
        depth -= ch in ')）'
        if depth == 0 and i < len(b) - 1:
            return b
    return b[1:-1].strip()


def _sub(t):
    h = _SUB_HEAD.match(t)
    if h:                                   # 「一本・ギブアップ・タップアウト・TO・S・SUB」→ すべて一本
        body = h.group(1)
        if '一本' in body.replace('一本', '', 0)[1:] and body.count('一本') > 1:
            return None                     # 1つの欄に2試合分が書かれているものは触らない
        # 空手の「一本（本戦・中段突き）」「一本（延長2回・上段廻し蹴り）」の本戦・延長は残す（決め事(ao)(ax)。判定の「判定5-0（本戦・技あり）」と同じ形。作業5 2026-12-31）
        pm = re.match(r'^\s*[(（]\s*((?:本戦|(?:再|最終)?延長(?:\d+回)?))\s*[・･]\s*(?=[^)）])', body)
        pre = pm.group(1) + '・' if pm else ''
        if pm:
            body = '（' + body[pm.end():]
        body, tag = _clean_body(body)
        if not body or body in ('一本', 'ギブアップ', 'タップアウト'):
            return '一本' + (f'（{pre[:-1]}）' if pre else '') + tag
        if '一本' in body or len(body) > 30:
            return None
        return f'一本（{pre}{body}）{tag}'
    # 技の名前だけ → 一本（技の名前）（前についた「1R 3:10」などの時間は取る）
    body = re.sub(r'^(?:\d+\s*[×x]\s*\d+R\s*)?(?:\d+R\s*)?(?:\d+\s*[:：]\s*\d+|\d+\s*分(?:\s*\d+\s*秒)?)?\s*', '', t.strip())
    if body[:1] in '(（' and body[-1:] in ')）':
        body = body[1:-1].strip()
    body = re.sub(r'^(?:タップアウト|ギブアップ)\s*[:：]\s*', '', body)
    if not body or not (_TECH.match(body) or body == 'RNC') or any(w in body for w in _NOT_SUB):
        return None
    body = re.sub(r'[\s・･]+', '', body)
    body = _SPELL.get(body, body)
    if not any(w in body for w in _SUB_WORDS):
        return None
    return f'一本（{body}）'


# 技の呼び名の統一（どの決まり手の中でも置き換える）。左の書き方 → 右の正式な書き方
ALIAS = [
    (r'十時(?=固め|$|）|\)|\s)', '十字'),                               # 腕十時・膝十時（「十字」の打ち間違い）→ 十字
    (r'三角締め?(?!め)', '三角絞め'),                                   # 三角締め・三角締 → 三角絞め
    (r'(?<!アーム)トライアングル・?チョーク', '三角絞め'),                # アームトライアングル（肩固め）は別の技なので変えない
    (r'(?i)(?<!arm )(?<!arm-)triangle(?: choke)?', '三角絞め'),
    # 後ろからの絞め（リアネイキッドチョーク）はすべて RNC。フロントチョーク系は別の技なので変えない
    (r'(?<!フロント)(?<!フロント・)(?<!フロント )(?:チョーク・?スリーパー(?:・?ホールド)?|スリーパー・?ホールド|スリーパー)', 'RNC'),
    (r'裸[絞締]め?', 'RNC'),
    (r'ヒザ十字(?:固め)?|ひざ十字(?:固め)?', '膝十字固め'),
    (r'リア・?ネイキ[ッ]?[ドト]・?チョーク', 'RNC'),
    (r'バック・?チョーク', 'RNC'),
    (r'(?i)rear[- ]?naked[- ]?choke|\bR\.N\.C\.?', 'RNC'),
    # 打撃の呼び名
    (r'グランド', 'グラウンド'),
    (r'ヒザ蹴り|ひざ蹴り|ヒザ蹴|膝蹴(?!り)', '膝蹴り'),
    (r'スタンド(?:で|状態で|状態の)?の?パンチ', 'スタンドのパンチ'),
    (r'グラウンド(?:で|状態で|状態の)?の?パンチ|パウンド(?:アウト|連打)?', 'グラウンドのパンチ'),
    (r'(?:セコンド(?:から|より)?の?)?タオル(?:の)?投入|セコンドのタオル', 'セコンドのタオル'),
    # 「セコンドによるタオル投入」「セコンドがタオル投入」が上で「セコンドによるセコンドのタオル」になったもの（作業12 から・作業5 2026-12-26）
    (r'セコンド(\S{0,8}?)(?:による|が)セコンドのタオル', lambda x: f'セコンド{x.group(1)}のタオル'),
    (r'(?i)\bno ?contest\b|ノー・コンテスト', 'ノーコンテスト'),
    # 海外の資料の英語の書き方（意味が決まっているものだけ）
    (r'^[○◯]\S+\s+', ''),                                              # 「○Backman 腕ひしぎ十字固め」の勝者の名前は取る
    (r'(?i)\(?(\d)\s*-\s*(\d) points\)?|points\s*(\d)\s*-\s*(\d)', lambda x: f'ポイント{x.group(1) or x.group(3)}-{x.group(2) or x.group(4)}'),
    (r'(?i)points\s*(\d)\s*-\s*(\d)', r'ポイント\1-\2'),
    (r'(?i)(\d+) lost points', r'ロストポイント\1'),
    (r'(?i)^disqualification,\s*illegal stomp$', '反則（踏みつけ）'),
    (r'(?i)illegal punch on the ground', 'グラウンドでの反則のパンチ'),
    (r'(?i)kicking on the ground', 'グラウンドでの蹴り'),
    (r'(?i)illegal kick', '反則の蹴り'),
    (r'(?i)eye gouging', '目への攻撃'),
    (r'(?i)single wing choke', '片羽絞め'),
    (r'(?i)scarf[- ]hold armlock', '袈裟固めアームロック'),   # 英語のまま残っていたもの（作業E 10回目）
    (r'(?i)^(T?KO)（upkicks?）$', r'\1（下からの蹴り上げ）'),
    (r'(?i)^TKO（swollen eye）$', 'TKO（目の腫れ）'),
    (r'(?i)^TKO（strikes）$', 'TKO（打撃）'),
    (r'(?i)^TKO（ref stop/punches）$', 'TKO（レフェリーストップ：パンチ）'),
    (r'(?i)^一本（leglock）$', '一本（レッグロック）'),
    (r'(?i)^一本（headlock）$', '一本（ヘッドロック）'),
    (r'^Ko（TKO）$', 'TKO'),                                             # 「Ko（TKO）」「Ko（TKO・パンチ）」→「TKO」「TKO（パンチ）」
    (r'^Ko（TKO・(.+)）$', r'TKO（\1）'),
    (r'^T\.K\.O\.?\s*\[(.+)\]$', r'TKO（\1）'),
    (r'^T\.K\.O\.?$', 'TKO'),
    (r'^K\.O\.?$', 'KO'),
    (r'^『?(?:時間切れ|フルタイム|タイムアップ)\s*ドロー』?$', '引き分け（時間切れ）'),
    (r'^フルタイム\s*ドロー（判定無し）$', '引き分け（時間切れ・判定なし）'),
    (r'^[（(]レフェリーストップ[)）]$', 'TKO（レフェリーストップ）'),
    (r'^セコンドのタオル$', 'TKO（セコンドのタオル）'),
    # 78回目：取り込み元の書き方の残り（エキシビションの勝敗なし、アマチュアの「4分1R終了 判定20-15」、半角の（ ）、「KO 左ストレートにてダウン×2」）
    (r'^(?:※\s*)?エキ(?:シ|ジ)ビ(?:ション|ジョン)(?:マッチ)?(?:の(?:ため|為)|により|のため)?[、,]?\s*(?:勝敗|決着)(?:は)?(?:なし|無し)$', '勝敗なし'),
    (r'^\d分\dR\s*(?:終了)?\s*判定\s*(\d+)-(\d+)$', lambda x: f'判定{x.group(1)}-{x.group(2)}' if int(x.group(1)) + int(x.group(2)) <= 5 else f'判定（{x.group(1)}-{x.group(2)}）'),
    (r'^\d分\dR\s*(?:終了)?\s*ポイント\s*(\d+-\d+)$', r'判定（ポイント\1）'),
    (r'^\d分\dR\s*(?:終了)?\s*旗判定\s*(\d-\d)$', r'旗判定\1'),
    (r'^(T?KO) \((.+)\)$', r'\1（\2）'),
    (r'^(T?KO)\s+(\S+?)にてダウン×(\d)$', r'\1（\3ノックダウン：\2）'),
    (r'^(T?KO)\s+(\d)ノックダウン$', r'\1（\2ノックダウン）'),
    (r'^(\d)ノックダウン(T?KO)$', r'\2（\1ノックダウン）'),
    (r'^一本勝ち$', '一本'),
    (r'^一本勝ち[(（](.+)[)）]$', r'一本（\1）'),
    (r'^不戦\s+(.+?)。?$', r'不戦勝（\1）'),
    (r'^ポイント(\d+)[－‐−](\d+)$', r'ポイント\1-\2'),
    (r'^不戦勝\s*※+\s*(.+?)。?$', r'不戦勝（\1）'),
    (r'^反則\s*※\s*(.+)$', r'反則（\1）'),
    (r'^ドロー\s*※\s*規定による$', '引き分け（規定による）'),
]


_KEEP = re.compile(r'フロント[・ ]?(?:チョーク[・ ]?)?スリーパー(?:[・ ]?ホールド)?')   # フロントチョーク系は RNC にしない


def _alias(m):
    kept = _KEEP.findall(m)
    m = _KEEP.sub('\x00', m)
    for a, b in ALIAS:
        m = re.sub(a, b, m)
    for k in kept:
        m = m.replace('\x00', k, 1)
    return m


_JUNK = r'[\s※*＊:：;/／→=、,]+'


def _paren(body):
    """中身を（ ）でくくる形にする。中身が空なら空。"""
    body = re.sub(r'^' + _JUNK + r'|' + _JUNK + r'$', '', body.strip())
    body = _outer(body).strip()
    body = re.sub(r'^' + _JUNK + r'|' + _JUNK + r'$', '', body)
    body = body.replace('(', '（').replace(')', '）').replace(':', '：')
    return f'（{body}）' if body else ''


def _draw(t):
    """引き分け → 「引き分け」「引き分け（時間切れ）」「引き分け（判定1-1）」"""
    if not re.search(r'ドロー|引き?分け?|(?i:\bdraw\b)', t) or re.search(r'一本|KO|無効|ノーコンテスト|反則|失格|勝', t):
        return None
    timeout = '時間切れ' in t
    judged = '判定' in t
    rest = re.sub(r'(?i)ドロー|引き?分け?|時間切れ|判定|\bdraw\b|[※*()（）\[\]:：、,\s]', ' ', t).strip()
    if not rest:
        return '引き分け（時間切れ）' if timeout else ('引き分け（判定）' if judged else '引き分け')
    mm = re.match(r'^(\d)\s*[' + _DASH + r']\s*(\d)(?!\d)\s*(.*)$', rest)
    if not mm:
        sc = None if timeout else _scores(rest)
        return f'引き分け（判定・' + '・'.join(sc) + '）' if sc else None
    if timeout and not judged:
        return None
    sc = _scores(mm.group(3))
    if sc is None:
        return None
    return f'引き分け（判定{mm.group(1)}-{mm.group(2)}' + ('・' + '・'.join(sc) if sc else '') + '）'


def _nc(t):
    """無効試合 → 「ノーコンテスト」「ノーコンテスト（理由）」"""
    mm = re.match(r'^(?:無効試合|ノーコンテスト|NC\b)\s*(.*)$', t)
    if not mm:
        return None
    return 'ノーコンテスト' + _paren(mm.group(1))


def _strike(kind, body):
    body = re.sub(r'(?<=パンチ)連打|(?<=膝蹴り)連打', '', body)
    body = re.sub(r'(?:に|で)?よる$|により$|のため$', '', _outer(body.strip()).strip())
    return kind + _paren(body)


def _tko(t):
    """TKO → 「TKO」「TKO（レフェリーストップ）」「TKO（グラウンドのパンチ）」"""
    if re.match(r'^TKO', t):
        body = t[3:]
    elif re.match(r'^(?:レフェリーストップ|レフリーストップ|ドクターストップ)', t) and '判定' not in t:
        body = t
    else:
        return None
    body = re.sub(r'(?:による)?\s*→?\s*TKO(?:勝ち)?$|TKO', '', body)
    body = body.replace('レフリー', 'レフェリー')
    if body.count('（') + body.count('(') > 2 or len(body) > 40:
        return 'TKO' + _paren(body) if re.match(r'^\s*[(（]', body) else None
    # 「レフェリーストップ」と原因が両方書いてあれば、原因だけを残す
    inner = _outer(re.sub(r'^' + _JUNK, '', body.strip()))
    cause = re.sub(r'[(（]?レフェリーストップ[)）]?\s*(?:[:：/／→]|で|による)?', ' ', inner)
    cause = re.sub(r'\s*[(（]\s*[)）]\s*', ' ', cause)
    cause = re.sub(r'^\s*(?:で|による)|(?:で|による)\s*$', '', cause.strip())
    if cause.strip(' ※*:：/／→') == '' and 'レフェリーストップ' in inner:
        return 'TKO（レフェリーストップ）'
    return _strike('TKO', cause if 'レフェリーストップ' in inner else inner)


def _ko(t):
    mm = re.match(r'^KO(?![a-zA-Z])\s*(.*)$', t)
    if not mm or re.search(r'\d', mm.group(1)):
        return None
    return _strike('KO', mm.group(1))


_EN_KIND = (('unanimous', '全員一致'), ('split', 'スプリット'), ('majority', 'マジョリティ'), ('lost points', '減点'), ('points', 'ポイント'))


_EN_TKO = {'punches': 'パンチ', 'knee to body and punches': 'ボディへの膝蹴り&パンチ', '2 knockdowns': '2ノックダウン', 'gnp': 'グラウンドのパンチ',
           'rs (gnp)': 'グラウンドのパンチ', 'rs': 'レフェリーストップ', 'left hook': '左フック', 'thrown in the towel': 'セコンドのタオル'}


def _english_ko(t):
    """「Ko（Tko, Punches）」のような書き方 → 「TKO（パンチ）」。知っている言い方だけを日本語にする。"""
    mm = re.fullmatch(r'Ko[（(]Tko,\s*(.+?)\s*(\[[^\[\]]*\])?\s*[)）]', t.strip())
    if not mm:
        return None
    cause = _EN_TKO.get(mm.group(1).strip().lower())
    if not cause:
        return None
    return f'TKO（{cause}）' + (' ' + mm.group(2) if mm.group(2) else '')


def _english(m):
    """海外の資料の英語の決まり手（「Decision, Unanimous」「Unanimous Decision 3-0」「Draw, Time Limit」など）を日本語の書き方にする。
    書かれていることだけを日本語にする（「Unanimous」に採点の数字がないときは「判定（全員一致）」とし、3-0 とは書かない）。"""
    t = m.strip()
    tag = ''
    mt = re.search(r'\s*(\[[^\[\]]*\])\s*$', t)            # 「… [決勝]」のような後ろの注記はそのまま残す
    if mt:
        tag, t = ' ' + mt.group(1), t[:mt.start()].strip()
    low = t.lower()
    if not re.fullmatch(r"[a-z0-9 ,.:()（）\-]+", low) or not re.search(r'decision|draw', low):
        return None
    ext = ('再延長' if re.search(r'2nd extra round|second extra round', low) else '延長') if re.search(r'extra round|overtime', low) else ''
    sc = re.search(r'(\d)\s*-\s*(\d)(?!\d)', low)
    kind = next((j for e, j in _EN_KIND if e in low), '')
    if 'draw' in low:
        if 'time limit' in low and not sc and not kind:
            return '引き分け（時間切れ）' + tag
        if sc:
            return f'引き分け（{ext}判定{sc.group(1)}-{sc.group(2)}）' + tag
        if kind:
            return f'引き分け（判定・{kind}）' + tag
        return ('引き分け（判定）' if 'decision' in low else '引き分け') + tag
    rest = low
    if sc:
        rest = low[sc.end():]
        scores = re.findall(r'(\d{1,3})\s*-\s*(\d{1,3})', rest)
        out = f'{ext}判定{sc.group(1)}-{sc.group(2)}'
        if scores and re.fullmatch(r'[\s\d\-,.]*', rest):
            out += '（' + '・'.join(f'{a}-{b}' for a, b in scores) + '）'
        elif re.search(r'[a-z]', re.sub(r'2nd|second|unanimous|split|majority|decision|extra round|overtime', '', rest)):
            return None
        return out + tag
    if re.search(r'\d', low):
        return None
    left = re.sub(r'2nd|second|unanimous|split|majority|lost points|points|technical|decision|extra round|overtime|[\s,.:()（）]', '', low)
    if left:
        return None
    return ('テクニカル' if low.startswith('technical decision') else '') + f'{ext}判定' + (f'（{kind}）' if kind else '') + tag


def _tidy0(m):
    m = re.sub(r'<!--.*?(?:-->|$)', '', m or '', flags=re.S)   # Wikipediaの注釈コメントは載せない
    # 海外の記録サイトの「Technical Submission (技)」（レフェリーが止めた一本）は「一本（技）」と書く
    m = re.sub(r'^\s*(?i:technical submission)\s*[(（](.+)[)）]\s*$', r'一本（\1）', m)
    # 「テクニカルサブミッション（技）」「テクニカルサブミッション 技」「テクニカル一本（技）」→「テクニカル一本（技）」にそろえる
    mt = re.match(r'^\s*(?:テクニカル[・ ]?サブミッション|テクニカル一本)\s*(?:[(（](.+)[)）]|\s(.+))?\s*$', m)
    if mt:
        body = (mt.group(1) or mt.group(2) or '').strip()
        sub = _tidy0('一本（' + body + '）') if body else '一本'
        if sub.startswith('一本'):
            return 'テクニカル' + sub
    m = re.sub(r'^ポイント\s+(\d+)\s*-\s*(\d+)', r'ポイント\1-\2', m)
    e = _english(m or '') or _english_ko(m or '')
    if e:
        return e
    m = _alias(m.strip())
    t = unicodedata.normalize('NFKC', m)
    for f in (_nc, _draw, _tko, _ko):
        r = f(t)
        if r:
            return r
    m = re.sub(r'^1本', '一本', m)
    m = re.sub(r'^(.+?)\s*[(（](?:タップアウト|ギブアップ|タップ)[)）]$', r'一本 \1', m)
    m = re.sub(r'^(?i:submission)\s*,\s*', '一本 ', m)
    if re.fullmatch(r'一本（.{40,}）', m):   # 試合の経過の文章が入ってしまったもの
        m = '一本'
    if '判定' not in m:
        s = _sub(unicodedata.normalize('NFKC', m)) if m else None
        return s or m
    t = unicodedata.normalize('NFKC', m)
    h = _HEAD.match(t)
    if not h:
        return m
    pre, a, b, rest = h.group(1) or '', h.group(2), h.group(3), h.group(4)
    sc = _scores(rest)
    if sc is None:
        return m
    out = f'{pre}判定{a}-{b}'
    return out + ('（' + '・'.join(sc) + '）' if sc else '')



# 大会名：「Gladiator - Gladiator 7」のような、団体名が二重になった書き方を直す
_UPPER = {'zst': 'ZST', 'heat': 'HEAT', 'gladiator': 'GLADIATOR', 'dream': 'DREAM', 'deep': 'DEEP', 'rizin': 'RIZIN',
          'pride': 'PRIDE', 'grachan': 'GRACHAN', 'nexus': 'NEXUS', 'isshin': 'ISSHIN', 'ikusa': 'IKUSA', 'sengoku': 'SENGOKU'}


def event_name(n, fix=True):
    """大会名の書き方をそろえる。fix=False は、大会番号（j＋名前のハッシュ）を作るときだけ使う（番号＝ページの住所を変えないため。119回目）"""
    n = (n or '').strip()
    m = re.match(r'^(.+?) - (.+)$', n)
    if m and m.group(2).lower().replace(' ', '').startswith(m.group(1).lower().replace(' ', '')):
        n = m.group(2)
    w = n.split(' ', 1)
    if w and w[0].lower() in _UPPER:
        n = _UPPER[w[0].lower()] + (' ' + w[1] if len(w) > 1 else '')
    m = re.fullmatch(r'(DREAM|PRIDE|RIZIN) (\d+)', n)      # 正式な表記は「DREAM.17」のように点でつなぐ
    if m:
        n = f'{m.group(1)}.{m.group(2)}'
    if not fix:
        return n
    # 日付がそのまま付いた大会名（120回目）：「RISE ZERO_20180415」「RISE WEST ZERO|2023.3.12」→「RISE ZERO 2018.4.15」、
    # 「Fighting NEXUS vol.9 2017.5.21(sun) in SHINJUKU FACE」→「Fighting NEXUS vol.9」（日付と会場は別の欄にある）
    n = re.sub(r'_(20\d\d)(\d\d)(\d\d)$', lambda k: f' {k.group(1)}.{int(k.group(2))}.{int(k.group(3))}', n)
    n = re.sub(r'(?<=\S)\s*[|｜]\s*(?=20\d\d\.\d+\.\d+$)', ' ', n)
    n = re.sub(r'(?i)^(Fighting NEXUS .+?)(?: in (?:[A-Z ]+|[^ “”]+(?:ホール|アリーナ)))?\s*(?:/|on)?\s*20\d\d\.\d+\.\d+\s*\([a-z]+\)(?: in .+)?$', r'\1', n)
    # 柔術の大会名の崩れた書き方（119回目）：「X X I I Copa」「Xxi Dumau」→ XXII・XXI、「Sjjjf」→ SJJJF、「No-gi … 2025. (no-gi Event)」の後ろの重なり
    n = re.sub(r'^X(?: [XVI])+(?= )', lambda k: k.group(0).replace(' ', ''), n)
    n = re.sub(r'^X[xvi]+(?= )', lambda k: k.group(0).upper(), n)
    n = re.sub(r'\b(?:Asjjf|Sjjjf|Sjjif|Sjjcf|Ibjjf|Jbjjf)\b', lambda k: k.group(0).upper(), n)
    if re.search(r'(?i)no-?gi .*\(no-?gi', n):
        n = re.sub(r'(?i)\.?\s*\(no-?gi(?: event| tournament)?\)?\s*$', '', n)
    elif re.search(r'(?i)jiu[ -]?jitsu .*\(gi', n):
        n = re.sub(r'(?i)\.?\s*\(gi(?: event| tournament)?\)?\s*$', '', n)
    return n


# 出典：海外の記録サイトの名前・住所は載せず、「海外の記録サイト」とだけ書く
OVERSEAS = '海外の記録サイト'


def clean_sources(src):
    toks = [t for t in (src or '').split(' ') if t]
    keep = [t for t in toks if not re.search(r'(?i)sherdog|tapology', t) and t != OVERSEAS]
    if len(keep) < len(toks) or OVERSEAS in toks:
        keep.append(OVERSEAS)
    return ' '.join(keep)


# 階級：「フェザー級」「女子アトム級」「65kg契約」の形にそろえる。特別なルール名は「・」のあとに残す
_CLASSES = ('スーパーヘビー', 'ウルトラヘビー', 'スーパークルーザー', 'スーパーミドル', 'スーパーストロー', 'スーパーピン', 'ジュニアミドル', 'ジュニアウェルター', 'ジュニアライト', 'ジュニアフェザー', 'ジュニアバンタム', 'ジュニアフライ', 'ライトミドル', 'ライトウェルター', 'ミニフライ', 'ライトヘビー', 'クルーザー', 'ヘビー', 'ミドル', 'スーパーウェルター', 'ウェルター', 'スーパーライト', 'ライト',
            'スーパーフェザー', 'フェザー', 'スーパーバンタム', 'バンタム', 'スーパーフライ', 'ライトフライ', 'フライ', 'ストロー',
            'スーパーアトム', 'アトム', 'ミニマム', 'ミクロ', 'メガトン', '無差別', 'ピン')
_PROMO = r'DEEP ?JEWELS|DEEP|JEWELS|修斗|パンクラス|ZST|MMA|RIZIN|GRACHAN|HEAT|DREAM|SRC|SENGOKU|戦極|HERO\'S|PRIDE|GLADIATOR|NEXUS'
_ROUTINE = re.compile(r'^(?:' + _PROMO + r'|MMAルール|総合格闘技ルール|総合ルール|総合格闘技|総合|RIZIN ?MMAルール|ZSTルール|DEEPルール|修斗ルール|パンクラスルール|プロ|プロ修斗公式戦|'
                      r'シングルマッチ|ワンマッチ|\d+分\s*\d+\s*(?:R|ラウンド)(?:\s*[(（]延長\s*\d+\s*R[)）])?|\d+分×?\d+R|,|'
                      # 階級ではない試合の形（延長の有無・ラウンドの秒数・インターバル・試合の番号・かっこの切れ残り）は出さない（118回目）
                      r'[+※]?(?:無制限|\()?延長\s*\d*\s*R?\)?|[(（]?延長(?:あり|なし|有り|無し)[)）]?|\d+R|\d+分\d+秒\s*[×x]?\s*\d+R|\d+秒\s*[×x]?\s*\d+R|\d+R\s*[(（]?\d+分[)）]?|※?インターバル\s*\d+\s*秒|第\s*\d+\s*試合|試合|[()（）:：+]|'
                      # 「Krush -63kg Fight」の「Fight」、アマ修斗の「−」、JMMAF の「3m×2R+EX1R」「EX1R」も出さない（作業5 2026-12-30）
                      r'Fight|[-−‐―ー]+|\d+\s*m\s*[×x]\s*\d+\s*R(?:\s*\+\s*EX\s*\d*\s*R)?|EX\s*\d*\s*R)$', re.I)


_EN_W = [('Super Heavyweight', 'スーパーヘビー級'), ('Light Heavyweight', 'ライトヘビー級'), ('Heavyweight', 'ヘビー級'), ('Middleweight', 'ミドル級'),
         ('Welterweight', 'ウェルター級'), ('Lightweight', 'ライト級'), ('Featherweight', 'フェザー級'), ('Bantamweight', 'バンタム級'),
         ('Flyweight', 'フライ級'), ('Strawweight', 'ストロー級'), ('Atomweight', 'アトム級'), ('Minimumweight', 'ミニマム級'), ('Openweight', '無差別級'), ('Catchweight', '契約')]


_PAIR = {'(': ')', '（': '）'}
_CLOSE = {')': '(', '）': '（'}


def _paren_bal(x):
    """かっこの片方だけ残ったもの（「キック(キックボクシングルール 88kg契約」「ライト級・3回戦)」）をそろえる。
    「3分3R」などを外した残りで閉じかっこが別の区切りに分かれた形（約720試合。作業5 2026-12-26）。
    対になる開きかっこの無い閉じかっこは外し、閉じかっこの無い開きかっこは、後ろに文字があれば閉じ、記号だけなら後ろごと外す。"""
    out, st = [], []
    for ch in x:
        if ch in _PAIR:
            st.append(len(out))
            out.append(ch)
        elif ch in _CLOSE:
            if st and out[st[-1]] == _CLOSE[ch]:
                st.pop()
                out.append(ch)
            elif st:   # 種類の違う閉じかっこ（「(…）」）は開きかっこに合わせる
                out.append(_PAIR[out[st.pop()]])
        else:
            out.append(ch)
    while st:
        i = st.pop()
        tail = ''.join(out[i + 1:])
        if re.search(r'[0-9A-Za-zぁ-んァ-ヶ一-龥]', tail):
            out.append(_PAIR[out[i]])
        else:
            del out[i:]
    return ''.join(out).strip()


def weight(w):
    t = unicodedata.normalize('NFKC', w or '').strip()
    if not t or '記載なし' in t:
        return ''
    t = re.sub(r"(?i)women'?s\s+", '女子', t)
    t = re.sub(r'[(（][^()（）]*(?:未確認|記事|出典|表記|作業\d)[^()（）]*[)）]', ' ', t)   # 調べたメモのかっこ（「(Pルールの内容未確認)」「(記事の見出しは…)」）は階級の欄に出さない（作業5 2026-12-26）
    # 「スーパー・フェザー級」「Krushスーパー・フェザー級」「Sフェザー級」「ライト・ヘビー級」は1つの階級の名前（118回目。「フェザー級・スーパー」と
    # 1つ軽い階級のように出ていた。K-1・Krush など約1,000試合）
    t = t.replace('ウエルター', 'ウェルター')
    # すみつきかっこ「【キッズ修斗】」「【TENKAICHI・キックボクシング・ファイト】」と、取り込みで片方だけ残った「延長1R】」「【】」は区切りにする。
    # 「【→ルール説明】」（大会ページのリンク）は消す（約160試合。作業5 2026-12-30）
    t = re.sub(r'【\s*→[^【】]*】', ' ', t)
    t = re.sub(r'\s*[【】]\s*', '・', t)
    # 片方だけの角かっこ・かぎかっこ（「[ライト級3分×2」「[第12試合・日・タイ国際戦」「「G.M.C. PROMOTION PRESENTS…」。31試合）も区切りにする（作業5 2026-12-30 35回目）
    for a, b in (('[', ']'), ('「', '」'), ('『', '』')):
        if t.count(a) != t.count(b):
            t = re.sub(r'\s*[' + re.escape(a + b) + r']\s*', '・', t)
    t = re.sub(r'(^|・)\s*Fight\s*[・ ]?\s*\d{1,2}\s*(?=・|$)', r'\1', t)   # TENKAICHI の試合の番号「Fight・5」「Fight 10」
    # ヒジの有無の書き方（「※ヒジあり」「肘有り」「(肘無し)」「※ヒジ打ちなし」など約20通り・約2,000試合）を「ヒジあり」「ヒジなし」にそろえる（作業5 2026-12-30）。
    # 「蹴拳ムエタイ肘なしルール」のようにルールの名前の中のものはそのまま
    t = re.sub(r'[※*]?\s*[(（]?\s*(?:ヒジ|肘)\s*(?:打ち|攻撃)?\s*(あり|有り|有|アリ|なし|無し|無|ナシ)(?![ぁ-んァ-ヶ一-龥])\s*[)）]?(?!\s*ルール)',
               lambda m: '・ヒジ' + ('あり' if m[1] in ('あり', '有り', '有', 'アリ') else 'なし') + '・', t)
    # 小数点を「・」で書いた体重（「55・5kg契約」「59・0kg以下級」「57,5kg契約」。GBR の新日本キック・公武堂ファイトのブログなど。「5kg契約・55」に崩れていた 約20試合。作業5 2026-12-26）
    t = re.sub(r'(?<![\d.])(\d{2,3})\s*[・･,，]\s*(\d)\s*(?=kg|キロ|㎏)', r'\1.\2', t, flags=re.I)
    t = re.sub(r'^ST([1-3])(?=\d{2}(?:\.\d)?\s*kg)', r'ST\1・', t)   # 「ST373.5kg契約」＝ルールの区分 ST3 と 73.5kg（アマチュアシュートボクシング。122回目）
    t = re.sub(r'(キッズ[1-6])(?=\d{2}\.\d\s*kg)', r'\1 ', t)
    t = re.sub(r'(キッズ[1-6])\s*[:：]\s*(?=\d{2}(?:\.\d)?\s*kg)', r'\1 ', t)   # 「キッズ4:32.0kg以下」（アマ修斗の公式の書き方。時間のように見えていた 約95試合。作業5 2026-12-26）   # 「キッズ修斗キッズ440.0kg以下」＝キッズ4・40.0kg以下（119回目）
    t = re.sub(r'(?<![A-Za-zァ-ヶー一-龥])S\.?[・･]?(?=(?:ヘビー|クルーザー|ミドル|ウェルター|ライト|フェザー|バンタム|フライ|ストロー)級)', 'スーパー', t)
    t = re.sub(r'(スーパー|ウルトラ)\s*[・･]\s*(?=(?:ヘビー|クルーザー|ミドル|ウェルター|ライト|フェザー|バンタム|フライ|ストロー|ピン|アトム)級)', r'\1', t)
    t = re.sub(r'(スーパー)\s+(?=(?:ヘビー|クルーザー|ミドル|ウェルター|ライト|フェザー|バンタム|フライ|ストロー|ピン|アトム)級)', r'\1', t)
    t = re.sub(r'(?<![ァ-ヶー])(ライト)\s*[・･]\s*(?=(?:ヘビー|ミドル|ウェルター|フライ)級)', r'\1', t)
    t = re.sub(r'(?:Jr\.?|ジュニア)\s*[・･]?\s*(?=(?:ミドル|ウェルター|ライト|フェザー|バンタム|フライ)級)', 'ジュニア', t)
    for en, ja in _EN_W:
        t = re.sub(r'(?i)(?<![A-Za-z])' + en + r'(?![A-Za-z])', ja, t)
    t = re.sub(r'無差別級\s*[(（]無差別級[)）]', '無差別級', t)
    t = re.sub(r'^男子\s*', '', t)
    t = re.sub(r'(kg)\s*[(（]契約体重[)）]', r'\1契約', t, flags=re.I).replace('キロ', 'kg')
    t = re.sub(r'(級)\s+-?[\d.]+\s*kg$', r'\1', t, flags=re.I)
    t = re.sub(r'\[[^\]]*\]', ' ', t)                                     # [-70.0Kg] など
    t = re.sub(r'[(（]\s*-?[\d.]+\s*kg(?:以下|未満)?\s*級?\s*[)）]', ' ', t, flags=re.I)   # (70.3kg) など。「(61.2kg級)」も（36回目）
    t = re.sub(r'[(（]\s*\d+(?:\.\d+)?\s*(?:kg)?\s*[-~〜～]\s*\d+(?:\.\d+)?\s*kg\s*[)）]', ' ', t, flags=re.I)   # 「ライト級(65-69kg)」の体重の幅（成り上がり。「・65」が残っていた。作業5 2026-12-26）
    t = re.sub(r'(\d+)\s*分\s*(\d+)\s*(R|ラウンド)', r'\1分\2\3', t)
    # 「ライト級級トーナメント」「スーパーフライ級級3回戦」（出典の打ち間違い）と、体重のかっこを外した残りの「ミニマム 級」（「ミニマム（48kg）級」）は
    # 1つの「…級」に（「ライト級・級トーナメント」「ミニマム・級」と切れていた 19試合。作業5 2026-12-30 36回目）
    t = re.sub(r'級\s*級', '級', t)
    t = re.sub(r'^級(?=[ァ-ヶー]{2,10}級)', '', t)   # 頭の1字だけの「級フライ級決勝」（アマ修斗。4試合）
    t = re.sub(r'(?<=[ァ-ヶー])\s+級', '級', t)
    # 試合の番号（「メインイベント(第9試合)」「オープニングファイト第1試合」）と中身の無いかっこ「()」は階級の欄に出さない（約1,700試合。作業5 2026-12-26）
    t = re.sub(r'[(（]\s*第\s*\d+\s*試合\s*[)）]', '', t)
    t = re.sub(r'(ファイト|マッチ|メインイベント|セミファイナル)\s*第\s*\d+\s*試合', r'\1', t)
    t = re.sub(r'[(（]\s*第\s*\d+\s*部\s*第\s*\d+\s*試合\s*[)）]', '', t)
    # 日本語のあとに並べて書いた英語の訳（「総合格闘技ファイト(80kgContract Mixed Martial Arts Fight)」「(Kick Boxing)」。約12試合。作業5 2026-12-26）
    t = re.sub(r'[(（]\s*(?:\d+(?:\.\d+)?\s*kg\s*Contract[A-Za-z ]*|Kick ?Boxing)\s*(?:[)）]|$)', '', t, flags=re.I)   # 閉じかっこの無いもの（週刊ファイトの TENKAICHI の記事。9試合）も（36回目）
    t = re.sub(r'(?:^|(?<=本戦)|(?<=マット)|(?<=OP)|(?<=FIGHT)|(?<=の部)|(?<=SAMURAI))第\s*\d+\s*試合\s*', '', t)
    t = re.sub(r'[(（]\s*[)）]', '', t)
    t = re.sub(r'(?i)RIZIN ?MMAルール\s*[:：]?\s*(?:\d+分\d+R)?', ' ', t)
    t = re.sub(r'[(（][^()（）]*[)）]', lambda m: m.group(0).replace(' ', '\x01').replace('・', '\x02'), t)   # かっこの中は区切らない
    # 「キング・オブ・パンクラス」「クイーン・オブ・パンクラス」は1つの名前（「パンクラス」を団体名として消し「キング・オブ・タイトルマッチ」になっていた。パンクラス 約60試合。作業12 から・作業5 2026-12-26）
    t = re.sub(r'(キング|クイーン)\s*[・･ ]?\s*オブ\s*[・･ ]?\s*(パンクラス(?!ルール))', '\\1\x02オブ\x02\\2', t)
    t = re.sub(r'(\d+\s*分\s*\d+\s*R)', r' \1 ', t)
    t = re.sub(r'(?i)RIZIN ?MMAルール\s*[:：]?\s*\d+\s*分\s*\d+\s*R', ' ', t)
    t = re.sub(r'(?<!\S)第?\s*\d+\s*試合(?!\S)', ' ', t)
    t = re.sub(r'(\d+)\s*分\s*(\d+)\s*秒\s*[×x]?\s*(\d+)\s*R', r' \1分\2秒\3R ', t)
    t = re.sub(r'(?<![A-Za-z])K-1 +(?=[A-Z])', 'K-1\x01', t)
    t = re.sub(r'([A-Za-z!][A-Za-z!.&]*)[ ]+(?=[A-Za-z])', lambda m: m.group(0) if re.search(r'(?i)(?:kg|lbs?)$', m.group(1)) or m.group(1) == 'R' else m.group(1) + '\x01', t)   # 「RISING ROOKIES CUP」は1つのことば
    t = re.sub(r'(?<=[A-Za-z!ァ-ヶー一-龥])[ ]+((?:19|20)\d\d|\d)(?=\s|$)', '\x01\\1', t)   # 「NEXT QUEENトーナメント 2021」「GRANDPRIX 2000」「Tournament 1」の年・回は前のことばと1つに（「・2021」「・1」と切れていた。作業15 から・作業5 2026-12-26）
    parts = [x.strip() for x in re.split(r'[・/／;；、,]|\s{1,}(?=\S)', t) if x.strip()]
    wt, rule = '', []
    for x in parts:
        x = re.sub(r'\(延長\d+R\)', '', x).strip()
        x = re.sub(r'^-\s*([^\d\s-][^-]*?)\s*-$', r'\1', x)   # 飾りの「-シュートボクシング-」「-アルティメットルールスペシャルマッチ-」（e00477。36回目）
        if not re.search('[(（]', x):
            x = x.replace('\x01', ' ')
        if _ROUTINE.match(x) or not x or x == '級':   # 区切りで1字だけ残った「級」（作業5 36回目）
            continue
        m = re.search(r'(女子)?(?:' + _PROMO + r')?\s*(女子)?(' + '|'.join(_CLASSES) + r')級(?:戦|契約)?', x)
        if m and not wt:
            wt = (m.group(1) or m.group(2) or '') + m.group(3) + '級'
            rest = (x[:m.start()] + x[m.end():]).strip(' （）()')
            rest = re.sub(r'[(（]\s*[)）]', '', rest).strip()   # 「126ポンド(フェザー級)契約」の階級を取ったあとの「()」（作業5 2026-12-31）
            rest = re.sub(r'-?[\d.]+\s*kg(?:以下|未満)?(?:契約)?', '', rest, flags=re.I).strip()
            rest = re.sub(r'^(?:' + _PROMO + r')', '', rest).strip()
            if rest and not _ROUTINE.match(rest) and not re.fullmatch(r'\d+分\d+R', rest):
                rule.append(rest)
            continue
        m = re.search(r'(?:契約体重\s*)?(\d+(?:\.\d+)?)\s*lb', x, re.I)
        if m and wt in ('', '契約体重'):
            wt = f'{round(float(m.group(1)) * 0.45359237, 1):g}kg契約'
            continue
        m = re.search(r'-?\s*(\d+(?:\.\d+)?)\s*kg(以下|未満)?(契約|級)?', x, re.I)
        if m and wt in ('', '契約体重') and re.fullmatch(r'(?:' + _PROMO + r')?[-\s\d.kgKG以下未満契約級戦]*', x):
            # 「60kg未満級」の「未満」は消さない（「60kg」だと 60kg 以下と読める。旧 作業12 から・作業8 2026-12-27）
            wt = f'{float(m.group(1)):g}kg' + ('未満' + ('級' if m.group(3) == '級' else '') if m.group(2) == '未満' else '') + ('契約' if m.group(3) == '契約' or '契約' in x else '')
            continue
        if x in ('メガトン', '無差別', '無差別契約'):
            wt = wt or (x[:-2] if x.endswith('契約') else x) + '級'
            continue
        if x in ('契約体重', 'キャッチウェイト', '契約'):
            wt = wt or '契約体重'
            continue
        rule.append(x)
    rule = [x.replace('\x01', ' ').replace('\x02', '・') for x in rule]
    rule = [re.sub(r'[(（]\s*$', '', x) if x.count('(') + x.count('（') > x.count(')') + x.count('）') else x for x in rule]   # 「異種格闘技戦(3分10R)」の分・R を外した残り
    # 「RIZIN MMA特別ルール：5分2R」「ビギナー修斗ワンマッチ: 3分2R」の分・R を外した残りの「:」（RIZIN 57・アマ修斗 147試合など。作業5 2026-12-25）
    rule = [re.sub(r'\s*[:：]+$', '', x.strip()).strip() for x in rule]
    rule = [_paren_bal(x) for x in rule]
    rule = [x for x in rule if x and not _ROUTINE.match(x) and not re.fullmatch(r'第?\d+試合', x)]
    # 前の区切りの終わりと同じ言葉だけの区切り（「Aクラスルールトーナメント・トーナメント」「異種格闘技戦・格闘技戦」「BATTLE of KHAOS・KHAOS」。33試合）は外す（作業5 2026-12-26）
    rule = [x for i, x in enumerate(rule) if not (i and len(x) >= 2 and rule[i - 1] != x and rule[i - 1].endswith(x))]
    out = wt
    if rule:
        out = (out + '・' if out else '') + '・'.join(dict.fromkeys(rule))
    # かっこの中の「・」が区切りの「・」と並んだ「サドンデスマッチ・・延長2R」（全日本キック 2003〜04年など 57試合）は1つに（作業5 2026-12-26）
    return re.sub(r'・{2,}', '・', out).strip('・')


def headline(n):
    """記事の見出しが大会名として入ってしまったものか（文章のような名前）。"""
    n = n or ''
    hira = len(re.findall('[ぁ-ん]', n))
    m = re.match(r'^【[^】]*】(.*)$', n)
    if m and len(re.findall('[ぁ-ん]', m.group(1))) > len(m.group(1)) * 0.2:
        return True
    return bool(re.search(r'(?:した|たい|ない|れる|せる|った|ます|だ|か|ろよ|ろう|よう)[！!？?。…]*$', n)
                or ('、' in n and hira > len(n) * 0.2)
                or (not re.search(r'[A-Za-zＡ-Ｚａ-ｚ]', n) and hira > len(n) * 0.3 and len(n) > 8))

if __name__ == '__main__':
    for x in ['判定3-0', '判定（3-0）', '判定 3-0', '判定3－0', '判定(3-0)', '判定 3-0(梅田20-19 鶴和20-19 小池20-19)',
              '判定3-0 （30-28/30-28/30-28）', '判定0-3 (20-17 x3)', '判定:3-0 30-27 30-27 29-28', '判定3-0 ※30-27、30-27、30-27',
              '延長判定 0-1', '判定 ドロー', '判定2-1 (19-19 x3, マスト2名岩見)', '判定', 'ドロー 判定1-0', '判定 （２－１）']:
        print(f'{x!r:45} → {tidy(x)!r}')


def time(t):
    """試合時間の書き方をそろえる：「2分43秒」→「2:43」、「32秒」→「0:32」、「6：15」→「6:15」、「1:29 of round 1.」→「1:29」、「N/A」→ 空。
    それ以外（「終了時」など）はそのまま。"""
    s = unicodedata.normalize('NFKC', str(t or '')).strip()
    if re.fullmatch(r'(?i)n/?a', s):
        return ''
    m = re.fullmatch(r'(?i)(\d{1,2}:\d\d) of round \d+\.?', s)
    if m:
        return m.group(1)
    m = re.fullmatch(r'(\d{1,2})\s*分\s*(\d{1,2})\s*秒', s)
    if m and int(m.group(2)) < 60:
        return f'{int(m.group(1))}:{int(m.group(2)):02d}'
    m = re.fullmatch(r'(\d{1,2})\s*秒', s)
    if m and int(m.group(1)) < 60:
        return f'0:{int(m.group(1)):02d}'
    m = re.fullmatch(r'(\d{1,2})\s*分', s)
    if m:
        return f'{int(m.group(1))}:00'
    if re.fullmatch(r'\d{1,2}:\d\d', s):
        return re.sub(r'^0(?=\d:)', '', s)   # 「02:17」→「2:17」（修斗公式の書き方）
    m = re.fullmatch(r'(\d{1,2})[.;](\d\d)', s)            # 「3.03」「5;00」→「3:03」「5:00」（区切りがピリオド・セミコロンになっているもの）
    if m and int(m.group(2)) < 60:
        return f'{int(m.group(1))}:{m.group(2)}'
    return str(t or '').strip()


_RT = re.compile(r'(?:(\d)\s*R\s*)?(\d{1,2})\s*分\s*(\d{1,2})\s*秒|(\d)\s*R\s*(\d{1,2}):(\d\d)')
_RT_S = re.compile(r'(?:(\d)\s*R\s*)?(?<![\d.])(\d{1,2})\s*秒')        # 秒だけ（「27秒」「1R26秒」）
_RT_M = re.compile(r'(?:(\d)\s*R\s*)?(?<![\d.])(\d{1,2})\s*分(?!\s*\d)')   # 分だけ（「1分」「1R2分」）


def split_rt(m, rnd, tm):
    """決まり手の欄に書かれたラウンド・時間（「KO　1R 1分20秒 ※右フック」「TKO（2R1分12秒）」）を、ラウンド・時間の欄に移す。
    KO・TKO・一本で始まり、時間が1つだけ書かれているときだけ。欄にすでに別の値があるときは触らない。"""
    t = unicodedata.normalize('NFKC', m or '').strip()
    t = re.sub(r'(\d)\s+(秒)', r'\1\2', t)                    # 「1分13 秒」
    q0 = re.match(r'^(\d)\s*R\s*(\d{1,2})\s*秒\s*(?=T?KO)', t)           # 「5R41秒 KO」「1R 37秒KO」「3R 24秒 KO」（作業B 14回目）
    if q0:
        t = f'{q0[1]}R0分{int(q0[2]):02d}秒 ' + t[q0.end():]
        t = re.sub(r'^(\dR)0分(\d\d)秒', r'\g<1>0:\2', t)
    q = re.match(r'^(\d)\s*R\s*(\d{1,2})\s*[:：;\'’"”]\s*(\d\d)\s*[”"\'’]*\s*', t)    # 「1R 1：38 （ TKO　負傷棄権）」「2R 1’33” KO」
    if q:
        t = t[q.end():].strip() + f' {q.group(1)}R{int(q.group(2))}分{q.group(3)}秒'
        mm = re.match(r'^[（(]\s*(.+?)\s*[)）](.*)$', t)
        if mm:
            t = mm.group(1) + mm.group(2)
    else:
        q2 = re.match(r'^(\d)\s*R\s+(?=(?:KO|TKO)$)', t)                     # 「2R KO」（ラウンドだけ）
        if q2 and (not str(rnd or '').strip() or str(rnd).strip() == q2.group(1)):
            return t[q2.end():], q2.group(1), tm
    lead = re.match(r'^(?:(\d)\s*R\s*)?\d{1,2}\s*分\s*\d{1,2}\s*秒\s*[、,]?\s*', t)   # 「3分4秒、三角絞め」「0分28秒 TKO」のように時間が先
    if lead and not re.match(r'^(?:KO|TKO|一本)(?![A-Za-z])', t):
        after = tidy(re.sub(r'^ドクターストップ\s*TKO$', 'TKO（ドクターストップ）', t[lead.end():].strip()))
        if not re.match(r'^(?:KO|TKO|一本)(?![A-Za-z])', after or ''):
            return m, rnd, tm
        t = after + ' ' + t[:lead.end()].strip(' 、,')
    if not re.match(r'^(?:KO|TKO|一本)(?![A-Za-z])', t):
        return m, rnd, tm
    found = list(_RT.finditer(t))
    if not found and not re.search(r'延長|ラウンド', t):              # 「KO 27秒」「TKO（31秒）」「KO 1分」「TKO（2分）」（秒だけ・分だけ）
        found = list(_RT_S.finditer(t)) if '分' not in t else list(_RT_M.finditer(t)) if '秒' not in t else []
        if len(found) == 1:
            f = found[0]
            r, mm, ss = f.group(1), (f.group(2) if f.re is _RT_M else '0'), (f.group(2) if f.re is _RT_S else '0')
            found = [f]
        else:
            found = []
    else:
        f = None
    if len(found) != 1:
        return m, rnd, tm
    f = found[0]
    if f.re is _RT_S or f.re is _RT_M:
        pass
    elif f.group(2) is not None:
        r, mm, ss = f.group(1), f.group(2), f.group(3)
    else:
        r, mm, ss = f.group(4), f.group(5), f.group(6)
    if int(ss) >= 60:
        return m, rnd, tm
    nt = f'{int(mm)}:{int(ss):02d}'
    rnd0, tm0 = str(rnd or '').strip(), time(tm)
    if (r and rnd0 and rnd0 != r) or (tm0 and tm0 != nt):
        return m, rnd, tm
    rest = (t[:f.start()] + ' ' + t[f.end():]).strip()
    rest = re.sub(r'[（(]\s*[※、,]?\s*[)）]', '', rest)           # 「TKO（）」のように空になったかっこ
    rest = re.sub(r'[（(]\s*[※、,]\s*', '（', rest)
    rest = re.sub(r'\s+', ' ', rest).strip()
    if re.search(r'\d+\s*-\s*\d+|分|秒|時間', rest):   # 採点などほかの数字・時間の言葉が残るものは触らない
        return m, rnd, tm
    rest = re.sub(r'^(KO|TKO)\s*※\s*(.+)$', r'\1（\2）', rest)
    return rest, (r or rnd0), nt



# 海外の記録サイトの決まり手の（ ）の中の英語（「TKO（Punches）」「KO（Head Kick and Punches）」など）を日本語にする。
# 中身が全部この表の言葉（and・, でつないだもの）のときだけ直し、知らない言葉が1つでもあればそのまま（2026-12-07）
_EN_BODY = {
    'punches': 'パンチ', 'punch': 'パンチ', 'knee': '膝蹴り', 'knees': '膝蹴り', 'head kick': 'ハイキック', 'head kicks': 'ハイキック',
    'body kick': 'ボディキック', 'body kicks': 'ボディキック', 'kick to the body': 'ボディキック', 'kicks to the body': 'ボディキック',
    'knee to the body': 'ボディへの膝蹴り', 'knees to the body': 'ボディへの膝蹴り', 'punch to the body': 'ボディへのパンチ',
    'punches to the body': 'ボディへのパンチ', 'elbow': 'ヒジ', 'elbows': 'ヒジ', 'slam': 'スラム', 'soccer kick': 'サッカーボールキック',
    'soccer kicks': 'サッカーボールキック', 'flying knee': '飛び膝蹴り', 'leg kick': 'ローキック', 'leg kicks': 'ローキック',
    'stomp': '踏みつけ', 'stomps': '踏みつけ', 'spinning backfist': 'バックハンドブロー', 'corner stoppage': 'コーナーストップ',
    'doctor stoppage': 'ドクターストップ', 'retirement': '棄権', 'injury': '負傷', 'cut': 'カット',
    'shoulder injury': '肩の負傷', 'foot injury': '足の負傷', 'knee injury': '膝の負傷', 'arm injury': '腕の負傷', 'leg injury': '脚の負傷',
    'elbow injury': '肘の負傷', 'finger injury': '指の負傷',   # PRIDE THE BEST Vol.1 今村 vs ジョー・サン など（作業15）
    'submission to punches': 'パンチでタップ', 'submission to elbows': 'ヒジでタップ', 'submission to strikes': '打撃でタップ',
    'armbar': '腕ひしぎ十字固め', 'guillotine choke': 'ギロチンチョーク', 'kimura': 'キムラ', 'heel hook': 'ヒールホールド',
    'kneebar': '膝十字固め', 'arm-triangle choke': '肩固め', 'arm triangle choke': '肩固め', 'keylock': 'キーロック',
    'achilles lock': 'アキレス腱固め', 'ankle lock': 'アンクルホールド', 'toe hold': 'トーホールド', 'neck crank': 'ネッククランク',
    'leg scissor choke': 'レッグシザースチョーク', 'smother': 'スマザーチョーク', 'smother choke': 'スマザーチョーク', 'shoulder choke': 'ショルダーチョーク',
    'banana split': 'バナナスプリット', 'right hook': '右フック', 'left hook': '左フック', 'upkick': 'アップキック', 'kicks': 'キック', 'kick': 'キック',
    'suplex': 'スープレックス', 'palm strikes': '掌底', 'palm strike': '掌底', 'eye injury': '目の負傷', 'back injury': '背中の負傷',
    'rib injury': '肋骨の負傷', 'dislocated finger': '指の脱臼', 'exhaustion': '疲労', 'referee stoppage': 'レフェリーストップ',
    'corner threw in the towel': 'セコンドのタオル', 'low blow': 'ローブロー', 'rope escapes': 'ロープエスケープ', 'overturned': '裁定変更',
    'slams': 'スラム', 'spinning back kick': 'バックスピンキック', 'spinning back elbow': 'バックスピンエルボー', 'neck injury': '首の負傷', 'broken hand': '手の骨折',
    'submission to knee to the body': 'ボディへの膝蹴りでタップ', 'submission to slam': 'スラムでタップ', 'submission to soccer kicks': 'サッカーボールキックでタップ',
    # 71回目に足した言葉
    'front kick': '前蹴り', 'front kick to the body': 'ボディへの前蹴り', 'side kick': '横蹴り', 'spinning heel kick': '後ろ回し蹴り',
    'spinning back kick to the body': 'ボディへのバックスピンキック', 'hammerlock': 'ハンマーロック', 'face crank': 'フェイスクランク',
    'ninja choke': 'ニンジャチョーク', 'buggy choke': 'バギーチョーク', 'missed weight': '計量オーバー', 'headbutts': '頭突き', 'headbutt': '頭突き',
    'accidental clash of heads': '偶然のバッティング', 'accidental headbutt': '偶然のバッティング', 'accidental groin kick': '偶然の金的への蹴り',
    'accidental eye poke': '偶然の目への攻撃', 'eye poke': '目への攻撃', 'kicking downed opponent': 'ダウンした相手への蹴り',
    'kick to head of grounded fighter': 'グラウンドの相手の頭への蹴り', 'submission to punch': 'パンチでタップ', 'submission to elbow': 'ヒジでタップ',
    'submission to knees': '膝蹴りでタップ', 'submission to knee': '膝蹴りでタップ', 'submission to kicks': 'キックでタップ',
    'body punch': 'ボディへのパンチ', 'knee to the head': '頭への膝蹴り', 'knees to the head': '頭への膝蹴り', 'spinning back fist': 'バックハンドブロー',
    'superman punch': 'スーパーマンパンチ', 'uppercut': 'アッパー', 'straight right': '右ストレート', 'straight left': '左ストレート',
    'flying armbar': '飛びつき腕十字', 'omoplata': 'オモプラッタ', 'gogoplata': 'ゴゴプラッタ', 'americana': 'アメリカーナ', 'twister': 'ツイスター',
    'calf slicer': 'カーフスライサー', 'bicep slicer': 'バイセップスライサー', 'north-south choke': 'ノーススーチョーク', "d'arce choke": 'ダースチョーク',
    'anaconda choke': 'アナコンダチョーク', 'peruvian necktie': 'ペルビアンネクタイ', 'ezekiel choke': 'エゼキエルチョーク', 'von flue choke': 'フォンフルーチョーク',
    'brabo choke': 'ブラボーチョーク', 'wristlock': 'リストロック', 'shoulder lock': 'ショルダーロック', 'verbal submission': '口頭でのギブアップ',
    'suplexes': 'スープレックス', 'armlock': 'アームロック', 'front choke': 'フロントチョーク', 'japanese necktie': 'ジャパニーズネクタイ',
    'elbows to back of head': '後頭部へのヒジ', 'punches to back of head': '後頭部へのパンチ', 'accidental knee to groin': '偶然の金的への膝蹴り',
    'accidental injury': '偶然の負傷',
}


def _en_body(m):
    def rep(x):
        parts = [p.strip().lower() for p in re.split(r'\s+and\s+|\s*,\s*', x.group(1).strip())]
        if parts and all(p in _EN_BODY for p in parts):
            return '（' + '&'.join(dict.fromkeys(_EN_BODY[p] for p in parts)) + '）'
        return x.group(0)
    return re.sub(r"（([A-Za-z][A-Za-z ,'\-]*)）", rep, m or '')


def _result_note(m):
    """決まり手の欄に混ざった「○○が王者に」「2度目の防衛に成功」「（1R）」を外す（作業E 10回目）"""
    if '※' in (m or ''):
        return m
    m = re.sub(r'(?<=[ァ-ヶー一-龥ぁ-ん])(?:[、。\s][^（()）、。\s]{1,20}|\s*\([^（()）、。]{1,20})(?:選手)?が[^（()）、。]{0,30}(?:王者に|防衛に成功|初?防衛)\)?(?=[）)]$)', '', m)
    m = re.sub(r'^(T?KO|一本|反則|負傷判定\d-\d|判定\d-\d)\s*[（(](?:[^（()）、。]*が[^（()）]*(?:王者に|防衛に成功。?|初?防衛)|勝利)[)）]$', r'\1', m)
    m = re.sub(r'グラウンドのパンチアウト', 'グラウンドのパンチ', m)
    m = re.sub(r'^(T?KO|一本)[（(\s]\s*([^（()）]+)[（(]\dR[)）][)）]?$', r'\1（\2）', m)
    return re.sub(r'^(判定\d-\d)\s*マスト判定により\S+が勝利$', r'\1（マスト判定）', m)


_SHAPE = [
    # 「左ハイキック→KO勝ち」「膝蹴り→5ノックダウン→TKO勝ち」「左膝蹴り→ノックアウト勝ち」（UWF 系の記事）→「KO（左ハイキック）」「TKO（膝蹴り→5ノックダウン）」
    (r'^([^→].*?)→(?:ノックアウト|KO)(?:勝ち)?$', r'KO（\1）'),
    (r'^([^→].*?)→TKO(?:勝ち)?$', r'TKO（\1）'),
    (r'^(?:ノックアウト|KO)勝ち$', 'KO'), (r'^TKO勝ち$', 'TKO'),
    (r'^([^→].*?)→反則勝ち$', r'反則（\1）'),
    (r'^反則(?:勝ち|失格|負け)$', '反則'), (r'^反則(?:勝ち|失格|負け)\s*（(.+)）$', r'反則（\1）'), (r'^反則失格\s+(\S+)$', r'反則（\1）'),
    (r'^(?:時間切れ)?判定勝ち$', '判定'),
    (r'^判定無し', '判定なし'), (r'^勝敗無し', '勝敗なし'),
    # 判定の形（「3-0判定」「延長R 判定3-0」「延長 判定」「R判定3-0」「判定3-0(30:27)×3」「判定20-18 20-18 20-18」）
    (r'^(\d-\d)\s*判定$', r'判定\1'),
    (r'^延長R?(?:終了)?\s*判定(\d-\d|$)', r'延長判定\1'), (r'^R判定(\d-\d)$', r'判定\1'),
    (r'^本戦\s*判定$', '判定'), (r'^本戦\s*(T?KO)$', r'\1'), (r'^本戦\s*(T?KO)\s+(\S+)$', r'\1（\2）'),
    (r'^レフリー判定', 'レフェリー判定'),
    (r'^(判定\d-\d)[(（](\d+)[:：-](\d+)[)）]\s*[×x]\s*3$', r'\1（\2-\3・\2-\3・\2-\3）'),
]


def _shape(m):
    """UWF 系・キックの記事に残っていた書き方を、ほかの試合と同じ形にする（作業B 11回目）。意味は変えない"""
    for a, b in _SHAPE:
        r = re.sub(a, b, m)
        if r != m:
            return r
    v = re.fullmatch(r'判定((?:\s*\d{2}-\d{2}){3})', m)   # 3人の採点だけで票の数が無いもの：3人とも同じ向きなら 3-0
    if v:
        sc = [tuple(map(int, x.split('-'))) for x in v.group(1).split()]
        if all(x > y for x, y in sc) or all(x < y for x, y in sc):
            return '判定3-0（' + '・'.join(f'{max(x)}-{min(x)}' for x in sc) + '）'
        # 割れた採点（「判定 20-19 19-20 20-19」→「判定2-1（20-19・19-20・20-19）」、「判定 20-18 20-18 20-20」→「判定2-0（…）」）。
        # 先に書いてある側が多く取ったときだけ（勝った側が先にそろえてあるとき）。作業5 2027-01-01 53回目
        hi, lo = sum(x > y for x, y in sc), sum(x < y for x, y in sc)
        if hi >= 2 and hi > lo:
            return f'判定{hi}-{lo}（' + '・'.join(f'{x}-{y}' for x, y in sc) + '）'
    return m


# 出典の書きくずれ・取り込みの切れ残り（118回目）。左の形なら右にしてから、いつもの直しに渡す
_BROKEN = [(re.compile(a), b) for a, b in (
    (r'^(N/A|N（A）|なし|記載なし|決着記載なし|勝利|【|フルタイム|不明|まで判定|K\.O\s*1\S?|Tournament Championship.*)$', ''),
    (r'^[分秒]\s*(?=(?:T?KO|SUB))', ''),                                  # 「2分9秒 …」の切れ残り「分 SUB(タップアウト:RNC)」
    (r'^SUB\s*[(（]\s*タップアウト\s*[:：]\s*(.+?)[)）]$', r'一本（\1）'),
    (r'TK0', 'TKO'),                                                    # ゼロ
    (r"^\d+R\s+T?KO\s*\d+'\d+[\"”]$", 'TKO'),
    (r"^\d+R\s+TKO\s*\d+'\d+[\"”]\s.*$", 'TKO'),
    (r"^\d+R\s+\d+['’]\d+[\"”]\s*(T?KO)$", r'\1'),
    (r'^\d+R\s+\d+分\d+秒\s*(.+?)(T?KO)$', r'\2（\1）'),                # 「3R 1分59秒 ワンツーストレートTKO」
    (r'^(T?KO)\s+(\S+)\s+(\d)ノックダウン$', r'\1（\3ノックダウン：\2）'),
    (r'^(T?KO)\s+(グラウンドのパンチ)$', r'\1（\2）'),
    (r'^((?:左|右|グラウンドの|スタンドの)?(?:パンチ|フック|ストレート|ハイキック|ミドルキック|ローキック)(?:連打)?)(T?KO)$', r'\2（\1）'),
    (r'^(.+?)→TKO\(レフェリーストップ\)$', r'TKO（\1）'),
    (r'\s*\[(?:決勝|Gfc[^\]]*)\]$', ''),                               # 決まり手のあとのタイトル戦の名前
    (r'^終了時?\s*(?=(T?KO|無効試合))', ''),
    (r'^終了時?（ドクターストップ）$', 'TKO（ドクターストップ）'),
    (r'^終了判定\((\d-\d)\)$', r'判定\1'),
    (r'^判(?=\d-\d)', '判定'),
    (r'^\dR判定\s*[（(]?(\d{1,2}-\d{1,2})[)）]?$', r'判定\1'),
    (r'^5R判定勝ち$', '判定'),
    (r'^延長-R判定', '延長判定'),
    (r'^延長判定判定(\d-\d).*$', r'延長判定\1'),
    (r'^再延長R(?:終了)?\s*判定', '再延長判定'),
    (r'^CHOI KANG JU 判定', '判定'),
    (r'^Decision\s*ポイント', 'ポイント'),
    (r'^(?:DQ|Disqualification)$', '失格'),
    (r'^DQ（(.+)）$', r'失格（\1）'),
    (r'エキジビジョン|エキシビジョン', 'エキシビション'),
    # 英語と日本語の混ざった技の名前・決まり手の頭に残ったラウンドと時間（作業B 14回目）
    (r'^一本（三角絞め\s+(?:Armbar|armbar)）$', '一本（三角腕十字）'),
    (r'^一本（(?:Inverted|Reverse)\s+三角絞め）$', '一本（逆三角絞め）'),
    (r'^一本（Inverted Heel Hook）$', '一本（内ヒールフック）'),
    (r'^一本（Bulldog Choke）$', '一本（ブルドッグチョーク）'),
    # 海外の記録サイトの大会の英語のまま残った決まり手（作業5 2026-12-26）
    (r'^DQ\s*[(（](.+?)[)）]$', r'失格（\1）'),
    (r'（Illegal Elbows?）$', '（反則の肘打ち）'), (r'（Illegal Knees?）$', '（反則の膝蹴り）'), (r'（Illegal Soccer Kicks?）$', '（反則のサッカーボールキック）'),
    (r'（Kick to Head of Grounded Fighter）$', '（グラウンドの相手の頭への蹴り）'), (r'（Ankle Injury）$', '（足首の負傷）'),
    (r'（Knee and Flying Head Kick）$', '（膝蹴りと飛びハイキック）'), (r'（Flying Switch Kick and Punches）$', '（飛びスイッチキックとパンチ）'),
    (r'^一本（Double Keylock）$', '一本（ダブルリストロック）'),
    # 作業2 の一覧（data/team/work/method_english_from_sagyo2.tsv）と、ビルドのあとに残った英語の技の名前（作業5 2026-12-26）
    (r'^一本（Choke）$', '一本（チョーク）'), (r'^一本（Side[- ]Naked Choke）$', '一本（サイドネイキッドチョーク）'), (r'^一本（Lapel Choke）$', '一本（襟絞め）'),
    (r'^一本（Crucifix）$', '一本（クルスフィックス）'), (r'^一本（Strikes）$', '一本（打撃によるタップ）'), (r'^一本（Chin in the Eye）$', '一本（顎で目を圧迫）'),
    (r'^一本（Inverted 三角絞め Kimura）$', '一本（逆三角絞めからのキムラ）'), (r'^一本（Mounted 三角絞め Keylock）$', '一本（マウント三角絞めからのキーロック）'),
    (r'^一本（Inverted 三角絞め Armbar）$', '一本（逆三角絞めからの腕十字）'),
    (r'^TKO（Points）$', 'TKO（ポイント）'), (r'^TKO（RSC）$', 'TKO（レフェリーストップ）'),
    (r'（Illegal Low Blow）$', '（反則のローブロー）'), (r'（Accidental Eye[- ]Poke）$', '（偶然のサミング）'),
    (r'^TKO（[12]R\d+[′\'’]\d+[′″”"]*(\S+)）$', r'TKO（\1）'),
    (r'^△\s*ドロー$', '引き分け'),
    # 決まり手の欄の頭に残ったラウンド・時間、かっこで始まるもの、「○○によるTKO」など（作業A 122回目）
    (r'^(判定\d-\d)\s*(?:Ref|Ｒｅｆ)[:：].*$', r'\1'),
    (r'^\d+[RＲ]\s*(?:\d+\s*[分:：\'’‘]\s*\d+\s*(?:秒|["”“])?)?\s*((?:負傷|テクニカル|マスト)?判定\s*\d\s*-\s*\d)(?:\s*Ref[:：].*)?$', r'\1'),
    (r'^\d+R(?:終了)?\s*(?:判定\s*引き分け|引き分け|ドロー)(?:\s*\d者とも(\d+-\d+))?$', '引き分け'),
    (r'^\d+R\s*(?:判定)\s*ドロー\s*[（(](\d-\d)[)）]$', r'引き分け（判定\1）'),
    (r'^(?:\d+R(?:終了)?|\d+分時間切れ|\d-\d)\s*判定勝ち$', '判定'),
    (r'^\d+R\s*終了\s*[（(]?勝敗[な無]し[)）]?$', '勝敗なし'),
    (r'^(一本|T?KO)（\d{1,2}秒\s*(?=[^\d）])', r'\1（'),
    (r'^TKO（[（）]+$', 'TKO'),
    (r'^\d+R終了\s*TKO（(.+?)(?:により)?）$', r'TKO（\1）'),
    (r'^-(?=判定\d-\d$)', ''),
    (r'^（((?:[^（）]*)不戦[勝敗](?:[^（）]*))）$', r'不戦勝（\1）'),
    (r'^不戦勝（(.+?)による不戦勝）$', r'不戦勝（\1）'),
    (r'^不戦勝（[^（）※]*不戦勝\s*[※]?\s*(.*?)）$', lambda x: f'不戦勝（{x[1]}）' if x[1] else '不戦勝'),
    (r'^（ドクターストップ(?:\s+([^（）]+))?）$', lambda x: 'TKO（ドクターストップ' + (f'・{x[1]}' if x[1] else '') + '）'),
    (r'^（ドロップアウト）$', 'ドロップアウト'),
    (r'^ローブローによる反則$', '反則（ローブロー）'), (r'^スラムによる反則$', '反則（スラム）'),
    (r'^(?:(有効打)による)?ドクターストップ(?:による)?(?:TKO)?$', lambda x: 'TKO（ドクターストップ' + (f'：{x[1]}' if x[1] else '') + '）'),
    (r'^セコンドのタオルによるTKO$', 'TKO（セコンドのタオル）'),
    (r'^掌打によるKO$', 'KO（掌打）'),
    (r'^\d+秒\s*(?=T?KO$)', ''), (r'^\d+\s*分\s*(?=T?KO)', ''),
    # 英語のまま残っていた反則・裁定・延長判定と、頭にラウンドと時間が付いた「続行不可能」、技の名前だけの一本（作業1 2026-12-21）
    (r'^Disqualification \(Low Blows?\)$', '失格（ローブロー）'), (r'^Disqualification \(Groin Kick\)$', '失格（金的への蹴り）'),
    (r'^Disqualification \(Illegal Knees?\)$', '失格（反則の膝蹴り）'), (r'^Disqualification \(Punches After Bell\)$', '失格（ゴング後のパンチ）'),
    (r'^(?:ND|No Decision)\s*[(-]\s*(?:Decision )?Overturned by (NSAC|CSAC)\)?$', r'無効試合（\1 の裁定で変更）'),
    (r'^Decision \(Overturned by Promoter\)$', '判定（主催者の裁定で変更）'),
    (r'^Ext\.R Decision \(Split\)$', '延長判定2-1'), (r'^Ext\.R Decision$', '延長判定'),
    (r'^[1-9]R\s*\d+[\'’]\s*\d+["”]\s*(?=(?:試合)?続行不|ローブローにより続行)', ''),
    (r'^(?:キムラ|腕絡み|ブルドッグニーバー|股裂き)$', lambda x: f'一本（{x[0]}）'), (r'^洗濯(?:ばさみ|挟み)$', '一本（洗濯ばさみ）'),
    (r'^(?:not stated|-)$', ''),
    (r'^(?:\d+[RＲ]\s*)?\d+\s*[分\'’‘]\s*\d+\s*(?:秒|["”“])?$|^\d+[RＲ]\s*\d+\s*秒$', ''),
)]


def tidy(m):
    for a, b in _BROKEN:
        if m and a.search(m.strip()):
            m = a.sub(b, m.strip())
    m = _shape(_result_note(_en_body(_tidy0(m))))
    # 「KO（2DOWN）」「TKO（2Down）」「KO（3D）」「KO（2ダウン）」「KO（2KO）」→「KO（2ノックダウン）」（ダウンの数による KO の書き方をそろえる。2026-12-07）
    m = re.sub(r'^((?:T)?KO)（([1-5])(?:DOWN|Down|down|ダウン|D|KO)）$', r'\1（\2ノックダウン）', m)
    # 「TKO（（ドクターストップ）/目の負傷）」「KO（（左フック）（延長R））」のような二重のかっこを「TKO（ドクターストップ・目の負傷）」に（作業E 9回目）
    m = re.sub(r'^([^（）\s]+)（（([^（）]+)）\s*/?\s*（?([^（）]+)）?）$', r'\1（\2・\3）', m) if '※' not in m else m
    # 「一本（アームバー） ※コーナーストップ」が「一本（（アームバー） ※コーナーストップ）」と二重の（ になるのを戻す
    # →「一本（アームバー）※コーナーストップ」（79回目）
    m = re.sub(r'^([^（）\s]+)（（([^（）]+)）\s*※\s*([^（）]+)）$', r'\1（\2）※\3', m)
    # 新極真会の PDF の「合わせ一本（技）中段突き技中段突き」（技ありの2つを続けて書いたもの）→「合わせ一本（中段突きの技あり・中段突きの技あり）」（作業5 2026-12-26）
    m = re.sub(r'^合わせ一本（技）([^（）技]+)技([^（）技]+)$', r'合わせ一本（\1の技あり・\2の技あり）', m or '') if m else m
    # 「ノーコンテスト（ノーコンテスト）」のように、かっこの中が外と同じもの（作業5 2026-12-26）
    m = re.sub(r'^([^（）\s]+)（\1）$', r'\1', m or '') if m else m
    m = re.sub(r'（([^（）]+)（\1））', r'（\1）', m) if m else m   # 「一本（RNC（RNC））」→「一本（RNC）」
    m = re.sub(r'（[?？]([^（）?？]+)[?？]）', r'（\1）', m) if m else m   # 「KO（?レフェリーストップ?）」（出典の字化けの「?」）
    m = re.sub(r'（[・･、]+(?=[^）])', '（', m) if m else m   # 「TKO（・パンチ）」「一本（、RNC）」のかっこの頭の「・」「、」（作業5 2026-12-31）
    m = re.sub(r'(?<=[^（])[・･、]+）', '）', m) if m else m   # 「一本（RNC、）」のかっこの終わりの「、」
    # アマ修斗の結果の表の欄の字が残った「TKO（s  スタンドのパンチ）」「KO（s  KO ミドルキック）」→「TKO（スタンドのパンチ）」「KO（ミドルキック）」、
    # かっこの中の2つ以上の空白「反則（失格  スラム）」→「反則（失格・スラム）」（作業5 2027-01-01）
    m = re.sub(r'^((?:T)?KO)（s\s+(?:(?:T)?KO\s+)?', r'\1（', m) if m else m
    m = re.sub(r'（([^（）]*?\S)\s{2,}(\S[^（）]*)）', r'（\1・\2）', m) if m else m
    # 全体が1つのかっこだけのもの「（レフェリーストップ 肩固め）」「（ペナルティ差）」→ かっこを外す。「レフェリーストップ 技」は「レフェリーストップ（技）」（作業5 2027-01-01）
    if m and re.fullmatch(r'[（(][^（）()]*[^\d\s\-－（）()][^（）()]*[）)]', m):
        m = m[1:-1].strip()
        m = re.sub(r'^レフェリーストップ\s+(\S.*)$', r'レフェリーストップ（\1）', m)
    # かっこの片方だけのもの（「TKO（（鼻骨骨折）」「一本（0-1(三岡:ダースチョーク一本）」。15試合。作業5 2026-12-26）
    if m and m.count('（') + m.count('(') != m.count('）') + m.count(')'):
        m2 = m.replace('（（', '（', 1) if m.count('（') > m.count('）') else m.replace('））', '）', 1) if m.count('）') > m.count('（') else m
        m = m2 if m2.count('（') + m2.count('(') == m2.count('）') + m2.count(')') else _paren_bal(m)
    return m


def winner_first_scores(t):
    """判定の票の数（勝った側が先）のあとの、ジャッジごとの採点も勝った側を先に（「延長判定（3-0 9:10/9:10/9:10）」→「（3-0 10:9/10:9/10:9）」、
    「判定3-0（18-20・18-20・18-20）」→「（20-18・…）」。Krush・修斗など 約45試合。作業5 2026-12-26）。
    負けた側が多く取った採点の数が勝ちの票の数と同じときだけ、全部の組を入れ替える（勝った側の票と合わないものは触らない）。"""
    x = re.match(r'^((?:延長|再延長|負傷|本戦|テクニカル)?判定)\s*([（(]?)\s*(\d)\s*[-－]\s*(\d)', t or '')
    if not x:
        return t
    flip = int(x[3]) < int(x[4])   # 票の数も負けた側が先（「判定0-3（28-29・28-29・28-29）」。勝者は別の出典で確かめてある前提の段なので、両方を入れ替える）
    head, rest = t[:x.end()], t[x.end():]
    if flip:
        head = t[:x.start(3)] + x[4] + t[x.end(3):x.start(4)] + x[3]
    pr = list(re.finditer(r'(?<![\d.])(\d{1,3}(?:\.\d)?)\s*([-:－])\s*(\d{1,3}(?:\.\d)?)(?![\d.])', rest))
    if len(pr) < 2:
        return t
    lo = sum(1 for p in pr if float(p[1]) < float(p[3]))
    hi = sum(1 for p in pr if float(p[1]) > float(p[3]))
    # 引き分けの採点（19-19・マスト）がまざる形（「判定3-0（18-20・19-19・19-19）」DEEP・KROSS×OVER など）は、差のある採点が全部負けた側なら入れ替える。
    # 本戦・延長の2つの判定が書いてある形（「延長判定3-0（本戦判定0-1(19-20、…)）」）は触らない（作業5 2027-01-01 53回目）
    allloser = (hi == 0 and lo >= 1 and not flip and int(x[3]) > int(x[4]) and '判定' not in rest and '本戦' not in rest)
    if (lo, hi) != ((int(x[4]), int(x[3])) if flip else (int(x[3]), int(x[4]))) and not allloser:
        return t
    out, last = [], 0
    for p in pr:
        out.append(rest[last:p.start()] + p[3] + p[2] + p[1])
        last = p.end()
    return head + ''.join(out) + rest[last:]


_JS_ONE = r'(?:([A-CＡ-Ｃ])\s*[:：]\s*|([ぁ-んァ-ヶ一-龥々ー]{1,6})(?=\d))?(\d{1,3})\s*[-－:：]\s*(\d{1,3})(?!\d)'
_JS_LIST = re.compile(r'^\s*' + _JS_ONE + r'(?:\s*(?:[,，、/／・.]|\s)\s*' + _JS_ONE + r'){1,4}\s*[.．]?\s*$')


def _js_items(body):
    """「30-28,30-29,30-27」「A:20-18 B:20-18 C:20-18」「30:26 30:26 30:27」「岩永30-29/中川30-30/井上30-29」「30-27.29-28.29-28.」を
    [('', 30, 28), …] に。ジャッジの頭文字 A・B・C は外し、名前は残す。小数の採点・ほかの言葉があれば None"""
    if not _JS_LIST.match(body):
        return None
    return [(x[2] or '', int(x[3]), int(x[4])) for x in re.finditer(_JS_ONE, body)]


def paren_shape(m):
    """決まり手の半角かっこを全角に（「反則勝ち(金的)」→「反則勝ち（金的）」「判定3-0 (30-28,30-28,30-27.5)」→「判定3-0（30-28・30-28・30-27.5）」。約40試合。作業5 2027-01-02 61回目）。
    減点の「ポイント 0-(-1)」のようにかっこが負の数のもの・かっこの数が合わないものは触らない"""
    t = str(m or '')
    if '(' not in t or '(-' in t or t.count('(') != t.count(')'):
        return m
    t = re.sub(r'（\s*\(([^()（）]*)\)\s*）', r'（\1）', t)   # 「一本（(判定42-42)）」の二重のかっこ
    t = re.sub(r'\s*\(\s*', '（', t)
    t = re.sub(r'\s*\)', '）', t)
    # 採点のならび「（30-28,30-28,30-27.5）」は「・」で
    t = re.sub(r'（(\d{1,2}(?:\.5)?[-:]\d{1,2}(?:\.5)?(?:[,、]\s*\d{1,2}(?:\.5)?[-:]\d{1,2}(?:\.5)?)+)）',
               lambda x: '（' + '・'.join(re.split(r'[,、]\s*', x[1])) + '）', t)
    return t


def draw_shape(m):
    """引き分けの判定の書き方の揺れをそろえる（作業5 2027-01-02 61回目）：「負傷判定ドロー」→「引き分け（負傷判定）」、
    「引き分け（負傷判定0-0 20:20/20:20/19:19）」→「引き分け（負傷判定0-0・20-20・20-20・19-19）」（ほかの約330試合の「引き分け（判定1-1・29-28・28-29・29-29）」と同じ形）"""
    t = str(m or '')
    if t in ('負傷判定ドロー', '判定ドロー'):
        return '引き分け（' + t[:-3] + '）'
    # 「引き分け（判定・負傷1-1）」（約30試合）→「引き分け（負傷判定1-1）」、「負傷引き分け」→「引き分け（負傷）」（ほかの 19試合と同じ。作業5 62回目）
    x = re.fullmatch(r'引き分け（判定・負傷(\d-\d)）', t)
    if x:
        return f'引き分け（負傷判定{x[1]}）'
    x = re.fullmatch(r'負傷引き分け(?:（(.+)）)?', t)
    if x:
        return '引き分け（負傷' + ('・' + x[1] if x[1] else '') + '）'
    x = re.fullmatch(r'引き分け（((?:負傷|延長)?判定\d-\d)\s+(\d{1,2}):(\d{1,2})/(\d{1,2}):(\d{1,2})/(\d{1,2}):(\d{1,2})）', t)
    if x:
        return f'引き分け（{x[1]}・{x[2]}-{x[3]}・{x[4]}-{x[5]}・{x[6]}-{x[7]}）'
    return m


def judge_shape(m):
    """判定の採点の書き方の揺れを「判定3-0（30-28・30-29・30-27）」の形にそろえる（ビルドの最後の段。作業5 2027-01-01 55回目）。
    「判定3-0 (30-28,30-29,30-27)」「判定3-0（A:20-18 B:20-18 C:20-18）」「判定(30:26 30:26 30:27)」「判定3-0 ※30-27.29-28.29-28.」
    「判定（3-0：29-26、29-27、29-26）」「延長判定（2-1 10:9/9:10/10:9）」（Krush）「判定2－0 ※10－9、10－9、10－10」「判定3-0 ※3者とも20－18」など。
    票の数が無い形は、3人とも同じ向きのときだけ「判定3-0」を足す。マスト・減点・小数の採点などほかの言葉がある形は触らない。"""
    t = str(m or '')
    if '判定' not in t or '.5' in t:
        return m
    x = re.fullmatch(r'((?:延長|再延長|負傷|本戦|テクニカル)?判定)\s*(\d)\s*[-－]\s*(\d)\s*※?\s*(?:三者|3者|３者)(?:とも|共に)\s*(\d{1,2})\s*[-－]\s*(\d{1,2})', t)
    if x:
        return f'{x[1]}{x[2]}-{x[3]}（三者とも{x[4]}-{x[5]}）'
    x = re.fullmatch(r'((?:延長|再延長)判定)\s*(\d)-(\d)\s*※\s*三者とも\s*(\d{1,2})-(\d{1,2})\s*（本戦([\d\-、,・ ]+)）', t)   # LEGEND の延長の採点と本戦の採点（作業5 58回目）
    if x:
        return f'{x[1]}{x[2]}-{x[3]}（三者とも{x[4]}-{x[5]}。本戦' + '・'.join(re.split(r'[、,・ ]+', x[6].strip())) + '）'
    # 合計点だけの「ポイント判定6-11」「ポイント判定0-12」（グラップリング。負けた側から書いてあった2試合）→ 勝った側を先に（ほかの約120試合の「判定30-25」と同じ向き。作業5 59回目）
    x = re.fullmatch(r'((?:ポイント)?判定)(\d{1,3})-(\d{1,3})', t)
    if x and int(x[2]) < int(x[3]) and len(x[2] + x[3]) > 2:
        t = f'{x[1]}{x[3]}-{x[2]}'
        x = re.fullmatch(r'((?:ポイント)?判定)(\d{1,3})-(\d{1,3})', t)
    # 合計点の「判定30-25」「判定10-0」（GCM・KINGDOM・アマ修斗 ほか 約140試合。票の数は 5 までなので、10 以上の数があれば合計点）は、
    # アマ修斗の 約3,500試合の「判定（54-40）」と同じ、かっこつきの形に（作業5 2027-01-02 62回目）
    if x and x[1] == '判定' and max(int(x[2]), int(x[3])) >= 10:
        return f'判定（{x[2]}-{x[3]}）'
    if x:
        return t
    # 「延長2回判定3-0」「延長5回判定」（極真・新極真・SB の昔 約23試合）→ ほかの 約520試合と同じ「延長判定3-0（延長2回）」の形に（作業5 62回目）
    x = re.fullmatch(r'(再?延長)(\d)回(判定)(\d-\d)?', t)
    if x:
        return f'延長判定{x[4] or ""}（{x[1]}{x[2]}回）' if x[1] == '延長' else m
    # 1試合ずつの揺れ（作業5 2027-01-02 58回目）：「テクニカル判定20-17 20-18 20-17」「延長R 判定3－0 ※三者とも10－9」「判定 延長２－１」「レフェリー判定 0-0 adv. 0-0」
    x = re.fullmatch(r'((?:テクニカル|負傷|延長)?判定)\s*(\d{1,2})-(\d{1,2})\s+(\d{1,2})-(\d{1,2})\s+(\d{1,2})-(\d{1,2})', t)
    if x:
        it = [(int(x[i]), int(x[i + 1])) for i in (2, 4, 6)]
        if all(a > b for a, b in it) or all(a < b for a, b in it):
            return f'{x[1]}3-0（' + '・'.join(f'{max(a, b)}-{min(a, b)}' for a, b in it) + '）'
    x = re.fullmatch(r'判定\s*R?延長\s*(\d)-(\d)|判定\s*延長R', t)   # ACCEL「判定R延長3-0」・M-1「判定 延長R」
    if x:
        return f'延長判定{x[1]}-{x[2]}' if x[1] else '延長判定'
    x = re.fullmatch(r'延長R\s*判定\s*(\d)\s*[-－]\s*(\d)\s*※\s*三者とも\s*(\d{1,2})\s*[-－]\s*(\d{1,2})', t)
    if x:
        return f'延長判定{x[1]}-{x[2]}（三者とも{x[3]}-{x[4]}）'
    x = re.fullmatch(r'判定\s*延長\s*([0-9０-９])\s*[-－]\s*([0-9０-９])', t)
    if x:
        z = str.maketrans('０１２３４５６７８９', '0123456789')
        return f'延長判定{x[1].translate(z)}-{x[2].translate(z)}'
    x = re.fullmatch(r'レフェリー判定\s*(\d+-\d+)\s*adv\.\s*(\d+-\d+)', t)
    if x:
        return f'レフェリー判定（ポイント{x[1]}・アドバンテージ{x[2]}）'
    # 小さな揺れ（作業5 2027-01-02 58回目。約10試合）：SB 昔の「延長2回 判定3-0」の空白、KINGDOM の「判定 エキストラポイント 1－0」、大道塾の「延長判定勝ち」
    x = re.fullmatch(r'(延長\d回)\s+(判定(?:\d-\d)?)', t)
    if x:
        return judge_shape(x[1] + x[2])
    x = re.fullmatch(r'判定\s*エキストラポイント\s*(\d)\s*[-－]\s*(\d)', t)
    if x:
        return f'エキストラポイント{x[1]}-{x[2]}'   # KINGDOM のほかの試合の書き方（エキストラポイント1-0）にそろえる
    if t == '延長判定勝ち':
        return '延長判定'
    # 柔術・グラップリングの「レフェリー判定（ポイント 0-0・アドバンテージ 1-1）」「レフェリー判定 ポイント 0-0 アドバンテージ 1-1」「レフェリー判定（P 0-0 / A 1-1）」
    # 「判定（ポイント0-0、アドバンテージ1-0）」→「レフェリー判定（ポイント0-0・アドバンテージ1-1）」の形（数のまわりの空白・区切り・P／A の略だけ。約15試合）
    x = re.fullmatch(r'((?:レフェリー)?判定)\s*[（(]?\s*(?:ポイント|P)\s*(\d+-\d+)\s*(?:[・、,/／]|\s)\s*(?:アドバンテージ|A|adv\.)\s*(\d+-\d+)\s*[)）]?', t)
    if x:
        return f'{x[1]}（ポイント{x[2]}・アドバンテージ{x[3]}）'
    # 柔術の「ポイント0-0・レフェリー判定」（パラエストラ・JBJJF の一部 約24試合）→「レフェリー判定（ポイント0-0）」（作業5 2027-01-02 56回目）
    x = re.fullmatch(r'ポイント\s*(\d+-\d+)\s*[・、]\s*レフェリー判定', t)
    if x:
        return f'レフェリー判定（ポイント{x[1]}）'
    # パンクラス 2000年の「判定（本戦0-2）」（4試合）→「判定2-0（本戦）」（極真の「判定4-0（本戦）」と同じ形。勝った側を先に）
    x = re.fullmatch(r'判定（本戦(\d)-(\d)）', t)
    if x:
        a, b = int(x[1]), int(x[2])
        return f'判定{max(a, b)}-{min(a, b)}（本戦）'
    x = re.fullmatch(r'((?:レフェリー)?判定)\s*[（(]\s*ポイント\s+(\d+-\d+)\s*[)）]', t)
    if x:
        return f'{x[1]}（ポイント{x[2]}）'
    # パンクラス 2000年の「ジャッジ判定（本戦判定3-0）」「本戦判定（0-3(ジャッジ判定)）」「ジャッジ判定（判定3-0）」「ジャッジ判定（3-0）」（同じ決まりの4つの書き方。14試合）
    # →「判定3-0（ジャッジ判定）」。勝った側を先に（この段は勝者のいる試合だけ）
    x = re.fullmatch(r'ジャッジ判定（(?:本戦)?(?:判定)?(\d)-(\d)）|本戦判定（(\d)-(\d)[(（]ジャッジ判定[)）]）', t)
    if x:
        a, b = int(x[1] or x[3]), int(x[2] or x[4])
        return f'判定{max(a, b)}-{min(a, b)}（ジャッジ判定）'
    # 採点のかっこだけ半角の「判定3-0 (20-18・19-19マスト関原)」→「判定3-0（20-18・19-19マスト関原）」（中身はそのまま）
    x = re.fullmatch(r'((?:延長|再延長|負傷|本戦|テクニカル|マスト)?判定\d-\d)\s*\(([^()（）]*\d{1,2}-\d{1,2}[^()（）]*)\)', t)
    if x:
        return judge_shape(f'{x[1]}（{x[2].strip()}）')
    x = re.fullmatch(r'((?:延長|再延長|負傷|本戦|テクニカル)?判定)\s*(?:(\d)\s*[-－]\s*(\d)\s*(?:[(（]\s*(.+?)\s*[)）]|※\s*(.+?))|[(（]\s*(\d)\s*[-－‐]\s*(\d)\s*(?:[：:]|\s)\s*(.+?)\s*[/／]?\s*[)）])', t)
    if x:
        head, v1, v2, body = x[1], x[2] or x[6], x[3] or x[7], x[4] or x[5] or x[8]
        it = _js_items(body)
        if it and len(it) in (3, 5) and ('(' in t or '（' in t or '※' in t or '－' in t):
            return f'{head}{v1}-{v2}（' + '・'.join(f'{n}{a}-{b}' for n, a, b in it) + '）'
        return m
    # もうそろった形で票だけが無い「判定（28-26・28-25・28-25）」は、出典の票と採点が合わないので票を外した行（data/fixes.tsv。作業1 の KROSS×OVER
    # 豪基すぎやま vs 神谷勇輝：BOUTREVIEW「判定0-2(28:26 28:25 28:25)」）。票を作らずにそのまま（作業5 2027-01-02 58回目）
    if re.fullmatch(r'(?:延長|再延長|負傷|本戦|テクニカル)?判定（\d{1,2}-\d{1,2}(?:・\d{1,2}-\d{1,2}){2,4}）', t):
        return m
    x = re.fullmatch(r'((?:延長|再延長|負傷|本戦|テクニカル)?判定)\s*(?:[(（]\s*(.+?)\s*[)）]|(?=[A-C]\s*:)(.+))', t)
    if x:
        it = _js_items(x[2] or x[3])
        if it and len(it) == 3 and (all(a > b for _, a, b in it) or all(a < b for _, a, b in it)):
            return f'{x[1]}3-0（' + '・'.join(f'{n}{max(a, b)}-{min(a, b)}' for n, a, b in it) + '）'
    return m
