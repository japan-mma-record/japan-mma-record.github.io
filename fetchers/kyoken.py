"""KYOKEN AMATEUR KICK（兵庫・大阪のアマチュアキック）の公式サイトの結果の PDF を取り込む（作業A 127回目）。

公式の一覧は https://kyokenamateurkick.com/（「○○result」のダウンロード。中身は PDF）。文字の入った PDF は第23〜30・33〜35・37回だけで、
第1〜22・31・32・36・38回は画像（第1〜3・7〜22・31・32・36・38回と2023王者決定戦は画像を見て書き写した＝data/mh_kyoken_img。手で書いたので作り直さない）。日付は結果に書かれていないので、エントリーの書類の日付で確かめた回だけ FILES に入れる（第4・35回は開催日が確かめられないので入れない）。
第6回（2024年1月28日）は週刊ファイトの記事（data/mh_fs_kyoken）。
点は「赤-青」の順。1-0・0-1・1-1・0-0 は△（引き分け）。学年・身長・体重は書かない。
毎週の自動（kyoken.yml）：--auto は、第39回から順に公式の「○○result」のページを見て、文字の入った PDF だけを読む。日付と会場は同じ回のエントリーの書類から取り、
結果の記事の日付の前25日に入っていないとき（書類が別の回のものに差し替わっている。第35回がそうだった）や、読めない行が多いときは入れずにログに出す。
使い方: python3 fetchers/kyoken.py フォルダ（index.txt と 番号.html＝PDF）→ data/mh_kyoken/
"""
import datetime
import html
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'mh_kyoken')
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video', 'rule']
T, H = '兵庫・たつの市青少年館', '大阪・大阪市立平野区民ホール'
FILES = {23: ('2025-07-13', ''), 24: ('2025-08-17', T), 25: ('2025-09-15', H), 26: ('2025-10-19', T), 27: ('2025-12-21', T), 28: ('2026-01-18', H), 29: ('2026-02-15', T), 30: ('2026-03-15', H),
         33: ('2026-06-13', '兵庫・姫路市 広畑体育館'), 34: ('2026-07-12', H), 37: ('2026-10-11', T)}
OT = {(27, 53): ('1', '3-0'), (27, 56): ('2', '2-1'), (27, 57): ('1', '3-0'), (27, 60): ('1', '2-1'), (33, 47): ('1', '2-1')}   # 次の行に「延長〇3-0×」と書かれた試合
RAD = str.maketrans('⻘⻑⻄⻩⻯⻤⻲⻨⻫⺠⻁⻭⻝⼾', '青長西黄竜鬼亀麦斉民虎歯食戸')
G = r'(?:(?:幼|小|中|高)? ?(?:[1-6]|\d{2}|年[長中少])|幼)'
M = r'[○×△]'


def norm(t):
    t = unicodedata.normalize('NFKC', re.sub(r'[①-⑳➀-➉]', '', t).translate(RAD))
    t = re.sub(r'[◎〇◯]', '○', t)
    return re.sub(r'(?<=[\dRA-Z ])[ー‐−–](?=[\d ])', '-', t)


def person(s):
    """「武政桜仁 男 SMOKER GYM 小4」「中田斗紀 男 小3 Ares」→ (名前, 所属)"""
    s = s.strip()
    m = re.match(r'^(.+?) (?:男|女) (.*)$', s) or re.match(r'^(\S+) ((?:年長|中\d) .*)$', s)
    if not m:
        return None
    n, g = m[1], m[2].strip()
    q = re.match(r'^%s (.+)$' % G, g) or re.match(r'^(.+?) %s$' % G, g)
    if not q:
        return None
    n = re.sub(r"(?:CH|[\d'’、]+)$", '', n.replace(' ', '')).replace('JiSHAN', 'Ji SHAN')
    g = q[1].strip()
    return n, '' if g == 'フリー' else g


