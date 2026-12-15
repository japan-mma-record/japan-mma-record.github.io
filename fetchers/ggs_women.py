"""女子格闘技の記録サイト「Gloved Girl's Square」の年ごとの試合結果（1998〜2014年）から、抜けていた女子のキックの試合を読む（113回目。手で一度だけ動かした）。

元のページ: http://www.hx.sakura.ne.jp/~14143h/98_res.htm 〜 14_res.htm（probe-web の仕組みで取り、下の DIR に 1.html〜17.html で置いたもの）
形: 「日付　会場」「団体「大会名」」「階級：2分3R」「○　名前（所属）」「　　判定　3-0（…）」「×　名前（所属）」
書く先: data/ggs113_<団体>/（events.tsv・bouts.tsv、fetchers/k1group.py と同じ形）。build.py が同じ日の同じ団体の大会にまとめる。
入れるもの: 見出しの団体が下の ORG に当たり、その日（前後1日）のこのサイトの試合にどちらの選手も出ていない試合だけ。
入れないもの: 海外の大会・ボクシング・エキシビション・アマチュア・キッズ・90秒や1分の試合・2分2R（2001年以降）。

使い方: python3 build.py; python3 fetchers/ggs_women.py <ページの置き場所>
"""
import collections
import csv
import datetime as D
import difflib
import html
import json
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']
YEARS = [1998, 1999] + list(range(2000, 2015))
DR = re.compile(r'^(?:(\d{4})年)?\s*(\d{1,2})月\s*(\d{1,2})日[\s　]*(.*)$')
MARK = re.compile(r'^([○×△◎●▲])[\s　]*(.+)$')
RESULT = r'判定|KO|引き?分け|失格|反則|コンテスト|ドロー|一本|棄権|ストップ|無効'
OVER = r'米国|豪州|オーストラリア|^タイ|韓国|オランダ|イタリア|カナダ|中国|中華|フランス|ドイツ|イギリス|英国|香港|台湾|マカオ|トリニ|ラオス|アルゼンチン|ニュージーランド|メキシコ|スタジアム|北朝鮮|フィリピン'
NG = r'ボクシング|エキシ|エキジ|アマ|ジュニア|Jr|U-15|キッズ|おやじ|アラフォー|90秒|1分|30秒|3分1R|[ABCLＡＢＣ](?:クラス|リーグ)|セミプロ|総合|体重別'
ORG = [(r'仙台青葉', 'sendai_aoba'), (r'超合金', 'shoot_boxing'), (r'真樹ジムオキナワ', 'kakidamishi'), (r'Muay Yoko', 'muay_yoko'), (r'Girls SHOCK', 'girls_shock'), (r'TRIAL LEAGUE', 'trial'), (r'WOLF REVOLUTION', 'wolf_revolution'), (r'NO NAME HEROES', 'no_name_heroes'), (r'戦場', 'senjo'), (r'MUAYTHAI WINDY|Muay Thai WINDY', 'windy_super_fight'),
       (r'BONDS|シュートボクシング協会|Young Caesar', 'shoot_boxing'), (r'J-NETWORK', 'j_network'), (r'新日本キック', 'new_japan_kickboxing'), (r'NKB/APKF', 'apkf'), (r'NJKF|小国ジム', 'njkf'),
       (r'全日本キック', 'ajkf'), (r'ナゴヤファイトクラブ|MA(?:日本)?キックボクシング連盟', 'martial_arts_japan_kickboxing_federation'), (r"[Jj]d['’]", 'jd'), (r'^M-1|M-1 FAIRTEX', 'm1_muaythai'),
       (r'Kakidamishi|かきだみし', 'kakidamishi'), (r'尊攘', 'sonjo'), (r'BURAIKAN|武頼漢', 'buraikan'), (r'龍栄武舘', 'shouryuuden'), (r'SPEED 3rd|バーサス', 'versus_speed'),
       (r'KING OF STRIKERS', 'king_of_strikers'), (r'KING EXCEED', 'king_exceed'), (r'(?i)realdea[lk]|リアルディール', 'realdeal_fukuoka'), (r'NAGOYA ?KICK|ナゴヤキック', 'nagoya_kick'), (r'RICEGATE', 'ricegate'),
       (r'DEEP☆KICK', 'deep_kick'), (r'DEEP GLOVE|DEEP「|^DEEP|club ?DEEP', 'deep'), (r'JEWELS|ジュエルス', 'jewels'), (r'GLADIAT|グラディエーター', 'gladiator'), (r'国際チャクリキ|チャクリキ', 'chakuriki'), (r'REBELS', 'rebels'),
       (r'(?i)bigbang|ビッグバン', 'bigbang'), (r'ホーストカップ|HOOST', 'hoost_cup'), (r'BRAVE CORE', 'brave_core'), (r'BRAVE FIGHT', 'brave_fight'), (r'GROW UP BOUT', 'battle_code'), (r'アクセル', 'accel'),
       (r'Dramatic Night', 'dramatic_night'), (r'A-TOYS', 'atoys_challenge_fight'), (r'K-SPIRIT', 'k_spirit'), (r'KAKUMEI', 'kakumei'), (r'^RISE|R\.I\.S\.E', 'rise'), (r'四角い戦場', 'ukf_japan'), (r'藤原祭', 'fujiwara_matsuri'),
       (r'BORDER', 'japan_kickboxing_innovation'), (r'無名塾', 'mahoroba')]
