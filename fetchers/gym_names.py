"""ジムのページ（帯昇格者の一覧・大会結果・ブログ・対戦表）に書かれた漢字の名前から、公式結果のローマ字の名前の選手の漢字を見つける道具。（作業H 8回目 2026-12-16）

gym_links.py は「大会・区分・順位」まで同じものを探すが、こちらは「同じジムで、姓も名も読みが同じ漢字の名前」を探す。帯昇格者の一覧のように、大会の無いページにも使える。

使い方（先に python3 build.py。pip install pykakasi）:
  1. python3 fetchers/gym_names.py dump <フォルダ> "<URL> <URL> …"
     .github/workflows/textdump.yml でページを文字にして <フォルダ>/ に入れる（gh が要る。{1-20} で番号を広げられる。1回60ページくらいまで。403 や robots で断られたサイトは読まない）。
     WordPress のサイトは https://<サイト>/wp-json/wp/v2/posts?search=<語>&per_page=100&_fields=id,date,link,title,content でまとめて読める。
  2. python3 fetchers/gym_names.py scan '<所属の正規表現>' <ファイル> …
     そのジムのローマ字の名前の選手と、読みの合う漢字の名前の候補を出す（4＝辞書の読み、3＝漢字1字ずつの読み。3 は必ず目で見る）。
     「漢字（かな）」「漢字 Romaji」と並んでいるページなら、その読みがいちばん確か。
  3. 目で確かめた行を「fighter_id|漢字の名前|出典の URL」でファイルに書き、
     python3 fetchers/gym_names.py add <ファイル>        … data/en_links_manual.tsv に足す行を見るだけ
     python3 fetchers/gym_names.py add <ファイル> write  … 書き足す。「既にある名前」と出たら、同じ人か確かめる（別の人なら data/split_person.tsv）
  4. python3 fetchers/en_links.py → python3 build.py → python3 fetchers/test_all.py
注意：data/same_person.tsv に「〜 → ローマ字の名前」の行があると、漢字にした名前がローマ字に戻る。add がその行を知らせるので、まとめ先を漢字に書きかえる。
"""
import base64, collections, csv, datetime, functools, glob, io, json, os, re, subprocess, sys, tarfile, time, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'fetchers')]
JP = re.compile(r'[ぁ-んァ-ヶ一-龥々]')
REPO = 'repos/japan-mma-record/japan-mma-record.github.io'


def tsv(p):
    p = os.path.join(ROOT, 'data', p)
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t')) if os.path.exists(p) else []


def dump(out, urls):
    gh = lambda *a: subprocess.run(['gh', 'api', *a], capture_output=True, text=True, errors='replace', check=True).stdout
    t = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    before = set(gh(f'{REPO}/actions/workflows/textdump.yml/runs?per_page=20', '--jq', '.workflow_runs[].id').split())
    gh('-X', 'POST', f'{REPO}/actions/workflows/textdump.yml/dispatches', '-f', 'ref=main', '-f', f'inputs[urls]={urls}', '-f', 'inputs[links]=1', '-f', 'inputs[delay]=1')
    run = None
    while not run:   # ほかの担当も同じ workflow を使うので、同じときに2つ動かすと取り違えることがある（出てきた住所で確かめる）
        time.sleep(8)
        new = [x for x in gh(f'{REPO}/actions/workflows/textdump.yml/runs?per_page=20&created=%3E%3D{t}', '--jq', '.workflow_runs[].id').split() if x not in before]
        run = new[-1] if new else None
    while gh(f'{REPO}/actions/runs/{run}', '--jq', '.status').strip() != 'completed':
        time.sleep(8)
    job = gh(f'{REPO}/actions/runs/{run}/jobs', '--jq', '.jobs[0].id').strip()
    ls = [re.sub(r'^\S+Z ', '', x) for x in gh(f'{REPO}/actions/jobs/{job}/logs').split('\n')]
    for x in ls:
        if x.startswith(('ERR ', '時間切れ')):
            print(x[:200])
    a, b = max(i for i, x in enumerate(ls) if x == 'BEGIN'), max(i for i, x in enumerate(ls) if x == 'END')
    os.makedirs(out, exist_ok=True)
    n = 0
    for m in (tf := tarfile.open(fileobj=io.BytesIO(base64.b64decode(''.join(ls[a + 1:b]))))):
        if not m.isfile() or '/' in m.name:
            continue
        d = tf.extractfile(m).read()
        if 'wp_json' in m.name:   # WordPress の JSON は \uXXXX のままなので、読める字にする
            s = re.sub(r'\\u([0-9a-f]{4})', lambda k: chr(int(k[1], 16)), d.decode('utf-8', 'replace')).replace('\\n', '\n').replace('\\/', '/')
            d = s.encode('utf-16', 'surrogatepass').decode('utf-16', 'replace').encode()
        open(os.path.join(out, m.name), 'wb').write(d)
        n += 1
    print(f'{n}ページ → {out}')


