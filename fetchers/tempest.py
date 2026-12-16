"""神奈川のアマチュアキックボクシング大会「THE TEMPEST」（2024年〜）の公式サイト（tmpt.jp）の結果の PDF から、試合結果を自動で取り込む（作業A 125回目）。

読む所：トップページの目次の「第N回大会」のページ（開催日・開催会場・結果の PDF への直リンク）。PDF は pdfplumber で読む。
書く所：data/mh_tempest/events.tsv・bouts.tsv（mh_* と同じ形。団体 tempest）。大会の番号は日付。
PDF の形は大会ごとに違う（どれも勝ち負けだけで、決まり手は書かれていない）：
  ① [赤]〇大浪 航聖(T's キックボクシングジム) ／ [青]×猪野 蓮人(WIVERN)     印は [赤] の前のことも、[赤][青] が無いこともある
  ② 亀井 皇月 (FORTUNA) VS 有岡 澪音 (Be cool) [〇]                          第8回
  ③ 印が無く、勝者が赤い文字、引き分けが青い文字                              第3回
  ④ 行の後ろの「勝敗フラグ」（1 が勝ち。右どなりの列に勝者の名前がもう一度）   第2回（赤・青の文字が同じ場所に重なっているので、黒い文字だけ読む）
不戦勝・欠場・中止の試合は入れない。

使い方: python3 fetchers/tempest.py [--all] [PDF と「日付 会場 番号」の組…]
"""
import csv
import html
import io
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'mh_tempest')
TOP = 'https://tmpt.jp/'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video', 'rule']
RED, BLUE = '(1.0, 0.0, 0.0)', '(0.0, 0.439216, 0.752941)'
WIN = {'○×': '1', '×○': '2', '△△': 'draw', '○': '1', '-○': '2', '10': '1', '01': '2'}


def norm(s):
    s = unicodedata.normalize('NFKC', s)
    s = re.sub('[◯〇]', '○', s)
    return re.sub(r'\s+', ' ', s).strip()


def name(s):
    s = re.sub(r'[※*].*$', '', s.split('/')[0]).strip()
    return re.sub(r'(?<=[一-龥豈-﫿ぁ-んァ-ヶ々ー])\s+(?=[一-龥豈-﫿ぁ-んァ-ヶ々])', '', s)


def gym(s):
    s = s.split('/')[0].strip()
    return '' if s in ('フリー', '無所属') else s


def lines(pdf):
    """PDF → [(文字, 色)]。色は 'red'・'blue'・''（文字の半分以上がその色）"""
    import pdfplumber
    out = []
    with pdfplumber.open(pdf) as d:
        flag = '勝敗フラグ' in (d.pages[0].extract_text() or '')
        for p in d.pages:
            if flag:
                p = p.filter(lambda o: o.get('object_type') != 'char' or str(o['non_stroking_color']) not in (RED, BLUE))
            for ln in p.extract_text_lines(return_chars=True):
                cs = [str(c['non_stroking_color']) for c in ln['chars']]
                r = sum(c == RED for c in cs)
                b = sum(re.match(r'\(0(?:\.0|\.3\d+)?, (?:0(?:\.0)?|0\.[45]\d+), (?:1(?:\.0)?|0\.7\d+)\)$', c) is not None for c in cs)
                out.append((norm(ln['text']), 'red' if r * 2 > len(cs) else 'blue' if b * 2 > len(cs) else ''))
    return out, flag


HEAD = re.compile(r'^第\s*(\d+)\s*試合\s*(.*)$')
OPEN = re.compile(r'^オープニングファイト\s*(\d*)\s*(.*)$')
ONE = re.compile(r'^([○×△])?\s*(?:\[(?:赤|青)\])?\s*([○×△])?\s*([^()\[\]]{2,40}?)\s*\((.+?)\)?\s*(?:※.*)?$')


