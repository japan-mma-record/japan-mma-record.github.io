# K-1 CLASSICS（k-1.info）の1993〜2008年の大会ページを全部保存する（69回目）
mkdir -p probe/k1
python3 - <<'PY'
import re, time, urllib.request, os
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
for d in dirs:
    t = get(base + d + '/index.html')
    open(f'probe/k1/{d}_index.html', 'wb').write(t)
    for v in sorted(set(re.findall(rb'href="\./(view_\d+\.html)"', t))):
        v = v.decode()
        p = f'probe/k1/{d}_{v}'
        if not os.path.exists(p):
            open(p, 'wb').write(get(base + d + '/' + v)); time.sleep(0.5)
    print(d, 'ok')
PY
ls probe/k1 | wc -l
