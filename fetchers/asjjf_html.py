"""ASJJF の2025年10〜12月ごろの大会の対戦表（files.asjjf.org/public/brackets/<大会番号>/<区分番号>.html）と公式の入賞者から、試合を入れる（作業G 2026-12-15）

www.asjjf.org/main/bracketsList/<大会番号>（大会のページの「Brackets」）の一覧は2020年以降のほとんどの大会で見られるが、
区分ごとの表のファイルは消えていて（404）、2026年12月15日に残っていたのは 1748・1749・1778・1779 の4大会だけだった（363大会を1件ずつ確かめた）。
表は大会の前の組み合わせで勝ち上がりは書かれていないので、fetchers/asjjf_pdf.py と同じ決まりで、公式の入賞者の順位と合わせて
勝ち負けがはっきり決まる試合（決勝・準決勝・3人の区分の一部）だけを入れる。書き出す所も同じ data/auto/asjjf_pdf/。
使い方：IDS="1748 1749" python3 fetchers/asjjf_html.py（GitHub Actions の asjjf_html.yml、手動）
"""
import collections, concurrent.futures, html, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import asjjf_pdf as P   # noqa: E402
BT = P.BT


def sheet(svg):
    """1枚の絵 → (見出し, 人数, 枚, 全部の枚数, 木, 選手の一覧, 左の列の枠の数)。木の葉は選手の番号か、名前の無い枠は ('枠', 上から何番目)"""
    tx = [(float(x), float(y), i or '', re.sub(r'\s+', ' ', html.unescape(t)).strip()) for i, x, y, t in
          re.findall(r'<text[^>]*?(?:id="([^"]*)")?\s*transform="matrix\(\S+ 0 0 1 ([\d.]+) ([\d.]+)\)"[^>]*>([^<]*)</text>', svg)]
    g = lambda k: next((t for x, y, i, t in tx if i.startswith(k)), '')
    m = re.match(r'(\d+)\s*/\s*(\d+)', g('BRACKETSTOTALNAME'))
    box = []
    for b in re.findall(r'id="container_[^"]*">\s*<g>\s*<path d="M([\d.]+),([\d.]+)\s*v([\d.]+)\s*H([\d.]+)', svg):
        x1, y0, h, x0 = map(float, b)
        box.append(dict(x0=x0, x1=x1, y=y0 + h / 2, y0=y0, y1=y0 + h))
    for x, y, i, t in tx:
        for b in box:
            if b['x0'] < x < b['x1'] and b['y0'] < y < b['y1'] and t:
                if i.startswith('FIGHTER'):
                    b['name'] = t
                elif i.startswith('ACADEMY'):
                    b['team'] = t
    con = []
    for grp in re.findall(r'<g>((?:\s*<rect [^>]*/>){4})\s*</g>', svg):
        R = [{k: float(v) for k, v in re.findall(r'\b(x|y|width|height)="([\d.]+)"', r)} for r in re.findall(r'<rect [^>]*/>', grp)]
        hz = sorted((r for r in R if r['width'] > r['height']), key=lambda r: (r['x'], r['y']))
        if len(hz) == 3:
            con.append((hz[0]['x'], hz[0]['y'], hz[1]['y'], hz[2]['x'] + hz[2]['width'], hz[2]['y']))
    at = lambda x, y, k: next((b for b in box if abs(b[k] - x) < 6 and abs(b['y'] - y) < 8), None)
    for a in con:
        o, p, q = at(a[3], a[4], 'x0'), at(a[0], a[1], 'x1'), at(a[0], a[2], 'x1')
        if not (o and p and q) or 'kids' in o:
            return None
        o['kids'] = [p, q]
        p['used'] = q['used'] = True
    roots = [b for b in box if not b.get('used')]
    col = sorted((b for b in box if 'kids' not in b), key=lambda b: b['y'])
    return dict(title=g('DivisionName'), n=int(g('NUMBEROFATHLETES') or 0), no=int(m[1]) if m else 1, of=int(m[2]) if m else 1, roots=roots, box=box, col=col)


def build(node, E):
    """枠の木 → 選手の番号の木"""
    k = [x for x in (build(c, E) for c in node.get('kids', [])) if x is not None]
    if len(k) == 2:
        return (k[0], k[1])
    if k:
        return k[0]
    if node.get('name'):
        E.append((node['y'], node['name'], node.get('team', '')))
        return len(E) - 1
    return None


