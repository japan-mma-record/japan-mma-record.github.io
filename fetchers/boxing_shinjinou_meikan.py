#!/usr/bin/env python3
"""ボクシングの全日本新人王戦を「ボクシング選手名鑑」（boxinglib.com/boxingmeikan）の選手ごとの戦績から読む（作業2 2026-12-20）。

名鑑の各選手の【戦歴】には「■2008年度西日本スーパーフライ級新人王決勝」の見出しの下に
「2008/08/30　○1RKO　山崎 浩一(明石)」の行がある。この見出しのある試合だけを読む。
読み方（地区・回戦・階級・大会名）は fetchers/boxing_shinjinou.py の jtitle と同じ。

  python3 fetchers/boxing_shinjinou_meikan.py parse <フォルダ> [<フォルダ2> …]
      （2つ目からのフォルダは「タイトルマッチ」「王座決定戦」の検索の RSS。別名〔旧名・リングネーム〕を見分けるのに使う。作業7 2026-12-21）
      … <フォルダ> の RSS（https://boxinglib.com/boxingmeikan/?s=新人王&feed=rss2&paged=N を textdump.yml〔links=html〕で取ったもの）を読み、
        data/boxing_shinjinou/meikan.tsv を作る（列は bouts.tsv と同じ）。
        boxing_shinjinou.py の parse が manual.tsv と同じように足す（Wikipedia の記事に同じ試合があれば記事のほうを使う）。
  python3 fetchers/boxing_shinjinou_meikan.py merge
      … meikan.tsv の行のうち、bouts.tsv に無い試合を bouts.tsv に足す（週1回の取り込みを待たずに入れるとき）。

決まり：
- 両方の選手の名鑑に同じ試合があるときは、日付・勝敗・回戦・階級が合うものだけ入れる（食い違いは入れない）。
- 両方の名鑑があって、相手の欄の名前と相手の名鑑の名前の字が違う試合は入れない（同じ人か確かめられないため）。
- 見出しの年度が試合の日の年（1〜3月の試合は前の年も可）と違う行は入れない。大会名の年度は見出しの年度。
- 所属は、その試合の行の相手の欄の括弧（その日の所属）だけ。名鑑の見出しの所属（今の所属）は使わない。
"""
import csv, glob, html, os, re, sys, datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_wiki as W   # noqa: E402
import boxing_shinjinou as S   # noqa: E402
from boxing_japan_meikan import paras   # noqa: E402

D = S.D
COLS = S.COLS
REG4 = ('東日本', '西日本', '中日本', '西部日本')
NOTGYM = re.compile(r'^(?:タイ|比|韓|韓国|インドネシア|中国|米|メキシコ|豪|モンゴル|ブラジル|フィリピン|台湾|ベネズエラ|コロンビア|南ア|英|仏|伊|ガーナ|ウガンダ|ケニア|不明|フリー)$')


def jname(s):
    s = html.unescape(s).strip()
    s = re.sub(r'\s*\([^()]*\)\s*$', '', s) if False else s
    if re.fullmatch(r'[\u3005\u4e00-\u9fff\u3040-\u30ffー]+[ \u3000]+[\u3005\u4e00-\u9fff\u3040-\u30ffー]+', s):
        s = re.sub(r'[ \u3000]+', '', s)
    return s.strip()


def items(src):
    for f in sorted(glob.glob(os.path.join(src, '*'))):
        try:
            x = open(f, encoding='utf-8', errors='replace').read()
        except IsADirectoryError:
            continue
        for it in re.findall(r'<item>(.*?)</item>', x, re.S):
            link = re.search(r'<link>(.*?)</link>', it)
            c = re.search(r'<content:encoded><!\[CDATA\[(.*?)\]\]></content:encoded>', it, re.S)
            if link and c:
                yield link[1].strip(), c[1]


def blocks(content):
    content = paras(content)   # <p> の無い頁（作業7 2026-12-22）
    out = []
    for p in re.findall(r'<p>(.*?)</p>', content, re.S):
        t = re.sub(r'<br\s*/?>', '\n', p)
        t = html.unescape(re.sub(r'<[^>]+>', '', t)).replace('\xa0', ' ')
        out.append([ln.strip() for ln in t.split('\n') if ln.strip()])
    return out


LINE = re.compile(r'^(\d{4})/(\d{2})/(\d{2})\u3000+([○●△])\s*([^\u3000]*?)\u3000+(\S[^\u3000]*?)\s*\(([^()]*)\)\s*$')


