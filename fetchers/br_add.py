"""BOUTREVIEW の試合結果の記事（reports/item_N.html）を probe-web の履歴から読み、data/<フォルダ>/ に1大会として書く（95回目。手で一度だけ動かす）。
fetchers/boutreview_kick.py の parse で読む（「YYYY年M月D日 会場」の行・▼見出し・○●の印）。アマチュア・ジュニア・エキシビションなどの試合は入れない。
先に python3 fetchers/efh_paged.py --index で probe-web の履歴の表（/tmp/claude-0/w/idx.json）を作っておく。

使い方: python3 fetchers/br_add.py フォルダ 記事の住所 [大会名]
"""
import csv
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boutreview_kick as BK   # noqa: E402

SK = r'アマ|ジュニア|キッズ|中学|小学|U-?1\d|エキシ|NEXT☆LEVEL|1分30秒|2分2R|オヤジ|OYAZI|ワンキャッチ|セミプロ'
F = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']


def main():
    folder, url = os.path.join('data', sys.argv[1]), sys.argv[2]
    name = sys.argv[3] if len(sys.argv) > 3 else ''
    idx = json.load(open('/tmp/claude-0/w/idx.json'))
    k = idx[url]
    t = subprocess.run(['git', 'show', f'{k[0]}:probe/out/{k[1]}.html'], capture_output=True, text=True).stdout
    lines = BK.body_lines(t)
    i = next((j for j, x in enumerate(lines) if re.match(r'^\d{4}年\s*\d{1,2}月\s*\d{1,2}日', x)), 0)   # ページ全体なので、記事の日付の行の少し前から読む
    ev, bouts = BK.parse(lines[max(0, i - 2):])
    bouts = [x for x in bouts if not re.search(SK, x['label'] + ' ' + x['title'])]
    sid = ev['date'].replace('-', '')
    assert sid, 'no date'
    nums = [x['match_no'] for x in bouts]
    if not all(nums) or len(set(nums)) < len(nums):
        for i, x in enumerate(bouts):
            x['match_no'] = str(len(bouts) - i)
    for x in bouts:
        x['sb_id'] = sid
    os.makedirs(folder, exist_ok=True)
    pe, pb = os.path.join(folder, 'events.tsv'), os.path.join(folder, 'bouts.tsv')
    E = list(csv.DictReader(open(pe), delimiter='\t')) if os.path.exists(pe) else []
    B = list(csv.DictReader(open(pb), delimiter='\t')) if os.path.exists(pb) else []
    E = [x for x in E if x['sb_id'] != sid] + [{'sb_id': sid, 'date': ev['date'], 'name': name or ev['name'], 'venue': ev['venue'], 'url': url}]
    B = [x for x in B if x['sb_id'] != sid] + bouts
    with open(pe, 'w', newline='') as f:
        w = csv.DictWriter(f, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(sorted(E, key=lambda x: x['sb_id']))
    with open(pb, 'w', newline='') as f:
        w = csv.DictWriter(f, F, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        w.writerows(sorted(B, key=lambda x: x['sb_id']))
    print(ev['date'], name or ev['name'], ev['venue'], len(bouts))
    for x in bouts:
        print(' ', x['match_no'], x['title'][:40], '|', x['fighter1'], x['gym1'], 'vs', x['fighter2'], x['gym2'], x['winner'], x['method'], x['round'], x['time'])


if __name__ == '__main__':
    main()
