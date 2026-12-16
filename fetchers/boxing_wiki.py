#!/usr/bin/env python3
"""日本人選手のプロボクシング世界タイトルマッチ（WBA・WBC・IBF・WBO）を、日本語版 Wikipedia の選手の記事の戦績表から取り込む（作業J、2026-12-17 から）。
GitHub の自動実行（.github/workflows/boxing_wiki.yml）で毎週動く。Python の標準機能だけで動く。

  python3 fetchers/boxing_wiki.py fetch <フォルダ>   … 記事の元の文章を <フォルダ>/pages.json に集める（ネットが要る）
  python3 fetchers/boxing_wiki.py parse <フォルダ>   … pages.json を読んで data/boxing/events.tsv・bouts.tsv を作る
"""
import json, os, re, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = 'https://ja.wikipedia.org/w/api.php'
UA = 'JapanMMARecordBot/1.0 (https://japan-mma-record.github.io/; record archive)'
CATS = ['Category:日本のボクサー', 'Category:日本の男子ボクサー', 'Category:日本の女子ボクサー', 'Category:日本のプロボクサー', 'Category:日本のボクシング世界王者', 'Category:在日朝鮮人のボクサー', 'Category:在日韓国・朝鮮人のボクサー']
LISTS = ['日本のボクシング世界王者一覧', '日本のボクサー', '日本のボクシング史', '世界ボクシング協会世界王者一覧', '世界ボクシング評議会世界王者一覧', '国際ボクシング連盟世界王者一覧',
         '世界ボクシング機構世界王者一覧', 'ボクシング世界王座に挑戦した日本人選手一覧', '女子ボクシング世界王者一覧']


ENLISTS = [f'List of {o} {f}world champions' for o in ('WBA', 'WBC', 'IBF', 'WBO') for f in ('', 'female ')] + ['List of world flyweight boxing champions', 'List of world bantamweight boxing champions', 'List of current female world boxing champions']


def api(lang='ja', **q):
    q.update(format='json', action='query', maxlag='5')
    u = API.replace('//ja.', f'//{lang}.') + '?' + urllib.parse.urlencode(q)
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=90) as r:
                j = json.load(r)
            if 'error' not in j:
                return j
            print('API', j['error'].get('code'))
        except Exception as e:
            print('ERR', e)
        time.sleep(10 * (i + 1))
    raise SystemExit('!!! Wikipedia が読めない')


def members(cat):
    pages, subs, c = [], [], {}
    while True:
        j = api(list='categorymembers', cmtitle=cat, cmlimit='500', cmnamespace='0|14', **c)
        for m in j['query']['categorymembers']:
            (subs if m['ns'] == 14 else pages).append(m['title'])
        if 'continue' not in j:
            return pages, subs
        c = j['continue']
        time.sleep(1)


def texts(titles, lang='ja', redir=None):
    out = {}
    titles = sorted(set(titles))
    for i in range(0, len(titles), 50):
        c = {}
        while True:
            j = api(lang, prop='revisions', rvprop='content', rvslots='main', redirects='1', titles='|'.join(titles[i:i + 50]), **c)
            for r in (j['query'].get('redirects') or []) + (j['query'].get('normalized') or []):
                if redir is not None:
                    redir[r['from']] = r['to']
            for p in j['query'].get('pages', {}).values():
                if p.get('revisions'):
                    out[p['title']] = p['revisions'][0]['slots']['main']['*']
            if 'continue' not in j:
                break
            c = j['continue']
        time.sleep(1)
    return out


def enlinks(titles):
    out, titles = {}, sorted(set(titles))
    for i in range(0, len(titles), 50):
        j = api(prop='langlinks', lllang='en', lllimit='500', redirects='1', titles='|'.join(titles[i:i + 50]))
        for p in j['query'].get('pages', {}).values():
            for l in p.get('langlinks') or []:
                out[p['title']] = l['*']
        time.sleep(1)
    return out


def links(x):
    return {m.split('#')[0].strip() for m in re.findall(r'\[\[([^\]|:]+)', x or '')} - {''}


def fetch(out):
    seen, todo, titles = set(), [(c, 0) for c in CATS], set()
    while todo:
        c, d = todo.pop(0)
        if c in seen:
            continue
        seen.add(c)
        ps, subs = members(c)
        print(c, len(ps), subs)
        titles |= set(ps)
        if d < 3:
            todo += [(s, d + 1) for s in subs if re.search('ボク|王者', s)]
    pages = texts(LISTS)
    for t in LISTS[:1] + LISTS[7:]:   # 一覧の記事からリンクされている選手（日本のジム所属の外国籍の選手など）
        titles |= {m.split('#')[0].strip() for m in re.findall(r'\[\[([^\]|:]+)', pages.get(t, '')) if not re.search(r'級|協会|評議会|連盟|機構|一覧|^\d', m)}
    titles.discard('')
    pages.update(texts(titles))
    # 世界王者（4団体の歴代王者の一覧）と、選手の記事の戦績表からリンクされている相手の記事（日本の選手の記事に無い試合を、相手の記事から見つけるため）
    opp = set()
    for t in LISTS[3:7] + LISTS[8:]:
        opp |= links(pages.get(t))
    for x in list(pages.values()):
        for l in re.findall(r'\{\{[Ff]ightstatscont.*', x):
            if re.search('世界|WB[ACO]|IBF', l):
                opp |= links(l)
    opp = {t for t in opp if t not in pages and not re.search(r'級$|協会|評議会|連盟|機構|一覧|^\d', t)}
    ja2 = {t: x for t, x in texts(opp).items() if re.search('ボクサー|ボクシング', x)}
    print('相手の記事', len(ja2))
    ll = enlinks(list(pages) + list(ja2))
    en = set(ll.values())
    for x in texts(ENLISTS, 'en').values():
        en |= links(x)
    redir = {}
    ent = {}
    for t, x in texts(en, 'en', redir).items():
        if 'box' not in x.lower():
            continue
        m = re.search(r'^==+[^=\n]*(?:[Bb]oxing record|[Rr]ecord)[^=\n]*==+$', x, re.M)
        ent[t] = x[m.start():] if m and t not in ll.values() else x
    print('英語版', len(ent))
    os.makedirs(out, exist_ok=True)
    json.dump({'ja2': ja2, 'll': ll, 'en': ent, 'redir': redir}, open(os.path.join(out, 'more.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(pages, open(os.path.join(out, 'pages.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('記事', len(pages))


if __name__ == '__main__':
    {'fetch': fetch}[sys.argv[1]](sys.argv[2])
