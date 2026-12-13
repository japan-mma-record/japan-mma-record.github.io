"""GBR（gbring.com）の速報の月別の目次（all_topics_YYYYMM.htm、2004〜2012年）にある試合結果のページのうち、
このサイトの出典（_site/data/events.json の出典と data/ の表に書かれた住所）に無いものを出す（103回目。調べもの用）。

先に python3 build.py と python3 fetchers/efh_paged.py --index（probe-web の履歴の表 /tmp/claude-0/w/idx.json）を作っておく。
目次のページは probe-web の履歴にあるもの（2004〜2012年の全部を前の回に取ってある）。

使い方: python3 fetchers/gbr_unseen.py > 出力.tsv
  列：日付（住所の MMDD から）, 住所, 題名, その日のこのサイトの団体（, 区切り）
  題名の頭の【】の団体名で見る。その日に同じ団体の大会があれば、たいてい別の出典で入っている（出典の住所が違うだけ）。
  103回目は、その日に大会の無いもののうちキックの大会（一撃 2004・SMOKER’S PARTY・SPEED など）と、
  同じ日の大会より試合の多いページ（R.I.S.E.53 の夜の本戦など）を手で入れた（fetchers/gbr_one.py）。
"""
import glob
import json
import re
import subprocess

idx = json.load(open('/tmp/claude-0/w/idx.json'))
ev = json.load(open('_site/data/events.json'))
have = set()
for e in ev:
    for u in e[5]:
        have.add(u.replace('http://', 'https://').rstrip('/'))
for f in glob.glob('data/**/*.tsv', recursive=True):
    try:
        t = open(f, encoding='utf-8').read()
    except Exception:
        continue
    for m in re.finditer(r'gbring\.com/sokuho/result/[^\s\t"]+', t):
        have.add('https://' + m.group(0).rstrip('/'))
dates = {}
for e in ev:
    dates.setdefault(e[1], []).append(e[2])
p = subprocess.Popen(['git', 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
for u, (c, n) in sorted(idx.items()):
    if not re.match(r'https://gbring\.com/sokuho/result/all_topics_(\d{6})\.htm$', u):
        continue
    p.stdin.write(f'{c}:probe/out/{n}.html\n'.encode())
    p.stdin.flush()
    h = p.stdout.readline().split()
    d = p.stdout.read(int(h[2]))
    p.stdout.read(1)
    t = d.decode('cp932', 'replace')
    for a in re.finditer(r'href="(result\d{4}_\d{2}/[^"]+)"[^>]*>(.*?)</a>', t, re.S):
        url = 'https://gbring.com/sokuho/result/' + a[1]
        if url in have:
            continue
        mm = re.search(r'result(\d{4})_(\d{2})/(\d{2})(\d{2})', a[1])
        dt = f'{mm[1]}-{mm[3]}-{mm[4]}' if mm else ''
        title = re.sub(r'<[^>]+>|\s+', ' ', a[2]).strip()
        print(dt, url, title[:70], ','.join(sorted(set(dates.get(dt, [])))), sep='\t')
