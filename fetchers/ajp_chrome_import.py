"""data/ajp/wayback_chrome_*.tsv（公式の対戦表 B と結果 R。ブラウザで読んだもの）をサイトの表に入れる（作業8 2026-12-21）

使い方: python3 fetchers/ajp_chrome_import.py data/ajp/wayback_chrome_20261221.tsv [--save]
試合は data/bjj_reports/、入賞は data/podium.tsv。同じ大会・区分の同じ組の試合、同じ日・区分・順位・名前の入賞は重ねない。
大会の日付は EV に書いたもの（出典で確かめた大会だけ）。EV に無い大会は出して飛ばす。
"""
import csv
import os
import re
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ajp_bracket import ROUND, method, table  # noqa: E402
from ajp_wayback import COLS, POD, div, read  # noqa: E402
BR = {'109': ('j4492bafc', '2018-07-29'), '185': ('j46fdc959', '2019-01-19')}
UAE = 'アラブ首長国連邦・アブダビ'
EV = {  # 公式の番号 → (日付, 大会名, 会場)
    'ajptour.com/849': ('2023-11-25', 'AJP ツアー バレンシア・インターナショナル 2023', 'スペイン・バレンシア'),
    'ajptour.com/702': ('2023-04-22', 'AJP ツアー ドイツ・ナショナル 2023', 'ドイツ・マインタール'),
    'ajptour.com/733': ('2023-08-26', 'AJP ハンブルク柔術フェスティバル 2023', 'ドイツ・ハンブルク'),
    'ajptour.com/728': ('2023-05-20', 'AJP ツアー ローザンヌ・インターナショナル 2023', 'スイス・ローザンヌ'),
    'ajptour.com/991': ('2024-03-30', 'AJP ツアー ロンドン・インターナショナル 2024', 'イギリス・ロンドン'),
    'ajptour.com/1014': ('2024-03-24', 'AJP ツアー 中国ナショナル 2024', '中国・北京'),
    'ajptour.com/180': ('2019-02-17', '北アメリカ・コンチネンタルプロ 2019（UAEJJF 主催）', 'アメリカ・ニューヨーク'),
    'ajptour.com/253': ('2020-02-29', 'オセアニア・コンチネンタルプロ 2020（AJP 主催）', 'オーストラリア・シドニー'),
    'ajptour.com/66': ('2017-11-05', 'ロシア・ナショナルプロ 2017（UAEJJF 主催）', 'ロシア・モスクワ'),
    'ajptour.com/189': ('2019-06-16', 'アブダビグランドスラム・モスクワ 2019（AJP 主催）', 'ロシア・モスクワ'),
    'ajptour.com/182': ('2019-04-23', 'アブダビ・ワールドマスターズ柔術 2019', UAE + '（ムバダラ・アリーナ）'),
    'ajptour.com/183': ('2019', 'アブダビ・ワールドプロ柔術 2019', UAE),
    'uaejjf.smoothcomp.com/218': ('2018-03-11', 'アブダビグランドスラム・ロンドン 2018', 'イギリス・ロンドン（カッパー・ボックス・アリーナ）'),
    'events.uaejjf.org/322': ('2023-11-01', 'アブダビ・ワールド・パラ柔術 2023', UAE),
    'events.uaejjf.org/88': ('2018-04-21', 'アブダビ柔術フェスティバル 2018（アダルト・マスター・パラ柔術）', UAE),
}
DIV = {'ABSOLUT PARAJIU-JITSU 7': 'パラ柔術 7 アブソリュート', 'PARAJIU-JITSU 11': 'パラ柔術 11', 'PARAJIU-JITSU 8': 'パラ柔術 8',
       'ParaJiu-Jitsu Men / K4 Heavyweight': 'パラ柔術 クラスK4 ヘビー級'}
JA = {  # 同じ大会の別の年・同じ所属で、漢字がもう確かめてある人だけ
    ('hiroki sugimoto', 'axis'): '杉本寛樹', ('koji shigemizu', 'trust'): '重水浩次', ('wataru horie', 'carpe'): '堀江航'}


def cap(s):
    return s if re.search('[a-z]', s) and not s.islower() else ' '.join(w.capitalize() for w in s.split())


