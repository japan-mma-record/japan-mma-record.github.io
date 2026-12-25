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


def main():
    titles = [l.strip() for l in open(sys.argv[1], encoding='utf-8') if l.strip()]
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
