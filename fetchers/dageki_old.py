"""BOUTREVIEW の旧「DAGEKI」のキックの大会レポート（1998年5月〜1999年2月、https://www.boutreview.com/Dageki/report/B1998/…）を読んで
data/bro_*（古い BOUTREVIEW のキックの取り込みと同じ形）に足す（104回目。一度だけ動かす。毎週は動かさない）。

ページは probe-web で取る（一覧 https://www.boutreview.com/Dageki/report/back.html・back1999.html）。
使い方: python3 fetchers/dageki_old.py ページのフォルダ URL一覧.txt [--write]
  URL一覧の n 行目のページが フォルダ/n.html（probe-web の probe/out の形）。
読み方：
  ・見出し「[第N試合]…」「第N試合 …」のあとの「○名前 （所属）」「判定 [50-49/…]」「4R 2:46 KO」「×名前 （所属）」を1試合にする。
  ・勝ち負けは ○×△ の印だけから（印が片方だけ、または ×× のように食い違う試合は勝者を空にする）。
  ・判定の「2-0」などは採点の表（[50-49/50-49/50-50]）から数える。R は見出し・区切りの「５回戦」「３回戦」から（判定の試合だけ）。
  ・女子ボクシング（国際式）・エキシビジョンは入れない。
"""
import csv
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 住所のフォルダ名 → (data のフォルダ, 大会名の頭)
PROMO = {
    'ajkf': ('bro_ajkf', '全日本キックボクシング連盟'),
    'apkf': ('gbr_apkf', 'アジア太平洋キックボクシング連盟（APKF）'),
    'j-net': ('bro_jnetwork', 'J-NETWORK'),
    'jka5_5': ('bro_shinnihon', '日本キックボクシング協会'),   # 1998年の「日本キック協会」（のちの新日本キックボクシング協会。このサイトでは新日本キックにまとめている）
    'jka': ('bro_nkb', '日本キックボクシング連盟'),            # jka6_12・jka8_9 のページの見出しは「日本キック連盟」「日本キックボクシング連盟」
    'jkf': ('bro_nkb', '日本キックボクシング連盟'),
    'k-u': ('bro_kickunion', 'キック・ユニオン（K-U）'),
    'ma&ajkf': ('bro_majkf', 'MA日本キック・全日本キック合同興行'),
    'ma': ('bro_majkf', 'マーシャルアーツ日本キックボクシング連盟'),
    'njka': ('bro_shinnihon', '新日本キックボクシング協会'),
    'njkf': ('bro_njkf', 'ニュージャパンキックボクシング連盟'),
}

Z = str.maketrans('０１２３４５６７８９［］', '0123456789[]')


def nz(s):
    return unicodedata.normalize('NFKC', s).strip()


def text_lines(raw):
    for enc in ('cp932', 'utf-8'):
        try:
            t = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    t = re.sub(r'(?is)<br\s*/?>|</?(p|tr|td|div|table)[^>]*>', '\n', t)
    t = re.sub(r'<[^>]*>', ' ', t).replace('&nbsp;', ' ').replace('&amp;', '&')
    return [l.strip().replace('　', ' ').strip() for l in t.split('\n') if l.strip().replace('　', '')]


RES = re.compile(r'^(?:(\d)R\s*(\d{1,2}[:;]\d{2}|終了)\s*(.+)|(判定|引き分け|ドロー|無効試合|ノーコンテスト).*)$')
NAME = re.compile(r'^([○×△]?)\s*([^（()）]+?)\s*[（(]([^）)]*)[）)]')
ONE = re.compile(r'^([○×△]?)\s*([^\s○×△]+?)([○×△]?)\s+(\dR\s*\d{1,2}:\d{2}\s*\S+|判定\s*\[[^\]]*\]|判定)\s+([○×△]?)([^\s○×△]+?)([○×△]?)$')
HEAD = re.compile(r'第\s*(\d+)\s*試合')


