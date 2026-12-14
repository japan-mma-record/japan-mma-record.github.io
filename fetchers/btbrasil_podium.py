"""ブラジルブログ（btbrasil.livedoor.biz）の大会結果の記事（「主な結果」）から入賞者を読む（作業D、2026-12-14）。

ASJJF・SJJJF の2020〜2023年ごろの大会は、公式の結果ページ（asjjf.org の eventResults）がログインが要り読めないので、
この記事を出典にする（入賞者の一部だけ。黒帯・茶帯・紫帯など記事に載った区分だけ）。
使い方: python3 fetchers/btbrasil_podium.py 保存した記事.html …
  → 区分・順位（1/2/3）・名前・所属・記事のファイル をタブ区切りで出す。
読める書き方（記事の本文）:
  区分の行（例「アダルト紫帯フェザー」「ノーギ・アダルト黒帯フェザー」）
  「優　勝　名前 / 所属」または「優　勝　名前(所属)」「準優勝　名前 / 所属」「３　位　名前 / 所属　名前 / 所属」（3位が2人のときは全角の空白か半角の空白で並ぶ）
  「【マスター２黒帯】」の見出しの後の「オープンクラス」「ライト」などは「マスター２黒帯オープンクラス」にする。
記事は EUC-JP。区分の行は、優勝・準優勝・3位の行のすぐ前の、空でない行。
"""
import html
import re
import sys
import unicodedata

PL = re.compile(r'^(優\s*勝|準\s*優\s*勝|[3３]\s*位)\s*(.*)$')


def text(raw):
    t = raw.decode('euc-jp', 'replace') if isinstance(raw, bytes) else raw
    t = re.sub(r'(?s)<script.*?</script>|<style.*?</style>', '', t)
    t = html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'<br\s*/?>', '\n', t)))
    return [x.strip() for x in t.split('\n')]


def people(s):
    """「名前 / 所属　名前 / 所属」を [(名前, 所属)] にする。"""
    out = []
    if ' / ' not in s and re.search(r'[(（][^()（）]+[)）]', s):
        # 「名前(所属)　名前(所属)」の書き方
        for n, t in re.findall(r'([^\s(（)）　][^(（)）　]*?)\s*[(（]([^()（）]+)[)）]', s):
            out.append((n.strip(), t.strip()))
        return out
    for seg in re.split(r'　+', s.strip()):
        seg = seg.strip()
        if not seg:
            continue
        parts = seg.split(' / ')
        if len(parts) < 2:
            if seg:
                out.append((seg, ''))
            continue
        # 「A / 所属1 B / 所属2」（半角の空白で並ぶ）：2つ目からは、前の所属の最後の語が次の名前
        name = parts[0].strip()
        for i, p in enumerate(parts[1:], 1):
            p = p.strip()
            if i < len(parts) - 1:
                m = re.match(r'^(.*)\s+(\S+)$', p)
                if not m:
                    return []   # 分けられない（推測しない）
                out.append((name, m.group(1).strip()))
                name = m.group(2)
            else:
                out.append((name, p))
    return out


def parse(lines):
    rows, div = [], ''
    prev = ''
    pre = ''   # 「【マスター２黒帯】」の見出し（次の行からの「オープンクラス」「ライト」などの前に付ける）
    for ln in lines:
        if not ln:
            continue
        mb = re.fullmatch(r'【([^】]*帯[^】]*)】', ln)
        if mb:
            pre, div = mb.group(1), ''
            continue
        m = PL.match(ln)
        if m:
            if not div:
                continue
            place = {'優': '1', '準': '2'}.get(m.group(1)[0], '3')
            for n, t in people(m.group(2)):
                if n:
                    rows.append([div, place, unicodedata.normalize('NFC', n), t])
        else:
            if len(ln) <= 40 and re.search(r'帯|級|kg|クラス|オープン|部門|ライト|フェザー|ミドル|ヘビー|ルースター', ln) and not re.search(r'[。！？]', ln):
                if '帯' in ln:
                    pre = ''
                div = (pre + ln) if pre else ln
            elif len(ln) > 40:
                div = ''
        prev = ln
    return rows


if __name__ == '__main__':
    for p in sys.argv[1:]:
        for r in parse(text(open(p, 'rb').read())):
            print('\t'.join(r + [p]))
