"""ジャパンキックボクシング・イノベーション（INNOVATION）公式（kick-innovation.com）の「試合結果」を全部取り込む（2013年から。作業A 125回目）。

読む所：https://kick-innovation.com/result.php?page=年（その年の一覧）と、そこの result_detail.php?id=番号
書く所（mh_* と同じ形：rule の列がルール）：
  data/mh_innovation/    … INNOVATION・KAKUMEI・BORDER・AROUSAL・戦闘甲斐士・岡山ジム主催興行 など（団体 japan_kickboxing_innovation）
  data/mh_inno_tenkaichi/ … 同じ公式に載っている TENKAICHI（団体 tenkaichi_fight）
  data/mh_inno_smashers/  … 同じ公式に載っている SMASHERS のうち、fetchers/smashers.py の記事に無い2014〜2015年の11大会（団体 smashers）
大会の番号はページの番号（178）。

記事の形は年によって違うが、どれも「見出し」→「印 名前（所属／肩書き…）」が2人ぶん →「判定3-0（…）」「1R2分21秒TKO（…）」。印（◎・○ 勝ち、× 負け、△ 引き分け）が名前の前にある。
2015〜2016年の一部は印が無く「勝者 名前」の行がある。勝者は、印か「勝者」の名前だけで決める（推測しない）。どちらも無い試合・不戦勝・エキシビションは入れない。
「試合日」は記事を書いた日のことがある（FIX で直す。これからの大会は、build.py が前後5日の同じ団体の大会と選手名で確かめてまとめる）。

使い方: python3 fetchers/innovation.py [保存したページのフォルダ（id_番号.html。--write が無ければ表示だけ）]
"""
import csv
import glob
import html as H
import os
import re
import sys
import time
import unicodedata
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rise import norm_name   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
SITE = 'https://kick-innovation.com/'
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video', 'rule']
# 「試合日」が記事の日だった大会（同じ大会の別の出典・記事の中の日付で確かめた）と、題名を直す大会
FIX = {'86': {'date': '2016-11-20'}, '96': {'date': '2017-10-15'}, '97': {'date': '2017-11-05'}, '129': {'date': '2020-01-19'},
       '27': {'name': '第164回 SMASHERS'}, '29': {'name': '第165回 SMASHERS 大森大会'}, '42': {'name': '第168回 SMASHERS 山梨大会'},
       '46': {'name': 'SMASHERS Champions Carnival 2014'}, '47': {'name': '第1回 SMASHERS中国大会', 'venue': ''}, '48': {'name': 'SMASHERS 東北大会'}, '53': {'name': '第170回 SMASHERS'},
       '56': {'name': '第172回 SMASHERS ウィングス', 'venue': '埼玉・WINGSキックボクシングジム'}, '57': {'name': '第2回 SMASHERS中国大会'}, '61': {'name': '第174回 SMASHERS', 'date': '2015-06-14'}, '66': {'name': '第3回 SMASHERS中国地区大会'},
       '15': {'name': 'KAKUMEI PURITY ～王道第5弾・真夏の大決戦～'}, '133': {'name': 'CHAMPIONS CARNIVAL 2020'}, '134': {'name': 'CHAMPIONS CARNIVAL 2020'}}
SMASHERS = {'27', '29', '42', '46', '47', '48', '53', '56', '57', '61', '66'}   # 2014〜2015年。ほかの SMASHERS は fetchers/smashers.py（アマチュア大会の記事）で入る
SKIP = {'108'}   # はじめてのガチスパー（非公式戦）。聖域（PCK連闘会）・NJKF との合同興行も、それぞれの団体の取り込みで全部入っているので読まない
SPLIT = {'金城': ('金城雅也', 'エムトーンジム'), '松元翼チーム': ('松元翼', 'チームグラディエーター'), '山本アリーヤ': ('山本アリーヤ・カレ', '総合武術 橋見塾')}   # 空白の位置がずれている行（61）
MK = '○◯〇◎●◉×✕✖☓△▲'
WIN, DRAW = '○◯〇◎◉', '△▲'
RES = re.compile(r'判定|T?KO|反則|失格|ドロー|引き?分|無効|負傷|時間切れ|ノーコンテスト|タオル|^(?:Draw|Darw|DRAW)')
# 所属でないもの（肩書き・体重・読み仮名・都道府県だけ など）
NOGYM = re.compile(r'\d\s*(?:位|kg|戦|勝|歳|才|cm)|級|王者|チャンピオン|王座|優勝|挑戦者|計量|ランカー|団体|JAPAN KICKBOXING INNOVATION|^INNOVATION$|^イノベーション$|^NJKF$|^NKB$|'
                   r'日本キックボクシング連盟|ニュージャパンキックボクシング連盟|ジャパンキックボクシング協会|プロテスト|^(?:日本|アメリカ|タイ|韓国|山梨|埼玉|千葉|東京|茨城|神奈川|群馬)$', re.I)


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(5)
    return ''


