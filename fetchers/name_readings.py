"""漢字の姓・名の読みの表 data/name_readings.tsv と、漢字1字ずつの読みの表 data/kanji_readings.tsv を作る（作業H 2026-12-15 4回目）。
fetchers/en_links.py が使う。

もとは JMnedict と KANJIDIC（どちらも CC BY-SA 4.0）。`pip download --no-deps jamdict-data` の中の jamdict.db（SQLite）を渡す。
読みは en_links.rn でそろえたローマ字。pykakasi の読みと同じだけのものは省く。en_links.rn を直したら、この表も作り直すこと。

使い方: pip install pykakasi && python3 fetchers/name_readings.py <jamdict.db>
"""
import collections, os, re, sqlite3, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import en_links as el


def main(db):
    c = sqlite3.connect(db)
    kana, typ = collections.defaultdict(list), collections.defaultdict(set)
    for i, t in c.execute('select idseq,text from NEKana'):
        kana[i].append(t)
    for i, t in c.execute('select n.idseq,t.text from NETranslation n join NETransType t on t.tid=n.ID'):
        typ[i].add(t)
    D = {'姓': collections.defaultdict(set), '名': collections.defaultdict(set)}
    memo = {}
    for i, t in c.execute('select idseq,text from NEKanji'):
        ks = [k for k, x in (('姓', {'surname'}), ('名', {'given', 'masc', 'fem', 'unclass'})) if typ[i] & x]
        for k in ks:
            for r in kana[i]:
                if r not in memo:
                    memo[r] = el.rn(el.rom(r))
                D[k][t].add(memo[r])
    out = []
    for k, d in D.items():
        for t, rs in d.items():
            if re.fullmatch(r'[一-龥々ヶぁ-んァ-ヶー﨑]{1,4}', t) and re.search('[一-龥]', t):
                x = sorted(r for r in rs if re.fullmatch('[a-z]+', r) and r != el.rn(el.rom(t)))
                if x:
                    out.append((k, t, ' '.join(x)))
    with open(os.path.join(el.DATA, 'name_readings.tsv'), 'w', encoding='utf-8') as f:
        f.write('kind\tkanji\treadings\n' + ''.join('\t'.join(r) + '\n' for r in sorted(out)))
    print(len(out), '件を data/name_readings.tsv に書いた')
    # 漢字1字ずつの音読み・訓読み・名乗り
    ch = collections.defaultdict(set)
    hira = lambda x: ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in x)
    for l, v in c.execute("select c.literal,r.value from character c join rm_group g on g.cid=c.ID join reading r on r.gid=g.ID where r.r_type in ('ja_on','ja_kun')"):
        ch[l] |= {hira(v).split('.')[0].strip('-'), hira(v).replace('.', '').strip('-')}
    for l, v in c.execute('select c.literal,n.value from character c join nanori n on n.cid=c.ID'):
        ch[l].add(hira(v))
    with open(os.path.join(el.DATA, 'kanji_readings.tsv'), 'w', encoding='utf-8') as f:
        f.write('kanji\treadings\n')
        for l in sorted(ch):
            x = sorted({re.sub('[^a-z]', '', el.rom(r)) for r in ch[l] if r} - {''})
            if x and re.fullmatch('[一-龥]', l):
                f.write(l + '\t' + ' '.join(x) + '\n')


if __name__ == '__main__':
    main(sys.argv[1])
