"""ブラジルブログの「主な結果」の記事（漢字・カタカナの名前）と、公式結果（ローマ字の名前）を突き合わせて、data/en_links_manual.tsv に足す候補を出す。（作業D 16回目 2026-12-16）

ASJJF・SJJJF・SJJIF・IBJJF の公式結果はローマ字の名前だけ。記事は同じ大会の上位の区分を漢字で書いている。
同じ大会（記事の日付の12日前から3日後まで。IBJJF の大会の日付は最後の日のことがある。SJJIF ワールドのように記事が続く大会がある）・同じ区分・同じ順位で、名前の読み（pykakasi、または漢字1字ずつの読み）がローマ字と合う人が1人だけのときだけ「同じ人」とする。

自動：btb_links.yml（毎週月・木）が `python3 fetchers/btb_links.py --auto` を動かし、今月と先月の記事でつながった人を
data/auto/btb_links/links.tsv に足す（en_links.py が en_links_manual.tsv の次に見る）。
手で使うとき（pip install pykakasi）:
  python3 fetchers/btb_links.py <記事の入っているファイルかフォルダ>...
  読めるもの：ページ閲覧の道具の記録（*.jsonl。WebFetch の結果がそのまま入っている）、保存した記事の html。
  → 標準出力に en_links_manual.tsv の形の行（もう漢字・カタカナの名前になっている人は出ない）。標準エラーに、合わなかった行。
"""
import collections, datetime, difflib, glob, html, json, os, re, sys, unicodedata
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'fetchers'))
import btbrasil_podium, csv, divja
from gym_links import canon as canon0
JP = re.compile('[ぁ-んァ-ヶ一-龥]')
# 公式の一覧に年しか無い大会の日付（最後の日。記事と突き合わせるためだけに使う）
DATES = {'Asian Jiu-Jitsu IBJJF Championship 2006': '2006-10-29', 'Asian Open Jiu-Jitsu Championship 2010': '2010-09-12', 'Asian Open Jiu-Jitsu Championship 2012': '2012-10-14'}


def canon(d):
    """区分 →（女子か, 帯, 年齢, 階級, ノーギか）。キッズは「キッド6」「キッズ6」「ティーン1」を同じに。"""
    d = re.sub('キッド', 'キッズ', unicodedata.normalize('NFKC', d))
    return canon0(d)


def clean(t):
    """WebFetch の Markdown・html を、記事の行にする。"""
    t = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', t)
    t = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', t)
    t = html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'<br\s*/?>', '\n', t))).replace('**', '')
    return [re.sub(r'^[・◆▼●★☆]\s*', '', x.strip(' \t\\')) for x in t.split('\n')]


def pages(paths):
    """[(住所, 記事の日付, 行)]"""
    out = {}
    for p in paths:
        fs = [x for x in glob.glob(os.path.join(p, '**', '*'), recursive=True) if os.path.isfile(x)] if os.path.isdir(p) else [p]
        for f in fs:
            txts = []
            if f.endswith('.jsonl'):
                for ln in open(f, encoding='utf-8'):
                    c = (json.loads(ln).get('message') or {}).get('content')
                    for x in c if isinstance(c, list) else []:
                        if x.get('type') == 'tool_result':
                            y = x.get('content')
                            txts.append(y if isinstance(y, str) else ''.join(z.get('text', '') for z in y or []))
            elif f.endswith('.html'):
                txts.append(open(f, 'rb').read().decode('euc-jp', 'replace'))
            for t in txts:
                u = re.search(r'https?://btbrasil\.livedoor\.biz/archives/\d+\.html', t)
                m = re.search(r'##\s*(20\d\d)年(\d+)月(\d+)日', t) or re.search(r'(20\d\d)年(\d+)月(\d+)日', t)
                if u and m:
                    out[u[0]] = (datetime.date(*map(int, m.groups())), clean(t[m.start():]))
    return [(u, d, x) for u, (d, x) in out.items()]


