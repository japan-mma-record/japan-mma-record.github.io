"""公式に結果の一覧が無い小さな大会の全試合結果を、週刊ファイト（miruhon.net、WordPress）の結果の記事から自動で取り込む（作業E 12回目）。

IMPACT・ACF（格闘技のおもちゃ箱）・キングダムエルガイツ・NEXT☆LEVEL・スック・ワンキントーン・達人・HKF・NEW GATE・TWOFC・新日本キック・JAPAN CUP KICK・RKS・BEAST など（PROMOS）。
手で入れた2012〜2026年11月の分（data/mh_*/）と同じファイルに、START より後の大会だけを足す（前からある行は変えない）。build.py が同じ団体・同じ日の大会にまとめる。

記事の形（■ が大会名、日時：、会場：、＜見出し＞のあとに選手と結果）：
  ＜第5試合　60.5kg契約　3分3R＞                              ＜第1試合　MMAルール無差別級　90秒1R延長30秒＞
  ●神谷斗夢(バウンサー)23歳 170cm 7戦5勝2敗 60.2kg             ○けんたろー（延長判定）秋YA-MAN●
  　判定1-2(29-28 28-29 28-30)
  ○青木大好き(OZジム)30歳　163cm
勝者は ○● の印だけで決める。上の選手が○なのに「判定0-3」のように点が逆の試合（ACF120 の記事）は、どちらが勝ったか決められないので勝者を空にする。
ルールは見出しで決める（キックだけの団体は書いてなければキック）。分からない試合・プロレス・タイヤファイト・ナックルクラッシュ・エキシビション・タッグ・不戦勝は入れない（ログに出す）。

使い方: python3 fetchers/miruhon.py [--json 保存したJSONの一覧]   （--json は表示だけ）
"""
import csv
import html as H
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boutreview_kick as BK   # noqa: E402
import boutreview_mma as BM    # noqa: E402

ROOT = BK.ROOT
API = 'https://miruhon.net/wp-json/wp/v2/posts?per_page=50&page={}&_fields=id,date,link,title,content'
PAGES = 5   # 250本（約5週間分）
START = '2026-11-24'
# 大会名（■ の行）か題名の書き方, 団体のキー（フォルダは data/mh_<キー>/。build.py の一覧にも同じキーを書く）, 見出しにルールが無いときのルール
PROMOS = [
    (r'^(?!.*(?:DEEP|TNA)).*\bIMPACT\s*(?:[.．]?\s*\d{2,}|.{0,12}(?:大会|地下格闘))|南町田格闘技フェスタ', 'impact_japan', ''),
    (r'ACF\s*\d+|格闘技のおもちゃ箱', 'atoys_challenge_fight', ''),
    (r'サテライトファイト|キングダム(?:エルガイツ|.{0,4}対抗戦)', 'kingdom', ''),
    (r'NEXT\s*[☆★]\s*LEVEL', 'next_level_kick', 'アマチュア（立ち技）'),
    (r'SUK\s*WAN\s*KING\s*THONG|スック・?ワン・?キントーン', 'suk_wankingthong', 'キック'),
    (r'PRO-?KARATEDO|達人NEO', 'pro_karatedo_tatsujin', 'キック'),
    (r'\bHKF\b|広島キックボクシング協会', 'hkf', 'キック'),
    (r'NEW GATE|ニュー・ゲート', 'new_gate_kick', 'キック'),
    (r'TWO\s?FC', 'twofc', 'キック'),
    (r'TITANS NEOS|\bMAGNUM\s*[.．]?\s*\d|新日本キックボクシング協会', 'new_japan_kickboxing', 'キック'),
    (r'JAPAN CUP KICK|ジャパンカップキック', 'martial_arts_japan_kickboxing_federation', 'キック'),
    (r'RKS\s?(?:GOLD|ゴールド|格闘技)', 'rks', 'キック'),
    (r'\bBEAST\s*\d', 'beast', ''),
]
EV = BM.EV
BT = BM.BT + ['rule']
SKIP = re.compile(r'プロレス|レスリング|エキシ|タッグ|デスマッチ|ナックル|タイヤ|チキン|BOXFIGHT|シュートダウン|IMPACTルール|無制限|バトルロイヤル|有刺鉄線|電流爆破|スパーリング|アームレスリング|腕相撲|GTB|\d\s*(?:vs|対)\s*\d|団体戦|中止', re.I)
KIDS = re.compile(r'KID|サマックレン|セミプロ|MASTERS|マスターズ|キッズ|ジュニア|JUNIOR|アマチュア|AMATEUR|アマ\b|小学|中学|幼年|U-?1\d', re.I)
W, L = '○〇◯◎', '●×✕'
MARK = W + L + '△▲'
NOISE = re.compile(r'【[^】]*】|\[[^\]]*\]|[<＜][^>＞]*[>＞]')
COUNTRY = r'日本|タイ|韓国|中国|台湾|香港|モンゴル|フィリピン|インド|ネパール|ミャンマー|ベトナム|カンボジア|ラオス|イラン|ブラジル|アメリカ|米国|カナダ|メキシコ|ボリビア|ペルー|アルゼンチン|イギリス|フランス|ドイツ|イタリア|スペイン|オランダ|ベルギー|デンマーク|スウェーデン|ポーランド|ロシア|ウクライナ|オーストラリア|ニュージーランド|ナイジェリア|ガーナ'
KIND = {}
KIND.update({c: 'w' for c in W})
KIND.update({c: 'l' for c in L})
KIND.update({c: 'd' for c in '△▲'})


