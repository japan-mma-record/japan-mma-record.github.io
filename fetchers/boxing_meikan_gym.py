#!/usr/bin/env python3
"""ボクシング選手名鑑（boxinglib.com/boxingmeikan）の全戦績の「相手の欄の括弧（その日の所属）」から、
新人王戦・世界戦の所属の空きを埋める（作業6 2026-12-20）。

  python3 fetchers/boxing_meikan_gym.py <RSS のフォルダ> [<RSS のフォルダ> ...]
      … 名鑑の検索の RSS（textdump.yml〔links=html〕で取ったもの。作業2 の ?s=新人王・作業5 の ?s=タイトルマッチ・?s=王座決定戦）
        の各選手の【戦歴】の全部の行「2008/08/30　●1RKO　森川 真一郎(高砂)」を読み、「森川真一郎 は 2008-08-30 に 高砂」という
        記録の一覧を作る（新人王・タイトルの見出しの無い試合も全部）。
        data/boxing_shinjinou/bouts.tsv と data/boxing/bouts.tsv の所属が空の選手に、
          ①同じ日（前後1日）にその選手を相手にした行がある → その括弧の所属（行どうしで食い違えば入れない）
          ②前後2年以内の、いちばん近い前の試合と後の試合の括弧の所属が同じ → その所属
        を入れ、新人王戦は data/boxing_shinjinou/gyms_manual.tsv、世界戦は data/boxing/gyms.tsv に足す（毎週の取り込みでも残る）。
決まり（推測で入れない）：
- 選手ページの頭の所属（今の所属）・補足情報の文は使わない。括弧が国名・「不明」・数字のものは使わない。
- 同じ名前の別人を避けるため、②は前と後の両方があるときだけ。前後の間に別の所属の行があれば入れない。
- 同じ日の試合は前後の試合として数えない（同じ試合を両方から読んだもの）。
"""
import collections, csv, glob, html, os, re, sys, datetime, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_japan_meikan as M

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOREIGN = re.compile(r'^(?:タイ|比|韓|韓国|インドネシア|中国|米|メキシコ|豪|モンゴル|ブラジル|フィリピン|台湾|ベネズエラ|コロンビア|南ア|英|仏|伊|ガーナ|ウガンダ|ケニア|'
                     r'アルゼンチン|パナマ|プエルトリコ|ニカラグア|ドミニカ|キューバ|ロシア|ウクライナ|カザフスタン|ウズベキスタン|スペイン|ドイツ|独|加|カナダ|NZ|'
                     r'ニュージーランド|フィジー|トンガ|サモア|PNG|パプアニューギニア|ベトナム|カンボジア|ラオス|ミャンマー|マレーシア|シンガポール|インド|スリランカ|'
                     r'香港|マカオ|南アフリカ|ナイジェリア|タンザニア|ザンビア|ジンバブエ|エチオピア|モロッコ|チュニジア|エジプト|トルコ|イラン|ペルー|チリ|'
                     r'エクアドル|ハイチ|ジャマイカ|トリニダード・トバゴ|ガイアナ|ベルギー|オランダ|スウェーデン|ノルウェー|デンマーク|イタリア|フランス|イギリス|'
                     r'アメリカ|アイルランド|ハンガリー|ルーマニア|ブルガリア|セルビア|クロアチア|ポーランド|チェコ|アルメニア|ジョージア|アゼルバイジャン|'
                     r'亜|キルギス|タジキスタン|朝鮮|北朝鮮|カメルーン|コンゴ|ナミビア|ボツワナ|マラウイ|モザンビーク)$')


def bad_gym(g):
    return (not g or FOREIGN.match(g) or re.search(r'\d|不明|フリー|\?|？|・$|^ジム$', g) or len(g) > 20)