class Yomi:
    def __init__(self):
        import pykakasi
        self.k = pykakasi.kakasi()
        self.kr = {r['kanji']: r['readings'].split() for r in csv.DictReader(open(os.path.join(HERE, 'data', 'kanji_readings.tsv'), encoding='utf-8'), delimiter='\t')}

    @staticmethod
    def nz(s):
        s = re.sub(r'(.)\1', r'\1', re.sub('ou|oo|oh', 'o', s.lower()))
        for a, b in (('sy', 'sh'), ('ty', 'ch'), ('zy', 'j'), ('jy', 'j'), ('si', 'shi'), ('hu', 'fu'), ('tu', 'tsu'), ('mb', 'nb'), ('l', 'r'), ('v', 'b'), ('c', 'k'), ('y', 'i')):
            s = s.replace(a, b)
        return s.replace('shhi', 'shi').replace('ttsu', 'tsu').replace('kh', 'ch')

    def rom(self, s):
        return self.nz(re.sub('[^a-z]', '', ''.join(x['hepburn'] for x in self.k.convert(s)).lower()))

    def words(self, en):
        return [self.nz(x) for x in re.findall('[a-z]+', unicodedata.normalize('NFKD', en).encode('ascii', 'ignore').decode().lower())]

    def spell(self, ja, en):
        """漢字1字ずつの読み（頭の音だけも）で、ローマ字の名前を最後まで読めるか。"""
        def go(i, s):
            if i == len(ja):
                return not s
            if ja[i] == '々':
                opts = self.kr.get(ja[i - 1], []) if i else []
            else:
                opts = self.kr.get(ja[i], []) + ([self.rom(ja[i])] if re.match('[ぁ-んァ-ヶ]', ja[i]) else [])
            for o in {self.nz(o) for o in opts}:
                for q in {o, o[:-1] if len(o) > 2 else o}:
                    if q and s.startswith(q) and go(i + 1, s[len(q):]):
                        return True
            return False
        return go(0, en)

    def score(self, ja, en):
        w = self.words(en)
        if not w:
            return 0
        if re.search('[一-龥]', ja):
            best = 0
            r = self.rom(ja)
            for i in range(len(w)):
                o = ''.join(w[i:] + w[:i])
                best = max(best, difflib.SequenceMatcher(None, r, o).ratio())
                if self.spell(ja, o):
                    return 1
            return best
        # カタカナの名前：どの語もローマ字の名前の語のどれかと似ている
        ps = [self.rom(x) for x in re.split('[・＝=\\s]+', ja) if x]
        sc = [max(difflib.SequenceMatcher(None, p, x).ratio() for x in w) for p in ps]
        if len(ps) < 2 or max(difflib.SequenceMatcher(None, p, w[0]).ratio() for p in ps) < .7:   # 最初の語（公式では名字）が記事に無いものは決めない
            return 0
        return min(sc)


def events():
    """{日付: [大会]}。大会＝(ノーギか, [(区分, 順位, ローマ字か漢字の名前, 所属, つながっている日本語の名前)])。
    BJJ MATCH LOG の取り込み（data/matchlog）と data/podium.tsv・IBJJF の自動の取り込みから作る（build.py を動かさなくてよい）。"""
    T = lambda p: list(csv.DictReader(open(os.path.join(HERE, 'data', p), encoding='utf-8'), delimiter='\t')) if os.path.exists(os.path.join(HERE, 'data', p)) else []
    link = {(re.sub(r'\s+', ' ', r['name_en']).strip(), r['team']): r['name_ja'] for r in T('en_links.tsv')}
    ev = {}

    def add(key, date, name, div, pl, nm, team, ja=''):
        date = date if len(date) == 10 else DATES.get(name, '')
        if not date:
            return
        ng = 'nogi' in re.sub('[^a-z]', '', name.lower()) or 'ノーギ' in name
        nm = re.sub(r'^#\s*', '', re.sub(r'\s+', ' ', nm)).strip()
        ev.setdefault(key, (date, ng, name, []))[3].append((divja.div_ja(div), pl, nm, team, ja or link.get((nm, team), '') or (nm if JP.search(nm) else '')))
    d = {r['tid']: r['date'] for r in T('matchlog/dates.tsv')}
    t = {r['tid']: r for r in T('matchlog/tournaments.tsv')}
    for r in T('matchlog/podium.tsv'):
        e = t.get(r['tid'])
        if e and 'JBJJF' != e['federation']:
            add('m' + r['tid'], d.get(r['tid']) or e['date'], e['name'], r['division'], r['place'], r['name'], r['team'])
    for r in T('podium.tsv') + T('auto/ibjjf_gs/podium.tsv'):
        if r.get('promotion') in ('asjjf', 'sjjjf', 'sjjif', 'ibjjf', 'jjfj') and r.get('name_en') and 'btbrasil' not in (r.get('source_url') or ''):
            add(r['promotion'] + r['date'] + r['event_name_ja'], r['date'], r['event_name_ja'], r['division'], r['place'], r['name_en'], r['team'], r.get('name_ja') or '')
    day = collections.defaultdict(list)
    for date, ng, name, rows in ev.values():
        day[date].append((ng, name, rows))
    return day


