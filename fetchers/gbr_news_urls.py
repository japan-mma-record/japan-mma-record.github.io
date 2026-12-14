"""GBR（gbring.com）の速報の「ニュース」（大会前の対戦カードの記事。「名前（所属）」が書かれている）の住所のうち、
所属の抜けた大会の0〜14日前の記事で、まだ probe の履歴に無いものを出す（作業B・2026-12-14 3回目。調べもの用）。

ニュースの月別の目次（https://gbring.com/sokuho/news/all_topics_YYYYMM.htm、2004〜2012年）は probe の履歴にある。
先に python3 build.py と、probe の全部の枝の履歴の表（/tmp/claude-0/w/idxall.json。下の --index で作る）を用意する。

使い方:
  python3 fetchers/gbr_news_urls.py --index          # probe-web・probe-web2・probe-web3・probe-web-b の履歴の表を作る
  python3 fetchers/gbr_news_urls.py [団体の字 ...] > urls.txt   # 例: deep zst heat（住所の MMDD_ の後ろの字。省くと全部）
取ったページは、記事の日付に10日を足した日付を --dates で渡して
  python3 fetchers/gym_paren.py --near 11 --dates 日付.tsv DIR
で読む（記事の日付の1日前〜21日後の大会。2人ともの「名前（所属）」がページにあり、その2人がその大会で戦っている試合だけ入る）。
3回目に zst・heat・jewels・gladiator（269件）と deep（381件）を読んだ。
"""
import json, re, subprocess, datetime, sys, os

IDX = '/tmp/claude-0/w/idxall.json'
if '--index' in sys.argv:
    os.makedirs('/tmp/claude-0/w', exist_ok=True)
    idx = {}
    for br in ['origin/probe-web', 'origin/probe-web2', 'origin/probe-web3', 'origin/probe-web-b']:
        r = subprocess.run(['git', 'log', '--format=%H %s', br], capture_output=True, text=True).stdout.split('\n')
        cs = [l.split(' ', 1)[0] for l in r if 'probe results' in l]
        p = subprocess.Popen(['git', 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        for c in reversed(cs):
            p.stdin.write(f'{c}:probe/index.txt\n'.encode()); p.stdin.flush()
            h = p.stdout.readline().split()
            if h[1] == b'missing':
                continue
            d = p.stdout.read(int(h[2])); p.stdout.read(1)
            for line in d.decode('utf-8', 'replace').splitlines():
                a = line.split(' ', 3)
                if len(a) == 4 and a[1] == '200' and int(a[2] or 0) > 500:
                    idx[a[3].strip()] = (c, a[0])
    json.dump(idx, open(IDX, 'w'))
    print(len(idx), file=sys.stderr)
    sys.exit(0)

want = [a for a in sys.argv[1:]]
idx = json.load(open(IDX))
E = json.load(open('_site/data/events.json')); B = json.load(open('_site/data/bouts.json'))
S = json.load(open('data/site.json')); bjj = set(S['bjj_promotions'])
need = set()
for e in E:
    if e[2] in bjj:
        continue
    m = sum((not b[16]) + (not b[17]) for b in B.get(e[0], []) if b[11] != '柔術')
    if m >= 2:
        need.add(datetime.date.fromisoformat(e[1]))
p = subprocess.Popen(['git', 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
out = set()
for u, (c, n) in idx.items():
    if not re.match(r'https://gbring\.com/sokuho/news/all_topics_\d{6}\.htm$', u):
        continue
    p.stdin.write(f'{c}:probe/out/{n}.html\n'.encode()); p.stdin.flush()
    h = p.stdout.readline().split(); d = p.stdout.read(int(h[2])); p.stdout.read(1)
    t = d.decode('cp932', 'replace')
    for a in re.finditer(r'href="((\d{4})_(\d{2})/(\d{2})(\d{2})_([a-z0-9-]+?)(?:[-_]?\d+)?\.htm)"[^>]*>(.*?)</a>', t, re.S):
        try:
            dt = datetime.date(int(a[2]), int(a[4]), int(a[5]))
        except ValueError:
            continue
        if want and a[6] not in want:
            continue
        if not any((dt + datetime.timedelta(k)) in need for k in range(0, 15)):
            continue
        title = re.sub(r'<[^>]+>|\s+', ' ', a[7])
        if not re.search(r'カード|決定|参戦|対戦|出場|追加|激突|vs|VS', title):
            continue
        url = 'https://gbring.com/sokuho/news/' + a[1]
        if url not in idx:
            out.add(url)
for u in sorted(out):
    print(u)
print(len(out), file=sys.stderr)
