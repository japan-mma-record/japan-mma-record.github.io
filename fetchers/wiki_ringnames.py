"""日本語版 Wikipedia の選手の記事から、その人の名前の書き方（記事名・情報欄のリングネーム・本名・name・realname・
冒頭の太字の名前・この記事への転送〔リダイレクト〕の名前）を集める（作業4 2026-12-26。選手ページのまとめの調べもの用）。

1つの記事の2つの名前が、このサイトの2つの選手ページになっていれば「同じ人が2ページに分かれた」候補になる（fetchers/wiki_ringname_pairs.py）。
使い方（GitHub Actions の .github/workflows/wiki_ringnames.yml から）：
  python3 fetchers/wiki_ringnames.py 記事名の一覧.txt > 名前.tsv     （記事名, 種類, 名前）
記事名の一覧は、作るときは data/sb_wiki/rows.tsv の1列目（戦績表のある記事）などから。
"""
import re, sys, time, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_wiki as W

FIELDS = r'(?:リングネーム|本名|name|realname|birth_name|名前|通称|別名|愛称|other_names|nickname|ニックネーム)'


def clean(s):
    s = re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'\{\{[^{}]*\}\}', '', s)
    s = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', s)
    s = re.sub(r"'''?", '', s)
    return s


def names_of(text):
    out = []
    for m in re.finditer(r'^\s*\|\s*(' + FIELDS + r')\s*=\s*(.*)$', text, flags=re.M):
        k, v = m.group(1), clean(m.group(2))
        for part in re.split(r'<br\s*/?>|、|／|/', v):
            part = re.sub(r'[（(].*?[）)]', '', part).strip(' 　"“”')
            if 1 < len(part) <= 30:
                out.append((k, part))
    body = re.sub(r'\{\{[^{}]*(?:\{\{[^{}]*\}\}[^{}]*)*\}\}', '', text[:20000], flags=re.S)
    lead = body.strip().split('\n\n')[0][:600]
    for m in re.finditer(r"'''(.+?)'''", lead):
        v = clean(m.group(1)).strip(' 　"“”')
        if 1 < len(v) <= 30:
            out.append(('太字', v))
    return out


def redirects_to(titles, lang='ja'):
    out = {}
    titles = sorted(set(titles))
    for i in range(0, len(titles), 50):
        c = {}
        while True:
            j = W.api(lang, prop='redirects', rdlimit='max', rdnamespace='0', redirects='1', titles='|'.join(titles[i:i + 50]), **c)
            for p in j['query'].get('pages', {}).values():
                for r in p.get('redirects') or []:
                    out.setdefault(p['title'], []).append(r['title'])
            if 'continue' not in j:
                break
            c = j['continue']
        time.sleep(1)
    return out


CATS = ['Category:日本の総合格闘家', 'Category:日本の女子総合格闘家', 'Category:日本のキックボクサー', 'Category:日本の女子キックボクサー',
        'Category:日本の男子プロレスラー', 'Category:日本の女子プロレスラー', 'Category:日本の柔術家', 'Category:日本のムエタイ選手',
        'Category:日本のボクサー', 'Category:日本のシュートボクサー', 'Category:総合格闘家', 'Category:キックボクサー',
        'Category:ブラジリアン柔術家', 'Category:ムエタイ選手', 'Category:ブレイキングダウン']
SUB = r'格闘|キック|プロレス|柔術|ムエタイ|ボクサー|シュートボクシング|修斗|パンクラス|RIZIN|PRIDE|K-1|UFC|ONE'


def cat_titles(skip):
    """カテゴリ（CATS と、その下の格闘技のカテゴリ 2段まで）の記事名。skip にある記事は除く。"""
    seen, todo, out = set(), [(c, 0) for c in CATS], set()
    while todo:
        c, d = todo.pop(0)
        if c in seen:
            continue
        seen.add(c)
        try:
            ps, subs = W.members(c)
        except SystemExit:
            continue
        out |= set(ps)
        if d < 2:
            todo += [(x, d + 1) for x in subs if re.search(SUB, x)]
    return sorted(out - skip)


def main():
    titles = [l.strip() for l in open(sys.argv[1], encoding='utf-8') if l.strip()]
    if len(sys.argv) > 2 and sys.argv[2] == 'cats':   # 一覧のファイルの記事は除いて、カテゴリの記事だけ読む
        titles = cat_titles(set(titles))
    red = {}
    tx = W.texts(titles, 'ja', red)
    for a, b in red.items():
        print(b, '要求した名前', a, sep='\t')
    for t, x in sorted(tx.items()):
        print(t, '記事名', re.sub(r'\s*\(.*\)$', '', t), sep='\t')
        for k, v in names_of(x):
            print(t, k, v, sep='\t')
    for t, rs in sorted(redirects_to(list(tx)).items()):
        for r in rs:
            print(t, '転送', re.sub(r'\s*\(.*\)$', '', r), sep='\t')


if __name__ == '__main__':
    main()