def links(arts, log=sys.stderr):
    """記事 [(住所, 日付, 行)] から {(ローマ字の名前, 所属): {日本語の名前: [(住所, 近さ, 記事の所属)]}}"""
    Y = Yomi()
    day = events()
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    n = [0, 0, 0]
    for u, D, lines in arts:
        title = next((x for x in lines if '結果】' in x or '主な結果' in x), '')
        rows = btbrasil_podium.parse([f'【{x[1:]}】' if x.startswith('■') and '帯' in x else x for x in lines])
        evs = [e for k in range(-12, 4) for e in day.get((D + datetime.timedelta(k)).isoformat(), [])]
        print('記事', u, D, title[:60], len(rows), [e[1] for e in evs], file=log)
        for div, pl, nm, team in rows:
            c = canon(div)
            ng0 = c[4] or bool(re.search('ノーギ|no-?gi', title, re.I))
            cand = []
            for eng, _, prs in evs:
                for x in prs:
                    k = canon(x[0])
                    if x[1] == pl and k[:2] == c[:2] and (not c[3] or k[3] == c[3]) and (not c[2] or k[2] == c[2] or 'キッズ' in c[2] and 'キッズ' not in k[2]) and (eng or k[4]) == ng0:
                        cand.append(x)
            nm = nm.lstrip('、，, ')   # 昔の記事は「3位　A / 所属、B / 所属」の形
            nm2 = re.sub(r'\s', '', nm)
            if not JP.search(nm):
                continue
            if any(x[4].replace(' ', '') == nm2 for x in cand):
                n[0] += 1
                continue
            sc = sorted(((Y.score(nm, x[2]), x[2], x[3]) for x in cand if not x[4] and '..' not in x[2]), reverse=True)
            if sc and sc[0][0] >= (.86 if re.search('[一-龥]', nm) else .72) and (len(sc) < 2 or sc[1][1:] == sc[0][1:] or sc[1][0] < sc[0][0] - .15):
                n[1] += 1
                out[sc[0][1:]][nm2].append((u, round(sc[0][0], 2), team))
                continue
            # 区分の書き方が違う昔の記事（「マスター」＝Master 1、「シニア1」＝Master 2、階級の無いもの）：同じ大会・順位・男女・帯で、漢字の名前を最後まで読める人が1人だけのとき
            c2 = {(x[2], x[3]) for ng, _, prs in evs for x in prs if not x[4] and x[1] == pl and '..' not in x[2] and (not c[1] or canon(x[0])[:2] == c[:2])
                  and re.search('[一-龥]', nm) and len(nm2) >= 3 and len(Y.words(x[2])) >= 2 and Y.score(nm2, x[2]) == 1}
            if len({nkey(a) for a, _ in c2}) == 1 and not any(x[4].replace(' ', '') == nm2 for _, _, prs in evs for x in prs):
                n[1] += 1
                for a in c2:
                    out[a][nm2].append((u, 1, team))
            else:
                n[2] += 1
                print('合わない', div, pl, nm, team, [(round(a, 2), b, t) for a, b, t in sc[:3]], [(x[2], x[4]) for x in cand][:4] if not sc else '', file=log)
    print('もう同じ名前', n[0], '候補', n[1], '合わない', n[2], file=log)
    return out


# 記事の書き間違いなどで、つなぐと名前がおかしくなる人（名前の鍵）
NG = {'minami tsuzuruki', 'iwamatsu toshiro', 'bellotti luca', 'moises tsukayama', 'cheon joo', 'cheon jungho', 'noba rafael', 'francisco tuchia'}


def nkey(s):
    return ' '.join(sorted(re.findall('[a-z]+', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())))


def rows_of(out):
    """en_links_manual.tsv と同じ列の行。記事どうしで名前が食い違う人は入れない。"""
    r = []
    tot = collections.defaultdict(collections.Counter)   # 同じローマ字の名前に記事の書き方が2通り（「カレン」「ケルレン」）あれば、多い方にそろえる
    for (en, t), v in out.items():
        for ja, us in v.items():
            tot[nkey(en)][ja] += len(us)
    for (en, t), v in sorted(out.items()):
        if nkey(en) in NG or len(v) == 1 and tot[nkey(en)][next(iter(v))] < max(tot[nkey(en)].values()):
            continue
        if len(v) > 1:
            continue
        ja, us = next(iter(v.items()))
        pat = []
        for x in (t, us[0][2]):   # 支部名や「JAPAN」の有無の違いは同じジムとみなす（「Impacto Bjj Nagoya」と「IMPACTO JAPAN B.J.J」）。よくある語で始まる所属は全体が同じときだけ
            w = re.match(r"[A-Za-z]{5,}", x or '')
            if w and not re.match('(?i)(brazil|gracie|academ|japan|fight|check|tokyo|osaka|nagoya|jiujitsu|grappling|sports)', w[0]):
                pat.append('^' + w[0].lower())
            elif x:
                pat.append('^' + re.escape(x).replace('\\ ', ' ') + '$')
        r.append([en, '|'.join(dict.fromkeys(pat)), ja, f'同じ人（{us[0][0]} の記事と公式結果の同じ大会・区分・順位。読みも同じ）'])
    return r


