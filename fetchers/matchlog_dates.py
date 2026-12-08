"""BJJ MATCH LOG で日付が空の大会（海外の IBJJF の大会・ASJJF の一部の大会）の日付を、公式サイトから補う。

公式ページが「ChampionshipResults/番号」の大会は、IBJJF の大会カレンダー（開始日）を使い、
カレンダーにない古い大会は、IBJJF の結果ページ（ibjjf.com/events/番号/results）の「結果の確定日」を使う。
→ data/matchlog/dates.tsv（tid, date, source）

GitHub Actions の30分の制限で毎回打ち切られて何も保存されなかった（2026年12月）ので、
・MLD_BUDGET_MIN 分（ふだん20分）で切り上げて、それまでに分かった分を保存する（次の回は続きから）。
・調べても日付が分からなかった大会は date を空、source を「none:調べた日」で書いておき、60日間は調べ直さない
  （build.py は date が空の行を使わない）。
"""
import datetime
import csv, json, os, re, time, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(HERE, 'data', 'matchlog')
H = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json', 'X-Requested-With': 'XMLHttpRequest'}
MON = {m: i for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], 1)}


def get(url, hdr=None):
    for i in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr or {'User-Agent': 'Mozilla/5.0'}), timeout=20) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(3)
    return ''


BUDGET = float(os.environ.get('MLD_BUDGET_MIN', '20')) * 60
T0 = time.time()
TODAY = datetime.date.today()


def tried_recently(r):
    """日付が分からなかった大会（source が none:YYYY-MM-DD）で、調べてから60日たっていないもの"""
    m = re.match(r'none:(\d{4}-\d{2}-\d{2})$', (r or {}).get('source') or '')
    return bool(m) and (TODAY - datetime.date.fromisoformat(m.group(1))).days < 60


def save(p, out):
    with open(p, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, ['tid', 'date', 'source'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        for k in sorted(out, key=int):
            w.writerow(out[k])


def main():
    rows = list(csv.DictReader(open(os.path.join(D, 'tournaments.tsv'), encoding='utf-8'), delimiter='\t'))
    old = {}
    p = os.path.join(D, 'dates.tsv')
    if os.path.exists(p):
        old = {r['tid']: r for r in csv.DictReader(open(p, encoding='utf-8'), delimiter='\t')}
    cal = {}
    try:
        for e in json.loads(get('https://ibjjf.com/api/v1/events/calendar.json', H)).get('infosite_events') or []:
            try:
                cal[str(e['id'])] = f"{int(e['year']):04d}-{MON[e['month']]:02d}-{int(e['startDay']):02d}"
            except Exception:
                pass
    except Exception as ex:
        print('カレンダーが読めなかった', ex)
    out = dict(old)
    n = 0
    for r in rows:
        if r.get('date') or (r['tid'] in out and (out[r['tid']].get('date') or tried_recently(out[r['tid']]))):
            continue
        if time.time() - T0 > BUDGET:
            print('時間切れ：続きは次の回')
            break
        n += 1
        if n % 50 == 0:
            save(p, out)
        a = re.search(r'asjjf\.org/main/eventResults/(\d+)', r.get('official_url') or '')
        if a:
            # ASJJF：大会の案内ページ（eventInfo）の「大会日：2019年9月29日」
            out[r['tid']] = {'tid': r['tid'], 'date': '', 'source': f'none:{TODAY.isoformat()}'}   # 分からなかったとき（下で分かれば書き換える）
            t = get(f'https://www.asjjf.org/main/eventInfo/{a.group(1)}')
            d = re.search(r'大会日\s*[：:]\s*(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日', t)
            if d:
                out[r['tid']] = {'tid': r['tid'], 'date': f'{int(d.group(1)):04d}-{int(d.group(2)):02d}-{int(d.group(3)):02d}', 'source': f'https://www.asjjf.org/main/eventInfo/{a.group(1)}'}
            time.sleep(1)
            continue
        m = re.search(r'ChampionshipResults/(\d+)', r.get('official_url') or '') or re.search(r'ibjjf\.com/events/(\d+)', r.get('official_url') or '')
        if not m:
            continue
        eid = m.group(1)
        if eid in cal:
            out[r['tid']] = {'tid': r['tid'], 'date': cal[eid], 'source': f'https://ibjjf.com/events/{eid}'}
            continue
        out[r['tid']] = {'tid': r['tid'], 'date': '', 'source': f'none:{TODAY.isoformat()}'}   # 分からなかったとき（下で分かれば書き換える）
        t = get(f'https://ibjjf.com/events/{eid}/results')
        d = re.search(r'([A-Z][a-z]{2})/(\d{1,2})/(\d{4})', t)
        if d and d.group(1) in MON:
            out[r['tid']] = {'tid': r['tid'], 'date': f'{int(d.group(3)):04d}-{MON[d.group(1)]:02d}-{int(d.group(2)):02d}', 'source': f'https://ibjjf.com/events/{eid}/results'}
        time.sleep(1)
    save(p, out)
    print('日付を補った大会', sum(1 for v in out.values() if v.get('date')), '・分からなかった大会', sum(1 for v in out.values() if not v.get('date')))


if __name__ == '__main__':
    main()