def parse(txt, no):
    out, bad, sec, hd, seen, off = [], [], '', None, set(), 0
    for x in norm(txt).split('\n'):
        x = re.sub(r'\s+', ' ', x).strip()
        x = re.sub(r'(\d) ?分 ?(\d)', r'\1分\2', x)
        m = re.match(r'^(\d+) ?(幼児?|一般 ?[A-D]?|[A-D]|-|(?=\d)) ?(-?\d+(?:\.\d)?\+?|無差別) (.+)$', x)
        if not m:
            m2 = re.match(r'^(.{0,24}?(?:クラス|予選|防衛戦|王者決定戦|統一戦|トーナメント.*?|マッチ|決勝|\d級))(?: |$)', x)
            if m2:
                sec = m2[1].strip() if not re.search(r'クラス$', m2[1]) else ''
                d = re.findall(r'(\d)分(30秒)?(\d)R', re.sub(r'\(?延長.*?\)|延長.*$', '', x))
                if d:
                    hd = d[0] if len(d) == 1 else None
            continue
        if re.search('中止|不戦勝|ノーコンテスト', x):
            continue
        n = int(m[1])
        q = re.match(r'^(.+?) ?(%s) ?(.*?) ?(%s) ?(.+)$' % (M, M), m[4])
        a, b = (person(q[1]), person(q[5])) if q else (None, None)
        if not a or not b:
            bad.append(x)
            continue
        w = {'○×': '1', '×○': '2', '△△': 'draw'}.get(q[2] + q[4], '')
        r = q[3].replace(' ', '')
        k = re.match(r'^(\d?)R?(TR?KO|KO)$', r)
        p = re.match(r'^(?:EXR)?(\d)-(\d)$', r)
        cls = m[2].replace(' ', '')
        c = cls[-1:]
        d = hd or {'A': ('2', '', '2'), 'B': ('1', '30秒', '2'), 'C': ('1', '', '2'), 'D': ('1', '', '2')}.get(c)
        rd, tm, meth = (d[2], d[0] + (':30' if d[1] else ':00'), '') if d else ('', '', '')
        if (no, n) in OT:
            w, pt = OT[no, n]
            meth, rd, tm = '延長判定%s' % pt, '', ''
        elif r.startswith('EXR') and p:
            meth, rd, tm = '延長判定%s-%s' % tuple(sorted((p[1], p[2]), reverse=True)), '', ''
        elif k:
            meth, rd, tm = k[2].replace('R', ''), k[1], ''
        elif p:
            s = sorted((int(p[1]), int(p[2])), reverse=True)
            meth = '判定%d-%d' % tuple(s)
            v = 'draw' if s[0] < 2 else '1' if int(p[1]) > int(p[2]) else '2'
            if v != w:
                bad.append('食い違い ' + x)
                w = ''
            elif v == 'draw':
                meth = '引き分け（%s）' % meth
        else:
            bad.append('決まり手 ' + x)
            rd = tm = ''
        if n == 1 and n in seen:                           # マットとリングで番号が1から付け直される回がある
            off, seen = 200, set()
        if (no, n, x.find('辻本翠') > 0) == (27, 28, True):   # 番号の誤り（28が2つ）
            n = 128
        if n in seen:
            bad.append('番号が重なる ' + x)
            continue
        seen.add(n)
        n += off
        lb = '%s %s' % ({'-': '', '幼': '幼児', '': ''}.get(cls, cls + 'クラス' if cls in 'ABCD' else cls), m[3] + ('' if m[3] == '無差別' else 'kg'))
        lb = lb.strip()
        if re.match(r'^(?:一般)?\d+kg', sec):
            lb = lb.replace(' ' + m[3].lstrip('-') + 'kg', '').replace(' ' + m[3] + 'kg', '')
        lb = lb.replace(' -', ' ').strip() + (' ' + sec if sec else '')
        out.append([str(n), lb, '', a[0], a[1], b[0], b[1], w, meth, rd, tm, '', 'アマチュア（立ち技）'])
    return out, bad