def lnorm(ln):
    """戦績の行の書き方の揺れ（〇・全角の括弧・余分な空白・×〔無効試合〕）をそろえる（作業7 2026-12-21）"""
    ln = re.sub(r'^(\d{4}/\d{2}/\d{2}) +(?=[○〇●△×])', '\\1\u3000', ln)
    ln = re.sub(r'^(\d{4}/\d{2}/\d{2}\u3000+)〇', r'\1○', ln)
    ln = re.sub(r'^(\d{4}/\d{2}/\d{2}\u3000+)×(?=[^\u3000]*無効)', r'\1△', ln)
    ln = re.sub(r'\u3000 +', '\u3000', ln)
    ln = re.sub(r'[（(]([^（）()]*)[）)]$', r'(\1)', ln)
    m = re.match(r'(\d{4}/\d{2}/\d{2}\u3000+[○●△][^\u3000]*\u3000+)(\S+)\u3000(\S+\([^()]*\))$', ln)   # 「小島　則行(ワタナベ)」
    return m[1] + m[2] + ' ' + m[3] if m else ln


# 見出しの地区の書き方。対抗戦は地区の順が選手ごとに違うので、1つの順にそろえる（作業7 2026-12-21）
# 1965〜74年の対抗戦は、同じ日の同じ試合を「関西・中部日本」と「中日本・西日本」と書いた名鑑が混ざっているので「中日本・西日本」にそろえる
PART = {'中日本': '中日本', '中部日本': '中日本', '中部': '中日本', '西日本': '西日本', '関西': '西日本', '西部日本': '西部日本', '西部': '西部日本'}
ORD = ['中日本', '西日本', '西部日本']
PAIR = re.compile(r'(中部日本|中部|中日本|西日本|関西|西部日本|西部)(?:新人王)?(?:[・･/／\-－―–‐]|対)(中部日本|中部|中日本|西日本|関西|西部日本|西部)(?!・)')


def heading(h, note=''):
    """見出し → jtitle と同じ辞書。jtitle が読まない書き方（西日本・中日本の対抗戦、「東日」「予戦」などの誤字、地区の無い西軍代表決定戦、回戦の無い「〇〇級新人王」）も読む"""
    h = re.sub(r'^(19\d\d|20\d\d)度', r'\1年度', h)
    h = h.replace('東日ライト', '東日本ライト').replace('東日スーパー', '東日本スーパー').replace('前日本', '全日本').replace('予戦', '予選').replace('回線', '回戦').replace('スーパフェザー', 'スーパーフェザー')
    # 階級の字の誤り・「級」の抜け（「ライト新人王」「ウエルター級」「日本級バンタム新人王」。作業7 2026-12-22）
    h = re.sub(r'^1(\d{4}年度)', r'\1', h)
    h = re.sub(r'(?<![A-Za-z])J\.?(?=(?:フライ|バンタム|フェザー|ライト|ウェルター|ウエルター|ミドル)級)', 'ジュニア', h)
    h = h.replace('ウエルター', 'ウェルター').replace('バンンタム', 'バンタム').replace('バッタム', 'バンタム').replace('日本級バンタム新人王', '日本バンタム級新人王').replace('級王予選', '級新人王予選')
    h = re.sub('(' + W.DV + ')(?=新人王)', r'\1級', h)
    m = re.search(r'※.*?(東日本|西日本|中日本|西部日本)[^※]*?新人王', note)
    if m and '新人王' not in h and re.fullmatch(r'(?:(?:19|20)\d\d年度)?(?:東日本|西日本|中日本|西部日本)' + W.DV + '級(?:予選|準々決勝|準決勝|決勝|[1-4]回戦)', h) and m[1] in h:
        h = h.replace('級', '級新人王', 1)   # 「東日本フライ級準決勝」＋「※東日本新人王敗退」
    if m and re.search(r'全日本.*(?:予選|準々決勝|準決勝|決勝|決定戦)$', h):
        h = h.replace('全日本', m[1])        # 「全日本バンタム級新人王予選」＋「※東日本新人王敗退」
    h = re.sub(r'(?<=級)決勝戦$', '新人王決勝', h) if m and '新人王' not in h else h
    h = h.replace('新人王選', '新人王予選').replace('新人予選', '新人王予選').replace('西部地区', '西部日本')
    h = re.sub(r'^((?:19|20)\d\d年度)中部(?=' + W.DV + ')', r'\1中部日本', h)
    if re.search(r'日韓|英国|東洋|世界', h):
        return None
    m = re.match(r'(1947年度|1948年度|1954年度|第三回|第四回)関西(?!・)', h)   # 1947〜54年の「関西新人王」（第三回＝1947年度、第四回＝1954年度）
    if m and '新人王' in h and '対抗戦' not in h:
        T = S.jtitle({'第三回': '1947年度', '第四回': '1954年度'}.get(m[1], m[1]) + '西日本' + re.sub(r'新人王(.*級)', r'\1新人王', h[m.end():]), None)
        if T:
            T.update(region='関西', title=T['title'].replace('西日本', '関西'), event=T['event'].replace('西日本', '関西'))
        return T
    m = PAIR.search(h)
    if m and '対抗戦' in h and '西部対中・西日本' not in h:
        a, b = sorted((PART[m[1]], PART[m[2]]), key=ORD.index)
        T = S.jtitle(h[:m.start()] + '中日本・西部日本' + h[m.end():], None)
        if T and a != b:
            reg = a + '・' + b
            for k in ('region', 'title', 'event'):
                T[k] = T[k].replace('中日本・西部日本', reg)
            return T
        return None
    T = S.jtitle(h, None)
    if T and '・' in T['region'] and T['stage'] == '決勝':   # 「中日本・西部日本〇〇級新人王決勝」は対抗戦のこと
        T.update(stage='対抗戦', final=False, title=T['title'].replace('決勝', '対抗戦'), event=T['event'].rstrip() + '対抗戦')
    if T:
        return T
    if re.fullmatch(r'(?:19|20)\d\d年度全日本' + W.DV + '級新人王', h):   # 決定戦の「決定戦」が抜けた見出し
        return S.jtitle(h + '決定戦', None)
    if re.search(r'新人王西軍代表決定', h) and not S.REG.search(h):
        return S.jtitle(re.sub(r'^((?:19|20)\d\d年度)?', r'\1全日本', h, count=1), None)
    m = re.fullmatch(r'((?:19|20)\d\d年度?)?(東日本|西日本|中日本|西部日本)([ァ-ヶー]+級)新人王', h)
    if m:   # 回戦が書かれていない
        T = S.jtitle(h + '予選', None)
        if T:
            T['stage'], T['title'] = '', T['title'][:-2] + '戦'
        return T
    return None


