"""ビルドの見張り：当たらなかった直しの行を、持ち主の作業員ごとに数える（リーダーが割り振りに使う。作業5 2026-12-26）。

python3 build.py のあとに  python3 fetchers/unmatched_by_worker.py  で data/team/work/unmatched_by_worker.tsv を作り直す。
  - _site/data/fixes_unmatched.tsv（data/fixes.tsv・fixes_official.tsv・event_fixes.tsv の、どの試合・大会にも当たらなかった行）
  - _site/data/gyms_unmatched.tsv（data/gyms.tsv の、どの試合にも当たらなかった所属の行）。note が no_event（大会番号がサイトに無い）は、
    サイトから外した大会（キックのアマチュアなど）の行が大半なので、別の種類として数える。
持ち主：元の行の出典の欄に「作業N」とあればその作業員。無い（または前のチームの「作業A」「作業B」など）ときは、大会の団体から決める（下の PROMO）。
列：種類・作業員・団体・件数・例（大会番号 試合 欄＝値。3つまで）
"""
import collections
import csv
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, '_site', 'data')
D = os.path.join(ROOT, 'data')
csv.field_size_limit(10 ** 9)

# 団体 → 係（data/team/assignments.md の分け方。2026-12-27 から作業員5人：MMA 5団体＝作業11、キック・空手＝作業1、ボクシング＝作業8、柔術＝作業8。
# ほかは「（団体の係が決まっていない）」。作業8 2026-12-27 に5人の分けに直した）
PROMO = {'shooto': '作業11', 'shooto_ama': '作業11', 'pancrase': '作業11', 'pancrase_ama': '作業11', 'deep': '作業11', 'deep_jewels': '作業11', 'deep_ama': '作業11',
         'jewels': '作業11', 'rizin': '作業11', 'breakingdown': '作業11', 'pride': '作業11', 'dynamite': '作業11', 'igf': '作業11',
         'k1': '作業1', 'k1_max': '作業1', 'krush': '作業1', 'shoot_boxing': '作業1',
         'boxing_japan': '作業8', 'boxing_opbf': '作業8', 'boxing_world': '作業8', 'boxing_shinjinou': '作業8'}
BJJ = ('jbjjf', 'asjjf', 'ibjjf', 'sjjif', 'sjjjf', 'jjfj', 'bjj_local', 'paraestra')


def rows(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp, delimiter='\t'))


def worker_of(src):
    m = re.search(r'作業\s*(\d+)', src or '')
    return f'作業{m[1]}' if m else ''


def main():
    ev = {e[0]: e for e in json.load(open(os.path.join(S, 'events.json'), encoding='utf-8'))}
    src = {}
    for name in ('fixes.tsv', 'fixes_official.tsv'):
        for r in rows(os.path.join(D, name)):
            src.setdefault((r.get('event_id'), r.get('match_no'), r.get('field'), r.get('value')), r.get('source') or '')
    for r in rows(os.path.join(D, 'event_fixes.tsv')):
        src.setdefault((r.get('event_id'), 'event_fixes', r.get('field'), r.get('value')), r.get('source') or r.get('note') or '')
    gsrc = {}
    for r in rows(os.path.join(D, 'gyms.tsv')):
        gsrc.setdefault((r.get('event_id'), r.get('match_no'), r.get('name'), r.get('gym')), r.get('source') or '')

    def promo(eid):
        e = ev.get(eid)
        if e:
            return e[2]
        return 'j（柔術）' if re.match(r'^(?:j[0-9a-f]{8}|m\d+)$', eid) else '（サイトに無い大会）'

    def owner(s, p):
        w = worker_of(s)
        if w:
            return w
        if p in PROMO:
            return PROMO[p]
        if p.startswith(BJJ) or p == 'j（柔術）':
            return '作業8（柔術）'
        return '（団体の係が決まっていない）'

    cnt, ex = collections.Counter(), collections.defaultdict(list)
    for r in rows(os.path.join(S, 'fixes_unmatched.tsv')):
        p = promo(r['event_id'])
        k = ('fixes', owner(src.get((r['event_id'], r['match_no'], r['field'], r['value']), ''), p), p)
        cnt[k] += 1
        if len(ex[k]) < 3:
            ex[k].append(f"{r['event_id']} {r['match_no']} {r['field']}={r['value']}")
    for r in rows(os.path.join(S, 'gyms_unmatched.tsv')):
        p = promo(r['event_id'])
        kind = 'gyms（大会が無い）' if r.get('note') == 'no_event' else 'gyms（まとめた大会のもとの番号）' if r.get('note') in ('merged', 'merged_same_gym') else 'gyms' + (f"（{r['note']}）" if r.get('note') else '')
        k = (kind, owner(gsrc.get((r['event_id'], r['match_no'], r['name'], r['gym']), ''), p), p)
        cnt[k] += 1
        if len(ex[k]) < 3:
            ex[k].append(f"{r['event_id']} {r['match_no']} {r['name']}＝{r['gym']}")
    out = os.path.join(D, 'team', 'work', 'unmatched_by_worker.tsv')
    with open(out, 'w', encoding='utf-8') as fp:
        fp.write('種類\t作業員\t団体\t件数\t例\n')
        for k, n in sorted(cnt.items(), key=lambda t: (t[0][0], t[0][1], -t[1])):
            fp.write('\t'.join([*k, str(n), ' / '.join(ex[k])]) + '\n')
    tot = collections.Counter()
    for (kind, w, _), n in cnt.items():
        tot[(kind, w)] += n
    for (kind, w), n in sorted(tot.items()):
        print(kind, w, n)


if __name__ == '__main__':
    main()
