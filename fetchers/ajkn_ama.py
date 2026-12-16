"""AJKN（大阪・堺）のアマチュア大会の公式の試合結果を一度だけ読む（作業A 127回目）→ data/mh_ajkn_w に足す。

公式 https://ajkn-kickboxing.com/ の「試合結果ダウンロード」の PDF（W18・後楽園ホール杯大阪予選＝2026年5月17日の同じ日・同じ会場）と、本文に結果がある FLD vol.1。
W17 は前に手で入れた。W19 は AKC 大阪予選（data/mh_akc の 2026osaka01）と同じ大会。W20（2026年10月4日）は対戦カードだけ。
形：「第N試合 … 分２R 延長」の次の2行が選手「名前（所属）〇／×／◎」。◎は KO で勝ち。決まり手は2人のどちらかの行の後ろ。※は2試合出る選手の印。
点は「上の選手-下の選手」。印と点が合わない試合は勝者を空にする。印が無い試合は点で決める。
使い方: python3 fetchers/ajkn_ama.py 大会の番号 日付 大会名 会場 出典 テキスト…（テキストは pdftotext -layout か本文の文字。2つ目からは番号を続ける）
"""
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'mh_ajkn_w')


def norm(t):
    t = unicodedata.normalize('NFKC', re.sub(r'[◯〇○]', '○', t))
    return re.sub(r'[‐−ー](?=\d)|(?<=[A-Za-z])[‐−](?=[A-Za-z])', '-', t)


def fighter(x):
    m = re.match(r'^(?:(?:暫定|正規)?王者|挑戦者)?\s*(.+?)\((.+?)\)\s*(.*)$', x)
    if not m or re.search(r'試合|分\d', m[1]):
        return None
    n = re.sub(r'\s+', '', m[1]).replace('※', '')
    k = re.search(r'[○◎×△]', m[3])
    g = re.sub(r'\s+', ' ', m[2]).strip()
    return n, '' if g == 'フリー' else g, k[0] if k else '', m[3]


def parse(txt):
    ls = [re.sub(r'\s+', ' ', x).strip() for x in norm(txt).split('\n')]
    ls = [x for x in ls if x]
    hs = [i for i, x in enumerate(ls) if re.match(r'^第\d+試合', x)] + [len(ls)]
    out, bad = [], []
    for a, b in zip(hs, hs[1:]):
        m = re.match(r'^第(\d+)試合 ?(.*)$', ls[a])
        blk = ls[a + 1:min(b, a + 6)]
        fs = [f for f in (fighter(x) for x in blk) if f][:2]
        rest = ' '.join([f[3] for f in fs] + [x for x in blk if not fighter(x)])
        if len(fs) < 2 or '欠場' in rest or '中止' in rest:
            bad.append((m[1], blk[:3]))
            continue
        h = re.sub(r'\d+:\d+$', '', m[2]).strip()
        d = re.search(r'(\d)分(?:(\d+)秒)?(\d) ?R', h.replace(' ', ''))
        lb = re.sub(r'\s+', ' ', re.sub(r'\d ?分.*$', '', h)).strip()
        lb = re.sub(r'(?<=[一-龥ァ-ヶー]) (?=[一-龥ァ-ヶー])', '', lb)
        lb = re.sub(r'(?<=kg)(以上)? ?([A-D]) ?クラス', r'\1 \2クラス', lb).replace(' kg', 'kg').replace('AJKN-', '')
        p = re.search(r'(延長)?判定\s*(\d)\s*-\s*(\d)', rest)
        k = re.search(r'(\d)R\s*(?:(\d)分)?(\d+)秒\s*(T?KO)', rest)
        q = re.search(r'(\d)R[^ ]*\s*(T?KO)', rest)
        mk = {'○×': '1', '◎×': '1', '×○': '2', '×◎': '2', '△△': 'draw', '○': '1', '◎': '1'}.get(fs[0][2] + fs[1][2], '')
        if not fs[0][2] and fs[1][2]:
            mk = {'○': '2', '◎': '2', '×': '1'}[fs[1][2]]
        meth = r = t = ''
        w = mk
        if p:
            s = sorted((int(p[2]), int(p[3])), reverse=True)
            pw = 'draw' if s[0] < 2 else '1' if int(p[2]) > int(p[3]) else '2'
            meth = '%s判定%d-%d' % (p[1] or '', s[0], s[1])
            w = pw if not mk or mk == pw else ''
            if w == 'draw':
                meth = '引き分け（%s）' % meth
            if not w:
                bad.append(('食い違い', m[1], blk[:3]))
            if d and not p[1]:
                r, t = d[3], '%s:%02d' % (d[1], int(d[2] or 0))
        elif k:
            meth, r, t = k[4], k[1], '%d:%02d' % (int(k[2] or 0), int(k[3]))
        elif q:
            meth, r = q[2], q[1]
        elif not mk:
            bad.append(('結果なし', m[1], blk[:3]))
            continue
        out.append([m[1], '', lb, fs[0][0], fs[0][1], fs[1][0], fs[1][1], w, meth, r, t, '', 'アマチュア（立ち技）'])
    return out, bad


def main(sid, date, name, venue, url, *files):
    rows = {f: [l for l in open(os.path.join(OUT, f), encoding='utf-8') if not l.startswith(sid + '\t')] for f in ('events.tsv', 'bouts.tsv')}
    rows['events.tsv'].append('\t'.join([sid, date, name, venue, url]) + '\n')
    off = 0
    for f in files:
        bs, bad = parse(open(f, encoding='utf-8').read())
        print(f, len(bs), bad)
        rows['bouts.tsv'] += ['\t'.join([sid, str(int(b[0]) + off)] + b[1:]) + '\n' for b in bs]
        off += 200
    for f, r in rows.items():
        open(os.path.join(OUT, f), 'w', encoding='utf-8').writelines(r)


if __name__ == '__main__':
    main(*sys.argv[1:])