def division(page):
    """区分のページ（1枚以上の絵）→ asjjf_pdf.bouts に渡す形。読めなければ None"""
    S = [sheet(s) for s in re.findall(r'<svg\b.*?</svg>', page, re.S)]
    if not S or any(s is None for s in S) or len(S) not in (1, 2, 4, 8, 16) or S[0]['of'] != len(S) + (len(S) > 1):
        return None   # 2枚以上の区分は、それぞれの枚の勝者が戦う最後の1枚はページに出ない
    d = dict(title=re.sub(r'\s+', ' ', S[0]['title']).strip(), n=S[0]['n'], sheets=1, nodes=[], ent=[])
    if d['n'] < 2:
        return d
    if any(len(s['roots']) != 1 for s in S):
        return dict(d, tree=None)
    E = []
    tr = [build(s['roots'][0], E) for s in S]
    if any(x is None for x in tr):
        return dict(d, tree=None)
    while len(tr) > 1:   # 1枚目と2枚目、3枚目と4枚目 … の勝者どうし
        tr = [(tr[i], tr[i + 1]) for i in range(0, len(tr), 2)]
    t = tr[0]
    ok = t is not None and len(E) == d['n'] and len({e[1] for e in E}) == len(E) and sorted(BT.leaves(t)) == list(range(len(E)))
    if ok and d['n'] == 3:   # 1試合目の2人を先に
        a, b = t if isinstance(t[0], tuple) else (t[1], t[0])
        return dict(d, ent=E, tree=('3', [E[a[0]], E[a[1]], E[b]]))
    return dict(d, ent=E, tree=('T', t, E) if ok else None)


def event(no, pod, ex):
    us = []
    for g in ('MALE', 'FEMALE'):
        for a in ('ADULT', 'KIDS'):
            h = P.get(f'https://www.asjjf.org/main/bracketsList/{no}?gender={g}&age={a}').decode('utf-8', 'replace')
            us += re.findall(r'https://files\.asjjf\.org/public/brackets/%s/\d+\.html' % no, h)
    us = list(dict.fromkeys(us))
    st, out = collections.Counter(PDF=len(us)), []
    for u, b in zip(us, ex.map(P.get, us)):
        if not b:
            st['取れない'] += 1
            continue
        d = division(b.decode('utf-8', 'replace'))
        if not d:
            st['読めない'] += 1
            continue
        if d['n'] < 2:
            st['1人'] += 1
            continue
        rs = pod.get(P.dk(d['title']))
        if not rs:
            st['入賞者の区分なし'] += 1
            print('区分なし', d['title'])
            continue
        r, why = P.bouts(d, rs)
        if r is None:
            st[why] += 1
            continue
        st['区分'] += 1
        out += r
    return out, st


def main():
    ids = (os.environ.get('IDS') or '').split()
    done = {r['no'] for r in BT.read(os.path.join(P.OUT, 'done.tsv'))}
    T = {}
    for r in BT.read(os.path.join(P.ROOT, 'data', 'matchlog', 'tournaments.tsv')):
        m = re.search(r'www\.asjjf\.org/main/eventResults/(\d+)', r['official_url'] or '')
        if m and m[1] in ids:
            T[r['tid']] = dict(r, no=m[1])
    pod = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in BT.read(os.path.join(P.ROOT, 'data', 'matchlog', 'podium.tsv')):
        if r['tid'] in T:
            pod[r['tid']][P.dk(r['division'])].append(dict(division=r['division'], place=r['place'], name_ja='', name_en=r['name'], team=r['team']))
    pr = P.prior()
    ex = concurrent.futures.ThreadPoolExecutor(3)
    for tid, r in T.items():
        if r['no'] in done:
            continue
        eid, date, name = 'm' + tid, r['date'], r['name']   # build.py が入賞者から作る大会の番号
        bs, st = event(r['no'], pod[tid], ex)
        n0 = len(bs)
        bs = [o for o in bs if not P.known(o, pr[eid])]
        src = 'https://www.asjjf.org/main/bracketsList/' + r['no']
        bo, gy, mt = BT.to_rows(bs, eid, date, name, src, en=True)
        print(r['no'], date, name, '試合', len(bo), n0, dict(st), flush=True)
        if not bo:
            continue
        BT.add('events', [dict(event_id=eid, promotion='sjjjf' if re.match('sjjjf', name, re.I) else 'asjjf', date=date, name=name, venue='', sources='https://www.asjjf.org/main/eventResults/' + r['no'] + ' ' + src)])
        BT.add('bouts', bo)
        BT.add('gyms', gy)
        BT.add('mats', mt)
        with open(os.path.join(P.OUT, 'done.tsv'), 'a', encoding='utf-8') as h:
            h.write('\t'.join([r['no'], date, eid, str(len(bo)), '・'.join(f'{k}{v}' for k, v in st.items())]) + '\n')


if __name__ == '__main__':
    main()
