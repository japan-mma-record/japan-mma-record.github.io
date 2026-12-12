"""バトル・ニュース（battle-news.com）の【試合結果】の記事から、キックの大会の全試合を取り込む（一度だけ読むもの。毎週は動かさない）。

KNOCK OUT の2016〜2017年（vol.0・vol.2）は KNOCK OUT 公式（2021年から）にも eFight の「result-」の記事にも無いので、この記事から入れた（92回目）。
記事の形：
  『KNOCK OUT vol.2』
  日程：2017年4月1日（土）
  会場：大田区総合体育館
  ▼3分×5R 64.5kg契約
  ○不可思（クロスポイント吉祥寺）
  4R　1分1秒 TKO
  ●水落洋祐（はまっこムエタイジム）
勝者は印（○＝勝ち、●＝負け、△＝引き分け）だけで決める（推測しない）。読み方は eFight の記事と同じ（efight_kick.parse）。

使い方: python3 fetchers/battlenews_kick.py <フォルダ> <保存した記事のHTML> ...   （記事は probe-web で取る。シェルからは読めない）
  例: python3 fetchers/battlenews_kick.py bn_knockout probe/out/1.html probe/out/3.html
data/<フォルダ>/events.tsv・bouts.tsv に書く（K-1・RISE と同じ形。sb_id は大会の日付）。build.py の一覧に同じフォルダを書くと取り込まれる。
"""
import csv
import html as H
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lines(page):
    """記事 → eFight の記事と同じ形の行（大会名・「YYYY年M月D日 会場」・▼見出し・印つきの選手・決まり手）"""
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', page, flags=re.S)
    t = re.sub(r'<br\s*/?>|</p>|</div>|</li>|</h\d>', '\n', t)
    t = H.unescape(re.sub(r'<[^>]+>', '', t)).replace('\xa0', ' ')
    L = [unicodedata.normalize('NFKC', re.sub(r'[ \t　]+', ' ', x)).strip() for x in t.split('\n') if x.strip()]
    i = next((j for j, x in enumerate(L) if x.startswith('日程:')), None)
    d = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', L[i]) if i is not None else None
    if not d:
        return []
    name = next((L[j].strip('『』') for j in range(i - 1, max(i - 4, 0), -1) if L[j].startswith('『')), '')
    venue = next((x.split(':', 1)[1].strip() for x in L[i:i + 5] if x.startswith('会場:')), '')
    out, n = [name, f'{d[1]}年{d[2]}月{d[3]}日 {venue}'], 0
    for x in L[i + 1:]:
        if re.match(r'^第\s*1\s*試合$', x) and n:
            break   # 結果の一覧のあとの試合ごとの文章は読まない
        if x.startswith('▼'):
            n += 1
            h = x.lstrip('▼').strip()
            x = '▼' + (h if re.match(r'^第\s*\d+\s*試合', h) else f'第{n}試合 ' + h)
        m = re.match(r'^(\d+)R\s*(?:(\d+)分)?\s*(?:(\d+)秒)?\s*(T?KO)', x)
        if m:
            x = f'{m[4]} {m[1]}R{m[2] or 0}分{m[3] or 0}秒'
        else:
            m = re.match(r'^\d+R\s*((?:判定|反則|負傷|ドクター|引き?分|ドロー).*)$', x)
            if m:
                x = m[1]
        out.append(x)
    return out


def main(folder, paths):
    import efight_kick
    evs, bs = [], []
    for p in paths:
        e, b = efight_kick.parse(lines(open(p, encoding='utf-8', errors='replace').read()), '')
        if not e['date'] or not b:
            print('読めない', p)
            continue
        sid = e['date'].replace('-', '')
        import collections
        us = collections.Counter(re.findall(r'https://battle-news\.com/\?p=\d+', open(p, encoding='utf-8', errors='replace').read())).most_common(1)
        evs.append(dict(e, sb_id=sid, url=us[0][0] if us else ''))
        for x in b:
            x['sb_id'] = sid
        bs += b
        print(sid, e['name'], len(b))
    d = os.path.join(ROOT, 'data', folder)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(evs)
    with open(os.path.join(d, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(bs)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
