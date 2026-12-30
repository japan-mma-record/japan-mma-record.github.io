"""ボクサーのデータベース Boxing Timeline（boxingtimeline.com）の選手ページの「アカウント」から、日本のボクサー本人の X・Instagram を集める（調べもの用。作業9 2026-12-30）。

GitHub Actions の sns.yml（only に btl）で手で動かす。Claude は使わない。
- 五十音の索引（/search/?kana=あ …、10人ずつ「もっと見る」で続く）を全部たどり、選手の名前・所属・ページの住所を集める。
- data/sns/btl_want.txt（このサイトで SNS の無いボクサーの名前。1行1人、空白なし）に名前が載っている選手だけ、選手ページを読んで
  「アカウント」の欄の Instagram・X（Twitter）を取る。
- 結果は data/sns/boxingtimeline.tsv（slug, name, kana, gym, x, instagram）。名前と所属をサイトの試合と照らして、
  作業9 が手で data/sns/manual.tsv に入れる（自動では付けない）。
- robots.txt で断られているページは読まない。1件ごとに DELAY 秒（既定 2）あける。429 が出たらやめる。
使い方: python3 fetchers/sns_boxingtimeline.py
"""
import csv, html, os, re, sys, time, urllib.error, urllib.parse, urllib.request, urllib.robotparser

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://www.boxingtimeline.com'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 (japan-mma-record; japan.mma.record@gmail.com)'
WANT = os.path.join(HERE, 'data', 'sns', 'btl_want.txt')
OUT = os.path.join(HERE, 'data', 'sns', 'boxingtimeline.tsv')
DELAY = float(os.environ.get('DELAY') or 2)
BUDGET = float(os.environ.get('BUDGET_MIN') or 100) * 60
KANA = 'あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわ'
T0 = time.time()
STOP = False


def get(u):
    global STOP
    time.sleep(DELAY)
    try:
        req = urllib.request.Request(u, headers={'User-Agent': UA, 'Accept-Encoding': 'identity'})
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        if e.code == 429:
            STOP = True
            print('429 なのでやめる', u)
        return ''
    except Exception as e:
        print('ERR', u, e)
        return ''


def lines(t):
    """HTML → 中身の行（タグの所で区切る）"""
    t = re.sub(r'(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->', '', t)
    t = re.sub(r'<a\b[^>]*href="([^"]*)"[^>]*>', lambda m: '\n⟨' + html.unescape(m.group(1)) + '⟩\n', t)
    t = re.sub(r'<[^>]+>', '\n', t)
    return [s.strip() for s in html.unescape(t).split('\n') if s.strip()]


# 字の違い（髙／高 など）は同じとみなして探す（作業9 25回目）。付けるときは作業9 が所属と照らす
FOLD = str.maketrans('髙﨑嵜齋齊斎邊邉澤濱廣國眞德槇冨栁瀨淸靜龍渕條塚隆', '高崎崎斉斉斉辺辺沢浜広国真徳槙富柳瀬清静竜淵条塚隆')


def norm(s):
    return re.sub(r'[\s\u3000・]', '', s or '').translate(FOLD)


def parse_index(t):
    """索引の1ページ → ([(slug, 名前, かな, 所属)], 次のページの住所)（fetchers/test_all.py で確かめる）"""
    L = lines(t)
    out = []
    idx = [i for i, s in enumerate(L) if s == '名前']
    for n, i in enumerate(idx):
        end = idx[n + 1] if n + 1 < len(idx) else len(L)
        sl = ''
        for j in list(range(i - 1, max(-1, i - 4), -1)) + list(range(i + 1, min(end, i + 8))):
            m = re.fullmatch(r'⟨/([a-z0-9-]+)/⟩', L[j])
            if m:
                sl = m.group(1)
                break
        if not sl or i + 1 >= len(L):
            continue
        rest = [x for x in L[i + 1:end] if not x.startswith('⟨')]
        if not rest:
            continue
        name = rest[0]
        kana = rest[2] if len(rest) > 2 and rest[1] == '(' and rest[2] != ')' else ''
        gym = ''
        for j in range(i, end - 1):
            if L[j] == '所属':
                gym = L[j + 1]
                break
        out.append((sl, name, kana, gym))
    nx = re.search(r'⟨(/search/\?kana=[^⟩]*?&(?:amp;)?next=[a-z0-9-]+)⟩', '\n'.join(L))
    return out, (BASE + nx.group(1).replace('&amp;', '&') if nx else '')


def parse_boxer(t):
    """選手ページ → (X, Instagram)。「アカウント」の欄のリンクだけを見る（fetchers/test_all.py で確かめる）"""
    L = lines(t)
    try:
        k = L.index('アカウント')
    except ValueError:
        return '', ''
    x = ig = ''
    for s in L[k + 1:k + 40]:
        if s in ('サイトについて', 'プライバシー'):
            break
        a = re.fullmatch(r'⟨https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]{1,30})/?(?:\?[^⟩]*)?⟩', s)
        if a and not ig and a.group(1).lower() not in ('p', 'reel', 'explore', 'stories'):
            ig = a.group(1)
        b = re.fullmatch(r'⟨https?://(?:www\.|mobile\.)?(?:twitter|x)\.com/([A-Za-z0-9_]{1,15})/?(?:\?[^⟩]*)?⟩', s)
        if b and not x and b.group(1).lower() not in ('intent', 'share', 'home', 'boxingtimeline'):
            x = b.group(1)
    return x, ig


def main():
    rp = urllib.robotparser.RobotFileParser()
    try:
        req = urllib.request.Request(BASE + '/robots.txt', headers={'User-Agent': UA, 'Accept-Encoding': 'identity'})
        with urllib.request.urlopen(req, timeout=30) as r:
            rp.parse(r.read().decode('utf-8', 'replace').splitlines())
    except Exception as e:
        print('robots.txt が読めない', e)
        rp.parse([])
    want = set()
    if os.path.exists(WANT):
        want = {norm(l) for l in open(WANT, encoding='utf-8') if l.strip() and not l.startswith('#')}
    print('探す名前', len(want))
    rows, seen = [], set()
    if os.path.exists(OUT):
        for r in csv.DictReader(open(OUT, encoding='utf-8'), delimiter='\t'):
            rows.append(r)
            seen.add(r['slug'])
    nidx = nbox = 0
    for k in KANA:
        u = BASE + '/search/?kana=' + urllib.parse.quote(k)
        while u and not STOP and time.time() - T0 < BUDGET:
            if not rp.can_fetch(UA, u):
                print('robots で断られている', u)
                break
            t = get(u)
            nidx += 1
            ents, u = parse_index(t)
            for sl, name, kana, gym in ents:
                if sl in seen or norm(name) not in want or STOP:
                    continue
                pu = BASE + '/' + sl + '/'
                if not rp.can_fetch(UA, pu):
                    continue
                x, ig = parse_boxer(get(pu))
                nbox += 1
                seen.add(sl)
                rows.append({'slug': sl, 'name': name, 'kana': kana, 'gym': gym, 'x': x, 'instagram': ig})
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, ['slug', 'name', 'kana', 'gym', 'x', 'instagram'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    print('索引のページ', nidx, '読んだ選手ページ', nbox, 'SNS あり', sum(1 for r in rows if r['x'] or r['instagram']), '全部', len(rows))


if __name__ == '__main__':
    main()