NAMES = {'伊藤さや': '伊藤紗弥', '難波久美子': '難波久美', 'グレイシャアAki': 'グレイシャア亜紀', '柴田早千代': '柴田早千予'}   # 同じサイトの中で、同じ所属の同じ選手の書き方が分かれているもの
# 会場だけで団体の書かれていない大会（ページの上の目次に団体の名前があるもの）
NOHEAD = {'2006-03-12': ('kakidamishi', 'かきだみし'), '2006-07-02': ('kakidamishi', 'かきだみし'), '2006-10-22': ('kakidamishi', 'かきだみし'), '2010-07-31': ('jewels', 'ジュエルス'),
          '2011-08-10': ('wpmf_japan', 'WPMF世界女子ライト級王座決定戦（2011年8月10日 後楽園ホール）')}
COUNTRY = r'^(?:.*・)?(?:タイ|韓国|米国|アメリカ|イタリア|オランダ|カナダ|スウェーデン.*|ベルギー|ギリシャ|ニュージーランド|ロシア|ブラジル|香港|日本.*|韓国・.*|？|男子)$'


def lines(p):
    r = open(p, 'rb').read()
    try:
        t = r.decode('utf-8')
    except UnicodeDecodeError:
        t = r.decode('cp932', 'replace')
    t = re.sub(r'(?is)<(script|style).*?</\1>', '', t)
    t = re.sub(r'(?i)<(br|p|/p|div|/div|hr|li|tr|h\d|/h\d|dt|dd)[^>]*>', '\n', re.sub(r'[\r\n]+', '', t))
    L = [html.unescape(re.sub(r'<[^>]+>', '', x)).replace('\xa0', ' ').replace('\ufeff', '').strip(' \u3000\t') for x in t.split('\n')]
    return [unicodedata.normalize('NFKC', x) if re.match(r'^[０-９\d]', x) else x for x in L if x]


def parse(p, year):
    """1年分のページ → [{date, venue, head, bouts:[{title, f1, f2, m1, res}]}]"""
    L = lines(p)
    idx = [i for i, x in enumerate(L) if DR.match(x)]
    i = next((a for a, b in zip(idx, idx[1:]) if b - a > 1), 0)   # 目次（日付だけが続くところ）の後から
    out, ev, title = [], None, ''
    while i < len(L):
        x = L[i]
        m = DR.match(x)
        if m:
            ev = {'date': f'{year}-{int(m[2]):02d}-{int(m[3]):02d}', 'venue': m[4], 'head': '', 'bouts': []}
            out.append(ev)
            title = ''
        elif ev is not None:
            m = MARK.match(x)
            j = i + 1
            while m and j < len(L) and j < i + 4 and not MARK.match(L[j]):
                j += 1
            m2 = MARK.match(L[j]) if m and j < len(L) else None
            res = [unicodedata.normalize('NFKC', z) for z in L[i + 1:j]]
            if m2 and res and not any(DR.match(z) for z in res) and re.search(RESULT, res[0]):
                ev['bouts'].append({'title': title, 'f1': m[2], 'f2': m2[2], 'm1': m[1], 'm2': m2[1], 'res': res})
                i, title = j + 1, ''
                continue
            if not m:
                if not ev['bouts'] and not title and not re.search(r'\d分|\dR|級|[kK]g', x):
                    ev['head'] = (ev['head'] + ' ' + x).strip()
                elif not re.match(r'^[（(［]', x):
                    title = x
        i += 1
    return out