def z(s):
    s = unicodedata.normalize('NFKC', re.sub(r'[①-⑳]', ' ', H.unescape(s or '')).replace('⚪︎', '○').replace('⚪', '○'))
    s = re.sub(r'(?<=\d)\s*[‐‑‒–—―ー−ｰ-]\s*(?=\d)', '-', s)
    return re.sub(r'\s+', ' ', s).strip()


def lines_of(page):
    t = re.sub(r'<script.*?</script>|<style.*?</style>|<!--.*?-->', '', page, flags=re.S)
    t = re.sub(r'<(?:br|/p|/div|/li|/td|/tr|/h\d|/dd|/dt)[^>]*>', '\n', t)
    return [x for x in (z(y) for y in re.sub(r'<[^>]+>', '', t).split('\n')) if x]


def fighter(x):
    """選手の行 →（印, 名前, 所属, ()の中）。選手の行でなければ None"""
    m = re.match(rf'^(?:・\s+)?([{MK}])?\s*([^()]{{1,45}}?)\s*\((.*)$', x)
    if not m or '�' in x or len(x) > 130 or '。' in x or re.match(r'^(?:判定|本戦|延長|\d?R|\d|第|※|・|■|◆|▼|【|会場|日時|主催|協|後援|レフェリー|セミ|メイン|オープニング|SMASHERS|INNOVATION)', m[2]) or RES.search(m[2]):
        return None
    n = re.sub(r'\[[^\]]*\]|【[^】]*】', '', m[2]).strip()
    inner = m[3]
    cut = inner.rfind(')')
    tail = inner[cut + 1:].strip() if cut >= 0 else ''
    k = m[1] or (tail[0] if tail and tail[0] in MK else '')
    inside = inner[:cut] if cut >= 0 else inner
    if re.match(r'^[\d\s./、・,x×-]+$', inside) and not m[1]:
        return None
    # 「しらが ひろと)TEAM 北斗」＝「名前(よみ)所属」の形
    rm = re.match(r'^([ぁ-んー・ ]+)\)\s*(.+)$', inner)
    if rm:
        return k, n, gym(rm[2]), inner
    return k, n, gym(inside.split(')')[0]), inner


