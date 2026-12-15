"""柔術の6団体（JBJJF・ASJJF・SJJJF・IBJJF の日本の大会・SJJIF・JJFJ）の大会の一覧を、公式の大会一覧と
このサイトの大会（ビルドした _site/）とで突き合わせ、data/bjj_events_master.tsv に書く（作業D、2026-12-14）。

使い方: python3 build.py のあとに python3 fetchers/bjj_master.py
  入力：data/bjj_official/*.tsv（団体ごとの公式の大会一覧。promotion, date, name, venue, url, note）
        - jbjjf.tsv … www.jbjjf.com/category/news/result/ の全ページ（結果の記事。日付は記事の年月）
        - asjjf.tsv … www.asjjf.org/main/eventsBySeason/（2013〜2026年の季節ごとの「過去大会」）のうち、大会場所が Japan のもの。
                      名前が「Sjjif …」の大会は sjjif、「Sjjjf …」の大会は sjjjf とする
        - ibjjf.tsv … ibjjf.com/events/results の大会名に日本の地名・Asia・Japan が入るもの（日付は年だけ）
        - jjfj.tsv  … 日本柔術連盟（Smoothcomp。読めた分だけ）
        data/bjj_master_notes.tsv（url, note）… 調べて分かった大会ごとの事情（開催されなかった・ワンマッチの大会など）
        _site/data/events.json・_site/pd/<大会id>.json（入賞者）
  出力：data/bjj_events_master.tsv（団体, 日付, 大会名, 会場, 結果の出典URL, サイトの大会id, 状態）
        状態：「入賞者あり N件」「入賞者あり N件・区分の抜け M件」「入賞者なし」「サイトに無い」「団体戦」など
        最後に、団体ごとの「一覧の大会数／入賞者がそろった大会数／残り」を出す。
突き合わせ：①結果の出典URLが同じ（末尾の / を問わない） ②IBJJF の大会番号（ibjjf.com/events/N・ibjjfdb.com/ChampionshipResults/N）
  ③ASJJF の大会番号（asjjf.org の eventInfo/N・eventResults/N） ④同じ団体（asjjf・sjjjf・sjjif は1つとみる）で日付が同じ・
  道着/ノーギが同じ・名前がよく似ている（JBJJF は記事の年月から60日以内）
"""
import collections, difflib, glob, json, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, 'data')
SITE = os.path.join(HERE, '_site')
GROUP = {'asjjf': 'asjjf', 'sjjjf': 'asjjf', 'sjjif': 'asjjf', 'jbjjf': 'jbjjf', 'groundimpact': 'jbjjf', 'ibjjf': 'ibjjf', 'jjfj': 'jjfj'}
ORDER = ['jbjjf', 'asjjf', 'sjjjf', 'ibjjf', 'sjjif', 'jjfj']
BELT = re.compile(r'白|青|紫|茶|黒|灰|黄|橙|緑|オレンジ|グレー|イエロー|グリーン|white|blue|purple|brown|black|gr[ae]y|yellow|orange|green|ビギナー|アドバンス|エキスパート|インターミディエイト|beginner|advance|expert|intermediate|ノービス|novice|フリー', re.I)
WEIGHT = re.compile(r'級|kg|lb|オープン|無差別|open|absolute|ルースター|フェザー|ライト|ミドル|ヘビー|ガロ|プルーマ|ペナ|レーヴィ|メジオ|ペサード|ブルーマ|super|light|feather|middle|heavy|rooster', re.I)


# 子どもの部（プレミリン・ミリン・インファンチウなど）は、昔の JBJJF の大会では帯の区別が無く体重だけ（作業D 2026-12-14）
KIDS = re.compile(r'プレミリン|ミリン|インファ|インファウティウ|ピーウィー|マイティー?マイト|キッズ|kids|mirim|infant|pee[\s-]*wee|mighty', re.I)


def divok(d, promo=''):
    d = unicodedata.normalize('NFKC', d or '')
    if not WEIGHT.search(d):
        return False
    return bool(BELT.search(d) or promo == 'jjfj' or KIDS.search(d))   # JJFJ（JJIF の寝技）は全帯合同


