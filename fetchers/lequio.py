"""沖縄・名護のキックボクシングの大会「レキオバトル名護」「ミニレキオバトル」「アマレキオバトル」の公式ブログの試合結果を自動で取り込む（作業E 13回目）。

読む所：https://lequiobattle.blog.jp/archives/cat_397188.html（「result」の分類。?p=2〜 に古い大会。2017年の vol.1 からの全大会）
書く所：data/mh_lequio_official/events.tsv・bouts.tsv（週刊ファイトの取り込み mh_* と同じ形。最後に rule の列がある。build.py の mh_* の決まり〔同じ日の大会に抜けた試合だけ足す・書き方の似た名前は同じ試合とみなす〕を使うため、この名前のフォルダにした）。
大会の番号は ブログの記事の番号。毎週（.github/workflows/lequio.yml）1〜2ページ目だけ読み、記事ごとに入れ替える。

記事の形（2017年から同じ）：
  イベント名：… / 会場：… / 日時：2026年9月26日（土）
  第18試合　メインイベント　プロ公式戦　56.5kg契約　3分3回戦（延長1R）　レキオバトルムエタイルール
  ◎ 翔龍（ショウリュウ／エボリューションムエタイジム／INNOVATIONスーパーバンタム級5位）     ◎＝KO・TKO勝ち ○＝判定勝ち ×＝負け △＝引き分け ■＝無効試合 □・印なし＝勝敗なし（入れない）
  × KASIDET Y'ZD（カシデット・ワイスディー／Y'ZD GYM沖縄）
  KO 2ラウンド ０分48秒                                                                  判定の点は赤コーナー（上の選手）から見た点なので、勝者から見た点に直す
勝者は印だけで決める。印と判定の点の向きが合わない試合は勝者を空にする（ログに出す）。
アマチュア・セミプロ・クラスA/B/C は「アマチュア（立ち技）」、プロの試合は「キック」。エキシビション・フルコンタクト空手・柔術の試合は入れない。

使い方: python3 fetchers/lequio.py [--all] [保存したページのファイル…]   （ファイルを渡すとそれを読む。--all は全ページ）
"""
import csv
import html as H
import os
import re
import sys
import time
import unicodedata
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'mh_lequio_official')
LIST = 'https://lequiobattle.blog.jp/archives/cat_397188.html'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video', 'rule']
TITLE = re.compile(r'公式試合結果|公式結果')
HEAD = re.compile(r'^(?:プロ|アマ(?:チュア)?|セミプロ)?\s*[第愛]\s*(\d+)\s*試?合\s*(.*)$')
MARK = re.compile(r'^([◎○〇◯×✕△▲■□●])?\s*([^（(]{1,40})[（(](.+?)[）)]\s*([^（()）]*(?:[（(].*)?)$')
RES = re.compile(r'判定|KO|^TO\b|\d\d\s*[-－ー―–]\s*\d\d|ドロー|引き?分け|失格|反則|ノーコンテスト|無効|ドクター|棄権|一本')
ZEN = str.maketrans('０１２３４５６７８９：', '0123456789:')


def lines(page):
    """ページの HTML を1行ずつの文字にする。記事の題名の行は「題名 ⟨住所⟩」"""
    t = re.sub(r'(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->', '', page)
    t = re.sub(r'(?is)<a\b[^>]*?href=["\']?([^"\' >]+)[^>]*>(.*?)</a>', r'\2 ⟨\1⟩ ', t)
    t = re.sub(r'(?i)<br\s*/?>|</p>|</div>|</tr>|</li>|</h\d>|</dd>|</dt>', '\n', t)
    t = H.unescape(re.sub(r'<[^>]+>', '', t))
    return [x.strip() for x in t.split('\n') if x.strip()]


def clean(n):
    n = re.sub(r'［[^］]*］', '', n)   # 2017年の記事の「山里 真桜［ヤマザト・マオ］」
    n = re.sub(r'\s+', ' ', n.replace('　', ' ')).strip()
    n = re.sub(r'^(?:引退試合|王者|挑戦者)\s+', '', n)
    n = re.sub(r'(?<=[ァ-ヶー]) +(?=[ァ-ヶ])', '・', n)
    return re.sub(r'(?<=[一-龥ぁ-んァ-ヶ々ー]) +(?=[一-龥ぁ-んァ-ヶ々])', '', n)


