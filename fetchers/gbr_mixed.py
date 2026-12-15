"""GBR（gbring.com）の速報の結果ページのうち、総合格闘技が中心の大会（HEAT・GLADIATOR・DEEP・天下一 など）の中のキックの試合と、
どの取り込みにも当たらず抜けていたキックの大会（TOUITSU・Girls SHOCK・X-TRA など）を読む（113回目。手で一度だけ動かした）。

調べ方：probe-web の履歴にある結果ページ2,955件を全部読み、その日（前後1日）のこのサイトの試合に、どちらの選手も出ていない試合を出した。
書く先は data/gbr113_<団体>/（events.tsv・bouts.tsv、fetchers/k1group.py と同じ形）。build.py が同じ日の同じ団体の大会にまとめる。
入れるもの：見出しがキックのルール（PAGES の2つ目の値が空でなければ、見出しがその正規表現に合う試合だけ）で、このサイトに無い試合だけ。
入れないもの（SKIP）：空手・総合・ボクシング・ラウェイ・2分2R以下・キッズ・査定試合・おやじバトル・アマチュア。
ページの年の書き間違い（2008年7月の大会が「2007年」など）は、住所の年に合わせる。

使い方: python3 fetchers/efh_paged.py --index; python3 build.py; python3 fetchers/gbr_mixed.py
"""
import collections
import csv
import datetime as D
import json
import os
import re
import subprocess
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boutreview_kick as BK   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDX = '/tmp/claude-0/w/idx.json'
K = r'キック|K-1ルール|GRACHANキック|KPW|IT.S SHOWTIME|TOSHIN|^HEAT$|スタンディング|シュートボクシング|DEEP ?KICK|DEEP☆KICK|NEXT ?LEVEL|ネクストレベル'
SKIP = (r'空手|総合|MMA|U系|(?<!キック)ボクシングルール|ラウェイ|和術|CHAOS|ケイオス|漢塾|Oyazy|オヤジ|おやじ|KID|キッズ|査定|トライアウト|アマ|新空手|[ABＡＢ]クラス|Aリーグ|Bリーグ|セミプロ|'
        r'2分2R|2分1R|1分30秒|1分2R|3分1R|バチバチ|プロレス|芸能人|ハンデ|エキシ|中学|小学|新人王トーナメント.*アマ|ネタ|変則')
# 住所の終わり: (団体のキー, 入れる見出し, 大会名の上書き)
PAGES = {}


def add(key, want, *tails):
    for t in tails:
        t, _, nm = t.partition('|')
        PAGES[t] = (key, want, nm)


add('heat', K, *[f'result{x}_heat.htm' for x in (
    '2008_03/0330', '2008_07/0713', '2008_12/1214', '2009_03/0328', '2009_07/0718', '2009_09/0926', '2009_11/1101', '2010_03/0314', '2010_07/0718',
    '2010_09/0920', '2010_11/1106', '2011_03/0313', '2011_06/0605', '2011_09/0925', '2011_12/1217', '2012_03/0318', '2012_04/0408', '2012_06/0623')])
add('gladiator', K + '|73kg契約 3分3R', *[f'result{x}_gladiator.htm' for x in (
    '2008_08/0816', '2010_04/0425', '2010_07/0724', '2010_08/0821', '2010_10/1003', '2010_10/1009', '2010_10/1017', '2011_01/0130', '2011_02/0227', '2011_03/0306',
    '2011_04/0417', '2011_05/0521', '2011_05/0522', '2011_06/0605', '2011_08/0806', '2011_08/0814', '2011_09/0904', '2011_10/1030', '2011_12/1218',
    '2012_02/0205', '2012_04/0408', '2012_04/0422', '2012_07/0715', '2012_07/0722', '2012_08/0805')])
