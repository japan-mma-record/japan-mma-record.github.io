"""外国人選手の選手ページを、海外の記録サイトの選手番号で自動でまとめる・分ける（117回目・2026-12-15）。

大会が足されるたびに、カタカナの書き方の違い（「マイケル・ファルカォン」「マイケル・ファルカン」）で選手ページが分かれたり、
同じ名前の別の選手（1995年の UFC と2017年の Bellator のライアン・パーカーなど）が1つのページにまざったりする。
手で確かめた分は data/bout_ids.tsv にある（2026年12月15日に約840組）。ここは、そのあとに足された大会の分を毎回のビルドで直す。

やり方（build.py の、bout_ids.tsv を当てたすぐ後に呼ぶ）：
  1. data/sherdog/bout_map.tsv で結ばれた試合から「この選手ページ＝あちらのこの選手」を集める
  2. 片方の選手が分かっている試合は、あちらの戦績（fighters.tsv の record）の同じ日・同じ勝敗・似た名前か同じ時間の相手から、もう片方も決める
  3. あちらの同じ選手に2つ以上の選手ページがあれば、名前（カタカナをローマ字にして比べる）が似ているものだけ、試合の多いページにつなぐ
  4. 1つの選手ページにあちらの別の選手がまざっていて、生まれた年が違えば、少ない方を別のページにする
日本語（漢字・ひらがな）の名前の選手は動かさない（出典の名前が違うときは、あちらの間違いのことがあるため。手で確かめる）。
"""
import collections, datetime, hashlib, os, re, unicodedata
from difflib import SequenceMatcher

_K = dict(zip('アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲンガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴァィゥェォャュョッーヮ',
              'a i u e o ka ki ku ke ko sa si su se so ta ti tu te to na ni nu ne no ha hi fu he ho ma mi mu me mo ya yu yo ra ri ru re ro wa o n ga gi gu ge go za zi zu ze zo da di du de do ba bi bu be bo pa pi pu pe po bu A I U E O YA YU YO * * WA'.split()))


def rom(s):
    """カタカナ・英字の名前を、比べるためのおおまかなローマ字にする（ラ行と L/R、バとヴァ、サとザ・シャ・ジャなどの違いをならす）"""
    o = ''
    for c in unicodedata.normalize('NFKC', s or ''):
        r = _K.get(c)
        if r is None:
            o += c.lower() if re.match('[A-Za-z]', c) else ''
        elif r == '*':
            continue
        elif r.isupper():   # 小さい字は前の母音を置きかえる
            o = re.sub(r'[aiueo]$', '', o) + r.lower()
        else:
            o += r
    for a, b in (('l', 'r'), ('v', 'b'), ('th', 's'), ('ph', 'f'), ('c', 'k'), ('q', 'k'), ('z', 's'), ('j', 's'), ('y', 'i'), ('h', ''), ('w', 'u')):
        o = o.replace(a, b)
    return re.sub(r'(.)\1+', r'\1', o)


def sim(a, b):
    return SequenceMatcher(None, rom(a), rom(b)).ratio()


def foreign(n):
    return not re.search(r'[ぁ-ん一-龥々]', n or '') and bool(re.search(r'[・ ]', n or '')) and bool(re.search(r'[ァ-ヴA-Za-z]', n or ''))


def _day(s):
    try:
        return datetime.date.fromisoformat((s or '')[:10]).toordinal()
    except ValueError:
        return 0