GYMW = re.compile(r'ジム|道場|GYM|DROP|TEAM|チーム|SCHOOL|クラブ|会館|studio|JAPAN|BOXING|フリー|虎の穴|シャイン|コザ', re.I)
GYMN = [(r"'", '’'), (r'敗$', ''), (r'(?i)^team first star$', 'Team First Star'), (r'(?i)^(?:キックボクシング(?:ジム)?)?drop$', 'キックボクシングDROP'), (r'(?i)^studio will?$', 'studio WILL'), (r'U-SPIRIT JAPAN 町田', 'U-SPIRIT JAPAN町田')]


def gym(paren):
    """（ ）の中の「ふりがな／所属／肩書き／体重」から所属を選ぶ"""
    seg = [s.strip() for s in re.split(r'[／/]', paren) if s.strip()]
    seg = [s for s in seg if not re.search(r'^\d[\d.]*\s*(?:kg|㎏|oz|オンス)|^\d+試合目|\d\s*(?:oz|オンス)$', s)]
    if not seg:
        return ''
    kana = re.fullmatch(r"[ぁ-ゔァ-ヶー・ 　＝=A-Za-z.'’“”\"\-]+", seg[0]) and not GYMW.search(seg[0])
    g = (seg[1] if len(seg) > 1 else '' if re.fullmatch(r'[ぁ-ゔー 　]+', seg[0]) else seg[0]) if kana else seg[0]
    bad = r'級.*(?:王者|位)|優勝|^(?:初代|元|現|前)'
    if re.search(bad, g):
        if g == seg[0] or re.search(bad, seg[0]):
            return ''
        g = seg[0]
    for x, y in GYMN:
        g = re.sub(x, y, g)
    return g


