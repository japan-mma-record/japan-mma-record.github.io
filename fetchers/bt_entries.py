"""ブルテリア（浜松）の大会のトーナメント表（PDF）から、出場した全員の「名前・ローマ字・所属・区分」を取る（作業10 2026-12-25）

表（http://www.bullterrier.co.jp/copabullterrier/○○chave.pdf）には、入賞していない選手も含めて全員が
「岡安 未都 [Mito Okayasu]」の形（漢字の名前と、角かっこの中に本人が申し込んだローマ字）と所属で載っている。
ASJJF・IBJJF などの公式結果はローマ字の名前だけなので、ここの組が名前つなぎ（fetchers/en_links.py）の手がかりになる。
（JBJJF の昔の表の読み〔fetchers/jbjjf_old_readings.py〕と同じ考え。漢字は表に書いてあるものだけを使い、推測で足さない）

対象：data/auto/bullterrier_bracket/events.tsv の sources にある …chave.pdf と 2014〜2016年の …chave.htm（読みだけ。fetchers/bt_bracket.py が試合を入れた表）。
区分と選手の読み方は bt_bracket.divs() をそのまま使う。
書く所：data/auto/bullterrier_bracket/entrants.tsv（date, name, reading, gym, division, source_url）。
        読んだ表は data/auto/bullterrier_bracket/entrants_done.tsv に書き、次からは飛ばす。
使い方：python3 fetchers/bt_entries.py [--show] [PDF のファイル …]
        （ファイルを渡すと、そのファイルを読んで画面に出すだけ。書かない。ファイル名に表の stem〔copabt2024 など〕を入れる）
自動：.github/workflows/bt_entries.yml（手で動かす・毎週火曜。新しい表だけ読む）。pdfplumber が要る。
"""
import csv, os, re, sys, tempfile, time, unicodedata, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'data', 'auto', 'bullterrier_bracket')
ENT = os.path.join(OUT, 'entrants.tsv')
LOG = os.path.join(OUT, 'entrants_done.tsv')
COLS = ['date', 'name', 'reading', 'gym', 'division', 'source_url']
nk = lambda s: re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', s or '')).strip()
JP = re.compile(r'[ぁ-んァ-ヶ一-鿿々]')
NM = re.compile(r'^(.*?)\s*\[\s*([^\]]*?)\s*\]?\s*$')


def read(p):
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t')) if os.path.exists(p) else []


def htm_entrants(raw):
    """2014〜2016年の表（Excel から作ったページ …chave.htm）→ [(name, reading, '', '')]。所属・区分の位置は決めないで、読みだけ使う"""
    import html
    m = re.search(rb'charset=["\']?([\w-]+)', raw[:3000], re.I)
    cs = (m.group(1).decode() if m else 'cp932').lower()
    cs = {'shift_jis': 'cp932', 'sjis': 'cp932', 'x-sjis': 'cp932', 'shift-jis': 'cp932'}.get(cs, cs)
    h = raw.decode(cs, errors='replace')
    h = re.sub(r'(?is)<(script|style).*?</\1>', ' ', h)
    h = re.sub(r'(?i)<(br|/td|/th|/tr|/p|/div|/li)[^>]*>', '\n', h)
    out = []
    for ln in html.unescape(re.sub(r'<[^>]+>', ' ', h)).splitlines():
        for mm in re.finditer(r'([ぁ-んァ-ヶ一-鿿々ー][ぁ-んァ-ヶ一-鿿々ー ・]{0,14}?)\s*[\[［]\s*([A-Za-z][A-Za-z .\'-]+?)\s*[\]］]', nk(ln)):
            ja, en = nk(mm[1]), nk(mm[2])
            if JP.search(ja) and (ja, en, '', '') not in out:
                out.append((ja, en, '', ''))
    return out


DROP = []   # --audit で出す、読まなかった行（行, 所属, 区分, 理由）


