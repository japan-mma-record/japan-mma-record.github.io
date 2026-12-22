#!/usr/bin/env python3
"""ボクシングの日本タイトルマッチ・OPBF 東洋太平洋タイトルマッチを「ボクシング選手名鑑」（boxinglib.com/boxingmeikan）の
選手ごとの戦績からまとめて読む（作業5 2026-12-20）。

名鑑の各選手の【戦歴】には「■日本フェザー級タイトルマッチ」「■OBF東洋(OPBF東洋太平洋前身)バンタム級王座決定戦」
「■日本/OPBF東洋太平洋ミドル級タイトルマッチ」の見出しの下に「1974/07/16　●12R判定 (採点不明)　ヨム・ドンギュン(韓)」と
「※…王座獲得／防衛①／陥落／挑戦」の行がある。この見出しの試合だけを読む。

  python3 fetchers/boxing_japan_meikan.py parse <フォルダ>
      … <フォルダ> の RSS（名鑑の検索の RSS を textdump.yml〔links=html〕で取ったもの。作業2 が 12-20 に取った
        ?s=新人王&feed=rss2&paged=1-600 の 5,188人など）を読み、data/boxing_japan/meikan_new.tsv・data/boxing_opbf/meikan_new.tsv
        に「いまの bouts.tsv に無い試合」を書く（列は bouts.tsv と同じ）。
  python3 fetchers/boxing_japan_meikan.py merge
      … meikan_new.tsv の行を manual.tsv と bouts.tsv に足す（manual.tsv は毎週の boxing_wiki.yml の parse でも残る）。

決まり（推測で入れない）：
- 両方の選手の名鑑に同じ試合があるときは、日付・勝敗（裏返し）・見出しの階級が合うものだけ入れる。相手の欄の名前と相手の名鑑の
  名前の字が違う試合は入れない（同じ人か確かめられないため）。
- いまの表（bouts.tsv）に同じ日（前後3日）・同じ階級の試合があれば、もうある試合として足さない。同じ2人の試合が前後30日にあれば
  （階級か日付が食い違う）入れない。
- 王座獲得の行は、いまの表に同じ人の同じ階級の王座獲得が前後120日の別の日にあれば入れない（日付の食い違い）。
- 所属は試合の行の相手の欄の括弧（その日の所属）だけ。名鑑の頭の所属（今の所属）は使わない。会場は名鑑に無いので空。
- ユース・シルバー・挑戦者決定戦・地域（中部日本・西日本など）・WBO アジアパシフィック（日本・OPBF と一緒の試合は日本・OPBF の分だけ）は読まない。
"""
import csv, glob, html, os, re, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLS = ['date', 'venue', 'fighter1', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'title', 'tnote', 'url', 'gym1', 'gym2']
WT = r'(?:女子)?(?:ミニマム|アトム|ライトフライ|スーパーフライ|フライ|スーパーバンタム|バンタム|スーパーフェザー|フェザー|スーパーライト|ライト|スーパーウェルター|ウェルター|スーパーミドル|ミドル|ライトヘビー|クルーザー|ヘビー)級'
KIND = r'(暫定タイトルマッチ|タイトルマッチ|暫定王座決定戦|王座決定戦|王座統一戦)'
NOTGYM = re.compile(r'^(?:タイ|比|韓|韓国|インドネシア|中国|米|メキシコ|豪|モンゴル|ブラジル|フィリピン|台湾|ベネズエラ|コロンビア|南ア|英|仏|伊|ガーナ|ウガンダ|ケニア|不明|フリー|.*\d.*)$')
CN = {'比': 'フィリピン', '韓': '韓国', 'タイ': 'タイ', 'インドネシア': 'インドネシア', '豪': 'オーストラリア', '米': 'アメリカ合衆国', '中国': '中国', '台湾': '台湾',
      'モンゴル': 'モンゴル', 'メキシコ': 'メキシコ', 'ブラジル': 'ブラジル', 'フィリピン': 'フィリピン', '韓国': '韓国'}


