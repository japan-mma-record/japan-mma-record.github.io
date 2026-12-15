"""判定の試合で R・時間が空のものに、出典ページの「まとまりの見出し」のルールから最終ラウンドと終了時間を入れる訂正の行（data/fixes.tsv の形）を作る
（調べもの用の手動の道具。作業B 13回目・2026-12-15）。rule_fill_pages.py は試合のすぐ前の見出しだけを見るので、
「▼ジュニアCクラス1分2R」「【一般Bクラス】1分30秒2R」「◎一般 Aクラス 3分2R」のように1つの見出しが後ろの何試合にもかかるページ
（週刊ファイトのアマチュアのキックの結果など）を、こちらで読む。

使い方（python3 build.py のあと、probe-web・probe-web-b などの枝を fetch してから）:
  python3 fetchers/group_rule_pages.py > /tmp/new_fixes.tsv    # 中身を見てから data/fixes.tsv の終わりに足す
  python3 fetchers/group_rule_pages.py --check                 # もう R・時間の入っている試合で読み方を確かめる

決まり（推測しない）：
- ページを「第N試合」で区切り、その試合の区切りの中に2人の名前があるときだけ。試合の見出し（第N試合の行）に「1分2R」があればそれ、
  無ければ、その前のいちばん近いまとまりの見出し（【◎▼■≪〈 で始まる、または「クラス」「ルール」「マッチ」「トーナメント」で終わる短い行）のルール。
  まとまりの見出しにルールが無いときは、前のまとまりのルールを引きつがない。
- 試合の区切りの中に「延長・ex・EX・負傷・中止・エキシ・ポイント」があるもの、ルールに延長のあるもので採点が2票に届かないもの、
  同じ2人がページや大会に2回出てくるものは入れない。
"""
import collections, csv, json, os, re, sys, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT, 'fetchers'))
from rt_fill_pages import probemap, page_text, nz
import subprocess

CHECK = '--check' in sys.argv
RULE = re.compile(r'(?<![\d.．])(?:(\d{1,2}(?:\.5)?)\s*(?:分|m(?=\s*[×xX]))\s*(?:(30)\s*秒\s*|(半)\s*)?|(60|90|120)\s*秒\s*)[×xX●・]?\s*(\d)\s*(?:R|ラウンド|回戦)(?!\s*\d+\s*分)')
NO = re.compile(r'第\s*\d{1,3}\s*(?:試合|戦)|(?:メイン|セミ)[^|]{0,12}(?:試合|イベント|ファイナル)')
GROUP = re.compile(r'^\s*(?:[【◎▼■≪〈]|.{0,24}(?:クラス|ルール|マッチ|トーナメント|の部)\s*[】〉≫]?\s*$)')
NOTG = re.compile(r'賞|獲得|王者|選手$|VS|vs|[○〇●×△◯]|道場\)|ジム\)')
BAD = re.compile(r'延長|(?<![A-Za-z])[eE][xX](?![A-Za-z])|負傷|中止|エキシ|不戦|ポイント|本戦|P\s*\d+\s*-')


def rule(s):
    r = {(int(x.group(5)), '%d:%s' % (int(float(x.group(1))), '30' if '.5' in x.group(1) or x.group(3) else x.group(2) or '00') if x.group(1) else {'60': '1:00', '90': '1:30', '120': '2:00'}[x.group(4)]) for x in RULE.finditer(s)}
    return (r.pop(), bool(re.search(r'延長|(?<![A-Za-z])EX', s))) if len(r) == 1 else None


def cut(s):
    """「第N試合」の書かれていない次の試合（別のルールの見出し・セミファイナルなど）の前で切る"""
    h, _, r = s.partition('|')
    m = RULE.search(r)
    return h + '|' + (r[:m.start()].rsplit('|', 1)[0] if m else r)


