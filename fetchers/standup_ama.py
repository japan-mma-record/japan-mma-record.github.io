"""Stand up アマチュア（スタンドアップキックボクシング）の公式サイトの「試合結果」の記事から、トーナメントの入賞者を自動で取り込む（作業E 19回目）。

読む所：https://standup-kick.com/amateur/ の一覧（1ページ目）と、住所が /amanews/result/ の記事。記事の形は新空手の公式ブログと同じなので、読み取りは fetchers/shinkarate.py の parse_text を使う。
書く所：data/standup_ama/podium.tsv（data/podium.tsv と同じ形）・events.tsv（読んだ大会）。
新空手との合同の大会（新空手×Stand up・JAPAN CUP・新空手ジュニア）は、新空手の公式ブログから入るので入れない。「ワンマッチ」は勝った選手の名前だけなので入れない。

使い方: python3 fetchers/standup_ama.py          新しい記事だけ
        python3 fetchers/standup_ama.py フォルダ   保存した記事を全部
"""
import datetime
import glob
import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shinkarate as K

OUT = os.path.join(K.ROOT, 'data', 'standup_ama')
TOP = 'https://standup-kick.com/amateur/'
PKEY = 'stand_up_ama'
# 前から手で入れてある大会（試合が1〜7つ入っている）。入賞者が同じ大会に付くように名前をそろえる
SAME = {'2020-10-25': 'Stand up アマチュアvol.1', '2020-12-20': 'Stand upアマチュアin TOKYO', '2021-03-07': 'Stand upアマチュアinTOKYOvol.3', '2022-12-04': 'Stand upアマチュア全日本選手権大会', '2023-02-26': '第11回Stand upアマチュアin東京',
        '2023-04-23': '第12回 Stand upアマチュアin東京', '2023-07-16': '第13回Stand upアマチュアin東京', '2023-09-24': '第14回Stand upアマチュア in 東京'}


def parse(t, url):
    m = re.search(r'(?s)<h2[^>]*>\s*<span class="event_cat">[^<]*</span>(.*?)</h2>(.*?)(?:<footer|<div class="(?:next|prev|pager|related)|</section>)', t)
    if not m:
        return None
    title = re.sub(r'\s+', ' ', K.nfkc(html.unescape(re.sub(r'<[^>]+>', '', m[1])))).strip()
    title = re.sub(r'^20\d\d/', '', title)
    y = re.search(r'/(\d{4})/(\d\d)/(\d\d)/\d+/?$', url)
    return (title,) + K.parse_text(title, datetime.date(int(y[1]), int(y[2]), int(y[3])), K.lines(m[2]))


def main():
    evs, pod = K.read(os.path.join(OUT, 'events.tsv'), K.EVH), K.read(os.path.join(OUT, 'podium.tsv'), K.POH)
    seen = {e['url'] for e in evs}
    skd = {e['date'] for e in K.read(os.path.join(K.OUT, 'events.tsv'), K.EVH)}
    if len(sys.argv) > 1:
        src = []
        for f in glob.glob(os.path.join(sys.argv[1], '*amanews_result*')):
            k = re.search(r'result_(\d{4})_(\d\d)_(\d\d)_(\d+)', f)
            src.append((f'https://standup-kick.com/amanews/result/{k[1]}/{k[2]}/{k[3]}/{k[4]}/', open(f, encoding='utf-8', errors='replace').read()))
    else:
        us = sorted(set(re.findall(r'https://standup-kick\.com/amanews/result/\d{4}/\d\d/\d\d/\d+/', K.get(TOP))))
        print('結果の記事', len(us))
        src = [(u, K.get(u)) for u in us if u not in seen]
    n = 0
    for u, t in sorted(src):
        if u in seen:
            continue
        r = parse(t, u)
        if not r:
            print('読めない記事', u)
            continue
        title, d, name, ven, ps, bs = r
        if re.search(r'新空手|JAPAN CUP|K-4|関西 ?GRAND|関西GP', title) or d in skd:
            continue
        if not d or not ps:
            print('入れない', d, title, len(bs))
            continue
        if any(e['date'] == d for e in evs):
            print('同じ日', d, title)
            continue
        name = SAME.get(d, re.sub(r'\s*試合$', '', name))
        n += 1
        evs.append({'sb_id': 'su' + d.replace('-', ''), 'date': d, 'name': name, 'venue': ven, 'url': u})
        done = set()
        for c, p, nm, g in ps:
            if (c, nm) in done:
                continue
            done.add((c, nm))
            pod.append({'promotion': PKEY, 'date': d, 'event_name_ja': name, 'division': re.sub(r'^Stand up(?:アマチュアChampionship|アマチュア)? (?=.*クラス)', '', c), 'place': p, 'name_ja': nm, 'team': g, 'source_url': u, 'venue': ven})
        print('入れた', d, name, ven, len(done), '試合', len(bs))
    if n:
        K.write(os.path.join(OUT, 'events.tsv'), K.EVH, sorted(evs, key=lambda e: e['date']))
        K.write(os.path.join(OUT, 'podium.tsv'), K.POH, sorted(pod, key=lambda r: r['date']))
    print('足した大会', n)


if __name__ == '__main__':
    main()
