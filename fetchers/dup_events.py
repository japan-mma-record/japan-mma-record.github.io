"""二重に入った試合を探す（作業B 14回目）。作ったサイト（_site/data）を読み、画面に出すだけ（直すのは data/exclude.tsv）。
  1. 日付の差が2日以内の別の2大会に、同じ2人の試合がある（選手番号か名前が同じ。柔術は見ない）
     例：hin20140921 と e00824 が同じ大会で13試合二重、Amateur RISE Nova と RISE WEST の同じ記事のアマチュアの試合 90試合
  2. 同じ大会の中に、名前の書き方だけ違う同じ結果の2試合がある（「根津瑞希」と「根津瑞樹」、「内田颯也」と「颯也」）
使い方: python3 fetchers/dup_events.py
1日に同じ相手と2回あたる大会（キッズのグラップリングとアマ修斗など）もあるので、時間・決まり手・出典を見てから外す。"""
import collections
import re, datetime, json, os, re, unicodedata
from difflib import SequenceMatcher


def nz(s):
    return re.sub(r'[\s・.．"”“]', '', unicodedata.normalize('NFKC', s or '')).lower()


NOGI = re.compile(r'ノーギ|no[-‐ ]?gi', re.I)


def isbjj(b, e=None):
    """柔術の試合（ノーギの区分は公開用のルールが「グラップリング」になったので、区分名・大会名で見る。2026-12-27 作業8）"""
    return b[11] == '柔術' or b[11] == 'グラップリング' and bool(NOGI.search(b[9] or '') or e and NOGI.search(e[3] or ''))


def kind(m):
    return 'S' if '一本' in m else 'K' if 'KO' in m else 'D' if '引き分け' in m or '時間切れ' in m else 'H' if '判定' in m else m[:4]


def across(E, B):
    """別の大会に入っている同じ試合。[(大会1, 大会2, [(試合1, 試合2), …]), …]"""
    key, ev = collections.defaultdict(list), {e[0]: e for e in E}
    for e in E:
        for b in B.get(e[0], []):
            if not isbjj(b, e):
                for p in {tuple(sorted((b[1] or b[2], b[3] or b[4]))), tuple(sorted((nz(b[2]), nz(b[4]))))}:
                    key[p].append((e, b))
    out = collections.defaultdict(dict)
    for v in key.values():
        for i, (e, b) in enumerate(v):
            for f, c in v[i + 1:]:
                if e[0] == f[0]:
                    continue
                try:
                    far = abs((datetime.date.fromisoformat(e[1][:10]) - datetime.date.fromisoformat(f[1][:10])).days)
                except ValueError:
                    continue
                if far <= 2 and not (b[8] and c[8] and b[8] != c[8]) and not (kind(b[6]) != kind(c[6]) and b[6] and c[6]):
                    out[tuple(sorted((e[0], f[0])))][(id(b), id(c))] = (b, c)
    return [(ev[a], ev[b], list(d.values())) for (a, b), d in sorted(out.items())]


def inside(bs):
    """1つの大会の中の、時間まで同じで名前の書き方だけ違う試合。[(試合1, 試合2), …]"""
    out = []
    for i, b in enumerate(bs):
        for c in bs[i + 1:]:
            if isbjj(b) or kind(b[6]) not in 'SK' or kind(b[6]) != kind(c[6]) or not b[8] or (b[7], b[8]) != (c[7], c[8]) or b[5] not in (1, 2) or c[5] not in (1, 2):
                continue
            p = [nz(b[2]), nz(b[4])][::1 if b[5] == 1 else -1]
            q = [nz(c[2]), nz(c[4])][::1 if c[5] == 1 else -1]
            if max(SequenceMatcher(None, p[0], q[0]).ratio(), SequenceMatcher(None, p[1], q[1]).ratio()) >= 0.5 and not (p[0] in q or p[1] in q) or p == q:
                out.append((b, c))
    return out


if __name__ == '__main__':
    d = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '_site', 'data')
    E, B = json.load(open(os.path.join(d, 'events.json'), encoding='utf-8')), json.load(open(os.path.join(d, 'bouts.json'), encoding='utf-8'))
    for e, f, v in across(E, B):
        print(len(v), e[0], e[1], e[2], e[3][:30], '|', f[0], f[1], f[2], f[3][:30], '|', *v[0][0][2:9], '/', *v[0][1][2:9])
    for e in E:
        for b, c in inside(B.get(e[0], [])):
            print('同じ大会', e[0], e[1], e[2], '|', b[0], *b[2:9], '|', c[0], *c[2:9])