def link(events, bouts, fighters, data_dir, read_tsv, norm, locked=()):
    """bouts の fighter1_id・fighter2_id を直す。locked は手で決めた試合（(event_id, 試合番号, 名前)）で動かさない。（つないだ数, 分けた数, 内わけ）を返す"""
    sd = os.path.join(data_dir, 'sherdog')
    if not os.path.exists(os.path.join(sd, 'bout_map.tsv')) or not os.path.exists(os.path.join(sd, 'fighters.tsv')):
        return 0, 0, []
    nid = lambda b, i: b.get(f'fighter{i}_id') or ('n' + hashlib.md5(norm(b.get(f'fighter{i}') or '').encode()).hexdigest()[:9] if (b.get(f'fighter{i}') or '').strip() else '')
    fr, rec = {}, {}
    for r in read_tsv(os.path.join(sd, 'fighters.tsv')):
        fr[r['url']] = r
    def recs(u):
        if u not in rec:
            rec[u] = [(_day(p[0]), p[1], p[2], p[3], p[7]) for p in (x.split('|') for x in ((fr.get(u) or {}).get('record') or '').split('¦')) if len(p) >= 8]
        return rec[u]
    asg, PU = {}, collections.defaultdict(collections.Counter)   # (試合, 1か2) → あちらの選手
    def put(b, i, u):
        asg[id(b), i] = u
        PU[nid(b, i)][u] += 1
    bm = collections.defaultdict(list)
    for r in read_tsv(os.path.join(sd, 'bout_map.tsv')):
        bm[r['event_id']].append(r)
    for k, rs in bm.items():
        by = collections.defaultdict(list)
        for b in bouts.get(k, []):
            by[str(b.get('match_no') or '0')].append(b)
        for r in rs:
            c = by.get(str(r['match_no'] or '0')) or []
            if len(c) != 1:
                continue
            a = (r['f2_url'], r['f1_url']) if r.get('flip') == '1' else (r['f1_url'], r['f2_url'])
            put(c[0], 1, a[0]); put(c[0], 2, a[1])
    for _ in range(5):
        n0 = len(asg)
        for k, bl in bouts.items():
            d0 = _day((events.get(k) or {}).get('date'))
            for b in bl:
                if (b.get('rule') or '') not in ('', 'MMA'):
                    continue
                for i, j in ((1, 2), (2, 1)):
                    if (id(b), i) in asg:
                        continue
                    w, hit = str(b.get('winner') or ''), set()
                    for u in list(PU.get(nid(b, i), ())):
                        for d, res, ou, on, t in recs(u):
                            if abs(d - d0) > 1 or (w in ('1', '2') and (res == 'win') != (w == str(i))):
                                continue
                            if asg.get((id(b), j)) == ou or ou in PU.get(nid(b, j), ()) or sim(on, b.get(f'fighter{j}')) >= 0.65 or (t and t == (b.get('time') or '') and not t.endswith(':00')):
                                hit.add((u, ou))
                    if len(hit) == 1:
                        u, ou = hit.pop()
                        put(b, i, u)
                        if (id(b), j) not in asg:
                            put(b, j, ou)
        if len(asg) == n0:
            break
    tot, name = collections.Counter(), {}
    where = {}
    for k, bl in bouts.items():
        for b in bl:
            for i in (1, 2):
                tot[nid(b, i)] += 1
                name.setdefault(nid(b, i), b.get(f'fighter{i}') or '')
                where[id(b), i] = (k, b)
    U = collections.defaultdict(lambda: collections.defaultdict(list))
    for (bid, i), u in asg.items():
        k, b = where[bid, i]
        if u:
            U[u][nid(b, i)].append((k, b, i))
    dom = {p: max(c, key=lambda u: (c[u], u)) for p, c in PU.items() if c}
    nm = ns = 0
    log, mv = [], []
    ok = lambda k, b, i: (k, str(b.get('match_no') or '0'), norm(b.get(f'fighter{i}') or '')) not in locked
    for u, d in U.items():
        if len(d) < 2:
            continue
        main = max(d, key=lambda p: (dom.get(p) == u, len(d[p]), tot[p], p))
        if dom.get(main) != u or not foreign(name.get(main)):
            continue
        for p, es in d.items():
            if p == main or not foreign(name.get(p)) or sim(name[p], name[main]) < 0.75:
                continue
            for k, b, i in es:
                if ok(k, b, i):
                    mv.append((b, i, main))
            nm += 1
            log.append(('つないだ', name[main], name[p], u))
    done = {(id(b), i) for b, i, _ in mv}
    for p, c in PU.items():
        if len(c) < 2 or not foreign(name.get(p)):
            continue
        y0 = ((fr.get(dom[p]) or {}).get('birth') or '')[:4]
        for u in c:
            y = ((fr.get(u) or {}).get('birth') or '')[:4]
            if u == dom[p] or not y or not y0 or abs(int(y) - int(y0)) < 2 or sim(name[p], (fr.get(u) or {}).get('name')) < 0.6:
                continue
            es = [e for e in U[u].get(p, []) if (id(e[1]), e[2]) not in done and ok(*e)]
            if es:
                fid = 'n' + hashlib.md5(('sd' + u).encode()).hexdigest()[:9]
                mv += [(b, i, fid) for k, b, i in es]
                ns += 1
                log.append(('分けた', name[p], '', u))
    for b, i, fid in mv:
        b[f'fighter{i}_id'] = fid
        fighters.setdefault(fid, re.sub(r'[\s　]+', '', b.get(f'fighter{i}') or ''))
    return nm, ns, log