def parse(L, flag=False):
    blocks, cur = [], None
    for x, c in L:
        x = re.sub(r'^(?:\(cid:\d+\))+', '○', x)   # PDF の字の番号だけが出る○（相手の × と合わなければ「印が合わない」になる）
        x = re.sub(r'上\(cid:\d+\)(?= ?(?:飛真|翔真))', '上栁', x)   # 第9回の PDF で読めない「栁」（第3・8回の PDF に字がある）
        m, o = HEAD.match(x), OPEN.match(x)
        p = cur['L'][-1][0] if cur and cur['L'] else ''
        if not flag and not m and not o and (p[:1] in '○×△[' or ' VS ' in p) and p.count('(') > p.count(')') and not re.match(r'^[○×△\[]', x):
            cur['L'][-1] = (p + (' ' if re.search(r'[A-Za-z]$', p) and re.match('[A-Z]', x) else '') + x, cur['L'][-1][1])   # ジムの名前が次の行に続いているもの
            continue
        if m or o:
            cur = {'no': m[1] if m else str(900 + int(o[1] or 1)), 'title': (m or o)[2], 'L': [], 'open': bool(o)}
            blocks.append(cur)
        elif cur is not None and x and not re.match(r'^(?:\d+|赤青 名前.*|名前 結果.*)$', x):
            cur['L'].append((x, c))
    rows = []
    for b in blocks:
        ttl, f = b['title'], []
        if flag:
            ttl = re.sub(r'\s*勝敗フラグ.*$', '', ttl)
        for x, c in b['L']:
            if 'VS' in x and not f:   # ②
                p, q = re.split(r'\s*VS\s*', x, maxsplit=1)
                mk = lambda s: (re.search(r'\[([○△])\]', s) or ['', ''])[1]
                for s in (p, q):
                    k = re.match(r'^([^()]+?)\s*\((.+)\)$', re.sub(r'\s*\[[○△]\]\s*', '', s).strip())
                    if k:
                        f.append((mk(s) or '×', name(k[1]), gym(k[2])))
                continue
            if flag:
                y = re.sub(r'^\[(?:赤|青)\]\s*|^抽選番号\s*\S+?(?:\[欠場枠\])?\s+', '', re.sub(r'^\[(?:赤|青)\]\s*', '', x))
                m = re.match(r'^([^()]{2,50}?)\((.+?)\)\s*(?:※\d*)?\s*([01])(?:→.*|引き分け.*|\[.*|[^\d].*)?$', y)
                if m and len(f) < 2:
                    f.append((m[3] + ('D' if '引き分け' in y[m.end(3):m.end(3) + 5] else '') + ('!' if '欠場' in m[1] else ''), name(m[1]), gym(m[2])))
                continue
            m = ONE.match(x)
            if m and len(f) < 2 and not re.match(r'^(?:U\d|一般|\(|注|OVER)', x):
                f.append(((m[1] or m[2] or {'red': '○', 'blue': '△'}.get(c, '×')) + ('!' if re.search('不戦|欠場|棄権', x) else ''), name(m[3]), gym(m[4])))
            elif not f and not ttl:
                ttl = x
        al = ttl + ' '.join(x for x, _ in b['L'])
        if '中止' in al or any('!' in k for k, _, _ in f) or re.search('不戦勝|エキシ', ttl):
            continue
        if len(f) != 2:
            if f:
                print('  読めない', b['no'], ttl[:40], '|', ' / '.join(x for x, _ in b['L'])[:100])
            continue
        k = f[0][0] + f[1][0]
        w = 'draw' if 'D' in k else WIN.get(k)
        if not w:
            print('  印が合わない', b['no'], f)
            continue
        ttl = re.sub(r'\s*[:<>]+\s*', ' ', ttl).strip()
        rows.append({'label': 'オープニングファイト' if b['open'] else '', 'title': ttl, 'fighter1': f[0][1], 'gym1': f[0][2], 'fighter2': f[1][1], 'gym2': f[1][2], 'winner': w,
                     'method': '引き分け' if w == 'draw' else '', 'round': '', 'time': '', 'video': '', 'rule': 'アマチュア（立ち技）'})
    for i, r in enumerate(rows, 1):
        r['match_no'] = str(i)
    return rows


def page(t):
    """大会のページ → (日付, 会場, PDF)"""
    b = re.sub(r'<script.*?</script>|<style.*?</style>', '', t, flags=re.S)
    x = norm(re.sub(r'<[^>]+>', ' ', html.unescape(b)))
    d = re.search(r'開催日\s*(20\d\d)年\s*(\d+)月\s*(\d+)日', x)
    v = re.search(r'開催会場\s*(.{2,30}?)\s*(?:試合数|参加|試合動画|アクセス)', x)
    p = re.findall(r'href="([^"]+/pdf/[^"]*result[^"]*\.pdf)"', t)
    return ('%s-%02d-%02d' % (d[1], int(d[2]), int(d[3])) if d else ''), ('神奈川・' + v[1] if v else ''), (p[0] if p else '')


def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60).read()


def save(got):
    def read(p):
        if not os.path.exists(p):
            return []
        with open(p, encoding='utf-8', newline='') as fp:
            return list(csv.DictReader(fp, delimiter='\t', quoting=csv.QUOTE_NONE))
    evs = {r['sb_id']: r for r in read(os.path.join(OUT, 'events.tsv'))}
    bts = {}
    for r in read(os.path.join(OUT, 'bouts.tsv')):
        bts.setdefault(r['sb_id'], []).append(r)
    for ev, rows in got:
        k = ev['sb_id']
        if not rows or len(rows) < len(bts.get(k, [])) * 0.8:
            print('読めない大会（前のまま）', ev, len(rows))
            continue
        evs[k], bts[k] = ev, [dict(r, sb_id=k) for r in rows]
        print(ev['date'], ev['name'], ev['venue'], len(rows))
    os.makedirs(OUT, exist_ok=True)
    order = sorted(evs.values(), key=lambda e: e['date'])
    for fn, cols, rs in (('events.tsv', EV, order), ('bouts.tsv', BT, [r for e in order for r in bts.get(e['sb_id'], [])])):
        with open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='') as fp:
            fp.write('\t'.join(cols) + '\n')
            for r in rs:
                fp.write('\t'.join(re.sub(r'[\t\r\n]', ' ', r.get(c) or '') for c in cols) + '\n')


def event(no, u, t):
    d, v, p = page(t)
    return {'sb_id': d.replace('-', ''), 'date': d, 'name': f'THE TEMPEST 第{no}回大会', 'venue': v, 'url': u}, p


def main():
    top = get(TOP).decode('utf-8', 'replace')
    us = {}
    for u, x in re.findall(r'href="(https://tmpt\.jp/[^"]+)"[^>]*>\s*(?:<[^>]+>\s*)*([^<]*第\s*[\d０-９]+\s*回[^<]*大会[^<]*)<', top):
        m = re.match(r'^第\s*(\d+)\s*回(?:記念)?大会', norm(x))
        if m and not re.search(r'tmpt\.jp/20\d\d/', u):
            us.setdefault(int(m[1]), u)
    if not us:
        sys.exit('大会の一覧が読めない')
    got = []
    for no in sorted(us) if '--all' in sys.argv else sorted(us)[-2:]:
        ev, p = event(no, us[no], get(us[no]).decode('utf-8', 'replace'))
        if not ev['date'] or not p:
            print('結果の PDF がまだ無い', no, us[no])
            continue
        L, flag = lines(io.BytesIO(get(urllib.parse.urljoin(us[no], p))))
        got.append((ev, parse(L, flag)))
        time.sleep(1)
    save(got)


if __name__ == '__main__':
    main()
