"""Wikipedia（日本語）の選手の記事の「外部リンク」の節から、本人の SNS（X・Instagram）を集める（作業9 2026-12-25）。

Wikidata（fetchers/sns_wikidata.py）に X・Instagram が無い記事でも、記事の「外部リンク」の節に本人のアカウントが
{{Twitter|ユーザー名}}・{{Instagram|ユーザー名}} や [https://x.com/ユーザー名 …] の形で書いてあることが多い。
- 読むのは「外部リンク」の節だけ（本文の引用・出典の脚注に出るほかの人のアカウントを拾わないため）。
- ジム・道場・チーム・団体・連盟・興行などの行のアカウントは外す。
- 同じサービスで2つ以上のアカウントが残る記事は載せない（どれが本人か決められないため）。
- 3つ以上の記事に出るアカウント（団体やジムのもの）は外す。
使い方: python3 fetchers/sns_wikipedia.py  → data/sns/wikipedia.tsv（page, x, instagram）
      python3 fetchers/sns_wikipedia.py boxing  → ボクシングの選手（data/boxing*/bouts.tsv の名前と出典の記事）の記事から data/sns/official_jawiki_boxing.tsv（団体公式と同じ形。promotion=any）
      python3 fetchers/sns_wikipedia.py en  → 英語版のキックの選手の記事の External links から data/sns/official_enwiki.tsv（団体公式と同じ形）
GitHub Actions（.github/workflows/sns.yml）で毎月、Wikidata のあとに動かす。build.py は Wikidata の次に使う。
"""
import collections, csv, json, os, re, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {'User-Agent': 'japan-mma-record/1.0 (https://japan-mma-record.github.io/; japan.mma.record@gmail.com)'}
API = 'https://ja.wikipedia.org/w/api.php'

NG_LINE = re.compile(r'ジム|GYM|Gym|gym|道場|会館|チーム|TEAM|Team|団体|連盟|協会|興行|大会|プロモーション|事務所|所属|主催|番組|チャンネル|YouTube|ブログ|弟|兄|妻|夫|姉|妹|父|母')
NG_LINE_EN = re.compile(r'gym|team|academy|club|promotion|league|federation|association|brother|sister|wife|husband|father|mother|channel|youtube|podcast|company|camp\b', re.I)
NG_ID = {'home', 'intent', 'share', 'search', 'hashtag', 'i', 'explore', 'p', 'reel', 'stories', 'tv', 'accounts', 'web'}


def section(text, head='外部リンク'):
    """記事の wikitext から「外部リンク」（英語版は External links）の節だけを返す（次の同じ深さ以上の見出しまで）。"""
    m = re.search(r'^(=+)\s*' + head + r'\s*\1\s*$', text or '', re.M | re.I)
    if not m:
        return ''
    lv = len(m.group(1))
    rest = text[m.end():]
    n = re.search(r'^={1,%d}[^=].*?=+\s*$' % lv, rest, re.M)
    body = rest[:n.start()] if n else rest
    # 外部リンクの節の終わりのナビゲーションの箱・カテゴリは関係ない
    body = re.split(r'^\{\{(?:Normdaten|Authority control|DEFAULTSORT)|^\[\[Category:', body, flags=re.M | re.I)[0]
    return body


def accounts(line):
    """1行からアカウントを取り出す。(xs, igs)"""
    xs, igs = [], []
    for m in re.finditer(r'\{\{\s*(Twitter|X|Twitter-name|Instagram)\s*\|\s*(?:id\s*=\s*|name\s*=\s*)?([A-Za-z0-9_.]+)', line, re.I):
        (igs if m.group(1).lower() == 'instagram' else xs).append(m.group(2))
    for m in re.finditer(r'https?://(?:www\.|mobile\.)?(twitter\.com|x\.com|instagram\.com)/(?:#!/)?([A-Za-z0-9_.]+)', line, re.I):
        (igs if 'instagram' in m.group(1).lower() else xs).append(m.group(2))
    clean = lambda L: [a.rstrip('.') for a in L if a.lower() not in NG_ID]
    # X のユーザー名は英数字と _ の15字まで（「.」の入ったものは Instagram の名前の書き違いなので外す）
    return [a for a in clean(xs) if re.fullmatch(r'[A-Za-z0-9_]{1,15}', a)], [a for a in clean(igs) if len(a) <= 30]