def jname(s):
    s = html.unescape(re.sub(r'<[^>]+>', '', s)).replace('\xa0', ' ').strip()
    if re.fullmatch(r'[\u3005\u4e00-\u9fff\u3040-\u30ffー・]+([ \u3000]+[\u3005\u4e00-\u9fff\u3040-\u30ffー・]+)+', s):
        s = re.sub(r'[ \u3000]+', '', s)
    return s


def nk(s):
    return re.sub(r'[\s・=＝]', '', s).replace('龍', '竜').replace('髙', '高').replace('﨑', '崎').replace('邊', '辺').replace('邉', '辺')


def paras(content):
    """<p> の無い名鑑の頁（約5,990人のうち792人。改行が全部 <br />、空行が「<br /><br />」）を、空行で段落に分けて <p> の形にそろえる。
       これをしないと、その人の頁は1行も読まれない（作業7 2026-12-22 に見つけた。それまでの新人王戦・日本王座・OPBF・所属の読み取りは全部抜けていた）"""
    if '<p>' in content or '【戦歴】' not in content:
        return content
    t = re.sub(r'\s*(?:<br\s*/?>\s*(?:&nbsp;|\xa0)?\s*){2,}', '\n\n', content)
    return ''.join(f'<p>{x.strip()}</p>' for x in t.split('\n\n') if x.strip())


def items(src):
    for f in sorted(glob.glob(os.path.join(src, '*'))):
        try:
            x = open(f, encoding='utf-8', errors='replace').read()
        except IsADirectoryError:
            continue
        for it in re.findall(r'<item>(.*?)</item>', x, re.S):
            link = re.search(r'<link>(.*?)</link>', it)
            c = re.search(r'<content:encoded><!\[CDATA\[(.*?)\]\]></content:encoded>', it, re.S)
            if link and c:
                yield link[1].strip(), paras(c[1])


def heading(h):
    """見出し → [(表 'japan'/'opbf', 表題, 階級)]。読まない見出しは []。"""
    if re.search(r'ユース|シルバー|挑戦者|トーナメント|選手権|予選|決勝|準決勝|新人王|ジュニア', h):
        return []
    m = re.search('(' + WT + ')' + KIND + '$', h)
    if not m:
        m2 = re.fullmatch(r'(.*?)(' + WT + ')' + KIND + r'/(.*?)(' + WT + ')' + KIND, h)
        if not m2:
            return []
        parts = [(m2[1], m2[2], m2[3]), (m2[4], m2[5], m2[6])]
    else:
        w, k = m[1], m[2]
        parts = [(p, w, k) for p in h[:m.start()].split('/')]
    out = []
    for org, w, k in parts:
        org = org.strip()
        wd = w.replace('女子', '')
        if org == '日本':
            out.append(('japan', '日本' + w + k, wd))
        elif re.fullmatch(r'(?:OPBF)?東洋太平洋|OBF東洋(?:\(OPBF東洋太平洋(?:前身)?\))?|OPF東洋(?:\(OPBF東洋太平洋(?:前身)?\))?', org):
            out.append(('opbf', 'OPBF東洋太平洋' + w + k, wd))
        elif re.fullmatch(r'WBOアジアパシフィック|WBO\s*AP', org):
            continue
        else:
            return []   # 地域・ほかの団体が混ざる見出しは読まない
    return out


RES = re.compile(r'^(\d{4})/(\d{2})/(\d{2})\s+([○●△])\s*(.*?)\s{1,}(?:\u3000)?(\S.*)$')


def result(s):
    """「10R判定 3-0(…)」「3RKO」「5RTKO」→ (round, method_base, score)。読めなければ None。"""
    s = s.replace('\u3000', ' ').strip()
    m = re.match(r'(\d+)R\s*(KO|TKO|判定|負傷判定|負傷引分|引分|失格|反則|棄権|無効試合)?\s*(?:(\d)-(\d))?', s)
    if not m:
        return None
    r, k = m[1], m[2] or ''
    sc = (m[3] + '-' + m[4]) if m[3] else ''
    if k in ('失格', '棄権', '無効試合', '反則') or not k:
        return None
    return r, k, sc


