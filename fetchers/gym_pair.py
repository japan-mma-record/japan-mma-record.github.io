"""結果ページの「〇名前（所属）」「×名前（所属）」の2行（1試合の2人）から、相手の名前の書き方が違う選手の所属を読む。

使い方: python3 build.py のあと、python3 fetchers/gym_pair.py [--dates FILE] DIR [DIR...] > 足す候補.tsv
  DIR は probe-web ブランチの probe/ と同じ形（index.txt と out/N.html）。
  --dates FILE で URL ごとの日付（URL<TAB>YYYYMMDD）を渡せる（URL に日付が無い記事など）。
  環境変数 PAIR_NEAR=1 で、記事の日付が大会の前後1日の大会も見る（eFight の記事は大会の翌日の日付のことがある）。
  このときは同じ短い名前の別人に当たることがある（ONE Friday Fights 89 の「力斗」）ので、出てきた行は特によく見ること。
決まり（gym_paren.py の --name-only で入らなかった、相手の名前がページに無い試合のため）:
  ・ページで続けて並んだ2行（間に「vs」だけの行があってもよい。1行に「〇名前（所属）vs ×名前（所属）」の形も）が、片方が勝ち（〇○◯）、もう片方が負け（×✕✖●）の印で始まり、2人とも「名前（所属）」の形のときだけ。
  ・このサイトのその日の大会（出典の大会、または URL・--dates の日付と同じ日の大会）で、1人目の名前がちょうど1試合だけにあり、
    その試合の相手の名前がページのどこにも無く、ページの2人目の名前もその大会のどの選手とも合わないとき、
    その試合の相手の所属を、ページの2人目の所属とする。
  ・このサイトの勝敗と、ページの勝ち負けの印が合うときだけ（引き分け・勝敗が空の試合は使わない）。
  ・所属は gym_paren.py と同じ決まりで整える（フリー・国名・肩書き・読みは入れない）。出てきた行は必ず目で見ること。
"""
import os, re, sys, collections
sys.argv, _args = sys.argv[:1], sys.argv[1:]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gym_paren as G

WIN = '〇○◯'
LOSE = '×✕✖●'
LINE = re.compile(r'^([〇○◯×✕✖●])\s*([^（(\n]{1,30}?)\s*[（(]([^（）()\n]{1,40})[)）]\s*$')


MK = '[〇○◯×✕✖●]'
ONE = re.compile(r'^(' + MK + r')?\s*([^（(\n〇○◯×✕✖●]{1,30}?)\s*[（(]([^（）()\n]{1,40})[)）]\s*(' + MK + r')?\s*(?:vs|VS|Vs|ｖｓ|ＶＳ)\.?\s*(' + MK + r')?\s*([^（(\n〇○◯×✕✖●]{1,30}?)\s*[（(]([^（）()\n]{1,40})[)）]\s*(' + MK + r')?')


def pairs(text):
    L = [x.strip() for x in text.split('\n') if x.strip()]
    out = []
    for x in L:   # 1行に「〇名前（所属）vs ×名前（所属）」「名前（所属）〇 vs × 名前（所属）」
        m = ONE.match(x)
        if m:
            ma = [c for c in (m.group(1), m.group(4)) if c]
            mb = [c for c in (m.group(5), m.group(8)) if c]
            if len(ma) == 1 and len(mb) == 1 and (ma[0] in WIN) != (mb[0] in WIN):
                out.append(((m.group(2), m.group(3), ma[0] in WIN), (m.group(6), m.group(7), mb[0] in WIN)))
    i = 0
    while i + 1 < len(L):
        m1, m2 = LINE.match(L[i]), LINE.match(L[i + 1])
        step = 2
        if m1 and not m2 and i + 2 < len(L) and L[i + 1].lower().strip('.') in ('vs', 'ｖｓ', 'v.s'):   # 2行の間に「vs」の行があるもの
            m2, step = LINE.match(L[i + 2]), 3
        if m1 and m2 and ((m1.group(1) in WIN) != (m2.group(1) in WIN)):
            out.append(((m1.group(2), m1.group(3), m1.group(1) in WIN), (m2.group(2), m2.group(3), m2.group(1) in WIN)))
            i += step
            continue
        i += 1
    return out


def main(args):
    G.NEAR = int(os.environ.get("PAIR_NEAR", "0"))
    while args and args[0] == '--dates':
        for line in open(args[1], encoding='utf-8'):
            p = line.rstrip('\n').split('\t')
            if len(p) == 2:
                G.URLDATE[p[0]] = p[1]
        args = args[2:]
    seen = set()
    for d in args:
        for line in open(os.path.join(d, 'index.txt'), encoding='utf-8'):
            p = line.split()
            if len(p) < 4 or p[1] != '200':
                continue
            url = p[3]
            path = os.path.join(d, 'out', p[0] + '.html')
            if not os.path.exists(path):
                continue
            text = G.page_text(path)
            ps = pairs(text)
            if not ps:
                continue
            vt = G.vname(text)
            for eid in G.events_for(url, text):
                bs = G.bouts.get(eid, [])
                names = collections.Counter()
                for x in bs:
                    names[G.vname(x[2])] += 1
                    names[G.vname(x[4])] += 1
                for (a, ga, wa), (b, gb, wb) in ps:
                    for (n1, g1, w1), (n2, g2, w2) in (((a, ga, wa), (b, gb, wb)), ((b, gb, wb), (a, ga, wa))):
                        v1, v2 = G.vname(n1), G.vname(n2)
                        if names[v1] != 1 or names[v2] != 0 or not v1 or not v2:
                            continue
                        for x in bs:
                            for side in (0, 1):
                                me, op = (x[2], x[4]) if side == 0 else (x[4], x[2])
                                if G.vname(me) != v1:
                                    continue
                                if x[5] not in (1, 2):
                                    continue
                                me_won = (x[5] == 1) == (side == 0)
                                if me_won != w1:
                                    continue
                                if G.vname(op) in vt:   # 相手の名前がページにあるなら gym_paren.py で読む
                                    continue
                                if (x[17] if side == 0 else x[16]):
                                    continue
                                g = G.clean_gym(g2)
                                if not g or G.is_reading(n2, g):
                                    continue
                                key = (eid, str(x[0]), re.sub(r'\s', '', op))
                                if key in G.have or (eid, '', re.sub(r'\s', '', op)) in G.have or key in seen:
                                    continue
                                seen.add(key)
                                print('\t'.join([eid, str(x[0]) if x[0] else '', op, g, url, f'# ページでは {n2}（{g2}）、相手 {n1}']))


if __name__ == '__main__':
    main(_args)
