"""新空手（NPO法人 全日本新空手道連盟）の公式ブログの「結果」の記事から、大会の入賞者と勝敗の分かる試合を自動で取り込む（作業E 19回目）。

読む所：https://ameblo.jp/shin-karatedo/entrylist.html（記事の一覧。中の JSON の entry_id・entry_title）と、題名に「結果」のある記事。
書く所：data/shinkarate/podium.tsv（入賞者。data/podium.tsv と同じ形）、data/shinkarate/events.tsv（読んだ大会の一覧。試合も入賞者も無い記事は入れない）、data/mh_shinkarate/（○×の印か「勝利」で勝敗が分かる試合だけ）。
  2021年3月までの公式サイト（shinkarate.net/record、1990年〜）の分は手で一度だけ入れた（同じ podium.tsv。source_url が shinkarate.net の行）。同じ日の大会がもうあれば記事の分は入れない。
記事の形：「K-4ルーキー小学3・4年生部」のような区分の行のあとに「優勝 名前（所属）」「準優勝 …」「第三位 …」。「王者」は優勝。敢闘賞は順位ではないので入れない。
  「ワンマッチ勝利者」は勝った選手の名前だけで相手が分からないので、試合として入れない。
日付：題名の月日と、記事を書いた日の年（本文の年は書き間違いがある）。

使い方: python3 fetchers/shinkarate.py          一覧の新しい1ページから、まだ読んでいない記事だけ
        python3 fetchers/shinkarate.py フォルダ   保存した記事（…entry_番号….html）を全部
"""
import csv
import datetime
import glob
import html
import os
import re
import sys
import unicodedata
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'shinkarate')
MH = os.path.join(ROOT, 'data', 'mh_shinkarate')
BLOG = 'https://ameblo.jp/shin-karatedo/'
PKEY = 'shinkarate'
POH = 'promotion date event_name_ja division place name_ja name_en team source_url venue entrants'.split()
EVH = 'sb_id date name venue url'.split()
BTH = 'sb_id match_no label title fighter1 gym1 fighter2 gym2 winner method round time video rule'.split()
VEN = [('ひがしんアリーナ', '東京・墨田区総合体育館（武道場）'), ('墨田区総合体育館', '東京・墨田区総合体育館（武道場）'), ('サウス東京', '東京・ゴールドジムサウス東京アネックス'), ('住吉武道館', '大阪・住吉武道館'), ('武徳殿', '京都・京都市武道センター（旧武徳殿）'),
       ('京都市武道センター', '京都・京都市武道センター（旧武徳殿）'), ('あすてらす', '福岡・小郡市総合保健福祉センター あすてらす'), ('小郡市体育館', '福岡・小郡市体育館（武道場）'), ('諫早市中央体育館', '長崎・諫早市中央体育館'),
       ('グリーンアリーナ神戸', '兵庫・グリーンアリーナ神戸（サブアリーナ）'), ('176BOX', '大阪・176BOX'), ('新宿FACE', '東京・新宿FACE'), ('さいたまスーパーアリーナ', '埼玉・さいたまスーパーアリーナ（コミュニティアリーナ）'),
       ('東京武道館', '東京・東京武道館'), ('アーネスト・ホーストジム', '愛知・アーネスト・ホーストジムJAPAN'), ('ディファ有明', '東京・ディファ有明')]
RANK = {'優勝': 1, '王者': 1, '準優勝': 2, '第三位': 3, '第3位': 3, '3位': 3, '三位': 3}
# 題名だけでは大会名・会場が分からない記事（記事の本文・同じ日の別の記事で確かめた）
FIX = {12688040650: ('新空手×Stand upアマチュアin OSAKA Vol.2', ''), 12656707155: ('新空手×Stand upアマチュアin OSAKA', '大阪・住吉武道館'), 12436626505: ('全日本グランプリ北信越地区予選会', '新潟・亀田総合体育館 アスパーク亀田')}


def nfkc(s):
    return unicodedata.normalize('NFKC', s.replace('～', '〜')).replace('−', '-').replace('–', '-').replace('‐', '-').replace('ド―ジョー', 'ドージョー')


def lines(t):
    t = re.sub(r'(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->', '', t)
    t = re.sub(r'(?i)<br[^>]*>|</p>|</div>|</tr>|</li>|</h\d>', '\n', t)
    t = html.unescape(re.sub(r'<[^>]+>', '', t))
    out = []
    for x in t.split('\n'):
        x = re.sub(r'\s+', ' ', re.sub(r'[\U0001F300-\U0001FAFF☀-⛿✀-➿︎️‍​]', '☆' if re.search('JAPAN CUP', x) else '', nfkc(x))).strip()
        if x:
            out.append(x)
    return out