def parse_item(url, content):
    ps = re.findall(r'<p>(.*?)</p>', content, re.S)
    if not ps:
        return None, []
    head = html.unescape(re.sub(r'<[^>]+>', '', ps[0])).strip()
    mname = re.match(r'(.+?)\s*\(([A-Za-z][^()]*)\)', head)
    if not mname:
        return None, []
    me = jname(mname[1])
    mn = re.search(r'国籍：([^<\n]+)', content)
    nat = html.unescape(mn[1]).strip() if mn else ''
    out = []
    for p in ps:
        lines = re.split(r'<br\s*/?>', p)
        if not lines or not lines[0].strip().startswith('■'):
            continue
        h = html.unescape(re.sub(r'<[^>]+>', '', lines[0])).strip()[1:]
        H = heading(h)
        if not H:
            continue
        fights = [ln for ln in lines[1:] if re.match(r'\s*\d{4}/\d{2}/\d{2}', re.sub(r'<[^>]+>', '', ln))]
        notes = [html.unescape(re.sub(r'<[^>]+>', '', ln)).strip() for ln in lines[1:] if re.sub(r'<[^>]+>', '', ln).strip().startswith('※')]
        if len(fights) != 1:
            continue
        ln = fights[0]
        link = re.search(r'<a href="([^"]+)">', ln)
        t = html.unescape(re.sub(r'<[^>]+>', '', ln)).replace('\xa0', ' ').strip()
        m = re.match(r'(\d{4})/(\d{2})/(\d{2})\s*([○●△])\s*(.*?)\u3000+\s*(\S.*)$', t)
        if not m:
            continue
        rs = result(m[5])
        if not rs:
            continue
        opp = m[6].strip()
        mo = re.match(r'(.+?)\s*\(([^()]*)\)\s*$', opp)
        oname, ogym = (jname(mo[1]), mo[2].strip()) if mo else (jname(opp), '')
        out.append({'date': f'{m[1]}-{m[2]}-{m[3]}', 'res': m[4], 'round': rs[0], 'kind': rs[1], 'score': rs[2],
                    'me': me, 'opp': oname, 'ogym': ogym, 'olink': link[1] if link else '', 'url': url,
                    'heads': H, 'note': ' '.join(notes), 'h': h, 'nat': nat})
    return me, out


# 名前の字がほかの表・ほかの名鑑と1字だけ違い、同じ人か確かめられない人（入れない。作業5 2026-12-20）
NAMEBAD = {'アルマンド・ボニキット', 'イ・チャンキル', 'ウェンペット・チュワタナ', 'ウェーンペット・チュワタナ', 'チャン・キュチョル', 'チョン・ヨンキル',
           'ルディ・ゴンザレス', '山本耕市', '華山竜一', '金田淳一郎', '高橋康次', '安里佳満', '中島建次郎', '大友巌', '五十嵐力', 'リキ五十嵐',
           '野畑寿美男', '野畑澄雄', '龍反町', '竜反町', 'ピューマ光也', 'ハリケーン・照', 'ピューマ渡久地', '串木野純也', '足立茂義', '中谷幸男',
           '原田武夫', '船木一良', '沼田久美'}

# 歴代王者一覧（Wikipedia）と王座獲得の日付・階級が違うと前の回に分かった試合（作業5 2026-12-20 3・4回目。入れない）
DATEBAD = {('1980-10-05', '岩本弘行'), ('1983-11-28', '六車卓也'), ('1982-05-07', 'スパイダー根本'), ('1989-12-17', '松岡洋介'), ('1966-04-07', '斎藤勝男'),
           ('1964-08-15', '太郎浦一'), ('2006-12-02', '江口啓二'), ('2008-11-03', '和田峯幸生'), ('2005-07-01', '荒木慶大'), ('2017-12-02', '秋山泰幸'),
           ('1954-01-08', '辰巳八郎'), ('1961-07-28', '渡辺亮'), ('1980-12-25', '畠山昇'), ('1983-09-02', '尾崎富士雄'), ('1957-11-24', '福地健治'),
           ('1959-01-04', '米倉健志'), ('1961-05-04', '大川寛'),
           ('2002-07-20', '加山利治'), ('1953-07-06', '清川進太郎'), ('2014-06-09', '益田健太郎')}   # 1953-07-01・2016-06-09 が正しい（作業5 2026-12-21）


