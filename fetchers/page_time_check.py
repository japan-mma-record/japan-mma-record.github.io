"""KO・一本の試合の時間が、大会の出典ページ（BOUTREVIEW・eFight・GBR・団体公式など。probe の枝の履歴に保存したもの）と違う試合を出す（調べもの用。作業A 122回目）。

使い方（リポジトリのいちばん上で、python3 build.py のあと）:
  git fetch origin probe-web probe-web-b probe-web2 probe-web3 probe-web-d
  python3 fetchers/page_time_check.py > /tmp/time_check.tsv

見方：先頭から、大会番号・日付・団体・試合番号・選手1・選手2・決まり手・R・時間（サイト）・R・時間（ページ）・ページの住所・data/fixes.tsv の出典。
違いの多くは出典どうしの違い（1〜数秒、1分違い）・海外の記録サイトに合わせた試合なので、全部を直すのではなく、
  ①サイトの時間が、ページのとなりの試合の時間と同じ（fixes.tsv に書くときの読み違い）
  ②団体の公式のページと違う
ものを直す。判定の試合に「0:17」のような半端な時間が入っているものも、となりの試合の時間の読み違いのことが多い（--dec で出す）。
"""
import json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rt_fill_pages as R   # noqa: E402

T = re.compile(r'(?:(\d)R(?:OUND)?)?[,、(]?(?:(\d{1,2})[分:\'’′‘](\d{1,2})(?:秒|["”″“]|)?|(\d{1,2})秒)')
HD = re.compile(r'第\d+試合|▼|決勝|◆|■')
MK = re.compile(r'第\d+試合|▼|○|〇|◯|×|●|✕|決勝|◆|■')


def page_time(p, a, c):
    """p（空白を詰めたページの文字）の中で a と c の試合の時間（R, 'm:ss'）。1通りに決まらなければ None"""
    hits = []
    for q, r in ((a, c), (c, a)):
        for m in re.finditer(re.escape(q) + r'(.{0,170}?)' + re.escape(r) + r'(.{0,60})', p):
            if HD.search(m[1]):   # 間に次の試合の見出しがあるものは別の試合
                continue
            z = list(T.finditer(m[1])) or list(T.finditer(MK.split(m[2])[0]))
            hits += [(y[1] or '', f'{int(y[2] or 0)}:{int(y[3] or y[4]):02d}') for y in z if int(y[3] or y[4]) < 60]
    return hits[0] if len({h[1] for h in hits}) == 1 else None


def sec(v):
    m = re.fullmatch(r'(\d+):(\d\d)(?:\.\d+)?', v or '')
    return int(m[1]) * 60 + int(m[2]) if m else None


def main():
    ev = json.load(open('_site/data/events.json', encoding='utf-8'))
    bo = json.load(open('_site/data/bouts.json', encoding='utf-8'))
    if '--dec' in sys.argv:
        for e in ev:
            for x in bo.get(e[0], []):
                if re.match(r'(再?延長|本戦)?判定', x[6] or '') and x[8] and not re.search(r':(00|30)$', x[8]) and not re.search('負傷|途中|偶発|アクシ', x[6]):
                    print(*(e[0], e[1], e[2], x[0], x[2], x[4], x[6], x[7], x[8], e[5][0] if e[5] else ''), sep='\t')
        return
    fx = {}
    for l in open('data/fixes.tsv', encoding='utf-8'):
        c = l.rstrip('\n').split('\t')
        if len(c) > 4 and c[2] == 'time':
            fx[(c[0], c[1])] = c[4]
    pm = R.probemap()
    nz = lambda s: R.nz(s).replace('|', '')
    for e in ev:
        for u in dict.fromkeys(e[5]):
            k = next((v for v in (u, u.rstrip('/'), u + '/') if v in pm), None)
            if not k or 'wikipedia' in u:
                continue
            raw = subprocess.run(['git', 'show', f'{pm[k][0]}:probe/out/{pm[k][1]}.html'], capture_output=True).stdout
            if not raw or len(raw) > 3000000 or raw[:4] == b'%PDF':
                continue
            p = nz(R.page_text(raw))
            for x in bo.get(e[0], []):
                a, c = nz(x[2]), nz(x[4])
                if not x[8] or len(a) < 2 or len(c) < 2 or re.search('判定|分け|ドロー|無効|ノーコン|エキシ|ポイント|勝敗なし', x[6] or ''):
                    continue
                h = page_time(p, a, c)
                if h and sec(x[8]) is not None and abs(sec(h[1]) - sec(x[8])) > 2:
                    f = next((fx[q] for q in ((e[0], str(x[0])), (e[0], f'name:{x[2]} {x[4]}'), (e[0], f'name:{x[4]} {x[2]}')) if q in fx), '')
                    print(*(e[0], e[1], e[2], x[0], x[2], x[4], x[6], x[7], x[8], h[0], h[1], u, f), sep='\t')


if __name__ == '__main__':
    main()
