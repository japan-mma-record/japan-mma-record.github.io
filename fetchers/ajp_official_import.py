"""AJP 公式（ajptour.com）の結果をユーザーの Chrome で読んだもの（data/ajp/ajptour_results/）を data/podium.tsv に入れる（作業4 2026-12-18）

使い方: python3 fetchers/ajp_official_import.py        … 突き合わせの結果だけを出す
        python3 fetchers/ajp_official_import.py --save … data/podium.tsv を書き換える
- 入れるのは1〜3位だけ（Unknown User は入れない）。
- 前からある同じ大会の行は、区分（帯・年代・体重）・順位・名前の読みで公式の行と1対1で合わせ、
  合ったら公式の行に置き換える（前の漢字・カタカナの名前は name_ja に残す）。合わない行は残して出力に出す。
"""
import difflib
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ajp_wayback as W  # noqa: E402
import divja  # noqa: E402

ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'data', 'ajp', 'ajptour_results')
POD = W.POD
COLS = W.COLS

# ajptour_id → (団体, 大会の日付, 大会名, 会場)。前からある大会は、その名前・会場をそのまま使う
EVENTS = {
    '6': ('ajp_tokyo', '2017-05-20', '東京インターナショナルプロ 2017（UAEJJF 主催）', '墨田区総合体育館'),
    '7': ('jjfj', '2017-06-17', 'NAGOYA INTERNATIONAL PRO 2017 / WEST JAPAN', '愛知県武道館'),
    '249': ('ajp_tokyo', '2019-07-27', 'アブダビ・キング・オブ・マット ライト級（AJP 主催、賞金マッチ）', '大田区総合体育館'),
    '267': ('ajp_tokyo', '2019-12-22', 'アブダビ・インターナショナルプロ 名古屋2019（AJP 主催）', '愛知県武道館'),
    '573': ('ajp_tokyo', '2024-01-14', 'アブダビグランドスラム東京2024（AJP 主催）', '大田区総合体育館'),
    '575': ('ajp_tokyo', '2024-01-14', 'アブダビグランドスラム東京2024（AJP 主催）', '大田区総合体育館'),
    '847': ('ajp_tokyo', '2024-01-14', 'アブダビグランドスラム東京2024（AJP 主催）', '大田区総合体育館'),
    '854': ('ajp_tokyo', '2023-12-09', 'AJP TOUR TOKYO INTERNATIONAL 2023', '墨田区総合体育館（ひがしんアリーナ）'),
}

WCLS = {  # 階級の名前 → 体重（男子, 女子）
    'rooster': ('49', '49'), 'light feather': ('56', '55'), 'feather': ('62', '58'), 'light': ('69', '62'),
    'welter': ('77', '77'), 'middle': ('85', '70'), 'light heavy': ('94', '95'), 'heavy': ('110', '95'),
    'super heavy': ('120', '120'),
}
WJA = {'ルースター': 'rooster', 'ライトフェザー': 'light feather', 'フェザー': 'feather', 'ライト': 'light', 'ウェルター': 'welter',
       'ミドル': 'middle', 'ライトヘビー': 'light heavy', 'ヘビー': 'heavy', 'スーパーヘビー': 'super heavy'}


def prep(g):
    """公式の区分の略号を、ajp_wayback.div が読める形に"""
    g = re.sub(r'^\(?\s*', '', g).rstrip(')')
    g = re.sub(r'^B and Girls\b', 'Kids', g)
    g = re.sub(r'^(F|W)\b', 'Female', g)
    g = re.sub(r'^G\b', 'Girls', g)
    g = re.sub(r'^B\b', 'Boys', g)
    g = re.sub(r'^M\b', 'Male', g)
    g = re.sub(r"^Men's\b", 'Male', g)
    g = re.sub(r'-\s*(\d+)\s*$', r'-\1kg', g)
    return g


def kanon(d):
    """突き合わせ用：(女子, 年代, 帯の集合, 体重)。階級の名前だけの区分は体重に直す"""
    d = unicodedata.normalize('NFKC', divja.div_ja(d))
    fem = '女子' in d
    m = re.search(r'(\d+(?:\.\d+)?) ?kg', d)
    w = 'open' if re.search(r'オープン|無差別', d) else (m[1] if m else '')
    if not w:
        for ja in sorted(WJA, key=len, reverse=True):
            if ja in d:
                w = WCLS[WJA[ja]][1 if fem else 0]
                break
    a = re.search(r'マスター\d?|シニア\d?|ジュブナイル|キッズ|パラ', d)
    a = a[0].replace('シニア', 'マスター') if a else 'アダルト'
    return (fem, a, frozenset(x for x in ('白', '灰', '黄', '緑', '青', '紫', '茶', '黒') if x in d), w, 'ノーギ' in d)