def load():
    import bjj_same_candidates as C
    F, by = C.load()
    jan = collections.defaultdict(list)
    for f in by:
        if JP.search(F[f][0]):
            jan[re.sub(r'\s', '', F[f][0])].append(f)

    def show(f):
        v = sorted(by[f], key=lambda r: r[1])
        return f'{F[f][0]}（{len(v)}件 {v[0][1][:7]}〜{v[-1][1][:7]} {v[0][3]}→{v[-1][3]} {v[-1][6]}）'
    return F, by, jan, show


def ascii_(s):
    return unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode()


def scan(gym, files):
    import en_links as EL
    F, by, jan, show = load()
    dic, sur = collections.defaultdict(set), collections.defaultdict(set)
    for r in tsv('name_readings.tsv'):
        dic[r['kanji']] |= {EL.rn(x) for x in r['readings'].split()}
    for r in tsv('en_links.tsv'):   # これまでにつながった選手の姓の読み
        ja, w = r['name_ja'], re.findall('[a-z]+', r['name_en'].lower())
        for i in range(1, min(4, len(ja))) if len(w) == 2 and re.match('[一-龥]', ja) else ():
            for x, y in (w, w[::-1]):
                if EL.rn(EL.rom(ja[:i])) == EL.rn(x) or EL.rn(EL.rom(ja[i:])) == EL.rn(y):
                    sur[ja[:i]].add(EL.rn(x))

    @functools.lru_cache(None)
    def sei(a):
        return {EL.rn(EL.rom(a))} | sur.get(a, set()) | dic.get(a, set())

    @functools.lru_cache(None)
    def mei(g, b):
        return 2 if EL.rn(EL.rom(g)) == b or b in dic.get(g, ()) else 1 if EL.composes(g, b) else 0
    G, who = re.compile(gym, re.I), collections.defaultdict(list)
    for f, v in by.items():
        if JP.search(F[f][0]) or not any(G.search(r[6]) for r in v):
            continue
        w = [EL.rn(x) for x in re.findall('[A-Za-z]+', ascii_(v[0][5]))]
        if len(w) == 2:
            who[w[0]].append((f, w[1]))
            who[w[1]].append((f, w[0]))
    END = re.compile('選手|君|さん|くん|先生|優勝|準優|[ぁ-んァ-ヴ]|代表|会員|初段|[三二一]位|[白青紫茶黒]帯')
    hit = collections.defaultdict(dict)
    for p in files:
        t = unicodedata.normalize('NFKC', open(p, encoding='utf-8', errors='replace').read())
        near = lambda m: re.sub(r'\s+', ' ', t[max(0, m.start() - 30):m.end() + 40])
        cand = [(m[1], m[2], near(m)) for m in re.finditer(r'([一-龥々ヶ]{1,4})[ 　]([一-龥々ァ-ヴーぁ-ん]{1,5})(?![一-龥々])', t)]
        for m in re.finditer(r'[一-龥々]{2,9}[ぁ-んァ-ヴー]{0,4}', t):
            k = m[0]
            for a in range(len(k) - 1):
                if a and not re.search('選手|代表|先生|級|帯|勝|位|名|男子|女子|歳|年生$', k[:a][-2:]):
                    continue
                for i in range(a + 1, min(a + 4, len(k))):
                    if any(s in who for s in sei(k[a:i])):
                        cand += [(k[a:i], k[i:j], near(m)) for j in range(i + 1, min(i + 5, len(k) + 1)) if j == len(k) or END.match(k[j:])]
        for a, b, c in cand:
            for s in sei(a):
                for f, g in who.get(s, ()):
                    if mei(b, g):
                        hit[f].setdefault(a + b, (2 + mei(b, g), c, os.path.basename(p)))
    for f, x in sorted(hit.items(), key=lambda k: -max(v[0] for v in k[1].values())):
        for n, (s, c, p) in x.items():
            print(s, f, show(f), n, c, p[-60:], '既にあるページ：' + ' '.join(show(y) for y in jan[n]) if n in jan else '', sep=' | ')


