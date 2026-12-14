"""古い BOUTREVIEW の「キックボクシング＆K-1ニュース」のバックナンバー（https://www.boutreview.com/news/kick/index.html の
9909a.html〜0106b.html、1999年8月〜2001年6月）の大会の結果のニュースを読む（105回目。一度だけ。古いページは変わらないので毎週は動かさない）。

形：「▼ 団体名 M/D 会場大会」の下に「第N試合 …」「A(所属) 対 B(所属)」「勝者:X KO 2R2分20秒」または「勝者 X（判定0-3）」の行。
勝者は名前が対戦の行のどちらかとちょうど同じときだけ（「勝者:判定2-0」のように名前が無い試合は入れない）。
使い方：probe-web で取ったページのフォルダ（index.txt つき）の場所を下の D に書き、python3 fetchers/brnews_kick.py 出力.json。
105回目は、その JSON のうち2000年4月27日・2001年2月18日の2つ（文章の中の1試合だけ）を外し、名前が文章になった2大会（1999年11月28日・2000年12月3日のラジャダムナン大会）の名前と会場を直して、
data/bro_<団体>/events.tsv・bouts.tsv（sb_id は n＋日付＋団体、url はニュースのページ＃日付-団体。同じページに2つの団体の大会があるので、団体まで付けないと build.py が出典の URL で1つの大会にまとめてしまう）に足した。build.py が同じ日・同じ団体の大会（Wikipedia だけの kw… など）にまとめる。
105回目の後半：「▼」の行が無く見出し「」に団体と日付があるもの・日付が「9.25」の形・APKF（data/core に手で入れた）も読むようにした。
"""
import re, html, glob, unicodedata, os, sys, json
D = '/tmp/claude-0/keep/brkick'
idx = {l.split()[0]: l.split()[3] for l in open(D + '/index.txt')}
ORG = [(r'全日本キック', 'bro_ajkf'), (r'新日本キック', 'bro_shinnihon'), (r'ニュージャパン|NJKF', 'bro_njkf'),
       (r'マーシャルアーツ|MA日本|MAキック', 'bro_majkf'), (r'J-NETWORK|J-NET', 'bro_jnetwork'), (r'アジア太平洋|APKF', 'apkf'),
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
    km = re.match(r'^(延長)?\s*(判定\s*\d-\d|判定|KO|TKO|反則|失格|棄権|不戦勝)\s*(?:(\d+)R\s*(\d+)分(\d+)秒)?\s*(?:[・、]?\s*\(?(.+?)\)?)?$', res)
    if not km:
        return res, '', ''
    meth = (km.group(1) or '') + km.group(2).replace(' ', '')
    rd = tm = ''
    if km.group(3):
        rd, tm = km.group(3), f'{int(km.group(4))}:{int(km.group(5)):02d}'
    if km.group(6):
        meth += f'（{km.group(6).strip("()")}）'
    return meth, rd, tm


out = {}
for f in sorted(glob.glob(D + '/*.html')):
    n = os.path.basename(f).split('.')[0]
    if n not in idx:
        continue
    url = idx[n]
    pm = re.search(r'/(\d\d)(\d\d)[a-z]?\.html', url)
    py = int(pm.group(1))
    py = 1900 + py if py > 50 else 2000 + py
    pmon = int(pm.group(2))
    b = open(f, 'rb').read().decode('cp932', 'replace')
    t = re.sub(r'<script.*?</script>', '', b, flags=re.S | re.I)
    t = re.sub(r'<br ?/?>', '\n', t, flags=re.I)
    t = re.sub(r'</(p|tr|td|div|li|h\d)>', '\n', t, flags=re.I)
    t = re.sub(r'<[^>]+>', '', t)
    t = nf(html.unescape(t))
    for blk in t.split('↑ Back to Headlines'):
        if '勝者' not in blk:
            continue
        lines = [l.strip() for l in blk.split('\n') if l.strip()]
        hi = next((i for i, l in enumerate(lines) if l.startswith('▼')), None)
        if hi is None:
            hi = next((i for i, l in enumerate(lines) if l.startswith('「')), None)
            if hi is None:
                continue
        hq = next((l for l in lines if l.startswith('「')), '')
        head = ' '.join(lines[hi:hi + 3]) + ' ' + hq
        org = next((o for p, o in ORG if re.search(p, ' '.join(lines[hi:hi + 3]))), None) or next((o for p, o in ORG if re.search(p, hq)), None)
        if not org:
            continue
        dm = re.search(r'(?:(\d{4})年)?(?<![\d.])(\d{1,2})\s*[/月.]\s*(\d{1,2})(?![\d.]*kg)', head)
        if not dm:
            continue
        mo, da = int(dm.group(2)), int(dm.group(3))
        yr = int(dm.group(1)) if dm.group(1) else (py if mo <= pmon else py - 1)
        date = f'{yr}-{mo:02d}-{da:02d}'
        name = re.sub(r'^▼\s*', '', lines[hi]).strip() or hq.strip('「」')
        vm = re.search(r'\d{1,2}\s*[/月]\s*\d{1,2}日?\s*(?:\([^)]*\))?\s*([^\s]+?)(?:大会|$)', ' '.join(lines[hi:hi + 2]))
        venue = vm.group(1).strip() if vm and not re.search(r'連盟|協会|試合', vm.group(1)) else ''
        bouts = []
        title = ''
        no = ''
        for i, l in enumerate(lines):
            tm = re.match(r'^第\s*(\d+)\s*試合\s*(.*)', l)
            if tm:
                no, title = tm.group(1), tm.group(2)
                continue
            if re.match(r'^(メインイベント|セミファイナル|ダブルメイン|トリプルメイン)', l):
                no, title = '', l
                continue
            vm2 = re.match(r'^(.+?)\s*対\s*(.+?)$', l)
            if not vm2 or i + 1 >= len(lines):
                continue
            r = re.sub(r'\[[^\]]*\]', '', lines[i + 1]).strip()
            if not re.match(r'^(勝者|引き?分け|ドロー)', r) and i + 2 < len(lines) and re.search(r'戦|歳|デビュー', lines[i + 1]):
                r = re.sub(r'\[[^\]]*\]', '', lines[i + 2]).strip()   # 間に戦績の行がある形（NJKF 横浜ヤングファイト）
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
            bouts.append(dict(match_no=no, label='', title=title, fighter1=f1, gym1=g1, fighter2=f2, gym2=g2, winner=w, method=meth, round=rd, time=tmv, video=''))
        if bouts:
            key = (org, date)
            if key in out and len(out[key][1]) >= len(bouts):
                continue
            out[key] = (dict(sb_id=f'n{date.replace("-", "")}{org[4:]}', date=date, name=name[:80], venue=venue, url=url + '#' + date.replace('-', '') + '-' + org.replace('bro_', '')), bouts)
json.dump({f'{k[0]}|{k[1]}': v for k, v in out.items()}, open(sys.argv[1], 'w'), ensure_ascii=False, indent=0)
print(len(out), sum(len(v[1]) for v in out.values()))
