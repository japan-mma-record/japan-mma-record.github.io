"""判定・延長判定の試合で R・時間が空のものに、大会の出典ページ（probe-web などの枝に保存したもの）の見出しのルール（「3分3R」「3分3R（延長1R）」など）から
最終ラウンドと終了時間を入れる訂正の行（data/fixes.tsv の形）を作る（調べもの用の手動の道具。作業B 10回目）。dec_fill_pages.py（data/core の大会だけ）と違い、
公式・記事の取り込みの大会（rs…・o…・g… など）も _site/data/bouts.json から見る。

使い方（リポジトリのいちばん上で、python3 build.py のあと）:
  git fetch origin probe-web probe-web-b probe-web2 probe-web3 probe-web-d
  python3 fetchers/rule_fill_pages.py > /tmp/new_fixes.tsv     # 中身を見てから data/fixes.tsv の終わりに足す
  python3 fetchers/rule_fill_pages.py --urls                   # R・時間の空いた判定の試合の大会の出典で、まだ取っていないページの一覧（試合の多い順）

決まり（推測しない）：
- シュートボクシング（2006年から）は、見出しに分数が無くても「エキスパートクラス特別ルール」などのクラスの名前があり、R が出典に書かれている試合には、そのクラスの1ラウンドの長さを時間に入れる。
- ページの中で2人の名前が近く（160字以内）に並んでいて、そのすぐ前の見出し（前の試合の印・結果より後ろ）にルールが1つだけ書かれているときだけ。
- R・時間の出し方は build.py の dec_full_time と同じ（延長は「延長1R」だけの延長判定。延長のあるルールで採点が2票に届かない判定は入れない）。
- 「5回戦」「（3R）」のようにラウンド数だけの見出しは、採点が書かれていてラウンド数と合うときだけ R を入れる（時間は入れない）。
- 見出しにラウンド数が無いときは、3人の採点（10点満点）がそろい、票が勝者と合う「判定」の試合だけ、採点からラウンド数を出す（30-29・29-28 なら3。時間は入れない）。
- 採点（30-29 など）がページか決まり手にあれば、その数がラウンド数と合うものだけ。同じ2人がページの2か所で違うルールのとき・その大会で2回戦っているときは入れない。
- 結果の文に 延長・負傷・反則 などがあるのに、このサイトの決まり手に無い試合は入れない。
"""
import json, os, re, subprocess, sys, unicodedata, collections, csv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT, 'fetchers'))
from rt_fill_pages import probemap, page_text, nz

_s = open('build.py', encoding='utf-8').read(); _i = _s.index('def dec_full_time'); _ns = {'re': re, 'unicodedata': unicodedata}
exec(_s[_i:_s.index('\ndef ', _i + 5)], _ns); dec_full_time = _ns['dec_full_time']
MARK = '○●◯✕△▲〇◎×'
CHECK = '--check' in sys.argv   # もう R・時間の入っている試合で読み方を確かめる（合う・違うの数）
NOSCORE = {'shoot_boxing', 'shoot_boxing_ama', 'ganryujima', 'k1_koshien'}   # シュートポイントで10点を超える・採点の書き方が違う団体は、採点だけからは R を決めない
NOEXT = {'breakingdown', 'shooto_ama'}


RES = re.compile(r'判定|KO|ドロー|引き分け|引分|一本|不戦|没収|反則|無効|\d{2}-\d{2}|\d分\d+秒(?!\d*R)')
HEAD = re.compile(r'第\d+試合|メインイベント|セミファイナル|▼|◆|■')


def header(txt, pos):
    """名前の直前の見出し。「第N試合」などから名前まで（あいだに前の試合の結果が無いこと）。「第N試合」が無いときは、前の試合の印・結果より後ろ"""
    h = txt[max(0, pos - 260):pos]
    k = [m.start() for m in HEAD.finditer(h)]
    if k:
        st = k[-1]
        for a in reversed(k[:-1]):
            if st - a <= 14:
                st = a
        g = h[st:]
        return '' if RES.search(g) or len([c for c in g if c in MARK]) > 1 else g
    h = h[-160:].rstrip(MARK + '|[(【]) 勝者敗:：王挑')
    cut = max([h.rfind(c) for c in MARK] + [m.end() - 1 for m in RES.finditer(h)] + [h.rfind('。'), -1])
    return h[cut + 1:]


