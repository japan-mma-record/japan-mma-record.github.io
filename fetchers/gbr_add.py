"""GBR（gbring.com）の速報の試合結果のページを probe-web の履歴から読み、data/<フォルダ>/ に1大会ずつ書く（95回目。手で一度だけ動かす）。
fetchers/boutreview_old_kick.py の GBR の読み方（▼見出し・○●の印）と同じ。キック以外のルール・アマチュア・短いラウンドの試合は SKIP で外す。
先に python3 fetchers/efh_paged.py --index で probe-web の履歴の表（/tmp/claude-0/w/idx.json）を作っておく。

使い方: python3 fetchers/gbr_add.py フォルダ 住所 [大会名] [外す見出しの正規表現（SKIP に足す）]
"""
import csv
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boutreview_old_kick as B   # noqa: E402
import boutreview_kick as BK      # noqa: E402

SKIP = (r'空手|カポエイラ|中国拳法|柔道|MMA|総合|Mixed|ミックス|ミクスト|プロ格|サバット|パンクラス|Grule|G-\d|ケンカ|アマ|ジュニア|キッズ|中学|小学|'
        r'オヤジ|シニア|一般|セレクション|プロ査定|トライアウト|エキシ|ワンマッチ|異種|2分2R|1分30秒|90秒|U-?1\d|ヘッドギア')
F = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']


def page(url):
    idx = json.load(open('/tmp/claude-0/w/idx.json'))
    k = idx[url]
    return B.dec(subprocess.run(['git', 'show', f'{k[0]}:probe/out/{k[1]}.html'], capture_output=True).stdout)


def main():
    folder = os.path.join('data', sys.argv[1])
    url = sys.argv[2]
    name = sys.argv[3] if len(sys.argv) > 3 else ''
    skip = SKIP + ('|' + sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] else '')
    t = page(url)
    date, hname, venue, _, _ = B.head_info(t, url)
    _, bouts = BK.parse(BK.body_lines(t))
    bouts = [x for x in bouts if not re.search(skip, x['label'] + ' ' + x['title'])]
    sid = date.replace('-', '')
    name = name or re.sub(r'^[「『]|[」』]$', '', hname).strip()
    nums = [x['match_no'] for x in bouts]
    if not all(nums) or len(set(nums)) < len(nums):
        for i, x in enumerate(bouts):
            x['match_no'] = str(len(bouts) - i)
    for x in bouts:
        x['sb_id'] = sid
    os.makedirs(folder, exist_ok=True)
    pe, pb = os.path.join(folder, 'events.tsv'), os.path.join(folder, 'bouts.tsv')
    E = list(csv.DictReader(open(pe), delimiter='\t')) if os.path.exists(pe) else []
    Bs = list(csv.DictReader(open(pb), delimiter='\t')) if os.path.exists(pb) else []
    E = [x for x in E if x['sb_id'] != sid] + [{'sb_id': sid, 'date': date, 'name': name, 'venue': venue, 'url': url}]
    Bs = [x for x in Bs if x['sb_id'] != sid] + bouts
    with open(pe, 'w', newline='') as f:
        w = csv.DictWriter(f, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(sorted(E, key=lambda x: x['sb_id']))
    with open(pb, 'w', newline='') as f:
        w = csv.DictWriter(f, F, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        w.writerows(sorted(Bs, key=lambda x: (x['sb_id'], -int(x['match_no'] or 0))))
    print(date, name, venue, len(bouts))
    for x in bouts:
        print(' ', x['match_no'], x['title'][:40], '|', x['fighter1'], x['gym1'], 'vs', x['fighter2'], x['gym2'], x['winner'], x['method'], x['round'], x['time'])


if __name__ == '__main__':
    main()
