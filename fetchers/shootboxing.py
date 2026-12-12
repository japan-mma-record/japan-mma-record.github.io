"""シュートボクシング公式（shootboxing.org）の試合結果を全部取り込む。

試合結果一覧 https://shootboxing.org/result/ にある全大会（2010年以降）の結果ページを読み、
data/shootboxing/events.tsv（sb_id, date, name, venue, url）と
data/shootboxing/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time）に書く。
勝者は公式ページの印（勝・KO・負・引き分け・無効）だけで決める（推測しない）。
使い方： python3 fetchers/shootboxing.py          … 取り込み（GitHub Actions で動かす）
         python3 fetchers/shootboxing.py FILE...  … 保存した結果ページを読んで表示（確認用）
"""
import csv
import html as H
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'shootboxing')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(5)
    return ''


def txt(s):
    s = re.sub(r'<br\s*/?>', ' / ', s or '')
    s = re.sub(r'<[^>]+>', '', s)
    return re.sub(r'\s+', ' ', H.unescape(s)).strip()


def jname(n):
    n = txt(n).replace('•', '・')   # 「ゲーオジャイ•ポームアンペット」の中黒の代わりの「•」
    if re.search(r'[ぁ-んァ-ヶ一-龥]', n):          # 日本語の名前は間の空白を取る（「鈴木 博昭」→「鈴木博昭」）
        n = re.sub(r'(?<=[^\sA-Za-z])[\s　]+(?=[^\sA-Za-z])', '', n)
    return n


COUNTRY = set('タイ 韓国 中国 台湾 香港 マカオ 日本 アメリカ 米国 ブラジル ロシア フランス イギリス 英国 オランダ ベルギー ドイツ イタリア スペイン ポルトガル スイス '
              'オーストリア スウェーデン ノルウェー デンマーク フィンランド ポーランド チェコ ハンガリー ルーマニア ブルガリア セルビア クロアチア ギリシャ トルコ '
              'ウクライナ ベラルーシ リトアニア ラトビア エストニア ジョージア アルメニア アゼルバイジャン カザフスタン キルギス ウズベキスタン モンゴル '
              'フィリピン インドネシア マレーシア シンガポール ベトナム カンボジア ミャンマー ラオス インド オーストラリア ニュージーランド カナダ メキシコ '
              'アルゼンチン チリ ペルー コロンビア キューバ 南アフリカ モロッコ エジプト ナイジェリア イラン イスラエル アイルランド スコットランド '
              'イングランド ウェールズ スリナム キュラソー アルジェリア チュニジア グアム ハワイ ガーナ ケニア カメルーン セネガル'.split())
TITLE = re.compile(r'級|王者|王座|チャンピオン|優勝|世界|代表|推薦|挑戦者|ランカー|ランキング|位$|^同級|新人王|デビュー')


def gym(s):
    """所属。「シーザージム/SB日本ライト級1位」「タイ/WMC世界ウェルター級王者」の肩書き・国名、「＝読み」は外す。フリーは空"""
    s = txt(s).strip()
    s = re.sub(r'\s*[）)]?\s*※.*$', '', s)   # 「COMRADE）※プロデビュー戦」の注
    s = re.sub(r'^[（(]\s*|\s*[）)]$', '', s).strip()
    parts = [x.strip() for x in re.split(r'[/／]', s) if x.strip()]
    if any(x in ('フリー', '無所属', 'FREE', 'Free') for x in parts):
        return ''
    keep = [x for x in parts if not (x[0] in '＝=' or x in COUNTRY or x in ('SB', 'シュートボクシング') or TITLE.search(x))]
    return '/'.join(keep) if len(keep) < len(parts) else s


