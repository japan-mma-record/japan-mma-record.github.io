"""ローマ字のままの入賞者（data/team/work/romaji_left.tsv の日本人らしい名前）と、
公式の読みがある日本語名の選手（JBJJF のトーナメント表の読み data/auto/jbjjf/readings.tsv・data/bjj_readings.tsv）を、
「同じジム（英字の所属→日本語の所属の対応）」と「読みの書き間違い・途中で切れた書き方」で照らし合わせる一覧を出す（作業10 2026-12-25）。

・英字の所属→日本語の所属の対応は、data/en_links.tsv でもうつながった選手が、その英字の所属でつながり、
  日本語名の記録でどの所属に出ているか（data/podium.tsv・ブルテリアの表・JBJJF のエントリーリスト）から作る。
・読みは、姓と名の順番の違いを無視し、difflib の近さ（既定 0.85 以上）で比べる。読みがぴったり同じ組は en_links.py が自動でつなぐので出さない。
・これは手で確かめるための一覧で、ここに出ただけではつながない。帯・年齢・階級の流れ（同じ日に別区分で2人とも出ていないか）を見て、
  合うものだけを data/en_links_manual.tsv に書く。

使い方: python3 fetchers/romaji_near.py [近さの下限=0.85] > 一覧.tsv
  （先に python3 fetchers/en_links.py と python3 fetchers/romaji_left.py を動かしておく）
"""
import collections, csv, difflib, os, re, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, 'data')


def toks(s):
    s = re.sub(r'[^a-z ]', '', s.lower())
    for a, b in [('ou', 'o'), ('oo', 'o'), ('uu', 'u'), ('si', 'shi'), ('ti', 'chi'), ('tu', 'tsu'), ('hu', 'fu'), ('zi', 'ji')]:
        s = s.replace(a, b)
    return s.split()


def z(s):
    return re.sub(r'[\s　・]', '', s or '')


def rows(path):
    return csv.reader(open(os.path.join(DATA, path), encoding='utf-8'), delimiter='\t')


def main():
    lo = float(sys.argv[1]) if len(sys.argv) > 1 else 0.85
    R = collections.defaultdict(set)
    for f in ['auto/jbjjf/readings.tsv', 'bjj_readings.tsv']:
        for r in rows(f):
            if len(r) >= 2 and r[0] != 'name_ja':
                R[z(r[0])].add(tuple(toks(r[1])))
    T = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(DATA, 'podium.tsv'), encoding='utf-8'), delimiter='\t'):
        if r['name_ja']:
            T[z(r['name_ja'])].add(r['team'])
    for f, nc, tc in [('jbjjf_entries/entrants.tsv', 1, 2), ('auto/bullterrier_bracket/entrants.tsv', 1, 3)]:
        for r in rows(f):
            if len(r) > tc:
                T[z(r[nc])].add(r[tc])
    # King of Kids のエントリーリスト（日本語名・カナの読み・所属。作業10 2026-12-25 7回目）
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from en_links import rom
    for r in csv.DictReader(open(os.path.join(DATA, 'auto/kok_entries/entrants.tsv'), encoding='utf-8'), delimiter='\t'):
        kn = (r.get('kana') or '').split()
        if len(kn) == 2 and r.get('gym'):
            R[z(r['name'])].add(tuple(toks(rom(kn[0]) + ' ' + rom(kn[1]))))
            T[z(r['name'])].add(r['gym'])
    # トライフォースの帯の昇格者の一覧（bjj_readings.tsv の住所に支部の名前）。所属を「トライフォース＋支部」とする
    TFJ = {'ojima': '大島', 'gotanda': '五反田', 'ikebukuro': '池袋', 'shinjuku': '新宿', 'akasaka': '赤坂', 'osaka': '大阪', 'yokohama': '横浜',
           'shiki': '志木', 'inzai': '印西', 'asakusabashi': '浅草橋', 'ageo': '上尾', 'okayama': '岡山', 'kix': 'KIX', 'tenma': '天満',
           'izumi': '和泉', 'maebashi': '前橋', 'tsunashima': '綱島', 'utsunomiya': '宇都宮', 'kamata': '蒲田', 'awaji': '淡路', 'iwade': '岩出', 'tokorozawa': '所沢'}
    for r in rows('bjj_readings.tsv'):
        m = re.search(r'promotion-members-list/tri-force-([a-z]+)', r[2] if len(r) > 2 else '')
        if m and m[1] in TFJ:
            T[z(r[0])].add('トライフォース' + TFJ[m[1]])
            T[z(r[0])].add('Tri-force ' + m[1].title())
    M = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(DATA, 'en_links.tsv'), encoding='utf-8'), delimiter='\t'):
        for t in T.get(z(r['name_ja']), ()):
            M[r['team']].add(t)
    idx = collections.defaultdict(list)
    for k, v in R.items():
        for t in v:
            if len(t) == 2:
                for x in t:
                    idx[x[:2]].append((k, t))
    out = []
    for r in csv.DictReader(open(os.path.join(DATA, 'team/work/romaji_left.tsv'), encoding='utf-8'), delimiter='\t'):
        if r.get('jp_name') != 'y':
            continue
        u = toks(r['name_en'])
        jt = M.get(r['team'], set())
        if len(u) != 2 or not jt:
            continue
        seen = set()
        for x in u:
            for k, t in idx.get(x[:2], []):
                if k in seen:
                    continue
                seen.add(k)
                if not (T.get(k, set()) & jt) or sorted(u) == sorted(t):
                    continue
                best = max(difflib.SequenceMatcher(None, ''.join(a), ''.join(t)).ratio() for a in (u, u[::-1]))
                if best >= lo:
                    out.append((round(best, 3), r['count'], r['name_en'], r['team'], r['belts'], r['first'], r['last'], k, ' '.join(t), ' / '.join(sorted(T[k]))[:150]))
    w = csv.writer(sys.stdout, delimiter='\t', lineterminator='\n')
    w.writerow(['near', 'count', 'name_en', 'team', 'belts', 'first', 'last', 'name_ja', 'reading', 'teams_ja'])
    for o in sorted(out, reverse=True):
        w.writerow(o)


if __name__ == '__main__':
    main()
