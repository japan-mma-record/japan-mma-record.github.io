"""JBJJF のエントリーリスト（data/team/work/jbjjf_entry_readings.tsv。保存サイトで読んだ entry_list2.htm の 大会・区分・漢字・所属）から、
サイトの同じ大会の試合で所属が空の選手の所属を data/gyms.tsv の形で出す（作業8 2026-12-27）。

  python3 build.py のあと  python3 fetchers/jbjjf_entry_gyms.py          … 候補を表示だけ
                           python3 fetchers/jbjjf_entry_gyms.py --write  … data/gyms.tsv に足す（同じ行があれば足さない）

決まり：
  - 大会は、エントリーリストの大会名とサイトの団体 jbjjf の大会名が同じ（字の幅・空白と「ブラジリアン」「柔術」「トーナメント」「選手権」「大会」「＆シニア」を除いて比べる）で、
    住所の /tournament/<年>/ と年が1年以内のものが1つだけのとき（保存の日付は大会の日と違うことがあるので使わない）。
  - 名前は空白を除いて全部同じ人だけ。同じ大会のエントリーリストに同じ名前で別の所属が2つ以上あれば使わない。
  - 所属の欄が空・「フリー」「無所属」のものは使わない。
"""
import csv
import json
import os
import re
import sys
import unicodedata
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRY = os.path.join(ROOT, 'data', 'team', 'work', 'jbjjf_entry_readings.tsv')
GYMS = os.path.join(ROOT, 'data', 'gyms.tsv')
SITE = os.path.join(ROOT, '_site', 'data')


def nn(s):
    return re.sub(r'[\s\u3000]', '', s or '')


def ekey(s):
    s = re.sub(r'\s', '', unicodedata.normalize('NFKC', s or ''))
    for w in ('ブラジリアン', '柔術', 'トーナメント', '選手権', '大会', '&シニア'):
        s = s.replace(w, '')
    # エントリーリストの見出しの書き方違い（「第9回全日本マスターズ選手権大会」「第２回全日本NO-GI選手権」。作業8 2026-12-30）
    return re.sub('(?i)no-?gi', 'ノーギ', s).replace('マスターズ', 'マスター')


def main():
    write = '--write' in sys.argv
    E = json.load(open(os.path.join(SITE, 'events.json'), encoding='utf-8'))
    B = json.load(open(os.path.join(SITE, 'bouts.json'), encoding='utf-8'))
    jb = [e for e in E if e[2] == 'jbjjf']
    ent = defaultdict(lambda: defaultdict(set))   # (大会名, 年) -> 名前 -> {(所属, 住所)}
    with open(ENTRY, encoding='utf-8', newline='') as fp:
        for r in csv.DictReader(fp, delimiter='\t'):
            m = re.search(r'/tournament/(\d{4})/', r.get('source') or '')
            gym = (r.get('gym') or '').strip()
            if not m or not gym or re.fullmatch(r'(?i)フリー|無所属|free|-+', gym):
                continue
            ent[(r['event'], int(m.group(1)))][nn(r['name_ja'])].add((gym, r['source']))
    have = set()
    with open(GYMS, encoding='utf-8', newline='') as fp:
        for r in csv.DictReader(fp, delimiter='\t'):
            have.add((r['event_id'], nn(r['name'])))
    out = []
    for (en, y), names in sorted(ent.items()):
        evs = [e[0] for e in jb if ekey(e[3]) == ekey(en) and abs(int(e[1][:4]) - y) <= 1]
        if len(evs) != 1:
            print('大会が決まらない', en, y, evs)
            continue
        k = evs[0]
        done = set()
        for x in B.get(k, []):
            for gi, ni in ((16, 2), (17, 4)):
                n = nn(x[ni])
                if x[gi] or n in done or (k, n) in have:
                    continue
                s = names.get(n)
                if s and len({g for g, u in s}) == 1:
                    g, u = sorted(s)[0]
                    done.add(n)
                    out.append((k, '0', x[ni], g, u))
    for o in out:
        print('\t'.join(o))
    print(len(out), '人')
    if write and out:
        with open(GYMS, 'a', encoding='utf-8') as fp:
            for o in out:
                fp.write('\t'.join(o) + '\n')


if __name__ == '__main__':
    main()