# 同じ人と確かめた名前（data/boxing/person.tsv）は、もう外さない。中島建次郎・原田武夫は王者一覧の字が中島健次郎・原田武男
if os.path.exists(os.path.join(ROOT, 'data', 'boxing', 'person.tsv')):
    for _r in csv.DictReader(open(os.path.join(ROOT, 'data', 'boxing', 'person.tsv'), encoding='utf-8'), delimiter='\t'):
        NAMEBAD -= {_r['name'], _r['to']}


def days(a, b):
    return abs((datetime.date.fromisoformat(a) - datetime.date.fromisoformat(b)).days)


def method_of(res, kind, score):
    if res == '△':
        if kind in ('負傷引分',):
            return '引き分け（負傷判定' + score + '）' if score else '引き分け（負傷判定）'
        return '引き分け（判定' + score + '）' if score else '引き分け'
    if kind in ('KO', 'TKO'):
        return kind
    if kind == '判定':
        return '判定' + score
    if kind == '負傷判定':
        return '負傷判定' + score
    return None


def tnote_of(f, tab):
    n = f['note']
    me, opp = f['me'], f['opp']
    zan = '暫定' if '暫定' in n else ''
    seg = [s for s in re.split(r'※', n) if s.strip()]
    if tab == 'opbf':
        seg = [s for s in seg if re.search(r'東洋', s)] or ([] if len(f['heads']) > 1 else seg)
    else:
        seg = [s for s in seg if re.match(r'\s*日本', s)] or ([] if len(f['heads']) > 1 else seg)
    s = seg[0] if seg else ''
    if f['res'] == '○' and re.search(r'王座獲得', s):
        return me + 'が' + zan + '王座獲得'
    m = re.search(r'防衛([①-⑳])', s)
    if f['res'] in '○△' and m:
        k = ord(m[1]) - ord('①') + 1
        return me + ('が初防衛' if k == 1 else f'が{k}度目の防衛')
    if f['res'] == '●' and re.search(r'王座陥落|陥落', s) and '暫定' not in s:
        return opp + 'が王座獲得'
    return ''


