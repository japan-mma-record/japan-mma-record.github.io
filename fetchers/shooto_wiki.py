"""アマチュア修斗・修斗グラップリングの1994〜2011年の公式結果（「修斗クロニクル」 w.atwiki.jp/shooto の大会のページ。SHOOTO NEWS の公式結果の写し）を読む（作業F、2026-12-15。一度だけ）。

使い方: python3 fetchers/shooto_wiki.py ページ.json _site
  ページ.json は {ページ番号: [題名, 本文, 年]}（GitHub Actions の peek.yml で読んだページを文字だけにしたもの）。
書く場所：data/ama_shootowiki/（アマチュア修斗。団体 shooto_ama）・data/ama_shootowikig/（修斗グラップリング。団体 shooto_grappling）の events.tsv・bouts.tsv、
標準出力に 修斗グラップリングの大会の入賞者（data/podium.tsv の形）と、サイトにもうある大会（data/event_fixes.tsv の source の行）。
記事の形：
  【第5試合】ミドル級1回戦 4分1ラウンド
  ○下林 義尚（京都/PUREBRED京都）
  一本　1'14"
  ×江藤　亨（三重/ALIVE小牧）
  ※三角絞め
勝者は○×の印だけで決める。不戦・中止・欠場は入れない。「S」「TS」は一本、「F」は旗判定、「判定 21-26」「組技ポイント 5-12」は勝者の点を先に書く。
"""
import collections
import csv
import datetime
import difflib
import json
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']
MARK = {'○': 'w', '〇': 'w', '◯': 'w', '×': 'l', '✕': 'l', '●': 'l', '△': 'd', '▲': 'd'}
HEAD = re.compile(r'^【(.*?第\s*\d+\s*試合)】\s*(.*)$')
PERSON = re.compile(r'^([○〇◯×✕●△▲])\s*(.+)$')
nk = lambda s: unicodedata.normalize('NFKC', s or '')


def person(s):
    """「志田 裕幸（千葉/和術慧舟會東京本部）＝リングネーム ※…」→（名前, 所属, 欠場か）"""
    s = re.sub(r'[※＝].*$', '', s).strip()
    m = re.match(r'^([^（(]+?)\s*[（(]\s*(.*?)\s*[)））]?\s*(欠場|棄権|不戦.*)?\s*$', s)
    if not m:
        return re.sub(r'\s+', ' ', s.replace('　', ' ')).strip(), '', False
    n = re.sub(r'\s+', ' ', m[1].replace('　', ' ')).strip()
    g = m[2].replace('　', ' ').strip(' )）')
    g = re.sub(r'^[^/／]{1,12}[/／]', '', g) if re.search(r'[/／]', g) else g
    return n, '' if g in ('無所属', 'フリー', '無し', '所属なし') else g.strip(), bool(m[3])