def main():
    save = '--save' in sys.argv
    src = [x for x in sys.argv[1:] if x != '--save'][0]
    rows = list(csv.DictReader(open(src, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE))
    pod = read(POD)
    bp, bf, B = table('bouts.tsv')
    gp, gf, G = table('gyms.tsv')
    mp, mf, M = table('mats.tsv')
    add = [[], [], []]
    names = {(r['date'], r['division'], r['name_en'].lower()): r['name_ja'] or r['name_en'] for r in pod if r['name_en']}
    have = {(r['event_id'], r['weight'], frozenset((r['fighter1'].lower(), r['fighter2'].lower()))) for r in B}
    no = {e: max([int(r['match_no']) for r in B if r['event_id'] == e] or [0]) for e, _ in BR.values()}
    bs = [r for r in rows if r['kind'] == 'B']
    for r in sorted(bs, key=lambda r: (r['wayback'].split('/event/')[1], int(re.findall(r'\d+', r['nr'])[-1]))):
        ev, bid = re.search(r'event/(\d+)/bracket/(\d+)', r['wayback']).groups()
        eid, date = BR[ev]
        dv = div(r['title_or_division'])
        me, tm = method({'score': {'score': r['score'], 'advantage': r['advantage']}, 'wonBy': r['won_by'], 'timePassed': r['time'] or ''})
        n1, n2 = (names.get((date, dv, x.lower()), cap(x)) for x in (r['name1'], r['name2']))
        k = (eid, dv, frozenset((n1.lower(), n2.lower())))
        if k in have and r['round'] != 'Bronze match':
            old = [b for b in B if (b['event_id'], b['weight']) == (eid, dv) and {b['fighter1'].lower(), b['fighter2'].lower()} == set(k[2])]
            print('ある', dv, n1, n2, r['round'], me, '| 前から', [(b['fighter1'], b['winner'], b['method']) for b in old])
            wn = (n1, n2)[int(r['winner']) - 1].lower()
            if any(b['fighter' + b['winner']].lower() == wn and me.startswith(b['method']) for b in old):
                continue
        no[eid] += 1
        add[0].append(dict(dict.fromkeys(bf, ''), event_id=eid, match_no=str(no[eid]), fighter1=n1, fighter2=n2, winner=r['winner'], method=me, time=tm, weight=dv, rule='柔術'))
        for n, c in ((n1, r['club1']), (n2, r['club2'])):
            if c:
                add[1].append(dict(event_id=eid, match_no=str(no[eid]), name=n, gym=c, source=f'https://ajptour.com/en/event/{ev}/bracket/{bid}'))
        early = sorted({x['round'] for x in bs if x['wayback'] == r['wayback'] and re.match(r'(?i)(\d+th|eighth)-finals', x['round'])}, key=lambda x: -int((re.findall(r'\d+', x) or ['8'])[0]))
        lb = ROUND.get(r['round'].lower()) or (f"{early.index(r['round']) + 1}回戦" if r['round'] in early else '')
        if lb:
            add[2].append(dict(date=date, fighter1=n1, fighter2=n2, division=dv, label=lb))
        print('足す', eid, no[eid], dv, lb, n1, 'vs', n2, r['winner'], me, tm)
    new = []
    for r in rows:
        if r['kind'] != 'R':
            continue
        host, ev = re.search(r'https?://([^/]+)/(?:[a-z]{2}/)?event/(\d+)', r['wayback']).groups()
        e = EV.get(f'{host}/{ev}')
        if not e:
            print('飛ばす（大会の日付が未確認か、前からある大会）', host, ev, r['nr'], r['name1'] or r['round'])
            continue
        raw, pl, nm, club = r['title_or_division'], r['round'], r['nr'], r['name1']
        new.append((e, raw, pl, nm, club, host, ev, r))
    return rows, pod, add, new, save, (bp, bf), (gp, gf), (mp, mf)


def main2():
    rows, pod, add, new, save, *files = main()
    out = []
    for e, raw, pl, nm, club, host, ev, r in new:
        # R の行は、題・区分・順位・名前・所属・国 の順
        dv0, place, name, team = raw_row(r)
        dv = DIV.get(dv0) or div(dv0.split(' #')[0])
        ja = next((v for (n, t), v in JA.items() if n == name.lower() and t in team.lower()), '')
        old = [p for p in pod if p['date'] == e[0] and p['promotion'] == 'ajp_world' and p['division'] == dv and p['place'] == place]
        if any(p['name_en'].lower() == name.lower() or (dv0, name) in SAME for p in old):
            print('入賞ある', e[1], dv, place, name)
            continue
        out.append(dict(zip(COLS, ['ajp_world', e[0], e[1], dv, place, ja, re.sub(r'\b[A-Z]{3,}$', lambda m: m[0].capitalize(), cap(name)), cap(team), f'https://{host}/en/event/{ev}/results', e[2], ''])))
        print('入賞', e[0], e[1], dv, place, ja, cap(name), cap(team), '★同じ順位' + str([p['name_ja'] or p['name_en'] for p in old]) if old else '')
    print('試合', len(add[0]), '入賞', len(out))
    if save:
        for (p, fl), rs in zip(files, add):
            with open(p, 'a', encoding='utf-8') as w:
                w.writelines('\t'.join(x[c] for c in fl) + '\n' for x in rs)
        with open(POD, 'a', encoding='utf-8') as w:
            w.writelines('\t'.join(x[c] for c in COLS) + '\n' for x in out)


SAME = {('Male Gi / Black / Adult / 56KG # MAIN BRACKET', 'Masaaki Todokoro'), ('Male Gi / Black / Master 1 / 69KG # MAIN BRACKET', 'Daisuke Nakamura')}


def raw_row(r):
    v = list(r.values())
    return v[3], v[4], v[5], v[6]


if __name__ == '__main__':
    main2()
