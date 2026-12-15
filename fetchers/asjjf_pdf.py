"""ASJJF の2013年9月〜2020年2月の日本の大会（dumau.asjjf.org）の対戦表（区分ごとの PDF）と公式の入賞者から、試合を入れる（作業G 2026-12-15）

出典：https://dumau.asjjf.org/main/bracketsList/<大会番号> の一覧 → https://files.asjjf.org/brackets//<大会番号>/<区分番号>/<枚>.pdf。
対戦表は大会の前に作られたもので勝ち上がりは書かれていないので、公式の入賞者（data/podium.tsv、出典が eventResults/<大会番号>）の順位と合わせ、
勝ち負けがはっきり決まる試合（決勝・準決勝・3人の区分の一部）だけを入れる。決まりは fetchers/bt_bracket.py の頭に書いたものと同じ
（同じ所属どうし・入賞者に無い選手の試合・表と順位が食い違う区分は入れない。3位決定戦も相手が分からないので入れない）。

読む大会：data/auto/asjjf_pdf/targets.tsv（大会番号・サイトの大会番号・日付・大会名・会場）。読んだ大会は done.tsv。
出す所：data/auto/asjjf_pdf/（events・bouts・gyms・mats・done.tsv）。build.py は data/bjj_reports と同じように読む。
動かし方：GitHub Actions の asjjf_pdf.yml（全部読み終わったら何もしない）。pdfplumber が要る。
"""
import collections, concurrent.futures, io, os, re, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))   # divja.py
import bt_bracket as BT   # noqa: E402
from common import UA   # noqa: E402  このサイトの取り込みだと分かる名乗り（robots.txt は一般の取り込みを許している）
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'data', 'auto', 'asjjf_pdf')
BT.OUT = OUT   # add() の書き出し先
nk = BT.nk


def get(u, tries=3):
    for i in range(tries):
        try:
            time.sleep(0.4)   # 相手のサイトに負担をかけない
            return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=40).read()
        except Exception as e:
            err = e
            if getattr(e, 'code', 0) in (403, 404):
                break
            time.sleep(2 * (i + 1))
    print('ERR', u, err)
    return b''


def words(b):
    import pdfplumber
    pg = pdfplumber.open(io.BytesIO(b)).pages[0]
    return [((w['x0'] + w['x1']) / 2, (w['top'] + w['bottom']) / 2, w['size'], nk(w['text']).strip()) for w in pg.extract_words(keep_blank_chars=True, x_tolerance=3, extra_attrs=['size'])]


def chart(W):
    """1枚の対戦表 → 見出し・人数・枚数・選手（位置・名前・所属）・試合番号の位置"""
    base = next((y for x, y, s, t in W if t == 'Max Weight'), 78)   # 大会名が2行だと、全体が下にずれる
    W = [(x, y - base + 78, s, t) for x, y, s, t in W]
    h = sorted((x, t) for x, y, s, t in W if 80 < y < 92 and x < 235 and not re.fullmatch(r'Max Weight|Bracket|\d+', t))
    num = sorted((x, t) for x, y, s, t in W if 92 < y < 103 and t.isdigit())
    if len(num) < 2:
        return None
    nodes = sorted((x, y) for x, y, s, t in W if y > 125 and re.fullmatch(r'\d+\s*-\s*\d+', t))
    left = sorted((y, s, t) for x, y, s, t in W if y > 125 and x < 260 and not re.fullmatch(r'\d+\s*-\s*\d+', t) and t)
    ent = []
    for y, s, t in left:
        if s > 10:
            if ent and y - ent[-1][0] < 18 and not ent[-1][2]:
                ent[-1][1] += ' ' + t   # 2行にまたがる名前
            else:
                ent.append([y, t, ''])
        elif ent:
            ent[-1][2] = (ent[-1][2] + ' ' + t).strip()
    return dict(title=re.sub(r'\s+', ' ', ' '.join(t for _, t in h)).strip(), n=int(num[0][1]), sheets=int(num[1][1]), ent=[tuple(e) for e in ent], nodes=nodes)