def bout(ln):
    m = LINE.match(lnorm(ln))
    if not m:
        return None
    date = f'{m[1]}-{m[2]}-{m[3]}'
    res = {'○': 'win', '●': 'loss', '△': 'draw'}[m[4]]
    r = m[5].replace('\u3000', ' ')
    mr = re.match(r'(\d+)R(終了)?\s*(.*)', r)
    rnd, end, how = (mr[1], mr[2], mr[3]) if mr else ('', '', r)
    if re.search(r'無効|ノーコンテスト', how):
        res = 'nc'
    return {'date': date, 'res': res, 'round': rnd, 'end': bool(end), 'how': how, 'opp': jname(m[6]), 'ogym': m[7].strip()}


def method(how, win, rnd, end):
    s = re.sub(r'\(.*?\)', '', how).strip()
    if win == 'draw':
        return W.mname(s, 'draw', None)
    if win == 'nc':
        return 'ノーコンテスト'
    if 'TKO' in s:
        mt = 'TKO'
    elif 'KO' in s:
        mt = 'KO'
    elif '負傷' in s or '判定' in s:
        mt = W.mname(s, win, None)
    elif '棄権' in s:
        mt = 'TKO（棄権）'
    elif re.search(r'反則|失格', s):
        mt = '反則'
    else:
        return ''
    if end and mt in ('TKO', 'KO'):
        mt += f'（{rnd}R終了）'
    return mt


INV = {'win': 'loss', 'loss': 'win'}


def career(srcs):
    """名鑑の全選手の全試合（見出しの有る無しに関係なく）。url → {'name', 'fights'}"""
    P = {}
    for src in srcs:
        for u, c in items(src):
            bl = blocks(c)
            if u in P or not bl or not bl[0]:
                continue
            mh = re.match(r'(.*?)\(([A-Za-z][^()]*)\)\s*\(([^()]*)\)', bl[0][0])
            if mh:
                P[u] = {'name': jname(mh[1]), 'fights': [x for b in bl for x in map(bout, b) if x]}
    return P


def othernames(P):
    """旧名・リングネーム・字の違い（作業7 2026-12-21）：A の名鑑に「その日の相手 X」（X の名鑑は無い）、Y の名鑑に「同じ日の相手 A」があり、勝敗が裏返しなら X＝Y。
       2試合以上で確かめられたもの、または1試合でも R が同じで名前に同じ字があるものだけ。(url, 日付, X) → Y の url"""
    N = {W.nk(p['name']) for p in P.values()}
    known = {u: {W.nk(p['name'])} for u, p in P.items()}
    day = {}
    for u, p in P.items():
        for f in p['fights']:
            day.setdefault(f['date'], []).append((u, f))
    C = {}
    for _ in range(3):
        C, n = {}, 0
        for u, p in P.items():
            for f in p['fights']:
                if W.nk(f['opp']) in N:
                    continue
                for v, g in day[f['date']]:
                    if v != u and W.nk(g['opp']) in known[u] and g['res'] == INV.get(f['res'], f['res']) and W.nk(P[v]['name']) != W.nk(p['name']):
                        C.setdefault((f['opp'], v), []).append((f['date'], u, f['round'] == g['round']))
        for (x, v), e in C.items():
            if W.nk(x) not in known[v] and (len(e) >= 2 or e[0][2] and set(re.sub(r'[\sー・]', '', x)) & set(P[v]['name'])):
                known[v].add(W.nk(x))
                n += 1
        if not n:
            break
    M = {}
    for (x, v), e in C.items():
        if W.nk(x) in known[v]:
            for d, u, _ in e:
                M.setdefault((u, d, x), set()).add(v)
    return {k: next(iter(v)) for k, v in M.items() if len(v) == 1}


