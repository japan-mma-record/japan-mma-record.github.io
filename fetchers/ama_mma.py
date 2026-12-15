"""アマチュアの MMA の大会の結果を主催者のページから自動で取り込む（作業E 9回目）。
 ・アマチュアDEEP公武堂ファイト（名古屋、主催スプラッシュ。ns-splash.com。MMA甲子園の中部地区大会を含む） → data/ama_kobudo/（団体 deep_ama、大会の番号は akb＋日付）
 ・MMA甲子園（japan-mma1.com の【試合結果】の記事） → data/ama_koshien/（団体 mma_koshien、大会の番号は amk…）
 ・AMMAC のアマチュアMMAコンペティション（ammac-japan.org） → data/ama_ammac/（団体 ammac、大会の番号は aam＋日付）
 ・KROSS×OVER のアマチュア大会（ameblo.jp/krossoverfighting の「アマチュア … 試合結果」の記事） → data/ama_kross/（団体 krossxover_ama、大会の番号は akx＋記事の番号）
まだ読んでいない新しい記事だけを読む（seen.tsv）。手で入れた大会（data/core/events.tsv の出典に住所があるもの）は読まない。
書く形は fetchers/ama_shooto.py と同じ（events.tsv・bouts.tsv・seen.tsv）。GRACHANチャレンジは fetchers/grachan.py、アマ修斗は fetchers/ama_shooto.py。

記事の形：
  ◆第9試合 58.7kg以下級レギュラー(3分×2R)ルールA      ・第5試合 ジュニアキックボクシングルール -50kg Bクラス 2分1R
  ×春日 伊吹(禅道会 駒ヶ根道場)                          〇☆橋本 琉生☆(はしもとるい/リバーサルジム久喜)vs×蔡 宇(ちぇうひょく/レンジャージム千葉)
  ○鷲見 大翔(パラエストラ岐阜)                          1R 1′09″ TKO パンチ連打
  1R 1:43 RNC
勝者は印だけで決める。印と採点の向きが逆の試合は入れない（ログに出す。MMA甲子園は勝者を先に書き採点は赤・青の順なので、印のとおり入れる）。

使い方: python3 fetchers/ama_mma.py [名前(kobudo/kross) 保存したファイル]   （ファイルを渡すと表示だけ）
"""
import datetime
import html as H
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ama_shooto as A   # noqa: E402

ROOT = A.ROOT
HEAD = re.compile(r'^[◆・■▼]?\s*第\s*(\d+)(?:\.\d+)?\s*試合\s*(.*)$')
RES = re.compile(r'^(?:延長|ポイント|旗)?\s*判定|^\d+\s*分|^\d+\s*秒|^\d\s*R|^(?:TKO|KO|SUB|TO|不戦|反則|失格|無効|ノーコンテスト|ドロー|引き?分け|一本)|^\d+\s*[:′’\']\s*\d+|^※\s*ノーコンテスト|^[^\s()]{2,14}\s+\d\s*R\s*\d+\s*分|^[^()]{0,12}(?:ホールド|フック|絞め|締め|十字|チョーク|ロック|固め?|アームバー|スリーパー|RNC)$')
SITES = {
    'kobudo': {'lists': ['https://ns-splash.com/wp/'], 'dir': 'ama_kobudo',
               'link': r'(?s)<a [^>]*href="(https://ns-splash\.com/wp/(\d{6})amadeep[^"/]*/)"[^>]*>(.*?)</a>', 'title': r'結果', 'full': '{}'},
    'kross': {'lists': ['https://ameblo.jp/krossoverfighting/entrylist.html', 'https://ameblo.jp/krossoverfighting/entrylist-2.html'], 'dir': 'ama_kross',
              'link': r'(?s)<a [^>]*href="((?:https://ameblo\.jp)?/krossoverfighting/entry-(\d+)\.html)"[^>]*>(.*?)</a>', 'title': r'アマチュア.*結果', 'full': 'https://ameblo.jp{}'},
    'koshien': {'lists': ['https://japan-mma1.com/result/', 'https://japan-mma1.com/result/page/2/'], 'dir': 'ama_koshien',
                'link': r'(?s)<a [^>]*href="(https://japan-mma1\.com/result/([^"/]+)/)"[^>]*>(.*?)</a>', 'title': r'試合結果', 'full': '{}'},
}


