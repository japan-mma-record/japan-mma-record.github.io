"""格闘技用品店「ファイターズスピリッツ」の WEB マガジンの大会レポートから、ほかの出典に全試合の結果が無い西日本のキックの大会を自動で取り込む（作業E 16回目）。

読む所：https://fighters-spirits.com/magazine/archives/category/report/report_kickboxing（新しい順の一覧）と、その「20XX年X月X日○○レポート」の記事。
書く所：団体ごとに data/mh_fs_*/events.tsv・bouts.tsv（SERIES の表。mh_* と同じ形）。大会の番号は記事の番号。
読むもの：T.B.NATION CUP（大阪・大東のアマチュア）・AJKN・RKS ゴールドラッシュ・JAPAN CUP KICK・KAMINARIMON 福岡・KING（博多）・KYOKEN AMATEUR KICK・KPKB のアマ九州大会・WARDOG のジュニアの大会（総合。WARDOG-Junior Fight）。
  同じ日に同じ団体の大会がほかの取り込み（BOUTREVIEW・イーファイトなど）にもうあるものは読まない（have()。DEEP☆KICK・NEXT☆LEVEL・RISE・NJKF・KPKB のプロは、ほかの取り込みで全部入っている）。
記事の形（メインから順）：
  第11試合 AJKNスーパーライト級（-65kg）挑戦者決定戦 3分3R 延長1R ／ ×龍(WORLD TREE GYM） ／ 〇森本 現暉(猛者連 精華支部華一門） ／ 判定0-3（29-30、29-29、29-30） ／ 1ラウンドは…
  アマチュアは「Aクラス（2分2R）」の見出しが前にある。印の「-」はエキシビション・ノーコンテスト。点は 赤-青（先に書かれた方-後に書かれた方）の順で、印と逆の試合は勝者を空にする。

使い方: python3 fetchers/fighters_spirits.py              一覧の1・2ページ目の、まだ読んでいない大会
        python3 fetchers/fighters_spirits.py フォルダ     保存した記事（…_archives_番号.txt）から全部
"""
import csv
import glob
import os
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S

LIST = 'https://fighters-spirits.com/magazine/archives/category/report/%s/page/%d'
ART = 'https://fighters-spirits.com/magazine/archives/%s'
AMA = 'アマチュア（立ち技）'
# 題名の正規表現, フォルダ, 試合のルール, ほかの取り込みの大会名を見る正規表現
SERIES = [(r'WARDOG-?\s*Junior', 'mh_fs_wardog_junior', 'MMA', r'WARDOG.*Junior'), (r'T\.?B\.?NATION CUP', 'mh_fs_tbnation', AMA, r'NATION CUP'), (r'AJKN.*アマチュア|アマチュア.*AJKN', 'mh_fs_ajkn_ama', AMA, r'AJKN.*(?:アマ|W\d)'), (r'AJKN', 'mh_fs_ajkn', '', r'AJKN'), (r'RKS', 'mh_fs_rks', '', r'RKS|ゴールドラッシュ|GOLD ?RUSH'),
          (r'JAPAN CUP KICK', 'mh_fs_japancup', '', r'JAPAN CUP KICK'), (r'KAMINARIMON', 'mh_fs_kaminarimon', AMA, r'KAMINARIMON.*福岡'), (r'^KING\.\d.*アマチュア', 'mh_fs_king', AMA, r'$^'), (r'^KING\.\d', 'mh_fs_king', '', r'$^'),
          (r'KYOKEN', 'mh_fs_kyoken', AMA, r'KYOKEN'), (r'アマチュアキックボクシング九州大会', 'mh_fs_kpkb_ama', AMA, r'アマチュアキックボクシング九州大会')]
EVH, BTH = 'sb_id date name venue url'.split(), 'sb_id match_no label title fighter1 gym1 fighter2 gym2 winner method round time video rule'.split()
VEN = {'堺市産業振興センター': '大阪・堺市産業振興センター', 'アクティブ・スクウェア・大東': '大阪・アクティブ・スクウェア・大東', 'アクロス福岡イベントホール': '福岡・アクロス福岡', 'アクロス福岡': '福岡・アクロス福岡'}
PREF = re.compile(r'(北海道|東京都|大阪府|京都府|(?:神奈川|和歌山|鹿児島|[一-龥]{2})県)')
MARK = '[○×△\\-]'


