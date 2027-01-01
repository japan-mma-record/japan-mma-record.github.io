"""進み具合の数を data/completion.tsv に1行足す（python3 build.py の後に  python3 fetchers/completion.py "ラベル"）。

数え方（2026-12-07・51回目に決めた。50回目までの行は手で数えたもので、少し数え方が違う）：
  大会数・試合数 … 柔術の大会（番号が j・m で始まるもの）を除き、柔術でない試合が1つ以上ある大会と、その柔術でない試合
  会場が空 … 上の大会のうち会場が空のもの
  勝敗不明・決まり手が空・R・時間が空 … 上の試合のうち、勝者が空・決まり手が空・R か時間が空のもの（中止の試合も含む）
  所属の入っている割合 … 上の試合の選手（1試合2人）のうち、所属が入っている割合
  柔術で試合0の大会 … 柔術の大会（j・m で始まる大会と、試合が全部柔術の大会）のうち、試合（トーナメント表）が1つもないもの
  海外の記録サイトの日本の大会の突き合わせ率 … data/sherdog の日本で開かれた大会・試合のうち、bout_map.tsv で結びついたもの（あちらの記録から足した sd の大会も含む）
  シュートボクシングの2009年以前 … 団体が shoot_boxing で日付が2010年より前の大会と、その試合
  空手・空道を除いた決まり手が空・R・時間が空 … ルールが「空手（フルコンタクト）」「空道・その他」の試合を除いた数（2026-12-26 から）
  2026-12-27 から：ノーギの柔術の試合の公開用のルールが「グラップリング」になったので、区分名・大会名にノーギとあるグラップリングの試合も柔術として除く
  （同じ日のビルドで比べると、前からグラップリングだったノーギの試合 約240試合の分だけ大会数・試合数・空きが減る。作業8）
  2027-01-01 から：「柔術で試合0の大会」から、空手・空道・新空手などの入賞だけの大会（大会番号が j で始まるが柔術でないもの。約800）を外す（決め事(bp)。作業5 53回目）。
  分野は団体で決める：NONBJJ の団体か、その団体の試合のルールでいちばん多いものが空手・空道・立ち技のもの
"""
import csv
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, '_site', 'data')
D = os.path.join(ROOT, 'data')


NOGI = re.compile(r'ノーギ|no[-‐ ]?gi', re.I)   # build.py の NOGI_RX・NOGI_BOTH_RX と同じ
BOTH = re.compile(r'(\bgi|bjj|jiu[- ]?jitsu|柔術|道着)[^&＆・/+]{0,8}?\s*(&|＆|・|/|\+|\band\b)\s*(no[-‐ ]?gi|ノーギ)|(no[-‐ ]?gi|ノーギ)\s*(&|＆|・|/|\+|\band\b)\s*(gi\b|道着|柔術|bjj)', re.I)


NONBJJ = {'daidojuku', 'shinkarate', 'zendokai_rf', 'kyokushinkan', 'kyokushin', 'shinkyokushin', 'seidokaikan', 'shidokan'}   # 空手・空道の団体（入賞だけの大会がある）
NONBJJ_RULES = ('空手（フルコンタクト）', '空道・その他', 'アマチュア（立ち技）', 'キック')


def rows(p):
    with open(p, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp, delimiter='\t'))


EB = []   # （大会, 試合）。R・時間の空きの団体・年ごとの表に使う