AMMAC = 'https://www.ammac-japan.org/events'


def ammac_list(getter):
    """AMMAC（アマチュアMMAコンペティション）の大会の一覧（「2026年12月6日（日）/大会名/主催/会場」の行）から、結果のページの住所（events/result_YYYYMMDD）を作る。
    最近120日の終わった大会だけ（結果がまだ無ければ 404 なので、次の週にまた見る）"""
    t = H.unescape(re.sub(r'<[^>]+>', '', re.sub(r'<br\s*/?>|</p>|</div>|</li>|</h\d>', '\n', getter(AMMAC))))
    out = {}
    for m in re.finditer(r'(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日[^/\n]{0,8}/([^/\n]*)', t):
        d = datetime.date(int(m[1]), int(m[2]), int(m[3]))
        if 0 <= (datetime.date.today() - d).days <= 120:
            out[f'{AMMAC}/result_{d:%Y%m%d}'] = (f'{d:%Y%m%d}', A.clean(m[4])[:70])
    return out


def get1(u):
    """まだ無いページ（404）は待たずに空"""
    try:
        return A.urllib.request.urlopen(A.urllib.request.Request(u, headers={'User-Agent': A.UA}), timeout=60).read().decode('utf-8', 'replace')
    except Exception as e:
        print('まだ読めない', u, e)
        return ''


def lines_of(page):
    i = max(page.find('entry-content'), page.find('id="entryBody"'), page.find('data-uranus-component="entryBody"'))
    i = i if i > 0 else page.find('<h1')
    b = page[page.find('>', i) + 1 if i > 0 else 0:]
    b = re.sub(r'(?s)<(script|style)\b.*?</\1>', '', b)
    b = re.sub(r'<br\s*/?>|</p>|</div>|</li>|</h\d>|</tr>', '\n', b)
    b = H.unescape(re.sub(r'<[^>]+>', '', b))
    return [x for x in (A.clean(x) for x in b.split('\n')) if x]


def fighter(x):
    mk = A.MARK.get(x[:1], '')
    if not mk and A.MARK.get(x[-1:]):   # 「名前(所属)○」と後ろに印のある記事
        mk, x = A.MARK[x[-1]], x[:-1].strip()
        x = ' ' + x
    x = re.sub(r'[☆★①-⑳*＊]', '', x[1:] if mk else x).strip()
    if mk and A.MARK.get(x[:1]) == mk:
        x = x[1:].strip()   # 「××田 英毅」
    m = re.match(r'^(.*?)\s*\((.*)\)\s*[0-9]?$', x)
    n, g = (m[1], m[2].strip()) if m else (x.split('(')[0], '')
    p = [y for y in g.split('/') if not re.fullmatch(r'\s*(?:\d+\s*歳|[小中高]\d|年[長中少]|未就学児)\s*', y)]   # MMA甲子園の「(パンクラス大阪／14歳／中3)」
    g = '/'.join(p).strip()
    if len(p) > 1 and (re.fullmatch(r'[ぁ-んァ-ヶー・\s]+', p[0]) or re.search(r'年生|高等学校|高校', p[0])):
        g = '/'.join(p[1:]).strip()   # 「(はしもとるい/リバーサルジム久喜)」の読み、「(愛知県立緑丘高等学校1年生／ISHITSUNA MMA GYM)」の学校は所属にしない
    elif len(p) == 1 and re.search(r'年生|高等学校|高校', g):
        g = ''
    return mk, re.sub(r'\s*[1-9]$', '', n).strip(), g


