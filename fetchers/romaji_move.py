"""ジムを移った（または同じジムの系列の別の書き方の）ローマ字の選手を、日本語名につなぐための候補の一覧を出す（作業10 2026-12-25 8回目）。

data/team/work/romaji_left.tsv の日本人らしい名前（ローマ字のまま）について、
  A. 同じローマ字の名前（姓と名の順番・長音の書き方の違いは同じとみなす）が、別の所属で data/en_links.tsv の日本語名に
     1人だけつながっているとき（その人の「前の／後のジム」の記録）
  B. 公式の読み（JBJJF の表の読み・data/bjj_readings.tsv・ブルテリアの表・King of Kids の表）が同じ日本語名の選手が
     サイトに1人だけのとき（その人の日本語名の記録）
の2つを、日付と区分の並び（ASJJF・IBJJF の対戦表、BJJ MATCH LOG、入賞）で照らし、
  ・片方の最後の日と、もう片方の最初の日が離れていない（既定 300日以内）
  ・その境目で帯が同じか1つ上、子ども／大人（マスター）の区分が合う
ものを「## …」の形で出す。--fam を付けると、同じジムの系列（Impacto・Carpe Diem・トライフォース・パラエストラ など）で
帯が下がらず子ども→大人の順が合う組を、日数を問わずに出す。

これは手で確かめるための一覧で、ここに出ただけではつながない。確かめること（8回目に約半分を外した理由）：
  ・同じ日に2つの所属で出ていない／帯が下がらない（JBJJF の日本語名の入賞も含めて。例：西門梓は ASJJF 2014 青帯→JBJJF 2015 白帯で外した）
  ・階級が大きく飛ばない、男女・子ども／大人が合う、地域が合う（例：岐阜→北海道は外した）
  ・よくある名前（Sato・Tanaka など）は2回以上の記録で流れが合うときだけ
  ・つながった先の日本語名の公式の読みと合う（Kubo Masashi≠久保仁〔hitoshi〕）
合うものだけを data/en_links_manual.tsv に書く（note に照らした日付・区分・所属）。

使い方: python3 fetchers/romaji_move.py [--fam] [--days 300] > 一覧.txt
  （先に python3 fetchers/en_links.py と python3 fetchers/romaji_left.py を動かしておく。約1分）
"""
import collections, csv, datetime, glob, os, re, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
sys.path.insert(0, os.path.join(HERE, 'fetchers'))
import en_links as E

JP = re.compile('[ぁ-んァ-ヶ一-龥]')
z = lambda s: re.sub(r'[\s　・･]', '', s or '')
NK = lambda n: ' '.join(sorted(E.rn(x) for x in E.name_key(n).split()))


def T(p):
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t')) if os.path.exists(p) else []


def load():
    rd = collections.defaultdict(set)   # 読み → 日本語名
    for p in ('data/auto/jbjjf/readings.tsv', 'data/bjj_readings.tsv'):
        for r in T(p):
            if r.get('reading'):
                rd[NK(r['reading'])].add(z(r['name_ja']))
    for r in T('data/auto/bullterrier_bracket/entrants.tsv'):
        if r.get('reading') and JP.search(r['name']):
            rd[NK(r['reading'])].add(z(r['name']))
    for r in T('data/auto/kok_entries/entrants.tsv'):
        k = (r.get('kana') or '').split()
        if len(k) == 2:
            rd[NK(E.rom(k[0]) + ' ' + E.rom(k[1]))].add(z(r['name']))
    krec = collections.defaultdict(set)   # 日本語名 → (日付, 区分, 所属)
    for p in ('data/podium.tsv', 'data/auto/jbjjf/podium.tsv', 'data/auto/bullterrier/podium.tsv'):
        for r in T(p):
            if r.get('name_ja') and JP.search(r['name_ja']) and len(r.get('date') or '') == 10:
                krec[z(r['name_ja'])].add((r['date'], r['division'], r['team']))
    for r in T('data/auto/bullterrier_bracket/entrants.tsv'):
        if JP.search(r['name']) and len(r['date']) == 10:
            krec[z(r['name'])].add((r['date'], r['division'], r['gym']))
    for r in T('data/auto/kok_entries/entrants.tsv'):
        if len(r['date']) == 10:
            krec[z(r['name'])].add((r['date'], r['division'] or 'キッズ', r['gym']))
    rec = collections.defaultdict(set)   # (ローマ字の鍵, 所属) → (日付, 区分)
    for d in ('asjjf_bracket', 'ibjjf_bracket'):
        ev = {r['event_id']: r['date'] for r in T(f'data/auto/{d}/events.tsv')}
        gy = {(r['event_id'], r['match_no'], r['name']): r['gym'] for r in T(f'data/auto/{d}/gyms.tsv')}
        for b in T(f'data/auto/{d}/bouts.tsv'):
            for f in ('fighter1', 'fighter2'):
                g = gy.get((b['event_id'], b['match_no'], b[f]))
                if g and len(ev.get(b['event_id'], '')) == 10:
                    rec[(NK(b[f]), g.lower())].add((ev[b['event_id']], b['weight']))
    mdt = {r['tid']: r.get('date') or '' for r in T('data/matchlog/tournaments.tsv')}
    mdt.update({r['tid']: r['date'] for r in T('data/matchlog/dates.tsv')})
    for r in T('data/matchlog/podium.tsv'):
        n = r['name'] or ''
        if n and not JP.search(n) and len(mdt.get(r['tid'], '')) == 10:
            rec[(NK(n), (r['team'] or '').lower())].add((mdt[r['tid']], r['division']))
    for p in ['data/podium.tsv'] + glob.glob('data/auto/*/podium.tsv'):
        for r in T(p):
            n, ja = r.get('name_en') or '', r.get('name_ja') or ''
            if not n and ja and not JP.search(ja):
                n = ja
            d = r.get('date') or ''
            if n and not JP.search(n) and len(d) == 10:
                rec[(NK(n), (r.get('team') or '').lower())].add((d, r.get('division') or ''))
    return rd, krec, rec


