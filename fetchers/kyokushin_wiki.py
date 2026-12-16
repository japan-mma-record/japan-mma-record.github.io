#!/usr/bin/env python3
"""極真会館・新極真会の大会の記事と、選手の記事を、日本語版 Wikipedia から集める（作業K、2026-12-17）。
  python3 fetchers/kyokushin_wiki.py <出力.json>   … GitHub の自動実行（kyokushin_wiki.yml）で動かす
"""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_wiki as W

SEEDS = ['極真会館', '新極真会', '全日本空手道選手権大会 (極真会館)', '全日本空手道選手権大会', 'オープントーナメント全日本空手道選手権大会', 'オープントーナメント全世界空手道選手権大会',
         '全世界空手道選手権大会', '全日本ウエイト制空手道選手権大会', 'オープントーナメント全日本ウエイト制空手道選手権大会', '全世界ウエイト制空手道選手権大会', 'フルコンタクト空手', '大山倍達', '松井章圭', '緑健児']
CATS = ['Category:極真会館', 'Category:新極真会', 'Category:極真会館の人物', 'Category:極真空手家', 'Category:日本の空手家', 'Category:空手の大会']


def main(out):
    seen, todo, t = set(), [(c, 0) for c in CATS], set(SEEDS)
    while todo:
        c, d = todo.pop(0)
        if c in seen:
            continue
        seen.add(c)
        p, s = W.members(c)
        print(c, len(p), s)
        t |= set(p)
        if d < 1:
            todo += [(x, d + 1) for x in s]
    for q in ('極真 全日本空手道選手権大会', '極真 全世界空手道選手権大会', '新極真会 全日本 優勝', '極真 ウエイト制 優勝', 'intitle:空手道選手権大会', '極真会館 選手 空手家 入賞'):
        o = 0
        while o is not None and o < 300:
            j = W.api(list='search', srsearch=q, srlimit='50', sroffset=str(o))
            t |= {x['title'] for x in j['query']['search']}
            o = (j.get('continue') or {}).get('sroffset')
            time.sleep(1)
    pages = W.texts(t)
    pages = {k: v for k, v in pages.items() if re.search('極真', v)}
    print(len(t), len(pages))
    for k in sorted(pages):
        print(len(pages[k]), k)
    json.dump(pages, open(out, 'w', encoding='utf-8'), ensure_ascii=False)


if __name__ == '__main__':
    main(sys.argv[1])