def compat(e, o):
    if e[0] != o[0] or e[4] != o[4]:
        return False
    if e[1] != o[1] and not ('マスター' in (e[1], o[1]) and e[1][:4] == o[1][:4] == 'マスター'):
        return False
    if e[2] and o[2] and not (e[2] & o[2]):
        return False
    if e[3] and o[3] and e[3] != o[3]:
        return False
    return True


def namescore(row, en):
    if row['name_en'] and W.rn(row['name_en']).replace(' ', '') == W.rn(en).replace(' ', ''):
        return 1.0
    if row['name_en']:
        return difflib.SequenceMatcher(None, W.rn(row['name_en']), W.rn(en)).ratio()
    if row['name_ja']:
        return W.sim(row['name_ja'], en)
    return 0


# 読みが離れていて自動では合わないが、同じ人と確かめたもの：(日付, 前の名前, 前の順位) → (公式の名前, 公式の順位)
PAIRS = {
    ('2019-07-27', 'ガブリエル・ソウザ', '2'): ('Joao Gabriel Batista De Sousa', '2'),  # ZR チーム。同じ区分・順位
    ('2019-07-27', 'ジエゴ・パト', '3'): ('Diego Batista', '3'),  # シセロコスタ（Pslpb Cicero Costha）。同じ区分・順位
    ('2019-12-22', 'ヘナータ・ハルミ', '2'): ('Renata Harumi Yamada Silva', '2'),  # INFIGHT JAPAN
    ('2019-12-22', '堀江航', '2'): ('Wataru Horie', None),  # パラ柔術は公式では1位、マスター2茶帯85kg は2位
    ('2024-01-14', 'イ・ギョンサプ', '2'): ('Gyeongseop Lee', '2'),
    ('2024-01-14', 'ジムジェル・ラムラゼ', '1'): ('Dzhimsher Razmadze', '1'),
    ('2024-01-14', 'アンドレ・ルイス', '2'): ('Andre Luiz Cantanhede', '2'),
    ('2024-01-14', 'マヌエル・ヒバマール', '1'): ('Manuel Filho', '1'),  # ホドリゴピネイロBJJ
    ('2017-05-20', '小田和彦', '1'): ('KAZUHIKO ODA', '1'),  # 前の出典は「ライト級」、公式はマスター2茶帯77kg
    ('2024-01-14', '木村俊介', '3'): ('SHUNSUKE KIMURA', '3'),  # 前の出典は「ライトフェザー級」、公式はマスター3茶帯フェザー -62kg
    ('2024-01-14', 'Hazza Mohammed', '2'): ('Hazaea Farhan', '2'),  # 公式の名前に直す
    ('2019-07-27', 'アイザック・ドーダライン', '1'): ('Isaac Doederlein', '1'),
    ('2017-06-17', 'サンパイオ・ウエダ', '2'): ('LUIZ SAMPAIO', '2'),  # Impacto Japan。同じ区分・順位
    ('2023-12-09', '渡邉敬之', '1'): ('Takayuki Watanabe', None),  # 前の出典は帯・階級の記載なし。公式は黒帯オープンとマスター2黒帯85kg の優勝
    ('2017-06-17', 'アレッシャンドレ・オガワ', '2'): ('ALEXANDRE OGAWA', '2'),  # 前の出典は「シニア2」、公式はアダルト黒帯69kg
}
# 公式と食い違うので外す前の行：(日付, 前の名前, 区分)
DROP = {
    ('2023-12-09', '荒井勇二', '無差別級（帯の記載なし）'),
    ('2017-06-17', '杉江大輔', 'シニア2黒帯 69kg'),  # 公式の黒帯69kg の優勝は DAISUKE SHIRAKI（同じ CARPE DIEM HOPE）。漢字は分からないのでローマ字のまま  # 公式の黒帯オープンの優勝は Takayuki Watanabe（渡邉敬之）。荒井は 120kg の優勝だけ
}

# 前の記事のカタカナが、ほかの大会の同じ人の表記と違うもの。公式のローマ字だけにして、ほかの表記（en_links）でつなぐ
NOJA = {
    ('2019-12-22', 'ケウン・キム'),  # 2017年の記事は キム・クェンウ（Keunwoo Kim）
    ('2017-06-17', 'サンパイオ・ウエダ'),  # 公式は LUIZ SAMPAIO。JBJJF では サンパイオ・ルイス（Sampaio Luiz、IMPACTO JAPAN）
}