def observations(folders):
    seen = set()
    obs = {}   # nk(name) -> [(date, gym, url)]
    for src in folders:
        for url, c in M.items(src):
            if url in seen:
                continue
            seen.add(url)
            for p in re.findall(r'<p>(.*?)</p>', c, re.S):
                for ln in re.split(r'<br\s*/?>', p):
                    t = html.unescape(re.sub(r'<[^>]+>', '', ln)).replace('\xa0', ' ').strip()
                    m = re.match(r'(\d{4})/(\d{2})/(\d{2})\s*[○●△×]\s*(.*?)\u3000+\s*(\S.*)$', t)
                    if not m:
                        continue
                    mo = re.match(r'(.+?)\s*\(([^()]*)\)\s*$', m[5].strip())
                    if not mo:
                        continue
                    g = mo[2].strip().replace('’', "'")
                    if bad_gym(g):
                        continue
                    try:
                        d = datetime.date(int(m[1]), int(m[2]), int(m[3])).isoformat()
                    except ValueError:
                        continue
                    obs.setdefault(M.nk(M.jname(mo[1])), []).append((d, g, url))
    for k in obs:
        obs[k] = sorted(set(obs[k]))
    return obs


def find(obs, name, date):
    L = obs.get(M.nk(re.sub(r'\s*\(.*', '', name or '')))
    if not L:
        return None
    same = [o for o in L if M.days(o[0], date) <= 1]
    if same:
        gs = {o[1] for o in same}
        if len(gs) == 1:
            o = same[0]
            return o[1], o[2], f'名鑑の相手の選手の戦績の {o[0]} の行の括弧（その日の所属）'
        return None
    bef = [o for o in L if o[0] < date and M.days(o[0], date) <= 730]
    aft = [o for o in L if o[0] > date and M.days(o[0], date) <= 730]
    if not bef or not aft:
        return None
    b, a = bef[-1], aft[0]
    # 前・後の一番近い日に食い違う行があれば入れない
    if {o[1] for o in L if o[0] == b[0]} != {b[1]} or {o[1] for o in L if o[0] == a[0]} != {a[1]}:
        return None
    if b[1] != a[1]:
        return None
    return b[1], b[2], f'前後の試合（{b[0]}・{a[0]}。2年以内）の名鑑の相手の選手の戦績の行の括弧が同じ{b[1]}'


def tables():
    """所属の入った表（新人王戦・日本王座・OPBF・世界戦）の (日付, 選手, 所属)。"""
    out = []
    for t in ('boxing_shinjinou', 'boxing_japan', 'boxing_opbf'):
        for r in csv.DictReader(open(os.path.join(ROOT, 'data', t, 'bouts.tsv'), encoding='utf-8'), delimiter='\t'):
            for i in '12':
                if r.get('gym' + i):
                    out.append((r['date'], r['fighter' + i], r['gym' + i]))
    ev = {r['sb_id']: r['date'] for r in csv.DictReader(open(os.path.join(ROOT, 'data', 'boxing', 'events.tsv'), encoding='utf-8'), delimiter='\t')}
    for r in csv.DictReader(open(os.path.join(ROOT, 'data', 'boxing', 'bouts.tsv'), encoding='utf-8'), delimiter='\t'):
        for i in '12':
            if r.get('gym' + i) and r['sb_id'] in ev:
                out.append((ev[r['sb_id']], r['fighter' + i], r['gym' + i]))
    return out


def close(a, b):
    a, b = unicodedata.normalize('NFKC', a), unicodedata.normalize('NFKC', b)
    if a == b:
        return True
    if abs(len(a) - len(b)) != 1:
        return False
    s, l = sorted((a, b), key=len)
    return any(l[:i] + l[i + 1:] == s for i in range(len(l)))


def aliases(obs):
    """名鑑の略した書き方（ワールドS・レイS・白井・具志堅S など）を、サイトの表の書き方にそろえる対応。
    同じ日・同じ選手の所属が表と名鑑の両方にあるとき、名鑑の書き方 m が表の書き方 e と2回以上・8割以上で対応すれば m→e。"""
    known = collections.Counter(g for _, _, g in tables())
    pair = collections.defaultdict(collections.Counter)
    for d, f, g in tables():
        for o in obs.get(M.nk(re.sub(r'\s*\(.*', '', f)), []):
            if o[0] == d:
                pair[o[1]][g] += 1
    al = {}
    for m, c in pair.items():
        e, k = c.most_common(1)[0]
        # ジムの名前の変わったもの（エマ→大関マキ など）は対応にしない。字の違いが1字だけ（打ち間違い）か全角・半角だけのもの
        if e != m and k >= 2 and k >= 0.8 * sum(c.values()) and close(m, e):
            al[m] = e
    return al, known