def lines(pdf, nx=33, o1=54, o2=10):
    """第25・28回：ふりがな（字が小さい）と本文の行が混ざるので、文字の位置から1試合1行に並べ直す。"""
    t = subprocess.run(['pdftotext', '-bbox', pdf, '-'], capture_output=True, text=True).stdout
    out = []
    for p in t.split('<page ')[1:]:
        ws = [(float(a), float(b), float(c), float(d), html.unescape(e)) for a, b, c, d, e in
              re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', p)]
        ws = [(a, (b + d) / 2, e) for a, b, c, d, e in ws if d - b > 4.75 or re.search(r'[A-Za-z☆]', e)]
        for no in sorted((w for w in ws if w[0] < nx and re.match(r'^\d+$', w[2])), key=lambda w: w[1]):
            r = sorted((w for w in ws if abs(w[1] - no[1]) < 7.5 and w[0] >= nx), key=lambda w: w[0])
            z = [x for x, _, e in r if re.match(r'^[×○〇△◎]$', e) and 280 < x < 345]
            if len(z) != 2:
                out.append('%s 中止か読めない %s' % (no[2], ' '.join(w[2] for w in r)))
                continue

            def side(o):
                n = ''.join(e for x, _, e in r if o <= x < o + 69)
                g = sorted((round(y / 4), x, e) for x, y, e in r if o + 78 <= x < o + 145)
                return '%s 男 1 %s' % (n, ' '.join(e for _, _, e in g) or 'フリー')
            c = unicodedata.normalize('NFKC', ''.join(e for x, _, e in r if x < o1))
            c = re.sub(r'^[ドタベ](?:ラゴン|イガー|ア)?', '幼児 ', c)
            c = re.sub(r'^([A-D])', r'\1 ', c)
            out.append('%s %s %s %s %s' % (no[2], c, side(o1), ' '.join(e for x, _, e in r if z[0] <= x <= z[1]), side(z[1] + o2)))
    return '\n'.join(out)


def main(d):
    E, B = [], []
    for l in open(os.path.join(d, 'index.txt')):
        n, code, _, u = l.split()
        m = re.search(r'/download/(\d+)-?result', u)
        if code != '200' or not m or int(m[1]) not in FILES:
            continue
        no = int(m[1])
        date, venue = FILES[no]
        txt = subprocess.run(['pdftotext', '-layout', os.path.join(d, n + '.html'), '-'], capture_output=True, text=True).stdout
        bs, bad = parse(lines(os.path.join(d, n + '.html'), *((38, 61, 12) if no == 23 else ())) if no in (23, 25, 28) else txt, no)
        sid = date.replace('-', '')
        E.append([sid, date, 'KYOKEN AMATEUR KICK %d' % no, venue, 'https://kyokenamateurkick.com/%sresult/' % ('23rd-' if no == 23 else no)])
        B += [[sid] + b for b in bs]
        print(no, date, len(bs), '最後', bs and bs[-1][0], '読めない', len(bad))
        for x in bad:
            print('   ', x[:170])
    write(E, B)


def write(E, B):
    os.makedirs(OUT, exist_ok=True)
    for fn, c, rs in (('events.tsv', EV, sorted(E)), ('bouts.tsv', BT, sorted(B, key=lambda b: (b[0], int(b[1]))))):
        open(os.path.join(OUT, fn), 'w', encoding='utf-8').write(''.join('\t'.join(r) + '\n' for r in [c] + rs))


def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (compatible; japan-mma-record)'}), timeout=60) as r:
            return r.read()
    except Exception as e:
        print('読めない', u, e)
        return b''


def pdftext(b):
    if b[:4] != b'%PDF':
        return ''
    with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
        f.write(b)
        f.flush()
        return subprocess.run(['pdftotext', '-layout', f.name, '-'], capture_output=True, text=True).stdout


def download(page):
    """ダウンロードのページの HTML → PDF の住所"""
    m = re.search(r'data-downloadurl="(https://kyokenamateurkick\.com/download/[^"]+)"', page)
    return html.unescape(m[1]) if m else ''


def entry(txt, posted):
    """エントリーの書類 → (日付, 会場)。posted＝結果の記事の日付（2026-11-30）。"""
    t = unicodedata.normalize('NFKC', txt)
    m = re.search(r'(20\d\d)年\s*(\d+)月\s*(\d+)日\s*\([^)]*\)\s*開催', t)
    v = re.search(r'会場\s+(\S+)\s+(\S+?[都道府県市])', t)
    if not m:
        return None
    d = datetime.date(int(m[1]), int(m[2]), int(m[3]))
    if not 0 <= (datetime.date.fromisoformat(posted) - d).days <= 25:
        return None
    n = v[1] if v else ''
    n = {'平野区民ホール': H, 'たつの市青少年館': T, '住之江舞昆ホール': '大阪・住之江舞昆ホール', '広畑体育館': '兵庫・姫路市 広畑体育館'}.get(n, n)
    return d.isoformat(), n


def rows(f):
    return [l.rstrip('\n').split('\t') for l in open(os.path.join(OUT, f), encoding='utf-8')][1:]


def auto():
    E, B = rows('events.tsv'), rows('bouts.tsv')
    have = {int(m[1]) for e in E for m in [re.search(r'KICK (\d+)', e[2])] if m}
    no, miss, new = 38, 0, 0
    while miss < 2:
        no += 1
        u = 'https://kyokenamateurkick.com/%dresult/' % no
        page = get(u).decode('utf-8', 'ignore')
        if not page or '試合結果' not in page:
            miss += 1
            continue
        if no in have:
            continue
        body = re.sub(r'<[^>]+>', ' ', page)
        pm = re.search(r'KICK %d 試合結果\s+(20\d\d)\.(\d+)\.(\d+)' % no, re.sub(r'\s+', ' ', body))
        pdf = download(page)
        txt = pdftext(get(pdf)) if pdf else ''
        ent = download(get('https://kyokenamateurkick.com/download/%dentry/' % no).decode('utf-8', 'ignore'))
        dv = entry(pdftext(get(ent)), '%s-%02d-%02d' % (pm[1], int(pm[2]), int(pm[3]))) if ent and pm else None
        if len(txt) < 500 or not dv:
            print('第%d回：入れない（%s）。手で見る → %s' % (no, '結果の PDF に文字が無い' if len(txt) < 500 else '開催日が確かめられない', u))
            continue
        bs, bad = parse(txt, no)
        if len(bs) < 20 or len(bad) > len(bs) * .1 or sum(1 for b in bs if not b[4] or not b[6]) > len(bs) * .3:
            print('第%d回：表の形が違う（読めた %d・読めない %d）。手で見る → %s' % (no, len(bs), len(bad), u))
            continue
        sid = dv[0].replace('-', '')
        E.append([sid, dv[0], 'KYOKEN AMATEUR KICK %d' % no, dv[1], u])
        B += [[sid] + b for b in bs]
        new += 1
        print('第%d回 %s %s %d試合' % (no, dv[0], dv[1], len(bs)))
    if new:
        write(E, B)


if __name__ == '__main__':
    auto() if sys.argv[1] == '--auto' else main(sys.argv[1])