add('deep', K, 'result2005_04/0411_deep.htm', 'result2005_04/0417_deep.htm', 'result2007_05/0516_deep.htm', 'result2007_06/0610_deep.htm', 'result2007_06/0616_deep.htm',
    'result2007_07/0726_deep.htm', 'result2008_06/0601_deep.htm', 'result2008_07/0727_deep.htm', 'result2009_08/0830_deep.htm', 'result2009_12/1219_deep_02.htm',
    'result2010_01/0124_deep.htm', 'result2010_06/0606_deep.htm', 'result2011_09/0904_deep.htm', 'result2011_09/0918_deep.htm', 'result2012_07/0721_deep.htm')
add('cma', K, 'result2006_05/0524_cma.htm', 'result2007_07/0723_cma.htm')
add('gcm', K, 'result2004_10/1015_demolittion.htm')
add('grachan', K, 'result2009_07/0712_grachan.htm')
add('tribelate', K, 'result2007_03/0304_tribelate.htm')
add('jewels', K, 'result2010_07/0731_jewels_02.htm', 'result2011_07/0709_jewels_02.htm')
add('tenkaichi_fight', '3分[35]R', 'result2007_06/0617_tenka.htm', 'result2008_12/1221_tenka.htm', 'result2009_01/0118_tenka.htm', 'result2009_02/0215_tenka.htm')
add('ichigeki', '一撃キック', 'result2005_08/0820_ichigeki.htm|一撃（2005年8月20日）')
add('buraikan', 'キック|3分5R', 'result2007_01/0121_burai.htm')
add('touitsu', '', 'result2008_12/1223_touitsu.htm')
add('girls_shock', '', 'result2004_06/0627_girlsshock.htm')
add('team_dragon', '', 'result2007_12/1222_dragon.htm')
add('wolf_revolution', '', 'result2005_05/0525_wolf.htm')
add('x_tra', '', 'result2008_09/0915_x-tra.htm')
add('shakariki', '', 'result2008_09/0915_kick.htm')
add('wko_wild', '', 'result2010_01/0131_wild.htm')
add('no_name_heroes', '', 'result2010_10/1031_no_name_hero.htm')
add('breathless_muaythai', '', 'result2010_07/0718_dragon.htm')
add('yuuseikai', '', 'result2009_05/0505_yuuseikai.htm')
add('trial', 'トライアルリーグルール', 'result2008_12/1207_trial.htm')
add('realdeal_fukuoka', '3分3R|2分3R|CFC', *[f'result{x}_realdeal.htm' for x in (
    '2007_07/0731', '2008_04/0420', '2008_08/0810', '2008_10/1005', '2009_02/0208', '2009_04/0405', '2009_12/1212', '2011_02/0227', '2011_06/0626')])
add('njkf', '', 'result2009_01/0125_njkf.htm', 'result2004_04/0425_njkf.htm|X-DUEL III〜終わりなき決戦〜', 'result2004_05/0523_njkf.htm', 'result2005_03/0312_njkf.htm', 'result2007_03/0318_njkf.htm')
add('m1_muaythai', '', 'result2012_03/0325_m-1_part1.htm|M-1ムエタイチャレンジ Sutt Yod Muaythai vol.1 Part1', 'result2007_06/0603_m-1.htm', 'result2009_09/0913_m-1_02.htm', 'result2010_06/0606_m-1.htm', 'result2008_08/0810_m-1.htm')
add('martial_arts_japan_kickboxing_federation', '', *[f'result{x}_{y}.htm' for x, y in (
    ('2004_05/0509', 'makick'), ('2004_06/0606', 'ma'), ('2004_07/0726', 'ma'), ('2008_07/0720', 'makick'), ('2008_09/0921', 'makick'), ('2008_12/1221', 'makick'), ('2009_12/1204', 'makick'),
    ('2011_03/0326', 'makick'), ('2011_07/0717', 'makick'), ('2011_07/0718', 'makick'), ('2011_07/0724', 'makick'), ('2011_10/1009', 'makick'), ('2012_07/0701', 'makick'))])
