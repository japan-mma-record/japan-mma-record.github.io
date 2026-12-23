"""Fighting NEXUS 公式サイト（fighting-nexus.net）から、新しい大会の結果を取り込む（2026年12月12日・89回目に足した）。
大会の一覧は https://fighting-nexus.net/result.php（「開催日 2026.11.14 SAT」・大会名・会場の並んだカード）を使い、
各大会ページ（event.php?id=…）の試合を読む。ページの試合は2つの形がある。
  プロの大会：第N試合 / （肩書き）/ NEXUS MMA 5分2R（延長1R）バンタム級61.2kg契約 / 名前 / 所属 / VS / 名前 / 所属 / 赤○ 判定3-0
              勝者は「赤」＝上（先）に書かれた選手、「青」＝下の選手。決まり手は「（2R2分39秒三角絞め）」の形。
  アマチュアの大会（NexusSPROUT）：第N試合 / バンタム級 61.2kg契約 / 名前 / 所属 / VS / 名前 / 所属 / 名前 ◯ / 名前 ✕ / (1R 2:54 TKO)
MMA の試合だけを取り込む（「NEXUS KICK」などキックの試合、キッズ・ジュニアの試合は取り込まない。common.is_out_of_scope）。
アマチュアの大会で試合ごとのルールが書かれていないとき、大会のルールが MMA だけのときに限って取り込む（キックもある大会は取り込まない）。
これまでの大会は手で data/core に入れてあり、出典の URL が同じ大会と、data/core に同じ日の NEXUS の大会があるときは取り込まない。
"""
import os, re, html as _html
from common import fetch, text_lines, known_sources, is_known, append, is_out_of_scope, read_tsv, DATA

PROMO = 'nexus'
BASE = 'https://fighting-nexus.net/'
LIST = BASE + 'result.php'
SINCE = '2026-12-01'   # これより前の大会は手で入れてある（入れていないのは、わざと入れなかった大会・ほかの団体の名前で入っている大会）ので取り込まない

SUB = re.compile(r'RNC|十字|チョーク|アームバー|アームロック|ロック|絞|固め|スリーパー|三角|ギロチン|ホールド|ヒール|キムラ|アンクル|クラッチ|タップ')


def event_list(page):
    """result.php の大会カード → [(URL, 日付 YYYY-MM-DD, 大会名, 会場)]"""
    out = []
    for m in re.finditer(r'<article class="result-event-card[^"]*"(.*?)</article>', page, flags=re.S):
        blk = m.group(1)
        u = re.search(r'href="(event\.php\?id=[^"]+)"', blk)
        d = re.search(r'開催日\s*(\d{4})\.(\d{1,2})\.(\d{1,2})', blk)
        n = re.search(r'<h2>\s*<a[^>]*>(.*?)</a>', blk, flags=re.S)
        v = re.search(r'<p>(.*?)</p>', blk, flags=re.S)
        if not (u and d and n):
            continue
        venue = re.sub(r'\s*\d+\s*試合登録\s*$', '', _html.unescape(re.sub(r'<[^>]+>', '', v.group(1))).strip()) if v else ''
        out.append((BASE + _html.unescape(u.group(1)), f'{d.group(1)}-{int(d.group(2)):02d}-{int(d.group(3)):02d}',
                    _html.unescape(re.sub(r'<[^>]+>', '', n.group(1))).strip(), venue))
    return out


def method_of(s):
    """「判定3-0」「3-0」「2R2分39秒三角絞め」「1R17秒TKO」「1R 2:54 TKO」→ (R, 時間, 決まり手)"""
    s = re.sub(r'\)\s*R\s*[:：].*$', ')', s.strip())   # 「(判定3-0)R:出口」のレフェリー名
    s = s.strip().strip('()（）').strip()
    m = re.match(r'^延長\s*R\s*(.*)$', s)   # 「延長R 判定2-1」（5分2R＋延長1R の延長ラウンド＝3R。作業5 2026-12-24）
    if m:
        r0, t0, k0 = method_of(m.group(1))
        return (r0 or '3'), t0, k0
    m = re.match(r'^(?:判定\s*)?(\d)\s*[-‐－]\s*(\d)$', s)
    if m:
        a, b = sorted([int(m.group(1)), int(m.group(2))], reverse=True)
        return '', '', f'判定{a}-{b}'
    m = re.match(r'^(\d)\s*R\s*(?:(\d+)\s*分\s*(\d+)\s*秒|(\d+)\s*秒|(\d+):(\d\d))?\s*(.*)$', s)
    if not m:
        return '', '', s
    rnd = m.group(1)
    if m.group(2) is not None:
        tm = f'{int(m.group(2))}:{int(m.group(3)):02d}'
    elif m.group(4) is not None:
        tm = f'0:{int(m.group(4)):02d}'
    elif m.group(5) is not None:
        tm = f'{int(m.group(5))}:{m.group(6)}'
    else:
        tm = ''
    kind = m.group(7).strip()
    if re.match(r'^T?KO', kind) or not kind:
        return rnd, tm, kind
    if SUB.search(kind):
        return rnd, tm, f'一本（{kind}）'
    return rnd, tm, kind