def split_name(n, g):
    """名前と所属を分ける。古い結果ページは所属の <span> が無く「菅原悠次（シーザージム/SB日本ライト級1位）」と名前に続く。
    「（＝ジャスティン・ウォン・チーヒン）」の読み、「※松花征也から改名」の注、「(デビュー戦)」も名前から外す"""
    n = re.sub(r'\s*※.*$', '', n).strip()
    n = re.sub(r'\s*[（(]\s*[＝=][^）)]*[）)]', '', n).strip()
    m = re.match(r'^(.+?)\s*[（(]([^（）()]+)[）)]$', n)
    if m:
        n = m[1].strip()
        if not g:
            g = gym(m[2])
    return n, g


MARK = {'win': 'w', 'ko': 'w', 'tko': 'w', 'lose': 'l', 'draw': 'd', 'nocon': 'n'}


def ext_round(rnd, title):
    """「延長2R判定」の 2 は延長の何ラウンド目か。試合のルール（「3分3R延長無制限R」「２分×３Ｒ（ＥＸ２分×１Ｒ）」）から本戦のラウンド数が分かれば、
    通しのラウンド（3R＋延長2R＝5）にする。分からなければ空にする（延長の1ラウンド目を「1R」と書かないため）。"""
    import unicodedata
    m = re.search(r'\d+\s*分\s*[×xX]?\s*(\d+)\s*(?:R|ラウンド)', unicodedata.normalize('NFKC', title or ''))
    return str(int(m[1]) + int(rnd)) if m and str(rnd).isdigit() else ''


def dec_round(method, title, full, rnd=''):
    """本戦の判定の試合の R・時間。ルール（「STC 2分2R延長なし」「3分3R延長無制限R」「1分30秒2R」）に試合時間が1つだけ書かれていて、
    結果が「判定」（延長判定・負傷判定・テクニカル判定でない）なら、本戦の最終ラウンドとその終了時間にする。
    延長のあるルールは、採点（「※30-29、30-28…」）の一番大きい数が本戦のラウンド数×10 に合うとき、
    または結果に「3R 判定3-0」と本戦の最終ラウンドが書かれているとき（rnd）だけ入れる。"""
    import unicodedata
    if not method.startswith('判定') or any(w in method for w in ('延長', '負傷', 'テクニカル')):
        return '', ''
    t = unicodedata.normalize('NFKC', title or '')
    ms = list(re.finditer(r'(?:(\d+)分(?:(\d+)秒)?|(\d+)秒)\s*[×xX]?\s*(\d+)\s*R', t))
    if len(ms) != 1:
        return '', ''
    m = ms[0]
    n = int(m[4])
    sec = int(m[1] or 0) * 60 + int(m[2] or 0) if m[1] else int(m[3])
    ext = bool(re.search(r'延長(?!なし)|EX|[+＋]', t))
    sc = [int(x) for p in re.findall(r'(\d{1,2})\s*[-－–‐−ー]\s*(\d{1,2})', unicodedata.normalize('NFKC', full or '')) for x in p]
    big = [x for x in sc if x >= 10]
    if ext and not big and str(rnd) != str(n):
        return '', ''
    if big and not (n - 1) * 10 < max(big) <= n * 10:
        return '', ''
    return str(n), f'{sec // 60}:{sec % 60:02d}'


def rule_len(title):
    """ルール（「3分3R延長無制限R」「3分×3ラウンド≪無制限延長ラウンド≫」「2分2R延長1R」）の、1ラウンドの時間（秒）と本戦のラウンド数。
    ラウンドの時間が1つだけ書かれているときだけ（「本戦3分・延長2分」のように2つあるものや、書かれていないものは None）。"""
    import unicodedata
    t = unicodedata.normalize('NFKC', title or '')
    ms = list(re.finditer(r'(?:(\d+)分(?:(\d+)秒)?|(\d+)秒)\s*[×xX]?\s*(\d+)\s*(?:R|ラウンド)', t))
    if len(ms) != 1 or len(re.findall(r'\d+\s*分|\d+\s*秒', t)) != 1:
        return None
    m = ms[0]
    sec = int(m[1] or 0) * 60 + int(m[2] or 0) if m[1] else int(m[3])
    return sec, int(m[4])