def segments(t):
    """[(ルール か None, 区切りの文)]"""
    out, grp, cur, head, pos = [], None, None, None, 0
    for ln in t.split('|'):
        ln = ln.strip()
        if NO.search(ln) and len(ln) < 160 and not re.search(r'獲得|優秀|AWARD|BEST', ln):
            if cur is not None:
                out.append((rule(head) or grp, cur))
            cur, head, pos = ln, ln, 0
            continue
        if GROUP.search(ln) and not NOTG.search(ln) and len(ln) < 60:
            if cur is not None:
                out.append((rule(head) or grp, cur)); cur = None
            grp = rule(ln)
            continue
        if cur is not None:
            pos += 1   # 「第11試合」の次の行に「スーパーフライ級(-53kg)3分3R延長1R」とあるページ（RISE 公式など）
            if pos <= 2 and not RULE.search(head) and RULE.search(ln) and len(ln) < 80 and not re.search(r'[○〇●×△◯◎]|判定|KO', ln):
                head += ' ' + ln; cur = head
                continue
            cur += ' | ' + ln
    if cur is not None:
        out.append((rule(head) or grp, cur))
    return out


def main():
    E = json.load(open('_site/data/events.json', encoding='utf-8')); B = json.load(open('_site/data/bouts.json', encoding='utf-8'))
    bjj = set(json.load(open('data/site.json', encoding='utf-8'))['bjj_promotions'])
    have = {(r['event_id'], r['match_no'], r['field']) for r in csv.DictReader(open('data/fixes.tsv', encoding='utf-8'), delimiter='\t', quoting=3)}
    pm = probemap(); cnt = collections.Counter()
    for e in E:
        if e[2] in bjj:
            continue
        bl = B.get(e[0], [])
        todo = [b for b in bl if '判定' in (b[6] or '') and not re.search('延長|テクニカル|負傷', b[6]) and '柔術' not in (b[11] or '') and (CHECK and b[7] and b[8] or not CHECK and not (b[7] and b[8]))]
        if not todo:
            continue
        pairs = collections.Counter(frozenset((nz(b[2]), nz(b[4]))) for b in bl)
        res = collections.defaultdict(set); src = {}
        for u in e[5]:
            u = re.sub(r'（.*$', '', u)
            if u not in pm or 'wikipedia' in u:
                continue
            c, n = pm[u]
            seg = [(r, nz(cut(s)), cut(s)) for r, s in segments(page_text(subprocess.run(['git', 'show', f'{c}:probe/out/{n}.html'], capture_output=True).stdout))]
            for b in todo:
                f1, f2 = nz(b[2]), nz(b[4])
                if min(len(f1), len(f2)) < 2 or pairs[frozenset((f1, f2))] > 1:
                    continue
                hit = [x for x in seg if f1 in x[1][:230] and f2 in x[1][:230]]
                if len(hit) != 1:
                    continue
                r, _, s = hit[0]
                if r is None or BAD.search(re.split(r'\|', s, maxsplit=1)[-1][:400]) or r[1] and not re.search(r'[23]\s*[-－]\s*[01]|[01]\s*[-－]\s*[23]', b[6]):
                    continue
                res[id(b)].add(r[0]); src[id(b)] = (u, s)
        for b in todo:
            v = res.get(id(b))
            if not v or len(v) > 1:
                continue
            (rd, tm), = v
            if CHECK:
                ok = str(b[7]) == str(rd) and b[8] == tm
                cnt['合う' if ok else '違う'] += 1
                if not ok:
                    print('違う', e[0], b[2], b[4], b[6:9], rd, tm, src[id(b)][0], src[id(b)][1][:230].replace('\n', ' '), file=sys.stderr)
                continue
            if b[7] and str(b[7]) != str(rd) or b[8] and b[8] != tm:
                cnt['食い違い'] += 1; continue
            k = f'name:{b[2]} {b[4]}'
            for f, old, val in (('round', b[7], rd), ('time', b[8], tm)):
                if not old and (e[0], k, f) not in have:
                    print(e[0], k, f, val, f'{src[id(b)][0]}（見出しのルール {tm}×{rd}R。判定で最終ラウンドまで。作業B）', sep='\t'); cnt[f] += 1
    print(dict(cnt), file=sys.stderr)


if __name__ == '__main__':
    main()
