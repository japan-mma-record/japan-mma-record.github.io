#!/usr/bin/env python3
"""ボクシング選手名鑑の選手ページの【補足情報】の移籍の文を広く読み、新人王戦の所属の空きを埋める（作業6 2026-12-21）。

  python3 fetchers/boxing_meikan_gym2.py <RSS のフォルダ> [<RSS のフォルダ> ...]
      … boxing_meikan_gym.py と同じ RSS を読む。boxing_meikan_gym.py の ①②③ で埋まらなかった新人王戦の選手に、
        その日の試合が戦績にある選手ページが1つだけのとき、補足情報の移籍の流れ（無ければ頭の所属）からその日の所属を出し、
        data/boxing_shinjinou/gyms_manual.tsv に足す。
決まり（推測で入れない。リーダーの答え 2026-12-20 19:50「名鑑の頭の所属だけの人は、その試合の日付と移籍の情報が合うものだけ」）：
- 移籍の文は「Aジムよりデビュー」「X戦よりB所属／Bジムへ移籍」「X2戦目よりB」「X戦よりジム名がB」「X戦時点ではB所属」
  「X戦のみB所属」「X戦をB所属として戦った」「最終戦はBジム所属」を読む。読めない文・「〜としているものもある」「はっきりしない」
  「ただし」「別人」のような出典どうしの食い違いの文が1つでもあれば入れない。
- ほかの選手の戦績の括弧（その選手のその日の所属）のうち、選手ページの試合の日と同じ日のものが1つでも移籍の流れと違えば入れない
  （同じ名前の別人の括弧は、選手ページの試合の日と合わないので数えない）。
- 「X戦時点ではB所属」の前の試合（前の移籍の後〜X戦の前）で所属が変わる人は、その間の所属を決めない。
"""
import csv, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_meikan_gym as G
import boxing_japan_meikan as M

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOUBT = re.compile(r'もある|はっきり|ただし|別人|一貫して|表記|とされ|記載|誤記|不明|IBF|JBCに復帰|合併|解散|復活|移転|ABC|管轄|フリー|海外|離れ|ブランク|引退|本名|リングネーム|改名|ともに')
GYMWORD = re.compile(r'所属|ジム|移籍|名称|ジム名|クラブ|フリー')
SKIP = re.compile(r'アマチュア|アマ時代|高校|大学|入門|開設|会長|トレーナー|引退後|父|兄|弟|息子|娘|指導|BoxRec|予定だった')
NAME = r'(.+?)(?:\s*(\d)戦目|第(\d)戦|(?<!最終)戦)?'


def norm(g):
    g = unicodedata.normalize('NFKC', g or '').strip()
    g = re.sub(r'^(?:ジムの)?', '', g)
    g = re.sub(r'(?:所属として|所属|ジムへ|ジムに変った|ジムに変わった|に変った|に変わった)$', '', g)
    g = re.sub(r'(?:ボクシング・?クラブ|拳闘クラブ|ボクシングジム|ジム)$', '', g)
    return g.strip()


def same(a, b):
    """同じ所属の書き方か（字の違い 斎・斉、聨・聯、ヶ・が と「ワールドS」＝「ワールドスポーツ」だけは同じとみる）。"""
    f = lambda x: norm(x).translate(str.maketrans('斎齋聨ヶケ', '斉斉聯がが')).replace('スポーツ', 'S')
    return f(a) == f(b)


def clauses(sents):
    """移籍の文（所属・ジム・移籍などの語のある文）だけを、「、」「。」で区切る。"""
    out = []
    for s in sents:
        s = unicodedata.normalize('NFKC', s)
        if not GYMWORD.search(s):
            continue
        if SKIP.search(s):
            if re.search(r'移籍|戦より|戦から|ジム名|名称|デビュー|所属', s):
                out.append('?' + s)   # 読まない語のある移籍の文：読めないものとして扱う
            continue
        for c in re.split(r'[。、]|(?<=となり)', s):
            c = c.strip()
            if c:
                out.append(c)
    return out


