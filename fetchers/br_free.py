"""BOUTREVIEW の試合結果の記事のうち、毎週の取り込み（fetchers/boutreview_kick.py）が「第N試合」「▼」の見出しが無くて読めなかった記事を読む（100回目。手で一度だけ動かす）。

boutreview_kick.py の「読めなかった記事（日付か試合の片方だけ読めた）」のログに出た記事は、見出しが「メインイベント　キックボクシング　52.5kg契約　3分3R」
「準決勝」「決勝」のように番号の無い形か、「元山祐希 ○〔延長判定…〕× 國枝悠太」の1行の形だった。
  ・「○名前（…）」「×名前（…）」の2行が続く所の、すぐ前の行を見出しとみなし、先頭に「▼」を付けてから boutreview_kick.py の parse で読む
    （勝者は ○× の印だけで決める。決まり手の行が無い試合は入れない。エキシビション・アマチュア・ジュニア・柔術・MMA の見出しは parse が外す）。
  ・「A ○〔決まり手〕× B」の1行の形は「○A」「×B」「決まり手」の3行に直してから読む。
  ・K-1甲子園・K-1カレッジの記事は、見出しの「準決勝」「決勝」の前に、その上の「-55kg …」の階級の行を付ける。
    （ ）の中は「都道府県/高校名・学年/ジム/戦績」なので所属にしない（build.py の一覧で GYMOK を False にする）。

使い方: python3 fetchers/br_free.py 記事一覧のJSON（/wp-json/wp/v2/posts?include=…&_fields=id,date,link,title,content） 記事ID:フォルダ[:大会名] ...
  data/<フォルダ>/events.tsv・bouts.tsv に、記事ごとに1大会（sb_id は日付）として書く（前に書いた同じ sb_id の行は置き換える）。
"""
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boutreview_kick as BK   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']
SKIP = r'アルティメットボクシング'   # キックでない試合
ONE = re.compile(r'^\s*(.+?)\s*([○〇●×△])\s*〔(.+?)〕\s*([○〇●×△])\s*(.+?)\s*$')


def prep(lines, koshien=False):
    out = []
    for x in lines:
        m = ONE.match(x)
        if m:
            out += [m[2] + m[1], m[4] + m[5], m[3]]
        else:
            out.append(x)
    # 「3R 0:30 TKO」「2R 0分42秒 TKO」→「TKO 3R0分30秒」（boutreview_kick.py の parse が読む形）
    out = [re.sub(r'^(\d+)\s*R\s*(\d+)\s*[:分]\s*(\d+)\s*秒?\s*(T?KO|一本|反則|失格)', r'\4 \1R\2分\3秒', x) for x in out]
    lines = out
    isf = [bool(BK.fighter(x)) for x in lines]
    res = list(lines)
    wc = ''
    college = False
    for i, x in enumerate(lines):
        if koshien and i > 15 and re.match(r'^(?:「?ガスワン\s*Presents\s*)?K-1カレッジ', x):
            college = True   # ここから下は K-1カレッジ（大学生）の試合なので入れない
        if college:
            continue
        if koshien and re.match(r'^[-－]\d+\s*kg', x):
            wc = re.match(r'^[-－]\d+\s*kg', x)[0]
        if i + 1 < len(lines) and isf[i] and isf[i + 1] and i > 0 and not isf[i - 1] and not BK.METH.match(lines[i - 1]):
            h = lines[i - 1]
            if len(h) <= 80 and '。' not in h and not BK.HEAD.match(h):
                res[i - 1] = '▼' + ((wc + ' ' + h) if koshien and wc else h)
    return res


def main():
    posts = {str(p['id']): p for p in json.load(open(sys.argv[1], encoding='utf-8'))}
    for arg in sys.argv[2:]:
        pid, folder, *nm = arg.split(':')
        p = posts[pid]
        koshien = 'koshien' in folder
        lines = prep(BK.body_lines(p['content']['rendered']), koshien)
        ev, bouts = BK.parse(lines)
        assert ev['date'], ('日付が読めない', pid)
        sid = ev['date'].replace('-', '')
        nums = [x['match_no'] for x in bouts]
        if not all(nums) or len(set(nums)) < len(nums):
            for i, x in enumerate(bouts):
                x['match_no'] = str(len(bouts) - i)
        bouts = [x for x in bouts if not re.search(SKIP, x['title'])]
        for x in bouts:
            x['sb_id'] = sid
            for k in ('gym1', 'gym2'):
                x[k] = re.sub(r'/\s*\d+(?:\.\d+)?\s*kg$', '', x[k]).strip()   # 「OISHI GYM/52.5kg」の計量の体重
            if koshien:
                x['gym1'] = x['gym2'] = ''
        e = {'sb_id': sid, 'date': ev['date'], 'name': nm[0] if nm else ev['name'], 'venue': ev['venue'], 'url': p['link']}
        d = os.path.join(ROOT, 'data', folder)
        os.makedirs(d, exist_ok=True)
        pe, pb = os.path.join(d, 'events.tsv'), os.path.join(d, 'bouts.tsv')
        old_e = [r for r in csv.DictReader(open(pe, encoding='utf-8'), delimiter='\t')] if os.path.exists(pe) else []
        old_b = [r for r in csv.DictReader(open(pb, encoding='utf-8'), delimiter='\t')] if os.path.exists(pb) else []
        old_e = [r for r in old_e if r['sb_id'] != sid] + [e]
        old_b = [r for r in old_b if r['sb_id'] != sid] + bouts
        with open(pe, 'w', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
            w.writeheader()
            w.writerows(sorted(old_e, key=lambda r: r['sb_id']))
        with open(pb, 'w', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, F, delimiter='\t', lineterminator='\n', extrasaction='ignore')
            w.writeheader()
            w.writerows(sorted(old_b, key=lambda r: (r['sb_id'], -int(r['match_no'] or 0))))
        print(folder, sid, e['name'], e['venue'], '試合', len(bouts))
        for x in bouts:
            print('   ', x['match_no'], x['title'][:30], x['fighter1'], x['gym1'][:15], x['winner'], x['fighter2'], x['gym2'][:15], x['method'], x['round'], x['time'])


if __name__ == '__main__':
    main()
