"""eFight（efight.jp）の試合結果の記事のうち、総合格闘技が中心の大会（HEAT・GLADIATOR・DEEP・ACCEL など）の中のキックの試合と、
どの取り込みにも当たらず抜けていたキックの大会・試合を読む（113回目。手で一度だけ動かした。GBR の分は fetchers/gbr_mixed.py）。

調べ方：probe-web の履歴にある試合結果の記事約8,500本を全部読み、その日（前後1日）のこのサイトの試合に、どちらの選手も出ていない試合を出し、
日本のキックの試合だけを PAGES に選んだ。入れない見出し・書く先の形は gbr_mixed.py と同じ（data/eft113_<団体>/）。

使い方: python3 fetchers/efh_paged.py --index; python3 build.py; python3 fetchers/efight_mixed.py
"""
import collections
import csv
import datetime as D
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boutreview_kick as BK   # noqa: E402
from gbr_mixed import F, IDX, K, ROOT, SKIP, evname, gym, nm   # noqa: E402

M = K + '|ムエタイ'
G = r'Gルール|3分3R|級|kg|タイトル'
PAGES = {}   # 記事の番号: (団体のキー, 入れる見出し, 大会名の上書き)


def add(key, want, *ids):
    for i in ids:
        i, _, name = i.partition('|')
        PAGES[i] = (key, want, name)


add('heat', K, '20121007_4720', '20121118_6970', '20130331_15866', '20130728_20449', '20130929_22471', '20131215_26207', '20140223_28595', '20140419_30407', '20140907_55194',
    '20141221_108361', '20150322_144018', '20170219_255769|HEAT 39', '20171223_275846', '20220507_1039931|HEAT 50', '20240501_1491770', '20250921_1648022')
PAGES['20170219_255769'] = ('heat', K + '|ISKA', 'HEAT 39')
add('gladiator', M, '20110522_23408', '20121118_7352', '20130224_12362', '20130526_17438', '20140727_42224', '20191222_385947')
add('deep', K + '|KICK', '20130428_16114', '20130518_17052', '20131014_22932', '20140301_28639', '20140525_31690', '20220927_1303332', '20250429_1605498')
add('tenkaichi_fight', K, '20121021_4702', '20131215_26311')
add('shuken', '', '20120520_10356', '20130217_11855', '20130526_17379', '20131014_22919', '20140518_31361', '20141012_70071', '20160211_233124', '20171022_270781')
add('its_showtime_japan', '', '20120729_10274|IT’S SHOWTIME JAPAN countdown-2')
add('wpmf_japan', '', '20130324_17147|M-FIGHT Suk WEERASAKRECK I Part.1', '20131117_24602|M-FIGHT SUK WEERASAKRECK IV', '20131117_24620|M-FIGHT SUK WEERASAKRECK IV', '20140330_29600|M-FIGHT SUK WEERASAKRECK V Part.2')
add('bom', '', '20130414_15400|BOM I〜The Battle of Muaythai〜Part.2')
add('accel', G, '20130429_16171', '20130916_22045', '20140503_30905', '20160501_237701', '20170430_259911', '20180801_300296', '20181120_312419',
    '20190104_317514', '20190315_325762', '20190512_333065', '20191228_392358', '20210106_503886', '20220411_983387')
add('brave_core', '', '20131222_26634', '20140511_31685')
add('demolition_xtreme_fighting_championship', '3分3R', '20130616_18897')
add('rebels', '', '20111023_14213', '20130721_20113', '20140725_40107', '20140928_62887', '20150125_123329', '20151018_220495')
add('m1_muaythai', '', '20101114_14953|M-1ムエタイチャレンジ NAI KANOMTOM vol.4', '20110410_23443|M-1ムエタイチャレンジ RAORAK MUAY vol.1')
add('new_japan_kickboxing', '', '20131013_22861', '20140824_48069')
add('njkf', '', '20160703_241038', '20180624_294893', '20210501_530994', '20211205_781189')
add('krush', '', '20121214_9084')
add('j_network', '', '20120819_10238', '20170505_259932', '20170528_261248', '20170625_262686', '20170924_268603')
add('fujiwara_matsuri', '', '20110828_14321')
add('striker_kansai', 'ストライカールール', '20111023_14221')
add('max_muaythai', '', '20131006_22662|MAX MUAYTHAI WORLD CHAMPION 2013 JAPAN')
add('kakidamishi', '3分[35]R|2分3R', '20110710_16544', '20111030_14236|琉球かきだみし『神通力』', '20111218_13831|琉球かきだみし ファン感謝祭!')
add('bout', '', '20160619_240260', '20230310_1356579')
add('tribelate', K, '20140802_43108')
add('grachan', 'KICK|キック', '20161010_248040', '20161120_250817', '20171217_275795')
add('k_spirit', '', '20161211_252044')
add('lequio_battle', M, '20170423_261778|LEQUIO BATTLE NAGO vol.1')
add('legend_takarazuka', K, '20150315_142113')
add('king_charity', M + '|KINGフェザー級', '20180429_287992|KING7〜孤児・遺児チャリティーイベント〜', '20180923_305632|KING8〜孤児・遺児チャリティーイベント〜')
add('road_to_legend', '', '20251020_1655923')
add('suk_muaythailand', '', '20210402_523935')
add('martial_arts_expo', 'キックボクシングルール', '20241019_1546480|JAPAN MARTIAL ARTS EXPO PROLOGUE')
add('krossxover', '', '20210310_517339', '20211005_651706', '20221018_1309784')
add('hoost_cup', '', '20121125_7579', '20260105_1677721')
SKIP2 = SKIP + r'|エンタメ|1R2分|拳闘|武道会|空手'