def main():
    save = '--save' in sys.argv
    lines = open(POD, encoding='utf-8').read().split('\n')
    head = lines[0]
    pod = [dict(zip(COLS, x.split('\t')), _raw=x) for x in lines[1:] if x]
    keep = []
    report = []
    # 大会ごとの公式の行
    off = {}
    for aid, ev in EVENTS.items():
        for r in W.read(os.path.join(SRC, aid + '.tsv')):
            if not r['place'].isdigit() or int(r['place']) > 3 or r['name'].strip() in ('', 'Unknown User'):
                continue
            g = prep(r['group'])
            d = W.div(g)
            m = re.search(r'(?i)open.*\b(light|heavy)', g)
            if d.startswith('パラ') and re.search(r'(?i)female', g):
                d = '女子' + d
            if aid == '249':
                d = 'アダルト黒帯ライト級'  # キング・オブ・マットは黒帯ライト級の1階級（前からの区分名）
            if 'オープンクラス' in d and m:
                d += ' ' + {'light': 'ライト', 'heavy': 'ヘビー'}[m[1].lower()]
            off.setdefault(ev[:2], []).append(dict(aid=aid, ev=ev, div=d, k=kanon(d), place=r['place'], en=re.sub(r'\s+', ' ', r['name']).strip(), club=r['club'].strip(), used=None))
    before = {}
    for row in pod:
        key = (row['promotion'], row['date'])
        if key not in off:
            keep.append(row)
            continue
        before[key] = before.get(key, 0) + 1
        k = kanon(row['division'])
        nm = row['name_ja'] or row['name_en']
        if (row['date'], nm, row['division']) in DROP:
            report.append(f"DROP\t{key[1]}\t{row['division']}\t{row['place']}\t{nm}")
            continue
        pr = PAIRS.get((row['date'], nm, row['place']))
        if pr:
            c = [o for o in off[key] if o['used'] is None and o['en'] == pr[0] and (pr[1] is None or o['place'] == pr[1])]
            if pr[1] is None:
                c = [o for o in c if compat(k, o['k']) and k[1] == o['k'][1]] or c
            if c:
                c[0]['used'] = row
                if row['name_en'] and not row['name_ja']:
                    row = dict(row, name_en='')
                    c[0]['used'] = row
                report.append(f"PAIR\t{key[1]}\t{row['division']}\t{row['place']}\t{nm}\t= {c[0]['div']}\t{c[0]['place']}\t{c[0]['en']}")
                continue
        best = None
        for o in off[key]:
            if o['used'] is not None or o['place'] != row['place'] or not compat(k, o['k']):
                continue
            s = namescore(row, o['en'])
            if best is None or s > best[0]:
                best = (s, o)
        if best and best[0] >= 0.65:
            best[1]['used'] = row
            report.append(f"AUTO\t{key[1]}\t{row['division']}\t{row['place']}\t{row['name_ja']}/{row['name_en']}\t= {best[1]['div']}\t{best[1]['en']}\t{best[0]:.2f}")
        else:
            keep.append(row)
            report.append(f"LEFT\t{key[1]}\t{row['division']}\t{row['place']}\t{row['name_ja']}/{row['name_en']}\t{row['team']}\t{(best[1]['en'] + ' ' + format(best[0], '.2f')) if best else ''}")
    after = {}
    for key, lst in off.items():
        for o in lst:
            p, date, name, venue = o['ev']
            old = o['used'] or {}
            if (date, old.get('name_ja', '')) in NOJA:
                old = {}
            keep.append(dict(promotion=p, date=date, event_name_ja=name, division=o['div'], place=o['place'], name_ja=old.get('name_ja', ''),
                             name_en=o['en'], team=o['club'], source_url=f"https://ajptour.com/en/event/{o['aid']}/results", venue=venue, entrants=''))
            after[key] = after.get(key, 0) + 1
    for line in report:
        print(line)
    for key in sorted(off):
        n = sum(1 for x in keep if (x['promotion'], x['date']) == key)
        print(f'COUNT\t{key}\t前 {before.get(key, 0)}\t後 {n}\t公式 {after[key]}')
    if save:
        with open(POD, 'w', encoding='utf-8', newline='') as f:
            f.write(head + '\n')
            for x in keep:
                f.write((x.get('_raw') or '\t'.join(x.get(c, '') or '' for c in COLS)) + '\n')


if __name__ == '__main__':
    main()