def z(t):
    """全角の英数字・記号を半角に（○● やかな・漢字はそのまま）"""
    return re.sub(r'[ \t　\xa0]+', ' ', ''.join(unicodedata.normalize('NFKC', c) if '！' <= c <= '～' and c not in '～' else c for c in t)).strip()


def person(x):
    """「○競 裕太(クラミツムエタイジム)22歳 170cm」「牙城 (4分24秒…」ではない、印つきの1人 → (印, 名前, 所属)"""
    x = NOISE.sub('', x).strip()
    m = re.match(rf'^([{MARK}])\s*([^()]+?)\s*(?:\((.*?)\)(.*))?$', x)
    if not m or re.search(r'[&＆。]|\d+\s*(?:分|秒|R\b)|判定|T?KO\b', m[2]):
        return None
    from rise import norm_name
    nm = re.sub(r'\s+\d+(?:\.\d+)?\s*(?:kg|歳|cm).*$', '', m[2])
    nm = re.sub(r'\s*/\s*[ぁ-んァ-ヶー・ ]+$', '', nm)   # 「小野寺 楓珂/ふうご」の読み
    nm = norm_name(nm)
    if not nm or len(nm) > 30:
        return None
    g = (m[3] or '').split('/')
    g = [re.sub(r'^(?:NJKF|新日本キック|JKA|NKB|WMC|MA日本)\s*:\s*', '', y.strip()) for y in g]
    g = [y for y in g if y and not re.fullmatch(COUNTRY, y) and not re.search(r'級|王者|\d位|\d歳|kg|戦\d*勝|^[ぁ-んー・ ]+$', y)]
    import shootboxing
    gy = BM.gym(shootboxing.gym(g[0])) if g else ''
    if gy and len(nm) > len(gy) + 1 and norm_name(nm).endswith(norm_name(gy)):   # 「ロンペット W-BEAST GYM(タイ/W-BEAST GYM)」
        nm = nm[:-len(norm_name(gy))].strip(' ・')
    return KIND[m[1]], nm, gy


def inline(x):
    """「○けんたろー(延長判定)秋YA-MAN●」の1行 → (2人, 結果の行)"""
    m = re.match(rf'^([{MARK}]?)\s*([^()&＆]+?)\s*\(([^()]*(?:\([^()]*\))?[^()]*)\)\s*([^()&＆]+?)\s*([{MARK}]?)$', NOISE.sub('', x).strip())
    if not m or not (m[1] and m[5]):
        return None
    if not re.search(r'判定|T?KO|一本|\d+\s*(?:分|秒)|\dR|引き?分|ドロー|反則|失格', m[3]):
        return None
    a, b = person(m[1] + m[2]), person(m[5] + m[4])
    return ([a, b], m[3]) if a and b else None


