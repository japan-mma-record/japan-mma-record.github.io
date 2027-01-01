#!/usr/bin/env python3
"""JBJJF のトーナメント表（Google スプレッドシートの CSV）の勝ち上がりの印のある試合のうち、サイトに無いものを書き出す（作業8 2027-01-02）。
使い方（ビルドのあと）: python3 data/team/work/jbjjf_table_vs_site_sagyo8.py <CSV の入ったフォルダ>
  フォルダの各ファイルは1行目が住所（…/d/e/<2PACX-…>/pub?gid=…&output=csv）、2行目から CSV（textdump.yml の出力の形）。
出力: data/team/work/jbjjf_table_missing_sagyo8.tsv
入れる候補は、勝者が印（1/2）と名前で決まり（jbjjf_bracket.parse の by が空）、欠場・棄権・不戦・失格の無い2人で、
同じ表を出典に持つ大会に同じ2人の試合が無いもの。区分の頭の優勝・準優勝が決勝の2人と勝者に合うかも書く。
"""
import collections, csv, glob, json, os, re, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, 'fetchers'))
import jbjjf_bracket as jb  # noqa

BAD = re.compile('欠場|棄権|不戦|失格|キャンセル|の勝者|の敗者')
SITE = os.path.join(ROOT, '_site')


FOLD = str.maketrans('髙﨑嵜濵濱邉邊齋齊斎澤會廣國德惠眞條奧栁槇藪ニ兠籐桒佛櫻寶寳澁杦', '高崎崎浜浜辺辺斉斉斉沢会広国徳恵真条奥柳槙薮二兜藤桑仏桜宝宝渋杉')


def k(n):
    import unicodedata
    return re.sub(r'[\s　※・･]', '', unicodedata.normalize('NFKC', n or '')).lower().translate(FOLD)


def dk(w):
    import unicodedata
    w = unicodedata.normalize('NFKC', (w or '').split('・')[0])
    w = re.sub(r'[（(][^）)]*[）)]|\s', '', w)
    return w.replace('オレンジ帯', '橙帯')


ev = {e[0]: e for e in json.load(open(os.path.join(SITE, 'data', 'events.json'), encoding='utf-8'))}
sid_e = collections.defaultdict(set)
for e in ev.values():
    for s in e[5]:
        m = re.search(r'2PACX-[A-Za-z0-9_-]+', s)
        if m:
            sid_e[m.group(0)].add(e[0])
bouts = {}
for p in glob.glob(os.path.join(SITE, 'data', 'b', '*.json')):
    bouts.update(json.load(open(p, encoding='utf-8')))
# 名前の別名（英字の名前は順番違いもあるので、文字の並びで）
def kk(n):
    n = k(n)
    return ''.join(sorted(n)) if n.isascii() else n

out = []
seen = set()
for f in sorted(glob.glob(os.path.join(sys.argv[1], '*'))):
    t = open(f, encoding='utf-8', errors='replace').read()
    if '\n' not in t:
        continue
    url, body = t.split('\n', 1)
    m = re.search(r'2PACX-[A-Za-z0-9_-]+', url)
    if not m or 'output=csv' not in url:
        continue
    sid = m.group(0)
    eids = sid_e.get(sid) or set()
    if not eids:
        continue
    pairs = set()
    fc = collections.Counter()   # サイトの（区分, 選手）の試合数
    dno = set()   # 同じ区分・同じ試合番号の試合がもうあれば、名前の書き方が違っても同じ試合とみる（兠山／兜山・城新ニ／城新二・グラント・ボグダノフ など）
    for e in eids:
        for b in bouts.get(e, []):
            pairs.add(frozenset((kk(b[2]), kk(b[4]))))
            dno.add((dk(b[9]), str(b[0])))
            fc[(dk(b[9]), kk(b[2]))] += 1
            fc[(dk(b[9]), kk(b[4]))] += 1
    with tempfile.NamedTemporaryFile('w', suffix='.csv', delete=False, encoding='utf-8') as tf:
        tf.write(body)
    try:
        bs = jb.parse(tf.name)
    except Exception as ex:   # noqa
        print('ERR', url, ex)
        continue
    finally:
        os.unlink(tf.name)
    tc = collections.Counter()
    for b in bs:
        if b['f1'] and b['f2'] and not BAD.search(b['f1'] + b['f2']):
            tc[(dk(b['division']), kk(b['f1']))] += 1
            tc[(dk(b['division']), kk(b['f2']))] += 1
    for b in bs:
        # 片方の選手の名前がサイトと同じ書き方で、その区分の試合の数が表と同じかより多いなら、相手の名前の書き方が違うだけとみる
        d0 = dk(b['division'])
        if any(fc[(d0, kk(x))] and fc[(d0, kk(x))] >= tc[(d0, kk(x))] for x in (b['f1'], b['f2'])):
            continue
        if b['winner'] not in ('1', '2') or b['by'] or not b['f1'] or not b['f2'] or b['f1'] == b['f2']:
            continue
        if BAD.search(b['f1'] + b['f2']):
            continue
        if frozenset((kk(b['f1']), kk(b['f2']))) in pairs or (dk(b['division']), str(b['match_no'])) in dno:
            continue
        key = (sid, b['division'], b['match_no'], b['f1'], b['f2'])
        if key in seen:
            continue
        seen.add(key)
        w = b['f1'] if b['winner'] == '1' else b['f2']
        chk = ''
        if b['round'] == '決勝' and b['champ']:
            chk = 'ok' if (k(w) == k(b['champ']) and {k(b['f1']), k(b['f2'])} == {k(b['champ']), k(b['second'])}) else 'ng'
        e = sorted(eids)[0]
        out.append([e, ev[e][1], ev[e][3], b['division'], b['weight'], b['n'], b['match_no'], b['round'], b['f1'], b['f2'], b['winner'], w, chk, url])
op = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'jbjjf_table_missing_sagyo8.tsv')
with open(op, 'w', encoding='utf-8') as fp:
    fp.write('event_id\tdate\tevent\tdivision\tweight\tn\tmatch_no\tround\tf1\tf2\twinner\twinner_name\tfinal_vs_head\tsource\n')
    for r in out:
        fp.write('\t'.join(str(x).replace('\t', ' ') for x in r) + '\n')
print(len(out), op)
print(collections.Counter(r[0] for r in out).most_common(30))
