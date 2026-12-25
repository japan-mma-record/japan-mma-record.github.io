"""data/podium.tsv の「漢字・カタカナの名前だけ」の入賞（ジムのブログ・大会の記事・団体の記事から入れたもの）と、
同じ大会の公式結果（ローマ字の名前だけ）の同じ区分・同じ順位を突き合わせ、読みも合う1人だけを「同じ人」の候補として出す。
（作業10 9回目 2026-12-25。fetchers/btb_links.py のやり方〔大会・区分・順位・読み〕を、ブラジルブログ以外の出典にも広げたもの）

対象：ASJJF・SJJJF・SJJIF・IBJJF・JJFJ の大会（podium.tsv の promotion）。記事の日付ではなく podium.tsv の大会の日付（前後3日）で合わせる。
読みの合い方は btb_links.Yomi（pykakasi・漢字1字ずつの読み）。漢字はその出典に書いてあるものだけで、ローマ字から漢字を作ることはしない。

使い方（pip install pykakasi）:
  python3 fetchers/podium_ja_links.py > 候補.tsv     … en_links_manual.tsv と同じ列（name_en, team, name_ja, note）
  標準エラーに、合わなかった行と数。つなぐのは1行ずつ確かめてから en_links_manual.tsv に足す。
"""
import collections, csv, datetime, os, re, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'fetchers'))
import btb_links as B
import divja

PROMOS = ('asjjf', 'sjjjf', 'sjjif', 'ibjjf', 'jjfj')


def main():
    Y = B.Yomi()
    day = B.events()
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    n = collections.Counter()
    seen = set()
    for r in csv.DictReader(open(os.path.join(HERE, 'data', 'podium.tsv'), encoding='utf-8'), delimiter='\t'):
        if r['promotion'] not in PROMOS or not r['name_ja'] or r['name_en'] or len(r['date']) != 10:
            continue
        nm = r['name_ja'].strip()
        nm2 = re.sub(r'\s', '', nm)
        key = (r['date'], r['division'], r['place'], nm2)
        if key in seen:
            continue
        seen.add(key)
        div = divja.div_ja(r['division']) if not B.JP.search(r['division']) else r['division']
        c = B.canon(div)
        if not c[1]:
            n['区分が読めない'] += 1
            continue
        ng0 = c[4] or bool(re.search('ノーギ|no-?gi', r['event_name_ja'], re.I))
        D = datetime.date(*map(int, r['date'].split('-')))
        evs = [e for k in range(-3, 4) for e in day.get((D + datetime.timedelta(k)).isoformat(), [])]
        cand = []
        for eng, _, prs in evs:
            for x in prs:
                k = B.canon(x[0])
                if x[1] == r['place'] and k[:2] == c[:2] and (not c[3] or k[3] == c[3]) and (not c[2] or k[2] == c[2] or 'キッズ' in c[2] and 'キッズ' not in k[2]) and (eng or k[4]) == ng0:
                    cand.append(x)
        if not cand:
            n['公式に同じ区分・順位が無い'] += 1
            continue
        if any(x[4].replace(' ', '') == nm2 for x in cand):
            n['もう同じ名前'] += 1
            continue
        sc = sorted(((Y.score(nm, x[2]), x[2], x[3]) for x in cand if not x[4] and '..' not in x[2]), reverse=True)
        if sc and sc[0][0] >= (.86 if re.search('[一-龥]', nm) else .72) and (len(sc) < 2 or sc[1][1:] == sc[0][1:] or sc[1][0] < sc[0][0] - .15):
            n['候補'] += 1
            out[sc[0][1:]][nm2].append((r['source_url'], round(sc[0][0], 2), r['team']))
        else:
            n['合わない'] += 1
            print('合わない', r['date'], r['division'], r['place'], nm, r['team'], [(round(a, 2), b, t) for a, b, t in sc[:3]], [(x[2], x[4]) for x in cand][:3] if not sc else '', file=sys.stderr)
    print(dict(n), file=sys.stderr)
    rows = B.safe(B.rows_of(out))
    for x in rows:
        x[3] = x[3].replace('の記事と公式結果', 'の結果と公式結果')
        print('\t'.join(x))


if __name__ == '__main__':
    main()
