"""data/auto/bouts.tsv（公式サイトからの毎日の取り込み）の R・時間の空きを、取り込み直さずに埋め直す（作業5 2026-12-23）。
data/auto は一度取り込んだ大会を読み直さないので、取り込みの読み方を直したあと、前に入った行にも同じ直しを当てる。
 - 決まり手の欄に「2R 4分42秒 リアネイキッドチョーク」「1R 57秒 TKO」のように R・時間が残っている行 → R・時間・決まり手に分ける
 - パンクラスの「TO/アームバー」「判定/3-0」→「一本（アームバー）」「判定3-0」（pancrase.tidy_method）
 - DEEP の技の名前だけの決まり手「リアネイキッドチョーク」→「一本（RNC）」（common.sub_head）
 - 判定で R・時間が空の行 → common.dec_fill（ルールの欄の「5分2R」などから本戦の最終ラウンドと終了時間）
 - 大会の日から30日以内で、決まり手か R が空の試合がある大会は、公式の結果ページを読み直し、同じ2人の試合の空の欄だけを埋める
   （大会の当日に取り込むと、最後の方の試合の結果がまだ載っていないことがある。PANCRASE 369 の第1・2試合）
使い方: python3 fetchers/auto_refill.py   （何行埋めたかを出す。何度動かしても同じ）。読み直しをしないときは norefetch を付ける
"""
import os, re, csv, datetime, importlib
from common import dec_fill, AUTO, B_COLS, text_lines, sub_head

SPLIT = re.compile(r'^(\d+)R\s*(?:(\d+)分\s*)?(\d+)秒\s*(.*)$')


def refill(b):
    b = dict(b)
    if (b.get('event_id') or '').startswith('a-pancrase-'):   # 「TO/アームバー」→「一本（アームバー）」（取り込みの直しを前に入った行にも）
        import pancrase
        b['method'] = pancrase.tidy_method(b.get('method'))
    if (b.get('event_id') or '').startswith('a-deep-'):   # 「リアネイキッドチョーク」→「一本（RNC）」
        b['method'] = sub_head(b.get('method'))
    if not b.get('round') and not b.get('time'):
        m = SPLIT.match(b.get('method') or '')
        if m:
            b['round'], b['time'], b['method'] = m.group(1), f'{int(m.group(2) or 0)}:{int(m.group(3)):02d}', m.group(4).strip()
    return dec_fill(b)


# 団体 → (取り込みのモジュール, parse が文字の行を受け取るか)
MODS = {'pancrase': ('pancrase', True), 'deep': ('deep', True), 'shooto': ('shooto', False), 'rizin': ('rizin', False),
        'grachan': ('grachan', True), 'wardog': ('wardog', True), 'gladiator': ('gladiator', True)}
FILL = ('winner', 'method', 'round', 'time')


def refetch(rows, events, days=30, today=None):
    """空きのある最近の大会の公式ページを読み直して、同じ2人の試合の空の欄を埋めた行の辞書を返す（event_id, fighter1, fighter2）→ 値"""
    from common import fetch
    today = today or datetime.date.today()
    want = {}
    for r in rows:
        if not r.get('method') or not r.get('round'):
            want.setdefault(r['event_id'], 0)
    got = {}
    for eid in want:
        ev = events.get(eid) or {}
        mod = MODS.get(ev.get('promotion'))
        try:
            d = datetime.date.fromisoformat(ev.get('date') or '')
        except ValueError:
            continue
        if not mod or (today - d).days > days or (today - d).days < 0:
            continue
        url = (ev.get('sources') or '').split(' ')[0]
        try:
            m = importlib.import_module(mod[0])
            page = fetch(url)
            res = m.parse(text_lines(page) if mod[1] else page, url)
        except Exception as e:
            print(f'[読み直し] 失敗 {url}: {e}')
            continue
        bouts = res[1] if isinstance(res, tuple) else res
        for b in bouts or []:
            got[(eid, b.get('fighter1'), b.get('fighter2'))] = b
    return got


def run(path=None, norefetch=False):
    path = path or os.path.join(AUTO, 'bouts.tsv')
    with open(path, encoding='utf-8') as f:
        rd = csv.DictReader(f, delimiter='\t')
        cols, rows = rd.fieldnames, list(rd)
    got = {}
    if not norefetch:
        with open(os.path.join(os.path.dirname(path), 'events.tsv'), encoding='utf-8') as f:
            events = {e['event_id']: e for e in csv.DictReader(f, delimiter='\t')}
        got = refetch(rows, events)
    out, n = [], 0
    for r in rows:
        x = dict(r)
        b = got.get((r['event_id'], r.get('fighter1'), r.get('fighter2')))
        if b and not x.get('method') and not x.get('round'):   # 結果の欄が全部空の行だけ（前に入った結果は変えない）
            for k in FILL:
                if b.get(k) and not x.get(k):
                    x[k] = str(b[k])
        x = refill(x)
        if any(x.get(k) != r.get(k) for k in FILL):
            n += 1
        out.append(x)
    if n:
        with open(path, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=cols, delimiter='\t', lineterminator='\n', extrasaction='ignore')
            w.writeheader()
            for r in out:
                w.writerow({k: (r.get(k) or '') for k in cols})
    print(f'R・時間・決まり手の書き方を直した行: {n}')
    return n


if __name__ == '__main__':
    import sys
    run(norefetch='norefetch' in sys.argv)