def site_names():
    """サイトの表に今ある名前の数（Wikipedia の記事の新人王戦は 100 と数える）。同じ人の名前は多いほうの書き方にそろえる"""
    n = {}
    for t in ('boxing', 'boxing_japan', 'boxing_opbf', 'boxing_shinjinou'):
        for r in W.read_tsv(os.path.join(S.ROOT, 'data', t, 'bouts.tsv')):
            if t == 'boxing_shinjinou' and 'wikipedia' not in r['url']:
                continue
            for c in ('fighter1', 'fighter2'):
                k = W.nk(re.sub(r'\s*\(.*', '', r[c]))
                n[k] = n.get(k, 0) + (100 if t == 'boxing_shinjinou' else 1)
    return n


def parse(srcs):
    src = srcs[0]
    P = career(srcs)
    ON = othernames(P)
    SN = site_names()
    label = {}   # 名鑑の url → サイトで使う名前
    for (u, d, x), v in ON.items():
        cur = label.get(v, P[v]['name'])
        if SN.get(W.nk(x), 0) > SN.get(W.nk(cur), 0):
            label[v] = x
    for r in W.read_tsv(os.path.join(D, 'names.tsv')):   # 名鑑の頁の名前そのものの字の誤り
        for v, p in P.items():
            if p['name'] == r['wrong']:
                label[v] = r['right']
    print('別名が分かった試合', len(ON), 'サイトの名前に替えた人', [(P[v]['name'], n) for v, n in label.items()])
    rows, seen = [], set()
    title, real = {}, {}
    for url, c in items(src):
        if url in seen:
            continue
        seen.add(url)
        bl = blocks(c)
        if not bl or not bl[0]:
            continue
        head = bl[0][0]
        mh = re.match(r'(.*?)\(([A-Za-z][^()]*)\)\s*\(([^()]*)\)', head)
        if not mh:
            continue
        me = jname(mh[1])
        title[url] = me
        mr = re.search(r'本名：([^<]+?)\s*(?:生年月日|<|$)', c)
        if mr and mr[1] != '不明':
            real[W.nk(me)] = jname(mr[1])
        for b in bl:
            hs = [i for i, ln in enumerate(b) if ln.startswith('■')]
            for k, i in enumerate(hs):
                h = b[i][1:].strip()
                nt = next((ln for ln in b[i + 1:hs[k + 1] if k + 1 < len(hs) else len(b)] if ln.startswith('※')), '')
                T = heading(h, nt)
                if not T:
                    continue
                h = re.sub(r'^1(\d{4}年度)', r'\1', h)
                y = re.match(r'(19\d\d|20\d\d)年度', h)
                end = hs[k + 1] if k + 1 < len(hs) else len(b)
                lines = []
                for ln in b[i + 1:end]:
                    x = bout(ln)
                    if x:
                        lines.append(x)
                    elif ln.startswith('※') and lines:
                        lines[-1]['note'] = lines[-1].get('note', '') + ln
                if T['stage'] not in ('予選', '準々決勝'):
                    lines = lines[:1]
                for nl, x in enumerate(lines):
                    x['nl'] = nl
                    y0, m0 = int(x['date'][:4]), int(x['date'][5:7])
                    fy = y0 - 1 if m0 <= 3 else y0
                    if x['date'] == '1957-04-21':   # 1956年度の全日本新人王決定戦（5階級の名鑑の見出しが全部「1956年度」）
                        m0 = 3
                    if y and not (int(y[1]) == y0 or int(y[1]) == y0 - 1 and m0 <= 3):   # 年の初め（1〜3月）の試合は、その年か前の年の年度
                        print('年度が見出しと違う', url, h, x['date'])
                        rows.append(dict(x, opp0=x['opp'], me=me, url=url, T=T, h=h, fy=None, ybad=True))   # 相手の名鑑に同じ日の同じ試合があるときだけ使う
                        continue
                    rows.append(dict(x, opp0=x['opp'], me=me, url=url, T=T, h=h, fy=int(y[1]) if y else fy))
    # 同じ試合（両方の名鑑）をまとめる
    pre = title   # 名鑑の頁の名前
    title = {u: label.get(u, n) for u, n in title.items()}
    lab = {}   # 名鑑の頁の名前 → サイトの名前（同じ名前の頁が1つだけのもの）
    cntn = {}
    for u, p in P.items():
        cntn[W.nk(p['name'])] = cntn.get(W.nk(p['name']), 0) + 1
    for u, n in label.items():
        if cntn[W.nk(P[u]['name'])] == 1:
            lab[W.nk(P[u]['name'])] = n
    for r in rows:
        r['me'] = title[r['url']]
        v = ON.get((r['url'], r['date'], r['opp']))
        if v:
            r['opp'] = label.get(v, P[v]['name'])
        else:
            r['opp'] = lab.get(W.nk(r['opp']), r['opp'])
    # 見出しの年度と日付が合わない試合の日付の確かめ（作業7 2026-12-21）
    #  ①相手の名鑑（見出しの有る無しに関係なく）に同じ日・裏返しの勝敗の同じ試合がある  ②同じ日・同じ地区の新人王戦が、年度の合う見出しでほかにある
    #  見出しのすぐ下の1試合目だけ（2試合目からは新人王戦でない試合が続いていることが多い）
    FD = {}
    for u, p in P.items():
        for f in p['fights']:
            v = ON.get((u, f['date'], f['opp']))
            FD.setdefault((f['date'], W.nk(p['name'])), []).append((W.nk(P[v]['name']) if v else W.nk(f['opp']), f['res']))
    def jun(r):   # 見出しの年にすると前後の試合と順番が合わない（＝見出しのほうの書き違い）。順番が合うなら日付の書き違いかもしれないので決めない
        ds = sorted(f['date'] for f in P[r['url']]['fights'])
        i, h = ds.index(r['date']), r['h'][:4] + r['date'][4:]
        return i > 0 and h <= ds[i - 1] or i + 1 < len(ds) and h >= ds[i + 1]
    goodday = {}
    for r in rows:
        if not r.get('ybad'):
            goodday.setdefault((r['date'], r['T']['region']), set()).add(r['fy'])
    for r in rows:
        if not r.get('ybad') or r['nl']:
            continue
        me0, opp0 = W.nk(pre[r['url']]), next((W.nk(P[v]['name']) for v in [ON.get((r['url'], r['date'], r['opp0']))] if v), W.nk(r['opp0']))
        ok = (me0, INV.get(r['res'], r['res'])) in FD.get((r['date'], opp0), [])
        gd = goodday.get((r['date'], r['T']['region']), set())
        y0, m0 = int(r['date'][:4]), int(r['date'][5:7])
        if len(gd) == 1:
            r['fy2'] = next(iter(gd))
        elif m0 > 3 and not gd and (ok or y0 >= 1955 and r['T']['region'] in REG4 and jun(r)):   # 1955年からは地区の新人王戦は1年に1回なので、日付の年がその年度（作業7 2026-12-22）
            r['fy2'] = y0
        if r.get('fy2'):
            print('年度を日付から決めた', r['date'], r['me'], r['opp'], r['h'], '→', r['fy2'], '相手の名鑑' if ok else '', '同じ日の同じ地区' if gd else '')
    byname = {}
    for u, n in title.items():
        byname.setdefault(W.nk(n), set()).add(u)
    # 相手の欄の名前の字（本名・旧名・誤字）が相手の名鑑の名前と違う試合：同じ日に「X の名鑑の相手 y」と「Y の名鑑の相手 X」の
    # 2行だけがあり、y の名鑑が無く、X・Y ともその日の新人王戦が1試合だけなら、y は Y と同じ人として Y の名鑑の名前にそろえる（作業2 2026-12-21）
    nm = {r['wrong']: r['right'] for r in W.read_tsv(os.path.join(D, 'names.tsv'))}   # JBC の報告書の本名 → 名鑑のリングネームなど
    for r in rows:
        if r['opp'] in nm and W.nk(nm[r['opp']]) in byname:
            r['opp'] = nm[r['opp']]
    day = {}
    for r in rows:
        day.setdefault(r['date'], []).append(r)
    al = 0
    for d, rs in day.items():
        for a in rs:
            if W.nk(a['opp']) in byname or a.get('ybad'):
                continue
            ka = W.nk(a['me'])
            bs = [b for b in rs if b is not a and W.nk(b['opp']) == ka and W.nk(b['me']) != ka and not b.get('ybad')]
            if len(bs) != 1:
                continue
            b = bs[0]
            kb = W.nk(b['me'])
            if W.nk(a['opp']) == kb:
                continue
            inv = [r for r in rs if ka in (W.nk(r['me']), W.nk(r['opp'])) or kb in (W.nk(r['me']), W.nk(r['opp']))]
            if len(inv) != 2 or any(r['opp'] == a['opp'] and r is not a for r in rs):
                continue
            if W.nk(a['opp']) == W.nk(real.get(kb, '')):
                pass   # 相手の名鑑の「本名」と同じ（リングネームの人）
            elif not set(re.sub(r'[\sー・]', '', a['opp'])) & set(b['me']):   # 字が1つも同じでない名前（別の人かもしれない）はそろえない
                print('?? 相手の名前の字が1つも同じでない', d, a['me'], a['opp'], b['me'])
                continue
            print('そろえた', d, a['opp'], '→', b['me'])
            a['opp_text'] = a['opp']
            a['opp'] = b['me']
            al += 1
    print('相手の欄の名前を相手の名鑑の名前にそろえた', al)
    G = {}
    for r in rows:
        k = (r['date'], frozenset((W.nk(r['me']), W.nk(r['opp']))))
        G.setdefault(k, []).append(r)
    PK = W.read_tsv(os.path.join(D, 'meikan_pick.tsv'))
    out, bad = [], 0
    byday = {}
    for k in G:
        if any(not q.get('ybad') for q in G[k]) or len({W.nk(q['me']) for q in G[k]}) >= 2:   # 年度の合わない見出しの行が1つだけの試合は数えない
            byday.setdefault(k[0], []).append(k)
    for k, rs in sorted(G.items(), key=lambda kv: kv[0][0]):
        if all(q['nl'] for q in rs):   # 「予選」の見出しの下の2試合目から（名鑑の空行が抜けて、敗退したあとの新人王戦でない試合が続いているもの）は入れない。相手の名鑑に見出しがあれば使う（作業7 2026-12-21）
            print('見出しの下の2試合目からなので入れない', k[0], rs[0]['me'], rs[0]['opp'], rs[0]['h'])
            continue
        if any(not q.get('ybad') for q in rs):
            rs = [q for q in rs if not q.get('ybad')]   # 年度の合う見出しの行があれば、合わない行は使わない（前と同じ）
        # 同じ日に、片方の選手が別の字の相手と新人王戦をしている（＝相手の名前の字が名鑑どうしで違う）ものは入れない
        if any(k2 != k and k2[1] & k[1] for k2 in byday.get(k[0], [])):
            print('!! 名前の字が名鑑どうしで違う', k[0], [sorted(k2[1]) for k2 in byday.get(k[0], []) if k2[1] & k[1]])
            bad += 1
            continue
        if any(q['T']['stage'] for q in rs):
            rs = [q for q in rs if q['T']['stage']]   # 回戦の書かれていない見出しは、相手の名鑑に回戦があればそちらを使う
        # 勝敗・階級は合っていて、対抗戦の地区の組か「西軍代表決定戦」かだけが違う：同じ日のほかの試合の見出しに多いほう（作業7 2026-12-21）
        kinds = {(q['T']['region'], q['T']['stage']) for q in rs}
        if len(kinds) == 2 and len({q['T']['div'] for q in rs}) == 1 and all(s in ('対抗戦', '西軍代表決定戦') for _, s in kinds):
            cnt = {kd: len({k2 for k2, r2 in G.items() if k2[0] == k[0] and k2 != k and any((q['T']['region'], q['T']['stage']) == kd for q in r2)}) for kd in kinds}
            hi, lo = sorted(kinds, key=lambda kd: -cnt[kd])
            if cnt[hi] > cnt[lo]:
                T1 = next(q['T'] for q in rs if (q['T']['region'], q['T']['stage']) == hi)
                rs = [dict(q, T=T1) for q in rs]
                print('対抗戦の書き方を同じ日の多いほうに', k[0], rs[0]['me'], rs[0]['opp'], hi, cnt)
        pk = next((f for f in PK if f['date'] == k[0] and frozenset((W.nk(f['fighter1']), W.nk(f['fighter2']))) == k[1]), None)
        if pk:   # 見出しが食い違う試合で、前後の試合（ほかの選手の名鑑）から正しい見出しが分かるもの（meikan_pick.tsv）
            rs = [dict(q, T=heading(pk['heading'])) for q in rs]
        a = rs[0]
        ok = True
        onlystage = True
        for q in rs[1:]:
            same = W.nk(q['me']) == W.nk(a['me'])
            exp = a['res'] if same else {'win': 'loss', 'loss': 'win'}.get(a['res'], a['res'])
            if q['res'] != exp or q['T']['stage'] != a['T']['stage'] or q['T']['div'] != a['T']['div'] or q['T']['region'] != a['T']['region']:
                ok = False
            if q['res'] != exp or q['T']['div'] != a['T']['div'] or q['T']['region'] != a['T']['region'] or q['fy'] != a['fy']:
                onlystage = False
        if not ok and onlystage and a['T']['region'] in REG4 and all(q['T']['stage'] in ('予選', '準々決勝', '準決勝', '決勝') for q in rs):
            # 勝敗・地区・階級・年度は合っていて回戦だけ名鑑どうしで違う：回戦を書かずに「〇〇級新人王戦」として入れる（作業2 2026-12-21）
            T0 = a['T']
            a = dict(a, T=dict(T0, stage='', final=False, title=T0['region'] + (T0['div'] + '級' if T0['div'] else '') + '新人王戦'))
            ok = True
        if not ok:
            print('!! 名鑑どうしで食い違い', a['date'], a['me'], a['opp'], [(q['res'], q['h']) for q in rs])
            bad += 1
            continue
        if any(q.get('ybad') for q in rs):
            # 見出しの年度と日付が合わない行：両方の選手の名鑑に同じ日の試合があれば日付は確か。年度は合っている方の見出し、
            # どちらも合わなければ試合の日の年（1〜3月は前の年度か決められないので入れない）（作業2 2026-12-21）
            f2 = {q['fy2'] for q in rs if q.get('fy2')}
            if not any(not q.get('ybad') for q in rs) and len(f2) == 1:
                rs = [dict(q, fy=next(iter(f2)), ybad=False) for q in rs]
                a = dict(a, fy=next(iter(f2)))
            elif len({W.nk(q['me']) for q in rs}) < 2:
                bad += 1
                continue
            good = [q for q in rs if not q.get('ybad')]
            if good:
                a = dict(good[0], T=a['T'])
            elif int(a['date'][5:7]) > 3:
                a = dict(a, fy=int(a['date'][:4]))
            else:
                bad += 1
                continue
        mine = {W.nk(q['me']) for q in rs}
        if len(mine) == 1 and W.nk(a['opp']) in byname and not any(W.nk(q['me']) == W.nk(a['opp']) for q in rs):
            pass   # 相手の名鑑はあるが、この試合が見出しつきで載っていない（相手の名鑑に見出しが無いだけのことが多い）。片方の名鑑だけで入れる
        T = dict(a['T'])
        ev = re.sub(r'^(\d{4}年度|第\d+回) ', '', T['event'])
        T['event'] = f"{a['fy']}年度 " + ev
        win = {'win': '1', 'loss': '2'}.get(a['res'], a['res'])
        f1, f2 = a['me'], a['opp']
        g1 = next((q['ogym'] for q in rs if W.nk(q['opp']) == W.nk(f1)), '')
        g2 = a['ogym'] or next((q['ogym'] for q in rs if q['ogym'] and W.nk(q['opp']) == W.nk(f2)), '')
        g1, g2 = ('' if NOTGYM.match(g) else g for g in (g1, g2))
        tn = ''
        adv = ''
        if win == 'draw':   # 引き分けは、規定（優勢点など）で勝ち上がった選手を名鑑の「※」の行から
            ads = set()
            for q in rs:
                n = q.get('note', '')
                mk = re.search(r'規定により\s*(\S+?)の勝者扱い', n)
                if mk:
                    c = [x for x in (f1, f2) if x.startswith(re.sub(r'\s', '', mk[1]))]
                    ads.add(c[0] if len(c) == 1 else '?')
                elif re.search(r'獲得|勝ち上が|勝者扱い', n):
                    ads.add(q['me'] if W.nk(q['me']) in (W.nk(f1), W.nk(f2)) else '?')
                elif '敗退' in n:
                    ads.add(q['opp'])
            if len(ads) == 1 and '?' not in ads:
                adv = ads.pop()
                tn = f'規定により{adv}の勝者扱い'
        wn = f1 if win == '1' else f2 if win == '2' else adv
        if wn and T['final']:
            tn = (tn + '。' if tn else '') + f"{wn}が{T['region']}{T['div'] + '級' if T['div'] else ''}新人王"
        rd = next((q['round'] for q in rs if q['round']), '')
        # 全日本新人王決定戦は 1997年から毎年12月に後楽園ホールで開催（日本語版 Wikipedia「全日本新人王決定戦」の「歴史」「概要」）。名鑑に会場は無いので、12月のものだけそれを入れる
        ven = '東京・後楽園ホール' if T['event'].endswith('全日本新人王決定戦') and a['date'][5:7] == '12' and a['date'] >= '1997' else ''
        mt = method(a['how'], win, rd, a['end'])
        for q in rs[1:]:   # もう片方の名鑑のほうがくわしければ（「判定」に対して「判定3-0」）そちらを使う（作業7 2026-12-22）
            m2 = method(q['how'], win, rd, q['end'])
            if mt and m2.startswith(mt) and re.fullmatch(r'判定\d-\d', m2):
                mt = m2
        out.append({'date': a['date'], 'venue': ven, 'fighter1': f1, 'fighter2': f2, 'winner': win, 'method': mt, 'round': rd, 'time': '',
                    'weight': T['div'] + '級' if T['div'] else '', 'title': T['title'], 'tnote': tn, 'url': ' '.join(sorted({q['url'] for q in rs})),
                    'gym1': g1, 'gym2': g2, 'event': T['event']})
    # 手で直す行（data/boxing_shinjinou/meikan_fix.tsv：date, fighter1, fighter2, col, value, note。col が drop ならその行を入れない）
    fx = W.read_tsv(os.path.join(D, 'meikan_fix.tsv'))
    for f in fx:
        for o in list(out):
            if o['date'] == f['date'] and {o['fighter1'], o['fighter2']} == {f['fighter1'], f['fighter2']}:
                if f['col'] == 'drop':
                    out.remove(o)
                else:
                    o[f['col']] = f['value']
    with open(os.path.join(D, 'meikan.tsv'), 'w', encoding='utf-8', newline='') as fp:
        fp.write('\t'.join(COLS) + '\n')
        for o in out:
            fp.write('\t'.join(str(o[c]).replace('\t', ' ').replace('\n', ' ') for c in COLS) + '\n')
    print('名鑑', len(title), '人', '新人王戦の行', len(rows), '試合', len(out), '食い違いで外した', bad)