def parse(sents):
    """[(種類, 相手の名前, 何戦目, 所属)]。読めなければ None。移籍の文が無ければ []。"""
    ev = []
    cl = clauses(sents)
    if not cl:
        return []
    pend = []   # 「X戦、Y戦はB所属」の X
    for c in cl:
        if DOUBT.search(c):
            return None
        m = re.match(r'^(.+?)(?:所属として|ジムより|ジムから|より|から)(?:プロ)?デビュー(?:し|した|後)?(?:て)?$', c) \
            or re.match(r'^デビューのみ(.+?)所属として戦い$', c) \
            or re.match(r'^デビュー戦から\d+戦は(.+?)(?:ジム)?所属$', c)
        if m:
            if ev or pend:
                return None
            ev.append(('debut', '', 0, m[1]))
            continue
        m = re.match(r'^' + NAME + r'$', c)
        if m and c.endswith('戦') and not GYMWORD.search(c):
            pend.append(m)
            continue
        m = re.match(r'^(?:更に|その後|途中)?' + NAME + r'(?:より|から)(?:、)?(?:所属)?(?:ジム名称|ジムの名称|所属ジム名|ジム名|名称)(?:が|を)?(.+?)(?:と|に|へと)?(?:変わった|変わり|なった|なっている|改称された|改称した|変わっている|変更された|変更)?$', c) \
            or re.match(r'^(?:更に|その後|途中)?' + NAME + r'(?:より|から)(.+?)(?:所属)?と(?:ジム)?(?:の)?名(?:称)?が変わった$', c)
        if m and m[4] and not pend:
            ev.append(('from', m[1], int(m[2] or m[3] or 1), re.sub(r'(?:と|に|へと)$', '', m[4])))
            continue
        m = re.match(r'^(?:更に|その後|途中)?' + NAME + r'(?:より|から)(.+?)(?:ジム)?(?:所属へ移籍|へ移籍|に移籍|所属|に所属|へ|と|に)(?:した|となった|となり|となる|となっている|として戦っている|として戦い|に戻っている|へと戻っている|に戻った|移籍した)?$', c)
        if m and not pend and not re.search(r'ジム名|名称|時点', c):
            ev.append(('from', m[1], int(m[2] or m[3] or 1), m[4]))
            continue
        m = re.match(r'^' + NAME + r'(?:で)(.+?)所属に戻り$', c)
        if m and not pend:
            ev.append(('from', m[1], int(m[2] or m[3] or 1), m[4]))
            continue
        m = re.match(r'^' + NAME + r'時点(?:では|で)(.+?)(?:ジム)?所属(?:となっている)?$', c)
        if m and not pend:
            ev.append(('at', m[1], int(m[2] or m[3] or 1), m[4]))
            continue
        m = re.match(r'^' + NAME + r'(?:のみ|は|を)(.+?)(?:ジム)?所属(?:として(?:戦った|戦っている|試合を行った)|となっている|となった)?$', c)
        if m and not m[1].startswith('最終'):
            for p in pend + [m]:
                ev.append(('only', p[1], int(p[2] or p[3] or 1), m[4]))
            pend = []
            continue
        m = re.match(r'^最終戦(?:の(.+?)戦)?(?:は|を)(.+?)(?:ジム)?所属(?:となった|として戦った)?$', c)
        if m and not pend:
            ev.append(('final', m[1] or '', 1, m[2]))
            continue
        return None
    if pend or not ev or ev[0][0] != 'debut':
        return None
    return ev


EARLY_NG = re.compile(r'もある|はっきり|別人|表記|記載|誤記|不明|一部|途中|ごろ|頃|閉鎖|中断|ブランク|引退|混じ|入り混|IBF|ABC|管轄|フリー|海外|以前|まで|復帰|戻')