def rule_of(head, default):
    r = 'MMA' if re.search(r'エルガイツ(?:特別)?ルール', head) else '柔術' if re.search(r'柔術', head) else 'グラップリング' if re.search(r'グラップリング|GRAPPLING|組技', head, re.I) else \
        '空道・その他' if re.search(r'空手|達人ルール|テコンドー', head) else 'キック' if re.search(r'キック|KICK|ムエタイ|MUAY|立ち技|打撃', head, re.I) else \
        'MMA' if re.search(r'MMA|総合', head, re.I) else 'ボクシング' if re.search(r'ボクシング|BOXING', head, re.I) else default
    return 'アマチュア（立ち技）' if r == 'キック' and KIDS.search(head) else r


def result_of(y):
    """結果の行 → (決まり手, R, 時間)"""
    y = re.sub(r'[→⇒]', ' ', y)
    y = re.sub(r'※\s*(?:[^※]*(?:レフェリー|レフリー)ストップ)?', ' ', y) if re.search(r'KO|一本|秒', y) else y   # 「2RKO 1分37秒 ※左フック」の技
    y = re.sub(r'(\d\s*R)\s*(T?KO)\s*((?:\d+\s*分\s*)?\d+\s*秒)', r'\1 \3 \2', y)
    if y == '-':
        return '', '', ''
    k = re.match(r'^(延長\S{0,3}\s*)?(?:\d\s*R\s*)?(延長)?\s*(?:\d\s*R\s*)?判定\s*(?:勝ち)?\s*(?:(\d)\s*[-‐–−ー―:]\s*(\d))?', y)
    if k:
        a, b = sorted((int(k[3]), int(k[4])), reverse=True) if k[3] else ('', '')
        return ('延長' if k[1] or k[2] else '') + '判定' + (f'{a}-{b}' if k[3] else ''), '', ''
    me, rd, tm = BM.method_of(y)
    me = re.sub(r'（\s*(?:レフェリーストップ|レフリーストップ)\s*）|\s*(?:レフェリーストップ|レフリーストップ)(?=）)', '', me)
    return me, rd, tm