def same_bout(m, o):
    return W.days(o['date'], m['date']) <= 2 and ({W.nk(m['fighter1']), W.nk(m['fighter2'])} & {W.nk(o['fighter1']), W.nk(o['fighter2'])}) and (o['weight'] == m['weight'] or not o['weight'] or not m['weight'])


def aliases(man, old):
    """記事の戦績表と名鑑の両方にある試合で、片方の選手の名前が同じで、もう片方の名前の字だけが違うもの（國見泰央／国見泰央など）は、
       名鑑の名前 → 記事の名前 の対応にする（選手ページを1つにするため）。1つの名前が2つ以上の名前に対応するものは使わない"""
    A = {}
    for m in man:
        for o in old:
            if not same_bout(m, o):
                continue
            m1, m2, o1, o2 = (W.nk(x) for x in (m['fighter1'], m['fighter2'], o['fighter1'], o['fighter2']))
            for a, b, c, d in ((m1, m2, o1, o2), (m2, m1, o2, o1), (m1, m2, o2, o1), (m2, m1, o1, o2)):
                if a == c and b != d:
                    src = m['fighter2'] if b == m2 else m['fighter1']
                    dst = o['fighter2'] if d == o2 else o['fighter1']
                    A.setdefault(src, set()).add(dst)
    return {k: next(iter(v)) for k, v in A.items() if len(v) == 1}