def before_first(sents, fights, date):
    """移籍の文がぜんぶは読めなくても、デビューのジムがはっきり書かれ、文に出てくる試合（「X戦」「X2戦目」「X第1戦」）と日付が
    全部その選手の戦績にあり、新人王戦の試合がそのどれよりも前なら、デビューのジム。(ジム, いちばん早い日) か None。"""
    ss = [unicodedata.normalize('NFKC', x) for x in sents if GYMWORD.search(x) and not re.search(r'入門|開設|会長|トレーナー|引退後', x)]
    if not ss or any(EARLY_NG.search(x) for x in ss):
        return None
    c0 = re.split(r'[。、]', ss[0])[0]
    m = re.match(r'^(?:本名で)?(.+?)(?:所属として|ジムより|ジムから|クラブより|より|から)(?:プロ)?デビュー(?:し|した|後)?$', c0)
    if not m or re.search(r'本名|の名', m[1]):
        return None
    g = norm(m[1])
    if not g or G.bad_gym(g) or len(g) > 14:
        return None
    ds = []
    txt = '。'.join(ss)
    for x in re.findall(r'(\d{4})/(\d{2})/(\d{2})に', txt):
        ds.append('-'.join(x))
    if re.search(r'\d{4}年', txt):
        return None
    for c in re.split(r'[。、]', txt)[1:]:
        if not c:
            continue
        for nm in re.findall(r'(?:^|より|から|、|更に|その後)?([^、。]+?)(?:\s*\d戦目|第\d戦|戦)(?:より|から|時点|のみ|は|を|で)', c):
            nm = re.sub(r'^(?:更に|その後|、)', '', nm)
            on = M.nk(M.jname(nm))
            d = sorted(d for d, o in fights if o == on)
            if not d:
                return None
            ds.append(d[0])
        if not re.search(r'戦(?:より|から|時点|のみ|は|を|で)|戦目|\d{4}/', c) and re.search(r'所属|移籍|ジム', c):
            return None   # 試合の名前の無い移籍の文（いつか分からない）
    if not ds:
        return None
    first = min(ds)
    if not date < first or M.days(date, first) <= 1:
        return None
    return g, first


def resolve(ev, fights):
    """名前を日付にする。[(種類, 日付, 所属)]。読めなければ None。"""
    fd = sorted({d for d, _ in fights})
    out = []
    for k, nm, n, g in ev:
        g = norm(g)
        if not g or G.bad_gym(g) or len(g) > 14:
            return None
        if k == 'debut':
            out.append((k, '0000-00-00', g))
            continue
        if k == 'final':
            if not fd:
                return None
            if nm and not any(o == M.nk(M.jname(nm)) and d == fd[-1] for d, o in fights):
                return None
            out.append(('only', fd[-1], g))
            continue
        on = M.nk(M.jname(nm))
        ds = sorted(d for d, o in fights if o == on)
        if not ds or n - 1 >= len(ds) or (len(ds) > 1 and n == 1 and not re.search(r'\d', nm) and k != 'from'):
            return None
        if len(ds) > 1 and n == 1 and k == 'from':
            # 「X戦より」で X と2回以上戦っている：最初の試合からと読む（「X1戦目より」と同じ）。2回目からかもしれないので、間の試合は決めない
            out.append(('from', ds[-1], g))
            out.append(('ambig', ds[0], ds[-1]))
            continue
        out.append((k, ds[n - 1], g))
    return out


def at(tl, date):
    """その日の所属。決まらなければ ''。"""
    cur, last = '', '0000-00-00'
    pend = None   # 'at' の前の決まらない区間
    for e in sorted([e for e in tl if e[0] in ('debut', 'from', 'at')], key=lambda e: e[1]):
        k, d, g = e
        if k == 'at' and d > date:
            # date は前の移籍と「時点」の間：所属が同じなら決まる
            return cur if g == cur and d != date else (g if d == date else '')
        if d > date:
            break
        cur, last = g, d
    for e in tl:
        if e[0] == 'only' and e[1] == date:
            return e[2]
        if e[0] == 'ambig' and e[1] <= date < e[2]:
            return ''
    return cur


UNREAD = []