def parse(lines, url, mma_only_event=None):
    """大会ページの行 → 試合の一覧（event は run() で作る）。mma_only_event: ページのルールが MMA だけか（None ならページから決める）"""
    L = [l for l in lines if l]
    if mma_only_event is None:
        rules = ' '.join(L[:L.index('Fight Result')] if 'Fight Result' in L else L[:200])
        mma_only_event = bool(re.search(r'MMA', rules)) and not re.search(r'(?i)KICK|キック', rules)
    HEAD = re.compile(r'^第\s*([0-9０-９]+)\s*試合\s*(.*)$')   # 「第１８試合トリプルメインイベント第3試合」のように見出しと肩書きが1行のことがある
    heads = [k for k, l in enumerate(L) if HEAD.match(l)]
    bouts = []
    for i, k in enumerate(heads):
        end = heads[i + 1] if i + 1 < len(heads) else min(k + 14, len(L))
        blk = L[k + 1:end]
        if 'VS' not in blk:
            continue
        v = blk.index('VS')
        if v < 2 or v + 3 >= len(blk):
            continue
        a, ga, b, gb = blk[v - 2], blk[v - 1], blk[v + 1], blk[v + 2]
        # 結果のページで名前の後ろに計量の体重「郡司竜成 61.1kg」が付くようになった（NEXUS 46。作業5 2026-12-24）
        a, b = (re.sub(r'\s+\d+(?:\.\d+)?\s*kg$', '', x).strip() for x in (a, b))
        label = ' '.join([HEAD.match(L[k]).group(2)] + blk[:v - 2]).strip()
        res = blk[v + 3].replace('−', '-').replace('－', '-')
        if not label or is_out_of_scope(label) or re.search(r'(?i)junior|kids', label):
            continue
        if not re.search(r'MMA|総合', label) and not mma_only_event:
            continue   # ルールが書かれていない試合は、大会のルールが MMA だけのときだけ
        if re.search(r'中止|延期|無効試合|ノーコンテスト', res):
            continue
        w = ''
        meth_src = ''
        m = re.match(r'^(赤|青)\s*[○◯〇]\s*(.*)$', res)
        if m:
            w = '1' if m.group(1) == '赤' else '2'
            meth_src = m.group(2)
        else:
            m = re.match(r'^(.+?)\s*([◯○〇✕×])\s*/\s*(.+?)\s*([◯○〇✕×])\s*(?:/\s*(.*))?$', res)
            if m:
                n1, s1, n2, s2 = m.group(1).strip(), m.group(2), m.group(3).strip(), m.group(4)
                win = n1 if s1 in '◯○〇' and s2 in '✕×' else n2 if s2 in '◯○〇' and s1 in '✕×' else ''
                w = '1' if win == a else '2' if win == b else ''
                meth_src = m.group(5) or ''
            elif re.search(r'引き分け|ドロー', res):
                w = 'draw'
                meth_src = res
        if not w:
            continue   # 勝者が読み取れないときは推測せず取り込まない
        rnd, tm, mth = method_of(meth_src) if w != 'draw' else ('', '', '引き分け' + (f'（{m2.group(0)}）' if (m2 := re.search(r'判定\s*\d-\d', res)) else ''))
        no = int(HEAD.match(L[k]).group(1).translate(str.maketrans('０１２３４５６７８９', '0123456789')))
        bouts.append({'match_no': no, 'fighter1': a, 'fighter2': b, 'winner': w, 'method': mth, 'round': rnd, 'time': tm,
                      'weight': label, 'gym1': '' if ga in ('フリー', '-', '－') else ga, 'gym2': '' if gb in ('フリー', '-', '－') else gb})
    bouts.sort(key=lambda x: x['match_no'])
    return bouts


def run(dry=False):
    known = known_sources()
    kd = {r.get('date') for r in read_tsv(os.path.join(DATA, 'core', 'events.tsv')) if r.get('promotion') == PROMO}   # 手で入れた大会と同じ日は取り込まない（自動で入れた大会は URL で見分ける）
    added = 0
    for u, date, name, venue in event_list(fetch(LIST)):
        if date < SINCE or is_known(u, known) or date in kd:
            continue
        bouts = parse(text_lines(fetch(u)), u)
        if not bouts:
            continue
        ev = {'promotion': PROMO, 'date': date, 'name': name, 'venue': venue, 'sources': u,
              'event_id': 'a-nexus-' + date.replace('-', '') + '-' + re.sub(r'[^0-9a-z]', '', u.split('id=')[-1].lower())[:20]}
        for b in bouts:
            b['event_id'] = ev['event_id']
        if not dry:
            append(ev, bouts)
        added += 1
        print(f'[NEXUS] 追加: {date} {name}（{len(bouts)}試合）')
    return added