def safe(rows):
    """カタカナの名前で、ほかの人とページが混ざりそうな行を外す（サイトの選手ページは名前ごとなので）：
    公式の名前の一部だけの書き方（「João Gabriel Galvão da Silva」に「ジョアオ・ガブリエル」）、2人以上のローマ字の名前に同じカタカナの名前が当たるもの、
    同じカタカナの名前の選手がほかのジムの所属ですでにいるもの。"""
    have = collections.defaultdict(set)
    for p in ('podium.tsv', 'matchlog/podium.tsv'):
        for r in csv.DictReader(open(os.path.join(HERE, 'data', p), encoding='utf-8'), delimiter='\t'):
            n = re.sub('[・\\s]', '', r.get('name_ja') or r.get('name') or '')
            if re.search('[ァ-ヶ]', n) and not re.search('[一-龥]', n):
                have[n].add(r.get('team') or '')
    who = collections.defaultdict(set)
    for r in rows:
        who[r[2]].add(nkey(r[0]))
    out = []
    for r in rows:
        if not re.search('[一-龥]', r[2]):
            n = re.sub('[・\\s]', '', r[2])
            if len(nkey(r[0]).split()) - len([x for x in re.split('[・＝=]', r[2]) if x]) >= 2 or len(who[r[2]]) > 1:
                continue
            if have.get(n) and not any(re.search(r[1], t, re.I) for t in have[n]):
                continue
        out.append(r)
    return out


AUTO = os.path.join(HERE, 'data', 'auto', 'btb_links', 'links.tsv')


def auto():
    """今月と先月の「【結果】…ASJJF…」の記事を読み、つながった人を data/auto/btb_links/links.tsv に足す（btb_links.yml が動かす）。BTB_MONTHS=「2024-01 2024-02」や「2023-01:2026-11」なら、その月の記事。"""
    import btbrasil_local as bl
    import ldblog_titles
    from common import fetch
    today = datetime.date.today()
    months = [today.strftime('%Y-%m'), (today.replace(day=1) - datetime.timedelta(1)).strftime('%Y-%m')]
    if os.environ.get('BTB_MONTHS'):
        months = []
        for w in os.environ['BTB_MONTHS'].split():
            a, b = (w.split(':') * 2)[:2]
            y, m = map(int, a.split('-'))
            while f'{y}-{m:02d}' <= b:
                months.append(f'{y}-{m:02d}')
                y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    arts = []
    for num, date, title in bl.titles(months):
        if re.search('結果|入賞|優勝', title) and not re.search('ASJJF|SJJJF|JBJJF|RIZIN|レポ', title):
            print('題名', date, num, title)   # ログで、まだ入れていない大会の記事を探すため
        # JJFJ（日本柔術連盟）の大会（ヒクソン・グレイシー杯・イースト／ウェスト・ジャパン・ジャパンオープン・JJFJ の全日本）も読む（公式の入賞はローマ字だけ。作業10 2026-12-25）
        if '結果' in title and re.search('ASJJF|SJJJF|SJJIF|IBJJF|DUMAU|ドゥマウ|アジア(ン)?・?(オープン|選手権)|JJFJ|ヒクソン|グレイシー杯|(イースト|ウェスト|サウス)・?ジャパン|ジャパン・?オープン', title, re.I) and date:
            u = bl.BASE + num + '.html'
            page = fetch(u)
            page = page.decode('euc-jp', 'replace') if isinstance(page, bytes) else page
            m = re.search(r'<h[23][^>]*>\s*(?:<[^>]+>)*[^<]*結果', page)
            arts.append((u, datetime.date(*map(int, date.split('-'))), [title] + clean(page[m.start() if m else 0:])))
    old = list(csv.reader(open(AUTO, encoding='utf-8'), delimiter='\t'))[1:] if os.path.exists(AUTO) else []
    new = {(r[0], r[1]): r for r in rows_of(links(arts))}
    new.update({(r[0], r[1]): r for r in old if JP.search(r[2]) and nkey(r[0]) not in NG})
    os.makedirs(os.path.dirname(AUTO), exist_ok=True)
    with open(AUTO, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['name_en', 'team', 'name_ja', 'note'])
        new = safe([new[k] for k in sorted(new)])
        w.writerows(new)
    print('つないだ人', len(old), '→', len(new))


def main():
    if sys.argv[1:] == ['--auto']:
        return auto()
    for r in safe(rows_of(links(pages(sys.argv[1:])))):
        print('\t'.join(r))


if __name__ == '__main__':
    main()