def add(path, write):
    import en_links as EL
    F, by, jan, show = load()
    raw = collections.defaultdict(set)
    for p in ['podium.tsv', 'matchlog/podium.tsv'] + [os.path.relpath(x, os.path.join(ROOT, 'data')) for x in glob.glob(os.path.join(ROOT, 'data', 'auto', '*', 'podium.tsv'))]:
        for r in tsv(p):
            for n in (r.get('name_en'), r.get('name_ja'), r.get('name')):
                if n and not JP.search(n):
                    raw[EL.name_key(n)].add((r.get('team') or '').strip())
    back = {EL.name_key(r['to']): (p, r['name'], r['to']) for p in ('same_person.tsv', 'aliases.tsv', 'bjj_same_page.tsv') for r in tsv(p) if r.get('to') and not JP.search(r['to'])}
    out = []
    for l in open(path, encoding='utf-8'):
        if l.count('|') < 2:
            continue
        f, ja, u = l.strip().split('|')[:3]
        if f not in by:
            print('その番号の選手が無い', f, ja)
            continue
        ct = {r[6] for r in by[f] if r[6]}
        for n in sorted({re.sub(r'\s+', ' ', r[5]).strip() for r in by[f] if not JP.search(r[5])}):
            ts = sorted(t for t in raw[EL.name_key(n)] if t and (t in ct or EL.canon(t) in ct or EL.tk(EL.canon(t)) in {EL.tk(c) for c in ct}))
            if ts:
                out.append('\t'.join([n, '^(' + '|'.join(re.escape(t).replace('\\ ', ' ').replace('\\-', '-') for t in ts) + ')$', ja,
                                      f'同じ人（{u} に漢字の名前。読み・所属が同じで、ローマ字の名前・大会・帯・時期も合う）作業H {datetime.date.today()}']))
            else:
                print('元の所属が見つからない（トーナメント表だけの選手なら data/same_person.tsv に書く）', f, n)
            if EL.name_key(n) in back:
                print('まとめ先がローマ字の行がある（漢字に書きかえる）', *back[EL.name_key(n)])
        if jan.get(ja):
            print('既にある名前', show(f), '<>', *[show(x) for x in jan[ja]])
    print('\n'.join(out))
    if write:
        open(os.path.join(ROOT, 'data', 'en_links_manual.tsv'), 'a', encoding='utf-8').write('\n'.join(out) + '\n')


if __name__ == '__main__':
    m, a = (sys.argv[1] if len(sys.argv) > 1 else ''), sys.argv[2:]
    if m == 'dump':
        dump(a[0], ' '.join(a[1:]))
    elif m == 'scan':
        scan(a[0], a[1:])
    elif m == 'add':
        add(a[0], len(a) > 1)
    else:
        print(__doc__)