add('j_network', '', *[f'result{x}.htm' for x in (
    '2004_05/0530_j-net', '2004_07/0726_j-net', '2004_11/1116_jnet', '2005_03/0302_j-net', '2006_03/0303_j-net', '2008_09/0907_j-net', '2009_04/0405_j-girls', '2009_04/0405_j-net', '2010_03/0321_j-net',
    '2011_10/1016_j-net', '2012_04/0401_j-girls', '2012_05/0513_j-net', '2012_07/0708_j-girls', '2012_08/0826_j-net', '2012_09/0916_j-girls')])
add('ajkf', '', 'result2005_10/1016_ajkick.htm', 'result2006_12/1208_ajkick.htm', 'result2008_08/0822_ajkick.htm', 'result2009_06/0621_ajkick.htm')
add('ikusa', '', 'result2004_07/0710_ikusa.htm|IKUSA YOUNGGUNNERS3〜RETURNS〜@ODAIBA', 'result2004_11/1128_ikusa.htm|FUTURE FIGHTER IKUSA6〜宙(SORA)〜GANGSTAR☆Z@Velfarre')
add('k1_max', 'K-1ルール', 'result2010_11/1108_k-1max_03.htm')
add('kakidamishi', '3分[35]R|2分3R', *[f'result{x}_kakidamishi.htm' for x in (
    '2006_12/1210', '2007_03/0321', '2007_04/0422', '2007_07/0708', '2007_10/1014', '2008_03/0309', '2008_07/0713', '2008_09/0923', '2009_04/0419', '2010_02/0214', '2010_04/0418', '2010_06/0620', '2011_03/0306')])
add('krush', 'K-1ルール', 'result2010_05/0527_krush.htm')
add('shoot_boxing', '3分3R', 'result2004_11/1105_sb.htm')
add('bigbang', '', 'result2012_06/0603_bigbang.htm')
F = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']


def gym(g):
    """所属の（ ）の中の、所属ではない部分（「/那覇市出身」「/24戦16勝」「/K-1」「/身長」、ふりがなだけのもの）を外す"""
    g = '/'.join(x for x in re.split(r'[/／]', g or '') if not re.search(r'出身|\d+戦|^\d*$|\dcm|^K-1( |$)|[都府県]$|^[ぁ-んー・]+$|^\d*\.?$|^大宮$|^名古屋$', x.strip()))
    return '' if re.fullmatch(r'[ぁ-ん]+', g) else g.strip()


def evname(n):
    return re.sub(r'^(.*)「([^」]*)$', r'\1「\2」', re.sub(r'[」』]+$', '', n) if not re.search(r'[「『].*[」』]$', n) else n).replace('かみだみし10', 'かきだみし10')


nm = lambda s: re.sub(r'[\s・･\-ー＝=.]', '', unicodedata.normalize('NFKC', s or '')).lower()


