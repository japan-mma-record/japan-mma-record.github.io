"""IBJJF の日本の大会（アジア選手権・ジャパニーズナショナル・マスターインターナショナル アジア・アジアキッズ・東京国際 など）の、公式の結果ページの
全部の入賞者（1〜3位）を読む（作業D 2026-12-16 21回目）。

日本の大会の入賞者は BJJ MATCH LOG（毎週月曜）から入っているが、ジュブナイルの区分が抜けることがあった（2026年12月のジャパニーズナショナルで39件）。
公式の結果ページ（https://ibjjf.com/events/<番号>/results）を直接読んで、build.py が「サイトに足りない入賞」だけを足す（ほかから入っている入賞は重ねない）。
BJJ MATCH LOG が止まっても、日本の IBJJF の大会の入賞者はここから入る。

GitHub Actions（ibjjf_bracket.yml：毎週火曜と、土・日・祝日の夜）で、ibjjf_bracket.py のあとに動く（大会そのものは ibjjf_bracket.py が作る）。
  1. 結果の一覧（https://ibjjf.com/events/results）から、名前で日本の大会と分かるもの（ibjjf_bracket.JAPAN）の、去年と今年の分を選ぶ。
     環境変数 IBJJF_JAPAN_ALL=1 で全部の年。
  2. data/auto/ibjjf_japan/podium.tsv（event, name, year, division, place, name_en, team）に書く。一度読めた大会の行は、ページが空になっても消さない。
"""
import csv
import datetime
import os
import sys
import time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import ibjjf_bracket  # noqa: E402
import ibjjf_gs  # noqa: E402

OUT = os.path.join(ibjjf_gs.DATA, 'auto', 'ibjjf_japan')
COLS = ['event', 'name', 'year', 'division', 'place', 'name_en', 'team']


def rows(n, name, year, page):
    return [dict(zip(COLS, (n, name, year, d, pl, nm, tm))) for d, pl, nm, tm in ibjjf_gs.parse(page) if nm]


def main():
    from common import fetch
    this = datetime.date.today().year
    p = os.path.join(OUT, 'podium.tsv')
    old = ibjjf_gs.read_tsv(p)
    res = {}
    for n, (name, year) in sorted(ibjjf_bracket.list_events(fetch(ibjjf_gs.LIST)).items(), key=lambda x: int(x[0])):
        if int(year) < this - 1 and os.environ.get('IBJJF_JAPAN_ALL') != '1':
            continue
        try:
            r = rows(n, name, year, fetch(f'https://ibjjf.com/events/{n}/results'))
        except Exception as e:   # noqa: BLE001
            print('skip', n, e)
            continue
        print(n, name, year, len(r))
        if r:
            res[n] = r
        time.sleep(1)
    new = [r for r in old if r['event'] not in res] + [r for v in res.values() for r in v]
    new.sort(key=lambda r: int(r['event']))   # 同じ大会の中は公式の並びのまま
    os.makedirs(OUT, exist_ok=True)
    with open(p, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLS, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(new)
    print('rows', len(new))


if __name__ == '__main__':
    main()
