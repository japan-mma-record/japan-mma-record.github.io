"""新空手・Stand up アマチュアの「ワンマッチ」を、公式ブログの「対戦表」の画像と、結果の記事の「ワンマッチ勝利者」の一覧を合わせて試合にする（作業E 20回目）。

結果の記事には勝った選手の名前・所属・決まり手だけが書かれていて、相手は大会の前に出る「○/○ ○○大会 対戦表」の記事の画像にだけある。
 1. 画像の赤い（だいだい色の）×を探し、その左右の名前・所属と上の区分を切り出して、文字の読み取り（rapidocr。画像の字がはっきりしているのでほぼ正しい）を大きさを変えて2回する。
 2. 「ワンマッチ勝利者」の名前・区分・勝った数と合わせて、どの試合に勝ったかを決める。1人が同じ区分で2試合して1勝のように決められないものは入れない。
 3. 負けた選手の名前は、公式の文字（新空手の入賞者・勝利者、これまでの試合）か、ほかのアマチュア大会の試合（所属も似ているとき）に同じ名前があるものだけを使う。
    無いときは、2回の読みが同じで確かさがとても高く（SURE）、髙・﨑のような字体の違いのある字が無い名前だけを使う。
    それ以外は試合にしないで todo.tsv に書く（人が画像で確かめて bouts.tsv に足す）。
2021年3月〜2026年11月の63大会・約1,550試合は、読めた名前を全部 人（Claude）の目で画像と比べて一度に入れた。この取り込みはそれより後の大会を足す。

書く所：data/mh_shinkarate_one/ と data/mh_standup_ama_one/（events.tsv・bouts.tsv・todo.tsv）。大会は data/shinkarate・data/standup_ama の events.tsv と同じ URL なので、サイトでは1つの大会になる。
  Stand up アマチュアの東京大会は公式サイト（standup-kick.com/amateur/）の「対戦表」と「結果」の記事から、同じやり方で読む。
使い方: python3 fetchers/shinkarate_card.py            この60日の大会のうち、まだ読んでいないもの
        python3 fetchers/shinkarate_card.py 日付 …     その日の大会（読み直しても書き換えない。ログに出すだけ）
"""
import csv
import datetime
import glob
import html
import io
import os
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from difflib import SequenceMatcher

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOG = 'https://ameblo.jp/shin-karatedo/'
SU = 'https://standup-kick.com/amateur/'
EVH = 'sb_id date name venue url'.split()
BTH = 'sb_id match_no label title fighter1 gym1 fighter2 gym2 winner method round time video rule'.split()
TDH = 'sb_id date label winner winner_gym loser_read loser_gym_read method image'.split()
PAIR = '髙高﨑崎邊辺邉辺德徳惠恵凜凛眞真冨富嶋島澤沢濵浜濱浜渕淵齋斎齊斉國国廣広彌弥櫻桜榮栄龍竜萬万來来靑青曻昇條条圓円實実與与黑黒瀨瀬賴頼曉暁𠮷吉增増寬寛卷巻爱愛诗詩烟畑刚剛刘劉骏駿关関张張陈陳龙竜泽沢广広丽麗华華亚亜优優飞飛风風鸟鳥岛島贺賀开開阳陽诚誠吴呉顺順凤鳳东東乐楽专専马馬贵貴铃鈴铁鉄银銀长長门門问問间間冈岡桥橋红紅纪紀织織绫綾结結罗羅兰蘭苍蒼萤蛍见見觉覚亲親谦謙辉輝边辺达達远遠阵陣颜顔强強从従伟偉传伝伦倫儿児凉涼创創动動势勢勋勲历歴启啓圆円坚堅处処备備妆粧孙孫宁寧对対带帯应応弯彎怀懐戏戯战戦护護报報择択斋斎时時昙曇显顕晓暁权権枣棗枪槍梦夢欢歓步歩气気汉漢沟溝泷滝泪涙洁潔测測济済浓濃涛濤润潤渊淵满満滨浜灵霊炼煉狮獅环環现現电電畅暢监監确確种種稳穏竞競笔筆纯純线線练練组組经経绪緒绯緋绿緑缘縁网網聪聡胜勝腾騰艺芸荣栄蓝藍蔷薔诚誠详詳赵趙跃躍轩軒迟遅运運进進连連适適邻隣钟鐘铁鉄锋鋒锦錦镜鏡阔闊队隊陆陸隐隠静静韵韻须須顺順颂頌飒颯驰馳骑騎鱼魚鸿鴻鹤鶴鹰鷹黄黄'
SURE = 0.98   # 読み取りの確かさがこれ以上で、2回の読みが同じで、字体の違いのある字が無い名前は、画像の読みのまま使う（見直した3,500の名前で、読み間違いは0だった）
FO = {ord(a): b for a, b in zip(PAIR[::2], PAIR[1::2])}
VAR = set(PAIR) | set('藪薮薗菌園嵜寄埼棚梛韋偉濱濵齋齊菊')


