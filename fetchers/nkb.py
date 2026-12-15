"""NKB（日本キックボクシング連盟）公式（nkb-r.com）の試合結果を取り込む（公式サイトにある2019年からの大会）。

公式サイトは WordPress で、大会ごとの記事（「2026年10月10日（土）鐡人シリーズvol.5」）に結果が書かれる。
WordPress の公開の API（/main/wp-json/wp/v2/posts）で記事を読み（パンフレットの分類は除く）、
data/nkb/events.tsv（sb_id, date, name, venue, url）と
data/nkb/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time, video）に書く
（K-1・RISE と同じ形。build.py が同じ方法で取り込む）。sb_id は記事の番号。

記事の形：
  第9試合 NKBフェザー級王座決定トーナメント1回戦 3分3R延長1R   ← 見出し
  NKBフェザー級2位                                              ← 肩書き（読まない）
  矢吹 翔太○                                                    ← 名前と印（印は前にも後ろにも付く）
  (team BRAVEFIST)                                              ← 所属
  NKBフェザー級5位
  ×半澤 信也
  (Team arco iris)
  判定3-0 30-28・30-28・30-27                                   ← 決まり手（「2R 1’35” KO」「5R TKO」「判定1-1ドロー」）
勝者は印（○＝勝ち、×＝負け、△＝引き分け）だけで決める（推測しない）。印の無い記事（対戦カードだけ・中止の知らせ）は入れない。

使い方: python3 fetchers/nkb.py
"""
import csv
import html as H
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
BASE = 'https://nkb-r.com/main'
FOLDER = os.path.join(ROOT, 'data', 'nkb')
MK = {'○': 'w', '〇': 'w', '◯': 'w', '×': 'l', '✕': 'l', '●': 'l', '△': 'd', '▲': 'd'}
HEAD = re.compile(r'^(第\s*\d+\s*試合|メインイベント|セミファイ\S*|ダブルメイン\S*|トリプルメイン\S*|オープニング\S*)')
METH = re.compile(r'^\(?(本戦|判定|延長|負傷|ドロー|引き?分|無効|ノーコンテスト|反則|失格|不戦|\d+\s*R|T?KO)')


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(5)
    return ''


def lines_of(h):
    h = re.sub(r'<br\s*/?>|</p>|</div>|</h\d>|</li>|</tr>|</td>', '\n', h or '')
    h = H.unescape(re.sub(r'<[^>]+>', ' ', h)).replace('\xa0', ' ')
    return [unicodedata.normalize('NFKC', re.sub(r'[ \t　]+', ' ', x)).strip() for x in h.split('\n') if x.strip()]


def fighter(x):
    """「矢吹 翔太○」「×半澤 信也」「マサ佐藤△(WSR三ノ輪)」→ (印, 名前, 同じ行の所属)"""
    m = re.match(r'^([○〇◯×✕●△▲])\s*(\S.*?)\s*(\([^()]*\))?$', x) or re.match(r'^(.*?\S)\s*([○〇◯×✕●△▲])\s*(\([^()]*\))?$', x)
    if not m or re.search(r'級|位|王者|王座|契約|試合', m[1] + m[2]):
        return None
    mark, name = (m[1], m[2]) if m[1] in MK else (m[2], m[1])
    return ('b' if mark == '●' else MK[mark]), name, (m[3] or '')[1:-1]


def method_of(x, title):
    from rise import parse_method
    x = re.sub(r"(\d+)\s*R\s*(\d+)['’](\d{2})[\"”]?\s*(T?KO)", r'\4 \1R\2分\3秒', x)   # 「2R 1’35” KO」
    x = re.sub(r'^(\d+)\s*R\s*([^\sTK]*)(T?KO).*$', lambda m: f'{m[3]} {m[1]}R' + (f' ］{m[2]}' if m[2] else ''), x)   # 「5R TKO」「2R パンチKO」                                     # 「5R TKO」
    x = re.sub(r'・', '、', x)
    x = re.sub(r'(判定\s*\d\s*-\s*\d)\s*ドロー', r'\1 ', x)
    return parse_method(x, title)