def run(folders):
    obs = observations(folders)
    al, known = aliases(obs)
    for k in obs:
        obs[k] = [(d, al.get(g, g), u) for d, g, u in obs[k]]
    print('そろえた書き方', len(al), sorted(al.items())[:60], file=sys.stderr)
    print('名鑑の行の選手', len(obs), '行', sum(len(v) for v in obs.values()), file=sys.stderr)
    out = {}
    # 新人王戦
    p = os.path.join(ROOT, 'data', 'boxing_shinjinou', 'bouts.tsv')
    rows = list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'))
    gm_p = os.path.join(ROOT, 'data', 'boxing_shinjinou', 'gyms_manual.tsv')
    gm = list(csv.DictReader(open(gm_p, encoding='utf-8'), delimiter='\t'))
    have = {(r['date'], M.nk(r['fighter'])) for r in gm}
    add, n = [], 0
    for r in rows:
        for i in '12':
            if r.get('gym' + i):
                continue
            f = r['fighter' + i]
            if not f or (r['date'], M.nk(f)) in have:
                continue
            x = find(obs, f, r['date'])
            if x:
                r['gym' + i] = x[0]
                n += 1
                have.add((r['date'], M.nk(f)))
                add.append({'date': r['date'], 'fighter': f, 'gym': x[0], 'source': x[1], 'note': x[2] + '。作業6'})
    with open(p, 'w', encoding='utf-8', newline='') as fo:
        w = csv.DictWriter(fo, fieldnames=list(rows[0].keys()), delimiter='\t', lineterminator='\n')
        w.writeheader(); w.writerows(rows)
    with open(gm_p, 'a', encoding='utf-8', newline='') as fo:
        w = csv.DictWriter(fo, fieldnames=['date', 'fighter', 'gym', 'source', 'note'], delimiter='\t', lineterminator='\n')
        w.writerows(add)
    emp = sum((not r['gym1']) + (not r['gym2']) for r in rows)
    print(f'新人王戦 +{n}（空 {emp}/{2 * len(rows)}）', file=sys.stderr)
    # 世界戦（日本人の選手だけ。海外の選手は国名なので名鑑の括弧は使わない）
    p = os.path.join(ROOT, 'data', 'boxing', 'bouts.tsv')
    rows = list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'))
    ev = {r['sb_id']: r['date'] for r in csv.DictReader(open(os.path.join(ROOT, 'data', 'boxing', 'events.tsv'), encoding='utf-8'), delimiter='\t')}
    for r in rows:
        r['date'] = ev.get(r['sb_id'], '')
    gp = os.path.join(ROOT, 'data', 'boxing', 'gyms.tsv')
    gl = list(csv.DictReader(open(gp, encoding='utf-8'), delimiter='\t'))
    have = {(r['date'], M.nk(r['fighter'])) for r in gl}
    addw = []
    for r in rows:
        for i in '12':
            if r.get('gym' + i):
                continue
            f = r['fighter' + i]
            if not f or not r['date'] or (r['date'], M.nk(f)) in have:
                continue
            x = find(obs, f, r['date'])
            if x:
                addw.append({'date': r['date'], 'fighter': f, 'gym': x[0], 'source': x[1]})
                have.add((r['date'], M.nk(f)))
    with open(gp, 'a', encoding='utf-8', newline='') as fo:
        w = csv.DictWriter(fo, fieldnames=list(gl[0].keys()), delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writerows(addw)
    print(f'世界戦 +{len(addw)}', file=sys.stderr)
    for a in addw:
        print('世界戦', a['date'], a['fighter'], a['gym'], file=sys.stderr)


if __name__ == '__main__':
    run(sys.argv[1:])