def split(s):
    """「名前（所属）」「Latin（カナ）（国）」「旧名　改め」を名前と所属に分ける"""
    m = re.match(r"^[A-Za-z .’'\"\-]+[（(]([ァ-ヶー・＝]+)[）)][（(]", s)   # 後ろにもう1つ（国）があるときだけ、1つ目はカナの読み
    g = re.findall(r'[（(]([^（()）]*)[）)]?', s)
    name = m[1] if m else re.sub(r'[（(［\[;].*$', '', s)
    name = unicodedata.normalize('NFKC', name).replace('’', "'") if re.fullmatch(r'[Ａ-Ｚａ-ｚ]+', name) else name.replace('－', 'ー')
    name = NAMES.get(name, name)
    name = re.sub(r'(?<=[^A-Za-z.])[\s　]+|[\s　]+(?=[^A-Za-z.])', '', name.strip())
    gym = g[-1].strip() if g else ''
    return name, '' if re.match(COUNTRY, gym) or gym == name or (m and gym == m[1]) else unicodedata.normalize('NFKC', re.sub(r'^.*/(?=DRAGON)|[;；].*$', '', gym))


nm = lambda s: re.sub(r"[\s・･\-ー－＝=.　’']", '', unicodedata.normalize('NFKC', s or '')).lower()


def result(res):
    r = res[0]
    ext = len(res) > 1 and re.search(r'判定', res[1]) or '延長' in r or re.search(r'4R\s*判定', ' '.join(res))
    s = ' '.join(res)
    js = re.findall(r'(?<![\d-])([0-5]-[0-5])(?![\d-])', re.sub(r'[（(][^()（）]*[）)]', '', s) if re.search(r'判定[^（(]*\d-\d', s) else s)
    ko = re.search(r'TKO|KO', r)
    if ko:
        m = re.search(r'(\d)R[\s:・]*(\d:\d\d)?', s)
        return ko[0], m[1] if m else '', (m[2] or '') if m else ''
    if '判定' in r or '判定' in s:
        return ('延長判定' if ext else '判定') + (js[-1] if js else ''), '', ''
    if re.search(r'引き?分け|ドロー', r):
        return ('判定' + js[0]) if js else '引き分け', '', ''
    return ('反則' if '反則' in r else '失格' if '失格' in r else '無効試合' if re.search('コンテスト|無効', r) else ''), '', ''