def nk(s):
    s = unicodedata.normalize('NFKC', s.replace('〇', '○').replace('◯', '○').replace('✕', '×').replace('～', '〜').replace('−', '-').replace('‐', '-').replace('➖', '-').replace('―', '-'))
    return re.sub(r'\s+', ' ', re.sub(r'⟨[^⟩]*⟩', '', s)).strip()


def person(x):
    """「○近藤拳成(TEAM 3K/AJKN日本スーパーライト級王者)」→ (印, 名前, ジム)"""
    if re.match(r'^-\s*\d+(?:\.\d+)?\s*(?:kg|級)', x):   # 「-55kg タイトルマッチ」は見出し
        return None
    m = re.match(r'^(%s)\s*(.+?)\s*\((.*?)\)?\s*$' % MARK, x) or re.match(r'^(%s)\s*([^()]+)()$' % MARK, x)
    if not m:
        return None
    g = re.split(r'[/]', m[3])
    g = [y.strip() for y in g if y.strip() and not re.search(r'王者|位$|\d+位|優勝|チャンピオン|ランカー', y)]
    n = re.sub(r'^\(?特別参加\)?', '', m[2])
    return m[1], S.name(n), g[0] if g else ''


def result(x):
    """決まり手の行：(決まり手, R, 時間, 点の向き) か None"""
    q = re.match(r'^P? ?(\d{1,2}) ?- ?(\d{1,2})$', x)
    if q:   # KAMINARIMON の「P3-0」はポイントの差
        return '判定', '', '', int(q[1]) - int(q[2])
    if not re.match(r'^(?:判定|本戦|延長|ドロー|引き?分|\d ?R|I ?R一本|(?:T?KO|ノーコンテスト|無効|反則|失格|時間切れ|一本|負傷|棄権|不戦|エキシ|※?勝敗)|\d分)', x):
        return None
    r = re.match(r'^(?:延長)?(\d) ?R', x)
    t = re.search(r'(\d)分(\d{1,2})秒', x) or re.search(r'(\d):(\d{2})', x)
    tm = '%s:%02d' % (t[1], int(t[2])) if t else ''
    if re.search('不戦|勝敗無|勝敗なし|エキシ', x):
        return '入れない', '', '', 0
    if re.search('ノーコンテスト|無効', x):
        return 'ノーコンテスト', r[1] if r else '', tm, 0
    e = re.search(r'延長(?:判定|戦|\dR)?[^0-9TK]{0,6}(?:(\d) ?- ?(\d)|(T?KO))', x)
    if e and e.start() > 0 or x.startswith('延長') and e:
        if e[3]:
            return e[3], r[1] if r else '', tm, 0
        a, b = int(e[1]), int(e[2])
        return '延長判定%d-%d' % (max(a, b), min(a, b)), '', '', a - b
    k = re.search(r'T?KO', x)
    if k:
        return k[0], r[1] if r else '', tm, 0
    p = re.search(r'(\d) ?- ?(\d)', x)
    if p:
        a, b = int(p[1]), int(p[2])
        return '判定%d-%d' % (max(a, b), min(a, b)), '', '', a - b
    for y in ('反則', '失格', '一本', '負傷判定', '棄権', '時間切れ'):
        if y in x:
            return y, r[1] if r else '', tm, 0
    return ('引き分け' if re.match('ドロー|引', x) else '判定'), '', '', 0