def parse_post(content, sb_id):
    from rise import norm_name
    lines = lines_of(content)
    bouts, head, fs = [], '', []
    for i, x in enumerate(lines):
        if HEAD.match(x):
            head, fs = x, []
            continue
        f = fighter(x)
        if f:
            if len(fs) >= 2:
                fs = []
            import shootboxing
            g = shootboxing.gym(f[2]) if f[2] else ''
            if not g and i + 1 < len(lines) and re.fullmatch(r'\(.*\)', lines[i + 1]) and not METH.match(lines[i + 1]):
                g = shootboxing.gym(lines[i + 1][1:-1])
            fs.append((f[0], norm_name(f[1]), g))
            continue
        if len(fs) < 2 and head and 'ノーコンテスト' in x and not re.search(r'エキシ', head):
            # 無効試合は名前に印が無い（「蘭賀 大介」「(ケーアクティブ)」「鷹也」「(ストライプル茨城)」「1R偶然のバッティングにより…ノーコンテスト」。2022年10月29日。120回目）
            import shootboxing
            j = max(k for k in range(i) if lines[k] == head) if head in lines[:i] else i
            nf = [(norm_name(lines[k - 1]), shootboxing.gym(lines[k][1:-1])) for k in range(j + 2, i) if re.fullmatch(r'\([^()]*\)', lines[k]) and not re.search(r'級|位|王者|試合', lines[k - 1]) and len(lines[k - 1]) <= 25]
            if len(nf) == 2:
                mno, lab, rm = re.search(r'第\s*(\d+)\s*試合', head), re.match(r'^(\S+)', head), re.match(r'^(\d+)\s*R', x)
                bouts.append({'sb_id': sb_id, 'match_no': mno[1] if mno else '', 'label': lab[1] if lab else '', 'title': re.sub(r'^\S+\s*', '', head), 'fighter1': nf[0][0], 'gym1': nf[0][1],
                              'fighter2': nf[1][0], 'gym2': nf[1][1], 'winner': 'nc', 'method': '無効試合', 'round': rm[1] if rm else '', 'time': '', 'video': ''})
            fs = []
            continue
        if len(fs) == 2 and METH.match(x):
            (m1, n1, g1), (m2, n2, g2) = fs
            fs = []
            x = re.sub(r'^\((.*)\)$', r'\1', x)
            if x.startswith('本戦'):   # 「本戦 判定ドロー …」「延長 判定3-0 …」：延長の結果を使う。印が両方△のときは勝者が分からないので入れない
                nx = lines[i + 1] if i + 1 < len(lines) else ''
                if not nx.startswith('延長') or (m1, m2) == ('d', 'd'):
                    continue
                x = re.sub(r'^延長\s*', '延長', nx)
            if re.search(r'不戦|中止|エキシ', x + head):
                continue
            if (m1, m2) != ('d', 'd') and re.match(r'^判定\s*[01]\s*-\s*[01](?!\d)', x) and not re.search('延長', x):   # 「判定1-1 ドロー」「49-48 …」の後ろの行の「延長判定 0-3」（作業B 14回目）
                for nx in lines[i + 1:i + 4]:
                    if HEAD.match(nx) or fighter(nx):
                        break
                    if nx.startswith('延長'):
                        x = re.sub(r'^延長\s*', '延長', nx)
                        break
            method, rd, tm = method_of(x, head)
            # 2019年の記事は「●」が勝ち、「×」が負け（「ひろあき×」「●髙橋 亮」「(判定0-3 …)」）。判定の向きと合わないときは入れない
            if {m1, m2} == {'b', 'l'}:
                m1, m2 = ('w', 'l') if m1 == 'b' else ('l', 'w')
                jm = re.search(r'判定\s*(\d)\s*-\s*(\d)', x)
                if jm and jm[1] != jm[2] and (int(jm[1]) > int(jm[2])) != (m1 == 'w'):
                    continue
            m1, m2 = ('l' if m1 == 'b' else m1), ('l' if m2 == 'b' else m2)
            winner = '1' if (m1, m2) == ('w', 'l') else '2' if (m1, m2) == ('l', 'w') else 'draw' if (m1, m2) == ('d', 'd') else ''
            if re.search(r'無効|ノーコンテスト', x):
                winner, method = 'nc', '無効試合'
            if not winner:
                continue
            mno = re.search(r'第\s*(\d+)\s*試合', head)
            lab = re.match(r'^(\S+)', head)
            bouts.append({'sb_id': sb_id, 'match_no': mno[1] if mno else '', 'label': lab[1] if lab else '', 'title': re.sub(r'^\S+\s*', '', head),
                          'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': ''})
    nums = [int(b['match_no']) for b in bouts if b['match_no']]
    if len(set(nums)) < len(nums):
        for i, b in enumerate(bouts):
            b['match_no'] = str(len(bouts) - i)
    else:
        miss = [b for b in bouts if not b['match_no']]
        top = max(nums or [0])
        for i, b in enumerate(miss):
            b['match_no'] = str(top + len(miss) - i)
    return bouts


