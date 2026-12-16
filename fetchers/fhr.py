"""F・H・R（旧 令和熾烈大合戦。東京・新宿APEXIA のアマチュア格闘技イベント。MMA・キック・グラップリング）の全試合結果を、公式サイトのニュースから自動で取り込む（作業E 17回目）。

読む所：https://reiwashiretsu-official.com/wp-json/wp/v2/posts （「FHR VOL.13　大会結果」「第9回F・H・R大会 全試合結果」など、題名に「結果」がある大会ごとの記事）と、
  同じ大会の「対戦カード」の記事（VOL.12 の結果には階級・ルール・所属が無いので、組み合わせが同じ試合から入れる）。
書く所：data/mh_fhr/events.tsv・bouts.tsv（sb_id は記事の番号）。
記事の形：「第1試合 60kg KICK 2分2R／ふうま（フリー）／vs／雪夜（BLUE）／勝者：雪夜（2R 0:59 TKO）」。1行に「A vs B勝者：B（判定 0-3）」と続く回もある。
VOL.14 からは「FHR VOL.14」という題の記事に「◎勝った人【2R1:11 TKO】×負けた人」の形で書き足される（marks()）。
入れないもの：中止・エキシビション・ビキニ剥ぎ取りマッチ・ルールの書かれていない試合（ヘビー級トーナメントなど）・勝者の名前が2人のどちらでもない試合。

使い方: python3 fetchers/fhr.py [保存した記事のJSON]
"""
import html
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import k1_ama as A   # noqa: E402

OUT = os.path.join(A.ROOT, 'data', 'mh_fhr')
API = 'https://reiwashiretsu-official.com/wp-json/wp/v2/posts?per_page=100&_fields=id,date,link,title,content'
N = A.N


def lines(p):
    t = re.sub(r'(?i)<br\s*/?>|</p>|</div>|</li>|</h\d>|</tr>', '\n', p['content']['rendered'])
    t = N(html.unescape(re.sub(r'<[^>]+>', '', t))).replace('**', '').replace('🆚', 'vs')
    t = re.sub(r'(?<!\n)(勝者:|第\d+試合|セミファイナル|メインイベント|オープニングファイト|勝敗なし)', r'\n\1', t)
    t = re.sub(r'(?<![a-z\d])\s*(?<![a-z\d])vs(?![a-z\d])\s*', ' vs ', re.sub(r'\n\s*vs\s*\n', ' vs ', t))
    return [re.sub(r'\s+', ' ', x).strip(' ■') for x in t.split('\n') if x.strip(' ■　')]


def rule(s):
    s = s.upper()
    return 'グラップリング' if 'グラップ' in s else 'MMA' if 'MMA' in s else 'キック' if re.search('KICK|キック', s) else 'ボクシング' if 'ボクシング' in s else '柔術' if '柔術' in s else '空道・その他' if 'MIXルール' in s else ''


def person(s):
    s = re.sub(r'\s*※.*$', '', s).strip()
    s = re.sub(r'\(([a-z]+)\)$', r'〔\1〕', s)   # 「浅草七丁目 8(eight)」は名前の読み
    g = ''
    m = re.match(r'^(.+?)\s*\((.*)\)$', s)
    if m and '(' in m[2] and ')' not in m[2].split('(')[0]:   # 「GUC(ジーユーシー)(フリー)」「水口(國士會(ウルトラグループ))」
        q = re.match(r'^(.*\))\s*\(([^()]*(?:\([^()]*\))?)\)$', s)
        s, g = (q[1], q[2]) if q else (m[1], m[2])
    elif m:
        s, g = m[1], m[2]
    s = re.sub(r'選手$', '', s).strip()
    s = s.replace('〔', '(').replace('〕', ')')
    return (re.sub(r'\s+', '', s) if re.search('[一-龥]', s) and not re.search('[A-Za-z]', s) else s), '' if 'チャンピオン' in g else re.sub(r'\([^)]*\)', '', g).strip()


key = lambda s: re.sub(r'[\W_]', '', N(s)).lower()