def parse_body(lines, default=''):
    """記事の行 → (試合の一覧, 入れなかった試合)"""
    out, bad, seen, cur = [], [], set(), None
    blocks = []
    for x in lines:
        m = re.match(r'^(?:【[^】]*】\s*)?[<＜]\s*(.+?)\s*[>＞]\s*(.*)$', x) if len(x) <= 160 else None
        if not m and re.match(r'^[▼■]?\s*(?:メインイベント\s*|セミファイナル\s*)?第\s*\d+\s*試合', x) and len(x) <= 120:
            m = re.match(r'^[▼■]?\s*(.+?)()$', x)
        if m:
            cur = (m[1], [m[2]] if m[2] else [])
            blocks.append(cur)
        elif cur is not None:
            cur[1].append(x)
    for head, body in blocks:
        if SKIP.search(head) or any(re.search(r'中止|不戦|没収', x) for x in body[:5]):
            continue
        fs, meth, sup = [], '', False
        for i, x in enumerate(body[:12]):
            one = inline(x)
            if one and not fs:
                fs, meth = one
                break
            if re.match(rf'^[{MARK}]', x):
                p = person(x)
                if not p:
                    sup = True   # タッグ・6人タッグなど
                    break
                fs.append(p)
                if len(fs) == 2 and meth:
                    break
                continue
            y = re.sub(r'^※\s*', '', x)
            if fs and not meth and len(x) <= 80 and '。' not in x and (BM.RES.match(y) or re.match(r'^(?:延長|\d+\s*R|\d+\s*分|\d+\s*秒|引き?分|時間切れ|本戦)', y)):
                meth = y
                if len(fs) == 2:
                    break
        if sup:
            bad.append((head, '2人の試合でない'))
            continue
        if len(fs) == 2 and not meth and any(re.fullmatch(r'VS\.?', x, re.I) for x in body[:4]):
            meth = '引き分け' if fs[0][0] == 'd' else '-'   # キングダムの記事：「△A」「VS」「△B」と印だけ。決まり手は空
        if len(fs) != 2 or not meth:
            if fs:
                bad.append((head, '選手か結果が読めない'))
            continue
        key = frozenset(f[1] for f in fs)
        if key in seen:
            continue   # 同じ試合が、一覧と本文の観戦記の両方にある
        rule = rule_of(head, default)
        (k1, n1, g1), (k2, n2, g2) = fs
        win = {('w', 'l'): '1', ('l', 'w'): '2', ('d', 'd'): 'draw'}.get((k1, k2), '')
        me, rd, tm = result_of(meth)
        if re.search('勝敗なし', meth) or not rule or (not win and '引き分け' not in me):
            bad.append((head, n1, n2, 'ルールが分からない' if win else '勝者が分からない'))
            continue
        seen.add(key)
        sc = re.search(r'判定\s*(\d)\s*[-‐–−ー―:]\s*(\d)', meth)
        if win == '1' and sc and int(sc[1]) < int(sc[2]):
            bad.append((head, n1, n2, '○と判定の点が逆（勝者は空）'))
            win = ''
        if re.search('ノーコンテスト|無効試合', meth):
            win, me, rd, tm = 'nc', '無効試合', '', ''
        elif win == 'draw' or '引き分け' in me:
            q = re.search(r'(\d)\s*[-‐–−ー―:]\s*(\d)', re.sub(r'\(.*', '', meth))
            win, me = 'draw', f'引き分け（判定{max(q[1], q[2])}-{min(q[1], q[2])}）' if q else '引き分け'
        if rule in ('キック', 'アマチュア（立ち技）', 'ボクシング') and me.startswith('一本'):
            me = me.replace('一本', 'KO', 1)
        if rule in ('グラップリング', '柔術') and re.match(r'TKO|KO', me) and not re.search('KO', meth):
            me = re.sub(r'^T?KO', '一本', me)
        no = re.search(r'第\s*(\d+)\s*試合', head)
        t = re.sub(r'\s*第\s*\d+\s*試合\s*', ' ', head).strip(' ・')
        t = re.sub(r'(?<=kg)(?=\d分)', ' ', t)
        out.append({'match_no': no[1] if no else '', 'label': '', 'title': t, 'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': win, 'method': me, 'round': rd, 'time': tm, 'video': '', 'rule': rule})
    nos = [int(b['match_no'] or 0) for b in out]
    if 0 in nos or len(set(nos)) < len(nos):   # 番号の無い試合がある・番号が重なる：上から書く記事（メインが先）は下から通し番号
        real = [n for n in nos if n]
        desc = sum(a > b for a, b in zip(real, real[1:])) > sum(a < b for a, b in zip(real, real[1:])) or bool(re.search('メイン', blocks[0][0] if blocks else ''))
        if desc:
            out.reverse()
        for i, b in enumerate(out, 1):
            b['match_no'] = str(i)
    out.sort(key=lambda b: int(b['match_no']))
    return out, bad


