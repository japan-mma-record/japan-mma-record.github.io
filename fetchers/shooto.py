"""修斗公式サイト（shooto-mma.com）の試合結果から、新しい大会を取り込む。
一覧: https://shooto-mma.com/result/   各大会: https://shooto-mma.com/result/?id=番号
勝敗: 公式ページでは負けた選手の写真が薄く（opacity:0.3）表示される。片方だけ薄い場合に、もう片方を勝者とする。
"""
import re, html as H
from common import fetch, text_lines, links, known_sources, is_known, append, is_out_of_scope

PROMO = 'shooto'
LIST = 'https://shooto-mma.com/result/'
KIND = {'KO': 'KO', 'TKO': 'TKO', 'TS': '一本', 'S': '一本', 'SUB': '一本'}


def strip(s):
    return re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', s or ''))).strip()


def text_mark(page, no, n1, n2):
    """ページの下の文字の結果で、第 no 試合の勝者を印（〇○◯＝勝ち、×＝負け）から決める。名前が合わなければ空"""
    if not no:
        return ''
    L = [l.strip() for l in text_lines(page) if l.strip()]
    key = lambda x: re.sub(r'[\s　]', '', x)
    for i, l in enumerate(L):
        if re.match(r'^【第\s*' + no + r'\s*試合】', l):
            marks = {}
            for x in L[i + 1:i + 6]:
                m = re.match(r'^([〇○◯×])\s*(.+)$', x)
                if m:
                    marks[key(m.group(2))] = m.group(1)
            w1 = [v for k, v in marks.items() if key(n1) and k.startswith(key(n1))]
            w2 = [v for k, v in marks.items() if key(n2) and k.startswith(key(n2))]
            if len(w1) == 1 and len(w2) == 1:
                if w1[0] in '〇○◯' and w2[0] == '×':
                    return '1'
                if w2[0] in '〇○◯' and w1[0] == '×':
                    return '2'
            return ''
    return ''


