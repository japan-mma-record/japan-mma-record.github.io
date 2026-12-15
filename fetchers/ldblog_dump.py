"""ライブドアブログのカテゴリー（または月）の一覧の記事の本文を、文字だけで全部出す（調べもの用。peek.yml の enc=ldcat）。
引数は http://blog.livedoor.jp/paraestra_news/archives/cat_50026496.html のような一覧の URL。
出る形は「=== 番号<TAB>日付<TAB>題名」の行のあとに本文の行。題名に6団体（JBJJF など）の名前がある記事は出さない（作業D の担当）。作業F 2026-12-15"""
import html, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ldblog_titles import UA, dec, titles

SIX = re.compile(r'JBJJF|IBJJF|ASJJF|SJJJF|SJJIF|JJFJ|DUMAU', re.I)


def get(u):
    r = b''
    for _ in range(3):
        r = subprocess.run(['curl', '-sL', '--max-time', '60', '-A', UA, u], capture_output=True).stdout
        if len(r) > 2000:
            break
    return dec(r)


def body(page):
    m = (re.search(r'(?s)<div class="article-body-inner">(.*?)<!-- /記事本文 -->', page)
         or re.search(r'(?s)<div class="(?:article-body-inner|article-body|mainbody|main)">(.*?)(?:</article>|<div class="(?:article_tags|comblogbodybottom|menu)"|<div class="(?:article-footer|posted|related)|「[^」]*」カテゴリの最新記事)', page))
    b = re.sub(r'(?is)<(script|style)\b.*?</\1>|<!--.*?-->', '', m.group(1) if m else '')
    b = html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'(?i)<br\s*/?>|</p>|</div>|</li>|</tr>|</h\d>', '\n', b)))
    return [x.strip(' \t　\xa0\r') for x in b.split('\n') if x.strip(' \t　\xa0\r')]


def arts(u):
    out, seen, p = [], set(), 1
    while p < 200:
        new = [x for x in titles(get(f'{u}?p={p}')) if x[0] not in seen]
        if not new:
            break
        seen |= {x[0] for x in new}
        out += new
        p += 1
    return out


def main(urls):
    six, done = 'six' in urls, set()   # 引数に six と書くと、逆に6団体の記事だけを出す（作業G 2026-12-16）
    every = 'all' in urls   # all と書くと題名で分けずに全部出す
    urls = [u for u in urls if u not in ('six', 'all')]
    for u in urls:
        a = [x for x in arts(u) if x[0] not in done]
        done |= {x[0] for x in a}
        use = [x for x in a if every or bool(SIX.search(x[2])) == six]
        print('==', u, len(a), '読む', len(use), flush=True)
        base = u.rsplit('/', 1)[0]
        with ThreadPoolExecutor(5) as ex:
            for x, pg in zip(use, ex.map(lambda x: get(f'{base}/{x[0]}.html'), use)):
                print('=== ' + '\t'.join(x))
                print('\n'.join(body(pg)), flush=True)


if __name__ == '__main__':
    main(sys.argv[1:])
