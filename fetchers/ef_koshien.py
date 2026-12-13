"""eFight の【K-1甲子園】の試合結果の記事（「＜全試合結果＞」の下に「▼第N試合　見出し」「○名前（高校/ジム）」「決まり手」「●名前（…）」が並ぶもの）を読む（100回目。手で一度だけ動かす）。

毎週の取り込み（fetchers/efight_kick.py の K-1甲子園 のタグ）は、記事の日付の行が「2011年8月27日（土）東京・新宿FACE」の前の行に大会名が無い形などで読めず、
2011年の東日本ラウンド（36試合）などが入っていなかった。
  ・記事一覧の JSON（/wp-json/wp/v2/posts?search=甲子園&…&_fields=date,link,title,content）のうち、題名が【K-1甲子園】で、本文に「全試合結果」がある記事だけ読む。
  ・大会の日付・会場は本文の「YYYY年M月D日（曜）会場」の行、大会名は「 」の中の行（「K-1甲子園2011 地区代表決定戦 東日本ラウンド」）。
  ・読み方は fetchers/boutreview_kick.py の parse（勝者は ○● の印だけ）。
  ・所属は「（山梨県立ひばりが丘/タナベ）」の最後の「/」の後ろのジムだけ（高校名は所属にしない。HANDOVER.md の K-1甲子園の決まり）。
    「同校空手部」「〇〇高校」のような学校の部、「/」の無いものは入れない。

使い方: python3 fetchers/ef_koshien.py 記事一覧のJSON [...]  → data/efk_koshien/events.tsv・bouts.tsv
"""
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boutreview_kick as BK   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']


def gym_of(g):
    parts = [x.strip() for x in re.split(r'[/／]', g or '') if x.strip()]
    if len(parts) < 2:
        return ''
    x = parts[-1]
    if re.search(r'同校|高校|高等|学校|学園|学院|大学|(?<!支)部$', x):
        return ''
    return x


def main(paths):
    evs, bs = {}, []
    for path in paths:
        for p in json.load(open(path, encoding='utf-8')):
            title = BK.H.unescape(re.sub(r'<[^>]+>', '', p['title']['rendered']))
            body = p['content']['rendered']
            if not title.startswith('【K-1甲子園】') or '全試合結果' not in body:
                continue
            lines = [re.sub(r'^合わせ一本$', '一本（合わせ一本）', x) for x in BK.body_lines(body)]   # 「合わせ一本」（技あり2つ）も一本
            k = next((i for i, x in enumerate(lines) if re.match(r'^\d{4}年\s*\d{1,2}月\s*\d{1,2}日', x)), None)
            if k is None:
                print('!!! 日付の行が無い', p['link'])
                continue
            name = next((re.sub(r'^[「『]|[」』]$', '', x) for x in reversed(lines[max(0, k - 3):k]) if re.match(r'^[「『].*K-1甲子園', x)), '')
            ev, bouts = BK.parse(lines[k:])
            if not ev['date'] or not bouts:
                print('!!! 読めない', p['link'], ev['date'], len(bouts))
                continue
            sid = ev['date'].replace('-', '')
            if sid in evs:
                continue
            for x in bouts:
                x['sb_id'] = sid
                x['gym1'], x['gym2'] = gym_of(x['gym1']), gym_of(x['gym2'])
            evs[sid] = {'sb_id': sid, 'date': ev['date'], 'name': name or title, 'venue': re.sub(r'\s*開場.*$', '', ev['venue']), 'url': p['link']}
            bs += bouts
            print(sid, evs[sid]['name'], evs[sid]['venue'], '試合', len(bouts))
    out = os.path.join(ROOT, 'data', 'efk_koshien')
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(sorted(evs.values(), key=lambda e: e['sb_id']))
    with open(os.path.join(out, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, F, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        w.writerows(bs)


if __name__ == '__main__':
    main(sys.argv[1:])