def parse(text, en=False):
    """記事の wikitext から、本人のものと見なせる X・Instagram のアカウント（集合2つ）を返す（fetchers/test_all.py で確かめる）。"""
    xs, igs = set(), set()
    for line in section(text, 'External links' if en else '外部リンク').splitlines():
        if not re.search(r'twitter|instagram|x\.com|\{\{\s*X\s*\|', line, re.I):
            continue
        a, b = accounts(line)
        label = re.sub(r'https?://\S+', '', line)
        label = re.sub(r'\{\{\s*(?:Twitter|X|Instagram)[^}]*\}\}', '', label, flags=re.I)
        if NG_LINE.search(label) or (en and NG_LINE_EN.search(label)):
            continue
        xs.update(x.lower() for x in a)
        igs.update(x.lower() for x in b)
    return xs, igs


RESOLVED = {}   # 読んだ記事名 → 転送のあとの本当の記事名（Wikidata を引くときに使う）


def fetch(titles, api=API):
    q = {'action': 'query', 'prop': 'revisions', 'rvprop': 'content', 'rvslots': 'main', 'redirects': '1',
         'format': 'json', 'formatversion': '2', 'titles': '|'.join(titles)}
    for i in range(4):
        try:
            req = urllib.request.Request(api + '?' + urllib.parse.urlencode(q), headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.load(r)['query']
            back = {}
            for k in ('normalized', 'redirects'):
                for x in d.get(k, []):
                    back[x['to']] = back.get(x['from'], x['from'])
            out = {}
            for p in d.get('pages', []):
                revs = p.get('revisions') or []
                if revs:
                    out[back.get(p['title'], p['title'])] = revs[0]['slots']['main'].get('content', '')
                    RESOLVED[back.get(p['title'], p['title'])] = p['title']
            return out
        except Exception as e:
            print('retry', i, e, flush=True)
            time.sleep(10 * (i + 1))
    return None


def to_rows(found):
    """found: 記事名 → (xs, igs)。3つ以上の記事に出るアカウントを外し、1つに決まるものだけ行にする。"""
    cx = collections.Counter(a for xs, _ in found.values() for a in xs)
    ci = collections.Counter(a for _, igs in found.values() for a in igs)
    rows = []
    for t in sorted(found):
        xs = {a for a in found[t][0] if cx[a] <= 2}
        igs = {a for a in found[t][1] if ci[a] <= 2}
        x = next(iter(xs)) if len(xs) == 1 else ''
        ig = next(iter(igs)) if len(igs) == 1 else ''
        if x or ig:
            rows.append([t, x, ig])
    return rows


def main():
    pages = sorted({r['page'] for r in csv.DictReader(open(os.path.join(HERE, 'data', 'sb_wiki', 'rows.tsv'), encoding='utf-8'), delimiter='\t') if r.get('page')})
    print('記事', len(pages), flush=True)
    found, bad = {}, 0
    for k in range(0, len(pages), 40):
        res = fetch(pages[k:k + 40])
        if res is None:
            bad += 1
            continue
        for t, text in res.items():
            found[t] = parse(text)
        time.sleep(2)
    if bad > len(pages) / 40 / 2:
        sys.exit('!!! Wikipedia に半分以上つながらなかったので書き込まない')
    rows = to_rows(found)
    with open(os.path.join(HERE, 'data', 'sns', 'wikipedia.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['page', 'x', 'instagram'])
        w.writerows(rows)
    print('SNS のある記事', len(rows), 'X', sum(1 for r in rows if r[1]), 'Instagram', sum(1 for r in rows if r[2]))


def main_en():
    """英語版 Wikipedia のキックの選手の記事（data/enwiki_kick/rows.tsv。日本語の名前 ja_title 付き）の External links から集め、
    団体公式の選手ページと同じ形（data/sns/official_enwiki.tsv、promotion=any）に書く。build.py は、その日本語の名前の選手が
    サイトに1人だけ（柔術だけの選手を除く）のときに付ける（作業9 2026-12-25）。"""
    ja = {}
    for r in csv.DictReader(open(os.path.join(HERE, 'data', 'enwiki_kick', 'rows.tsv'), encoding='utf-8'), delimiter='\t'):
        if r.get('page') and r.get('ja_title'):
            ja.setdefault(r['page'], re.sub(r'\s*[(（][^)）]*[)）]$', '', r['ja_title']))   # 「イリアーナ・ヴァレンティーノ (格闘家)」の括弧は外す
    pages = sorted(ja)
    print('英語版の記事', len(pages), flush=True)
    found, bad = {}, 0
    for k in range(0, len(pages), 40):
        res = fetch(pages[k:k + 40], 'https://en.wikipedia.org/w/api.php')
        if res is None:
            bad += 1
            continue
        for t, text in res.items():
            found[t] = parse(text, en=True)
        time.sleep(2)
    if bad > len(pages) / 40 / 2:
        sys.exit('!!! 英語版 Wikipedia に半分以上つながらなかったので書き込まない')
    rows = [['any', 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(t.replace(' ', '_')), ja[t], x, ig] for t, x, ig in to_rows(found) if t in ja]
    with open(os.path.join(HERE, 'data', 'sns', 'official_enwiki.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['promotion', 'page_url', 'name_ja', 'x', 'instagram'])
        w.writerows(rows)
    print('英語版で SNS のある記事', len(rows))


def run_titles(titles, word, out_path, keep_old=False):
    """titles: 記事名の候補 → 選手の名前。記事を読み、本文の頭に word が無い記事は使わず、外部リンク・Wikidata の SNS を out_path に書く
    （団体公式と同じ形。promotion=any）。keep_old なら、今回の候補に無い名前の前回の行を残す（名前の一覧を入れ替えても前に見つけた分が消えないように）。"""
    pages = sorted(titles)
    print('記事の候補', len(pages), flush=True)
    found, bad = {}, 0
    for k in range(0, len(pages), 40):
        res = fetch(pages[k:k + 40])
        if res is None:
            bad += 1
            continue
        for t, text in res.items():
            if t in titles and word.search(text or ''):
                found[t] = parse(text)
        time.sleep(2)
    if bad > len(pages) / 40 / 2:
        sys.exit('!!! Wikipedia に半分以上つながらなかったので書き込まない')
    # Wikidata の X（P2002）・Instagram（P2003）も引き、1つに決まればそちらを先に使う（main() と同じ順。fetchers/sns_wikidata.py）
    wd = {}
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import sns_wikidata
        real = {RESOLVED.get(t, t): t for t in found}
        wx, wi = collections.defaultdict(set), collections.defaultdict(set)
        rl = sorted(real)
        for k in range(0, len(rl), 50):
            res = sns_wikidata.ask(rl[k:k + 50])
            if res:
                sns_wikidata.add(res, wx, wi)
            time.sleep(2)
        for rt, x, ig in sns_wikidata.to_rows(wx, wi):
            wd[real[rt]] = (x, ig)
    except Exception as e:
        print('Wikidata を引けなかった', e, flush=True)
    for t, (x, ig) in wd.items():
        xs, igs = found.get(t, (set(), set()))
        found[t] = ({x.lower()} if x else xs, {ig.lower()} if ig else igs)
    rows, seen = [], set()
    for t, x, ig in to_rows(found):
        nm = titles[t]
        if nm in seen:   # 同じ名前で2つの記事（「名前」と「名前 (ボクサー)」）が当たったら、先の1つだけ
            continue
        seen.add(nm)
        rows.append(['any', 'https://ja.wikipedia.org/wiki/' + urllib.parse.quote(t.replace(' ', '_')), nm, x, ig])
    if keep_old and os.path.exists(out_path):
        now = set(titles.values())
        prev = list(csv.reader(open(out_path, encoding='utf-8'), delimiter='\t'))[1:]
        rows += [r for r in prev if len(r) == 5 and r[2] not in now]
        rows.sort(key=lambda r: r[2])
    with open(out_path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['promotion', 'page_url', 'name_ja', 'x', 'instagram'])
        w.writerows(rows)
    print('SNS のある記事', len(rows), '→', os.path.basename(out_path))


BOX_WORD = re.compile(r'\[\[\s*(?:Category|カテゴリ)\s*:[^\]]*ボクサー')   # 記事のカテゴリに「…ボクサー」があるものだけ（同じ名前の別人の記事を避ける）


def main_boxing():
    """ボクシングの選手（世界・日本・OPBF の王座戦、新人王）の日本語版の記事の「外部リンク」の SNS（作業9 2026-12-25）。
    ボクシングの試合は data/sb_wiki の戦績表から来ていないので、main() では記事を読んでいなかった。
    読む記事：data/boxing*/bouts.tsv の出典の記事（試合の2人のどちらかと同じ名前のもの）と、王座戦（世界・日本・OPBF）に出た選手の名前そのものの記事・「名前 (ボクサー)」の記事。
    名前そのものの記事は同じ名前の別人の記事のことがあるので、カテゴリに「…ボクサー」が無い記事は使わない。
    団体公式と同じ形（data/sns/official_jawiki_boxing.tsv、promotion=any）に書くので、build.py はその名前の選手がサイトに1人だけのときに付ける。"""
    import glob
    titles = {}
    names = set()
    for fn in sorted(glob.glob(os.path.join(HERE, 'data', 'boxing*', 'bouts.tsv'))):
        for r in csv.DictReader(open(fn, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE):
            nm1, nm2 = (r.get('fighter1') or '').strip(), (r.get('fighter2') or '').strip()
            if 'shinjinou' not in fn:   # 新人王戦だけの選手（約9,000人）は記事がほぼ無いので、名前からは探さない（出典の記事だけ）
                names.update(n for n in (nm1, nm2) if n and not re.search(r'[A-Za-z]', n))
            u = r.get('url') or ''
            if 'ja.wikipedia.org/wiki/' in u:
                t = urllib.parse.unquote(u.split('/wiki/', 1)[1]).split('#')[0].replace('_', ' ')
                nm = re.sub(r'\s*[(（][^)）]*[)）]$', '', t)
                if nm in (nm1, nm2):
                    titles[t] = nm
    for nm in names:
        titles.setdefault(nm + ' (ボクサー)', nm)
        titles.setdefault(nm, nm)
    run_titles(titles, BOX_WORD, os.path.join(HERE, 'data', 'sns', 'official_jawiki_boxing.tsv'))


FIGHT_WORD = re.compile(r'\[\[\s*(?:Category|カテゴリ)\s*:[^\]]*(?:格闘家|キックボクサー|ボクサー|プロレスラー|空手家|柔術家|ムエタイ選手|レスリング選手|柔道家)')   # 記事のカテゴリで決める（本文に「キックボクシング」とあるだけの歌手などの記事を使わない）


def main_names():
    """data/sns/wiki_names.txt の選手の名前（このサイトに1人だけの名前で、柔術以外の試合が3つ以上〔初めは5つ以上。9回目は2つ以上で、前の一覧に無かった名前だけ〕・SNS がまだ無い選手。漢字を含む3字以上の名前と、「・」のある5字以上のカタカナの名前。作業9 が作る）の
    「名前」「名前 (格闘家)」の記事から集める（作業9 2026-12-25）。data/sb_wiki の戦績表に入っていない記事の選手のため。
    同じ名前の別人の記事を避けるため、カテゴリに「格闘家」「キックボクサー」「プロレスラー」などが無い記事は使わない（本文に「キックボクシング」とあるだけの歌手の記事に当たったため）。→ data/sns/official_jawiki_names.tsv"""
    titles = {}
    for l in open(os.path.join(HERE, 'data', 'sns', 'wiki_names.txt'), encoding='utf-8'):
        nm = l.strip()
        if nm:
            titles.setdefault(nm, nm)
            titles.setdefault(nm + ' (格闘家)', nm)
            titles.setdefault(nm + ' (キックボクサー)', nm)   # 作業9 2026-12-25 9回目：曖昧さ回避の括弧の多い2つも
            titles.setdefault(nm + ' (ボクサー)', nm)
    run_titles(titles, FIGHT_WORD, os.path.join(HERE, 'data', 'sns', 'official_jawiki_names.tsv'), keep_old=True)


EN_FIGHT_WORD = re.compile(r'\[\[\s*Category\s*:[^\]]*(?:mixed martial artists|kickboxers|boxers|Muay Thai practitioners|karateka|professional wrestlers|sambo practitioners|judoka|wrestlers)', re.I)


def main_ennames():
    """英語版 Wikipedia の選手の記事の External links（作業9 2026-12-27）。data/sns/en_names.tsv（fetchers/sns_en_names_list.py が作る。
    SNS の無い選手の英字の名前・日本語の名前・試合の相手の英字の名前）の「名前」「名前 (fighter)」「名前 (kickboxer)」の記事を読み、
    カテゴリに格闘技の選手の種類があり、本文に試合の相手の英字の名前が1つ以上出る記事だけ使う（同じ名前の別人の記事を避けるため）。
    → data/sns/official_enwiki_names.tsv（団体公式と同じ形、promotion=any。build.py はその日本語の名前の選手がサイトに1人だけのときに付ける）。前の回の行は残す。"""
    want = {}
    for r in csv.DictReader(open(os.path.join(HERE, 'data', 'sns', 'en_names.tsv'), encoding='utf-8'), delimiter='\t'):
        ops = [o for o in (r.get('opponents') or '').split('|') if o]
        for suf in ('', ' (fighter)', ' (kickboxer)', ' (boxer)'):
            want.setdefault(r['title'] + suf, (r['name_ja'], ops))
    pages = sorted(want)
    print('英語版の記事の候補', len(pages), flush=True)
    found, bad = {}, 0
    n_art = n_cat = 0
    for k in range(0, len(pages), 40):
        res = fetch(pages[k:k + 40], 'https://en.wikipedia.org/w/api.php')
        if res is None:
            bad += 1
            continue
        for t, text in res.items():
            if t not in want:
                continue
            n_art += 1
            if not EN_FIGHT_WORD.search(text or ''):
                continue
            n_cat += 1
            body = text or ''
            if not any(o in body for o in want[t][1]):
                continue
            found[t] = parse(text, en=True)
            print('記事', t, sorted(found[t][0]), sorted(found[t][1]), flush=True)
        time.sleep(2)
    print('読めた記事', n_art, '格闘技のカテゴリ', n_cat, '相手の名前も出る', len(found), flush=True)
    if bad > len(pages) / 40 / 2:
        sys.exit('!!! 英語版 Wikipedia に半分以上つながらなかったので書き込まない')
    out_path = os.path.join(HERE, 'data', 'sns', 'official_enwiki_names.tsv')
    rows, seen = [], set()
    for t, x, ig in to_rows(found):
        nm = want[t][0]
        if nm in seen:
            continue
        seen.add(nm)
        rows.append(['any', 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(t.replace(' ', '_')), nm, x, ig])
    if os.path.exists(out_path):
        prev = list(csv.reader(open(out_path, encoding='utf-8'), delimiter='\t'))[1:]
        rows += [r for r in prev if len(r) == 5 and r[2] not in seen]
        rows.sort(key=lambda r: r[2])
    with open(out_path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['promotion', 'page_url', 'name_ja', 'x', 'instagram'])
        w.writerows(rows)
    print('英語版で SNS のある記事', len(rows), flush=True)


if __name__ == '__main__':
    a = sys.argv[1:]
    main_ennames() if 'ennames' in a else main_en() if 'en' in a else main_boxing() if 'boxing' in a else main_names() if 'names' in a else main()