def vs_line(x, pid=''):
    """1行に2人ある書き方 →（選手1, 選手2, 後ろに付いた決まり手）。「○A(所属)VS B(所属)× 1RKO」「A(所属)vsB(所属)」「所属・A VS B・所属」「所属 姓 名 VS 姓 名 所属 25kg級」"""
    m = re.match(r'^(.+?)\s*(?:VS|vs|ＶＳ)\.?\s*(.+)$', x)
    if not m or len(x) > 120 or '。' in x or re.search(r'試合映像|YouTube|対抗|山梨選抜|山梨戦士', x):
        return None
    a, b = m[1].strip(), m[2].strip()
    if '(' in a and '(' in b:
        mk = re.match(rf'^(.*?\([^()]*(?:\([^()]*\)[^()]*)*\))\s*([{MK}]?)\s*(.*)$', b)
        f1, f2 = fighter(a), fighter(mk[1] + (' ' + mk[2] if mk and mk[2] else '')) if mk else None
        return (f1, f2, mk[3]) if f1 and f2 else None
    if pid not in SMASHERS or '�' in x:
        return None
    ka = kb = ''
    if a[-1] in MK:
        ka, a = a[-1], a[:-1].strip()
    if b[0] in MK:
        kb, b = b[0], b[1:].strip()
    a = re.sub(r'^第\s*\d+\s*試合\s*', '', a)
    b = re.sub(r'\s*-?\d+(?:\.\d+)?\s*kg.*$|\s+\S*級$', '', b)
    nm = lambda w: re.fullmatch(r'[一-龥々ぁ-んァ-ヶー]{1,4}', w) and not re.search(r'ジム|道場|塾|会$|館$', w)

    def split(s, left):
        if '・' in s:
            if left:
                g, n = (s.rsplit('・', 1) if ' ' in s.rsplit('・', 1)[1] else s.split('・', 1))
            else:
                n, g = s.rsplit('・', 1)
            return re.sub(r'PT$', '', n.strip()).strip(), g.strip()
        T = re.sub(r'(?<=\S)PT\b', '', s).split()
        if len(T) < 2:
            return '', ''
        if left:
            i = 2 if len(T) >= 3 and nm(T[-1]) and nm(T[-2]) else 1
            return ' '.join(T[-i:]), ' '.join(T[:-i])
        i = 2 if len(T) >= 3 and nm(T[0]) and nm(T[1]) else 1
        return ' '.join(T[:i]), ' '.join(T[i:])
    (n1, g1), (n2, g2) = split(a, True), split(b, False)
    n1, g1 = SPLIT.get(n1, (n1, g1))
    n2, g2 = SPLIT.get(n2, (n2, g2))
    if not n1 or not n2 or '番町' in x:   # 所属の書かれていない行は、名前と所属を分けられない
        return None
    return (ka, n1, g1, ''), (kb, n2, g2, ''), ''


def gym(s):
    ps = [p.strip(' 、') for p in re.split(r'[/、]', s)]
    if len(ps) == 1 and '・' in s and NOGYM.search(s):   # 「王者・月心会」「多田ジム・Innovation同級8位」
        ps = [p.strip() for p in s.split('・')]
    ruby = ''
    if len(ps) >= 2 and re.fullmatch(r'[ァ-ヶー・ ]+', ps[0]) and not re.search(r'ジム|クラブ|スピリッツ|ドラゴン', ps[0]):   # 1つ目が読み仮名（「ヨシズミ リョウマ／マイウェイジム／…」）
        ruby, ps = ps[0], ps[1:]
    for p in ps:
        p = re.sub(r'・(?:山梨|埼玉|千葉|東京|茨城|神奈川|群馬|宮城|日本|タイ|北海道|長野|栃木)$', '', p).strip()
        if p and not NOGYM.search(p) and not re.fullmatch(r'[ぁ-んー ]+', p):
            return p
    return ruby if ruby and ' ' not in ruby and len(ruby) >= 5 else ''   # 「ライジング・…同級2位」（読み仮名ではなく所属）


def method_of(s):
    """「5R判定3-0（50-46、…）」「2R1分21秒TKO（ドクターストップ、…）」「3RKO ＊左フック」「KO 2ラウンド 1分7秒」「判定 延長3-0」→（決まり手, R, 時間）"""
    s = re.sub(r'ラウンド', 'R', s)
    main = re.split(r'[(※＊*【\[]\s*(?=[^)\]】]*\d\d\s*-|※|＊|\*)|※|＊', re.sub(r'^[\[【]\s*', '', s))[0] or s
    if re.search(r'無効|ノーコンテスト', s):
        return '無効試合', '', ''
    m = re.search(r'(延長)?\s*(\d)\s*R', main)
    rd = m[2] if m and not m[1] else ''
    m = re.search(r'''(?<!\d)(\d{1,2})\s*(?:分|[:'’′´])\s*(\d{1,2})\s*(?:秒|["”″]|''|’’)?''', main) if re.search(r'KO|反則|失格|一本|ストップ|タオル', s) else None
    tm = f'{int(m[1])}:{int(m[2]):02d}' if m else ''
    if not m and re.search(r'KO', s):
        m = re.search(r'(?:R|\s)\s*(\d{1,2})\s*秒', main)
        tm = f'0:{int(m[1]):02d}' if m else ''
    if re.search(r'反則|失格', main):
        return ('反則' if '反則' in main else '失格'), rd, tm if rd else ''
    if re.search(r'T?KO', main) or (re.search('タオル|ストップ', s) and '判定' not in s):
        k = re.search(r'T?KO', main)
        dr = re.search(r'ドクターストップ|Dr\.? ?STOP', s, re.I)
        return 'TKO（ドクターストップ）' if dr else k[0] if k else 'TKO', rd, tm if rd else ''
    if '判定' in s or re.search(r'引き?分|ドロー|負傷', s):
        pre = '延長' if re.search(r'延長\s*(?:\d?R?)?\s*(?:判定|\d\s*-)|延長判定', s) else '負傷' if '負傷' in main or 'テクニカル' in main else ''
        t = re.sub(r'^.*延長', '', s) if pre == '延長' else s
        m = re.search(r'(?<![\d.])([0-3])\s*-\s*([0-3])(?![\d.])', t)
        if m and int(m[1]) + int(m[2]) <= 3:
            return f'{pre}判定{max(m[1], m[2])}-{min(m[1], m[2])}', '', ''
        return (pre + '判定') if '判定' in s else '引き分け', '', ''
    return '', rd, tm if rd else ''