def event_of(post):
    t = unicodedata.normalize('NFKC', H.unescape(post['title']['rendered'])).strip()
    m = re.match(r'^(\d{4})年(\d{1,2})月(\d{1,2})日\s*(?:\([^)]*\))?\s*(.*)$', t)
    if not m:
        return None
    lines = lines_of(post['content']['rendered'])
    venue = next((re.sub(r'^■?場所\s*[:：]\s*', '', x) for x in lines[:15] if re.match(r'^■?場所\s*[:：]', x)), '')
    venue = re.split(r'\s*■|\s+開場\s*[:：]', venue)[0].strip()   # 「後楽園ホール ■開場:17:00 開始:17:15」のように時刻が続く記事（121回目）
    return {'sb_id': str(post['id']), 'date': f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}', 'name': m[4].strip() or 'NKB', 'venue': venue, 'url': post['link']}


def run():
    import common
    os.makedirs(FOLDER, exist_ok=True)
    posts = []
    for page in range(1, 30):
        try:
            d = json.loads(get(f'{BASE}/wp-json/wp/v2/posts?per_page=100&page={page}') or '[]')
        except Exception:
            d = []
        if not isinstance(d, list) or not d:
            break
        posts.extend(d)
        time.sleep(1)
    print('NKB 記事', len(posts))
    evs, bs = [], []
    for p in posts:
        if 8 in (p.get('categories') or []) or 'パンフレット' in p['title']['rendered']:
            continue
        e = event_of(p)
        if not e:
            continue
        b = parse_post(p['content']['rendered'], e['sb_id'])
        if not b:
            print('読めなかった記事（試合が無い）', p.get('link'), e.get('date'))   # 見落としを見つけるため（97回目）
        if b:
            evs.append(e)
            bs.extend(b)
    bs = [b for b in bs if b['fighter1'] and b['fighter2']]   # 名前の読めなかった試合は入れない
    evs = [e for e in evs if any(b['sb_id'] == e['sb_id'] for b in bs)]
    evs.sort(key=lambda e: (e['date'], int(e['sb_id'])))
    if common.shrank(os.path.join(FOLDER, 'events.tsv'), len(evs)):
        print('!!! 読めた大会が前より大きく少ないので書き込まない', len(evs))
        sys.exit(1)
    with open(os.path.join(FOLDER, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(evs)
    with open(os.path.join(FOLDER, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(bs)
    print('NKB 大会', len(evs), '試合', len(bs), '勝者あり', sum(1 for b in bs if b['winner']))


if __name__ == '__main__':
    run()
