"""JBJJF のトーナメント表（Google スプレッドシートの各マットのタブの CSV）から、区分ごとの試合時間を読み、data/jbjjf_div_times.tsv に書く（作業8 2026-12-26）。

表の区分の見出し行は [区分名, 体重, , 試合時間, , "N 人", ...]（例「アダルト茶帯フェザー級,-67.5kg,,8分,,5 人」）。
build.py は、この表の区分の試合の R を 1 に、ポイント・アドバンテージ・レフェリー判定の試合の時間を試合時間にする
（JBJJF の大会は IBJJF ルール＝1本の試合で延長なし）。同じ大会の同じ区分で時間が2つ以上あるときは書かない（推測しない）。

使い方: python3 fetchers/jbjjf_div_times.py <CSV を置いたフォルダ>...（そのあと python3 fetchers/jbjjf_div_times.py --pdf <表の PDF を置いたフォルダ>... で 2016〜2021年の PDF の表の分を足す）
  CSV は Actions の textdump.yml で
  https://docs.google.com/spreadsheets/d/e/<ID>/pub?gid=<GID>&single=true&output=csv を読んだもの（ファイル名は住所の記号を _ にしたもの）。
  どの大会の表かは data/core/events.tsv・data/auto/jbjjf/events.tsv の出典（pubhtml?gid=…）で決める。
"""
import collections, csv, io, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'jbjjf_div_times.tsv')


def fname(u):
    return re.sub(r'[^0-9A-Za-z]+', '_', u)


def header_times(text):
    """CSV の文字から (区分名, 分) の組を返す"""
    out = []
    for row in csv.reader(io.StringIO(text)):
        if len(row) > 3 and row[0].strip() and re.fullmatch(r'\s*(\d{1,2})\s*分\s*', row[3] or '') and re.search(r'帯|級|クラス', row[0]):
            out.append((re.sub(r'\s+', '', row[0]), int(re.search(r'\d+', row[3]).group(0))))
    return out


def main(dirs):
    files = {}
    for d in dirs:
        for f in os.listdir(d):
            files[f] = os.path.join(d, f)
    tabs = []
    for p in ('core', os.path.join('auto', 'jbjjf')):
        with open(os.path.join(ROOT, 'data', p, 'events.tsv'), encoding='utf-8') as fh:
            for r in csv.DictReader(fh, delimiter='\t'):
                if r.get('promotion') != 'jbjjf':
                    continue
                for u in (r.get('sources') or '').split():
                    m = re.match(r'https://docs\.google\.com/spreadsheets/d/([\w-]+)/htmlview\?gid=(\d+)', u)
                    if m:   # 公開の「ウェブに公開」でない表（…/htmlview?gid=…）は export?format=csv で読む
                        tabs.append((r['event_id'], f'https://docs.google.com/spreadsheets/d/{m[1]}/export?format=csv&gid={m[2]}'))
                    elif 'docs.google' in u and 'gid=' in u:
                        tabs.append((r['event_id'], u.replace('pubhtml?', 'pub?').split('&single')[0] + '&single=true&output=csv'))
    # 毎日の取り込み（data/auto/jbjjf）の大会は、所属の出典の欄にタブの住所（pubhtml?gid=…）がある
    with open(os.path.join(ROOT, 'data', 'auto', 'jbjjf', 'gyms.tsv'), encoding='utf-8') as fh:
        for r in csv.DictReader(fh, delimiter='\t'):
            u = r.get('source') or ''
            if 'docs.google' in u and 'gid=' in u:
                tabs.append((r['event_id'], u.replace('pubhtml?', 'pub?').split('&single')[0] + '&single=true&output=csv'))
    tabs += extra_tabs()
    tabs = list(dict.fromkeys(tabs))
    got = collections.defaultdict(set)
    src = {}
    nread = 0
    for eid, u in tabs:
        key = fname(u)
        f = next((files[k] for k in files if k.endswith('.txt') and key[-60:] in k), None)
        if not f:
            continue
        nread += 1
        with open(f, encoding='utf-8', errors='replace') as fh:
            text = fh.read()
        for div, m in header_times(text):
            got[(eid, div)].add(m)
            src.setdefault((eid, div), u.replace('&output=csv', '').replace('pub?', 'pubhtml?') if 'export?' not in u else re.sub(r'export\?format=csv&gid=', 'htmlview?gid=', u))
    rows = [(e, d, str(next(iter(ms))), src[(e, d)]) for (e, d), ms in sorted(got.items()) if len(ms) == 1]
    with open(OUT, 'w', encoding='utf-8', newline='') as fh:
        fh.write('event_id\tdivision\tminutes\tsource\n')
        for r in rows:
            fh.write('\t'.join(r) + '\n')
    print('表を読んだタブ', nread, '/', len(tabs), '区分', len(rows), '時間が2つ以上で外した区分', sum(1 for v in got.values() if len(v) > 1))


def extra_tabs():
    """大会の出典が表の住所だけ（…/pubhtml・…/htmlview で gid が無い）の大会の、各タブの CSV の住所（data/jbjjf_tabs_extra.tsv。
    表の「ウェブに公開」のページの gid=… から作った。作業8 2026-12-26）"""
    p = os.path.join(ROOT, 'data', 'jbjjf_tabs_extra.tsv')
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8') as fh:
        return [(r['event_id'], r['url']) for r in csv.DictReader(fh, delimiter='\t')]