def run(folders):
    obs = G.observations(folders)
    pages = G.own_pages(folders)
    al, _ = G.aliases(obs)
    for k in obs:
        obs[k] = [(d, al.get(g, g), u) for d, g, u in obs[k]]
    p = os.path.join(ROOT, 'data', 'boxing_shinjinou', 'bouts.tsv')
    rows = list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'))
    gm_p = os.path.join(ROOT, 'data', 'boxing_shinjinou', 'gyms_manual.tsv')
    gm = list(csv.DictReader(open(gm_p, encoding='utf-8'), delimiter='\t'))
    have = {(r['date'], M.nk(r['fighter'])) for r in gm}
    add, why = [], {}
    for r in rows:
        for i in '12':
            if r.get('gym' + i):
                continue
            f, date = r['fighter' + i], r['date']
            if not f or (date, M.nk(f)) in have:
                continue
            P = [q for q in pages.get(M.nk(re.sub(r'\s*\(.*', '', f)), []) if any(M.days(d, date) <= 1 for d, _ in q[2])]
            if len(P) != 1:
                why['ページが無い・2つ以上'] = why.get('ページが無い・2つ以上', 0) + 1
                continue
            url, hg, fights, sents = P[0]
            ev = parse(sents)
            early = None
            if ev is None:
                early = before_first(sents, fights, date)
                if not early:
                    why['移籍の文が読めない'] = why.get('移籍の文が読めない', 0) + 1
                    UNREAD.append(' / '.join(sents))
                    continue
                ev = [('debut', '', 0, early[0])]
            if ev == []:
                if G.bad_gym(hg):
                    why['頭の所属が使えない'] = why.get('頭の所属が使えない', 0) + 1
                    continue
                tl = [('debut', '0000-00-00', norm(hg))]
                how = '選手ページの頭の所属（補足情報に移籍の記述なし）'
            else:
                tl = resolve(ev, fights)
                if tl is None:
                    why['移籍の相手が戦績に無い'] = why.get('移籍の相手が戦績に無い', 0) + 1
                    continue
                how = f'選手ページの補足情報の「{early[0]}…よりデビュー」（最初の移籍・名称の変わった試合 {early[1]} より前）' if early else '選手ページの補足情報の移籍の流れ（' + '→'.join(f'{d if d[0] != "0" else "デビュー"} {g}{"（その試合だけ）" if k == "only" else "（時点）" if k == "at" else ""}' for k, d, g in tl if k != 'ambig') + '）'
            fdays = {d for d, _ in fights}
            L = [o for o in obs.get(M.nk(re.sub(r'\s*\(.*', '', f)), []) if any(M.days(o[0], d) <= 1 for d in fdays)]
            if early:
                L = [o for o in L if o[0] < early[1] and M.days(o[0], early[1]) > 1]
            bad = False
            for d, g, _ in L:
                v = at(tl, min(fdays, key=lambda x: M.days(x, d)))
                if v and not same(al.get(v, v), g) and not same(v, g):
                    bad = True
            if bad:
                why['ほかの選手の括弧と食い違う'] = why.get('ほかの選手の括弧と食い違う', 0) + 1
                continue
            day = min(fdays, key=lambda x: M.days(x, date))
            g = at(tl, day)
            if not g or G.bad_gym(g):
                why['その日の所属が決まらない'] = why.get('その日の所属が決まらない', 0) + 1
                continue
            # 書き方は、ほかの選手の括弧に同じ所属があればその書き方に
            g = unicodedata.normalize('NFKC', next((o[1] for o in L if same(o[1], g)), al.get(g, g)))
            sup = f'ほかの選手の戦績の括弧 {len(L)} か所（この選手の試合の日のもの）が全部合う' if L else 'ほかの選手の戦績の括弧なし（リーダーの答え 2026-12-20 19:50 により、移籍の情報と日付が合うものだけ）'
            r['gym' + i] = g
            have.add((date, M.nk(f)))
            add.append({'date': date, 'fighter': f, 'gym': g, 'source': url, 'note': how + '。' + sup + '。作業6'})
    if '--dry' not in sys.argv:
        with open(p, 'w', encoding='utf-8', newline='') as fo:
            w = csv.DictWriter(fo, fieldnames=list(rows[0].keys()), delimiter='\t', lineterminator='\n')
            w.writeheader(); w.writerows(rows)
        with open(gm_p, 'a', encoding='utf-8', newline='') as fo:
            w = csv.DictWriter(fo, fieldnames=['date', 'fighter', 'gym', 'source', 'note'], delimiter='\t', lineterminator='\n')
            w.writerows(add)
    for a in add:
        print(a['date'], a['fighter'], a['gym'], a['note'][:150])
    print('新人王戦 +', len(add), why, file=sys.stderr)
    if '--unread' in sys.argv:
        for u in UNREAD:
            print('UNREAD', u[:220], file=sys.stderr)


if __name__ == '__main__':
    run([a for a in sys.argv[1:] if not a.startswith('--')])
