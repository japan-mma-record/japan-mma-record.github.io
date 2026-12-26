"""YouTube のチャンネルの動画の一覧と、動画の説明文（試合の一覧が書かれているもの）を読む（調べもの用・作業G 2026-12-15）。
使い方（.github/workflows/ytdump.yml）：
  python3 fetchers/ytdump.py list チャンネルの住所 …      → 1行に「ID、題名」（/videos と /streams）
  python3 fetchers/ytdump.py desc 動画ID …                → 動画ごとの題名・公開日・説明文（公開されている動画のページに書かれているもの）
結果は JSON の行を gzip＋base64 にしてログに出す（BEGIN〜END）。"""
import base64, gzip, json, re, subprocess, sys, time, urllib.request


def listing(urls):
    out = []
    for u in urls:
        tabs = [u] if '/playlist' in u else [u.rstrip('/') + t for t in ('/videos', '/streams')]
        for t in tabs:
            r = subprocess.run(['yt-dlp', '--flat-playlist', '--no-warnings', '--extractor-args', 'youtube:lang=ja', '--print', '%(id)s\t%(title)s\t%(duration)s', t], capture_output=True, text=True)
            ls = [x.split('\t') for x in r.stdout.splitlines() if '\t' in x]
            print(t, len(ls), r.stderr.strip()[-200:])
            out += [dict(url=t, id=x[0], title=x[1], dur=x[2] if len(x) > 2 else '') for x in ls]
    return out


def page(vid):
    """動画のページの題名・日付・説明文"""
    rq = urllib.request.Request(f'https://www.youtube.com/watch?v={vid}&hl=ja&gl=JP', headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36', 'Accept-Language': 'ja'})
    h = urllib.request.urlopen(rq, timeout=40).read().decode('utf-8', 'replace')
    d = dict(id=vid)
    m = re.search(r'"attributedDescription(?:BodyText)?":\{"content":("(?:[^"\\]|\\.)*")', h)
    if m:
        d['desc'] = json.loads(m[1])
    m = re.search(r'"videoPrimaryInfoRenderer":\{"title":\{"runs":\[\{"text":("(?:[^"\\]|\\.)*")', h)
    if m:
        d['title'] = json.loads(m[1])
    m = re.search(r'"dateText":\{"simpleText":("(?:[^"\\]|\\.)*")', h)
    if m:
        d['date'] = json.loads(m[1])
    return d


def main():
    mode, a = sys.argv[1], sys.argv[2:]
    if mode == 'list':
        out = listing(a)
    else:
        out, miss = [], 0
        for v in a:
            try:
                d = page(v)
            except Exception as e:
                if getattr(e, 'code', 0) in (403, 429):   # 取りすぎと言われたら、そこで終える（取り直しを続けない）
                    print('断られたので終える', v, e)
                    break
                d = dict(id=v, err=str(e))
            miss = 0 if d.get('title') else miss + 1
            out.append(d)
            if miss >= 5:   # 断られているときは続けない
                print('続けて読めないので止める', v)
                break
            time.sleep(2)
        print('読めた', sum(1 for d in out if d.get('title')), '説明文あり', sum(1 for d in out if d.get('desc')), '/', len(a))
    s = base64.b64encode(gzip.compress('\n'.join(json.dumps(d, ensure_ascii=False) for d in out).encode())).decode()
    print('BEGIN')
    for i in range(0, len(s), 4000):
        print(s[i:i + 4000])
    print('END')


if __name__ == '__main__':
    main()