def judge(scores, mark1):
    a = b = 0
    for s in scores:
        x, y = int(s[0]), int(s[1])
        if x > y:
            a += 1
        elif y > x:
            b += 1
    return a, b


def parse(raw):
    L0 = [nz(l).translate(Z) for l in text_lines(raw)]
    L = []
    for l in L0:   # 「×ルーク・ケントン」と「(オーストラリア)」が別の行のとき1行にする
        if L and re.fullmatch(r'[(（][^()（）]+[)）]', l) and re.match(r'^[○×△]', L[-1]) and '(' not in L[-1]:
            L[-1] += ' ' + l
        elif L and re.match(r'^[○×△]', L[-1]) and '(' not in L[-1] and (L[-1].endswith('・') or l.startswith('・')) and re.match(r'^[・ァ-ヶー]+', l):
            L[-1] += l   # 「×チェンライノーイ・」「ソーゲッタリンチャン (タイ)」のように名前が2行に分かれたとき
        else:
            L.append(l)
    venue = ''
    for l in L[:5]:
        w = l.split()[-1] if l.split() else ''
        if re.fullmatch(r'\S*(ホール|メッセ|センター|体育館|アリーナ|会館)', w) and not re.search(r'DAGEKI|試合', l):
            venue = w   # 「後楽園ホール」の行、または「8/9日本キックボクシング連盟 水戸市民体育館」
            break
    bouts = []
    cur = None
    rounds = ''
    skip = False
    for l in L:
        if re.fullmatch(r'\d(回戦|R)', l):
            rounds = l[0]
            skip = False
            continue
        if re.search(r'女子ボクシング|国際式', l) and not HEAD.search(l):
            skip = True
            continue
        h = HEAD.search(l)
        if h:
            cur = {'no': int(h.group(1)), 'title': l, 'f': [], 'res': None,
                   'skip': skip or bool(re.search(r'(?<!キック)ボクシング|エキシビ', l)),
                   'rounds': (re.search(r'(?<![ナ\d])([345])回戦', l).group(1) if re.search(r'(?<![ナ\d])([345])回戦', l) else rounds)}
            bouts.append(cur)
            continue
        if cur is not None and cur['res'] and len(cur['f']) == 1 and l.startswith('[') and not re.search(r'\d{1,2}-\d{1,2}', cur['res']):
            cur['res'] += ' ' + l   # 「判定」の次の行の採点
            continue
        if cur is not None and not cur['f']:
            o = ONE.match(l)   # 1行の形「○後藤龍治 3R 2:17 KO 井出本高司×」
            if o:
                cur['f'] = [(o.group(1) or o.group(3), o.group(2).strip(), ''), (o.group(5) or o.group(7), o.group(6).strip(), '')]
                cur['res'] = o.group(4).strip()
                fs = []
                for mk, nm, g in cur['f']:
                    q = re.match(r'^(.+?)\((.+)\)$', nm)
                    fs.append((mk, q.group(1), q.group(2)) if q else (mk, nm, g))
                cur['f'] = fs
                if any(len(nm) <= 2 and not g for mk, nm, g in fs):
                    cur['f'] = []   # 「岡本」のような名字だけの選手は入れない
                    cur['res'] = None
                    cur['skip'] = True
                continue
        if cur is None or len(cur['f']) >= 2:
            continue
        r = RES.match(l)
        if r and len(cur['f']) == 1 and cur['res'] is None:
            cur['res'] = l
            continue
        m = NAME.match(l) or re.match(r'^([○×△])\s*([^\s()（）]{2,20})()$', l)   # 所属の書かれていない「×外智博」
        if m and not re.search(r'チャンピオン|王者|ランキング|級\d*位|試合', m.group(2)):
            nm = m.group(2).strip()
            if len(nm) > 25:
                continue
            cur['f'].append((m.group(1), re.sub(r'\s+', '', nm) if re.search(r'[一-龥ぁ-ん]', nm) else nm.replace(' ', ''), m.group(3).strip()))
    out = []
    for b in bouts:
        if b['skip'] or len(b['f']) != 2 or not b['res']:
            continue
        (m1, n1, g1), (m2, n2, g2) = b['f']
        res = b['res']
        winner = ''
        if (m1, m2) in (('○', '×'), ('○', ''), ('', '×')):
            winner = '1'
        elif (m1, m2) in (('×', '○'), ('', '○'), ('×', '')):
            winner = '2'
        elif '△' in (m1, m2) and {m1, m2} <= {'△', ''}:
            winner = 'draw'
        r = RES.match(res)
        rnd = tm = ''
        if r.group(1):
            rnd, tm = r.group(1), r.group(2).replace(';', ':').replace('終了', '')
            meth = r.group(3).strip()
            meth = {'KO': 'KO', 'TKO': 'TKO'}.get(meth, meth)
        else:
            sc = re.findall(r'(\d{1,2})-(\d{1,2})', res[res.find('['):] if '[' in res else '')
            if sc:
                a, c = judge(sc, m1)
                ext = sum(int(x) for x in sc[0]) <= 20   # 1ラウンドの採点（延長）
                pre = '延長判定' if ext else '判定'
                if winner == '1':
                    meth = f'{pre}{a}-{c}' if a > c else pre   # 採点の表が勝者と合わないとき（書き間違い）は数を書かない
                elif winner == '2':
                    meth = f'{pre}{c}-{a}' if c > a else pre
                elif winner == 'draw':
                    meth = f'引き分け（判定{max(a, c)}-{min(a, c)}）'
                else:
                    meth = ''
            else:
                meth = '判定' if winner in ('1', '2') else ('引き分け' if winner == 'draw' else '')
            rnd = b['rounds'] if winner and not (sc and ext) else ''
        if winner == 'draw':
            winner = 'd'
        out.append({'match_no': b['no'], 'title': b['title'], 'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2,
                    'winner': winner, 'method': meth, 'round': rnd, 'time': tm})
    return venue, out


