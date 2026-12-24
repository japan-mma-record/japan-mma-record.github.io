"""R・時間が空の MMA の試合に、ESPN の選手の戦績のページ（mma/fighter/history）の表の R・時間を入れる訂正の行を作る
（調べもの用の手動の道具。作業6 2026-12-24）。

読んだ表は data/team/work/espn_raw/*.txt に「## <ページの住所>」の行と、その下に
「日付<TAB>相手<TAB>W/L/D<TAB>決まり手<TAB>R<TAB>時間<TAB>大会」の行で置く（WebFetch で読んだそのまま）。
使い方（python3 build.py のあと）: python3 fetchers/espn_fill.py > /tmp/x.tsv  （標準エラーに数と食い違い）
決まり：このサイトの試合の2人のうち片方の名前（カタカナ・漢字の読みをローマ字にしたもの）がページの選手名に、
もう片方が表の相手の名前に十分似ていて（その日の表の行のうちで一番似ていて、2番目とはっきり差がある）、
日付が前後1日以内、勝ち負け（W/L/D）がこのサイトの勝者と合う行だけ使う。このサイトに R が入っていて違うときは入れない。
時間が「-」や空のものは入れない。判定・引き分けの「5:00」なども表のとおり入れる。
"""
import collections
import csv
import datetime
import difflib
import glob
import json
import re
import sys
import unicodedata

import pykakasi

KK = pykakasi.kakasi()
MON = {m: i + 1 for i, m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())}


def rom(s):
    s = unicodedata.normalize('NFKC', s or '')
    if re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', s):
        s = ''.join(x['hepburn'] for x in KK.convert(s))
    s = unicodedata.normalize('NFKD', s.lower())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    s = s.replace('ł', 'l')
    return re.sub(r'[^a-z]', '', s)


def sk(s):   # 子音と母音の違いをならす（ローマ字の書き方の差を小さくする）
    s = s.replace('w', 'v').replace('sz', 'sh').replace('cz', 'ch').replace('j', 'y').replace('ck', 'k').replace('c', 'k')
    s = re.sub(r'(.)\1+', r'\1', s)
    return s


def sim(a, b):
    a, b = sk(rom(a)), sk(rom(b))
    if not a or not b:
        return 0
    return difflib.SequenceMatcher(None, a, b).ratio()


def pdate(s):
    m = re.match(r'(\d{1,2}) (\w{3}), (\d{4})', s.strip())
    if m:
        return datetime.date(int(m[3]), MON[m[2]], int(m[1]))
    m = re.match(r'(\w{3}) (\d{1,2}), (\d{4})', s.strip())   # 「Oct 4, 2014」の形のページもある
    return datetime.date(int(m[3]), MON[m[1]], int(m[2])) if m and m[1] in MON else None


rows = []   # (page_url, page_name, date, opp, res, method, R, time, event)
for fn in sorted(glob.glob('data/team/work/espn_raw/*.txt')):
    url = name = None
    for line in open(fn, encoding='utf-8'):
        line = line.rstrip('\n')
        if line.startswith('## '):
            url = line[3:].strip().split(' ')[0]
            name = url.rstrip('/').split('/')[-1].replace('-', ' ')
            m = re.search(r' (\d{4}-\d{2}-\d{2})(?: |$)', line)
            evd = datetime.date.fromisoformat(m[1]) if m else None   # 大会のページ（ufcalendar.com など）は「## 住所 大会名 日付」
            evn = line[3:].strip().split(' ', 1)[1] if ' ' in line[3:].strip() else ''
            continue
        p = line.split('\t')
        if '/events/' in (url or '') and len(p) == 5 and evd:
            # 大会のページの「勝者 敗者 決まり手 R 時間」。勝者・敗者の両方の側の行にする（名前の無い行・引き分けは使わない）
            w_, l_, mth, R_, T_ = [x.strip() for x in p]
            if '?' in (w_, l_) or not w_ or not l_:
                continue
            R_ = R_.lstrip('R')
            rows.append((url, w_, evd, l_, 'W', mth, R_, T_, evn))
            rows.append((url, l_, evd, w_, 'L', mth, R_, T_, evn))
            continue
        if len(p) < 7 or not url:
            continue
        d = pdate(p[0])
        if d:
            rows.append((url, name, d, p[1], p[2].strip(), p[3], p[4].strip(), p[5].strip(), p[6]))