def parse(text, title, rule):
    """記事の行 → (日付, 会場, 試合の一覧)"""
    ls = [nk(x) for x in text.split('\n')]
    ls = [x for x in ls if x]
    i = next((n for n, x in enumerate(ls) if x.startswith('■日時')), -1)
    if i < 0:
        return '', '', [], []
    d = re.search(r'(20\d\d)年(\d+)月(\d+)日', ls[i])
    v = re.sub(r'^■会場:?\s*', '', next((x for x in ls[i:i + 4] if x.startswith('■会場')), '')).strip()
    ad = next((x for x in ls[i:i + 5] if x.startswith('■住所')), '')
    p = PREF.search(ad)
    ven = VEN.get(v) or ((re.sub('[都府県]$', '', p[1]) if p and p[1] != '北海道' else p[1]) + '・' + v if p and v else v)
    rows, bad, cls, n, rev, fwd = [], [], '', i, [], 0
    while n < len(ls):
        x = ls[n]
        if re.match(r'^(?:関連記事|この記事|カテゴリー?|タグ|前の記事|次の記事|シェア|人気の記事|Follow|SNS)', x) and rows:
            break
        a = person(x) if n + 1 < len(ls) and re.match('^' + MARK, x) else None
        b = person(ls[n + 1]) if a and re.match('^' + MARK, ls[n + 1]) else None
        if not b:
            if re.search(r'クラス|部門$|の部$', x) and len(x) < 40 and not re.search(r'第\d+試合|賞|[○×△]', x):
                cls = re.sub(r'\s*\(?\d分(?:\d+秒)?.*$', '', x).strip()
            n += 1
            continue
        t = ls[n - 1]
        r = next((y for y in (result(z) for z in ls[n + 2:n + 4]) if y), None)
        n += 2
        nx = ls[n] if n < len(ls) else ''
        if not r and a[0] + b[0] in ('○×', '×○', '△△') and not re.search('中止|不戦|負傷により', nx):
            r = ('', '', '', 0)   # 決まり手の行が無い・書き間違い（「安定0-3」など）のもの。印だけ使う
        if not r or r[0] == '入れない' or a[0] == b[0] == '-' and r[0] != 'ノーコンテスト':
            if not r and '中止' not in nx:
                bad.append(x + ' / ' + ls[n - 1] + ' / ' + (ls[n] if n < len(ls) else ''))
            continue
        m = a[0] + b[0]
        w = 'nc' if r[0] == 'ノーコンテスト' else 'draw' if m == '△△' or m == '--' else '1' if m in ('○×', '○-') else '2' if m in ('×○', '-○') else ''
        if w in '12' and w and r[3] * (1 if w == '1' else -1) < 0:
            bad.append('印と点が逆: ' + x + ' / ' + ls[n - 1] + ' / ' + ls[n])
            rev.append((len(rows), w))
            w = ''
        elif w == '2' and r[3] < 0:
            fwd += 1   # 後に書いた選手の勝ちで「0-3」：点は赤-青の順
        me = r[0]
        if w == 'draw' and me.startswith(('判定', '延長判定')) and '-' in me:
            me = '引き分け（%s）' % me
        elif w == 'draw':
            me = '引き分け'
        if not r[0] and w != 'draw':
            me = ''
        no = re.search(r'第(\d+)試合', t)
        t = re.sub(r'^.*?第\d+試合\s*', '', t)
        t = re.sub(r'\s*\d分\s*(?:\d+秒)?\s*[×x]?\s*\d ?R.*$|\s*延長.*$', '', t).strip(' ・')
        t = '' if re.match('^(?:%s|判定|※|■)' % MARK, t) and not re.match(r'^-\d', t) else t
        if rule and cls and cls not in t:
            t = (cls + ' ' + t).strip()
        if rule == 'MMA' and r[0] == '一本':   # WARDOG のジュニアの大会：技はかっこの中（「1R一本勝ち（アームバー）」）
            q = next((re.search(r'一本勝ち?\s*\(([^)]+)\)', z) for z in ls[n:n + 1] if '一本' in z), None)
            me = '一本（%s）' % q[1] if q else me
        rl = 'キック' if rule == 'MMA' and re.search('KICK', t, re.I) else 'MMA' if not rule and re.search(r'MMA|総合|パウンド', t) else 'グラップリング' if not rule and re.search('グラップリング|組技', t) else 'ボクシング' if not rule and re.search('ボクシングルール', t) and 'キックボクシングルール' not in t else rule
        rows.append(dict(match_no=no[1] if no else '', label='', title=t, fighter1=a[1], gym1=a[2], fighter2=b[1], gym2=b[2], winner=w, method=me, round=r[1] if w != 'draw' else '', time=r[2], video='', rule=rl))
    if len(rev) >= (3 if fwd else 2):   # 勝った方の点を先に書く記事なので、印のとおりにする
        for k, w in rev:
            rows[k]['winner'] = w
    rows.reverse()   # 記事はメインから順に書いてある
    for k, b in enumerate(rows, 1):
        b['match_no'] = str(k)
    return '%s-%02d-%02d' % (d[1], int(d[2]), int(d[3])) if d else '', ven, rows, bad