def fill_rt(method, title, rnd, tm):
    """R・時間が空の試合を、結果とルールに書かれていることだけから埋める（2026-12-08・61回目）。
      ・「TKO 51秒」「一本 8分58秒」：結果の中の時間をその試合の時間にする（R が分かっているとき。15分1本勝負のプロレスは1R）。
      ・「TKO 終了時」「KO 3分」：ラウンドの終わり＝ルールの1ラウンドの時間（R が分かっているとき）。
      ・「延長判定」「延長R判定」「再延長R判定」「再々延長判定」：延長の何ラウンド目かが結果に書かれているので、
        本戦のラウンド数＋1・＋2・＋3 を R に、ルールの1ラウンドの時間を時間にする。
      ・「判定」（本戦の判定）で R が分かっていてルールの本戦のラウンド数と同じ：ルールの1ラウンドの時間。
    返り値は (method, rnd, tm)。"""
    import unicodedata
    if rnd and tm:
        return method, rnd, tm
    m0 = unicodedata.normalize('NFKC', method or '')
    rl = rule_len(title)
    D = '0-9０-９'
    mt = re.search(rf'(?:([{D}]+)分([{D}]+)秒|(?<![分{D}])([{D}]+)秒)', method or '')
    if mt and not tm:
        sec = int(mt[1]) * 60 + int(mt[2]) if mt[1] else int(mt[3])
        if not rnd and rl is None and re.search(r'1本勝負', unicodedata.normalize('NFKC', title or '')) and m0.startswith('一本'):
            rnd = '1'
        if rnd:
            m2 = re.sub(r'\s*' + re.escape(mt[0]), '', method)
            m2 = re.sub(r'[（(]\s*[／/]?\s*[)）]', '', m2)
            m2 = re.sub(r'([（(])\s*[／/]\s*', r'\1', m2).strip()
            return m2 or method, rnd, f'{sec // 60}:{sec % 60:02d}'
    if rl is None:
        return method, rnd, tm
    sec, n = rl
    full = f'{sec // 60}:{sec % 60:02d}'
    if rnd and not tm and (re.search(r'終了時', m0) or re.fullmatch(r'T?KO\s*' + str(sec // 60) + r'分', m0)) and not sec % 60:
        return re.sub(r'\s*\d+分$', '', method).strip(), rnd, full
    ext = re.match(r'(再々|再)?延長[-‐]?R?\s*判定', m0)
    if ext and not re.search(r'延長\s*(なし|無し)', unicodedata.normalize('NFKC', title or '')):
        k = {None: 1, '再': 2, '再々': 3}[ext[1]]
        r2 = str(n + k)
        if not rnd or rnd == r2:
            return method, r2, tm or full
        return method, rnd, tm
    if m0.startswith('判定') and rnd == str(n) and not tm:
        return method, rnd, full
    return method, rnd, tm


def parse(h):
    name = txt((re.search(r'<h2 class="title">(.*?)</h2>', h, re.S) or [None, ''])[1])
    fd = txt((re.search(r'<h4 class="fight-data">(.*?)</h4>', h, re.S) or [None, ''])[1])
    m = re.match(r'(\d{4})年(\d{1,2})月(\d{1,2})日[^）)]*[）)]?\s*(.*)', fd)
    date = f'{int(m[1]):04d}-{int(m[2]):02d}-{int(m[3]):02d}' if m else ''
    venue = m[4].strip() if m else ''
    bouts = []
    for blk in re.split(r'<div class="box">', h)[1:]:
        if 'class="fighter"' not in blk:
            continue
        fs = re.findall(r'<h3 class="fighter"[^>]*>(.*?)</h3>', blk, re.S)
        fs = [f for f in fs if txt(f).lower() != 'vs']
        if len(fs) != 2:
            continue
        side = []
        for f in fs:
            mk = re.search(r'mark-(\w+)\.svg', f)
            sp = re.search(r'<span>(.*?)</span>', f, re.S)
            nm = re.sub(r'<span>.*?</span>', '', f, flags=re.S)
            n0, g0 = split_name(jname(nm), gym(sp[1]) if sp else '')
            side.append((n0, g0, MARK.get(mk[1], '') if mk else ''))
        (n1, g1, m1), (n2, g2, m2) = side
        if not n1 or not n2:
            continue
        win = '1' if m1 == 'w' and m2 in ('l', '') else '2' if m2 == 'w' and m1 in ('l', '') else 'draw' if m1 == m2 == 'd' else 'nc' if m1 == m2 == 'n' else ''
        label = txt((re.search(r'<h5 class="bar">(.*?)</h5>', blk, re.S) or [None, ''])[1])
        title = txt((re.search(r'<h4 class="title">(.*?)</h4>', blk, re.S) or [None, ''])[1]).strip(' /')
        full = txt((re.search(r'</h3>\s*<h4>(.*?)</h4>', blk, re.S) or [None, ''])[1])
        res = re.split(r'\s*[※＊]', full)[0].strip()
        rnd = tm = ''
        mr = re.search(r'(\d+)R\s*(\d+:\d+|\d+分\d+秒)?', res)
        if mr:
            rnd, tm = mr[1], (mr[2] or '')
        ext = bool(re.search(r'延長\s*\d+R', res))
        method = re.sub(r'\s*(延長)?\d+R\s*(\d+:\d+|\d+分\d+秒)?\s*', ' ', res).strip()
        if ext and not method.startswith('延長'):
            method = '延長' + method
        if ext:
            rnd = ext_round(rnd, title)
        if not tm:   # 「5R 判定3-0」のようにラウンドだけ書かれているときも、ルールのラウンド数と同じなら時間を入れる
            r2, t2 = dec_round(method, title, full, rnd)
            if r2 and (not rnd or rnd == r2):
                rnd, tm = r2, t2
        method, rnd, tm = fill_rt(method, title, rnd, tm)
        bouts.append([label, title, n1, g1, n2, g2, win, method, rnd, tm])
    bouts.reverse()   # ページはメインから順に並んでいるので、第1試合を1番にする
    return {'name': name, 'date': date, 'venue': venue}, bouts


def run():
    ids = []
    for p in range(1, 40):
        h = get('https://shootboxing.org/result/' + (f'page/{p}/' if p > 1 else ''))
        new = [i for i in dict.fromkeys(re.findall(r'shootboxing\.org/result/(\d+)/', h)) if i not in ids]
        if not new:
            break
        ids += new
    os.makedirs(OUT, exist_ok=True)
    ev, bo = [], []
    for i in ids:
        url = f'https://shootboxing.org/result/{i}/'
        h = get(url)
        if not h:
            continue
        meta, bl = parse(h)
        if not meta['date'] or not bl:
            print('読めなかった結果ページ（日付か試合が無い）', url, meta['date'], len(bl or []))   # 見落としを見つけるため（97回目）
            continue
        ev.append([i, meta['date'], meta['name'], meta['venue'], url])
        for n, b in enumerate(bl, 1):
            bo.append([i, n] + b)
        time.sleep(1)
    from common import shrank
    if shrank(os.path.join(OUT, 'events.tsv'), len(ev)):
        print('!!! 読めた大会が前より大きく少ないので書き込まない（公式サイトの作りが変わったかもしれない）', len(ev)); sys.exit(1)
    with open(os.path.join(OUT, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(['sb_id', 'date', 'name', 'venue', 'url'])
        w.writerows(sorted(ev, key=lambda r: r[1]))
    with open(os.path.join(OUT, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time'])
        w.writerows(bo)
    print(f'シュートボクシング公式：{len(ev)}大会・{len(bo)}試合')


if __name__ == '__main__':
    if len(sys.argv) > 1:
        for f in sys.argv[1:]:
            meta, bl = parse(open(f, encoding='utf-8', errors='replace').read())
            print(meta)
            for b in bl:
                print(b)
    else:
        run()
