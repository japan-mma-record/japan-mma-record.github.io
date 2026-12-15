"""柔術の大会の「全試合（トーナメント表）」の進み具合と、入賞者との食い違いを数える（作業G 2026-12-15）。
python3 build.py のあとに動かす。_site/data/events.json・bouts.json と _site/pd/<大会>.json（入賞者）を読む。

1. 団体ごとに「試合が入っている大会数／大会数」を出す（data/site.json の bjj_promotions の団体）。
2. 試合と入賞者の両方がある大会で、区分ごとに「優勝の選手がトーナメント表で負けていないか」「準優勝の選手が2回以上負けていないか」を見る
   （勝ち抜きのトーナメントでは優勝の選手は負けない。3人の区分の総当たりでは優勝の選手が1回負けることがあるので、3人以下の区分は見ない）。
   食い違いは入賞者を直さず、data/bjj_bracket_progress.tsv の「状態」に書く（入賞者は作業D の担当）。
使い方: python3 fetchers/bjj_bracket_check.py [--write]   （--write で data/bjj_bracket_progress.tsv の自動の行〔出典が「サイトのデータ」〕を書き直す）
"""
import collections
import csv
import datetime
import json
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, '_site')
PROG = os.path.join(ROOT, 'data', 'bjj_bracket_progress.tsv')
COLS = ['団体', '大会id', '日付', '大会名', '試合数', '出典', '状態', '調べた日']
AUTO_SRC = 'サイトのデータ（build のあと bjj_bracket_check.py で数えた）'


def dkey(s):
    s = unicodedata.normalize('NFKC', s or '')
    s = re.sub(r'[（(][^）)]*[）)]', '', re.sub(r'・(?:(?:[0-9]+分|ラウンドロビン|[^・]*(?:決勝|回戦|巴戦|ルール)[^・]*)(?=・|$))', '', s))
    return re.sub(r'\s', '', s).lower()


def nkey(s):
    return re.sub(r'[\s・･　]', '', unicodedata.normalize('NFKC', s or '')).lower()


def main():
    site = json.load(open(os.path.join(ROOT, 'data', 'site.json'), encoding='utf-8'))
    bjj = set(site.get('bjj_promotions') or [])
    events = json.load(open(os.path.join(SITE, 'data', 'events.json'), encoding='utf-8'))
    bouts = json.load(open(os.path.join(SITE, 'data', 'bouts.json'), encoding='utf-8'))
    tot = collections.Counter()
    have = collections.Counter()
    rows = []
    today = datetime.date.today().isoformat()
    for e in events:
        eid, date, pr, name = e[0], e[1], e[2], e[3]
        if pr not in bjj:
            continue
        tot[pr] += 1
        bl = bouts.get(eid) or []
        if not bl:
            continue
        have[pr] += 1
        p = os.path.join(SITE, 'pd', eid + '.json')
        pod = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else []
        loss = collections.defaultdict(collections.Counter)   # 区分 → 選手 → 負けた数
        seen = collections.defaultdict(set)
        for b in bl:
            if str(b[5]) not in ('1', '2'):
                continue
            d = dkey(b[9])
            w, l = (b[2], b[4]) if str(b[5]) == '1' else (b[4], b[2])
            loss[d][nkey(l)] += 1
            seen[d].update({nkey(w), nkey(l)})
        bad = []
        for r in pod:
            d, pl, nm = dkey(r[0]), str(r[1]), nkey(r[2])
            ent = int(r[4]) if str(r[4] if len(r) > 4 else '').isdigit() else 0
            if d not in seen or nm not in seen[d]:
                continue
            if len(seen[d]) == 2:   # 試合が決勝の1つだけの区分：優勝の選手が負けていたら食い違い（1対1でくり返し戦う大会は除く）
                if pl == '1' and loss[d][nm] and not (seen[d] - {nm} and loss[d][next(iter(seen[d] - {nm}))]):
                    bad.append(f'{r[0]} 優勝 {r[2]} が表で負けている（試合は1つだけ）')
                continue
            if len(seen[d]) <= 3 or (ent and ent <= 3):
                continue
            if pl == '1' and loss[d][nm] > 0:
                bad.append(f'{r[0]} 優勝 {r[2]} が表で{loss[d][nm]}回負けている')
            if pl == '2' and loss[d][nm] > 1:
                bad.append(f'{r[0]} 準優勝 {r[2]} が表で{loss[d][nm]}回負けている')
        st = '試合あり（入賞者と食い違いなし）' if not bad else f'試合あり・入賞者と食い違い{len(bad)}件：' + '／'.join(bad[:5]) + ('…' if len(bad) > 5 else '')
        rows.append({'団体': pr, '大会id': eid, '日付': date, '大会名': name, '試合数': str(len(bl)), '出典': AUTO_SRC, '状態': st, '調べた日': today})
    print('団体ごとの「試合が入っている大会数／大会数」')
    for pr in sorted(tot, key=lambda x: -tot[x]):
        print(f'  {pr}: {have[pr]}/{tot[pr]}')
    nbad = [r for r in rows if r['状態'].startswith('試合あり・')]
    print('試合のある柔術の大会', len(rows), '、入賞者と食い違いのある大会', len(nbad))
    for r in nbad[:30]:
        print(' ', r['大会id'], r['日付'], r['大会名'], r['状態'][:200])
    if '--write' in sys.argv:
        old = []
        if os.path.exists(PROG):
            with open(PROG, encoding='utf-8') as f:
                old = [r for r in csv.DictReader(f, delimiter='\t') if r.get('出典') != AUTO_SRC]
        with open(PROG, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, COLS, delimiter='\t', lineterminator='\n', extrasaction='ignore')
            w.writeheader()
            for r in old:
                w.writerow(r)
            summ = '・'.join(f'{pr} {have[pr]}/{tot[pr]}' for pr in sorted(tot, key=lambda x: -tot[x]) if tot[pr] >= 5)
            w.writerow({'団体': '（まとめ）', '大会id': '-', '日付': today, '大会名': '団体ごとの試合が入っている大会数／大会数', '試合数': str(sum(int(r['試合数']) for r in rows)),
                        '出典': AUTO_SRC, '状態': summ, '調べた日': today})
            for r in sorted(rows, key=lambda r: (r['団体'], r['日付'])):
                w.writerow(r)


if __name__ == '__main__':
    main()
