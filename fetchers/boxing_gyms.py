"""ボクシングの世界戦（data/boxing/bouts.tsv）の選手の所属（列 gym1・gym2）を data/boxing/gyms.tsv から入れる（作業6 2026-12-19。ユーザーの指示 2026-12-19 15:10）。

data/boxing/gyms.tsv：date（試合の日）, fighter（bouts.tsv の選手名）, gym（日本人・日本のジムの選手はジム名、海外の選手は国名）, source（確かめた出典）。
  ・ジム名は日本語版 Wikipedia の選手の記事の戦績表（Fightstatscont）で相手の名前の後ろの（ ）に書かれたもの、または「日本のボクシング世界王者一覧」の
    所属ジム（王座在位時のもの。在位期間の中の試合だけ。移籍「→」のある選手と、1つのジムで複数の在位を書いてあって戦績表の所属と食い違う選手は使わない）。
  ・国名は戦績表の相手の国旗（{{MEX}} など）、または相手の選手の記事の nationality の国旗。
  ・出典どうしで食い違うものは入れていない（推測で入れない）。
fetchers/boxing_wiki.py が bouts.tsv を書き直すときもこの表から入れ直すので、所属を直す・足すときはこの表に書く。

使い方: python3 fetchers/boxing_gyms.py   … 今の data/boxing/bouts.tsv に入れ直す
"""
import csv
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data', 'boxing')


def read_tsv(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp, delimiter='\t', quoting=csv.QUOTE_NONE))


def gym_map():
    return {(r['date'], r['fighter']): r['gym'] for r in read_tsv(os.path.join(D, 'gyms.tsv')) if r.get('gym')}


def apply(events, bouts):
    """events: sb_id と date の入った行、bouts: bouts.tsv の行（dict）。gym1・gym2 を入れる（無い選手は空）"""
    g = gym_map()
    dt = {e['sb_id']: e['date'] for e in events}
    for b in bouts:
        d = dt.get(b['sb_id'], '')
        b['gym1'] = g.get((d, b['fighter1']), '')
        b['gym2'] = g.get((d, b['fighter2']), '')
    return bouts


def main():
    ev = read_tsv(os.path.join(D, 'events.tsv'))
    bs = apply(ev, read_tsv(os.path.join(D, 'bouts.tsv')))
    cols = [c for c in bs[0] if c not in ('gym1', 'gym2')]
    i = cols.index('fighter2') + 1 if 'fighter2' in cols else len(cols)
    cols = cols[:i] + ['gym1', 'gym2'] + cols[i:]
    with open(os.path.join(D, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        fp.write('\t'.join(cols) + '\n')
        for r in bs:
            fp.write('\t'.join(str(r.get(c, '')).replace('\t', ' ') for c in cols) + '\n')
    n = sum(bool(r['gym1']) + bool(r['gym2']) for r in bs)
    print('所属を入れた選手:', n, '/', 2 * len(bs))


if __name__ == '__main__':
    main()