def have(date, pat, own):
    """同じ日の同じ団体の大会が、ほかの取り込みにもうあるか"""
    for p in glob.glob(os.path.join(S.ROOT, 'data', '*', 'events.tsv')):
        if os.path.basename(os.path.dirname(p)).startswith('mh_fs_') or 'sherdog' in p:
            continue
        with open(p, encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
                if r.get('date') == date and re.search(pat, unicodedata.normalize('NFKC', r.get('name') or ''), re.I):
                    i, q = r.get('sb_id') or r.get('event_id') or r.get('id') or '', os.path.join(os.path.dirname(p), 'bouts.tsv')
                    if i and sum(x.split('\t', 1)[0] == i for d in {q, os.path.join(S.ROOT, 'data', 'gap_bouts', 'bouts.tsv')} if os.path.exists(d) for x in open(d, encoding='utf-8')) >= 8:
                        return True   # 1・2試合だけの大会（速報から入れたもの）は、ここから全試合を入れる
    return False


def evname(t):
    m = re.search(r'AJKN\.[\d.]+\S*(?:\s*〜\S+〜)?', unicodedata.normalize('NFKC', t.replace('～', '〜')).split('レポート')[0])
    if m:
        return m[0].strip('- ')
    t = re.sub(r'^20\d\d年\d+月\d+日', '', unicodedata.normalize('NFKC', t.replace('～', '〜'))).replace('レポート', '').strip()
    return re.sub(r'\s+', ' ', re.sub(r'^(?:株式会社\S+?\s?presents|GOH(?:→)? presents|KS-SELECTION presents)\s*', '', t)).replace('!', '！').strip()


def main():
    if len(sys.argv) > 1:
        files = {re.search(r'(\d+)(?:_html)?\.\w+$', f)[1]: f for f in glob.glob(sys.argv[1] + '/*')}
        todo = []
        for i, f in files.items():
            t = open(f, encoding='utf-8', errors='replace').read()
            m = re.search(r'(20\d\d年\d+月\d+日[^\n|]*?レポート)', t)
            if m:
                todo.append((i, m[1].strip(), t))
    else:
        seen, todo = set(), []
        for n in (('report_kickboxing', 1), ('report_kickboxing', 2), ('report_mma', 1)):
            pg = S.get(LIST % n)
            for i, t in re.findall(r'(?s)<a[^>]*href="https://fighters-spirits\.com/magazine/archives/(\d+)"[^>]*>(.*?)</a>', pg):
                t = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', S.H.unescape(t))).strip()
                if i not in seen and re.match(r'20\d\d年\d+月\d+日.*レポート', t):
                    seen.add(i)
                    todo.append((i, t, None))
            time.sleep(1)
        if not todo:
            sys.exit('一覧が読めない')
    for i, t, pg in sorted(todo, key=lambda x: int(x[0])):
        nm = evname(t)
        s = next((x for x in SERIES if re.search(x[0], nm)), None)
        if not s:
            continue
        out = os.path.join(S.ROOT, 'data', s[1])
        E = {e['sb_id']: e for e in S.read(os.path.join(out, 'events.tsv'))}
        if i in E and pg is None:
            continue
        if pg is None:
            time.sleep(1)
            pg = '\n'.join(S.lines(S.get(ART % i)))
        d, v, rows, bad = parse(pg, t, s[2])
        if not rows or not d:
            print('試合が読めない', i, t)
            continue
        if have(d, s[3], s[1]):
            print('もうある', d, nm)
            continue
        B = {}
        for b in S.read(os.path.join(out, 'bouts.tsv')):
            B.setdefault(b['sb_id'], []).append(b)
        E[i], B[i] = dict(sb_id=i, date=d, name=nm, venue=v, url=ART % i), [dict(b, sb_id=i) for b in rows]
        print(d, s[1], nm, v, len(rows), *(['読めない行:'] + bad[:4] if bad else []))
        os.makedirs(out, exist_ok=True)
        order = sorted(E.values(), key=lambda e: (e['date'], e['sb_id']))
        for p, h, rs in (('events.tsv', EVH, order), ('bouts.tsv', BTH, [b for e in order for b in B.get(e['sb_id'], [])])):
            with open(os.path.join(out, p), 'w', encoding='utf-8', newline='') as f:
                f.write('\t'.join(h) + '\n' + ''.join('\t'.join(re.sub(r'[\t\r\n]', ' ', str(r.get(k) or '')) for k in h) + '\n' for r in rs))


if __name__ == '__main__':
    main()
