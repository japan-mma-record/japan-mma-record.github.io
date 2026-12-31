#!/usr/bin/env python3
"""ボクシングの試合の空いた R・判定の票（「判定」「引き分け」だけの試合）を、ボクシング選手名鑑の全戦績から探す（作業5 2027-01-01 50回目）。

  python3 build.py のあとに
  python3 fetchers/boxing_meikan_detail.py <名鑑の検索の RSS のフォルダ>… > 候補.tsv

RSS のフォルダ：textdump.yml の run 50564687016〔?s=新人王〕・50601149122〔?s=タイトルマッチ〕・50604857658〔?s=王座決定戦〕の
ログの BEGIN〜END を base64 -d | tar xz したもの（HANDOVER の「ボクシングの所属を名鑑の全戦績から」と同じ。約1万人）。

当て方：サイトの試合（ボクシングの4団体）の2人のどちらかの名鑑のページ（名前か本名が同じ）に、その日の行が1つだけあり、
  ・R が空の試合 → その行の「○10R判定」「●7RKO」の R（と決まり手が空なら決まり手）
  ・決まり手が「判定」だけ → 「○6R判定 3-0(…)」の票（勝敗の向き・R・票の向きがサイトと同じとき）
  ・決まり手が「引き分け」だけ → 「△4R判定 1-1(…)」の票（R が同じとき）
を出す。2つのページで割れるものは出さない。名鑑の「(採点不明)」は票なし。
出た行は目で見て、日本王座・OPBF は data/boxing_<団体>/bouts.tsv と manual.tsv、新人王戦は bouts.tsv と fixes.tsv に写す
（2027-01-01 に R 18試合・判定の票 97・引き分けの票 24 を入れた）。
"""
import sys, os, re, json, glob, html, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'https://boxinglib.com/boxingmeikan/archive/%s/0'


def load_pages(dirs):
    pages, byname = {}, collections.defaultdict(set)
    for d in dirs:
        for f in glob.glob(os.path.join(d, '*.html')):
            t = open(f, errors='ignore').read()
            for it in re.findall(r'<item>(.*?)</item>', t, re.S):
                m = re.search(r'archive/(\d+)/', it)
                if not m or m.group(1) in pages:
                    continue
                body = re.sub(r'<[^>]+>', '\n', html.unescape(it)).replace('\xa0', ' ')
                lines = [l.strip() for l in body.split('\n') if l.strip()]
                name = re.sub(r'\(.*', '', lines[0]).replace(' ', '')
                hon = re.search(r'本名：(\S+ ?\S*)', body)
                hon = hon.group(1).replace(' ', '') if hon else ''
                pages[m.group(1)] = lines
                byname[name].add(m.group(1))
                if hon and hon not in ('不明', name):
                    byname[hon].add(m.group(1))
    return pages, byname


LINE = re.compile(r'\S+　([○●△])(\d+)R(判定|KO|TKO|負傷判定|反則|失格)\s?(?:(\d)-(\d))?')


def main(dirs):
    pages, byname = load_pages(dirs)
    byopp = collections.defaultdict(set)
    for pid, lines in pages.items():
        for l in lines:
            m = re.match(r'(\d{4}/\d\d/\d\d)　.*　([^　()]+)\([^()]*\)\s*$', l)
            if m:
                byopp[(m.group(1), m.group(2).replace(' ', ''))].add(pid)
    S = os.path.join(ROOT, '_site', 'data')
    ev = {e[0]: e for e in json.load(open(os.path.join(S, 'events.json')))}
    bouts = json.load(open(os.path.join(S, 'bouts.json')))
    print('kind\tevent\tdate\tfighter1\tfighter2\twinner\tfield\tvalue\tsource\tline')
    for eid, bs in bouts.items():
        e = ev[eid]
        if not e[2].startswith('boxing'):
            continue
        d = e[1].replace('-', '/')
        for x in bs:
            w, meth, rnd = str(x[5]), x[6], x[7]
            if rnd and meth not in ('判定', '引き分け'):
                continue
            got = []
            for side, me in enumerate((x[2], x[4])):
                # その人の名鑑のページ（名前・本名）か、相手の名前が行の相手の欄にある名鑑のページ（リングネームの人。ライオン古山＝古山哲夫 など）
                cand = set(byname.get(me, ())) | set(byopp.get((d, x[4] if side == 0 else x[2]), ()))
                for pid in cand:
                    ls = [l for l in pages[pid] if l.startswith(d + '　')]
                    if len(ls) != 1:
                        continue
                    m = LINE.match(ls[0])
                    if not m:
                        continue
                    res, r, kind, p, q = m.groups()
                    if res == '△':
                        if w != 'd':
                            continue
                    else:
                        win1 = (side == 0) == (res == '○')
                        if w not in ('1', '2') or (w == '1') != win1:
                            continue
                        if p and ((res == '○') != (p > q)):
                            continue
                    if rnd and rnd != r:
                        continue
                    if meth and not (meth.startswith(kind) or (meth == '引き分け' and kind == '判定')):
                        continue   # 決まり手の種類が違う（勝又 vs バーボス 1961：サイト KO・名鑑 12R判定）は出さない
                    got.append((r, kind, p, q, pid, ls[0]))
            if not got:
                continue
            src = ' '.join(URL % g[4] for g in got)
            out = []
            if not rnd and len({g[0] for g in got}) == 1:
                out.append(('round', got[0][0]))
            votes = {f'{max(g[2], g[3])}-{min(g[2], g[3])}' for g in got if g[2]}
            if len(votes) == 1 and all(g[1] == '判定' for g in got) and len({g[0] for g in got}) == 1:
                v = votes.pop()
                if meth == '判定' or (not meth and w in ('1', '2')):
                    out.append(('method', '判定' + v))
                elif meth == '引き分け':
                    out.append(('method', f'引き分け（判定{v}）'))
            for f, v in out:
                print('\t'.join([e[2], eid, e[1], x[2], x[4], w, f, v, src, got[0][5]]))


if __name__ == '__main__':
    main(sys.argv[1:])