def main(src):
    ev = json.load(open(os.path.join(ROOT, '_site/data/events.json')))
    B = json.load(open(os.path.join(ROOT, '_site/data/bouts.json')))
    days = collections.defaultdict(set)
    for e in ev:
        for b in B.get(e[0], []):
            days[e[1]] |= {nm(b[2]), nm(b[4])} - {''}
    out, left = collections.defaultdict(lambda: ({}, [])), []
    for k, y in enumerate(YEARS, 1):
        url = f'http://www.hx.sakura.ne.jp/~14143h/{y % 100:02d}_res.htm'
        for e in parse(os.path.join(src, f'{k}.html'), y):
            if re.search(OVER, e['venue']) or re.search(r'JBC|アマチュア|日本女子ボクシング|女子ボクシング|キッズ|JAKF|KAMINARIMON|学生', e['head']):
                continue
            key = next((v for p, v in ORG if re.search(p, e['head'])), '')
            if not e['head'] and e['date'] in NOHEAD:
                key, e['head'] = NOHEAD[e['date']]
            try:
                d0 = D.date.fromisoformat(e['date'])
            except ValueError:
                continue
            pool = set().union(*(days[str(d0 + D.timedelta(i))] for i in (-1, 0, 1)))

            def has(n):
                n = nm(n)
                return any(x == n or (min(len(x), len(n)) >= 2 and (x in n or n in x)) or difflib.SequenceMatcher(None, x, n).ratio() >= .6 for x in pool)
            keep = []
            for b in e['bouts']:
                t = unicodedata.normalize('NFKC', b['title'])
                if re.search(NG, t.replace('キックボクシング', 'キック').replace('シュートボクシング', 'SB')) or (y > 2001 and re.search(r'2分2R|2分2\+', t) and '選手権' not in t) or re.search(r'エキ|不戦', b['res'][0]) or re.search(r'2分(?:4|6|8|10)R', t) and e['date'] == '2011-08-10':
                    continue
                (n1, g1), (n2, g2) = split(b['f1']), split(b['f2'])
                if not n1 or not n2 or '？' in n1 + n2 or has(n1) or has(n2):
                    continue
                me, r, tm = result(b['res'])
                w = {'○': '1', '◎': '1', '×': '2', '●': '2'}.get(b['m1'], 'nc' if me == '無効試合' else 'draw')
                if (b['m1'] in '○◎') == (b['m2'] in '○◎') and w in '12':
                    continue
                sc = re.search(r'([0-5])-([0-5])$', me)
                if w in '12' and sc and (sc[1] > sc[2]) != (w == '1') and not re.search(r'（|\(', ' '.join(b['res'])):
                    w = ''
                if w in '12' and sc and (sc[1] > sc[2]) != (w == '1'):   # 印と判定の数字が合わないもの。ジャッジの採点で確かめ、合わなければ勝者を空に
                    c = [(int(x), int(y)) for x, y in re.findall(r'(\d+)-(\d+)', re.findall(r'[（(]([^（()）]*)[）)]', b['res'][-1])[-1])] or [(0, 0)]
                    d = sum((x > y) - (x < y) for x, y in c)
                    w = w if d and (d > 0) == (w == '1') else ''
                if w == 'nc':
                    r = tm = ''
                keep.append(dict(label='', title=b['title'], fighter1=n1, gym1=g1, fighter2=n2, gym2=g2, winner=w, method=me, round=r, time=tm, video=''))
            if not keep:
                continue
            if not key:
                left.append((e['date'], e['head'], len(keep)))
                continue
            E, R = out[key]
            sid = e['date'].replace('-', '')
            while sid in E:
                sid += 'b'
            m = re.search(r'「(.+)」', e['head'])
            E[sid] = {'sb_id': sid, 'date': e['date'], 'name': re.sub(r'(?<=グランプ) (?=リ)', '', (m[1] if m else e['head'] if e['head'] not in ('かきだみし',) else f"かきだみし（{d0.year}年{d0.month}月{d0.day}日）").replace('　', ' ').replace('ＳＨＯＯＴ！！', 'SHOOT!! ').strip()), 'venue': e['venue'].replace('　', ' '), 'url': url}
            for n, b in enumerate(keep, 1):
                R.append(dict(b, sb_id=sid, match_no=str(n)))
            print('##', key, e['date'], E[sid]['name'], '|', e['venue'])
            for b in keep:
                print('   ', b['title'], '|', b['fighter1'], f"({b['gym1']})", b['winner'], b['fighter2'], f"({b['gym2']})", b['method'], b['round'], b['time'])
    for key, (E, R) in out.items():
        p = os.path.join(ROOT, 'data', 'ggs113_' + key)
        os.makedirs(p, exist_ok=True)
        for fn, flds, rows in (('events.tsv', ['sb_id', 'date', 'name', 'venue', 'url'], sorted(E.values(), key=lambda x: x['sb_id'])), ('bouts.tsv', F, R)):
            with open(os.path.join(p, fn), 'w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, flds, delimiter='\t', lineterminator='\n', extrasaction='ignore')
                w.writeheader()
                w.writerows(rows)
    print('団体が分からず入れなかった大会:', *left, sep='\n  ')
    print({k: len(v[1]) for k, v in out.items()}, sum(len(v[1]) for v in out.values()))


if __name__ == '__main__':
    main(sys.argv[1])