def entrants(path):
    """表の PDF → [(name, reading, gym, division)]
    名前がローマ字で、角かっこの中がカタカナ・ひらがなの行（「Yuna Uehara [ウエハラ ユナ]」の形）は、入れ替えて (カタカナ, ローマ字) にする（作業5 2026-12-25）"""
    if path.endswith('.htm'):
        return htm_entrants(open(path, 'rb').read())
    import bt_bracket as B
    out = []
    for d in B.divs(path):
        dv = B.divname(d['title']) or nk(d['title'])
        for e in d['ent']:
            line, gym = nk(e[1]), nk(e[2])
            if not line or '敗者' in line or '優勝' == line:
                continue
            m = NM.match(line)
            if not m or not m[2]:
                DROP.append((line, gym, dv, '[ ] なし'))
                continue
            ja, en = nk(m[1]), nk(m[2])
            if not JP.search(ja) and re.fullmatch(r"[A-Za-z][A-Za-z .'-]*", ja) and re.fullmatch(r'[ぁ-んァ-ヶー・ ]+', en):
                ja, en = en, ja
            if not JP.search(ja) or not re.search('[A-Za-z]', en) or re.search(r'[ぁ-んァ-ヶ一-鿿]', en):
                DROP.append((line, gym, dv, '名前の形'))
                continue
            if JP.search(gym) is None and not re.search('[A-Za-z]', gym):
                gym = ''
            row = (ja, en, gym, dv)
            if row not in out:
                out.append(row)
    return out


def targets():
    out = []
    for r in read(os.path.join(OUT, 'events.tsv')):
        for u in (r.get('sources') or '').split():
            if re.search(r'bullterrier\.co\.jp/.+chave\.(pdf|htm)$', u) and (u, r['date']) not in out:
                out.append((u, r['date']))
    return out


def main():
    show = '--show' in sys.argv
    if '--audit' in sys.argv:
        # 読んだ表をもう一度全部読み、入れなかった行を出す（書かない。ローマ字・カタカナだけの子の読み落としの確かめ。作業5 2026-12-25）
        for u, date in targets():
            if not u.endswith('.pdf') or date < '2023':
                continue
            try:
                b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=90).read()
                with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as t:
                    t.write(b)
                del DROP[:]
                es = entrants(t.name)
                os.unlink(t.name)
            except Exception as e:
                print('読めない', u, e, flush=True)
                continue
            print('=====', date, u, '入れた', len(es), '入れなかった', len(DROP), flush=True)
            for x in DROP:
                print('  DROP', *x, sep='\t')
            time.sleep(4)
        return
    files = [a for a in sys.argv[1:] if not a.startswith('--')]
    if files:
        for f in files:
            es = entrants(f)
            print('=====', f, len(es), '人')
            for e in es:
                print('  ', *e, sep='\t')
        return
    done = {r['url'] for r in read(LOG)}
    have = {tuple(r[c] for c in COLS) for r in read(ENT)}
    todo = [(u, d) for u, d in targets() if u not in done]
    print('残りの表', len(todo), flush=True)
    rows, log = [], []
    for u, date in todo:
        try:
            b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=90).read()
            with tempfile.NamedTemporaryFile(suffix='.htm' if u.endswith('.htm') else '.pdf', delete=False) as t:
                t.write(b)
            es = entrants(t.name)
            os.unlink(t.name)
        except Exception as e:
            print('読めない', u, e, flush=True)
            time.sleep(5)
            continue
        add = []
        for ja, en, gym, dv in es:
            r = (date, ja, en, gym, dv, u)
            if r not in have:
                have.add(r)
                add.append(dict(zip(COLS, r)))
        rows += add
        log.append({'url': u, 'date': date, 'entrants': len(es), 'new': len(add)})
        print(u, date, '選手', len(es), '新しい', len(add), flush=True)
        if show:
            for r in add[:20]:
                print('  ', *r.values(), sep='\t')
        time.sleep(4)
    if show:
        return
    for p, cols, rs in ((ENT, COLS, rows), (LOG, ['url', 'date', 'entrants', 'new'], log)):
        if not rs:
            continue
        new = not os.path.exists(p)
        with open(p, 'a', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, cols, delimiter='\t', lineterminator='\n')
            if new:
                w.writeheader()
            w.writerows(rs)
    print('足した選手', len(rows), '読んだ表', len(log))


if __name__ == '__main__':
    main()