def main(only=()):
    idx = json.load(open(IDX))
    ev = json.load(open(os.path.join(ROOT, '_site/data/events.json')))
    B = json.load(open(os.path.join(ROOT, '_site/data/bouts.json')))
    days = collections.defaultdict(list)
    for e in ev:
        for b in B.get(e[0], []):
            days[e[1]].append((nm(b[2]), nm(b[4])))
    out = collections.defaultdict(lambda: ({}, []))
    for tail, (key, want, name) in PAGES.items():
        if only and key not in only:
            continue
        u = 'https://gbring.com/sokuho/result/' + tail
        if u not in idx:
            u = u.replace('https:', 'http:')
        if u not in idx:
            print('!! ページが無い', u)
            continue
        c, k = idx[u]
        t = subprocess.run(['git', 'show', f'{c}:probe/out/{k}.html'], capture_output=True, cwd=ROOT).stdout.decode('cp932', 'replace')
        L = [re.sub(r'^延長\s*\d?\s*R\s*(?=判定)', '延長', x) for x in BK.body_lines(t)]   # 「延長R 判定3-0」「延長1R 判定2-1」
        i = next(i for i, x in enumerate(L) if re.match(r'^\d{4}年\s*\d{1,2}月\s*\d{1,2}日', x))
        e, bs = BK.parse(L[i:])
        date = re.search(r'result(\d{4})', u)[1] + e['date'][4:]
        if not name:
            nmv = L[i - 1]
            if not re.match(r'^[「『]', nmv) and i > 1 and re.match(r'^[「『]', L[i - 2]):   # 大会名が2行に分かれているもの
                nmv = L[i - 2] + ' ' + nmv
            m = re.search(r'[「『](.+?)[」』]?$', nmv)
            name = m[1] if m else nmv
        if tail.endswith('1014_kakidamishi.htm'):
            date = '2007-10-14'   # 記事の「12月14日」は書き間違い（記事は10月14日）
        name = evname(name)
        d0 = D.date.fromisoformat(date)
        pool = [x for kk in (-1, 0, 1) for p in days.get(str(d0 + D.timedelta(kk)), []) for x in p if x]
        keep = []
        for b in bs:
            ti = b['title']
            if (want and not re.search(want, ti)) or re.search(SKIP, ti):
                continue
            kg = re.search(r'(?<!\d)(\d{2,3})(?:\.\d+)?kg', ti)
            if kg and int(kg[1]) < 45:
                continue
            if any(x == a or min(len(x), len(a)) >= 3 and (x.startswith(a) or a.startswith(x)) for a in (nm(b['fighter1']), nm(b['fighter2'])) if a for x in pool):
                continue
            if b['method'] == '延長' or b['method'].startswith(('一本勝ち', '2R', '3R')) or re.match(r'\d+R', b['method']):
                j = next((j for j, x in enumerate(L) if re.match(r'^[○〇△]', x) and b['fighter1'] in re.sub(r'\s', '', x)), None)
                s = ' '.join(L[j + 1:j + 2]) if j is not None else ''
                mm = re.search(r'判定\s*(\d-\d)', s)
                b['method'] = ('延長判定' if '延長' in s else '判定') + mm[1] if mm else ('レフェリーストップ' if 'レフェリーストップ' in s else 'TKO' if 'TKO' in s else '')
                if mm:
                    b['round'] = b['time'] = ''
            if b['winner'] == 'nc' or (b['method'] or '').startswith('無効'):
                b['winner'], b['method'] = 'nc', '無効試合'
            keep.append(b)
        if not keep:
            print('--', tail, '入れる試合なし')
            continue
        sid = date.replace('-', '')
        nums = [b['match_no'] for b in keep]
        if not all(nums) or len(set(nums)) < len(nums):
            for n, b in enumerate(keep):
                b['match_no'] = str(len(keep) - n)
        E, R = out[key]
        E[sid] = {'sb_id': sid, 'date': date, 'name': name, 'venue': e['venue'], 'url': u}
        for b in keep:
            R.append(dict(b, sb_id=sid, gym1=gym(b['gym1']), gym2=gym(b['gym2'])))
        print('##', key, date, name, '|', e['venue'], len(keep))
        for b in keep:
            print('   ', b['title'][:44], '|', b['fighter1'], f"({b['gym1']})", b['winner'], b['fighter2'], f"({b['gym2']})", b['method'], b['round'], b['time'])
    for key, (E, R) in out.items():
        p = os.path.join(ROOT, 'data', 'gbr113_' + key)
        os.makedirs(p, exist_ok=True)
        for fn, flds, rows in (('events.tsv', ['sb_id', 'date', 'name', 'venue', 'url'], sorted(E.values(), key=lambda x: x['sb_id'])), ('bouts.tsv', F, R)):
            with open(os.path.join(p, fn), 'w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, flds, delimiter='\t', lineterminator='\n', extrasaction='ignore')
                w.writeheader()
                w.writerows(rows)
    print({k: (len(v[0]), len(v[1])) for k, v in out.items()}, sum(len(v[1]) for v in out.values()))


if __name__ == '__main__':
    main(sys.argv[1:])   # 団体のキーを書けば、その団体だけ
