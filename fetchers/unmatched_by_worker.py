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

# 団体 → 係（data/team/assignments.md の分け方）。2026-12-30 07:05 のユーザーの指示で10人の体制に戻した：
# MMA 5団体＝作業6（作業11〜15 の残りを引き継ぐ）、K-1・Krush・シュートボクシング＝作業3、ボクシングの日本王座・OPBF・世界戦＝作業5、
# 新人王＝作業2、柔術＝作業8。ほかは「（団体の係が決まっていない）」。（作業5 2026-12-30。前は 27日の5人の分け）
_M = '作業6'
PROMO = {'shooto': _M, 'shooto_ama': _M, 'pancrase': _M, 'pancrase_ama': _M, 'deep': _M, 'deep_jewels': _M, 'deep_ama': _M,
         'jewels': _M, 'rizin': _M, 'breakingdown': _M, 'pride': _M, 'dynamite': _M, 'igf': _M,
         'k1': '作業3', 'k1_max': '作業3', 'krush': '作業3', 'shoot_boxing': '作業3',
         'boxing_japan': '作業5', 'boxing_opbf': '作業5', 'boxing_world': '作業5', 'boxing_shinjinou': '作業2'}
DROP, STANDUP, SITE_BJJ = set(), set(), set()
BJJ = ('jbjjf', 'asjjf', 'ibjjf', 'sjjif', 'sjjjf', 'jjfj', 'bjj_local', 'paraestra')


def rows(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp, delimiter='\t'))


def worker_of(src):
    m = re.search(r'作業\s*(\d+)', src or '')
    if not m:
        return ''
    # 作業11〜15（5団体の再確認係）は 2026-12-30 から止めたまま。残りは作業6 が引き継ぐ
    return '作業6' if 11 <= int(m[1]) <= 15 else f'作業{m[1]}'


def main():
    global DROP, STANDUP, SITE_BJJ
    site = json.load(open(os.path.join(D, 'site.json'), encoding='utf-8'))
    DROP = set(site.get('kick_amateur_drop') or [])
    STANDUP = set(site.get('standup_promotions') or [])
    SITE_BJJ = set(site.get('bjj_promotions') or []) | set(site.get('grappling_promotions') or [])
    ev = {e[0]: e for e in json.load(open(os.path.join(S, 'events.json'), encoding='utf-8'))}
    # サイトに無い大会の団体（data/core/events.tsv：event_id, promotion, …。2026-12-30 作業5：消したキックのアマの団体を分けるため）
    srcev = {}
    for r in csv.reader(open(os.path.join(D, 'core', 'events.tsv'), encoding='utf-8'), delimiter='\t'):
        if len(r) > 1:
            srcev.setdefault(r[0], r[1])
    # 取り込みのフォルダの大会（mh4oa50 など。build.py の一覧の「('フォルダ', '団体', '番号の頭', …)」）も、番号の頭で団体を引く（作業5 2026-12-31。
    # 沖縄のアマのキックの 92行が「団体の係が決まっていない」に入っていた）
    _pre = sorted(re.findall(r"\('[a-z0-9_]+', '([a-z0-9_]+)', '([a-z0-9]+)', '[^']*', (?:True|False)\)", open(os.path.join(os.path.dirname(D), 'build.py'), encoding='utf-8').read()),
                  key=lambda t: -len(t[1]))
    def _by_prefix(eid):
        return next((pk for pk, pre in _pre if eid.startswith(pre) and eid[len(pre):len(pre) + 1].isalnum()), '')
    for r in rows(os.path.join(D, 'fixes.tsv')) + rows(os.path.join(D, 'gyms.tsv')):
        k = r.get('event_id') or ''
        if k and k not in srcev and k not in ev:
            x = _by_prefix(k)
            if x:
                srcev[k] = x
    for r in rows(os.path.join(D, 'event_fixes.tsv')):   # 団体の付け替え（BRAVE-43 → tohoku_brave など）
        if r.get('field') == 'promotion' and r.get('value'):
            srcev[r['event_id']] = r['value']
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
        if re.match(r'^(?:j[0-9a-f]{8}|m\d+|jb\d+)$', eid):   # jb…＝JBJJF のトーナメント表の2人・3人の区分（作業5 45回目）
            return 'j（柔術）'
        x = srcev.get(eid)
        if x and x in DROP:
            return '（消した団体：' + x + '）'
        return '（サイトに無い大会' + (f'：{x}' if x else '') + '）'

    def owner(s, p, gym=False):
        w = worker_of(s)
        if w:
            return w
        m = re.match(r'（サイトに無い大会：(.+)）$', p)
        if m:
            p = m[1]
        if p in PROMO:
            return PROMO[p]
        if p.startswith(BJJ) or p == 'j（柔術）' or p in SITE_BJJ:
            return '作業8（柔術）'
        if p.startswith('（消した団体'):
            return '（直さなくてよい：サイトから消した団体）'
        if p in STANDUP:   # 所属は作業7（キックの所属）、ほかの直しは作業1（今のキック）
            return '作業7' if gym else '作業1'
        if p and not p.startswith('（'):
            return '作業6'   # ほかの MMA 団体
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
        kind = 'gyms（大会が無い）' if r.get('note') == 'no_event' else 'gyms（まとめた大会・同じ所属が入っている。害なし）' if r.get('note') == 'merged_same_gym' else 'gyms（まとめた大会のもとの番号）' if r.get('note') == 'merged' else 'gyms' + (f"（{r['note']}）" if r.get('note') else '')
        k = (kind, owner(gsrc.get((r['event_id'], r['match_no'], r['name'], r['gym']), ''), p, True), p)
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