def method(line, techs, win, title):
    """決まり手の行 → (決まり手, R, 時間)。読めないときは None"""
    t = re.sub(r'\s+', ' ', nk(line).replace('′', "'").replace('’', "'").replace('‘', "'").replace('″', '"').replace('”', '"').replace('“', '"')).strip()
    if re.search(r'不戦|中止|欠場|不成立|勝敗なし|versus|参考', t):
        return None
    if re.search(r'→', t):
        return None
    tm = re.search(r"(\d{1,2})'\s*(\d{2})", t) or re.search(r'(?<![\d-])(\d{1,2}):(\d{2})(?!\d)', t) if not re.match(r'(組技)?ポイント|判定|旗', t) else None
    tm = tm or re.search(r'(\d)分(\d{1,2})秒', t)
    time = f'{int(tm[1])}:{int(tm[2]):02d}' if tm else ''
    rd = re.search(r'(\d)\s*R', t)
    ext = '延長' if '延長' in t else ''
    rnd = rd[1] if rd and not ext else ''
    if not rnd and time and not ext and not re.search(r'[×x✕]\s*[2-9]|[2-9]\s*(R|ラウンド)', nk(title)):
        rnd = '1'
    tech = re.sub(r"^.*?\d+'\s*\d+[\"']*", '', t).strip() if tm else ''
    if not tech or re.match(r'^(TKO|反則|[\d\s+-]+$)', tech):
        tech = techs or ''
    head = re.match(r'(?:延長\s*R?\s*)?(テクニカル一本|TS一本|TS 一本|一本|TS|S|TKO|K\.?O\.?|反則失格|反則|失格)(?=\s|$|\d)', t)
    if head:
        h = {'テクニカル一本': '一本', 'TS一本': '一本', 'TS 一本': '一本', 'TS': '一本', 'S': '一本', '反則失格': '失格', '反則': '反則', 'K.O.': 'KO'}.get(head[1], head[1])
        if h == '反則' and re.search(r'\d-\d', t):
            return None
        return h + (f'（{tech}）' if tech else ''), rnd, time
    sc = re.findall(r'(-?\d+)\s*(?:--?|:)\s*(-?\d+)', re.sub(r'\+F', '', t))

    def s(a):
        x, y = int(a[0]), int(a[1])
        if win == '2':
            x, y = y, x
        return f'{x}-{y}' if x >= y or win == 'draw' else ''   # 勝者の点の方が低い（書き間違い・順番の違い）ときは点を書かない
    tail = re.match(r"(?:\d\s*R\s*)?\d+'\s*\d+[\"']*\s*(反則失格|失格|TKO|KO)$", t)
    if tail:
        return {'反則失格': '失格'}.get(tail[1], tail[1]) + (f'（{techs}）' if techs and tail[1] in ('TKO', 'KO') else ''), rnd, time
    if re.match(r'(延長\s*R?\s*)?(旗判定|F\s)', t) and sc:
        return f'{ext}旗判定{s(sc[0])}', '', ''
    if re.match(r'(延長\s*R?\s*)?レフ[ェリ]\S*判定', t):
        return f'{ext}レフェリー判定', '', ''
    if re.match(r'(組技\s*)?ポイント', t) and sc:
        return f'ポイント{s(sc[0])}', '', ''
    if re.match(r'(延長\s*)?判定', t) and sc:
        return f'{ext}判定（{s(sc[0])}）'.replace('（）', ''), '', ''
    if re.match(r'(ドロー|引き?分け)', t):
        return 'ドロー' + (f'（{s(sc[0])}）' if sc else ''), '', ''
    if re.fullmatch(r'\d+-\d+', t):
        return f'ポイント{s(sc[0])}', '', ''
    if re.match(r'テクニカル判定', t) and sc:
        return f'テクニカル判定（{s(sc[0])}）', rnd, time
    return None


def bouts(body):
    L = [x.strip('　 \t') for x in body.split('\n')]
    out, bad = [], []
    idx = [i for i, l in enumerate(L) if HEAD.match(nk(l[:20]).replace('[', '【') if False else l)] + [len(L)]
    for a, b in zip(idx, idx[1:]):
        h = HEAD.match(L[a])
        blk = L[a + 1:min(b, a + 14)]
        ps = [(i, PERSON.match(x)) for i, x in enumerate(blk) if PERSON.match(x)]
        if len(ps) == 1 and len(blk) >= 3 and ps[0][0] in (0, 2) and re.match(r'^[^※【]+[（(].+[）)]?$', blk[2 - ps[0][0]]):
            # 片方の印が落ちている記事：もう片方の印だけで決まる
            k0, o = ps[0][0], {'w': '×', 'l': '○'}.get(MARK[ps[0][1][1]])
            if o:
                ps = sorted(ps + [(2 - k0, PERSON.match(o + blk[2 - k0].lstrip('-－‐※')))])
        if len(ps) < 2 or ps[1][0] - ps[0][0] > 4:
            bad.append((L[a], blk[:4]))
            continue
        (i, p), (j, q) = ps[0], ps[1]
        m1, m2 = MARK[p[1]], MARK[q[1]]
        win = {('w', 'l'): '1', ('l', 'w'): '2', ('d', 'd'): 'draw'}.get((m1, m2))
        title = re.sub(r'\s+', ' ', nk(h[2])).strip()
        techs = next((re.sub(r'^※+\s*', '', x) for x in blk[j + 1:j + 2] if x.startswith('※') and not re.match(r'※※|※\s*[［\[]', x)), '')
        techs = re.sub(r'\s+', '', nk(techs)) if len(techs) <= 30 and not re.search(r'選手|減点|欠場|時間', techs) else ''
        ln = next((x for x in blk[i + 1:j] if x and not x.startswith(('※', '＝', '(', '（'))), '')
        mt = method(ln, techs, win, title) if ln and win else None
        n1, g1, x1 = person(p[2])
        n2, g2, x2 = person(q[2])
        if not mt or x1 or x2 or not n1 or not n2:
            if not re.search(r'不戦|中止|欠場|不成立|versus', ' '.join(blk[:5])):
                bad.append((L[a], blk[:4]))
            continue
        me, rnd, tm = mt
        if win == 'draw' and not re.match('ドロー', me):
            me = 'ドロー' + (f'（{me}）' if '（' not in me else me[me.index('（'):])
        out.append([re.sub(r'\s', '', nk(h[1])), title, n1, g1, n2, g2, win, me, rnd, tm])
    return out, bad


