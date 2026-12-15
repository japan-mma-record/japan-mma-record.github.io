"""BOUTREVIEW の結果・レポートのページのうち、どの取り込みにも当たらず抜けていたキックの大会・試合を読む（113回目。手で一度だけ動かした）。

調べ方・入れない見出し・書く先の形は fetchers/gbr_mixed.py・efight_mixed.py と同じ（data/brt113_<団体>/）。

使い方: python3 fetchers/efh_paged.py --index; python3 build.py; python3 fetchers/boutreview_mixed.py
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

PAGES = {}   # 住所の終わり: (団体のキー, 入れる見出し, 大会名の上書き)


def add(key, want, *ids):
    for i in ids:
        i, _, name = i.partition('|')
        PAGES[i] = (key, want, name)


add('girls_shock', '', '031111girlsshock3.html|Girls SHOCK 3（GIRLS STANDING FIGHT）', '040307girlsshock4.html|Girls SHOCK 4（GIRLS STANDING FIGHT）')
add('ikusa', '', '040710ikusa.html')
add('deep', 'キックルール', '021110club-deep.html', '041024clubdeep.html', '051030deep.html', '071209deep.html', '071222deep.html', '080217deep.html')
add('tribelate', 'キックルール', '050424tribelate.html')
add('powergate', 'キックルール', '080413powergate.html')
add('knockout', '', 'item_76925.html', 'item_119945.html', 'item_136259.html', 'item_66554.html')
add('nexus', 'NEXUS KICK', 'item_154758.html', 'item_101382.html')   # item_101382（Strike up vol.0）は BOUTREVIEW の wp-json の本文から
add('krossxover', 'KICK', 'item_26697.html', 'item_50615.html')
add('atoys_challenge_fight', 'キック', 'item_85002.html')
add('new_japan_kickboxing', '', '030126shin-nihon-kick.html', '030216shin-nihon-kick.html', '050619angels.html', '050904sn-kick.html', '1016989881.html')
add('ajkf', '', '040516aj-kick.html', '040923aj-kick.html', '060827aj-kick.html', '061112aj-kick.html', '1018671303.html')
add('fujiwara_matsuri', '', '071207aj-kick.html')
add('martial_arts_japan_kickboxing_federation', '', '030727ma.html', '030929ma.html', '040118ma.html', '040829ma.html', '060702ma-kick.html')
add('j_network', '', '031130jnetwork.html', '050821jnetwork.html', '070819jnetwork.html', '070909jnetwork.html')
add('nkb', '', '041211nkb.html', '061223nkb.html')
add('njkf', '', '1012060468.html', '1026739398.html', '041123njkf.html')
add('apkf', '', '1027263828.html')
add('realdeal_fukuoka', '', '040620realdeal.html', '050612realdeal.html', '051105realdeal.html', '060618realdeal.html', '061105realdeal.html')
add('kakutogi_no_saiten', '2分3R|ショーダウン', '050716shinsengumi.html')
add('trial', '', '070318trial-league.html')
add('tenkaichi_fight', '3分3R', '070520tenkaichi.html')
add('wolf_revolution', '', '031215wolf-revolution.html')


def post(idx, tail):
    for u, (c, k) in idx.items():
        if 'boutreview.com/3/wp-json' in u and 'categories=2' in u:
            t = subprocess.run(['git', 'show', f'{c}:probe/out/{k}.html'], capture_output=True, cwd=ROOT).stdout.decode('utf-8', 'replace')
            if tail in t:
                for x in json.loads(t):
                    if x.get('link', '').endswith(tail) and isinstance(x.get('content'), dict):
                        return x['content']['rendered']
    return ''


def main(only=()):
    idx = json.load(open(IDX))
    ev = json.load(open(os.path.join(ROOT, '_site/data/events.json')))
    B = json.load(open(os.path.join(ROOT, '_site/data/bouts.json')))
    days = collections.defaultdict(list)
    for e in ev:
        for b in B.get(e[0], []):
            days[e[1]] += [x for x in (nm(b[2]), nm(b[4])) if x]
    out = collections.defaultdict(lambda: ({}, []))
    for tail, (key, want, name) in PAGES.items():
        if only and key not in only:
            continue
        u = next((x for x in idx if 'boutreview.com' in x and x.endswith('/' + tail)), None)
        if not u:   # ページそのものは無く、wp-json の一覧の中にだけある記事
            t = post(idx, tail)
            if not t:
                print('!! ページが無い', tail)
                continue
            u = 'https://www.boutreview.com/3/reports/' + tail
        c, k = idx.get(u) or (None, None)
        raw = t.encode('utf-8') if not c else subprocess.run(['git', 'show', f'{c}:probe/out/{k}.html'], capture_output=True, cwd=ROOT).stdout
        for enc in ('utf-8', 'cp932', 'euc_jp', None):
            try:
                t = raw.decode(enc) if enc else raw.decode('cp932', 'replace')
                break
            except UnicodeDecodeError:
                pass
        L = [re.sub(r'^延長\s*\d?\s*R\s*(?=判定)', '延長', x) for x in BK.body_lines(t)]
        i = next(i for i, x in enumerate(L) if re.match(r'^\d{4}年\s*\d{1,2}月\s*\d{1,2}日', x))
        e, bs = BK.parse(L[i:])
        date = e['date']
        m = re.match(r'(\d\d)(\d\d)(\d\d)[a-z]', tail)
        if m and date[2:4] != m[1]:   # ページの年の書き間違い
            date = '20' + m[1] + date[4:]
        if not name:
            m = re.search(r'["“「『](.+?)["”」』]?$', L[i - 1])
            name = m[1] if m else L[i - 1]
        name = evname(name.replace('"', '').strip())
        d0 = D.date.fromisoformat(date)
        pool = [x for kk in (-1, 0, 1) for x in days.get(str(d0 + D.timedelta(kk)), [])]
        keep, seen = [], set()
        for b in bs:
            ti = b['title'] if len(b['title']) < 90 else ''
            b['title'] = ti = re.sub(r'^(?:▼|→|・第\d+試合).*?(?=$|\s|PRO|KICK)', '', ti).strip() if not ti.startswith('→') else ''
            if key == 'trial' and not ti:   # 年齢の書かれたおやじバトル
                continue
            pair = frozenset((b['fighter1'], b['fighter2'], ti))
            if pair in seen or (want and not re.search(want, ti)) or re.search(SKIP + '|特別試合|選考|3分1R|ジュニア|ボクシングマッチ', ti) or re.search(r'→|：|:', b['fighter1'] + b['fighter2']):
                continue
            if any(x == a or min(len(x), len(a)) >= 3 and (x.startswith(a) or a.startswith(x)) for a in (nm(b['fighter1']), nm(b['fighter2'])) if a for x in pool):
                continue
            if re.match(r'\d+R', b['method']):
                m, m2 = re.search(r'判定\s*(\d-\d)', b['method']), re.match(r'(\d+)R\s*(?:(\d+)分)?\s*(\d+)秒\s*(T?KO)', b['method'])
                if m2:   # 「1R2分04秒 TKO」「1R13秒 TKO」
                    b['method'], b['round'], b['time'] = m2[4], m2[1], f"{m2[2] or 0}:{int(m2[3]):02d}".replace('00:', '0:')
                else:
                    b['method'] = '判定' + m[1] if m else ''
                    b['round'] = b['time'] = ''
            if b['winner'] == 'nc' or b['method'].startswith('無効'):
                b['winner'], b['method'] = 'nc', '無効試合'
            seen.add(pair)
            keep.append(b)
        if not keep:
            print('--', tail, name, '入れる試合なし')
            continue
        sid = date.replace('-', '')
        nums = [b['match_no'] for b in keep]
        if not all(nums) or len(set(nums)) < len(nums):
            for n, b in enumerate(keep):
                b['match_no'] = str(len(keep) - n)
        EV, R = out[key]
        ven = re.sub(r'\s*観衆.*$', '', e['venue'].replace('：', '・')).strip()
        EV[sid] = {'sb_id': sid, 'date': date, 'name': name, 'venue': ven, 'url': u.replace('http://', 'https://')}
        R += [dict(b, sb_id=sid, gym1=gym(b['gym1']), gym2=gym(b['gym2'])) for b in keep]
        print('##', key, date, name, '|', ven, len(keep))
        for b in keep:
            print('   ', b['title'][:44], '|', b['fighter1'], f"({b['gym1']})", b['winner'], b['fighter2'], f"({b['gym2']})", b['method'], b['round'], b['time'])
    for key, (EV, R) in out.items():
        p = os.path.join(ROOT, 'data', 'brt113_' + key)
        os.makedirs(p, exist_ok=True)
        for fn, flds, rows in (('events.tsv', ['sb_id', 'date', 'name', 'venue', 'url'], sorted(EV.values(), key=lambda x: x['sb_id'])), ('bouts.tsv', F, R)):
            with open(os.path.join(p, fn), 'w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, flds, delimiter='\t', lineterminator='\n', extrasaction='ignore')
                w.writeheader()
                w.writerows(rows)
    print({k: (len(v[0]), len(v[1])) for k, v in out.items()}, sum(len(v[1]) for v in out.values()))


if __name__ == '__main__':
    main(sys.argv[1:])