def rule_of(head, cls):
    if re.search(r'MMA|総合', head, re.I):
        return 'MMA'
    if cls == 'smashers' or re.search(r'SMASHERS|アマチュア|少年|ジュニア(?!フェ|ラ|バ|フラ|ウ|ミ)|キッズ|小学|中学|(?<!ランキング)チャレンジマッチ|Challenge|チャレンジファイト|キャッチャー面|kg(?:レディース)?ファイト|\d+kg級\s*(?:王者決定戦|タイトルマッチ)\s*2分3R|(?<!\d)(?:2[0-9]|3[0-9]|4[0-4])(?:\.\d+)?\s*kg\s*級', head, re.I) and not re.search(r'ジュニア(?:フェザー|ライト|バンタム|フライ|ウェルター|ミドル)', head):
        return 'アマチュア（立ち技）'
    return 'キック'


def parse(page, pid=''):
    L = lines_of(page)
    txt = '\n'.join(L)
    d = re.search(r'試合日:\s*(\d{4})/(\d\d)/(\d\d)', txt)
    date = '-'.join(d.groups()) if d else ''
    venue = next((re.sub(r'\(.*?(?:\)|$)', '', x[3:]).strip() for x in L if x.startswith('会場:') and len(x) > 4), '')
    i = next((i for i, x in enumerate(L) if x.startswith('試合日:')), 0)
    nm = next((re.sub(r'^\[[\d/]+\]\s*', '', x) for x in L[:i] if re.match(r'^\[\d{4}/', x)), '')
    nm = re.sub(r'^【試合結果】\s*|\s*[〈(]?(?:公式)?試合結果[〉)]?\s*$', '', nm).strip()
    nm = re.sub(r'^「([^」]*)」$', r'\1', nm)
    cls = 'smashers' if pid in SMASHERS else 'tenkaichi' if re.search(r'TENKAICHI|天下一', nm, re.I) else 'innovation'
    ev = {'date': date, 'name': nm, 'venue': venue, 'cls': cls}
    ev.update(FIX.get(pid, {}))
    L = L[i + 1:next((i for i, x in enumerate(L) if '« BACK' in x or 'BACK' == x.strip('« ')), len(L))]
    out, head, prev, pi = [], '', None, -9
    for k, x in enumerate(L):
        if re.search(r'YouTube|https?:|試合映像', x):
            continue
        v = vs_line(x, pid)
        if v:
            res = v[2] if RES.search(v[2]) else next((y for y in L[k + 1:k + 3] if (RES.search(y) or re.match(r'^[※\s]*(?:結果\s*)?(?:\dR\s*\d|\d\s*-\s*\d|D[ra]+w)', y, re.I)) and not vs_line(y, pid)), '')
            wn = next((z(re.sub(r'^.*勝者\s*[:：]?', '', y)) for y in L[k + 1:k + 4] if '勝者' in y), '') if not (v[0][0] or v[1][0]) else ''
            if any(vs_line(y, pid) for y in L[k + 1:k + 2]):
                res = wn = ''
            h = x if re.match(r'^第\s*\d+\s*試合', x) else head
            out.append((h if h is head else re.match(r'^第\s*\d+\s*試合', x)[0] + (' ' + re.search(r'\S*(?:kg級?|級)$', x)[0] if re.search(r'\S*(?:kg級?|級)$', x) else ''), v[0], v[1], re.split(r'\s*勝者', res)[0], wn, k))
            prev = None
            continue
        f = fighter(x)
        if f and not f[0] and not any(re.match(r'勝者', y) for y in L[k + 1:k + 7]):
            f = None
        if f:
            between = L[pi + 1:k] if prev else []
            if prev and k - pi <= 3 and (prev[0] != '' or f[0] == '') and not any(RES.search(y) and len(y) > 70 for y in between):
                a, b, prev = prev, f, None
                res = next((y for y in between if RES.search(y) or re.fullmatch(r'\d-\d', y)), '')
                if not res:   # 「○村井義龍 (横須賀太賀)K3-4年125-23(9) 3-0」「◎小佐野航 (…)… 1RKO」：選手の行の後ろ
                    for y in (L[pi], x):
                        m = re.search(r'\)\s*(\d\s*-\s*\d|\d\s*R\s*T?KO.*)\s*$', y)
                        if m:
                            res = ('判定' if '-' in m[1] and 'KO' not in m[1] else '') + m[1]
                if not res:   # 決まり手は2人目の後ろ（「(所属)K3-2年… 1-0」のように同じ行の後ろにあることもある）
                    for y in L[k + 1:k + 4]:
                        if fighter(y):
                            break
                        if RES.search(y) and len(y) < 130 and '。' not in y.split('※')[0]:
                            res = y
                            break
                wn = next((z(re.sub(r'^勝者\s*[:：]?', '', y)) for y in L[k + 1:k + 6] if y.startswith('勝者')), '')
                out.append((head, a, b, res, wn, k))
            else:
                prev, pi = f, k
        elif not RES.search(x) and len(x) < 130 and '。' not in x and not x.startswith('勝者') and re.search(r'^キッズ$|第\s*\d+\s*試合|ファイト|Fight|メイン|セミ|kg|級|\dR|\d回戦', x) and not re.match(r'^[※*＊]', x):
            # 見出しが2行（「第8試合 メインイベント」「INNOVATIONフライ級王座決定戦 3分5回戦」）のときはつなぐ
            head = f'{head} {x}' if prev is None and k and L[k - 1] == head else x
            prev = None
    rows = []
    for head, a, b, res, wn, k in out:
        if re.search(r'エキシ|スパーリング', head) or re.search(r'不戦|中止|欠場|失格.*計量', res + ' '.join(L[k + 1:k + 3])[:120]) and not re.search(r'判定\s*\d|KO', res):
            continue
        n1, n2 = (norm_name(re.sub(r'^(?:王者|挑戦者)\s*[:：]\s*', '', q[1])) for q in (a, b))
        if not n1 or not n2:
            continue
        key = lambda s: re.sub(r'[\s・]', '', s)
        w = ''
        if a[0] or b[0]:
            s1, s2 = (('w' if q in WIN else 'd' if q in DRAW else 'l') if q else '' for q in (a[0], b[0]))
            w = '1' if s1 == 'w' and s2 in ('l', '') else '2' if s2 == 'w' and s1 in ('l', '') else 'draw' if s1 == s2 == 'd' else ''
        elif wn:
            h1, h2 = (key(q) in key(wn) or key(wn) in key(q) for q in (n1, n2))
            w = '1' if h1 and not h2 else '2' if h2 and not h1 else ''
        method, rd, tm = method_of(res) if res else ('', '', '')
        if method == '無効試合':
            w = 'nc'
        if not w and re.match(r'D[ra]+w', res + wn, re.I) or not w and re.search(r'引き?分|ドロー', res):
            w = 'draw'
        if not method and re.match(r'^[0-3]\s*-\s*[0-3]$', res.strip()):
            q = sorted(re.findall(r'\d', res), reverse=True)
            method = f'判定{q[0]}-{q[1]}'
        if not w:
            print('勝者が分からない', pid, head[:30], a[:2], b[:2], res[:40])
            continue
        if w == 'draw' and not method:
            method = '引き分け'
        head = re.sub(r'^[■▼◆・<＜〈□●]+\s*|[>＞〉]+$', '', head).strip()
        lm = re.match(r'^(\S{0,14}?第\s*\d+\s*試合|Fight ?\d+|メインイベント\S*|セミファイナル\S*)[\s/・]*(.*)$', head)
        rows.append({'label': re.sub(r'\s', '', lm[1]) if lm else '', 'title': (lm[2] if lm else head).strip(' ・/'), 'fighter1': n1, 'gym1': a[2], 'fighter2': n2, 'gym2': b[2],
                     'winner': w, 'method': method, 'round': rd, 'time': tm, 'video': '', 'rule': rule_of(head + nm if cls == 'smashers' else head, cls)})
    nos = [int(m[1]) for m in (re.search(r'(\d+)(?:試合)?$', r['label']) for r in rows if re.match(r'第|Fight', r['label'])) if m]
    if len(nos) < 2 or nos[0] > nos[-1]:
        rows.reverse()
    for n, r in enumerate(rows, 1):
        r['match_no'] = str(n)
    return ev, rows