def read_tsv(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8') as f:
        lines = f.read().split('\n')
    hd = lines[0].split('\t')
    return [dict(zip(hd, l.split('\t'))) for l in lines[1:] if l.strip()]


def nu(u):
    return re.sub(r'^https?://(www\.)?', '', (u or '').split('?')[0].split('#')[0]).rstrip('/').lower()


def ibk(u):
    m = re.search(r'ibjjf(?:db)?\.com/(?:events|ChampionshipResults)/(\d+)', u or '')
    return 'ibjjf#' + m.group(1) if m else None


def ask(u):
    m = re.search(r'(?<!dumau\.)asjjf\.org/main/event(?:Info|Results)/(\d+)', u or '')
    return 'asjjf#' + m.group(1) if m else None


def dn(x):
    x = unicodedata.normalize('NFKC', x or '').lower()
    x = re.sub(r'^(asjjf|sjjjf|sjjif)\s+', '', x)
    return re.sub(r'[\s・･()（）/.\-]', '', x)


def nogi(x):
    return bool(re.search(r'no-?gi|ノーギ', x or '', re.I))


def main():
    ev = json.load(open(os.path.join(SITE, 'data', 'events.json'), encoding='utf-8'))
    pdset = set(json.load(open(os.path.join(SITE, 'data', 'meta.json'), encoding='utf-8')).get('pd') or [])
    site = [e for e in ev if e[2] in GROUP]
    byurl, bykey = {}, {}
    for e in site:
        for u in e[5]:
            byurl.setdefault(nu(u), e[0])
            for k in (ibk(u), ask(u)):
                if k:
                    bykey.setdefault(k, e[0])
    # 別の団体の大会として入っているもの（JHOOD CUP など）も、公式の大会番号が同じなら当てる
    for e in ev:
        if e[2] not in GROUP:
            for u in e[5]:
                for k in (ibk(u), ask(u)):
                    if k:
                        bykey.setdefault(k, e[0])
    sid = {e[0]: e for e in site}

    def pods(k):
        if k not in pdset:
            return []
        try:
            return json.load(open(os.path.join(SITE, 'pd', k + '.json'), encoding='utf-8'))
        except OSError:
            return []

    # 公式の結果ページの入賞者の数（data/matchlog/tournaments.tsv の podiums。ASJJF の大会番号ごと）
    MLP = {}
    for t in read_tsv(os.path.join(DATA, 'matchlog', 'tournaments.tsv')):
        k = ask(t.get('official_url'))
        if k and (k not in MLP or MLP[k] == '0'):
            MLP[k] = t.get('podiums') or '0'
    # 調べて分かった大会ごとの事情（開催されなかった・ワンマッチの大会など。url, note）
    NOTE = {nu(r['url']): r['note'] for r in read_tsv(os.path.join(DATA, 'bjj_master_notes.tsv'))}
    off = []
    for p in sorted(glob.glob(os.path.join(DATA, 'bjj_official', '*.tsv'))):
        off += read_tsv(p)
    used = collections.Counter()
    out = []
    # 1回目：出典の URL・大会番号で決まるもの
    keyk = []
    for r in off:
        u = r.get('url', '')
        k = byurl.get(nu(u)) or bykey.get(ibk(u) or '') or bykey.get(ask(u) or '')
        keyk.append(k or '')
        if k:
            used[k] += 1
    # 2回目：URL で決まらなかった大会は、まだどの公式の大会にも当たっていないサイトの大会から、名前のよく似た順に当てる
    KW = re.compile(r'para|パラ|deaf|special|kids|キッズ|master|マスター', re.I)
    cand = []
    for i, (r, k) in enumerate(zip(off, keyk)):
        if k:
            continue
        g = GROUP.get(r['promotion'], r['promotion'])
        d = r.get('date', '')
        for e in site:
            if used[e[0]] or GROUP.get(e[2]) != g or nogi(e[3]) != nogi(r['name']):
                continue
            if sorted(set(x.lower()[:4] for x in KW.findall(e[3]))) != sorted(set(x.lower()[:4] for x in KW.findall(r['name']))):
                continue
            if len(d) == 10:
                if e[1] != d:
                    continue
            elif not e[1].startswith(d[:4]):
                continue
            sc = difflib.SequenceMatcher(None, dn(e[3]), dn(r['name'])).ratio()
            if sc >= 0.8 or (len(d) == 10 and sc >= 0.4):
                cand.append((sc, i, e[0]))
    for sc, i, k in sorted(cand, reverse=True):
        if keyk[i] or used[k]:
            continue
        keyk[i] = k
        used[k] += 1
    for r, k in zip(off, keyk):
        u = r.get('url', '')
        st = ''
        if r.get('note'):
            st = r['note']
        if k:
            ps = pods(k)
            if ps and (r.get('note') or '').startswith('一部'):
                st = f'入賞者の一部 {len(ps)}件（{r["note"]}）'
            elif ps and NOTE.get(nu(u), '').startswith('一部'):
                st = f'入賞者の一部 {len(ps)}件（{NOTE[nu(u)]}）'
            elif ps:
                miss = sum(1 for p in ps if not divok(p[0], r['promotion']))
                st = f'入賞者あり {len(ps)}件' + (f'・区分の抜け {miss}件' if miss else '') + (f'（{st}）' if st else '')
            else:
                st = st or '入賞者なし'
        else:
            n = MLP.get(ask(u) or '')
            if st:
                pass
            elif NOTE.get(nu(u)):
                st = NOTE[nu(u)]
            elif re.match(r'\s*(art|a r t)\b', r['name'], re.I):
                st = 'ワンマッチの大会（入賞者の区分が無い）'
            elif n == '0':
                st = 'サイトに無い（公式の結果ページに入賞者が出ていない）'
            elif re.search(r'seminar|world cup', r['name'], re.I):
                st = '試合の大会ではない（セミナー・式典）'
            else:
                st = 'サイトに無い'
        e = sid.get(k)
        out.append([r['promotion'], (e[1] if e and len(e[1]) == 10 else r.get('date', '')), r['name'],
                    r.get('venue') or (e[4] if e else ''), u, k, st])
    # 公式の一覧に無いサイトの大会（日本の大会だけ。IBJJF は日本の会場のものだけ）
    for e in site:
        if used[e[0]]:
            continue
        if e[2] == 'ibjjf' and not re.search(r'Japan|Tokyo|Asia|Nagoya|Osaka|Kyoto|東京|日本', e[3] + e[4]):
            continue
        if e[2] in ('asjjf', 'sjjjf', 'sjjif') and not any('asjjf.org' in u for u in e[5]):
            pass
        ps = pods(e[0])
        st = (f'入賞者あり {len(ps)}件' if ps else '入賞者なし') + '（公式の一覧で見つからない）'
        nt = next((NOTE[nu(u)] for u in e[5] if NOTE.get(nu(u), '').startswith('一部')), '')
        if ps and nt:
            # 記事など一部だけの出典で作った大会（作業D 2026-12-15）
            st = f'入賞者の一部 {len(ps)}件（{nt}）'
        out.append([e[2], e[1], e[3], e[4], ' '.join(e[5][:1]), e[0], st])
    out.sort(key=lambda x: (ORDER.index(x[0]) if x[0] in ORDER else 99, x[1], x[2]))
    with open(os.path.join(DATA, 'bjj_events_master.tsv'), 'w', encoding='utf-8') as f:
        f.write('団体\t日付\t大会名\t会場\t結果の出典URL\tサイトの大会id\t状態\n')
        for x in out:
            f.write('\t'.join(str(c).replace('\t', ' ').replace('\n', ' ') for c in x) + '\n')
    summ = collections.OrderedDict()
    for x in out:
        s = summ.setdefault(x[0], collections.Counter())
        s['一覧'] += 1
        if x[6].startswith('入賞者あり'):
            s['そろった'] += 1
        elif x[6].startswith('入賞者の一部'):
            s['一部だけ'] += 1
        elif re.match(r'団体戦|IBJJF・海外|ADCC|開催されなかった|ワンマッチ|試合の大会ではない|同じ大会がほかの行', x[6]):
            s['対象外'] += 1
        else:
            s['残り'] += 1
        if '区分の抜け' in x[6]:
            s['区分の抜けのある大会'] += 1
    for p, s in summ.items():
        print(p, dict(s))
    return summ


if __name__ == '__main__':
    main()