def person(s):
    """「名前（所属）」→（名前, 所属）。読めなければ None"""
    s = re.sub(r'\s*※.*$', '', s.replace('※', '')).strip()
    m = re.match(r'^[・:]?\s*([^()]{2,24}?)\s*\(\s*(.*?)\s*\)?\s*\)?$', s)
    if m:
        n, g = m[1], m[2]
    else:
        m = re.match(r'^[・:]?\s*([^()\d:]{2,16})$', s)
        if not m:
            return None
        n, g = m[1], ''
    n = re.sub(r'\s+', ' ', n).strip()
    if re.search(r'[\d:]|該当|なし$|VS', n) or not n:
        return None
    return n, g.replace('(', '（').replace(')', '）') + ('）' if g.count('(') > g.count(')') else '')


SECW = re.compile(r'(新空手道?|Stand ?up|JAPAN ?CUP|RIZIN杯|K-[234]|ジュニア|全日本GP|グランプリ|GP|Championship|チャンピオンシップ|王座決定戦|ルーキー|ビギナー|エキスパート|マスターズ|新人王決定戦|特別|選抜)', re.I)
CLASS = re.compile(r'級|\d\s*[・〜,]?\s*\d*\s*年生|中学|高校|幼年|一般|女子|kg|クラス|生部|壮年|シニア|無差別|以下|以上')
OFF = re.compile(r'ワンマッチ|勝利者|特別賞|予選通過|推薦選手|MVP|最優秀|^.{0,8}賞$|ラウンド制マッチ')


def clean_cls(c):
    c = re.sub(r'^[^\w(-]+|[^\w)]+$', '', c)
    c = re.sub(r'(選抜|選考)?トーナメント', ' ', c)
    c = re.sub(r'入賞者|特別賞', ' ', c)
    c = re.sub(r'([KG])\s*-?\s*([234])\s*', r'\1-\2 ', c)
    c = re.sub(r'(ルーキー|ビギナー|エキスパート|Championship|[ABC]クラス)(?=\S)', r'\1 ', c)
    c = re.sub(r'(K-[234]) (ルーキー|ビギナー|エキスパート|マスターズ|グランプリ|GP)\s*', lambda m: m[1] + m[2] + ' ', c)
    return re.sub(r'\s+', ' ', c).strip(' ・<>〈〉【】◇◆')


def parse(t):
    """記事の HTML → (日付, 大会名, 会場, [(区分, 順位, 名前, 所属)], [試合])"""
    ti = re.search(r'"headline":"((?:[^"\\]|\\.)*)"', t) or re.search(r'<title[^>]*>(.*?)(?: \| [^|<]*)?</title>', t)
    title = re.sub(r'\s+', ' ', nfkc(html.unescape(ti[1]).replace('\\u002F', '/').replace('\\"', '"')) if ti else '').strip()
    dt = re.search(r'(?:datePublished|entry_created_datetime)"\s*:\s*"(\d{4})-(\d\d)-(\d\d)', t)
    posted = datetime.date(int(dt[1]), int(dt[2]), int(dt[3])) if dt else None
    b = re.search(r'(?s)<div[^>]*(?:id="entryBody"|class="[^"]*skin-entryBody)[^>]*>(.*?)(?:<div[^>]*class="[^"]*skin-entryFooter|<div[^>]*id="entryBottom|<footer)', t)
    ls = lines(b[1] if b else '')
    return parse_text(title, posted, ls)


