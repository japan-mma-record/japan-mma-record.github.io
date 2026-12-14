"""デジタル鹿砦社通信（https://www.rokusaisha.com/wp/ 。堀田春樹さんのキックボクシングの観戦記）の記事から、大会と全試合の結果を読む（104回目）。

記事の形（2014年ごろ〜）：
  ◎KICK Insist 29 / 11月22日（日）後楽園ホール17:15～21:54      … 大会名 / 日付（年は記事の日付から）・会場
  ◆第11試合　WMO世界スーパーライト級タイトルマッチ 5回戦          … 試合の見出し（「N回戦」でラウンド数）
  チャンピオン.ペッダム・ペッティンディーアカデミー（1998.5.25タイ国出身/ 62.7kg）
          VS
  挑戦者9位.睦雅（=瀬戸睦雅/1996.6.26東京都出身/ビクトリー/ 63.45kg）
  勝者：睦雅 / 判定0-3                                              … 勝者 / 決まり手（「TKO 3ラウンド 0:51秒」の形も）

使い方（調べもの用。毎週の取り込みにはしていない）：
  python3 fetchers/rokusaisha.py 記事のHTMLのフォルダ > 出力.json
"""
import glob
import html
import json
import os
import re
import sys

COUNTRY = r'(タイ|タイ国|韓国|中国|ブラジル|フランス|アメリカ|米国|ロシア|カンボジア|ミャンマー|ラオス|ベトナム|フィリピン|オーストラリア|イギリス|英国|オランダ|スペイン|イタリア|ドイツ|モンゴル|台湾|香港|インド|イラン|ウクライナ|カナダ|メキシコ|ニュージーランド|スイス|ベルギー|ポーランド|トルコ|シンガポール|マレーシア|インドネシア)'
PREFIX = re.compile(r'^(?:.*?(?:位|チャンピオン|Champ|champ|王者|挑戦者|選手権者|級|代)[\.．・]?)\s*[\.．]')


def page_text(s):
    s = re.sub(r'<br\s*/?>|</p>|</div>|</h\d>|</li>', '\n', s)
    s = html.unescape(re.sub(r'<[^>]+>', '', s))
    return s.replace('　', ' ')


def article_date(s):
    m = re.search(r'datetime="(\d{4})-(\d\d)-(\d\d)', s)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def fighter(line):
    """「挑戦者9位.睦雅（=瀬戸睦雅/1996.6.26東京都出身/ビクトリー/ 63.45kg）」→ (名前, 所属)"""
    line = line.strip()
    m = re.match(r'([^（(]+)[（(](.*)', line)
    name, rest = (m.group(1), m.group(2)) if m else (line, '')
    name = name.strip()
    # 肩書き（「挑戦者9位.」「チャンピオン初防衛戦.」「Champion.」「NJKFスーパーウェルター級10位,」「ミネルヴァ・スーパーフライ級1位」）を外す
    p = re.match(r'^(.*)[\.．,，](?=[^\.．,，]+$)', name)
    if p and re.search(r'位|チャンピオン|Champ|champ|王者|挑戦者|選手権者|防衛|覇者|級|代|元・|前・', p.group(1)):
        name = name[p.end():]
    else:
        name = re.sub(r'^.*?(?:級|同級)\d+位\s*', '', name)
    name = re.sub(r'^(?:選手権者|チャンピオン|挑戦者)\S*?(?:防衛戦|決定戦)', '', name)   # 「選手権者初防衛戦NANA」
    name = re.sub(r'\s+', '', name)
    rest = re.split(r'[）)]\s*(?:\d+戦|参考|$)', rest)[0]
    gyms = []
    for part in re.split(r'[/／]', rest):
        part = part.strip()
        # 「前･日本W級C」「元･NKBフェザー級C」のような肩書き（中黒が半角の「･」、チャンピオンを「C」と略したもの）も外す（105回目）
        if not part or part.startswith('=') or re.search(r'\d|出身|kg|ｋｇ|歳|Champ|チャンピオン|王者|位|元[・･]|前[・･]|級C$', part) or re.fullmatch(COUNTRY, part):
            continue
        if part.startswith(('＝', '=')) or part in ('無所属', 'フリー', '計量失格'):
            continue
        gyms.append(part)
    # 韓国・中国の選手は「宋俊奕（ソン・ジュンヒョク/…）」の形。名前はカタカナの読みにする（このサイトの外国人の書き方）
    kana = [g for g in gyms if re.fullmatch(r'[ァ-ヶー・･]+', g) and ('・' in g or '･' in g)]
    if kana and re.fullmatch(r'[一-龥]{2,4}', name):
        name = kana[0].replace('･', '・')
        gyms = [g for g in gyms if g != kana[0]]
    return name, (gyms[0] if len(gyms) == 1 else '')