def main(drop):
    idx = json.load(open(IDX))
    ev = [e for e in json.load(open(os.path.join(ROOT, '_site/data/events.json'))) if e[0] not in drop]
    B = json.load(open(os.path.join(ROOT, '_site/data/bouts.json')))
    days = collections.defaultdict(list)
    for e in ev:
        for b in B.get(e[0], []):
            days[e[1]] += [x for x in (nm(b[2]), nm(b[4])) if x]
    pages = collections.defaultdict(dict)
    for u in idx:
        m = re.match(r'https?://efight\.jp/(?:news/)?result(?:_s)?-(\d+_\d+)(?:/(\d+))?/?$', u)
        if m and m[1] in PAGES:
            pages[m[1]].setdefault(int(m[2] or 1), u)
    out = collections.defaultdict(lambda: ({}, []))
    for aid, (key, want, name) in PAGES.items():
        L = []
        for p in sorted(pages[aid]):
            c, k = idx[pages[aid][p]]
            t = subprocess.run(['git', 'show', f'{c}:probe/out/{k}.html'], capture_output=True, cwd=ROOT).stdout.decode('utf-8', 'replace')
            L += [re.sub(r'^延長\s*\d?\s*R\s*(?=判定)', '延長', x) for x in BK.body_lines(t)]
        i = next((i for i, x in enumerate(L) if re.match(r'^\d{4}年\s*\d{1,2}月\s*\d{1,2}日', x)), None)
        if i is None:
            print('!! 日付が無い', aid)
            continue
        e, bs = BK.parse(L[i:])
        date = e['date']
        if not aid.startswith(date[:4]) and not (date[5:7] == '12' and aid[4:6] == '01'):   # 記事の年の書き間違い
            date = aid[:4] + date[4:]
        if not name:
            m = re.search(r'[「『](.+?)[」』]', L[i - 1])
            name = m[1] if m else L[i - 1].strip('「」『』')
        name = evname(name)
        d0 = D.date.fromisoformat(date)
        pool = [x for kk in (-1, 0, 1) for x in days.get(str(d0 + D.timedelta(kk)), [])]
        keep, seen = [], set()
        for b in bs:
            ti = b['title']
            pair = frozenset((b['fighter1'], b['fighter2'], ti))
            if pair in seen or (want and not re.search(want, ti)) or re.search(SKIP2, ti):
                continue
            kg = re.search(r'(?<!\d)(\d{2,3})(?:\.\d+)?\s*(?:kg|㎏)', ti, re.I)
            if (kg and int(kg[1]) < 45) or any(x == a or min(len(x), len(a)) >= 3 and (x.startswith(a) or a.startswith(x)) for a in (nm(b['fighter1']), nm(b['fighter2'])) if a for x in pool):
                continue
            if re.match(r'\d+R', b['method']):
                m = re.search(r'判定\s*(\d-\d)', b['method'])
                b['method'] = '判定' + m[1] if m else ''
                b['round'] = b['time'] = ''
            if b['winner'] == 'nc' or b['method'].startswith('無効'):
                b['winner'], b['method'] = 'nc', '無効試合'
            seen.add(pair)
            keep.append(b)
        if not keep:
            print('--', aid, name, '入れる試合なし')
            continue
        sid = date.replace('-', '')
        EV, R = out[key]
        old = [b for b in R if b['sb_id'] == sid]
        nums = [b['match_no'] for b in keep]
        if old or not all(nums) or len(set(nums)) < len(nums):
            for n, b in enumerate(keep):
                b['match_no'] = str(len(keep) - n + len(old))
        url = 'https://efight.jp/result-' + aid
        if sid in EV:
            EV[sid]['url'] += ' ' + url
        else:
            EV[sid] = {'sb_id': sid, 'date': date, 'name': name, 'venue': e['venue'], 'url': url}
        R += [dict(b, sb_id=sid, gym1=gym(b['gym1']), gym2=gym(b['gym2'])) for b in keep]
        print('##', key, date, name, '|', e['venue'], len(keep))
        for b in keep:
            print('   ', b['title'][:44], '|', b['fighter1'], f"({b['gym1']})", b['winner'], b['fighter2'], f"({b['gym2']})", b['method'], b['round'], b['time'])
    for key, (EV, R) in out.items():
        p = os.path.join(ROOT, 'data', 'eft113_' + key)
        os.makedirs(p, exist_ok=True)
        for fn, flds, rows in (('events.tsv', ['sb_id', 'date', 'name', 'venue', 'url'], sorted(EV.values(), key=lambda x: x['sb_id'])), ('bouts.tsv', F, R)):
            with open(os.path.join(p, fn), 'w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, flds, delimiter='\t', lineterminator='\n', extrasaction='ignore')
                w.writeheader()
                w.writerows(rows)
    print({k: (len(v[0]), len(v[1])) for k, v in out.items()}, sum(len(v[1]) for v in out.values()))


if __name__ == '__main__':
    main(set(sys.argv[1:]))
