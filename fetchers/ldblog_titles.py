"""ライブドアブログの月ごとの一覧から、記事の日付・番号・題名だけを全部出す（調べもの用。peek.yml の enc=ldblog）。
引数は https://btbrasil.livedoor.biz/archives/2012-05.html のような月の一覧の URL。"""
import html, re, subprocess, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import decode_euc


def dec(b):
    """EUC-JP のブログと UTF-8 のブログの両方を読む（作業G 2026-12-16）"""
    try:
        return b.decode('utf-8')
    except UnicodeDecodeError:
        return decode_euc(b)

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0'


def titles(t):
    out = []
    for b in re.split(r'(?=<rdf:RDF)', t)[1:]:
        k = re.search(r'dc:identifier="[^"]*/(\d{5,9})\.html', b)
        ti = re.search(r'dc:title="([^"]*)"', b)
        d = re.search(r'dc:date="(\d{4}-\d\d-\d\d)', b)
        if k and ti:
            out.append((k.group(1), d.group(1) if d else '', html.unescape(ti.group(1))))
    return out


def month(u):
    """月の一覧の全部のページの [(番号, 日付, 題名)]"""
    out, seen = [], set()
    for p in range(1, 15):
        r = b''
        for _ in range(3):
            r = subprocess.run(['curl', '-sL', '--max-time', '60', '-A', UA, f'{u}?p={p}'], capture_output=True).stdout
            if len(r) > 2000:
                break
        new = [x for x in titles(dec(r)) if x[0] not in seen]
        seen |= {x[0] for x in new}
        out += new
        if not new:
            break
    return out


def main(urls):
    for u in urls:
        print('==', u)
        rows = month(u)
        for x in rows:
            print('\t'.join(x))
        print('--', u, len(rows))


if __name__ == '__main__':
    main(sys.argv[1:])
