"""古い BOUTREVIEW の打撃系ニュース（https://www.boutreview.com/news/data/striking/index.html の一覧の「★大会結果★」の記事、2001年7〜12月）を読む（105回目。一度だけ）。
使い方：python3 fetchers/brstrike_kick.py 出力.json 記事のフォルダ（probe-web の probe/out と index.txt）。
105回目は JSON を data/bro_<団体>（sb_id は s＋日付＋団体）と data/core（APKF の e10391・e10392）に入れた。フレッシュマン・アマチュアの試合は入れない。
"""
import re, html, glob, unicodedata, os, sys, json
D = sys.argv[2]
idx = {l.split()[0]: l.split()[3] for l in open(D + '/index.txt')}
ORG = [(r'全日本キック', 'bro_ajkf'), (r'新日本キック', 'bro_shinnihon'), (r'ニュージャパン|NJKF', 'bro_njkf'),
       (r'KAKUMEI|マーシャルアーツ|MA日本|MAキック|MA\d|MA ', 'bro_majkf'), (r'J-NETWORK|J-NET', 'bro_jnetwork'), (r'アジア太平洋|APKF', 'apkf'),
       (r'キックユニオン|K-U', 'bro_kickunion'), (r'シュートボクシング', 'bro_sb'), (r'日本キック', 'bro_nkb')]
METH = r'(?:延長)?\s*(?:判定|KO|TKO|反則|失格|棄権|不戦勝|ドクターストップ|レフェリーストップ)'


def nf(s):
    return unicodedata.normalize('NFKC', s or '').strip()


def jn(n):
    n = nf(n)
    n = re.sub(r'(?<=[一-龥ぁ-んァ-ヶ々ー])\s+(?=[一-龥ぁ-ん々])|(?<=[一-龥々])\s+(?=[ァ-ヶ])', '', n)
    n = re.sub(r'(?<=[ァ-ヶー])\s+(?=[ァ-ヶ])', '・', n)
    return n


def nm_gym(s):
    s = nf(s)
    m = re.match(r'(.+?)\s*\((.*?)\)\s*$', s)
    return (jn(m.group(1)), m.group(2).strip()) if m else (jn(s), '')


def parse_res(res):
    res = res.strip()
    km = re.match(r'^(延長)?\s*(判定\s*\d-\d|判定|KO|TKO|反則|失格|棄権|不戦勝)\s*(?:(?:延長)?(\d+)R\s*(?:(\d+)分)?(\d+)秒)?\s*(?:[・、]?\s*\(?(.+?)\)?)?$', res)
    if not km:
        return res, '', ''
    meth = (km.group(1) or '') + km.group(2).replace(' ', '')
    rd = tm = ''
    if km.group(3):
        rd, tm = km.group(3), f'{int(km.group(4) or 0)}:{int(km.group(5)):02d}'
    if km.group(6):
        meth += f'（{km.group(6).strip("()")}）'
    return meth, rd, tm


out = {}
for f in sorted(glob.glob(D + '/*.html')):
    n = os.path.basename(f).split('.')[0]
    if n not in idx:
        continue
    url = idx[n]
    b = open(f, 'rb').read().decode('cp932', 'replace')
    t = re.sub(r'<script.*?</script>', '', b, flags=re.S | re.I)
    t = re.sub(r'<br ?/?>', '\n', t, flags=re.I)
    t = re.sub(r'</(p|tr|td|div|li|h\d)>', '\n', t, flags=re.I)
    t = re.sub(r'<[^>]+>', '', t)
    t = nf(html.unescape(t))
    lines = [l.strip() for l in t.split('\n') if l.strip()]
    title = lines[0] if lines else ''
    dm = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日\s*(?:\([^)]*\))?\s*(.*)', t)
    if not dm:
        print('no date', url, title)
        continue
    date = f'{int(dm.group(1))}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}'
    venue = dm.group(4).split('\n')[0].strip()
    hi = next((i for i, l in enumerate(lines) if re.search(r'\d{4}年\d{1,2}月\d{1,2}日', l)), 0)
    name = lines[hi - 1] if hi > 0 and not lines[hi - 1].startswith('=') else ''
    head = title + ' ' + name
    org = next((o for p, o in ORG if re.search(p, head)), None)
    if not org:
        print('no org', url, head)
        continue
    bouts = []
    btitle = ''
    no = ''
    for i, l in enumerate(lines):
        tm = re.match(r'^第\s*(\d+)\s*試合\s*(.*)', l)
        if tm:
            no, btitle = tm.group(1), tm.group(2)
            continue
        if re.match(r'^(メインイベント|セミファイナル|ダブルメイン|トリプルメイン|フレッシュマン)', l):
            no, btitle = '', l
            continue
        vm2 = re.match(r'^(.+?)\s*対\s*(.+?)$', l)
        if not vm2 or i + 1 >= len(lines):
            continue
        r = re.sub(r'\[[^\]]*\]', '', lines[i + 1]).strip()
        if not re.match(r'^(勝者|引き?分け|ドロー)', r):
            continue
        (f1, g1), (f2, g2) = nm_gym(vm2.group(1)), nm_gym(vm2.group(2))
        if not f1 or not f2 or len(f1) > 25 or len(f2) > 25:
            continue
        w = meth = rd = tmv = ''
        wm = re.match(r'^勝者\s*[:]?\s*(.+?)\s*\((.*)\)\s*$', r) or re.match(r'^勝者\s*[:]?\s*(.*?)\s*(' + METH + r'.*)$', r)
        if wm:
            wn = jn(wm.group(1))
            w = '1' if wn and wn == f1 else '2' if wn and wn == f2 else ''
            meth, rd, tmv = parse_res(wm.group(2))
        elif re.match(r'^(引き?分け|ドロー)', r):
            w = 'draw'
            mm = re.search(r'判定\s*\d-\d', r)
            meth = ('引き分け（' + mm.group(0).replace(' ', '') + '）') if mm else '引き分け'
        if not w:
            continue
        if re.search(r'フレッシュマン|アマ', btitle):
            continue
        bouts.append(dict(match_no=no, label='', title=btitle, fighter1=f1, gym1=g1, fighter2=f2, gym2=g2, winner=w, method=meth, round=rd, time=tmv, video=''))
    if bouts:
        out[f'{org}|{date}'] = (dict(sb_id=f's{date.replace("-", "")}{org.replace("bro_", "")}', date=date, name=name.strip('"') or title, venue=venue, url=url), bouts)
json.dump(out, open(sys.argv[1], 'w'), ensure_ascii=False, indent=0)
print(len(out), sum(len(v[1]) for v in out.values()))
