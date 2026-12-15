"""FIRSTMATCH / THEFIGHTDAY（大阪、TEAM3K）と GKL（Global Kickboxing League）の公式の試合結果を自動で取り込む（作業E 15回目）。

読む所：https://firstmatch.jp/events にある大会の「対戦表」（/events/<大会>/matches）と、https://gkl-jp.com/ の各地方の大会のページ
書く所：data/mh_firstmatch/・data/mh_gkl/ の events.tsv・bouts.tsv（mh_* と同じ形）
FIRSTMATCH は「勝者: 名前 — 判定」の行、GKL は表の is-winner の印で勝者を決める。結果の書かれていない試合・中止・不戦勝・エキシビションは入れない。
「判定」とだけあって勝者の名前が無い試合は、勝者を空のままにする。GKL の空手部門は入れない。

使い方: python3 fetchers/firstmatch.py [保存したページ…（ファイル名に住所が入っていること）]
"""
import html
import os
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S
from mondomuyou import save

FM = os.path.join(S.ROOT, 'data', 'mh_firstmatch')
GK = os.path.join(S.ROOT, 'data', 'mh_gkl')
RULE = 'アマチュア（立ち技）'
PREF = {'東成区民センター': '大阪・東成区民センター', 'パラエストラ東大阪': '大阪・パラエストラ東大阪', '大淀コミュニティセンター': '大阪・大淀コミュニティセンター'}


def z(s):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', s)).strip()


def fm(ls, key):
    ls = [re.sub(r'[\s　]+', ' ', x).strip() for x in ls]
    i = next((k for k, x in enumerate(ls) if re.match(r'^20\d\d年\d+月\d+日', x)), None)
    if not i:
        return []
    m = re.match(r'^(\d+)年(\d+)月(\d+)日(?:（.）)?\s*/?\s*(.*)$', ls[i])
    v = m[4].strip()
    name = re.sub(r'^大会ページに戻る', '', ls[i - 1]).strip()
    sid = 'f' + key
    ev = {'sb_id': sid, 'date': f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}', 'name': name.replace('THEARENA', 'THE ARENA').replace('THEFIGHTDAY & FIRSTMATCH', 'THEFIGHTDAY ＆ FIRSTMATCH').replace('FIRSTMATCH & THEFIGHTDAY', 'FIRSTMATCH ＆ THEFIGHTDAY '),
          'venue': PREF.get(v, v), 'url': f'https://firstmatch.jp/events/{key}/matches'}
    rows, blocks = [], []
    for x in ls[i + 1:]:
        if re.match(r'^第\d+試合(FIRSTMATCH|THEFIGHTDAY)', x):
            blocks.append([x])
        elif blocks:
            blocks[-1].append(x)
    for b in blocks:
        h = re.match(r'^第(\d+)試合(FIRSTMATCH|THEFIGHTDAY)(.*)$', b[0])
        vs = next((k for k, x in enumerate(b) if re.match(r'^VS', x)), None)
        if vs is None or 'エキシビ' in b[0]:
            continue
        c2 = next((k for k in range(vs, len(b)) if b[k] in ('グリーン', 'ブルー')), None)
        if b[1] not in ('イエロー', 'レッド') or c2 is None or not 3 <= vs <= 4:
            print('読めない試合', ev['date'], b[:10])
            continue
        e = next((k for k in range(c2 + 2, min(c2 + 4, len(b))) if re.match(r'^(勝者:|判定$|KO$|TKO$|引き?分け|ドロー)', b[k])), None)
        if e is None:
            print('結果が無い', ev['date'], b[0], b[2], b[c2 + 1] if c2 + 1 < len(b) else '')
            continue
        n1, g1, n2, g2 = b[2], (b[3] if vs == 4 else ''), b[c2 + 1], (b[c2 + 2] if e == c2 + 3 else '')
        w, me = '', ''
        r = re.match(r'^勝者:\s*(.+?)\s*—\s*(.+)$', b[e])
        if r:
            w = '1' if r[1] == n1 else '2' if r[1] == n2 else ''
            me = r[2]
            if not w or n1 == n2:
                print('勝者の名前が合わない', ev['date'], b)
                w = ''
        elif re.match('引|ドロー', b[e]):
            w, me = 'draw', '引き分け'
        else:
            me = b[e]
        t = 'アマチュア ' + h[2] + (' ' + h[3] if h[3] else '') + ('' if re.search('kg|無差別', h[3]) else ' ' + re.sub('契約$', '', b[vs][2:]))
        rows.append({'sb_id': sid, 'match_no': h[1], 'title': t, 'fighter1': S.name(n1), 'gym1': z(g1), 'fighter2': S.name(n2), 'gym2': z(g2),
                     'winner': w, 'method': me, 'round': '', 'time': '', 'rule': RULE})
    return [(ev, rows)]


