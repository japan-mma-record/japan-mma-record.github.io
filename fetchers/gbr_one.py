"""GBR（gbring.com）の速報の結果ページを1大会ずつ読み、data/<フォルダ>/ に足す（100回目。手で一度だけ。毎週の取り込みの範囲の外で抜けていた大会用）。

ページは「▼第N試合 見出し」「○名前（所属/肩書き）」「決まり手」「●名前（…）」の形（fetchers/boutreview_kick.py の parse で読む。勝者は ○● の印だけ。
エキシビション・アマチュア・不戦勝は parse が入れない）。大会名は日付の行の前の「 」の中の行、所属は（ ）の最初の「/」の前（boutreview_kick.py と同じ）。

使い方: python3 fetchers/gbr_one.py フォルダ 保存したページ=URL ...
  同じ大会（sb_id＝日付）の行は置き換える。
"""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boutreview_kick as BK   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']


def main(folder, args):
    out = os.path.join(ROOT, 'data', folder)
    os.makedirs(out, exist_ok=True)
    pe, pb = os.path.join(out, 'events.tsv'), os.path.join(out, 'bouts.tsv')
    evs = list(csv.DictReader(open(pe, encoding='utf-8'), delimiter='\t')) if os.path.exists(pe) else []
    bs = list(csv.DictReader(open(pb, encoding='utf-8'), delimiter='\t')) if os.path.exists(pb) else []
    for a in args:
        path, url = a.split('=', 1)
        t = open(path, 'rb').read().decode('cp932', 'replace')
        lines = [re.sub(r'^延長R\s*(?=判定)', '延長', x) for x in BK.body_lines(t)]   # 「延長R 判定3-0」
        k = next(i for i, x in enumerate(lines) if re.match(r'^\d{4}年\s*\d{1,2}月\s*\d{1,2}日', x) and i > 0 and re.match(r'^[「『]', lines[i - 1]))
        name = re.sub(r'^[「『]|[」』]$', '', lines[k - 1]).strip()
        ev, bouts = BK.parse(lines[k:])
        sid = ev['date'].replace('-', '')
        for x in bouts:
            x['sb_id'] = sid
        evs = [e for e in evs if e['sb_id'] != sid] + [{'sb_id': sid, 'date': ev['date'], 'name': name, 'venue': ev['venue'], 'url': url}]
        bs = [b for b in bs if b['sb_id'] != sid] + bouts
        print(sid, name, ev['venue'], '試合', len(bouts))
        for x in bouts:
            print('   ', x['match_no'], x['title'][:30], x['fighter1'], x['gym1'][:12], x['winner'], x['fighter2'], x['gym2'][:12], x['method'], x['round'], x['time'])
    with open(pe, 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(sorted(evs, key=lambda e: e['sb_id']))
    with open(pb, 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, F, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        w.writerows(bs)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