def podium(body):
    """■ の区分ごとの 優勝・準優勝・３位（と、次の行のもう1人の３位）"""
    out, div, last = [], '', 0
    for l in body.split('\n'):
        l = l.strip('　 \t')
        if l.startswith('■'):
            div, last = re.sub(r'[/／]?\s*(\d*\s*名?(参加|名).*|\d+\s*参加.*)$', '', nk(l[1:])).strip(' /／（('), 0
            continue
        if l.startswith('【') or not div:
            last = 0
            if l.startswith('【'):
                div = ''
            continue
        m = re.match(r'^(優\s*勝|準\s*優\s*勝|[3３]\s*位)[\s　:：]+(.+)$', l)
        if m:
            last = 1 if nk(m[1]).replace(' ', '') == '優勝' else 2 if '準' in m[1] else 3
            s = m[2]
        elif last == 3 and re.match(r'^[^┏┗┃│┌└┣┫━※■【｜|]+[（(][^）)]+[)）]?$', l):
            s, last = l, 0
        else:
            last = 0
            continue
        n, g, x = person(s)
        if n and not x and re.search(r'[（(]', s) and not re.search(r'該当|なし', n):
            out.append((div, 1 if '優' in (m[1] if m else '') and '準' not in m[1] else 2 if m and '準' in m[1] else 3, n, g))
    return out


def meta(title, body, year):
    b = nk(body)
    d = re.search(r'\[\s*(?:開催)?日\s*[時程](?:/会場)?\s*\]\s*([^\n]*)', b)
    txt = (d[1] if d else '') or (re.search(r'(?:【日時】|日時\s*:)\s*([^\n]*)', b) or ['', ''])[1]
    head = b.split('最終更新', 1)[-1].split('\n', 1)[-1][:900]
    W = r'\s*(?:[（(]([月火水木金土日]))?'
    cand = [m.groups() for x in (txt, head) for m in re.finditer(r'((?:19|20)\d\d)年\s*(\d+)月\s*(\d+)日' + W, x)]
    if year:
        cand += [(str(year), *m.groups()) for m in re.finditer(r'(\d+)月\s*(\d+)日' + W, txt)]
    best = None
    for y, mo, da, w in cand:
        try:
            dt = datetime.date(int(y), int(mo), int(da))
        except ValueError:
            continue
        ok = bool((not w or '月火水木金土日'[dt.weekday()] == w) and (not year or int(year) == dt.year))
        if best is None or (ok and not best[1]):
            best = (dt, ok)
    if not best:
        return None
    dt, ok = best
    v = re.search(r'\[\s*会\s*場\s*\]\s*([^\n]*)', b) or re.search(r'^会場\s*:\s*([^\n]+)', b, re.M)
    ven = (v[1] if v else '').strip()
    ven = re.sub(r'^[^/]{1,14}/\s*', '', ven)
    return dt.isoformat(), ok, ven