def rt_by_promotion(eb):
    """R・時間の空きを団体・年ごとに data/team/work/rt_blank_by_promotion.tsv に出す（リーダーが空きを振り分けるための表。作業5 2027-01-02 58回目）"""
    import collections
    meta = json.load(open(os.path.join(S, 'meta.json'), encoding='utf-8'))
    pl = meta.get('plabel') or {}
    n, tot, rule, ptot = collections.Counter(), collections.Counter(), {}, collections.Counter()
    for e, b in eb:
        k = (e[2], e[1][:4])
        tot[k] += 1
        rule.setdefault(e[2], collections.Counter())[b[11] or 'MMA'] += 1
        if not b[7] or not b[8]:
            n[k] += 1
            ptot[e[2]] += 1
    with open(os.path.join(D, 'team', 'work', 'rt_blank_by_promotion.tsv'), 'w', encoding='utf-8') as fp:
        fp.write('競技（ルール）\t団体\t団体名\t年\tR・時間が空\t試合数\t団体の空きの合計\n')
        for (p, y), c in sorted(n.items(), key=lambda x: (-ptot[x[0][0]], x[0][0], x[0][1])):
            fp.write('\t'.join(map(str, (rule[p].most_common(1)[0][0], p, pl.get(p, p) if isinstance(pl, dict) else p, y, c, tot[(p, y)], ptot[p]))) + '\n')


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else ''
    E = json.load(open(os.path.join(S, 'events.json'), encoding='utf-8'))
    B = json.load(open(os.path.join(S, 'bouts.json'), encoding='utf-8'))
    ev, bt = [], []
    bjj0 = 0
    prule = {}
    for e in E:
        for b in B.get(e[0], []):
            prule.setdefault(e[2], {}).setdefault(b[11], 0)
            prule[e[2]][b[11]] += 1
    nonbjj = NONBJJ | {p for p, c in prule.items() if max(c, key=c.get) in NONBJJ_RULES}
    sb_e = sb_b = 0
    for e in E:
        bs = B.get(e[0], [])
        # ノーギの区分の柔術の試合は、公開用のルールの欄が「グラップリング」になった（2026-12-27 作業8）。前と同じ数え方にするため柔術として除く
        nb = [b for b in bs if b[11] != '柔術' and not (b[11] == 'グラップリング' and (NOGI.search(b[9] or '') or NOGI.search(e[3] or '') and not BOTH.search(e[3] or '')))]
        if e[0].startswith(('j', 'm')) or (bs and not nb) or (not bs and e[2] in ('jbjjf', 'asjjf', 'ibjjf')):
            if not bs and e[2] not in nonbjj:
                bjj0 += 1
            continue
        if not nb:
            continue
        ev.append(e)
        bt += nb
        EB.extend((e, b) for b in nb)
        if e[2] == 'shoot_boxing' and e[1] < '2010':
            sb_e += 1
            sb_b += len(nb)
    # 空手（フルコンタクト）・空道の試合は出典（大会の結果の PDF・トーナメント表）に決まり手・R・時間が無いものが多く、足すと空きの数が増えて見える
    # （2026-12-25〜26 に新極真会 約770・空道 約2,100試合が入り、決まり手が空 2,451→4,641 になった）。それを除いた数も出す（最後の列。作業5 2026-12-26）
    nk = [b for b in bt if b[11] not in ('空手（フルコンタクト）', '空道・その他')]
    gyms = sum(1 for b in bt for k in (16, 17) if len(b) > k and b[k])
    sev = {r['url']: r for r in rows(os.path.join(D, 'sherdog', 'events.tsv'))}
    jp = {u for u, r in sev.items() if 'Japan' in (r.get('location') or '')}
    bm = rows(os.path.join(D, 'sherdog', 'bout_map.tsv'))
    mev = {r['sd_event'] for r in bm}
    mb = {(r['sd_event'], frozenset((r['f1_url'], r['f2_url']))) for r in bm}
    fj = [f for f in rows(os.path.join(D, 'sherdog', 'fights.tsv')) if f['event_url'] in jp]
    # あちらの記録から自動で足した大会（大会番号 sd＋あちらの番号、build.py の add_sherdog_only）の試合も結びついたものとして数える（66回目）
    sdn = {e[0][2:] for e in E if e[0].startswith('sd')}
    for f in fj:
        if (f['event_url'].rsplit('-', 1)[-1]) in sdn:
            mev.add(f['event_url'])
            mb.add((f['event_url'], frozenset((f['f1_url'], f['f2_url']))))
    ejp = {f['event_url'] for f in fj}
    em = len(ejp & mev)
    fm = sum(1 for f in fj if (f['event_url'], frozenset((f['f1_url'], f['f2_url']))) in mb)
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d %H:%M')
    line = [f'{now}（{label}）' if label else now, len(ev), len(bt), sum(1 for e in ev if not e[4]),
            sum(1 for b in bt if b[5] == ''), sum(1 for b in bt if not b[6]), sum(1 for b in bt if not b[7] or not b[8]),
            f'{gyms / (2 * len(bt)) * 100:.1f}%', bjj0,
            f'{em / len(ejp) * 100:.1f}%（{em}/{len(ejp)}）・{fm / len(fj) * 100:.1f}%（{fm}/{len(fj)}）', f'{sb_e}・{sb_b}', sum(1 for b in bt if b[11] == 'キック'),
            '・'.join(str(x) for x in (sum(1 for b in nk if not b[6]), sum(1 for b in nk if not b[7] or not b[8])))]   # 最後の列：キックの試合数（90回目から）
    rt_by_promotion(EB)
    with open(os.path.join(D, 'completion.tsv'), 'a', encoding='utf-8') as fp:
        fp.write('\t'.join(map(str, line)) + '\n')
    print('\t'.join(map(str, line)))


if __name__ == '__main__':
    main()
