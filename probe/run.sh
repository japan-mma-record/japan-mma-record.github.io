# BOUTREVIEW の1999〜2001年の総合のレポートの続きのページ（1.html〜）を保存する（69回目）
mkdir -p probe/brsub/out; : > probe/brsub/index.txt
python3 - <<'PY'
import re, time, urllib.request, urllib.parse
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=40); return r.status, r.read()
    except Exception as e:
        return getattr(e, 'code', 0), b''
n = 0
idx = open('probe/brsub/index.txt', 'w')
for base in open('probe/br_reports.txt').read().split():
    code, t = get(base); time.sleep(0.3)
    subs = sorted(set(re.findall(rb'(?i)href\s*=\s*["\']?(\d{1,2}\.html)', t)), key=lambda x: int(x.split(b'.')[0]))
    for s in subs:
        u = urllib.parse.urljoin(base, s.decode())
        code, b = get(u); time.sleep(0.3)
        n += 1
        open(f'probe/brsub/out/{n}.html', 'wb').write(b)
        idx.write(f'{n} {code} {len(b)} {u}\n')
print(n)
PY
