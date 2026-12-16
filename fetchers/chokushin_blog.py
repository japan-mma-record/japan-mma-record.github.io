"""直心会のブログ（日替日記 直心定食。http://blog.livedoor.jp/chokushin_hirano/）の試合結果の記事から、
公式サイト（fetchers/chokushinkai.py。2014年2月から）より前の大会を一度だけ取り込む（作業A 127回目）。

2009年10月〜2014年1月と、公式サイトに無い2014年8月24日・11月9日の、直心会アマチュアキック・KAKUMEIチャレンジ・KAKUMEI PURITY・BORDER（プロ）。
月別のページ（archives/YYYY-MM.html）を保存したフォルダを渡す。文字コードは EUC-JP（﨑・髙 は EUC-JP-MS）。
書く所は chokushinkai.py と同じ data/mh_chokushin_ama・data/mh_kakumei（もうある日の大会は書かない）。
使い方: python3 fetchers/chokushin_blog.py 保存したフォルダ（index.txt と 番号.html）
"""
import html as H
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chokushinkai as C   # noqa: E402

BLOG = 'http://blog.livedoor.jp/chokushin_hirano/archives/%s.html'
DATES = {'985724': '2009-10-25'}     # 題名に日付の無い記事（同じ月の「10.25 アマキック対戦カード」の大会）


def dec(p):
    return subprocess.run(['iconv', '-c', '-f', 'EUC-JP-MS', '-t', 'UTF-8', p], capture_output=True).stdout.decode('utf-8', 'replace')


def articles(d):
    out = {}
    for l in open(os.path.join(d, 'index.txt')):
        r = l.split()
        if len(r) < 4 or r[1] != '200' or 'chokushin_hirano' not in r[3]:
            continue
        ym = re.search(r'(20\d\d)-(\d\d)', r[3])
        t = re.sub(r'(?is)<(script|style).*?</\1>', '', dec(os.path.join(d, r[0] + '.html')))
        ps = [m.start() for m in re.finditer(r'<h[1-4][^>]*class="[^"]*title|<(?:div|span) class="[^"]*title', t)] + [len(t)]
        for a, b in zip(ps, ps[1:]):
            seg = t[a:b]
            m = re.match(r'.*?</(?:h\d|div|span)>', seg, re.S)
            if not m:
                continue
            ti = C.z(H.unescape(re.sub('<[^>]+>', '', m[0]))).strip()
            u = re.search(r'archives/(\d+)\.html', seg)
            if u and re.search('結果', ti) and re.search(r'アマ|チャレンジ|BORDER|PURITY|KAKUMEI', ti) and '月心会' not in ti:
                body = H.unescape(re.sub('<[^>]+>', '', re.sub(r'(?i)<br\s*/?>|</(p|div|li|tr|td)>', '\n', seg)))
                body = re.sub(r'\n\s*\n+', '\n', body)
                if u[1] not in out or len(body) > len(out[u[1]][2]):
                    out[u[1]] = (int(ym[1]), ti, body)
    return out


LINE = re.compile(r'^([◎○×△●]?)\s*([^【】]+?[\]）)])\s*【([^】]+)】\s*([^【】]+?[\]）)])\s*([◎○×△●]?)$')