def parse_text(title, posted, ls):
    """題名・記事の日・本文の行 → (日付, 大会名, 会場, 入賞者, 試合)。standup_ama.py も使う"""
    d = None
    md = re.search(r'(?:^|\D)(\d{1,2})\s*[/・.]\s*(\d{1,2})(?!\d)', title)
    body = ' '.join(ls[:12])
    bd = re.search(r'(20\d\d)\s*[年/.]?\s*(\d{1,2})\s*[月/.]\s*(\d{1,2})', body)
    bd2 = re.search(r'(?<!\d)(\d{1,2})\s*[月/.]\s*(\d{1,2})', body)
    for x, y in [(md, 1), (bd, 2), (bd2, 1)]:
        if x and posted and 1 <= int(x[y]) <= 12 and 1 <= int(x[y + 1]) <= 31:
            for yr in (posted.year, posted.year - 1):
                try:
                    c = datetime.date(yr, int(x[y]), int(x[y + 1]))
                except ValueError:
                    continue
                if 0 <= (posted - c).days <= 60:
                    d = c.isoformat()
                    break
        if d:
            break
    name = re.sub(r'^[^\w(「]*(?:\d{4}年\s*)?\d{1,2}\s*[/・.月]\s*\d{1,2}日?\s*(?:\([^)]*\))?\s*(?:東京武道館\s*)?', '', title)
    name = re.sub(r'^「([^「」]+)」\s*(?=$|結果|大会記録)', r'\1 ', name)
    name = re.sub(r'^[(（][^)）]*[)）]\s*', '', name) if re.match(r'^[(（][日月火水木金土祝・]+[)）]', name) else name
    name = re.sub(r'\s*(大会)?\s*(結果|大会記録版).*$', lambda m: '大会' if m[1] and not re.search('大会$', name[:m.start()]) else '', name).strip(' 「」')
    if name.count('「') > name.count('」'):
        name += '」'
    name = re.sub(r'\s+', ' ', name)
    name = re.sub(r'(Stand up)\s*(アマチュア)\s*in\s*', r'\1\2in', name)
    name = re.sub(r'^(第\d+回)\s+', r'\1', name)
    name = re.sub(r'(アマチュアin[^\s大]+|JAPAN CUP ?\d{4})\s*大会$', r'\1', name)
    ven = next((v for k, v in VEN if k in ' '.join(ls[:25])), '') or next((v for k, v in VEN if k in title), '')
    pod, bouts = [], []
    sec, cls, on = '', '', True
    cur = None
    for i, x in enumerate(ls):
        x0 = re.sub(r'^[☆◇◆■□♦・○▼▪●\s]+', '', x) if not re.match(r'^[○×〇◯✕]\s*\S+.*\(', x) else x
        # ○×の試合：「第1試合 区分」「× 名前(所属)」「【 判定 】」「○ 名前(所属)」
        m = re.match(r'^第?\s*(\d+)\s*試合\s*(.*)$', x0)
        if m:
            cur = {'no': m[1], 'cls': m[2], 'f': [], 'm': '', 'w': None}
            bouts.append(cur)
            continue
        if cur is not None:
            m = re.match(r'^([○×〇◯✕])\s*(.+)$', x)
            if m and person(m[2]):
                cur['f'].append((m[1] in '○〇◯',) + person(m[2]))
                continue
            m = re.match(r'^【\s*(.+?)\s*】$', x)
            if m and len(cur['f']) == 1 and not re.search('部|結果', m[1]):
                cur['m'] = m[1]
                continue
            m = re.match(r'^(.+?)\s*VS\s*(.+)$', x)
            if m and not cur['f'] and i + 1 < len(ls):
                g = re.findall(r'\(([^()]*)\)', ls[i + 1]) + ['', '']
                cur['f'] = [(None, re.sub(r'\s+', ' ', m[1]).strip(), g[0]), (None, re.sub(r'\s+', ' ', m[2]).strip(), g[1])]
                continue
            m = re.match(r'^勝利\s*[☆:]*\s*(.+)$', x)
            if m and len(cur['f']) == 2:
                w = [k for k, f in enumerate(cur['f']) if f[1].replace(' ', '') == m[1].replace(' ', '')]
                if len(w) == 1:
                    cur['f'] = [(k == w[0],) + f[1:] for k, f in enumerate(cur['f'])]
                cur = None
                continue
            if not cur['f'] and not cur['cls']:
                cur['cls'] = x0
                continue
            if len(cur['f']) == 2 and not re.match(r'^[(【]', x):
                cur = None
            elif not cur['f']:
                continue
        m = re.match(r'^(準優勝|優勝|王者|第[三3]位|[三3]位|敢闘賞)\s*[:：]?\s*(.*)$', x0)
        if m:
            if m[1] == '敢闘賞' or not on:
                continue
            p = person(m[2]) if m[2] else None
            if p and cls:
                pod.append((cls, RANK[m[1]], p[0], p[1]))
            elif m[2]:
                print('読めない入賞', d, cls, x0)
            continue
        if re.search(r'勝ち|[^(]*\(.+\)\s*(T?KO|1本)?$', x0) and not CLASS.search(re.sub(r'\(.*', '', x0)):
            continue   # ワンマッチの勝った選手の行
        if OFF.search(x0):
            on = False
            if not re.search('トーナメント', x0):
                continue
        if len(x0) < 45 and (CLASS.search(x0) or 'トーナメント' in x0 or re.search(r'^.{0,3}K-[234]', x0)):
            on = not re.search('ワンマッチ|勝利者|通過', x0)
            c = clean_cls(x0)
            if re.search(r'級|年生|中学|幼年|一般|女子|kg|クラス|生部|無差別', x0, re.I) and not re.match(r'^.{0,12}クラス$', x0) or re.search(r'\d', re.sub(r'K-\d', '', x0)):
                s = sec
                if re.search(r'K-[234]|新空手|Stand ?up|[ABC]クラス|JAPAN ?CUP|RIZIN杯', c, re.I):
                    s = 'Stand up' if re.match(r'(チャレンジ)?[ABC]クラス', c) else ''
                cls = (s + ' ' + c).strip()
            else:
                sec, cls = c, ''
    bs = []
    for c in bouts:
        if len(c['f']) == 2 and {c['f'][0][0], c['f'][1][0]} == {True, False}:
            w = 0 if c['f'][0][0] else 1
            bs.append((c['no'], clean_cls(c['cls']), c['f'][w], c['f'][1 - w], {'一本勝ち': '一本', '1本勝ち': '一本'}.get(c['m'], c['m'])))
        elif c['f']:
            print('読めない試合', d, c)
    return d, name, ven, pod, bs


