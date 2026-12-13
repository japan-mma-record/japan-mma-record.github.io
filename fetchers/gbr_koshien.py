"""GBR（gbring.com）の速報の K-1甲子園の地区予選のページ（2009年6月28日 関東地区予選・2010年8月25日 東日本ラウンド）を読む（100回目。手で一度だけ）。

ページは「▼第N試合 見出し」「○名前（高校/ジム）」「決まり手」「●名前（…）」の形（fetchers/boutreview_kick.py の parse で読む。勝者は ○● の印だけ）。
「合わせ一本」は一本、不戦勝・エキシビションは入れない。所属は（高校/ジム）の最後のジムだけ（fetchers/ef_koshien.py の gym_of と同じ）。
2009年のページはトーナメントの試合の結果が本文の読み物だけなので、▼の見出しのある特別試合・査定試合だけが入る。

使い方: python3 fetchers/gbr_koshien.py 保存したページ=URL ...  → data/gbr_koshien/events.tsv・bouts.tsv
"""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boutreview_kick as BK   # noqa: E402
from ef_koshien import gym_of, F   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(args):
    evs, bs = [], []
    for a in args:
        path, url = a.split('=', 1)
        t = open(path, 'rb').read().decode('cp932', 'replace')
        lines = [re.sub(r'^合わせ一本$', '一本', x) for x in BK.body_lines(t)]
        k = next(i for i, x in enumerate(lines) if re.match(r'^\d{4}年\s*\d{1,2}月\s*\d{1,2}日', x) and i > 0 and 'K-1甲子園' in lines[i - 1])
        name = re.sub(r'^[「『]|[」』]$', '', lines[k - 1]).strip()
        ev, bouts = BK.parse(lines[k:])
        sid = ev['date'].replace('-', '')
        for x in bouts:
            x['sb_id'] = sid
            x['gym1'], x['gym2'] = gym_of(x['gym1']), gym_of(x['gym2'])
        evs.append({'sb_id': sid, 'date': ev['date'], 'name': name, 'venue': ev['venue'], 'url': url})
        bs += bouts
        print(sid, name, ev['venue'], '試合', len(bouts))
    out = os.path.join(ROOT, 'data', 'gbr_koshien')
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(evs)
    with open(os.path.join(out, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, F, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        w.writerows(bs)


if __name__ == '__main__':
    main(sys.argv[1:])