def parse(ls):
    """1ページ（何本もの記事）を読み、[(大会, 試合の一覧)] を返す"""
    out, i = [], 0
    arts = [(k, re.search(r'⟨(https?://lequiobattle\.blog\.jp/archives/(\d+)\.html)⟩', x)) for k, x in enumerate(ls) if TITLE.search(x)]
    arts = [(k, m) for k, m in arts if m and any(re.match(r'(イベント名|大会名)', y) for y in ls[k + 1:k + 6])]
    for n, (k, m) in enumerate(arts):
        body = ls[k + 1:arts[n + 1][0] if n + 1 < len(arts) else len(ls)]
        info = {}
        for x in body[:25]:
            mm = re.match(r'(イベント名|大会名|会場|日\s*時)\s*[:：]\s*(.+)$', x)
            if mm:
                info.setdefault(re.sub(r'\s', '', mm[1]).replace('大会名', 'イベント名'), mm[2].strip())
        d = re.search(r'(\d{4})年\s*(\d+)月\s*(\d+)日', (info.get('日時') or '').translate(ZEN))
        if not d or 'イベント名' not in info:
            print('読めない記事', m[1])
            continue
        q = re.search(r'「(.+?)」', info['イベント名'])
        name = re.sub(r'^.*?presents\s*', '', q[1] if q else info['イベント名'])
        name = re.sub(r'^LEQUIO BATTLE NAGO vol\.1（(.+?)）$', r'\1', name).strip()
        venue = re.sub(r'[（(].*$', '', info.get('会場') or '').strip()
        ev = {'sb_id': m[2], 'date': '%04d-%02d-%02d' % tuple(int(v) for v in d.groups()), 'name': name, 'venue': '沖縄・' + venue if venue else '', 'url': m[1].replace('http://', 'https://')}
        bouts, cur = [], None
        body2 = []
        for x in body:
            x = re.sub(r'\s*⟨[^⟩]*⟩\s*', '', x).translate(ZEN).strip()
            mm = re.match(r'^(.*第\s*\d+\s*試合.*?(?:ルール|回戦|契約))\s*([◎○〇◯×✕△■□].*)$', x)   # 見出しと上の選手が同じ行に書かれたもの
            body2 += [mm[1], mm[2]] if mm else [x]
        for x in body2:
            if not x or x.startswith('試合写真'):
                continue
            h = HEAD.match(x)
            if h:
                cur = {'no': h[1], 'title': re.sub(r'[\s　]+', ' ', h[2]).strip(), 'f': [], 'res': ''}
                bouts.append(cur)
                continue
            if not cur:
                continue
            f = MARK.match(x)
            if f and len(cur['f']) < 2 and not cur['res'] and not RES.match(x):
                cur['f'].append((f[1] or '', clean(f[2]), gym(f[3])))
                if len(cur['f']) == 2 and RES.search(f[4][:8]):
                    cur['res'] = re.sub(r'[\s　]+', ' ', f[4])
            elif len(cur['f']) == 2 and not cur['res'] and RES.search(x[:20]):
                cur['res'] = re.sub(r'[\s　]+', ' ', x)
        ama_ev = bool(re.search(r'アマ|ミニ', name))
        rows = []
        for b in bouts:
            if len(b['f']) != 2:
                print('読めない試合', ev['date'], b['no'], b['title'], b['f'])
                continue
            t = b['title']
            if re.search(r'エキ[シジ]ビ|空手ルール|柔術|グラップリング|エンタメ', t):
                continue
            (m1, n1, g1), (m2, n2, g2) = b['f']
            W, D = '◎○〇◯', '△▲'
            if '■' in m1 + m2:
                w = 'nc'
            elif m1 and m2 and m1 in D and m2 in D:
                w = 'draw'
            elif m1 and m1 in W and not (m2 and m2 in W):
                w = '1'
            elif m2 and m2 in W and not (m1 and m1 in W):
                w = '2'
            else:
                print('勝敗の印なし', ev['date'], b['no'], t, b['f'], b['res'])
                continue
            r = b['res']
            if '→' in r:   # 「判定0-1→延長判定1-2」
                r = r.split('→')[-1]
            mt = re.search(r'(\d+)\s*(?:ラウンド|R)\s*(?:(\d+)分)?\s*(?:(\d+)秒)?', r)
            rd = tm = ''
            if mt and (mt[2] or mt[3]):
                rd, tm = mt[1], '%d:%02d' % (int(mt[2] or 0), int(mt[3] or 0))
            elif mt and not re.search('判定', r):
                rd = mt[1]
            pt = re.search(r'(\d)\s*[-－ー―–]\s*(\d)', r)
            if re.match(r'\d\d\s*\D\s*\d\d', r):   # 採点だけの行「20-19、20-19、20-18」
                sc = [(int(a), int(c)) for a, c in re.findall(r'(\d\d)\s*[-－ー―–]\s*(\d\d)', r)]
                pt = [0, sum(a > c for a, c in sc), sum(c > a for a, c in sc)]
                r = '判定'
            if '判定' in r or (pt and not re.search('KO', r)):
                a, c = (int(pt[1]), int(pt[2])) if pt else (None, None)
                kind = ('延長' if re.search('延長', r) else '') + ('負傷' if '負傷' in r else '') + '判定'
                dn = re.search(r'(\S+?)(?:選手)?に?ダウン', re.sub(r'.*[（(]', '', r))
                lose = b['f'][1 if w == '1' else 0][1]
                if (w == '1' and pt and a < c or w == '2' and pt and c < a) and not (dn and len(dn[1]) > 1 and lose.startswith(dn[1])):   # 「判定3-0（砂川選手にダウン1あり）」で負けの印も砂川なら、印が正しい
                    print('印と判定の点が合わない（勝者を空にする）', ev['date'], b['no'], n1, n2, r)
                    meth, w = kind, ''
                elif w == 'draw':
                    meth = '引き分け' + ('（%s%d-%d）' % (kind, max(a, c), min(a, c)) if pt else '')
                else:
                    meth = kind + ('%d-%d' % (max(a, c), min(a, c)) if pt else '')
            elif w == 'draw':
                meth = '引き分け'
            elif w == 'nc':
                meth = 'ノーコンテスト'
            else:
                r = re.sub(r'^\d+\s*(?:ラウンド|R)\s*(?=T?KO)', '', r)   # 「1ラウンドKO」
                k = re.match(r'(延長)?\s*(TKO|KO|TO|失格|反則|一本)', r)
                meth = ((k[1] or '') + k[2].replace('TO', '一本') if k[2] == 'TO' else (k[1] or '') + k[2]) if k else ''
                tail = re.sub(r'^\D*?(\d+\s*(?:ラウンド|R))?\s*(\d+分)?\s*(\d+秒)?', '', r[k.end():] if k else r).strip(' 　※、。')
                mm = re.fullmatch(r'[（(]?([^（()）、。\s]{2,14})[）)]?', tail)
                if meth and mm and not re.search('ラウンド|終了', mm[1]):
                    meth += '（%s）' % mm[1]
                if not meth and r:
                    print('決まり手が読めない', ev['date'], b['no'], r)
            lim = re.search(r'(?:(\d)分)?(?:(\d+)秒)?\s*[×xX]?\s*(\d)\s*(?:R|ラウンド|回戦)', t)
            if lim and (lim[1] or lim[2]) and not rd and '負傷' not in meth and '延長' not in meth + r and re.match('判定|引き分け', meth):   # 判定は見出しのルールの最終ラウンドまで
                sec = int(lim[1] or 0) * 60 + int(lim[2] or 0)
                rd, tm = lim[3], '%d:%02d' % (sec // 60, sec % 60)
            if re.search(r'MMA|修斗ルール|総合', t):
                rows.append({'sb_id': m[2], 'match_no': b['no'], 'label': '', 'title': t, 'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': w, 'method': meth,
                             'round': rd, 'time': tm, 'video': '', 'rule': 'MMA'})
                continue
            ama = ama_ev or re.search(r'アマ|セミプロ|クラス[SABC]|[SABC]クラス|90秒|キッズ|ジュニア', t)
            rows.append({'sb_id': m[2], 'match_no': b['no'], 'label': '', 'title': t, 'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': w, 'method': meth,
                         'round': rd, 'time': tm, 'video': '', 'rule': 'アマチュア（立ち技）' if ama else 'キック'})
        out.append((ev, rows))
    return out


def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60)
    return r.read().decode('utf-8', 'replace')