def method(x, draw):
    """決まり手の行（「1R 0:23 TKO」「1R 1′09″ TKO パンチ連打」「SUB 1R 2'29" タップアウト：肩固め」「判定 3-0」）→ (決まり手, R, 時間)"""
    Q = r"(?::|[′’'‘“\"]|分)"
    rd = re.search(r'(?<!\d)(\d)\s*R(?![A-Za-z])', x)
    if not re.search(rf'\d\s*{Q}\s*\d', x):
        x = re.sub(r'(?<!\d)(\d{1,2})\s*秒', r'0分\1秒', x, count=1)
    tm = re.search(rf'(\d+)\s*{Q}\s*(\d{{1,2}})', x)
    r, t = (rd[1] if rd else ''), (f'{int(tm[1])}:{int(tm[2]):02d}' if tm else '')
    if x == '-':
        return '', '', ''
    if re.match(r'不戦', x):
        return '不戦勝', '', ''
    if re.search(r'反則|失格', x):
        return '反則', r, t
    if re.search(r'判定|ドロー|引き?分け', x):
        s = re.findall(r'(\d)\s*-\s*(\d)', x)
        e = '延長' if '延長' in x else ''
        sc = '-'.join(s[-1] if draw else sorted(s[-1], reverse=True)) if s else ''
        return (f'引き分け（{e}判定{sc}）' if draw else f'{e}判定{sc}'), '', ''
    d = re.sub(rf'\d+\s*{Q}\s*\d{{1,2}}\s*[″”“"\'′’秒]*', ' ', x)      # 時間
    d = re.sub(r'(?<!\d)\d\s*R(?![A-Za-z])', ' ', d)                     # ラウンド
    d = re.sub(r'\s+', ' ', d).strip()
    d = re.sub(r'\d+分[—―ー-]秒', '', d)
    stop = bool(re.search(r'レフ[ェリ]\S*?ストップ', d))
    d = re.sub(r'\(?レフ[ェリ]\S*?ストップ\)?\s*:?|テクニカルサブミッション\s*:?|タップアウト\s*:?|による$', ' ', d)
    d = re.sub(r'\s+', ' ', d).strip(' ※・:')
    m = re.match(r'(TKO|KO|SUB|一本|TS|S)(?![A-Za-z])\s*(.*)$', d) or re.match(r'(.*?)\s*(TKO|KO)$', d)
    if d.startswith('TO ') or d == 'TO':
        d, m = d[2:].strip(' ※・:') or '一本', None   # MMA甲子園・GRACHAN の「TO」（タップアウト）
        m = re.match(r'(一本)()$', d)
        if not m:
            d, m = f'一本 {d}', re.match(r'(一本)\s*(.*)$', f'一本 {d}')
    k, det = '', d
    if m:
        k, det = (m[1], m[2]) if m[1] in ('TKO', 'KO', 'SUB', '一本', 'TS', 'S') else (m[2], m[1])
    det = re.sub(r'^\((.*)\)$', r'\1', det.strip(' ※・:')).strip()
    det = re.sub(r'(?<=\S)\s+※.*$', '', det)   # 「KO 右フック ※佐々木は1R、膝蹴りにてダウンあり」の注
    det = re.sub(r'^勝ち\s*[※:]\s*|\s*による$', '', det)
    if det.count('(') != det.count(')'):
        det = det.strip('()') if det.strip('()').count('(') == det.strip('()').count(')') else ''
    if not k:
        k = 'TKO' if stop or re.search(r'パウンド|ドクターストップ|出血|負傷|脱臼|打撃|パンチ|ハンド|キック|蹴り|ストレート|アッパー|(?:右|左)フック', det) else '一本' if det else ''
    k = {'SUB': '一本', 'TS': '一本', 'S': '一本'}.get(k, k)
    if not det and stop and k == 'TKO' and not m:
        det = 'レフェリーストップ'
    return k + (f'（{det}）' if k and det and len(det) <= 25 else ''), r, t