BO = {'white': 0, 'grey': 1, 'gray': 1, 'yellow': 2, 'orange': 3, 'green': 4, 'blue': 5, 'purple': 6, 'brown': 7, 'black': 8,
      '白': 0, '灰': 1, '黄': 2, '橙': 3, '緑': 4, '青': 5, '紫': 6, '茶': 7, '黒': 8}
KID = re.compile(r'kid|teen|youth|kinder|mite|pee ?wee|junior|juvenile|infant|mirim|toddler|キッズ|ティーン|ジュ|ピー|ユース|マイティ|トドラー|キンダ|ミリン|インファン', re.I)
FAM = {'impacto': 'impacto', 'インパクト': 'impacto', 'carpe': 'carpe', 'カルペ': 'carpe', 'tri-force': 'tri', 'triforce': 'tri', 'トライフォース': 'tri',
       'paraestra': 'para', 'パラエストラ': 'para', 'infight': 'infight', 'インファイト': 'infight', 'axis': 'axis', 'アクシス': 'axis',
       'over limit': 'ol', 'オーバーリミット': 'ol', 'alma fight': 'alma', 'アルマ': 'alma', 'newaza world': 'nw', 'ねわざワールド': 'nw',
       'reversal': 'rev', 'リバーサル': 'rev', 'strapple': 'str', 'ストライプル': 'str', 'bonsai': 'bonsai', 'ボンサイ': 'bonsai',
       'gracie barra': 'gb', 'グレイシーバッハ': 'gb', 'x-treme': 'xt', 'エクストリーム': 'xt', 'master japan': 'mj', 'マスタージャパン': 'mj', 'alive': 'alive', 'アライブ': 'alive'}


def fam(t):
    t = (t or '').lower()
    return next((v for k, v in FAM.items() if k in t), None)


def parse(rows):
    out = []
    for d, w in rows:
        wl = w.lower()
        bs = [v for k, v in BO.items() if (re.search(r'\b' + k + r'\b', wl) if k.isascii() else k + '帯' in w)]
        a = 'kid' if KID.search(w) else ('m' if re.search('master|senior|マスター|シニア', wl) else 'a')
        out.append((datetime.date.fromisoformat(d), max(bs) if bs else -1, a, w))
    return sorted(out)


def judge(A, B, days, famok):
    if famok:
        allr = sorted(A + B)
        mx = -1
        for x in allr:
            if x[1] >= 0:
                if x[1] < mx:
                    return None
                mx = max(mx, x[1])
        kids = [x for x in allr if x[2] == 'kid']
        ad = [x for x in allr if x[2] != 'kid']
        return 'fam' if not (kids and ad and max(kids)[0] > min(ad)[0]) else None
    for X, Y, lab in ((A, B, 'A->B'), (B, A, 'B->A')):
        if max(X)[0] < min(Y)[0]:
            last, first = max(X), min(Y)
            gap = (first[0] - last[0]).days
            if gap <= days and last[1] >= 0 and first[1] >= 0 and 0 <= first[1] - last[1] <= 1 and (last[2] == first[2] or {last[2], first[2]} == {'a', 'm'}):
                return f'{lab} {gap}日'
    return None


def main():
    famonly = '--fam' in sys.argv
    days = int(sys.argv[sys.argv.index('--days') + 1]) if '--days' in sys.argv else 300
    rd, krec, rec = load()
    enl = collections.defaultdict(set)
    for r in T('data/en_links.tsv'):
        enl[NK(r['name_en'])].add((z(r['name_ja']), r['team']))
    for r in T('data/team/work/romaji_left.tsv'):
        if r.get('jp_name') != 'y':
            continue
        nk = NK(r['name_en'])
        B = parse(rec.get((nk, r['team'].lower()), ()))
        if not B:
            continue
        cands = []
        c = enl.get(nk)
        if c and len({j for j, t in c}) == 1:
            ja = next(iter(c))[0]
            A = parse({x for j, t in c for x in rec.get((nk, t.lower()), ())})
            cands.append(('A', ja, sorted({t for j, t in c}), A))
        k = rd.get(nk)
        if k and len(k) == 1:
            ja = next(iter(k))
            K = sorted(krec.get(ja, ()))
            cands.append(('B', ja, sorted({t for d, v, t in K}), parse((d, v) for d, v, t in K)))
        for how, ja, teams, A in cands:
            if not A:
                continue
            if famonly and (not fam(r['team']) or fam(r['team']) not in {fam(t) for t in teams}):
                continue
            j = judge(A, B, days, famonly)
            if j:
                print(f"## {r['count']} {r['name_en']} | {r['team']} → {ja}（{how}: {' / '.join(teams)[:80]}） {j}")
                print('  前・後のジム:', ' ; '.join(f'{x[0]} {x[3]}' for x in A[-4:]))
                print('  ローマ字    :', ' ; '.join(f'{x[0]} {x[3]}' for x in B[:4]))


if __name__ == '__main__':
    main()