def main():
    pages = json.load(open(sys.argv[1], encoding='utf-8'))
    site = sys.argv[2]
    evs = {e[0]: e for e in json.load(open(os.path.join(site, 'data', 'events.json'), encoding='utf-8'))}
    sb = json.load(open(os.path.join(site, 'data', 'bouts.json'), encoding='utf-8'))
    key = lambda s: re.sub(r'[\s・]', '', nk(s)).replace('髙', '高').replace('﨑', '崎')
    day = collections.defaultdict(list)
    for e in evs.values():
        day[e[1]].append(e[0])
    out = {k: ([], []) for k in ('ama_shootowiki', 'ama_shootowikig')}
    pod, fix, log = [], [], []
    for pid, (title, body, year) in sorted(pages.items(), key=lambda z: int(z[0])):
        bs, bad = bouts(body)
        if not bs and not re.search(r'^優\s*勝', body, re.M):
            continue
        mt = meta(title, body, year)
        if not mt:
            log.append(('日付なし', pid, title))
            continue
        date, ok, ven = mt
        if not ok:
            log.append(('日付の食い違い', pid, title, date, year))
            continue
        url = f'https://w.atwiki.jp/shooto/pages/{pid}.html'
        nm = title
        g = 'グラップリング' in title or bool(re.match(r'GRIP|闘裸男トーナメント|コパ・', title))
        mine = {frozenset((key(x[2]), key(x[4]))) for x in bs}
        hit = None
        for k in (0, -1, 1):
            for eid in day[(datetime.date.fromisoformat(date) + datetime.timedelta(days=k)).isoformat()]:
                th = {frozenset((key(x[1] if isinstance(x[1], str) else ''), key(x[3] if isinstance(x[3], str) else ''))) for x in sb.get(eid, [])}
                names = {key(v) for x in sb.get(eid, []) for v in x if isinstance(v, str)}
                n = sum(1 for p in mine if p <= names)
                if n >= 2 and (not hit or n > hit[1]):
                    hit = (eid, n, len(sb.get(eid, [])), evs[eid][2], evs[eid][3])
        for x in bad:
            log.append(('読めない', pid, title, x[0], ' / '.join(x[1])))
        D = 'ama_shootowikig' if g else 'ama_shootowiki'
        if hit:
            log.append(('サイトにある', pid, title, date, *map(str, hit), str(len(bs))))
            if hit[3] not in ('shooto_ama', 'shooto_grappling'):
                continue
            fix.append((hit[0], url))
            nm = hit[4]
            # その大会にもうある試合のうち、名前の字が少し違うだけのものは足さない
            old = [(key(x[2]), key(x[4])) for x in sb[hit[0]]]
            sim = lambda a, b: a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.5
            def near(x):
                a, b = key(x[2]), key(x[4])
                if any({a, b} == {p, q} for p, q in old):
                    return False   # 同じ試合（build.py が所属などを足す）
                return any((a == p and sim(b, q)) or (b == q and sim(a, p)) or (a == q and sim(b, p)) or (b == p and sim(a, q)) or (sim(a, p) and sim(b, q)) or (sim(a, q) and sim(b, p)) for p, q in old)
            for x in bs:
                if near(x):
                    log.append(('似た試合', pid, title, x[2], x[4], x[6]))
            bs = [x for x in bs if not near(x)]
        if date == '2006-01-29' and g:
            nm = title = '第1回中国修斗グラップリングトーナメント'   # 前から data/podium.tsv にある大会名
        if bs:
            out[D][0].append([pid, date, title, ven, url])
        for i, x in enumerate(bs, 1):
            t = x[1]
            if g and not re.search('グラップリング|柔術', t):
                t = 'グラップリング ' + t
            out[D][1].append([pid, i, x[0], t, *x[2:], ''])
        if g:
            for d, pl, n, gy in podium(body):
                if not re.search('グラップリング|柔術', d):
                    d = 'グラップリング ' + d
                pod.append(['shooto_grappling', date, nm, d, pl, re.sub(r'(?<=[一-龥ぁ-んァ-ヶ々ー]) (?=[一-龥ぁ-んァ-ヶ々])', '', n), '', gy, url, ven, ''])
    for D, (e, b) in out.items():
        os.makedirs(os.path.join(ROOT, 'data', D), exist_ok=True)
        for fn, hd, rows in (('events.tsv', EV, sorted(e, key=lambda r: r[1])), ('bouts.tsv', BT, b)):
            with open(os.path.join(ROOT, 'data', D, fn), 'w', encoding='utf-8', newline='') as f:
                csv.writer(f, delimiter='\t', lineterminator='\n', quoting=csv.QUOTE_NONE, quotechar=None, escapechar='\\').writerows([hd] + rows)
        print(D, len(e), len(b), file=sys.stderr)
    json.dump({'podium': pod, 'fix': fix, 'log': log}, sys.stdout, ensure_ascii=False)


if __name__ == '__main__':
    main()