def read(p, h):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as f:
        return [dict(zip(h, r + [''] * len(h))) for r in list(csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE))[1:]]


def write(p, h, rows):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8', newline='') as f:
        f.write('\t'.join(h) + '\n')
        for r in rows:
            f.write('\t'.join(str(r.get(k, '') or '').replace('\t', ' ') for k in h) + '\n')


def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0'}), timeout=60).read().decode('utf-8', 'replace')


def main():
    evs = read(os.path.join(OUT, 'events.tsv'), EVH)
    pod = read(os.path.join(OUT, 'podium.tsv'), POH)
    mev, mbt = read(os.path.join(MH, 'events.tsv'), EVH), read(os.path.join(MH, 'bouts.tsv'), BTH)
    seen = {e['url'] for e in evs}
    if len(sys.argv) > 1:
        src = sorted((int(re.search(r'entry_(\d+)', f)[1]), open(f, encoding='utf-8', errors='replace').read()) for f in glob.glob(os.path.join(sys.argv[1], '*entry_*.html')))
    else:
        t = get(BLOG + 'entrylist.html')
        ids = {}
        for m in re.finditer(r'"entry_id":(\d+)[^{}]*?"entry_title":"((?:[^"\\]|\\.)*)"', t):
            ids[int(m[1])] = m[2]
        print('記事の一覧', len(ids))
        if not ids:
            raise SystemExit('記事の一覧が読めない')
        src = [(i, get(f'{BLOG}entry-{i}.html')) for i, ti in sorted(ids.items()) if '結果' in ti and '入賞者' not in ti and f'{BLOG}entry-{i}.html' not in seen]
    n = 0
    for i, t in src:
        u = f'{BLOG}entry-{i}.html'
        if u in seen:
            continue
        d, name, ven, ps, bs = parse(t)
        if i in FIX:
            name, ven = FIX[i][0] or name, FIX[i][1] or ven
        if not d or '入賞者' in name or not (ps or bs):
            print('入れない', i, d, name)
            continue
        same = [e for e in evs if e['date'] == d and (not e['url'].startswith(BLOG) or e['name'] == name)]
        if same:
            print('同じ日の大会がもうある', i, d, name, '／', same[0]['name'])
            continue
        n += 1
        evs.append({'sb_id': str(i), 'date': d, 'name': name, 'venue': ven, 'url': u})
        done = set()
        for c, r, nm, g in ps:
            if (c, nm) in done:
                continue
            done.add((c, nm))
            pod.append({'promotion': PKEY, 'date': d, 'event_name_ja': name, 'division': c, 'place': r, 'name_ja': nm, 'team': g, 'source_url': u, 'venue': ven})
        if bs:
            mev.append({'sb_id': str(i), 'date': d, 'name': name, 'venue': ven, 'url': u})
            for k, (no, c, a, b, m) in enumerate(bs, 1):
                mbt.append({'sb_id': str(i), 'match_no': k, 'label': c, 'fighter1': a[1], 'gym1': a[2], 'fighter2': b[1], 'gym2': b[2], 'winner': '1', 'method': m, 'rule': 'キック'})
        print('入れた', i, d, name, ven, '入賞', len(done), '試合', len(bs))
    if n:
        evs.sort(key=lambda e: (e['date'], e['sb_id']))
        pod.sort(key=lambda r: r['date'])
        write(os.path.join(OUT, 'events.tsv'), EVH, evs)
        write(os.path.join(OUT, 'podium.tsv'), POH, pod)
        write(os.path.join(MH, 'events.tsv'), EVH, mev)
        write(os.path.join(MH, 'bouts.tsv'), BTH, mbt)
    print('足した大会', n)


if __name__ == '__main__':
    main()
