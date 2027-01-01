"""DEEP公式サイト（deep2001.com）の試合結果から、新しい大会を取り込む。
一覧: https://www.deep2001.com/result/  各大会ページの【試合結果】の部分を読む。
"""
import re
from common import fetch, text_lines, links, known_sources, is_known, append, is_out_of_scope, sub_head

PROMO = 'deep'
LIST = 'https://www.deep2001.com/result/'
HEAD = re.compile(r'第\s*(\d+)\s*試合\s*(.*)$')
# 「セミファイナルファイナル DEEPフェザー級 5分3R」のように試合の番号が書かれていない見出し（DEEP TOKYO IMPACT 2026 6th ROUND。106回目）。番号は上の試合の番号から1引く
HEADL = re.compile(r'^(?:ダブル|トリプル)?(?:メインイベント|セミファイナル|コーメインイベント)\S*\s*()(.*)$')
# 「DEEPフェザー級 5分2R」だけで「第N試合」の無い見出し（DEEP OSAKA IMPACT 2026 6th ROUND の第1〜3試合。作業11 2026-12-27）
HEADW = re.compile(r'^()((?:DEEP|DEEP JEWELS)\s*\S*級.*\d+R.*)$')
MARK = '○●△×'


def clean_name(s):
    return re.split(r'[（(]', s, maxsplit=1)[0].strip()


def gym_of(s):
    """「○大成（Battle-Box）」の（ ）の中の所属"""
    m = re.search(r'[（(](.+)[）)]\s*$', s)
    return m.group(1).strip() if m else ''


def norm_mark(l):
    # 勝ちの印は「○」のほかに「￮」（半角の丸）「〇」「◯」が使われることがある（DEEP 134 は「￮」）
    # 負けの印に「⚫︎」（黒い大きな丸＋字形の選び）が使われることがある（DEEP OSAKA IMPACT 2026 6th ROUND。作業11 2026-12-27）
    if l[:1] == '⚫':
        return '●' + l[1:].lstrip('\ufe0e\ufe0f')
    return '○' + l[1:] if l[:1] in '￮〇◯' else l


def parse(lines, url):
    lines = [norm_mark(l) for l in lines if l]
    if not lines:
        return None, []
    if '【試合結果】' not in lines:
        # 見出しの【試合結果】が無く、大会名・日付の行のすぐ下に結果が並ぶ形（DEEP OSAKA IMPACT 2026 6th ROUND。作業11 2026-12-27）
        k = next((k for k in range(1, min(len(lines), 60)) if re.match(r'^\d{4}年\d{1,2}月\d{1,2}日(?:[（(][^）)]*[）)])?\s*.*$', lines[k])
                  and any(HEAD.search(x) for x in lines[k + 1:k + 4]) and not lines[k + 1].startswith('に')), None)
        if k is None:
            return None, []
        lines = lines[:k + 1] + ['【試合結果】'] + lines[k + 1:]
    top = lines.index('【試合結果】')
    name = date = venue = ''
    for k in range(top - 1, max(-1, top - 6), -1):
        m = re.match(r'^(\d{4})年(\d{1,2})月(\d{1,2})日(?:[（(][^）)]*[）)])?\s*(.*)$', lines[k])
        if m:
            date = f'{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}'
            venue = m.group(4).strip()
            venue = re.sub(r'^に(?=\S{2,})', '', re.sub(r'にて.*$', '', venue))   # 「…日（月）にニューピアホールにて」の形
            name = lines[k - 1] if k else ''
            break
    if not date:
        return None, []
    ls = lines[lines.index('【試合結果】') + 1:]
    bouts, i = [], 0
    while i < len(ls):
        h = HEAD.search(ls[i]) or ((HEADL.match(ls[i]) or HEADW.match(ls[i])) if i + 2 < len(ls) and ls[i + 1][:1] in MARK + '〇' and ls[i + 2][:1] in MARK + '〇' else None)
        if not h:
            # 【中止対戦カード】の下にオープニングファイトの結果が続く形があるので、中止の見出しでは止めない（DEEP OSAKA IMPACT 2026 7th ROUND。作業11 2026-12-27）
            if (ls[i].startswith('【') and '中止' not in ls[i]) or re.match(r'^\d{4}年\d{1,2}月', ls[i]):
                break
            i += 1
            continue
        if i + 2 >= len(ls):
            i += 1
            continue
        if not ls[i + 1][:1] in MARK or not ls[i + 2][:1] in MARK:
            # ノーコンテストの試合は両者に○●の印が付かないので、結果の行で見分ける（DEEP TOKYO IMPACT 2026 5th ROUND の第4試合）
            nc_res = ls[i + 3] if i + 3 < len(ls) else ''
            if (ls[i + 1][:1] in MARK or ls[i + 2][:1] in MARK or HEAD.search(ls[i + 1]) or HEAD.search(ls[i + 2])
                    or not re.search(r'ノーコンテスト|無効試合', nc_res)):
                i += 1
                continue
            ls[i + 1], ls[i + 2] = '－' + ls[i + 1], '－' + ls[i + 2]
        a, b = ls[i + 1], ls[i + 2]
        res = ls[i + 3] if i + 3 < len(ls) and not HEAD.search(ls[i + 3]) else ''
        i += 4 if res else 3
        if is_out_of_scope(ls[i - (4 if res else 3)]):
            continue
        win = '1' if a[0] == '○' else '2' if b[0] == '○' else 'draw' if a[0] == b[0] == '△' else ''
        rnd = tm = ''
        meth = res
        m = re.match(r'^(\d+)R\s*(\d+)[’\'′:](\d+)[”"″]?\s*(.*)$', res)
        if m:
            rnd, tm, meth = m.group(1), f'{int(m.group(2))}:{m.group(3)}', m.group(4).strip()
        # 「2R 4分42秒 リアネイキッドチョーク」「1R 57秒 TKO」の形（DEEP TOKYO IMPACT 2026 6th ROUND。作業5 2026-12-23）
        m = None if rnd else re.match(r'^(\d+)R\s*(?:(\d+)分\s*)?(\d+)秒\s*(.*)$', res)
        if m:
            rnd, tm, meth = m.group(1), f'{int(m.group(2) or 0)}:{int(m.group(3)):02d}', m.group(4).strip()
        sc = re.match(r'^(.*判定)\s*(\d)\s*-\s*(\d)(.*)$', meth)
        if sc:   # 判定の数字は勝った選手の側を先にそろえる（「判定0-3」→「判定3-0」）
            x, y = sorted([int(sc.group(2)), int(sc.group(3))], reverse=True)
            meth = f'{sc.group(1)}{x}-{y}{sc.group(4)}'
        if re.search(r'ノーコンテスト|無効', meth):
            win = 'nc'
        meth = sub_head(meth)   # 「リアネイキッドチョーク」→「一本（RNC）」（作業5 2026-12-23）
        rule = h.group(2).strip()
        # オープニングファイト（「OP第2試合」「オープニング第1試合」）は本戦の第1・2試合と番号が重なるので、番号を空にする
        # （手で入れた大会〔data/core〕のオープニングファイトと同じ。海外の記録サイトとの結び〔bout_map〕が本戦の同じ番号の試合と取り違えていた。作業6 の知らせ。作業5 2027-01-01 52回目）
        op = bool(re.search(r'(?:OP|オープニング)\s*第\s*\d+\s*試合', ls[i - (4 if res else 3)]))
        bouts.append({'match_no': None if op else (int(h.group(1)) if h.group(1) else None), 'fighter1': clean_name(a[1:]), 'fighter2': clean_name(b[1:]),
                      'winner': win, 'method': meth, 'round': rnd, 'time': tm, 'weight': rule,
                      'gym1': gym_of(a[1:]), 'gym2': gym_of(b[1:]), '_op': op})
    for k, b in enumerate(bouts):   # 番号の無い見出しの試合：上の試合の番号から1引く（一番上なら下の試合の番号に1足す）
        if b['match_no'] is None and not b.get('_op'):
            up = next((x['match_no'] for x in reversed(bouts[:k]) if x['match_no'] and not x.get('_op')), None)
            dn = next((x['match_no'] for x in bouts[k + 1:] if x['match_no'] and not x.get('_op')), None)
            b['match_no'] = up - 1 if up else (dn + 1 if dn else len(bouts) - k)
    return {'promotion': PROMO, 'date': date, 'name': name, 'venue': venue, 'sources': url}, bouts