def parse(p):
    """WordPress の記事1本 → (団体のキー, 大会, 試合, 入れなかった試合)"""
    title = z(H.unescape(p['title']['rendered']))
    lines = [z(x) for x in BK.body_lines(p['content']['rendered'])]
    lines = [x for x in lines if x]
    di = next((i for i, x in enumerate(lines) if re.match(r'^[・●]?(?:日時|開催日時?|日程)\s*[::]', x) and re.search(r'\d+\s*月\s*\d+\s*日', x)), -1)
    if di < 0:
        return '', {}, [], []
    hi = next((i for i in range(di - 1, max(-1, di - 6), -1) if lines[i].startswith('■')), di - 1)
    name = ' '.join(lines[hi:di]).lstrip('■ ').strip().replace('~', '～')
    key, default = next(((k, d) for pat, k, d in PROMOS if re.search(pat, name)), None) or next(((k, d) for pat, k, d in PROMOS if re.search(pat, title)), ('', ''))
    if not key or len(name) > 120:
        return '', {}, [], []
    m = re.search(r'(?:(20\d\d)\s*年\s*)?(\d{1,2})\s*月\s*(\d{1,2})\s*日', lines[di])
    y = int(m[1] or p['date'][:4])
    date = f'{y}-{int(m[2]):02d}-{int(m[3]):02d}'
    if not m[1] and date > p['date'][:10]:
        if (int(m[2]) - int(p['date'][5:7])) % 12 <= 3:   # これからの大会の記事
            return '', {}, [], []
        date = f'{y - 1}{date[4:]}'
    v = next((x for x in lines[di:di + 6] if re.match(r'^[・●]?(?:会場|場所)\s*[::]', x)), '')
    venue = re.sub(r'\s*[(〒].*$', '', re.sub(r'^[・●]?(?:会場|場所)\s*[::]\s*', '', v)).strip()
    venue = re.sub(r'\s*JR\S*駅.*$', '', re.sub(r'^(?:北海道|東京|神奈川|千葉|埼玉|愛知県?|大阪|京都|兵庫|福岡|沖縄)・\s*', '', venue))
    ev = {'sb_id': str(p['id']), 'date': date, 'name': name, 'venue': venue, 'url': p['link'].replace('http://', 'https://').rstrip('/')}
    bs, bad = parse_body(lines[di:], default)
    return key, ev, bs, bad


def run():
    posts = []
    for n in range(1, PAGES + 1):
        s = BK.get(API.format(n))
        if not s or not s.strip().startswith('['):
            print('!!! 記事の一覧が読めない', n)
            if n == 1:
                return False
            break
        posts += json.loads(s)
    print('記事', len(posts), '本')
    new = {}
    for p in sorted(posts, key=lambda p: p['id']):
        try:
            key, ev, bs, bad = parse(p)
        except Exception as e:   # 1本の記事の書き方がおかしくても、ほかの記事は読む
            print('!!! 読めない記事', p.get('link'), repr(e))
            continue
        if not key or ev['date'] < START or len(bs) < 2:
            continue
        for b in bad:
            print('入れない試合', ev['date'], ev['name'], *b)
        new.setdefault(key, []).append((ev, bs))
    for key, items in new.items():
        d = os.path.join(ROOT, 'data', 'mh_' + key)
        os.makedirs(d, exist_ok=True)
        evs, bts = BM.rows(os.path.join(d, 'events.tsv')), BM.rows(os.path.join(d, 'bouts.tsv'))
        have, dof, days = {r['sb_id'] for r in evs}, {r['sb_id']: r['date'] for r in evs}, {}
        for b in bts:
            days.setdefault(dof.get(b['sb_id'], ''), set()).update((b['fighter1'], b['fighter2']))
        for ev, bs in sorted(items, key=lambda i: (i[0]['date'], -len(i[1]))):
            # 同じ日の大会の記事が2本以上あるときは、試合の多い記事だけ（別の書き方の名前で二重にしない）。1部・2部のように選手が全部違う記事は両方
            mine = {b[k] for b in bs for k in ('fighter1', 'fighter2')}
            if ev['sb_id'] in have or mine & days.get(ev['date'], set()):
                continue
            print('大会', key, ev['date'], ev['name'], len(bs), '試合')
            days.setdefault(ev['date'], set()).update(mine)
            evs.append(ev)
            bts += [dict(b, sb_id=ev['sb_id']) for b in bs]
        BM.save(os.path.join(d, 'events.tsv'), EV, evs)
        BM.save(os.path.join(d, 'bouts.tsv'), BT, bts)
    return True


if __name__ == '__main__':
    if sys.argv[1:2] == ['--json']:
        for p in json.load(open(sys.argv[2], encoding='utf-8')):
            k, e, b, x = parse(p)
            if k:
                print('==', k, e['date'], e['name'], '|', e['venue'], len(b))
                for y in b:
                    print('  ', *[y[c] for c in ('match_no', 'rule', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time')], sep=' / ')
                for y in x:
                    print('   !!', *y)
    else:
        sys.exit(0 if run() else 1)