def parse(page, kind):
    L = lines_of(page)
    ev = {'date': '', 'name': '', 'venue': ''}
    if kind == 'ammac':
        i = max([k for k, x in enumerate(L) if x == 'Instagram'] or [-1])
        L = L[i + 1:]   # 上のメニューを外す
        for x in L[:20]:
            m = re.match(r'^(大会名|開催日|会場)\s*:\s*(.*)$', x)
            if m and m[1] == '大会名':
                ev['name'] = re.sub(r'^アマ大会名:', '', m[2])
            elif m and m[1] == '会場':
                ev['venue'] = m[2]
            elif m:
                d = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', m[2])
                ev['date'] = f'{d[1]}-{int(d[2]):02d}-{int(d[3]):02d}' if d else ''
    elif kind == 'koshien':
        L = [re.sub(r'^(?:SPONSOR|コメント:).*', '', x) for x in L]
        ev['name'] = re.sub(r'^【試合結果】\s*(?:\d{4}年\d{1,2}月\d{1,2}日)?\s*', '', A.clean(H.unescape(re.sub(r'<[^>]+>', '', (re.search(r'(?s)<h1[^>]*>(.*?)</h1>', page) or [0, ''])[1]))))
        for x in L[:40]:
            d = re.search(r'(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日', x)
            if d and not ev['date'] and not re.match(r'\d{4}\.\d', x):
                ev['date'] = f'{d[1]}-{int(d[2]):02d}-{int(d[3]):02d}'
            m = re.match(r'^会場\s*:\s*(.*)$', x) or re.search(r'\d{1,2}日\([^)]*\)\s*(\S+・\S+)$', x)
            if m and not ev['venue']:
                ev['venue'] = m[1]
    elif kind == 'kobudo':
        for x in L[:40]:
            m = re.search(r'【開催日時】\s*(\d{4})年(\d{1,2})月(\d{1,2})日', x)
            if m:
                ev['date'] = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
            m = re.search(r'【開催場所】\s*(.*)$', x)
            if m:
                ev['venue'] = '若宮公園 若宮広場 野外特設リング（公武堂向かい）' if '若宮広場' in m[1] else m[1]
            m = re.search(r'^アマチュアDEEP公武堂ファイト\d+(?:/.*)?$', x)
            if m and len(x) > len(ev['name']):
                ev['name'] = re.sub(r'/(?=MMA|第)', '／', x).replace('中部地区代表決定トーナメント', '中部地区大会')
    else:
        t = H.unescape((re.search(r'<title[^>]*>(.*?)</title>', page, re.S) or [0, ''])[1])
        t = A.clean(t.split('|')[0])
        p = re.search(r'"datePublished":"(\d{4})-(\d\d)-(\d\d)', page)
        m = re.search(r'(\d{1,2})/(\d{1,2})', t)
        if p and m:
            y = int(p[1]) - (1 if int(m[1]) > int(p[2]) + 1 else 0)
            ev['date'] = f'{y}-{int(m[1]):02d}-{int(m[2]):02d}'
        m = re.search(r'(KROSS×OVER.*?)\s*(?:-?\s*アマチュア|入賞者|試合結果)', t)
        ev['name'] = (m[1].strip(' -') + ' アマチュア大会') if m else t
    bouts, bad, cur = [], [], None
    for x in L + ['◆第0試合']:
        m = HEAD.match(x)
        if not m:
            if cur:
                cur[2].append(x)
            continue
        if cur:
            b = bout(*cur, kind)
            if b:
                bouts.append(b)
            elif b is None:
                bad.append((cur[0], cur[1], cur[2][:4]))
        cur = (int(m[1]), m[2].strip(), [])
    keep = []
    for i, b in enumerate(bouts):
        if b.pop('_susp'):   # 印と採点が逆の試合：トーナメントで次の試合に出た方が印の通りなら入れる。分からなければ入れない
            later = {A.nn(x[k]) for x in bouts[i + 1:] for k in ('fighter1', 'fighter2')}
            a, c = A.nn(b['fighter1']) in later, A.nn(b['fighter2']) in later
            ok = re.search(r'回戦|準決勝', b['title']) and a != c
            print('印と採点が逆の試合', b['match_no'], b['title'], b['fighter1'], b['fighter2'], b['method'], '印', b['winner'], '→', ('1' if a else '2') if ok else '入れない')
            if not ok:
                continue
            b['winner'] = '1' if a else '2'
        keep.append(b)
    return ev, keep, bad


