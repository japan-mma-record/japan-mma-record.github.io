"""このサイトの試合と、海外の記録サイトの試合（data/sherdog/）を突き合わせる。

使い方：python3 build.py の後に  pip install pykakasi && python3 fetchers/sherdog_match.py
書き出すもの：
  data/sherdog/bout_map.tsv    … event_id, match_no, sd_event, f1_url, f2_url, flip（1なら左右が逆）, score
  data/sherdog/fighter_map.tsv … fighter_id, url, votes（同じ人と分かった試合の数）
突き合わせ方（推測しない）：同じ日（海外の大会は日本時間にしてあるので前後1日）の試合で、
日本語の名前をローマ字にしたものと英字の名前（このサイトの英語表記も使う）がよく似ている組だけ。
2人とも似ている（合計1.5以上・どちらも0.6以上）か、片方がほぼ同じ（0.92以上）でもう片方も少し似ていて（0.4以上）、
その日のほかの組み合わせより明らかに高い（0.25以上の差）ときだけ同じ試合とする。
"""
import collections
import csv
import datetime
import difflib
import json
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data', 'sherdog')
S = os.path.join(ROOT, '_site', 'data')
_K = None


def rows(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp, delimiter='\t'))


def romaji(s):
    global _K
    if _K is None:
        import pykakasi
        _K = pykakasi.kakasi()
    return ''.join(x['hepburn'] for x in _K.convert(s))


def simp(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z]', '', s)
    for a, b in (('ou', 'o'), ('oo', 'o'), ('uu', 'u'), ('aa', 'a'), ('ii', 'i'), ('ee', 'e'), ('mb', 'nb'), ('mp', 'np'), ('mm', 'nm'),
                 ('jy', 'j'), ('sy', 'sh'), ('ty', 'ch'), ('si', 'shi'), ('ti', 'chi'), ('tu', 'tsu'), ('hu', 'fu'), ('v', 'b'), ('l', 'r')):
        s = s.replace(a, b)
    return re.sub(r'(.)\1+', r'\1', s)


def keys_ja(name, en):
    out = set()
    n = re.sub(r'[\s・･=＝“”"\'()（）]', ' ', name or '').strip()
    if n:
        if re.search(r'[ぁ-んァ-ヶ一-龥]', n):
            parts = [romaji(p) for p in n.split()] if ' ' in n else [romaji(n)]
            out.add(simp(''.join(parts)))
            out.add(simp(''.join(reversed(parts))))
        else:
            ps = n.split()
            out.add(simp(''.join(ps)))
            out.add(simp(''.join(reversed(ps))))
    if en:
        ps = en.split()
        out.add(simp(''.join(ps)))
        out.add(simp(''.join(reversed(ps))))
    return {k for k in out if k}


def keys_en(name):
    ps = (name or '').split()
    return {simp(''.join(ps)), simp(''.join(reversed(ps)))} - {''}


def sim(ka, kb):
    best = 0.0
    for a in ka:
        for b in kb:
            if a == b:
                return 1.0
            r = difflib.SequenceMatcher(None, a, b).ratio()
            if (a in b or b in a) and min(len(a), len(b)) >= 6:
                r = max(r, 0.93)
            best = max(best, r)
    return best


def near(d):
    x = datetime.date.fromisoformat(d)
    return [d, (x - datetime.timedelta(days=1)).isoformat(), (x + datetime.timedelta(days=1)).isoformat()]


def main():
    E = json.load(open(os.path.join(S, 'events.json'), encoding='utf-8'))
    B = json.load(open(os.path.join(S, 'bouts.json'), encoding='utf-8'))
    F = json.load(open(os.path.join(S, 'fighters.json'), encoding='utf-8'))
    sev = {r['url']: r for r in rows(os.path.join(D, 'events.tsv'))}
    sday = collections.defaultdict(list)
    for f in rows(os.path.join(D, 'fights.tsv')):
        d = (sev.get(f['event_url']) or {}).get('date')
        if d:
            sday[d].append(f)
    ours = collections.defaultdict(list)   # 日付 → (event_id, bout)
    for e in E:
        for b in B.get(e[0], []):
            if not b[11]:   # MMA の試合だけ
                ours[e[1]].append((e[0], b))
    kcache = {}

    def kj(fid, name):
        k = (fid, name)
        if k not in kcache:
            en = (F.get(fid) or ['', ''])[1] if fid else ''
            kcache[k] = keys_ja(name, en)
        return kcache[k]
    out, votes = [], collections.defaultdict(collections.Counter)
    used = set()
    for d, sfs in sorted(sday.items()):
        cands = []
        for dd in near(d):
            cands += ours.get(dd, [])
        if not cands:
            continue
        for f in sfs:
            s1, s2 = keys_en(f['f1_name']), keys_en(f['f2_name'])
            scored = []
            for eid, b in cands:
                k1, k2 = kj(b[1], b[2]), kj(b[3], b[4])
                a = (sim(k1, s1), sim(k2, s2))
                c = (sim(k1, s2), sim(k2, s1))
                flip = sum(c) > sum(a)
                p = c if flip else a
                scored.append((sum(p), min(p), max(p), flip, eid, b))
            scored.sort(key=lambda x: -x[0])
            if not scored:
                continue
            tot, lo, hi, flip, eid, b = scored[0]
            second = scored[1][0] if len(scored) > 1 else 0
            ok = (tot >= 1.5 and lo >= 0.6) or (hi >= 0.92 and lo >= 0.4)
            # 試合番号の無い大会（全部 0）があるので、試合番号だけでなく2人の名前でも区別する（2026-12-07。前は2試合目から突き合わせられていなかった）
            if not ok or tot - second < 0.25 or (eid, b[0], b[2], b[4]) in used:
                continue
            used.add((eid, b[0], b[2], b[4]))
            out.append([eid, b[0], f['event_url'], f['f1_url'], f['f2_url'], '1' if flip else '', round(tot, 3)])
            u1, u2 = (f['f2_url'], f['f1_url']) if flip else (f['f1_url'], f['f2_url'])
            if b[1]:
                votes[b[1]][u1] += 1
            if b[3]:
                votes[b[3]][u2] += 1
    with open(os.path.join(D, 'bout_map.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(['event_id', 'match_no', 'sd_event', 'f1_url', 'f2_url', 'flip', 'score'])
        w.writerows(out)
    with open(os.path.join(D, 'fighter_map.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(['fighter_id', 'url', 'votes'])
        for fid, c in sorted(votes.items()):
            (u, n), = c.most_common(1)
            if n >= 1 and (len(c) == 1 or n > sum(c.values()) / 2):
                w.writerow([fid, u, n])
    print(f'突き合わせた試合 {len(out)}・同じ人と分かった選手 {len(votes)}')


if __name__ == '__main__':
    main()