def parse_table(raw):
    """1999年3月からの表の形（第N試合／ルール／肩書き／○／判定3-0／×／肩書き／名前(所属)／[50-47]…／名前(所属)／戦績）。
    KO の時間は「2R1分53秒」の行、外国人の名前は所属なしの行のこともある。"""
    L = [nz(l).translate(Z) for l in text_lines(raw)]
    venue = ''
    for l in L[:5]:
        m = re.match(r'^\d{4}年\d+月\d+日\(.\)\s*(\S+?)(大会)?$', l)
        if m:
            venue = m.group(1)
    out, cur = [], None
    for l in L:
        h = re.match(r'^第\s*(\d+)\s*試合\s*(.*)$', l)
        if h:
            cur = {'no': int(h.group(1)), 'title': h.group(2), 'tl': 0, 'marks': [], 'res': '', 'tm': '', 'names': [], 'sc': []}
            out.append(cur)
            continue
        if cur is None:
            continue
        if cur['tl'] == 0 and re.search(r'回戦|契約|級', l) and not re.search(r'王者|位$|チャンピオン', l):
            cur['title'] = (cur['title'] + ' ' + l).strip()
            cur['tl'] = 1
            continue
        if l in ('○', '×', '△'):
            cur['marks'].append(l)
        elif not cur['res'] and re.fullmatch(r'(判定|延長判定)\s*\d-\d|KO|TKO|引き分け|ドロー|反則|失格', l):
            cur['res'] = l
        elif re.fullmatch(r'\[\d{1,2}-\d{1,2}\]', l):
            cur['sc'].append(l)
        elif re.fullmatch(r'(\d)R(\d+)分(\d+)秒', l):
            m = re.fullmatch(r'(\d)R(\d+)分(\d+)秒', l)
            cur['tm'] = '%sR %s:%02d' % (m.group(1), int(m.group(2)), int(m.group(3)))
        elif len(cur['names']) < 2 and cur['marks'] and not re.search(r'\d|王者|チャンピオン|位|級|戦|契約|勝|敗', l):
            m = NAME.match(l)
            if m:
                cur['names'].append((m.group(2).replace(' ', ''), m.group(3).strip()))
            elif len(l) <= 25:
                cur['names'].append((l.replace(' ', '') if re.search(r'[一-龥ぁ-ん]', l) else l, ''))
    res = []
    for b in out:
        if len(b['marks']) != 2 or len(b['names']) != 2 or not b['res'] or re.search(r'(?<!キック)ボクシング|エキシビ', b['title']):
            continue
        r = b['res']
        if b['tm'] and re.fullmatch(r'KO|TKO|反則|失格', r):
            r = b['tm'] + ' ' + r
        elif b['sc']:
            r = re.sub(r'\s*\d-\d$', '', r) + ' ' + ''.join(b['sc']).replace('][', '/')
        f = [b['marks'][i] + b['names'][i][0] + ((' (' + b['names'][i][1] + ')') if b['names'][i][1] else ' (-)') for i in (0, 1)]
        txt = '\n'.join(['第%d試合 %s' % (b['no'], b['title']), f[0], r, f[1]])
        _, bs = parse(txt.encode('cp932', 'replace'))
        for x in bs:
            for k in ('gym1', 'gym2'):
                if x[k] == '-':
                    x[k] = ''
        res += bs
    return venue, res