def bout(no, title, body, kind=''):
    f, me = [], ''
    for x in body[:9]:
        x = re.sub(r'[☆★🔻]', '', x).strip()
        x = re.sub(r'^※+\s*(?=\d|判定|不戦|ドロー|TKO|KO|一本)', '', x)
        if not f and title and x[:1] not in A.MARK and re.match(r'^[-+]?\d+(?:\.\d+)?kg', x):
            title += ' ' + x
            continue
        if not f and not title and re.search(r'級|ルール|kg', x):
            title = x
            continue
        m = re.match(r'^(.*\))\s*((?:判定|延長|\d\s*R\s*\d|\d+′|TKO|KO).*)$', x)
        if len(f) < 2 and x[:1] in A.MARK and m and not me:   # 結果が選手と同じ行にあるもの
            x, me = m[1], m[2]
        if len(f) < 2 and x[:1] in A.MARK:
            mk = ''.join(A.MARK)
            f += [fighter(y.strip()) for y in re.split(rf'\s*(?:vs|VS)\.?\s*(?=[^)]*\()|(?<=\))\s*v?\s*(?=[{mk}]\s*[^\s)])|\s*vs$', x) if y and y.strip()]
        elif RES.match(x) and not me:
            me = x
        if len(f) >= 2 and me:
            break
    if re.search(r'中止|エキシビ', title + me) or not f or (not me and '欠場' in ' '.join(body[:4])):
        return False
    if any('試合の勝者' in x[1] for x in f) or (me.startswith('不戦') and not re.search(r'級\s*(?:レギュラー|マスターズ)|MMA甲子園', title)):
        return False   # KROSS×OVER・AMMAC の不戦勝は入れない（手で入れた大会と同じ）。公武堂ファイトの不戦勝は入れる
    if not me and len(f) == 2 and {f[0][0], f[1][0]} == {'w', 'l'}:
        me = '-'   # 決まり手の書いていない試合（勝ち負けの印はある）
    if len(f) != 2 or not me or not f[0][1] or not f[1][1]:
        return None
    a, b = f[0][0], f[1][0]
    win = 'draw' if (a, b) == ('d', 'd') else '1' if a == 'w' and b in ('l', '') else '2' if b == 'w' and a in ('l', '') else ''
    if re.search(r'無効|ノーコンテスト', me + ' '.join(body[:4])):
        win, mt = 'nc', ('無効試合', '', '')
    elif not win:
        return None
    else:
        mt = method(me, win == 'draw')
    susp = False
    s = re.findall(r'(\d)\s*-\s*(\d)', me) if '判定' in me else []
    if kind != 'koshien' and win in ('1', '2') and s and s[-1][0] != s[-1][1] and (s[-1][0] > s[-1][1]) != (win == '1'):
        susp = True
    if not mt[1] and mt[2] and re.findall(r'\d\s*分\s*(?:\d+秒)?\s*×?\s*(\d)\s*R', title) == ['1']:
        mt = (mt[0], '1', mt[2])
    return {'match_no': str(no), 'label': f'第{no}試合', 'title': title, 'fighter1': f[0][1], 'gym1': f[0][2], 'fighter2': f[1][1], 'gym2': f[1][2],
            '_susp': susp, 'winner': win, 'method': mt[0], 'round': mt[1], 'time': mt[2], 'video': ''}