def main():
    write = '--write' in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    pages = {}
    if args:
        for f in glob.glob(os.path.join(args[0], 'id_*.html')):
            with open(f, encoding='utf-8', errors='replace') as fp:
                pages[re.search(r'id_(\d+)', f)[1]] = fp.read()
    else:
        ids = []
        for y in range(2013, time.localtime().tm_year + 1):
            ids += re.findall(r'result_detail\.php\?id=(\d+)', get(f'{SITE}result.php?page={y}'))
            time.sleep(1)
        ids = sorted(set(ids), key=int)
        for i in ids:
            pages[i] = get(f'{SITE}result_detail.php?id={i}')
            time.sleep(1)
        if len(ids) < 120 or sum('試合日' in p for p in pages.values()) < len(ids) * 0.9:
            print('公式の一覧・ページが読めないので、何も書かない', len(ids))
            return
        write = True
    evs, bts = {'innovation': [], 'tenkaichi': [], 'smashers': []}, {'innovation': [], 'tenkaichi': [], 'smashers': []}
    for i in sorted(pages, key=int):
        if i in SKIP or len(pages[i]) < 3000:
            continue
        ev, rows = parse(pages[i], i)
        if re.search('ガチスパー|聖域|NJKF', ev['name']) or ev['cls'] != 'smashers' and re.search(r'SMASHERS|トーナメント 結果', ev['name'], re.I) and 'CARNIVAL' not in ev['name'].upper():
            continue
        if not ev['date'] or not rows:
            print('読めないページ', i, ev['date'], ev['name'], len(rows))
            continue
        evs[ev['cls']].append({'sb_id': i, 'date': ev['date'], 'name': ev['name'], 'venue': ev['venue'], 'url': f'{SITE}result_detail.php?id={i}'})
        bts[ev['cls']] += [dict(r, sb_id=i) for r in rows]
    for c in evs:
        print(c, '大会', len(evs[c]), '試合', len(bts[c]))
        if not write:
            for e in evs[c]:
                print(e['sb_id'], e['date'], e['name'], '｜', e['venue'])
                for b in bts[c]:
                    if b['sb_id'] == e['sb_id']:
                        print('   ', b['match_no'], b['label'], '｜', b['title'], '｜', b['fighter1'], '<', b['gym1'], '>', b['winner'], b['fighter2'], '<', b['gym2'], '>', b['method'], b['round'], b['time'], b['rule'])
            continue
        folder = os.path.join(ROOT, 'data', {'innovation': 'mh_innovation', 'tenkaichi': 'mh_inno_tenkaichi', 'smashers': 'mh_inno_smashers'}[c])
        os.makedirs(folder, exist_ok=True)
        for fn, cols, rows in (('events.tsv', EV, evs[c]), ('bouts.tsv', BT, bts[c])):
            with open(os.path.join(folder, fn), 'w', encoding='utf-8', newline='') as fp:
                w = csv.DictWriter(fp, cols, delimiter='\t', lineterminator='\n', extrasaction='ignore')
                w.writeheader()
                w.writerows(rows)


if __name__ == '__main__':
    main()