def cell(s):
    return z(html.unescape(re.sub(r'<[^>]+>', ' ', s)))


def gkl(t, key):
    m = re.search(r'日時(?:<[^>]+>|\s)*(20\d\d)年(\d+)月(\d+)日', t)
    v = re.search(r'(?s)>\s*会場\s*<(?:/?[^<>]+>|\s|<)*([^<>（(]+)', t[m.end():]) if m else None
    n = re.search(r'大会名(?:<[^>]+>|\s)*([^<]+)', t)
    if not (m and v and n):
        return []
    d = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
    sid = 'g' + d.replace('-', '') + key
    p = re.search(r'／\s*([^／<]+[都道府県])・', t)
    ven = cell(v[1])
    if p and not ven.startswith(p[1]):
        ven = re.sub('[都府県]$', '', p[1].strip()) + '・' + ven
    ev = {'sb_id': sid, 'date': d, 'name': cell(n[1]), 'venue': ven, 'url': f'https://gkl-jp.com/{key}/'}
    rows = []
    for tb in re.findall(r'(?s)<table class="card-table">(.*?)</table>', t):
        for tr in re.findall(r'(?s)<tr[^>]*>(.*?)</tr>', tb):
            no = re.search(r'(?s)class="col-no">(.*?)</td>', tr)
            no = no and cell(no[1])
            c = re.findall(r'(?s)<td class="corner-cell ([^"]*)">(.*?)</td>', tr)
            if not no or not no.isdigit() or len(c) != 2:
                continue
            f = []
            for cl, b in c:
                nm = re.search(r'(?s)class="c-name">(.*?)(?:<span|</span>)', b)
                g = re.search(r'(?s)class="c-gym">(.*?)</span>', b)
                f.append((S.name(re.sub(r'\s*[(（][^)）]*[)）]\s*$', '', cell(nm[1]))), re.sub(r'\([ァ-ヶー ]+\)$', '', cell(g[1])) if g else '', 'is-winner' in cl, re.findall(r'class="win-tag[^"]*">([^<]+)<', b)))
            tags = [x for q in f for x in q[3]]
            if '不戦勝' in tags or '中止' in cell(tr) or f[0][2] == f[1][2]:
                print('入れない試合', d, no, f[0][0], f[1][0], tags)
                continue
            q = [re.search(r'(?s)class="%s">(.*?)</td>' % k, tr) for k in ('col-div', 'col-class')]
            ti = ' '.join(['アマチュア'] + [cell(x[1]) for x in q if x])
            rows.append({'sb_id': sid, 'match_no': no, 'title': ti, 'fighter1': f[0][0], 'gym1': f[0][1], 'fighter2': f[1][0], 'gym2': f[1][1],
                         'winner': '1' if f[0][2] else '2', 'method': 'KO' if 'KO' in tags else '判定' if '判定' in tags else '', 'round': '', 'time': '', 'rule': RULE})
    return [(ev, rows)] if rows else []


def main():
    a, gf, gg = sys.argv[1:], [], []
    if a:
        for p in a:
            t = open(p, encoding='utf-8').read()
            b = os.path.basename(p)
            if 'gkl' in b:
                gg += gkl(t, re.search(r'com_([a-z]+)_', b)[1])
            else:
                gf += fm(S.lines(t), re.search(r'events_(.+)_matches', b)[1])
    else:
        for u, pat, out, fn in (('https://firstmatch.jp/events', r'/events/([\w-]+)(?=["/?])', gf, None), ('https://gkl-jp.com/', r'href="(?:https://gkl-jp\.com/|\./|/)([a-z]+)/"', gg, gkl)):
            try:
                t = S.get(u)
            except OSError as e:
                print('読めない', u, e)
                continue
            for k in sorted(set(re.findall(pat, t))):
                time.sleep(1)
                try:
                    out += fn(S.get(u + k + '/'), k) if fn else fm(S.lines(S.get(f'{u}/{k}/matches')), k)
                except OSError as e:
                    print('読めない', k, e)
    import datetime
    today = datetime.date.today().isoformat()
    for out, got in ((FM, gf), (GK, gg)):
        got = [x for x in got if x[1] and x[0]['date'] <= today]   # これからの大会は入れない
        if got:
            save(out, got)
        else:
            print('読めた大会が無い', os.path.basename(out))


if __name__ == '__main__':
    main()
