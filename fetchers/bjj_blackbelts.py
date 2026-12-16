"""黒帯の区分で入賞したことのある選手の一覧 data/bjj_blackbelts.tsv を作り直す（作業H）。

python3 build.py のあとに実行する（_site の選手・大会・入賞者を読む）。
「茶/黒帯」のような合同の区分は、黒帯かどうか分からないので数えない。
ASJJF の2016年のノーギの大会（NOGI6）は、公式の区分が1つ下の帯の選手も入れた合同の区分（「black」に茶帯、「purple」に青帯の選手が出ている）なので数えない。
列：fighter_id, name, team（いちばん新しい入賞の所属）, first_black_event, first_black_date, first_black_promotion, black_podiums, source_url
"""
import collections, csv, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, '_site')


NOGI6 = re.compile(r'(ALL JAPAN NOGI TOURNAMENT|NOGI JAPAN GRAND PRIX|SAITAMA NOGI TOURNAMENT) 2016')


def is_black(div):
    m = re.search(r'((?:白|灰|黄|オレンジ|緑|青|紫|茶|黒)(?:/(?:白|灰|黄|オレンジ|緑|青|紫|茶|黒))*)帯', div or '')
    return bool(m) and m.group(1) == '黒'


def main():
    ev = {e[0]: e for e in json.load(open(os.path.join(SITE, 'data', 'events.json'), encoding='utf-8'))}
    F = json.load(open(os.path.join(SITE, 'data', 'fighters.json'), encoding='utf-8'))
    allr, blk = collections.defaultdict(list), collections.defaultdict(list)
    for fn in sorted(os.listdir(os.path.join(SITE, 'pd'))):
        e = ev.get(fn[:-5])
        if not e:
            continue
        for p in json.load(open(os.path.join(SITE, 'pd', fn), encoding='utf-8')):
            if len(p) > 5 and p[5]:
                allr[p[5]].append((e[1], e[0], p[3] or ''))
                if is_black(p[0]) and not NOGI6.search(e[3] or ''):
                    blk[p[5]].append((e[1], e[0]))
    out = []
    for f, v in blk.items():
        if f not in F:  # ページを消した選手（data/nolink.tsv）
            continue
        d, k = min(v)
        team = next((t for _, _, t in sorted(allr[f], reverse=True) if t), '')
        out.append([f, F[f][0], team, ev[k][3], d, ev[k][2], len(v), (ev[k][5] or [''])[0]])
    out.sort(key=lambda r: (r[4], r[0]))
    with open(os.path.join(ROOT, 'data', 'bjj_blackbelts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(['fighter_id', 'name', 'team', 'first_black_event', 'first_black_date', 'first_black_promotion', 'black_podiums', 'source_url'])
        w.writerows(out)
    ja = sum(1 for r in out if re.search(r'[ぁ-んァ-ヶ一-龥]', r[1]))
    print(f'黒帯の入賞がある選手: {len(out):,}人（日本語の名前 {ja:,}人）')


if __name__ == '__main__':
    main()