def key(s):
    s = re.sub(r'[\s・･=＝"”“\'’.．]', '', s or '')
    return s.translate(str.maketrans('髙凜﨑', '高凛崎')).lower()


def method_of(s):
    """「判定0-3」「TKO 3ラウンド 0:51秒」「KO 1R 2:10」→ (決まり手, R, 時間)"""
    s = s.strip().replace('　', ' ')
    s = re.split(r'\s*[/／]\s*', s)[0]
    m = re.match(r'(判定|引分け?|引き分け|ドロー|)\s*(\d)\s*[-－]\s*(\d)', s)
    if m:
        a, b = sorted((int(m.group(2)), int(m.group(3))), reverse=True)
        kind = '判定' if m.group(1) in ('判定', '') else '引き分け'
        return f'{kind}{a}-{b}', '', ''
    m = re.match(r'(T?KO|TKO|反則|失格|負傷|ドクターストップ|レフェリーストップ)\S*\s*(\d)\s*(?:ラウンド|R)\s*(\d{1,2})[:：](\d\d)', s)
    if m:
        return m.group(1), m.group(2), f'{int(m.group(3))}:{m.group(4)}'
    m = re.match(r'(T?KO|反則|失格)\S*\s*(\d)\s*(?:ラウンド|R)\s*(\d{1,2})分\s*(\d{1,2})秒', s)
    if m:
        return m.group(1), m.group(2), f'{int(m.group(3))}:{int(m.group(4)):02d}'
    m = re.match(r'(T?KO)\s*(\d)\s*(?:ラウンド|R)\s*(\d+)秒', s)
    if m:
        return m.group(1), m.group(2), f'0:{int(m.group(3)):02d}'
    m = re.match(r'(T?KO)\s*(\d)\s*(?:ラウンド|R)', s)
    if m:
        return m.group(1), m.group(2), ''
    return s[:30], '', ''