def result(s):
    """（　）の中 → (決まり手, R, 時間)"""
    r, t = re.search(r'(\d) ?R', s), re.search(r'(\d+)分(\d{1,2})|(\d+):(\d\d)', s)
    r, tm = (r[1] if r else ''), '%s:%02d' % (t[1] or t[3], int(t[2] or t[4])) if t else ''
    q = re.search(r'(\d+)-(\d+)', s)
    if '判定' in s:
        return '判定' + ('%s-%s' % (max(q[1], q[2]), min(q[1], q[2])) if q else ''), '', ''
    if q and not re.search('[^\\d\\s-]', s):
        return 'ポイント%s-%s' % tuple(sorted(q.groups(), key=int, reverse=True)), '', ''
    k = re.search(r'T?KO', s)
    if k or '反則' in s or '失格' in s:
        return k[0] if k else '反則' if '反則' in s else '失格', r, tm
    k = re.sub(r'^\s*(?:\d ?R)?\s*(?:\d+分\d{1,2}秒?|\d+:\d\d)?\s*', '', s).strip()
    k = {'RNC': 'リアネイキッドチョーク', 'ヒール': 'ヒールホールド'}.get(k, k)
    return ('一本（%s）' % k if k and k != '一本' else k), r, tm


def parse(ls, card=None):
    out, bad, head, pair = [], [], '', None
    for x in ls:
        if re.match(r'^(?:第\d+試合|セミファイナル|メインイベント|オープニングファイト)', x):
            h = re.sub(r'^(?:第\d+試合|(?:セミファイナル|メインイベント|オープニングファイト)(?=\())\s*[:：]?\s*', '', x)
            # 対戦カードの記事「第1試合(60kg キックボクシング)楓雅(國士會) vs 柚ノ葉珀(レアリゼ)」
            if ' vs ' in h:
                m = re.match(r'^\(([^()]*)\)\s*(.+?) vs (.+)$', h)
                if m:
                    head, pair = m[1], (person(m[2]), person(m[3]))
                    out.append(dict(head=head, pair=pair))
                continue
            head, pair = h.strip('() '), None
            continue
        if ' vs ' in x and not x.startswith('勝者'):
            a, _, b = x.partition(' vs ')
            m = re.match(r'^\(([^()]*(?:kg|MMA|級|KICK|キック|マッチ)[^()]*)\)\s*(.+)$', a)
            if m:
                head, a = m[1], m[2]
            pair = (person(a), person(b))
            if card is None:
                out.append(dict(head=head, pair=pair))
            continue
        if not x.startswith('勝者'):
            if not pair and len(x) < 60:
                head = (head + ' ' + x).strip()
            continue
        if not pair or card is None:
            continue
        w = re.sub(r'^勝者\s*[:：]\s*', '', x)
        (a, ga), (b, gb) = pair
        pair0, pair = pair, None
        if re.search('中止|シード|勝敗なし|エキシビ', w + head):
            continue
        c = card.get(frozenset((key(a), key(b))))
        if c and not rule(head):
            head = (c['head'] + ' ' + head).strip()
        if c:
            g = {key(n): z for n, z in c['pair']}
            ga, gb = ga or g.get(key(a), ''), gb or g.get(key(b), '')
        rl = rule(head)
        m = re.match(r'^(.*?)\s*\(((?:\d ?R|判定|[^()]*(?:KO|分|反則))[^()]*)\)\s*$', w)
        if not m and rule(head) == '柔術':
            m = re.match(r'^(.*?)\s*\(([^()]*)\)\s*$', w)
        n, res = (m[1], m[2]) if m else (w, '')
        n = re.sub(r'^.*?チャンピオン\s*', '', n)
        kn = key(person(n)[0])
        if 'ノーコンテスト' in w:
            win, me = 'nc', ('ノーコンテスト', '', '')
        else:
            win = '1' if kn and (kn == key(a) or key(a).startswith(kn) or kn.startswith(key(a))) else '2' if kn and (kn == key(b) or key(b).startswith(kn) or kn.startswith(key(b))) else ''
            me = result(res)
        if not rl or not win:
            bad.append('%s | %s vs %s | %s' % (head, a, b, w))
            continue
        out.append(dict(title=re.sub(r'\s+', ' ', re.sub(r'\s*\d分\d?R?\S*.*$', '', head)).strip(), fighter1=a, gym1=ga, fighter2=b, gym2=gb, winner=win, method=me[0], round=me[1], time=me[2], rule=rl))
    return out, bad