def parse(page, url):
    date = name = ''
    for l in text_lines(page):
        m = re.match(r'^(\d{4}-\d{2}-\d{2})\s*(.+)$', l)
        if m and m.group(1) != '2000-01-01':
            date, name = m.group(1), m.group(2).strip()
            break
    if not date:
        return None, []
    venue = ''
    # 公式の「大会名称」の欄に会場と主催だけが書かれていることがある（2026年12月6日「山口・KDDI維新ホール 主催：SECOND OUT」）。
    # そのときは会場を分け、大会名は記事の見出し「プロ修斗12月6日山口大会『TORAO41』試合結果」から取る（作業5 2027-01-01 52回目）
    vm = re.match(r'^(.+?)\s*主催[：:].+$', name)
    if vm and not re.search(r'修斗|SHOOTO|大会|Vol|[『「]', name, re.I):
        venue = vm.group(1).strip()
        t = next((re.sub(r'\s*試合結果\s*$', '', l).strip() for l in text_lines(page) if re.search(r'[『「][^』」]+[』」]\s*試合結果\s*$', l)), '')
        name = t or name
    bouts = []
    for blk in page.split('class="matchmake-box')[1:]:
        title = [strip(p) for p in re.findall(r'<p>(.*?)</p>', blk.split('getitem_matchmake')[0], re.S)]
        title = [t for t in title if t]
        head = ' '.join(title)
        if is_out_of_scope(head):
            continue
        no = re.search(r'第\s*(\d+)\s*試合', head)
        fs = re.findall(r'class="matchmake col-xs-6[^"]*"[^>]*>\s*<div class="center-block" style="([^"]*)".*?<span class="fighter-name">(.*?)</span>', blk, re.S)
        gs = re.findall(r'<span class="fighter-name">.*?</span>\s*(?:<span class="gym-name">(.*?)</span>)?', blk, re.S)
        if len(fs) != 2:
            continue
        (s1, n1), (s2, n2) = fs
        g1, g2 = 'opacity:0.3' in s1, 'opacity:0.3' in s2
        res = blk.split('class="getresult"')[1].split('class="note"')[0] if 'class="getresult"' in blk else ''
        rnd = re.search(r'result-round"><b>(\d+)</b>', res)
        tm = re.search(r'result-time">([\d:]+)<', res)
        typ = re.search(r'result-type">\s*<span class="[^"]*">([^<]*)<', res)
        det = re.search(r'result-method">([^<]*)<', res)
        kind = strip(typ.group(1)) if typ else ''
        meth = KIND.get(kind, kind)
        if det and strip(det.group(1)).lstrip('※'):
            meth += '（' + strip(det.group(1)).lstrip('※') + '）'
        if not meth:
            continue   # 結果がまだ載っていない
        win = ''
        if g1 and not g2:
            win = '2'
        elif g2 and not g1:
            win = '1'
        if g1 and g2:
            win = ''   # 両方の写真が薄いときは公式の印からは決められない
        dm = re.search(r'判定\s*(\d)-(\d)', meth)
        if dm:   # 判定の数字は「赤（左）-青（右）」の順。写真の濃さより判定の数字を優先する（2026-11-29 第7試合で写真の濃さが逆だった）
            x, y = int(dm.group(1)), int(dm.group(2))
            win = '1' if x >= 2 else '2' if y >= 2 else 'draw'
        if re.search(r'ドロー|引き分け|引分|DRAW|Draw', meth):
            win = 'draw'
        if re.search(r'ノーコンテスト|無効|NC', meth):
            win = 'nc'
        if not win:   # 写真の濃さで決まらないときは、ページの下の文字の結果（「【第4試合】…」の次の行の「×名前」「〇名前」）の印を使う（52回目）
            win = text_mark(page, no.group(1) if no else '', strip(n1), strip(n2))
        t = tm.group(1) if tm else ''
        if re.match(r'^0\d:', t):
            t = t[1:]
        # オープニングファイト（見出し「【OP2】」）は本戦の第1・2試合と番号が重なるので、番号を空にする（deep.py と同じ。作業5 2027-01-01 52回目）
        op = not no and re.search(r'【\s*OP\s*\d+\s*】|オープニング', head)
        bouts.append({'match_no': None if op else (int(no.group(1)) if no else len(bouts) + 1), 'fighter1': re.sub(r'\s+', ' ', strip(n1)),
                      'fighter2': re.sub(r'\s+', ' ', strip(n2)), 'winner': win, 'method': meth,
                      'round': rnd.group(1) if rnd else '', 'time': t if rnd else '', 'weight': ' '.join(title[1:]),
                      'gym1': strip(gs[0]) if len(gs) == 2 else '', 'gym2': strip(gs[1]) if len(gs) == 2 else ''})
    return {'promotion': PROMO, 'date': date, 'name': name, 'venue': venue, 'sources': url}, bouts


def run(limit=25, dry=False):
    known = known_sources()
    idx = fetch(LIST)
    pages = []
    for u in links(idx, LIST):
        m = re.search(r'shooto-mma\.com/result/\?id=(\d+)$', u)
        if m:
            u = 'https://shooto-mma.com/result/?id=' + m.group(1)
            if u not in pages:
                pages.append(u)
    added = 0
    for u in pages[:limit]:
        if is_known(u, known) or is_known(u.replace('://', '://www.'), known):
            continue
        try:
            ev, bouts = parse(fetch(u), u)
        except Exception as e:
            print(f'[修斗] 読み取り失敗 {u}: {e}'); continue
        if not ev or not bouts:
            print(f'[修斗] 結果なし（まだ未掲載か、ページの形が変わった可能性）: {u}'); continue
        ev['event_id'] = 'a-shooto-' + re.sub(r'\D', '', ev['date']) + '-' + u.rsplit('=', 1)[-1]
        for b in bouts:
            b['event_id'] = ev['event_id']
        if not dry:
            append(ev, bouts)
        added += 1
        print(f'[修斗] 追加: {ev["date"]} {ev["name"]}（{len(bouts)}試合）')
    return added


if __name__ == '__main__':
    run()
