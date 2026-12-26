"""団体公式の YouTube チャンネルの動画一覧を集める（GitHub Actions で動かす。yt-dlp を使う）。

チャンネル：data/yt_channels.tsv（promotion, url）と、data/videos.tsv にある団体×チャンネルごとに
1本の動画から調べたチャンネル（oEmbed の author_url）。
各チャンネルの「動画」「ライブ」の全部の題名を data/yt/list.tsv（promotion, channel, url, title）に書く。
どの試合の動画かは build.py が題名の「選手名 vs 選手名」で決める（推測しない：両方の選手名が題名にあるものだけ）。
"""
import collections
import csv
import json
import os
import subprocess
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data')


def rows(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp, delimiter='\t'))


def oembed(url):
    try:
        u = 'https://www.youtube.com/oembed?format=json&url=' + urllib.parse.quote(url, safe='')
        return json.loads(urllib.request.urlopen(u, timeout=30).read().decode('utf-8'))
    except Exception:
        return {}


def keep_old(out, old):
    """yt-dlp が YouTube の変化で読めなくなったとき、一覧が消えないようにする（75回目）。
    新しく読めた動画の数が前の一覧の半分より少ない団体は、前の一覧の動画も残す（読み取りの失敗とみなす）。
    それ以外の団体は新しい一覧だけにする（消された動画を外すため）。"""
    new_n = collections.Counter(o[0] for o in out)
    old_n = collections.Counter(r.get('promotion') or '' for r in old)
    bad = {p for p, n in old_n.items() if p and new_n[p] * 2 < n}
    have = {(o[0], o[2]) for o in out}
    for r in old:
        k = (r.get('promotion') or '', r.get('url') or '')
        if k[0] in bad and k[1] and k not in have:
            have.add(k)
            out.append([k[0], r.get('channel') or '', k[1], r.get('title') or ''])
    return out


def main():
    chans = {}   # url → (promotion, name)
    for r in rows(os.path.join(D, 'yt_channels.tsv')):
        chans[r['url'].rstrip('/')] = (r['promotion'], r.get('note') or '')
    sample = {}
    for r in rows(os.path.join(D, 'videos.tsv')):
        sample.setdefault((r['promotion'], r['channel']), r['url'])
    for (promo, ch), u in sample.items():
        a = oembed(u).get('author_url')
        if a and a.rstrip('/') not in chans:
            chans[a.rstrip('/')] = (promo, ch)
    out = []
    for cu, (promo, ch) in chans.items():
        for tab in ('videos', 'streams'):
            try:
                p = subprocess.run(['yt-dlp', '--flat-playlist', '--dump-single-json', '--no-warnings', '--extractor-args', 'youtube:lang=ja', cu + '/' + tab],
                                   capture_output=True, text=True, timeout=900)
                j = json.loads(p.stdout or '{}')
            except Exception:
                continue
            if not isinstance(j, dict):
                continue
            name = j.get('channel') or j.get('uploader') or ch
            for e in j.get('entries') or []:
                if isinstance(e, dict) and e.get('id') and e.get('title'):
                    out.append([promo, name, 'https://www.youtube.com/watch?v=' + e['id'], e['title']])
        print(promo, cu, sum(1 for o in out if o[0] == promo))
    out = keep_old(out, rows(os.path.join(D, 'yt', 'list.tsv')))
    os.makedirs(os.path.join(D, 'yt'), exist_ok=True)
    seen = set()
    with open(os.path.join(D, 'yt', 'list.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(['promotion', 'channel', 'url', 'title'])
        for o in out:
            if (o[0], o[2]) not in seen:
                seen.add((o[0], o[2]))
                w.writerow(o)
    print('動画', len(seen))


if __name__ == '__main__':
    main()