def rounds_only(h):
    """「5回戦」「エキスパートクラスルール(3R)」のように、ラウンド数だけの見出し（トーナメントの何回戦かと取り違えないよう、採点と合うときだけ使う）"""
    h = re.sub(r'トーナメント.{0,8}?\d回戦', '', h)
    v = set(re.findall(r'(?<![第\d])([2-6])回戦', h)) | set(re.findall(r'[(（]([2-6])R[)）]', h))
    return v.pop() if len(v) == 1 and '延長' not in h else ''


def scores_ok(s, n, ext):
    v = [max(int(a), int(b)) for a, b in re.findall(r'(?<!\d)([1-5]?\d)-([1-5]?\d)(?!\d)', s) if int(a) >= 8 and int(b) >= 6]
    if ext:
        return not [x for x in v if x > 10 and (x + 9) // 10 != n - 1]
    return not [x for x in v if (x + 9) // 10 != n]


def rounds_by_scores(res, winner):
    """3人の採点（「30-29、30-28、29-28」「三者とも30-29」）から、10点満点の採点方式でのラウンド数。3つそろい、勝者の側の票が2つ以上のときだけ"""
    s = re.sub(r'[−－‐–]', '-', res)
    s = re.sub(r'(?:三者|3者|ジャッジ三者|ジャッジ3名)(?:とも|共)(?:に)?(\d\d-\d\d)', r'\1,\1,\1', s)
    s = re.sub(r'(?<!\d)(\d\d-\d\d)[×xX*]([23])(?!\d)', lambda m: ','.join([m[1]] * int(m[2])), s)
    v = [(int(a), int(b)) for a, b in re.findall(r'(?<![\d.:])(\d\d)-(\d\d)(?![\d:])', s)]
    if len(v) != 3:
        return ''
    mx = [max(a) for a in v]
    n = (max(mx) + 9) // 10
    if n not in (2, 3, 4, 5) or max(mx) < 10 * n - 1 or min(mx) <= 10 * n - 5 or max(mx) - min(min(a) for a in v) > 8:
        return ''
    p, q = sum(a > b for a, b in v), sum(a < b for a, b in v)
    if str(winner) in ('1', '2'):
        return str(n) if max(p, q) >= 2 else ''
    return str(n) if max(p, q) < 2 else ''


def main():
    ev = {e[0]: e for e in json.load(open('_site/data/events.json', encoding='utf-8'))}
    bouts = json.load(open('_site/data/bouts.json', encoding='utf-8'))
    pm = probemap(); stat = collections.Counter(); need = collections.Counter()
    fx = {(r['event_id'], nz(r['match_no'])) for r in csv.DictReader(open('data/fixes.tsv', encoding='utf-8'), delimiter='\t') if r['field'] in ('time', 'round')}
    for eid, bs in bouts.items():
        e = ev[eid]
        if e[2] in NOEXT:
            continue
        pairs = collections.Counter(frozenset((nz(b[2]), nz(b[4]))) for b in bs)
        todo = [b for b in bs if (CHECK or not (b[7] and b[8])) and re.match(r'(延長)?判定|延長$', re.sub(r'\s', '', b[6] or '')) and b[5] not in ('', None, 'nc') and pairs[frozenset((nz(b[2]), nz(b[4])))] == 1 and len(nz(b[2])) > 1 and len(nz(b[4])) > 1]
        if not todo:
            continue
        us = [u for u in e[5] if u in pm or u.split('#')[0] in pm]
        for u in e[5]:
            if u not in us and 'wikipedia' not in u:
                need[u] += len(todo)
        found = collections.defaultdict(set)
        for u in us:
            c, n = pm.get(u) or pm[u.split('#')[0]]
            raw = subprocess.run(['git', 'show', f'{c}:probe/out/{n}.html'], capture_output=True).stdout
            txt = re.sub(r'[\s・=]', '', page_text(raw))
            txt = re.sub(r'(\d分(?:\d+秒)?)[×xX*]([1-9]R)', r'\1\2', re.sub(r'(\d)(?:R|ラウンド)', r'\1R', txt))
            txt = re.sub(r'(?<!\d)(\d)min\.?[×xX*]?([1-9]R)', r'\1分\2', txt)
            for b in todo:
                a1, a2 = nz(b[2]), nz(b[4])
                for m in re.finditer(re.escape(a1) + '|' + re.escape(a2), txt):
                    other = a2 if m.group(0) == a1 else a1
                    j = txt.find(other, m.end(), m.end() + 160)
                    if j < 0 or m.group(0) in txt[m.end():j]:
                        continue
                    mid = txt[m.end():j]
                    if re.search(r'第\d+試合|▼|◆|■', mid):
                        continue
                    h = header(txt, m.start())
                    if '日時' in h or '開始' in h:
                        continue
                    ro = '' if re.search(r'\d分(\d+秒)?\d{1,2}R', h) else rounds_only(h)
                    tail = re.split(r'第\d+試合|▼|◆|■|メインイベント|セミファイナル', txt[j + len(other):j + len(other) + 90])[0]
                    res = mid + tail
                    ext = '延長' in b[6]
                    if re.search(r'負傷|テクニカル|途中|ドクター|反則|偶発|没収', res) or ('延長' in res and not ext):
                        found[id(b)].add(('NG', '', '', '')); continue
                    r, t = dec_full_time(h, b[6], str(b[5]).replace('d', 'draw') if b[5] == 'd' else str(b[5]))
                    if e[2] == 'shoot_boxing' and e[1] >= '2006' and str(b[7]) in '345678' and not re.search(r'\d分', h):
                        # シュートボクシングの階級（クラス）のルールの1ラウンドの長さ：公式の結果ページの見出し（2006〜2026年の約1,400試合）で、エキスパート・フレッシュマンは3分、スターティング・レディースは2分
                        k = re.search(r'(エキスパート|フレッシュマン|スター?テ[ィイ]ング|レディース)クラス', h)
                        if k and not re.search(r'アマチュア|Jr|女子|S-1', h):
                            found[id(b)].add((str(b[7]), '3:00' if k[1] in ('エキスパート', 'フレッシュマン') else '2:00', u, h[-60:]))
                        continue
                    if not ro and not re.search(r'\d分(\d+秒)?\d{1,2}R', h):
                        if ext or len(mid) > 120 or re.search(r'負傷|テクニカル|途中|ドクター|反則|偶発|没収|延長|再戦', res) or e[2] in NOSCORE or b[11] != 'キック':   # 昔のパンクラスは1ラウンドの試合も30点満点なので、キックの試合だけ
                            continue
                        r = rounds_by_scores(res, b[5])
                        if r:
                            sc = re.search(r'[^|]{0,12}\d\d[-−－‐–]\d\d[^|]*', res)
                            found[id(b)].add((r, '', u, '採点 ' + (sc.group(0)[:50] if sc else '')))
                        continue
                    if ro:
                        if ext or not re.search(r'(?<!\d)[2-5]\d-[1-5]\d(?!\d)', res + ' ' + b[6]):
                            continue
                        r, t = ro, ''
                    if not r:
                        stat['ルールで決められない'] += 1; found[id(b)].add(('NG', '', '', '')); continue
                    if not scores_ok(res + ' ' + (b[6] or ''), int(r), ext):
                        stat['採点が合わない'] += 1; found[id(b)].add(('NG', '', '', '')); continue
                    found[id(b)].add((r, t, u, h[-60:]))
        for b in todo:
            f = found.get(id(b)) or set()
            if len({x[0] for x in f}) != 1 or len({x[1] for x in f if x[1]}) > 1 or 'NG' in {x[0] for x in f}:
                stat['見つからない・食い違い'] += 1; continue
            r, t, u, h = sorted(f, key=lambda x: (not x[1], x[2]))[0]
            key = f'name:{b[2]} {b[4]}'
            if CHECK:
                if b[7]:
                    k = ('採点' if h.startswith('採点') else 'R だけ' if not t else 'ルール', '合う' if str(b[7]) == r and (not t or not b[8] or b[8] == t) else '違う')
                    stat[k] += 1
                    if k[1] == '違う':
                        print(k, eid, key, b[6], b[7], b[8], '→', r, t, u, h)
                continue
            if b[7] and str(b[7]) != r:
                stat['R が違う'] += 1; print('R違い', eid, key, b[6], b[7], r, u, h, file=sys.stderr); continue
            if (eid, nz(key)) in fx:
                stat['もう fixes にある'] += 1; continue
            src = f'{u}（「{h}」。{"延長" if "延長" in b[6] else ""}判定で最終ラウンドまで。作業B）' if not h.startswith('採点') else f'{u}（{h}。10点満点の採点からラウンド数。作業B）'
            if not b[7]:
                print('\t'.join((eid, key, 'round', r, src)))
            if t:
                print('\t'.join((eid, key, 'time', t, src)))
            stat['入れた' if t else 'R だけ入れた' if not b[7] else 'もう R がある'] += 1
    if '--urls' in sys.argv:
        for u, n in need.most_common():
            print(n, u, file=sys.stderr)
    print(dict(stat), file=sys.stderr)


if __name__ == '__main__':
    main()