def merge():
    old = W.read_tsv(os.path.join(D, 'bouts.tsv'))
    man = W.read_tsv(os.path.join(D, 'meikan.tsv'))
    AL = aliases(man, old)
    print('名前の字の対応（名鑑→記事）', len(AL), sorted(AL.items())[:30])
    add, conflict = [], 0
    for m in man:
        m = dict(m)
        for n in ('fighter1', 'fighter2'):
            m[n] = AL.get(m[n], m[n])
        m['tnote'] = re.sub('|'.join(map(re.escape, AL)) or '^$', lambda x: AL[x[0]], m['tnote']) if AL else m['tnote']
        hit = [o for o in old if same_bout(m, o)]
        if hit:
            o = hit[0]
            w = m['winner'] if W.nk(o['fighter1']) == W.nk(m['fighter1']) else {'1': '2', '2': '1'}.get(m['winner'], m['winner'])
            if w != o['winner']:
                conflict += 1
                print('!! 記事と名鑑で勝敗が違う', m['date'], m['fighter1'], m['fighter2'], m['winner'], o['winner'])
            continue
        if any(same_bout(m, a) for a in add):
            continue
        add.append({c: m.get(c, '') or '' for c in COLS})
    allr = old + add
    allr.sort(key=lambda o: (o['date'], o['fighter1']))
    with open(os.path.join(D, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        fp.write('\t'.join(COLS) + '\n')
        for o in allr:
            fp.write('\t'.join(str(o.get(c, '') or '').replace('\t', ' ') for c in COLS) + '\n')
    print('足した', len(add), '記事と勝敗が違う', conflict, '計', len(allr))


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'parse':
        parse(sys.argv[2:])
    elif len(sys.argv) >= 2 and sys.argv[1] == 'merge':
        merge()
    else:
        print(__doc__)