def nf(s):
    return unicodedata.normalize('NFKC', s.replace('⾧', '長')).replace('‐', '-')


def fold(s):
    """書き方の違う字・長音・空白をならす（くらべるためだけに使う。書き出す名前は公式の文字のまま）"""
    s = re.sub(r'[\s・.\-_*※]', '', nf(s).translate(FO))
    return s.replace('ー', '一').lower()


def sim(a, b):
    return SequenceMatcher(None, a, b).ratio()


def read(p):
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t')) if os.path.exists(p) else []


def write(p, h, rows):
    with open(p, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, h, delimiter='\t', lineterminator='\n', restval='', extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)


def body(t):
    b = re.search(r'(?s)<div[^>]*(?:id="entryBody"|class="[^"]*skin-entryBody)[^>]*>(.*?)(?:<div[^>]*class="[^"]*skin-entryFooter|<div[^>]*id="entryBottom|<footer)', t)
    b = b or re.search(r'(?s)</h2>(.*?)(?:<footer|<div class="(?:next|prev|pager|related)|</section>)', t)   # standup-kick.com
    return b[1] if b else ''


def winners(t):
    """結果の記事の HTML → [(区分, 名前, 所属, [決まり手…])]（「ワンマッチ勝利者」の行だけ）"""
    b = re.sub(r'(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->', '', body(t))
    b = re.sub(r'(?i)<br[^>]*>|</p>|</div>|</h\d>|</li>|<img[^>]*>', '\n', b)
    on, cls, out = False, '', []
    b = re.sub(r'(勝ち)(?=[^\s/／、,・&<][^\n/／]*[(（])', r'\1\n', html.unescape(re.sub(r'<[^>]+>', '', b)))   # 2人が1行に続けて書かれている
    for x in b.split('\n'):
        x = re.sub(r'\s+', ' ', nf(x)).strip()
        if not x:
            continue
        if 'ワンマッチ' in x:
            on, cls = True, x if re.search(r'級|部|kg', x) else ''
            continue
        won = re.search(r'勝ち|勝利$', x) and '(' in x
        if not won and re.search(r'トーナメント|特別賞|^優勝|^準優勝|^第三位|^王者', x):
            on = False
        if not on:
            continue
        if won:
            k = x.rfind(')')
            n = x[:x.index('(')].strip()
            q = re.match(r'^(.*?部-\d+kg)(.+)$', n)   # 区分と名前が1行になっている
            if q:
                cls, n = q[1], q[2].strip()
            if not re.match('優勝|準優勝|第三位', n):
                out.append((cls, n, x[x.index('(') + 1:k].strip(), [m for m in re.split(r'\s*[/／、,・&]\s*', x[k + 1:].strip()) if m]))
        elif '(' not in x:
            cls = re.sub(r'^[^\w+(]+', '', x)
    return out