def read(p, cols):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))


def main():
    files = [a for a in sys.argv[1:] if not a.startswith('--')]
    pages = []
    if files:
        for p in files:
            t = open(p, encoding='utf-8', errors='replace').read()
            pages.append([x.strip() for x in t.split('\n') if x.strip()] if p.endswith('.txt') else lines(t))
    else:
        for n in range(1, 30 if '--all' in sys.argv else 3):
            ls = lines(get(LIST + ('?p=%d' % n if n > 1 else '')))
            if not parse(ls):
                break
            pages.append(ls)
            time.sleep(1)
    evs = {r['sb_id']: r for r in read(os.path.join(OUT, 'events.tsv'), EV)}
    bts = {}
    for r in read(os.path.join(OUT, 'bouts.tsv'), BT):
        bts.setdefault(r['sb_id'], []).append(r)
    got = 0
    for ls in pages:
        for ev, rows in parse(ls):
            if not rows or len(rows) < len(bts.get(ev['sb_id'], [])) * 0.8:   # 記事の形が変わって読めなくなったときに、前の試合を消さない
                print('試合が読めない', ev)
                continue
            evs[ev['sb_id']], bts[ev['sb_id']] = ev, rows
            got += 1
            print(ev['date'], ev['name'], len(rows))
    if not got:
        sys.exit('1つも読めなかった')
    os.makedirs(OUT, exist_ok=True)
    order = sorted(evs.values(), key=lambda e: (e['date'], e['sb_id']))
    for p, cols, rows in (('events.tsv', EV, order), ('bouts.tsv', BT, [r for e in order for r in bts.get(e['sb_id'], [])])):
        with open(os.path.join(OUT, p), 'w', encoding='utf-8', newline='') as f:
            f.write('\t'.join(cols) + '\n')
            for r in rows:
                f.write('\t'.join(re.sub(r'[\t\r\n]', ' ', r.get(c) or '') for c in cols) + '\n')


if __name__ == '__main__':
    main()