def marks(ls):
    """VOL.14 からの形：「▼FHR KICK 60kg契約」の次に「◎増井悠斗(フリー)【2R1:11 TKO】×龍馬(フリー)」（◎＝勝ち、×＝負け。片方の印が無いこともある）"""
    out, bad, head = [], [], ''
    for x in ls:
        if x.startswith('▼'):
            head = re.sub(r'^▼\s*(?:FHR\s*)?', '', x).replace(' vs ', 'vs')
            continue
        if x.startswith('【公開スパーリング'):
            head = 'スパーリング'
            continue
        m = re.match(r'^([◎○×△])?\s*([^【】]+?)\s*【([^【】]*)】\s*([◎○×△])?\s*([^【】]+)$', x)
        if not m or not (m[1] or m[4]) or 'スパーリング' in head:
            continue
        (a, ga), (b, gb) = person(m[2]), person(m[5])
        w = lambda c: {'◎': 'W', '○': 'W', '×': 'L', '△': 'D'}.get(c, '')
        u, v = w(m[1]), w(m[4])
        win = '1' if (u, v) in (('W', 'L'), ('W', ''), ('', 'L')) else '2' if (u, v) in (('L', 'W'), ('', 'W'), ('L', '')) else 'draw' if (u, v) == ('D', 'D') else ''
        rl = rule(head)
        if not rl or not win:
            bad.append('%s | %s' % (head, x))
            continue
        me = result(m[3].replace('勝ち', ''))
        out.append(dict(title=head, fighter1=a, gym1=ga, fighter2=b, gym2=gb, winner=win, method=me[0], round=me[1], time=me[2], rule=rl))
    return out, bad


def main():
    data = open(sys.argv[1], 'rb').read() if len(sys.argv) > 1 else A.get(API)
    try:
        P = json.loads(data)
    except ValueError:
        sys.exit('公式の記事が読めない')
    E = {e['sb_id']: e for e in A.read(os.path.join(OUT, 'events.tsv'))}
    B = {}
    for b in A.read(os.path.join(OUT, 'bouts.tsv')):
        B.setdefault(b['sb_id'], []).append(b)
    vol = lambda t: next(iter(re.findall(r'VOL\s*[.,]?\s*(\d+)|第(\d+)回', N(t), re.I)), None)
    for p in P:
        t = N(html.unescape(p['title']['rendered']))
        new = len(re.findall(r'[◎○]', p['content']['rendered'])) >= 5 and '【' in p['content']['rendered']
        if not (re.search(r'(?:大会|試合)結果', t) or new) or 'タイトル' in t or not vol(t):
            continue
        ls, v = lines(p), ''.join(vol(t))
        card = {}
        for q in P:
            u = N(html.unescape(q['title']['rendered']))
            if q['id'] != p['id'] and vol(u) and ''.join(vol(u)) == v and re.search(r'対戦カード|VOL\.\d+$', u):
                for c in parse(lines(q))[0]:
                    card[frozenset(key(n) for n, _ in c['pair'])] = c
        rows, bad = parse(ls, card)
        if new and len(marks(ls)[0]) > len(rows):
            rows, bad = marks(ls)
        txt = ' '.join(ls[:30])
        d = re.search(r'(20\d\d)年(\d+)月(\d+)日', txt)
        if not d or not rows:
            print('読めない', p['id'], t)
            continue
        i = str(p['id'])
        date = '%s-%02d-%02d' % (d[1], int(d[2]), int(d[3]))
        print(date, t, len(rows), '試合 入れない', len(bad), bad[:12])
        if i in E and len(rows) < .8 * len(B.get(i, [])):
            continue
        E[i] = dict(sb_id=i, date=date, name='FHR VOL.' + v if int(v) >= 10 else '第%s回F・H・R大会' % v, venue='東京・新宿APEXIA' if 'APEXIA' in txt else '', url=p['link'])
        B[i] = [dict(r, sb_id=i, match_no=str(k)) for k, r in enumerate(rows, 1)]
    os.makedirs(OUT, exist_ok=True)
    order = sorted(E.values(), key=lambda e: e['date'])
    for f, h, rs in (('events.tsv', A.EVH, order), ('bouts.tsv', A.BTH, [b for e in order for b in B.get(e['sb_id'], [])])):
        with open(os.path.join(OUT, f), 'w', encoding='utf-8', newline='') as o:
            o.write('\t'.join(h) + '\n' + ''.join('\t'.join(re.sub(r'[\t\r\n]', ' ', str(r.get(k) or '')) for k in h) + '\n' for r in rs))


if __name__ == '__main__':
    main()