def main_extra(dirs):
    """data/jbjjf_tabs_extra.tsv のタブだけを読み、まだ無い (大会, 区分) を data/jbjjf_div_times.tsv に足す"""
    files = {}
    for d in dirs:
        for f in os.listdir(d):
            files[f] = os.path.join(d, f)
    have = set()
    if os.path.exists(OUT):
        have = {(r['event_id'], r['division']) for r in csv.DictReader(open(OUT, encoding='utf-8'), delimiter='\t')}
    got = collections.defaultdict(set)
    src = {}
    nread = 0
    tabs = extra_tabs()
    for eid, u in tabs:
        key = fname(u)
        f = next((files[k] for k in files if k.endswith('.txt') and key[-60:] in k), None)
        if not f:
            continue
        nread += 1
        with open(f, encoding='utf-8', errors='replace') as fh:
            text = fh.read()
        for div, m in header_times(text):
            got[(eid, div)].add(m)
            src.setdefault((eid, div), u.replace('&output=csv', '').replace('pub?', 'pubhtml?') if 'export?' not in u else re.sub(r'export\?format=csv&gid=', 'htmlview?gid=', u))
    rows = [(e, d, str(next(iter(ms))), src[(e, d)]) for (e, d), ms in sorted(got.items()) if len(ms) == 1 and (e, d) not in have]
    with open(OUT, 'a', encoding='utf-8', newline='') as fh:
        for r in rows:
            fh.write('\t'.join(r) + '\n')
    print('表を読んだタブ', nread, '/', len(tabs), '足した区分', len(rows), '時間が2つ以上で外した区分', sum(1 for v in got.values() if len(v) > 1))


def pdf_times(text):
    """2016〜2021年の大会前のトーナメント表（PDF を pdftotext -layout にしたもの）の区分の見出し
    「ピーウィー1白/灰/黄帯ライトフェザー級   -21.0kg   3分   3人」から (区分名, 分) を返す"""
    out = []
    for ln in text.split('\n'):
        m = re.match(r'\s*(\S*(?:帯|クラス|級)\S*)\s+.*?(\d{1,2})分\s+\d+\s*人', ln)   # 「14 人」のように空白のある表もある（作業8 2026-12-26）
        if m and re.search(r'帯|級|クラス', m.group(1)):
            out.append((m.group(1), int(m.group(2))))
    return out


def main_pdf(dirs):
    """data/jbjjf_old_bracket の試合（大会の日付と区分）に、同じ日の表の PDF の区分の試合時間を付けて data/jbjjf_div_times.tsv に足す"""
    import subprocess
    OB = os.path.join(ROOT, 'data', 'jbjjf_old_bracket')
    rd = lambda f: list(csv.DictReader(open(os.path.join(OB, f), encoding='utf-8'), delimiter='\t'))
    pdate = {r['file']: r['date'] for r in rd('done.tsv')}
    bydate = collections.defaultdict(lambda: collections.defaultdict(set))
    srcs = {}
    for d in dirs:
        for f in os.listdir(d):
            if not f.endswith('.pdf'):
                continue
            key = next((k for k in pdate if fname('https://www.jbjjf.com/entrylist/' + k) + '.pdf' == f or f.endswith(fname(k) + '.pdf')), None)
            if not key:
                continue
            text = subprocess.run(['pdftotext', '-layout', os.path.join(d, f), '-'], capture_output=True, text=True).stdout
            for div, mn in pdf_times(text):
                # 2日にわたる大会の表は done.tsv の日付が「2018-06-30 2018-07-01」のように2つある（作業8 2026-12-26 に直した。前は合わなかった）
                for dt in pdate[key].split():
                    bydate[dt][re.sub(r'\s+', '', div)].add(mn)
                    srcs[(dt, re.sub(r'\s+', '', div))] = 'https://www.jbjjf.com/entrylist/' + key
    evd = {r['event_id']: r['date'] for r in rd('events.tsv')}
    have = set()
    if os.path.exists(OUT):
        have = {(r['event_id'], r['division']) for r in csv.DictReader(open(OUT, encoding='utf-8'), delimiter='\t')}
    add = {}
    bl = [(b['event_id'], b.get('weight') or '') for b in rd('bouts.tsv')]
    # 表の大会の試合のうち、ほかの出典（大会の記事など）から入った試合の区分も見る（ビルドのあとの _site/data/bouts.json があれば。作業8 2026-12-26）
    sb = os.path.join(ROOT, '_site', 'data', 'bouts.json')
    if os.path.exists(sb):
        import json
        with open(sb, encoding='utf-8') as fh:
            allb = json.load(fh)
        for eid in evd:
            bl += [(eid, re.sub(r'（[^）]*）$', '', (r[9] or '').split('・')[0])) for r in allb.get(eid, [])]
    for eid0, w0 in bl:
        b = {'event_id': eid0}
        dt, dv = evd.get(eid0), re.sub(r'\s+', '', w0)
        ms = bydate.get(dt, {}).get(dv)
        if ms and len(ms) == 1 and (b['event_id'], dv) not in have:
            add[(b['event_id'], dv)] = (str(next(iter(ms))), srcs[(dt, dv)])
    with open(OUT, 'a', encoding='utf-8', newline='') as fh:
        for (e, d), (m, u) in sorted(add.items()):
            fh.write('\t'.join((e, d, m, u)) + '\n')
    print('PDF の日', len(bydate), '足した区分', len(add))


if __name__ == '__main__':
    if sys.argv[1:2] == ['--pdf']:
        main_pdf(sys.argv[2:])
    elif sys.argv[1:2] == ['--extra']:
        main_extra(sys.argv[2:])
    else:
        main(sys.argv[1:])