def main():
    folder, urls = sys.argv[1], [l.strip() for l in open(sys.argv[2])]
    write = '--write' in sys.argv
    add = {}
    for i, u in enumerate(urls, 1):
        p = os.path.join(folder, f'{i}.html')
        m = re.search(r'/B(\d{4})/([^/]+)/', u)
        if not m or not os.path.exists(p):
            continue
        y, key = m.group(1), m.group(2).replace('%26', '&')
        d = re.search(r'(\d+)_(\d+)$', key)
        if not d:
            print('日付なし', u)
            continue
        pk = key if key in PROMO else re.sub(r'\d+_\d+$', '', key)
        if pk not in PROMO:
            print('団体不明', u)
            continue
        date = f'{y}-{int(d.group(1)):02d}-{int(d.group(2)):02d}'
        venue, bs = parse(open(p, 'rb').read())
        if not bs:
            venue, bs = parse_table(open(p, 'rb').read())
        dirn, name = PROMO[pk]
        print(date, dirn, venue, len(bs), u)
        for b in bs:
            print('   ', b['match_no'], b['fighter1'], b['gym1'], 'vs', b['fighter2'], b['gym2'], b['winner'], b['method'], b['round'], b['time'], '|', b['title'][:30])
        add.setdefault(dirn, []).append((date, name, venue, u.replace('%26', '&'), bs))
    if not write:
        return
    for dirn, evs in add.items():
        d = os.path.join(ROOT, 'data', dirn)
        os.makedirs(d, exist_ok=True)
        ep, bp = os.path.join(d, 'events.tsv'), os.path.join(d, 'bouts.tsv')
        if not os.path.exists(ep):
            open(ep, 'w').write('sb_id\tdate\tname\tvenue\turl\n')
            open(bp, 'w').write('sb_id\tmatch_no\tlabel\ttitle\tfighter1\tgym1\tfighter2\tgym2\twinner\tmethod\tround\ttime\tvideo\n')
        have = {r['sb_id'] for r in csv.DictReader(open(ep, encoding='utf-8'), delimiter='\t')}
        with open(ep, 'a', encoding='utf-8') as fe, open(bp, 'a', encoding='utf-8') as fb:
            for date, name, venue, u, bs in evs:
                sid = 'dg' + date.replace('-', '')
                if sid in have or not bs:
                    continue
                fe.write('\t'.join([sid, date, name, venue, u]) + '\n')
                for b in bs:
                    fb.write('\t'.join([sid, str(b['match_no']), '', b['title'], b['fighter1'], b['gym1'], b['fighter2'], b['gym2'],
                                        b['winner'], b['method'], b['round'], b['time'], '']) + '\n')


if __name__ == '__main__':
    main()