def run(kind, getter=A.get):
    c = SITES.get(kind) or {'dir': 'ama_ammac'}
    out = os.path.join(ROOT, 'data', c['dir'])
    arts = ammac_list(getter) if kind == 'ammac' else {}
    s = ''.join(getter(u) for u in c.get('lists', ()))
    for m in re.finditer(c.get('link') or r'(?!)', s):
        t = A.clean(H.unescape(re.sub(r'<[^>]+>', ' ', m[3])))
        u = m[1] if m[1].startswith('http') else c['full'].format(m[1])
        if re.search(c['title'], t):
            arts.setdefault(u, (m[2], t[:70]))
    print(kind, '記事', len(arts))
    if not arts and kind == 'ammac':
        return True   # 最近の大会が無いだけのこともある
    if not arts:
        print('!!! 一覧が読めない', kind)
        return False
    known = {u for e in A.read(os.path.join(ROOT, 'data', 'core', 'events.tsv')) for u in (e.get('sources') or '').split()}
    evs, bts, seen = (A.read(os.path.join(out, f)) for f in ('events.tsv', 'bouts.tsv', 'seen.tsv'))
    done = {r['url'] for r in seen}
    for u, (pid, t) in sorted(arts.items(), key=lambda kv: kv[1][0].zfill(14)):
        if u in known or u in done:
            continue
        page = get1(u) if kind == 'ammac' and getter is A.get else getter(u)
        if not page:
            continue
        ev, bs, bad = parse(page, kind)
        note = ''
        if kind == 'ammac' and not bs:
            continue   # 結果がまだ書かれていないページは、次の週にまた読む
        if bs and (not ev['date'] or ev['date'] > datetime.date.today().isoformat()):
            note, bs = '日付が読めない', []
        if bs and kind == 'koshien':
            # 中部地区大会は公武堂ファイト、全国大会は GRACHANチャレンジと同じ日なので、もう入っている試合は外す
            pr = {}
            for d in ('core', 'ama_kobudo', 'auto'):
                for x in A.read(os.path.join(ROOT, 'data', d, 'bouts.tsv')):
                    pr.setdefault(frozenset((A.nn(x.get('fighter1')), A.nn(x.get('fighter2')))), set()).add(x.get('event_id') or x.get('sb_id'))
            dt = {}
            for d in ('core', 'ama_kobudo', 'auto'):
                for x in A.read(os.path.join(ROOT, 'data', d, 'events.tsv')):
                    dt[x.get('event_id') or x.get('sb_id')] = x.get('date') or ''
            near = lambda i: dt.get(i) and abs((datetime.date.fromisoformat(dt[i]) - datetime.date.fromisoformat(ev['date'])).days) <= 4
            n0 = len(bs)
            bs = [x for x in bs if not any(near(i) for i in pr.get(frozenset((A.nn(x['fighter1']), A.nn(x['fighter2']))), ()))] if ev['date'] else bs
            if len(bs) < n0:
                note = f'{n0 - len(bs)}試合はほかの大会に入っている'
        for x in bad:
            print('読めなかった試合', u, x)
        print(t, '→', ev, len(bs), note)
        seen.append({'url': u, 'date': ev['date'], 'title': t, 'bouts': str(len(bs)), 'unread': str(len(bad)), 'note': note})
        if bs:
            evs.append({'sb_id': pid, 'date': ev['date'], 'name': ev['name'] or t, 'venue': ev['venue'], 'url': u})
            bts.extend({'sb_id': pid, **b} for b in bs)
        time.sleep(2)
    os.makedirs(out, exist_ok=True)
    A.write(os.path.join(out, 'events.tsv'), A.EV, evs)
    A.write(os.path.join(out, 'bouts.tsv'), A.BT, bts)
    A.write(os.path.join(out, 'seen.tsv'), ['url', 'date', 'title', 'bouts', 'unread', 'note'], seen)
    print(kind, '大会', len(evs), '試合', len(bts))
    return True


if __name__ == '__main__':
    if len(sys.argv) > 2:
        ev, bs, bad = parse(open(sys.argv[2], encoding='utf-8').read(), sys.argv[1])
        print(ev, len(bs), bad)
        for b in bs:
            print(b)
        sys.exit(0)
    ok = []
    for k in [*SITES, 'ammac']:
        try:
            ok.append(run(k))
        except Exception as e:   # 1つのサイトの書き方が変わっても、ほかのサイトは取り込む（保存もする）
            print('!!! 失敗', k, repr(e))
            ok.append(False)
    sys.exit(0 if all(ok) else 1)