def tree(d):
    """対戦表の形。選手が4人以上の表の、いちばん右の番号は3位決定戦なので除く"""
    if 'tree' in d:   # asjjf_html.py（絵の枠のつながりから作った木）
        return d['tree']
    E, N = d['ent'], d['nodes']
    if d['sheets'] != 1 or len(E) != d['n'] or d['n'] < 2:
        return None
    if d['n'] == 2:
        return ('T', (0, 1), E)
    if d['n'] == 3:
        return ('3', E) if len(N) == 3 else None
    if len(N) == d['n']:
        N = sorted(N)[:-1]
        if len(N) > 1 and N[-1][0] > d['nodes'][-1][0] - 8:
            return None
    return BT.tree(dict(n=d['n'], ent=E, nodes=N, title=d['title'], tol=22, gap=8))


LIST = 'https://dumau.asjjf.org/main/bracketsList/'
dk = lambda s: re.sub(r'\s+', ' ', s or '').strip().lower()


def bouts(d, rs):
    """rs＝同じ区分の入賞者（podium.tsv の行）"""
    t = tree(d)
    if not t:
        return None, '読めない形'
    E = t[1] if t[0] == '3' else t[2]
    rs = [dict(r, place=int(r['place'])) for r in rs if (r['place'] or '').isdigit()]
    pl = BT.assign(E, rs)
    place = lambda i: rs[pl[i]]['place'] if i in pl else 9
    ps = [r['place'] for r in rs]
    if ps.count(1) != 1 or ps.count(2) != 1 or sorted(place(i) for i in range(len(E)))[:2] != [1, 2]:
        return None, '1・2位がそろわない'
    B = []
    if t[0] == '3':
        o = {place(i): i for i in range(3)}
        B.append((o[1], o[2], '決勝'))
        if o.get(3) in (0, 1):
            l = o[3]
            B += [(1 - l, l, '1回戦'), (2, l, '準決勝')]
    else:
        a, b = [x for x in t[1]]
        La, Lb = BT.leaves(a), BT.leaves(b)
        i1, i2 = [next(i for i in range(len(E)) if place(i) == p) for p in (1, 2)]
        if (i1 in La) == (i2 in La):
            return None, '表と順位が合わない'
        B.append((i1, i2, '決勝'))
        for side in (a, b):
            if isinstance(side, int):
                continue
            w = i1 if i1 in BT.leaves(side) else i2
            other = side[0] if w in BT.leaves(side[1]) else side[1]
            th = [i for i in BT.leaves(other) if place(i) == 3]
            same = [i for i in BT.leaves(side) if place(i) == 3]
            if len(th) == 1 and len(same) == 1:
                B.append((w, th[0], '準決勝'))
            elif same:
                return None, '表と順位が合わない'
    out = []
    for w, l, lab in B:
        x, y = rs[pl[w]], rs[pl[l]]
        tm = [BT.bonsai(E[w][2]), BT.bonsai(E[l][2]), BT.bonsai(x['team']), BT.bonsai(y['team'])]
        if tm[0] == tm[1] or (tm[2] and tm[2] == tm[3]):
            continue
        out.append(dict(div=rs[0]['division'], lab=lab, a=re.sub(r'\s+', ' ', x['name_ja'] or x['name_en']).strip(), b=re.sub(r'\s+', ' ', y['name_ja'] or y['name_en']).strip(), ta=x['team'] or E[w][2], tb=y['team'] or E[l][2]))
    return out, ''


def event(no, pod, ex):
    """1つの大会。pod＝区分（小文字）→ 入賞者の行"""
    h = get('https://dumau.asjjf.org/main/bracketsList/' + no).decode('utf-8', 'replace')
    us = list(dict.fromkeys(re.findall(r'https://files\.asjjf\.org/brackets//?%s/\d+/\d+\.pdf' % no, h)))
    st = collections.Counter(PDF=len(us))
    out = []
    for u, b in zip(us, ex.map(get, us)):
        if b[:5] != b'%PDF-':
            st['取れない'] += 1
            continue
        try:
            d = chart(words(b))
        except Exception as e:
            d = None
        if not d:
            st['読めない'] += 1
            continue
        if d['n'] < 2:
            st['1人'] += 1
            continue
        rs = pod.get(dk(d['title']))
        if not rs:
            st['入賞者の区分なし'] += 1
            continue
        r, why = bouts(d, rs)
        if r is None:
            st[why] += 1
            continue
        st['区分'] += 1
        out += r
    return out, st