def parse(year, title, body, uid):
    m = re.match(r'^\D{0,2}(\d{1,2})[./](\d{1,2})', title)
    date = DATES.get(uid) or ('%d-%02d-%02d' % (year, int(m[1]), int(m[2])) if m else None)
    if not date:
        return None
    ls = [C.norm(x.replace('−', '-')) for x in body.split('\n')]
    k1 = next((i for i, x in enumerate(ls) if re.match(r'^[■ ]*第\s*\d+\s*試合', C.z(x))), 14)
    head = C.z(' '.join(ls[:k1]))                        # 試合の行の「(TK68)」はジムの名前なので見ない
    venue = next((v for k, v in (('TK68', '大阪・ファイティングスポーツジムTK68'), ('TK 68', '大阪・ファイティングスポーツジムTK68'), ('瓜破会館', '大阪・瓜破会館'), ('平野区民ホール', '大阪・平野区民ホール'),
                                 ('プラザ平野', '大阪・コミュニティプラザ平野'), ('若獅子会館', '大阪・若獅子会館'), ('阿倍野区民センター', '大阪・阿倍野区民センター')) if k in head), '')
    t = C.z(title)
    pro = bool(re.search(r'BORDER|PURITY', t)) and 'チャレンジ' not in t
    if 'PURITY' in t:
        n = re.search(r'第?(\d)弾|王道(\d)', t)
        name = 'KAKUMEI PURITY～王道第%s弾～' % (n and (n[1] or n[2])) if n else 'KAKUMEI PURITY'
    elif 'チャレンジ' in t:
        name = 'BORDERチャレンジキックボクシング' if 'BORDER' in t else 'KAKUMEIチャレンジキックボクシング'
    elif 'BORDER' in t:
        name = 'BORDER-KICKBOXING'
    else:
        name = '直心会アマチュアキックボクシング交流大会'
    bouts, cur, n = [], None, 0
    bad = []
    for i, x in enumerate(ls):
        x = re.sub(r'[\[［]((?:\d\s*R)?\s*(?:判定|ﾄﾞﾛｰ|ドロー|\d\s*R|中止)[^\]］]*)[\]］]', r'【\1】', x)      # 2013年3月・8月は【】でなく［］
        vs = re.match(r'^([◎○×△])\s*(.+?[\]］])\s*VS\s*([◎○×△])\s*(.+?[\]］])$', x)      # 2012年5月27日は「○A[ジム] VS×B[ジム]」の次の行に結果
        if vs and i + 1 < len(ls):
            x = '%s%s【%s】%s%s' % (vs[1], vs[2], re.sub(r'[（(].*', '', ls[i + 1]), vs[4], vs[3])
        zx = C.z(x)
        h = re.match(r'^[■]?\s*第\s*(\d+)\s*試合\s*(.*)$', zx)
        if h:
            cur = (int(h[1]), re.sub(r'\s+', ' ', h[2]).strip())
            continue
        m = LINE.match(x)
        if not m or not cur:
            if cur and '【' in x and '中止' not in x:
                bad.append((cur[0], x))
            continue
        if '中止' in m[3]:
            continue
        p, q = (re.sub(r'[ ]*[（(]([^()（）ｦ-ﾟ]*)[）)]$', r'[\1]', y) if not re.search(r'[\[［]', y) else y for y in (m[2], m[4]))
        mk = [(k or '?').replace('●', '×') for k in (m[1], m[5])]
        if '?' in mk and mk != ['?', '?']:                      # 片方の印を書き忘れた
            mk = [k if k != '?' else {'○': '×', '◎': '×', '×': '○'}.get(mk[1 - i], '?') for i, k in enumerate(mk)]
        r3 = C.z(m[3])
        if not re.search(r'判定|KO|ドロー|反則|失格|NC|N\.C|ノーコン|棄権', r3) and re.match(r'^\d-\d$', r3):
            r3 = '判定' + r3
        c = {'no': str(cur[0]), 'head': cur[1], 'sec': '', 'lines': [mk[0], p, mk[1], q, '【' + r3 + '】']}
        b = C.bout(c)
        if not b:
            bad.append((cur[0], x))
            continue
        b['no'] = cur[0]
        bouts.append(b)
    for k in bad:
        print('   読めない', uid, k)
    return date, name, venue, pro, bouts


def main(d):
    new = {C.AMA: {}, C.PRO: {}}
    old = {k: C.load(k) for k in new}
    for uid, (y, ti, body) in sorted(articles(d).items(), key=lambda k: int(k[0])):
        r = parse(y, ti, body, uid)
        if not r or len(r[4]) < 3:
            print('入れない', uid, ti, r and len(r[4]))
            continue
        date, name, venue, pro, bouts = r
        k = C.PRO if pro else C.AMA
        sid = date.replace('-', '') + ('p' if pro else 'a')
        if sid in old[k][0] and 'chokushinkai.com' in old[k][0][sid]['url']:
            continue
        e = new[k].setdefault(sid, {'ev': {'sb_id': sid, 'date': date, 'name': name, 'venue': venue, 'url': ''}, 'bouts': [], 'urls': []})
        e['ev']['venue'] = e['ev']['venue'] or venue
        e['urls'].append(BLOG % uid)
        used = {b['match_no'] for b in e['bouts']}
        for b in bouts:
            no = b['no']
            while str(no) in used:
                no += 500
            used.add(str(no))
            rule = 'キック' if pro and not b['junior'] else 'アマチュア（立ち技）'
            e['bouts'].append(dict(zip(C.BT, [sid, str(no), b['label'], '', b['f1'][0], b['f1'][1], b['f2'][0], b['f2'][1], b['w'], b['m'], b['r'], b['t'], '', rule])))
        print(uid, date, name, venue, len(bouts), ti)
    C.save(new)


if __name__ == '__main__':
    main(sys.argv[1])