def crosses(a):
    """画像（numpy の RGB）の中の × の場所 [(cx, cy)] と、× の色の所"""
    import numpy as np
    from scipy import ndimage as nd
    r, g, b = (a[:, :, i].astype(int) for i in range(3))
    best = ([], None)
    for m, wipe in (((r - g > 60) & (r - b > 60) & (r > 160), (r - g > 45) & (r - b > 45)),
                    ((r > 215) & (g > 130) & (g < 215) & (b < 150), (r > 190) & (b < 200) & (r - b > 40))):
        lb, _ = nd.label(nd.binary_dilation(m, iterations=2), structure=np.ones((3, 3)))
        o = []
        for k, s in enumerate(nd.find_objects(lb)):
            h, w = s[0].stop - s[0].start, s[1].stop - s[1].start
            if not (16 <= w <= 44 and 14 <= h <= 44 and 0.6 < w / h < 1.6):
                continue
            q = (lb[s] == k + 1) & m[s]
            yy, xx = np.nonzero(q)
            u, v = xx / (w - 1), yy / (h - 1)
            if q.mean() < 0.5 and np.minimum(abs(u - v), abs(u + v - 1)).mean() < 0.13:   # 2本の対角線の上にある
                o.append(((s[1].start + s[1].stop) // 2, (s[0].start + s[0].stop) // 2))
        if len(o) > len(best[0]):
            best = (o, wipe)
    return best


_OCR = []


def rec(im):
    """1行の画像 → 大きさを変えて2回読んだ [(文字, 確かさ)]"""
    import numpy as np
    from PIL import Image
    if not _OCR:
        from rapidocr import RapidOCR
        _OCR.append(RapidOCR(params={'Global.log_level': 'error'}))
    out = []
    for s, p in ((3, 6), (2, 10)):
        c = Image.new('RGB', (im.width * s + 2 * p, im.height * s + 2 * p), 'white')
        c.paste(im.resize((im.width * s, im.height * s), Image.LANCZOS), (p, p))
        r = _OCR[0](np.array(c)[:, :, ::-1], use_det=False, use_cls=False, use_rec=True)
        out.append((nf(r.txts[0]).strip(), float(r.scores[0])) if r.txts else ('', 0.0))
    return out


def name_of(t, side):
    """「12 山田 太郎」「山田 太郎 13」→ 名前だけ"""
    if side == 0:
        m = re.match(r'^\D{0,2}?\s*(?:[1lI|]\s+)?\d{1,3}\s*(.*)$', t)
        x = m[1] if m else t
        x = re.sub(r"[\sSxX×Il|<>()/\\2Z,.:;'-]+$", '', x) if re.search(r'[^\x00-\x7f]', x) else x
    else:
        m = re.match(r'^(.*?)\s*\d{1,3}\D{0,3}$', t)
        x = m[1] if m else t
        x = re.sub(r"^[\s1-9RrZXx×<>Il|()/\\,.:;'-]+(?=[^\x00-\x7f])", '', x)
    x = re.sub(r'^[※*#\s]+', '', x)
    return re.sub(r'^(?:[A-CLRI]|in|In)\s*(?=[^\x00-\x7f])', '', x).strip()


def gym_of(t):
    t = t.replace('〔', '(')
    m = re.search(r'\((.*?)\)?[^)]*$', t)
    return (m[1] if m else t).strip()


def cells(data):
    """対戦表の画像（bytes）→ [{'n': (左の名前の読み2つ, 右の…), 'g': (左の所属…, 右の…), 'c': 区分}]"""
    import numpy as np
    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert('RGB')
    if im.width != 1080:   # 字と×の大きさを公式ブログの画像（横1080）にそろえる
        im = im.resize((1080, int(im.height * 1080 / im.width)), Image.LANCZOS)
    a = np.array(im)
    xs, wipe = crosses(a)
    if not xs:
        return []
    dark = (a.astype(int).sum(2) < 330) & ~wipe
    b = a.copy()
    b[wipe] = 255
    im = Image.fromarray(b)
    out = []
    for cx, cy in sorted(xs, key=lambda p: (round(p[1] / 12), p[0])):
        y0, y1 = max(0, cy - 60), min(a.shape[0], cy + 45)
        rows = np.zeros(y1 - y0, bool)
        for xa, xb in ((cx - 140, cx - 25), (cx + 25, cx + 140)):
            rows |= dark[y0:y1, max(0, xa):max(0, xb)].sum(1) >= 2
        seg, s = [], None
        for i, v in enumerate(list(rows) + [False]):
            if v and s is None:
                s = i
            elif not v and s is not None:
                if seg and s + y0 - seg[-1][1] <= 1:
                    seg[-1][1] = i + y0
                else:
                    seg.append([s + y0, i + y0])
                s = None
        seg = [z for z in seg if z[1] - z[0] >= 7]
        nm = min((z for z in seg if z[1] - z[0] >= 12), key=lambda z: abs((z[0] + z[1]) / 2 - (cy - 5)), default=None)
        if not nm:
            continue
        gy = next((z for z in seg if z[0] >= nm[1] and z[0] - nm[1] < 14), None)
        cl = next((z for z in seg[::-1] if z[1] <= nm[0] and nm[0] - z[1] < 26), None)

        def cut(x0, x1, z):
            return rec(im.crop((max(0, x0), max(0, z[0] - 3), min(im.width, x1), z[1] + 3)))
        rd = [cut(cx - 165, cx - 4, nm), cut(cx + 4, cx + 165, nm)]
        n = [[name_of(t, s) for t, _ in rd[s]] for s in (0, 1)]
        if not any(n[0]) or not any(n[1]):
            continue
        g = [[gym_of(t) for t, _ in cut(cx - 165, cx - 14, gy)], [gym_of(t) for t, _ in cut(cx + 14, cx + 165, gy)]] if gy else [[], []]
        out.append({'n': n, 'g': g, 'c': cut(cx - 165, cx + 165, cl)[0][0] if cl else '',
                    'ok': [min(q for _, q in rd[s]) >= SURE and len({re.sub(r'\s', '', z) for z in n[s]}) == 1 and not set(n[s][0]) & VAR for s in (0, 1)]})
    return out


def cls_key(c):
    c = nf(c or '').replace('ル一キ', 'ルーキ').replace('ー般', '一般').upper().replace(' ', '').replace('チャンジ', 'チャレンジ')
    c = re.sub(r'チャレン[シソリジ](?=[ABC日8])', 'チャレンジ', c).replace('チャレンジ日', 'チャレンジB').replace('チャレンジ8', 'チャレンジB')
    lv = re.search(r'チャレンジ[ABC]|[ABC](?=クラス)|ルーキ|ビギナ|エキス[パバ]', c)
    ag = {a for a in ('幼年', '小学', '中学', '高校', '女子', '一般', 'マスター', 'シニア') if a in c}
    w = re.search(r'(\d\d)\s*(?:KG|㎏)', c) or re.search(r'(?:部|ズ)[^\d]{0,2}(\d\d)(?!\d)', c)
    return lv[0].replace('バ', 'パ') if lv else '', ag, w[1] if w else ''


def cls_diff(a, b):
    """区分の食い違いの数（どちらかに書かれていない所は数えない）"""
    x, y = cls_key(a), cls_key(b)
    return bool(x[0] and y[0] and x[0] != y[0]) + bool(x[1] and y[1] and not x[1] & y[1]) + bool(x[2] and y[2] and x[2] != y[2])


def solve(win, cs, known):
    """勝利者の一覧と対戦表の試合から、勝ちの決まる試合 [(試合の番号, 勝った側 0/1, 区分, 決まり手, 名前, 所属)]。known は ならした名前 → 公式の書き方"""
    names = {fold(w[1]): w[1] for w in win}
    gyms = {fold(w[1]): w[2] for w in win}
    for x in cs:
        x['k'] = []
        for s in (0, 1):
            fs = [fold(t) for t in x['n'][s] if t]
            k = next((f for f in fs if f in names), None) or next((f for f in fs if f in known), None)
            if not k:   # 読み間違いの勝者（所属も似ているときだけ）
                b = max(((max(sim(f, n) for f in fs), n) for n in names), default=(0, ''))
                if b[0] >= 0.75 and any(sim(fold(h), fold(gyms[b[1]])) > 0.5 for h in x['g'][s]):
                    k = b[1]
            x['k'].append(k or fs[0])
    E = defaultdict(list)
    for c, n, g, ms in win:
        for m in ms:
            E[fold(n)].append([c, m, False])
    at = defaultdict(set)
    for i, x in enumerate(cs):
        for s in (0, 1):
            if x['k'][s] in E:
                at[x['k'][s]].add(i)
    got, lost, strict = {}, defaultdict(set), True
    while True:
        ch = False
        for k, es in E.items():
            S = [i for i in sorted(at[k]) if i not in got and i not in lost[k]]
            rest = [e for e in es if not e[2]]
            for e in rest:
                T = [i for i in S if not cls_diff(e[0], cs[i]['c'])] or ([] if strict else S)
                if T and (len(T) <= sum(1 for q in rest if q[0] == e[0]) or len(S) <= len(rest)):
                    i = T[0]
                    e[2] = True
                    got[i] = (k, e)
                    s = cs[i]['k'].index(k)
                    lost[cs[i]['k'][1 - s]].add(i)
                    ch = True
                    break
            if not rest and S:
                lost[k] |= set(S)
                ch = True
        if not ch:
            if not strict:
                break
            strict = False
    # 勝利者の一覧にいるのに、自分の試合が相手の勝ちになっている人がいるときは、組み合わせが変わったとみて使わない
    for k, es in E.items():
        left = [e for e in es if not e[2]]
        if left and not [i for i in at[k] if i not in got]:
            for i in list(at[k]):
                if i in got and got[i][0] != k and any(not cls_diff(e[0], cs[i]['c']) for e in left):
                    del got[i]
    return [(i, cs[i]['k'].index(k), e[0], e[1], names[k], gyms[k]) for i, (k, e) in sorted(got.items())]


def full_time(label, method):
    """Stand up アマのワンマッチの (R, 時間)。延長は無い（引き分け有り）ので、判定なら最後の R の終わりまで。
    公式のルール表の 2019年4月のもの（shinkarate.net/rule/pdf/rule.pdf）と 2026年8月のもの（standup-kick.com/rule）で同じ区分だけ時間を入れる：
    A は 2分2R、B は 1分30秒2R、C は 2分1R。チャレンジB は 1R だが 2分→1分30秒 と変わっているので時間は空。新空手（K-4 など）は延長があるので空のまま"""
    m = re.search(r'(チャレンジ)?([ABC])クラス', nf(label).replace(' ', ''))
    if not m or 'トーナメント' in label:
        return '', ''
    one = m[2] == 'C' or bool(m[1])
    if method == '判定':
        return ('1', '2:00' if m[2] == 'C' else '') if one else ('2', '2:00' if m[2] == 'A' else '1:30')
    return ('1' if one and method in ('KO', 'TKO') else ''), ''


def known_names():
    """公式の文字で分かっている名前：({ならした名前: 書き方}, ほかのアマチュア大会の {ならした名前: (書き方, {所属})}, {ならした所属: 書き方})"""
    kn, gy = defaultdict(Counter), defaultdict(Counter)
    for r in read(os.path.join(ROOT, 'data', 'shinkarate', 'podium.tsv')) + read(os.path.join(ROOT, 'data', 'standup_ama', 'podium.tsv')):
        if r['date'] >= '2019':
            kn[fold(r['name_ja'])][r['name_ja']] += 1
            gy[fold(r['team'])][r['team']] += 1
    ot, og = defaultdict(Counter), defaultdict(set)
    for p in glob.glob(os.path.join(ROOT, 'data', 'mh_*', 'bouts.tsv')):
        own = os.path.basename(os.path.dirname(p)).startswith(('mh_shinkarate', 'mh_standup_ama'))
        for r in read(p):
            for a, b in (('fighter1', 'gym1'), ('fighter2', 'gym2')):
                n, g = r.get(a) or '', r.get(b) or ''
                if own:
                    kn[fold(n)][n] += 1
                    gy[fold(g)][g] += 1
                elif len(n) > 2:
                    ot[fold(n)][n] += 1
                    og[fold(n)].add(fold(g))
    top = lambda c: c.most_common(1)[0][0]
    return {k: top(v) for k, v in kn.items() if k}, {k: (top(v), og[k]) for k, v in ot.items() if k}, {k: top(v) for k, v in gy.items() if k}


def build(win, cs, kn, ot, gy):
    """→ (試合の行, 名前が確かめられない試合の行)"""
    out, todo = [], []
    for i, s, c, m, n, g in solve(win, cs, set(kn)):
        x = cs[i]
        t = 1 - s
        fs = [fold(z) for z in x['n'][t] if z]
        gs = [fold(z) for z in x['g'][t] if z]
        ln = kn.get(x['k'][t]) or next((ot[f][0] for f in fs if f in ot and any(sim(a, b) > 0.6 for a in gs for b in ot[f][1] if b)), None)
        if not ln and x['ok'][t] and len(x['n'][t][0]) > 2:
            ln = re.sub(r'\s', '', x['n'][t][0])
        lg = next((gy[a] for a in gs if a in gy), '')
        if not lg and gs:
            b = max((sim(a, k), k) for a in gs for k in gy)
            lg = gy[b[1]] if b[0] >= 0.86 else ''
        m = re.sub('勝ち?$|勝利$', '', m.replace('1本', '一本')).strip()
        if not ln or fold(ln) == fold(n):
            todo.append({'label': c, 'winner': n, 'winner_gym': g, 'loser_read': x['n'][t][-1], 'loser_gym_read': (x['g'][t] or [''])[-1], 'method': m})
            continue
        a, b = ((n, g), (ln, lg)) if s == 0 else ((ln, lg), (n, g))
        out.append({'match_no': len(out) + 1, 'title': c, 'fighter1': a[0], 'gym1': a[1], 'fighter2': b[0], 'gym2': b[1], 'winner': str(s + 1), 'method': m, 'round': full_time(c, m)[0], 'time': full_time(c, m)[1], 'rule': 'キック'})
    return out, todo


def ameblo_cards(days):
    """公式ブログの記事の一覧 → [(題名, 住所, 書いた日 か 空)]"""
    from shinkarate import get
    out = []
    for p in range(1, 4 if not days else 40):
        t = get(BLOG + ('entrylist.html' if p == 1 else f'entrylist-{p}.html'))
        out += [(nf(m[2].replace('\\u002F', '/')), f'{BLOG}entry-{m[1]}.html') for m in re.finditer(r'"entry_id":(\d+)[^{}]*?"entry_title":"((?:[^"\\]|\\.)*)"', t)]
    return out


def standup_cards(days):
    from shinkarate import get
    out = []
    for p in range(1, 4 if not days else 17):
        t = get(SU + ('' if p == 1 else f'page/{p}/'))
        for m in re.finditer(r'(?s)<h2[^>]*>(.*?)</h2>(.*?)(?=<h2|$)', t):
            u = re.search(r'https://standup-kick\.com/amanews/\w+/\d+/\d+/\d+/\d+/', m[2])
            if u:
                out.append((nf(re.sub(r'\s+', ' ', html.unescape(re.sub('<[^>]+>', ' ', m[1])))), u[0]))
    return out


def near(date, u, rid):
    """対戦表の記事が、その大会の直前に書かれたものか（去年の同じ月日の大会と間違えない）"""
    m = re.search(r'/(\d{4})/(\d\d)/(\d\d)/\d+/$', u)
    if m:
        return 0 <= (datetime.date.fromisoformat(date) - datetime.date(int(m[1]), int(m[2]), int(m[3]))).days < 30
    return 0 < rid - int(re.search(r'entry-(\d+)', u)[1]) < 20000000


def images(t):
    """対戦表の記事の中の画像の住所（いちばん大きいもの。見出しの横長の画像は除く）"""
    if 'stat.ameba.jp' in t:
        return list(dict.fromkeys(re.findall(r'https://stat\.ameba\.jp/user_images/[^"?\s]+', body(t))))
    out = []
    for m in re.finditer(r'<img[^>]+>', body(t)):
        u, ss = re.search(r'src="([^"]+uploads[^"]+)"', m[0]), re.search(r'srcset="([^"]+)"', m[0])
        if u and not re.search('800x400|350x240', u[1]):
            c = [(int(x.split()[-1][:-1]), x.split()[0]) for x in ss[1].split(', ') if x.split()[-1].endswith('w')] if ss else []
            out.append(urllib.parse.quote(html.unescape(max(c + [(0, u[1])])[1]), safe=':/%'))
    return list(dict.fromkeys(out))


# 団体ごと：（大会の一覧, 書く所, 一覧の住所の始まり, 対戦表の記事を探す関数）
SRC = [('shinkarate', 'mh_shinkarate_one', BLOG, ameblo_cards), ('standup_ama', 'mh_standup_ama_one', 'https://standup-kick.com/', standup_cards)]


def main():
    from shinkarate import get
    days = sys.argv[1:]
    since = (datetime.date.today() - datetime.timedelta(days=60)).isoformat()
    kn = None
    for folder, out, base, cards in SRC:
        od = os.path.join(ROOT, 'data', out)
        evs, bts, td = (read(os.path.join(od, f + '.tsv')) for f in ('events', 'bouts', 'todo'))
        seen = {e['url'] for e in evs}
        want = [e for e in read(os.path.join(ROOT, 'data', folder, 'events.tsv')) if e['url'].startswith(base) and (e['date'] in days if days else e['date'] >= since and e['url'] not in seen)]
        print(folder, '読む大会', [(e['date'], e['name']) for e in want])
        if not want:
            continue
        ids = cards(days)
        if not ids:
            raise SystemExit('記事の一覧が読めない ' + base)
        if kn is None:
            kn, ot, gy = known_names()
        for e in want:
            rid = int(re.search(r'(\d+)(?:\.html|/)?$', e['url'])[1])
            md = tuple(int(z) for z in e['date'][5:].split('-'))
            card = [u for ti, u in ids if '対戦表' in ti and near(e['date'], u, rid) and (lambda m: m and (int(m[1]), int(m[2])) == md)(re.search(r'(\d+)/(\d+)', ti))]
            win = winners(get(e['url']))
            print(e['date'], e['name'], '勝利者', len(win), '対戦表', card)
            if not card or not win:
                continue
            cs = []
            for u in images(get(card[0])):
                with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60) as r:
                    c = cells(r.read())
                print(' ', u, '試合', len(c))
                cs += c
            rows, todo = build(win, cs, kn, ot, gy)
            print('  入れた', len(rows), '名前が確かめられない', len(todo), '勝ち', sum(len(w[3]) for w in win))
            if days:
                for r in rows:
                    print('   ', r['title'], r['fighter1'], r['fighter2'], r['winner'], r['method'])
                for r in todo:
                    print('    ？', r)
            elif rows:
                sid = 'o%d' % rid
                evs.append({**e, 'sb_id': sid})
                bts += [{**r, 'sb_id': sid} for r in rows]
                td += [{**r, 'sb_id': sid, 'date': e['date'], 'image': card[0]} for r in todo]
        if not days:
            os.makedirs(od, exist_ok=True)
            for f, h, rows in (('events', EVH, evs), ('bouts', BTH, bts), ('todo', TDH, td)):
                write(os.path.join(od, f + '.tsv'), h, rows)


if __name__ == '__main__':
    main()
