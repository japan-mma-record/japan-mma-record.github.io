# K-1 CLASSICS（k-1.info）の1993〜2008年の大会ページを全部保存する（69回目・2回目：年の一覧からのリンクをたどる）
mkdir -p probe/k1
python3 - <<'PY'
import re, time, urllib.request, urllib.parse, os
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
def get(u):
    for i in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60).read()
        except Exception as e:
            print('ERR', u, e); time.sleep(3)
    return b''
base = 'https://www.k-1.info/html/'
dirs = ['year%d' % y for y in range(1993, 2009) if y != 2006] + ['yea']
idx = open('probe/k1/urls.tsv', 'w')
for d in dirs:
    iu = base + d + '/index.html'
    t = open(f'probe/k1/{d}_index.html', 'rb').read() if os.path.exists(f'probe/k1/{d}_index.html') else get(iu)
    hs = []
    for h in re.findall(rb'href="([^"]*view_[^"]+\.html)"', t):
        u = urllib.parse.urljoin(iu, h.decode())
        if u not in hs: hs.append(u)
    for u in hs:
        p = 'probe/k1/' + re.sub(r'[^\w.]+', '_', u.split('/html/')[1])
        if not os.path.exists(p):
            open(p, 'wb').write(get(u)); time.sleep(0.4)
        idx.write(f'{d}\t{u}\t{p}\n')
    print(d, len(hs))
PY
ls probe/k1 | wc -l