def parse(s):
    ad = article_date(s)
    t = page_text(s)
    # 記事の本文だけ（コメント欄・関連記事の前まで）
    t = re.split(r'\n\s*(?:《関連過去記事》|関連記事|この記事を書いた人|コメントを残す)', t)[0]
    out = []
    # 大会の行：「◎KICK Insist 29 / 11月22日（日）後楽園ホール」、昔の記事は「◎M-ONE 2018 2nd  6月3日（日）新宿フェイス」
    # 「◎MAGNUM.42（改行）10月23日 後楽園ホール」「◎WINNERS 2016 1st  /  2016.1.10 後楽園ホール」の形もある
    m = re.search(r'◎([^\n◎]+?)(?:\s*[/／]\s*|\s{2,}|\s*\n\s*|\s(?=\d{4}年))(?:(\d{4})[年.．])?\s*(\d{1,2})[月.．](\d{1,2})日?\s*(?:[（(][^)）\n]*[)）])?\s*([^\n]*)', t)
    if not m or not ad:
        return None
    y = int(m.group(2)) if m.group(2) else (ad[0] - 1 if int(m.group(3)) - ad[1] > 2 else ad[0])   # 記事の月より3か月以上後の月は前の年（12月の大会を1月に書いた記事）
    if not 1 <= int(m.group(3)) <= 12 or not 1 <= int(m.group(4)) <= 31:
        return None
    venue = re.split(r'\s*/?\s*\d{1,2}[:：]\d\d', m.group(5))[0].strip(' /　')
    ev = {'name': m.group(1).strip(), 'date': f'{y:04d}-{int(m.group(3)):02d}-{int(m.group(4)):02d}', 'venue': venue}
    body = t[m.end():]
    # 1つの記事に2つの大会（「武士シリーズ vol.5 とSOUL IN THE RING 14」）が書かれていることがあるので、次の大会の行（◎）の前まで
    nx = re.search(r'\n\s*◎(?!『|\s*amazon|鹿砦社|［|片岡)[^\n]*(?:\n\s*[^\n]*)?\d{1,2}[月.．]\d{1,2}', body)
    if nx:
        body = body[:nx.start()]
    blocks = re.split(r'\n\s*◆\s*', body)
    for blk in blocks[1:]:
        lines = [l.strip() for l in blk.split('\n') if l.strip()]
        if not lines:
            continue
        head = lines[0]
        mn = re.match(r'第(\d+)試合', head)
        vi = next((i for i, l in enumerate(lines) if re.fullmatch(r'(?:VS|ＶＳ|vs|ｖｓ)', l)), None)
        if vi is not None:
            f1 = next((l for l in reversed(lines[1:vi]) if not re.match(r'^(参考)?\d+戦', l)), '')
            f2 = lines[vi + 1] if vi + 1 < len(lines) else ''
            if f2 and not re.search(r'[（(]', f2) and vi + 2 < len(lines) and re.search(r'[（(]', lines[vi + 2]) and not lines[vi + 2].startswith(('勝者', '引分')):
                f2 = lines[vi + 2]   # 「タイ国ラジャダムナン系ウェルター級2位」の肩書きの行の次が名前
        else:
            # 1行に「A（…）vs B（…）」と書く昔の形
            vi = next((i for i, l in enumerate(lines[1:4], 1) if re.search(r'[)）]\s*(?:VS|vs|ＶＳ)\s*\S', l)), None)
            if vi is None:
                continue
            f1, f2 = re.split(r'(?<=[)）])\s*(?:VS|vs|ＶＳ)\s*', lines[vi], maxsplit=1)
        wl = next((l for l in lines[vi + 1:] if re.match(r'勝者|引分|引き分|ドロー|無効|ノーコンテスト', l)), '')
        n1, g1 = fighter(f1)
        n2, g2 = fighter(f2)
        winner, meth, rd, tm = '', '', '', ''
        mw = re.match(r'勝者\s*[：:]?\s*([^/／]+?)\s*(?:[/／]\s*(.*)|$)', wl)
        if mw:
            w = key(re.sub(r'[（(][^）)]*[）)]', '', mw.group(1)))
            k1, k2 = key(n1), key(n2)
            r1, r2 = key(f1.split('/')[0]), key(f2.split('/')[0])   # 韓国の選手の漢字の名前（「宋俊奕（ソン・ジュンヒョク」）でも当てる
            if w and k1 and (w in k1 or k1 in w or w in r1):
                winner = '1'
            elif w and k2 and (w in k2 or k2 in w or w in r2):
                winner = '2'
            meth, rd, tm = method_of(mw.group(2) or '')
        elif re.match(r'引分|引き分|ドロー', wl):
            winner = 'd'
            meth, rd, tm = method_of(re.sub(r'^(引分け?|引き分け|ドロー)\s*', '引き分け', wl))
            if '三者三様' in wl:
                meth = '引き分け三者三様'
            elif not meth.startswith('引き分け'):
                meth = '引き分け'
        elif re.match(r'無効|ノーコンテスト', wl):
            winner = 'nc'
            meth = 'ノーコンテスト'
        mr = re.search(r'(\d)回戦', head)
        if not rd and mr and meth.startswith(('判定', '引き分け')):
            rd = mr.group(1)
        out.append({'match_no': mn.group(1) if mn else '', 'title': head, 'fighter1': n1, 'gym1': g1,
                    'fighter2': n2, 'gym2': g2, 'winner': winner, 'method': meth, 'round': rd, 'time': tm, 'raw': wl})
    ev['bouts'] = out
    return ev


if __name__ == '__main__':
    res = {}
    for p in sorted(glob.glob(os.path.join(sys.argv[1], '*.html'))):
        s = open(p, encoding='utf-8', errors='replace').read()
        e = parse(s)
        if e:
            mu = re.search(r'<link rel="canonical" href="([^"]+)"', s) or re.search(r'(https://www\.rokusaisha\.com/wp/\?p=\d+)', s)
            e['url'] = mu.group(1) if mu else ''
            res[os.path.basename(p)] = e
    json.dump(res, sys.stdout, ensure_ascii=False, indent=1)
