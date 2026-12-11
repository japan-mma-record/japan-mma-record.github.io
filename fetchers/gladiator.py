"""GLADIATOR 公式サイト（gladiator-fc.com）から、新しい大会の結果を取り込む（2026年12月12日・89回目に足した）。
大会の一覧は https://gladiator-fc.com/result/ （result/gladiator037/ のような大会ページへのリンク）。
各大会ページの
  大会名 / 「GLADIATOR 037」 / 日時 / 2026年11月15日（日） / 会場 / 176BOX
  1部 / メインイベント 第6試合 / ■GLADIATORフェザー級王座決定戦 5分3R / 〇 名前（所属） / 2R 2分24秒 KO / ✕ 名前（所属）
の形を読む（勝者が上。引き分けは △ が2つ）。1部・2部で試合の番号が1から振り直されるので、
1部の第1試合から順に通しの番号にする（これまで手で入れた大会と同じ）。MMA 以外（キック・グラップリング）・キッズの試合は取り込まない。
これまでの大会は手で data/core に入れてあり、2026年12月1日より後の大会だけを取り込む。
"""
import os, re, html as _html
from common import fetch, text_lines, known_sources, is_known, append, is_out_of_scope, read_tsv, DATA

PROMO = 'gladiator'
LIST = 'https://gladiator-fc.com/result/'
SINCE = '2026-12-01'
SUB = re.compile(r'RNC|十字|チョーク|アームバー|アームロック|ロック|絞|固め|スリーパー|三角|ギロチン|ホールド|ヒール|キムラ|アンクル|クラッチ|タップ')
WIN, LOSE, DRAW = '〇○◯', '✕×', '△'


def event_links(page):
    out = []
    for u in re.findall(r'href="(https://gladiator-fc\.com/result/([a-z0-9\-]+)/)"', page):
        if u[1] != 'feed' and u[0] not in out:
            out.append(u[0])
    return out


def method_of(s):
    s = re.sub(r'\s+', ' ', s.strip())
    m = re.match(r'^判定\s*(\d)\s*[-‐－−]\s*(\d)', s)
    if m:
        a, b = sorted([int(m.group(1)), int(m.group(2))], reverse=True)
        return '', '', f'判定{a}-{b}'
    m = re.match(r'^(\d)\s*R\s*(?:(\d+)\s*分\s*(\d+)\s*秒|(\d+)\s*秒)?\s*(.*)$', s)
    if not m:
        return '', '', s
    rnd = m.group(1)
    tm = f'{int(m.group(2))}:{int(m.group(3)):02d}' if m.group(2) is not None else (f'0:{int(m.group(4)):02d}' if m.group(4) is not None else '')
    kind = m.group(5).strip()
    if not kind or re.match(r'^T?KO', kind):
        return rnd, tm, kind
    return rnd, tm, (f'一本（{kind}）' if SUB.search(kind) else kind)


def _fighter(L, i):
    """「〇 名前（所属）」の行（所属が次の行に折り返していることもある）→ (印, 名前, 所属, 次の行の番号)"""
    l = L[i]
    mark = l[0]
    body = l[1:].strip()
    nxt = i + 1
    if '（' not in body and '(' not in body and nxt < len(L) and re.match(r'^[（(]', L[nxt]):
        body += L[nxt]
        nxt += 1
    m = re.match(r'^(.*?)\s*[（(](.*)[)）]\s*$', body)
    name, gym = (m.group(1).strip(), m.group(2).strip()) if m else (body.strip(), '')
    return mark, name, gym, nxt


def parse(lines, url):
    L = [l for l in lines if l]
    date = venue = name = ''
    for k, l in enumerate(L):
        if not date and l == '日時' and k + 1 < len(L) and (m := re.match(r'(\d{4})年(\d{1,2})月(\d{1,2})日', L[k + 1])):
            date = f'{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}'
        if not venue and l == '会場' and k + 1 < len(L):
            venue = L[k + 1]
    m = re.match(r'^(.*?)\s*\|\s*GLADIATOR', L[0]) if L else None
    name = m.group(1).strip() if m else ''
    if not date or not name:
        return None, []
    parts = [[]]
    k = 0
    while k < len(L):
        l = L[k]
        if re.fullmatch(r'\d部', l) and parts[-1]:
            parts.append([])
        h = re.search(r'第\s*(\d+)\s*試合$', l)
        st = next((j for j in range(k + 1, min(k + 5, len(L))) if L[j][:1] in WIN + DRAW), None) if h else None
        if h and st and st > k + 1 and not any(re.search(r'第\s*\d+\s*試合$', x) for x in L[k + 1:st]):
            label = ' '.join(x.lstrip('■').strip() for x in L[k + 1:st])   # 「■GLADIATORストロー級 5分3R」「次期タイトル戦決定戦」（■ が無いこともある）
            mk1, a, ga, j = _fighter(L, st)
            res = L[j] if j < len(L) else ''
            if j + 1 < len(L) and L[j + 1][:1] in LOSE + DRAW:
                mk2, b, gb, j2 = _fighter(L, j + 1)
                if mk1 in WIN and mk2 in LOSE:
                    w = '1'
                elif mk1 in DRAW and mk2 in DRAW:
                    w = 'draw'
                else:
                    w = ''
                if w and not is_out_of_scope(label):
                    rnd, tm, mth = method_of(res) if w == '1' else ('', '', '引き分け' + (f'（{res.strip()}）' if res.strip().startswith('判定') else ''))
                    parts[-1].append({'no': int(h.group(1)), 'fighter1': a, 'fighter2': b, 'winner': w, 'method': mth, 'round': rnd, 'time': tm,
                                      'weight': label, 'gym1': ga, 'gym2': gb})
                k = j2
                continue
        k += 1
    bouts, off = [], 0
    for p in parts:
        if not p:
            continue
        top = max(x['no'] for x in p)
        for x in sorted(p, key=lambda x: x['no']):
            x['match_no'] = off + x.pop('no')
            bouts.append(x)
        off += top
    return {'promotion': PROMO, 'date': date, 'name': name, 'venue': venue, 'sources': url}, bouts


def run(dry=False):
    known = known_sources()
    kd = {r.get('date') for r in read_tsv(os.path.join(DATA, 'core', 'events.tsv')) if r.get('promotion') == PROMO}
    added = 0
    for u in event_links(fetch(LIST))[-4:]:   # 一覧は古い順。新しい4大会だけ見る（古い大会は手で入れてある）
        if is_known(u, known):
            continue
        ev, bouts = parse(text_lines(fetch(u)), u)
        if not ev or not bouts or ev['date'] < SINCE or ev['date'] in kd:
            continue
        ev['event_id'] = 'a-gladiator-' + ev['date'].replace('-', '') + '-' + re.sub(r'[^0-9a-z]', '', u.rstrip('/').split('/')[-1])[:20]
        for b in bouts:
            b['event_id'] = ev['event_id']
        if not dry:
            append(ev, bouts)
        added += 1
        print(f'[GLADIATOR] 追加: {ev["date"]} {ev["name"]}（{len(bouts)}試合）')
    return added