def prior():
    """試合レポートの記事（data/bjj_reports）から先に入っている試合：サイトの大会番号 → （区分の帯・体重・女子, 年代, 段階）の一覧"""
    D = os.path.join(ROOT, 'data', 'bjj_reports')
    ev = {r['event_id']: r['date'] for r in BT.read(os.path.join(D, 'events.tsv'))}
    lb = {(m['date'], m['fighter1'], m['fighter2']): m['label'] for m in BT.read(os.path.join(D, 'mats.tsv'))}
    out = collections.defaultdict(list)
    for b in BT.read(os.path.join(D, 'bouts.tsv')):
        out[b['event_id']].append((BT.feat(b['weight']), age(b['weight']), lb.get((ev.get(b['event_id']), b['fighter1'], b['fighter2']), '')))
    return out


def age(d):
    m = re.search(r'(アダルト|マスター|シニア|ジュブナイル)\s*(\d?)', nk(d))
    return m[0].replace(' ', '') if m else ''


def known(o, pr):
    """同じ区分の同じ段階の試合が記事から入っているか（名前の書き方が違う同じ試合を二重にしないため）"""
    import divja
    j = divja.div_ja(o['div'])
    f, a = BT.feat(j), age(j)
    return any(x[0] == f and (not x[1] or not a or x[1] == a) and (not x[2] or x[2] == o['lab']) for x in pr)


def main():
    lim = time.time() + 60 * float(os.environ.get('MAX_MIN') or 60)
    ids = (os.environ.get('IDS') or '').split()
    done = {r['no'] for r in BT.read(os.path.join(OUT, 'done.tsv'))}
    T = [r for r in BT.read(os.path.join(OUT, 'targets.tsv')) if r['no'] not in done and (not ids or r['no'] in ids)]
    P = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in BT.read(os.path.join(ROOT, 'data', 'podium.tsv')):
        m = re.search(r'(?:dumau|www)\.asjjf\.org/(?:main/)?eventResults/(\d+)', r['source_url'] or '')
        if m:
            P[m[1]][dk(r['division'])].append(r)
    PR = prior()
    fails = 0
    ex = concurrent.futures.ThreadPoolExecutor(3)
    for r in T:
        if time.time() > lim:
            print('時間切れ。残りは次の回')
            break
        bs, st = event(r['no'], P[r['no']], ex)
        n0 = len(bs)
        bs = [o for o in bs if not known(o, PR[r['event_id']])]
        st['記事から入っている'] += n0 - len(bs)
        if not st['PDF']:
            fails += 1
            print(r['no'], r['date'], r['name'], '対戦表の一覧が取れない')
            if fails >= 3:   # 断られているときは続けない
                break
            continue
        fails = 0
        src = LIST + r['no']
        bo, gy, mt = BT.to_rows(bs, r['event_id'], r['date'], r['name'], src, en=True)
        print(r['no'], r['date'], r['name'], '試合', len(bo), dict(st), flush=True)
        if bo:
            BT.add('events', [dict(event_id=r['event_id'], promotion=r['promotion'], date=r['date'], name=r['name'], venue=r['venue'], sources=src)])
            BT.add('bouts', bo); BT.add('gyms', gy); BT.add('mats', mt)
        p = os.path.join(OUT, 'done.tsv')
        new = not os.path.exists(p)
        with open(p, 'a', encoding='utf-8') as h:
            h.write(('no\tdate\tevent_id\tbouts\tnote\n' if new else '') + '\t'.join([r['no'], r['date'], r['event_id'], str(len(bo)), '・'.join(f'{k}{v}' for k, v in st.items())]) + '\n')


if __name__ == '__main__':
    main()