def parse(src):
    global JGYMS
    JGYMS = set()
    for t in ('japan', 'shinjinou'):
        for fn in ('bouts.tsv', 'meikan.tsv'):
            p = os.path.join(ROOT, 'data', 'boxing_' + t, fn)
            if os.path.exists(p):
                for o in csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'):
                    JGYMS |= {o.get('gym1') or '', o.get('gym2') or ''}
    JGYMS -= set(CN.values()) | set(CN) | {''}
    fights = []
    owners = {}
    for url, c in items(src):
        me, fs = parse_item(url, c)
        if me:
            owners.setdefault(url, me)
            fights += fs
    print('名鑑の人', len(owners), '日本・OPBF の見出しの試合', len(fights))
    byurl = owners
    # 両方の名鑑にある試合をまとめる
    key = {}
    bad = 0
    rows = {'japan': [], 'opbf': []}
    seen = set()
    for f in fights:
        k = (f['url'], f['date'])
        if k in seen:
            continue
        seen.add(k)
        other = None
        if f['olink'] and f['olink'] in byurl:
            oname = byurl[f['olink']]
            alias = nk(oname) != nk(f['opp'])   # 相手の欄の名前と、リンク先の選手ページの名前が違う（リングネーム・書き方の違い）
            cand = [g for g in fights if g['url'] == f['olink'] and g['date'] == f['date']]
            if not cand:
                cand = [g for g in fights if g['url'] == f['olink'] and days(g['date'], f['date']) <= 3]
                if cand:   # 日付が両方の名鑑で違う
                    bad += 1
                    print('外した（日付）', f['date'], f['me'], f['res'], f['opp'], '/', cand[0]['date'], f['h'])
                    continue
            # 名前が違うときは、相手のページにも同じ日の試合があり、こちらのページへリンクしているときだけ同じ試合とみる（作業5 2026-12-21 7回目）
            if alias and not (cand and cand[0]['olink'] == f['url']):
                bad += 1
                print('外した（名前違いで相手のページに無い）', f['date'], f['me'], f['res'], f['opp'], '→', oname, f['h'])
                continue
            if cand:
                other = cand[0]
                if {'○': '●', '●': '○', '△': '△'}[f['res']] != other['res'] or other['olink'] != f['url'] and nk(other['opp']) != nk(f['me']) \
                        or sorted(h[2] for h in f['heads']) != sorted(h[2] for h in other['heads']) or f['round'] != other['round']:
                    bad += 1
                    print('外した（食い違い）', f['date'], f['me'], f['res'], f['round'], f['kind'], f['opp'], '/', other['me'], other['res'], other['round'], other['kind'], f['h'], '/', other['h'])
                    continue
                seen.add((other['url'], other['date']))
        # 勝者を fighter1 に（引き分けは名鑑の持ち主を fighter1）
        a, b = f, other
        if f['res'] == '●' and other:
            a, b = other, f
        meth = method_of(a['res'], a['kind'], a['score']) if a['res'] != '●' else None
        if a['res'] == '●':   # 相手の名鑑が無い負け：fighter1 を持ち主のまま winner=2。採点は持ち主から見たまま（例 判定0-3。いまの表と同じ書き方）
            meth = method_of('○', a['kind'], a['score'])
        if not meth:
            bad += 1
            continue
        def jgym(g):   # 日本のジム＝新人王戦・日本王座の表に所属として出てくるジム
            return bool(g) and g in JGYMS
        if not (a['nat'] == '日本' or (b and b['nat'] == '日本') or jgym(a['ogym']) or (b and jgym(b['ogym']))):
            continue   # 日本の選手の出ていない試合（OPBF は日本の選手の試合だけ。ユーザーの指示 2026-12-19 06:17）
        win = '1' if a['res'] == '○' else '2' if a['res'] == '●' else 'draw'
        f1, f2 = a['me'], a['opp']
        g2 = a['ogym']
        g1 = b['ogym'] if b else ''
        for tab, title, wd in a['heads']:
            tn = tnote_of(a, tab) or (tnote_of(b, tab) if b else '')
            gg2 = g2
            gg1 = g1
            if tab == 'japan':
                gg2 = '' if NOTGYM.match(gg2 or 'x') else gg2
                gg1 = '' if NOTGYM.match(gg1 or 'x') else gg1
            else:
                gg2 = CN.get(gg2, '' if NOTGYM.match(gg2 or 'x') else gg2)
                gg1 = CN.get(gg1, '' if NOTGYM.match(gg1 or 'x') else gg1)
            rows[tab].append({'date': a['date'], 'venue': '', 'fighter1': f1, 'fighter2': f2, 'winner': win, 'method': meth, 'round': a['round'], 'time': '',
                              'weight': wd, 'title': title, 'tnote': tn, 'url': ' '.join([a['url']] + ([b['url']] if b else [])), 'gym1': gg1, 'gym2': gg2})
    print('食い違い・読めないので外した', bad)
    # ノンタイトル戦と分かった試合（data/boxing_japan/nontitle.tsv）と、世界戦の表（data/boxing/bouts.tsv）にある試合は入れない
    # （名鑑の見出しの書き違い。例：1986-04-07 穂積秀一 vs イラリオ・サパタ は15回戦の世界戦。作業5 2026-12-22）
    NT = set()
    try:
        for o in csv.DictReader(open(os.path.join(ROOT, 'data', 'boxing_japan', 'nontitle.tsv'), encoding='utf-8'), delimiter='\t'):
            NT.add((o['kind'], o['date'], nk(o['fighter1']))); NT.add((o['kind'], o['date'], nk(o['fighter2'])))
    except FileNotFoundError:
        pass
    WORLD = set()
    try:
        for o in csv.DictReader(open(os.path.join(ROOT, 'data', 'boxing', 'bouts.tsv'), encoding='utf-8'), delimiter='\t'):
            for k in ('fighter1', 'fighter2', 'f1', 'f2', 'jp', 'opp'):
                if o.get(k):
                    WORLD.add(((o.get('date') or o.get('sb_id', ''))[:10], nk(o[k])))
    except FileNotFoundError:
        pass
    for tab in ('japan', 'opbf'):
        D = os.path.join(ROOT, 'data', 'boxing_' + tab)
        old = list(csv.DictReader(open(os.path.join(D, 'bouts.tsv'), encoding='utf-8'), delimiter='\t'))
        new, conf = [], 0
        for r in rows[tab]:
            if r['fighter1'] in NAMEBAD or r['fighter2'] in NAMEBAD or (r['date'], r['fighter1']) in DATEBAD or (r['date'], r['fighter2']) in DATEBAD:
                continue
            if (tab, r['date'], nk(r['fighter1'])) in NT or (tab, r['date'], nk(r['fighter2'])) in NT:
                print('外した（ノンタイトル戦）', tab, r['date'], r['fighter1'], r['fighter2'])
                continue
            if (r['date'], nk(r['fighter1'])) in WORLD and (r['date'], nk(r['fighter2'])) in WORLD:
                print('外した（世界戦の表にある）', tab, r['date'], r['fighter1'], r['fighter2'])
                continue
            if any(o['date'] and days(o['date'], r['date']) <= 3 and o['weight'] == r['weight'] and ('女子' in o['title']) == ('女子' in r['title']) for o in old):
                continue
            pr = {nk(r['fighter1']), nk(r['fighter2'])}
            if any(o['date'] and {nk(o['fighter1']), nk(o['fighter2'])} == pr and days(o['date'], r['date']) <= 30 for o in old):
                print('外した（近い日に同じ2人）', tab, r['date'], r['fighter1'], r['fighter2'], r['tnote'])
                conf += 1   # 同じ2人の試合が近い日（階級・日付の食い違い）
                continue
            if '王座獲得' in r['tnote']:
                ch = r['tnote'].split('が')[0]
                if any('王座獲得' in o['tnote'] and nk(o['tnote'].split('が')[0]) == nk(ch) and o['weight'] == r['weight'] and 0 < days(o['date'], r['date']) <= 120 for o in old):
                    print('外した（王座獲得の日付）', tab, r['date'], r['fighter1'], r['fighter2'], r['tnote'], r['weight'])
                    conf += 1
                    continue
            if any(days(o['date'], r['date']) <= 3 and o['weight'] == r['weight'] or {nk(o['fighter1']), nk(o['fighter2'])} == pr and days(o['date'], r['date']) <= 30 for o in new):
                continue
            new.append(r)
        new.sort(key=lambda r: r['date'])
        with open(os.path.join(D, 'meikan_new.tsv'), 'w', encoding='utf-8', newline='') as fp:
            fp.write('\t'.join(COLS) + '\n')
            for r in new:
                fp.write('\t'.join(str(r[c]) for c in COLS) + '\n')
        print(tab, '名鑑の試合', len(rows[tab]), 'いまの表に無い', len(new), '王座獲得の日付の食い違いで外した', conf)


def merge():
    for tab in ('japan', 'opbf'):
        D = os.path.join(ROOT, 'data', 'boxing_' + tab)
        new = list(csv.DictReader(open(os.path.join(D, 'meikan_new.tsv'), encoding='utf-8'), delimiter='\t'))
        for fn in ('manual.tsv', 'bouts.tsv'):
            p = os.path.join(D, fn)
            rows = list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'))
            cols = list(rows[0].keys()) if rows else COLS
            rows += [{c: r.get(c, '') for c in cols} for r in new]
            if fn == 'bouts.tsv':
                rows.sort(key=lambda o: (o['date'], o['fighter1']))
            with open(p, 'w', encoding='utf-8', newline='') as fp:
                fp.write('\t'.join(cols) + '\n')
                for r in rows:
                    fp.write('\t'.join(r[c] or '' for c in cols) + '\n')
        os.remove(os.path.join(D, 'meikan_new.tsv'))
        print(tab, '+', len(new))


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'parse':
        parse(sys.argv[2])
    elif len(sys.argv) >= 2 and sys.argv[1] == 'merge':
        merge()
    else:
        print(__doc__)