byname = collections.defaultdict(list)
for r in rows:
    byname[r[1]].append(r)

E = json.load(open('_site/data/events.json'))
B = json.load(open('_site/data/bouts.json'))
done = set()
for r in csv.DictReader(open('data/fixes.tsv', encoding='utf-8'), delimiter='\t'):
    done.add((r['event_id'], r['match_no'], r['field']))
cnt = collections.Counter()
out = []
for e in E:
    try:
        ed = datetime.date.fromisoformat(e[1])
    except ValueError:
        continue
    bl = B.get(e[0], [])
    pairs = collections.Counter(frozenset((b[2], b[4])) for b in bl)
    for b in bl:
        if b[11] != '' or b[5] not in (1, 2, 3):
            continue
        if b[7] and b[8]:
            continue
        if pairs[frozenset((b[2], b[4]))] > 1:
            continue
        found = []
        for me, op, side in ((b[2], b[4], 1), (b[4], b[2], 2)):
            for pn, rs in byname.items():
                smp = sim(me, pn)
                if smp < 0.6:   # 0.35 まで広げると別の試合に当たる（KSW 1 で確かめた）ので広げない
                    continue
                # 大会名の英字の語が1つは同じであること（日本の大会の別の人に当たるのを防ぐ。井上剛志 vs 久賀弘喜 が KSW 7 の行に当たりかけた）
                ew = set(re.findall(r'[a-z]{2,}|\d+', unicodedata.normalize('NFKC', e[3]).lower()))
                cand = [r for r in rs if abs((r[2] - ed).days) <= 1 and ew & set(re.findall(r'[a-z]{2,}|\d+', r[8].lower()))]
                if not cand:
                    continue
                sc = sorted(((sim(op, r[3]), r) for r in cand), key=lambda x: -x[0])
                if sc[0][0] < (0.4 if len(sc) == 1 else 0.5) or (len(sc) > 1 and sc[1][0] > sc[0][0] - 0.15):
                    cnt['あいまい'] += 1
                    print('あいまい', e[0], me, op, [(round(x, 2), y[3]) for x, y in sc[:3]], file=sys.stderr)
                    continue
                if smp < 0.6 and (smp + sc[0][0] < 1.1 or sc[0][0] < 0.55):
                    continue
                r = sc[0][1]
                want = {1: 'W' if side == 1 else 'L', 2: 'L' if side == 1 else 'W', 3: 'D'}[b[5]]
                if r[4] != want:
                    cnt['勝敗が違う'] += 1
                    print('勝敗が違う', e[0], e[1], b[2], b[4], b[5], r, file=sys.stderr)
                    continue
                found.append(r)
        if not found:
            continue
        rr = {(r[6], r[7]) for r in found}
        if len(rr) > 1:
            cnt['表どうしで違う'] += 1
            print('表どうしで違う', e[0], b[2], b[4], rr, file=sys.stderr)
            continue
        R, T = rr.pop()
        r = found[0]
        if not re.fullmatch(r'\d{1,2}', R):
            continue
        if b[7] and b[7] != R:
            cnt['R が違う'] += 1
            print('R が違う', e[0], e[1], b[2], b[4], b[7], R, r[0], file=sys.stderr)
            continue
        mn = 'name:%s %s' % (b[2], b[4]) if not b[0] else str(b[0])
        if pairs and sum(1 for x in bl if str(x[0]) == str(b[0])) > 1:
            mn = 'name:%s %s' % (b[2], b[4])
        src = ('%s（ESPN の選手の戦績の表 %s %s。作業6 2026-12-24）' if 'espn.' in r[0] else '%s（大会の結果のページ %s %s。作業6 2026-12-24）') % (r[0], r[2].isoformat(), r[8])
        if not b[7] and (e[0], mn, 'round') not in done:
            out.append((e[0], mn, 'round', R, src)); cnt['R'] += 1
        if not b[8] and re.fullmatch(r'\d{1,2}:\d{2}', T) and T != '0:00' and (e[0], mn, 'time') not in done:
            out.append((e[0], mn, 'time', T, src)); cnt['時間'] += 1
w = csv.writer(sys.stdout, delimiter='\t', lineterminator='\n')
for o in out:
    w.writerow(o)
print(dict(cnt), file=sys.stderr)
