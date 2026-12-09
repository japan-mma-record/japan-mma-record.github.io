# K-1 CLASSICS（k-1.info）の 2006–2014 Archive・HERO'S アーカイブ・PRIDE アーカイブの一覧と大会ページを保存する（69回目・3回目）
mkdir -p probe/k1b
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
starts = ['https://www.k-1.info/html/fight_archive/index.html', 'https://www.k-1.info/html/heros_archive/index.html', 'https://www.k-1.info/pride/index.html', 'https://www.k-1.info/bouts/index.html', 'https://www.k-1.info/organizations/index.html']
seen = set(); queue = [(u, 0) for u in starts]
idx = open('probe/k1b/urls.tsv', 'w')
while queue and len(seen) < 700:
    u, dep = queue.pop(0)
    if u in seen: continue
    seen.add(u)
    t = get(u); time.sleep(0.3)
    p = 'probe/k1b/' + re.sub(r'[^\w.]+', '_', u.split('k-1.info/')[1])
    open(p, 'wb').write(t); idx.write(f'{dep}\t{u}\t{p}\n')
    if dep >= 2: continue
    base_dir = u.rsplit('/', 1)[0]
    for h in re.findall(rb'href="([^"#?]+\.html)"', t):
        v = urllib.parse.urljoin(u, h.decode())
        if 'k-1.info' not in v: continue
        if any(s in v for s in ('/fight_archive/', '/heros_archive/', '/pride/', '/bouts/', '/organizations/')) and v not in seen:
            queue.append((v, dep + 1))
print(len(seen))
PY