def run(limit=20, dry=False):
    known = known_sources()
    idx = fetch(LIST)
    seen, pages = set(), []
    for u in links(idx, LIST):
        if re.match(r'^https?://(www\.)?deep2001\.com/[^/?#.]+/?$', u) and re.search(r'deep|jewels|impact|kobudo|fight', u.rsplit('/', 2)[-2] if u.endswith('/') else u.rsplit('/', 1)[-1]) and not re.search(r'/(result|news|schedule|champ|champion|fighters?|panf|pamphlet|ticket|contact|future|past-[a-z-]+|category|tag|feed|wp-json)/?$', u):
            if u not in seen:
                seen.add(u); pages.append(u)
    added = 0
    for u in pages[:limit]:   # 一覧の上（新しい順）から見る
        if is_known(u, known):
            continue
        try:
            ev, bouts = parse(text_lines(fetch(u)), u)
        except Exception as e:
            print(f'[DEEP] 読み取り失敗 {u}: {e}'); continue
        if not ev or not bouts:
            print(f'[DEEP] 結果なし（まだ未掲載か、ページの形が変わった可能性）: {u}'); continue
        slug = u.rstrip('/').rsplit('/', 1)[-1][:40]
        ev['event_id'] = 'a-deep-' + re.sub(r'\D', '', ev['date']) + '-' + re.sub(r'[^a-z0-9-]', '', slug.lower())
        for b in bouts:
            b['event_id'] = ev['event_id']
        if not dry:
            append(ev, bouts)
        added += 1
        print(f'[DEEP] 追加: {ev["date"]} {ev["name"]}（{len(bouts)}試合）')
    return added


if __name__ == '__main__':
    import sys, os, json
    if len(sys.argv) > 1 and sys.argv[1] == 'test':
        here = os.path.dirname(os.path.abspath(__file__))
        ev, bouts = parse(open(os.path.join(here, 'tests', 'deep_133.txt'), encoding='utf-8').read().split('\n'), 'https://www.deep2001.com/deep-133-impact/')
        print(json.dumps(ev, ensure_ascii=False))
        for b in bouts: print(json.dumps(b, ensure_ascii=False))
    else:
        run()
