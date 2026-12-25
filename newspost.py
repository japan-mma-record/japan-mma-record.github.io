"""海外の柔術ニュースを日本語で紹介する X 投稿（@japanmmarecord）。

海外の柔術・グラップリングのニュースサイトの新着記事（RSS）を読み、AI が日本語の短い紹介文を書いて、
Buffer 経由で X に予約投稿する（xpost.py と同じ Buffer の鍵を使う。X の API 料金はかからない）。

【著作権】記事を訳して載せるのではなく、AI が自分の言葉で書いた2〜3文の紹介と、元の記事へのリンク・出典名だけを投稿する。
【選手名】日本の選手の名前は、このサイトの対応表（ローマ字→日本語。確かめた表記）にあるものだけ漢字・かなで書き、
         表に無い日本の選手はローマ字のまま書く（漢字を推測で書かない）。
【AI】Google の Gemini（無料の枠）。鍵は GitHub の Secrets の GEMINI_API_KEY。
【はじめの1回】まだ data/news_preview.txt が無いうちは、決まった時刻に動いても投稿せず、ためしの投稿文を書くだけ（次の日から投稿する）。

使い方:
  python3 newspost.py           … 新しい記事を選んで、次の日（朝8時前なら今日）の 9:00・12:00・15:00・18:00・21:00（日本時間）に予約する
  python3 newspost.py --dry     … 投稿はせず、投稿文を data/news_preview.txt に書くだけ（ためし）
記録: data/news_posted.tsv（投稿した記事。同じ記事を2回出さない）、data/news_done.txt（その日に予約し終えた印）
"""
import datetime, email.utils, html, json, os, re, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
JST = datetime.timezone(datetime.timedelta(hours=9))
UA = 'Mozilla/5.0 (compatible; japan-mma-record news bot; +https://japan-mma-record.github.io/)'

# 読むサイト（RSS）。取れないサイトは飛ばす
FEEDS = [
    ('BJJEE', 'https://www.bjjee.com/feed/'),
    ('BJJ Heroes', 'https://www.bjjheroes.com/feed'),
    ('Jits Magazine', 'https://jitsmagazine.com/feed/'),
    ('GRACIEMAG', 'https://www.graciemag.com/feed/'),
    ('ADCC', 'https://adcombat.com/feed/'),
    ('BJJ World', 'https://bjj-world.com/feed/'),
    ('VF Comunica', 'https://vfcomunica.com/feed/'),
]
SLOTS = [9, 12, 15, 18, 21]   # 1日に出す時刻（日本時間）。1日あたりの本数もこの数まで（2026-12-19 管理者が決めた）
MAX_AGE_H = 72                # これより古い記事は出さない
MODELS = ['gemini-flash-latest', 'gemini-flash-lite-latest']   # 前のが使えないとき（回数切れ・終了など）は次
POSTED = os.path.join(HERE, 'data', 'news_posted.tsv')
DONE = os.path.join(HERE, 'data', 'news_done.txt')
PREVIEW = os.path.join(HERE, 'data', 'news_preview.txt')


# ---------- 記事を集める ----------
def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read()


def strip_tags(s):
    s = re.sub(r'(?is)<(script|style|figure)[^>]*>.*?</\1>', ' ', s or '')
    s = re.sub(r'<[^>]+>', ' ', s)
    return re.sub(r'\s+', ' ', html.unescape(s)).strip()


def parse_date(s):
    try:
        d = email.utils.parsedate_to_datetime(s)
    except Exception:
        try:
            d = datetime.datetime.fromisoformat((s or '').replace('Z', '+00:00'))
        except Exception:
            return None
    return d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)


def tag(block, name):
    m = re.search(r'<' + name + r'(?:\s[^>]*)?>(.*?)</' + name + r'>', block, re.S)
    if not m:
        return ''
    v = m.group(1).strip()
    c = re.fullmatch(r'<!\[CDATA\[(.*)\]\]>', v, re.S)
    return c.group(1) if c else v


def wp_json_as_rss(src, base):
    """RSS が取れない WordPress のサイト（BJJEE・ADCC など）は、WordPress の JSON から同じ形に直して読む"""
    try:
        posts = json.loads(fetch(base + 'wp-json/wp/v2/posts?per_page=20&_fields=date_gmt,link,title,content'))
    except Exception as ex:
        print(f'{src}: WordPress の JSON も読めなかった（{ex}）')
        return ''
    print(f'{src}: RSS の代わりに WordPress の JSON から {len(posts)} 件')
    out = []
    for p in posts:
        d = (p.get('date_gmt') or '') + 'Z'
        out.append('<item><title><![CDATA[' + (p.get('title') or {}).get('rendered', '') + ']]></title><link>' + html.escape(p.get('link', '')) +
                   '</link><pubDate>' + d + '</pubDate><description><![CDATA[' + (p.get('content') or {}).get('rendered', '').replace(']]>', '') + ']]></description></item>')
    return ''.join(out)


def read_feeds(max_age_h=MAX_AGE_H):
    """RSS を読む。形の崩れた RSS もあるので、XML として読まず <item> ごとに文字で読む"""
    now = datetime.datetime.now(datetime.timezone.utc)
    out = []
    for src, url in FEEDS:
        text = ''
        for i in range(4):   # 取れない・中身が空のときは少し待って取り直す
            try:
                text = fetch(url).decode('utf-8', 'replace')
                if '<item' in text:
                    break
                print(f'{src}: RSS ではない答え（{len(text)}字）: {text[:150]!r}')
            except Exception as ex:
                print(f'{src}: 読めなかった（{ex}）')
            time.sleep(45)   # BJJEE などはときどき機械よけの画面を返すので、間をあけて取り直す
        n = total = 0
        newest = None
        if '<item' not in text and url.endswith('/feed/'):
            text = wp_json_as_rss(src, url[:-len('feed/')])
        for block in re.findall(r'<item[\s>].*?</item>', text, re.S):
            link = html.unescape(strip_tags(tag(block, 'link')))
            title = strip_tags(tag(block, 'title'))
            d = parse_date(strip_tags(tag(block, 'pubDate')))
            body = strip_tags(tag(block, 'content:encoded') or tag(block, 'description'))
            cats = [strip_tags(re.sub(r'^<!\[CDATA\[|\]\]>$', '', c.strip())) for c in re.findall(r'<category[^>]*>(.*?)</category>', block, re.S)]
            total += 1
            if d and (not newest or d > newest):
                newest = d
            if not link or not title or not d or now - d > datetime.timedelta(hours=max_age_h):
                continue
            out.append({'src': src, 'url': link, 'title': title, 'date': d, 'body': body[:2500], 'cats': cats})
            n += 1
        print(f'{src}: 新しい記事 {n} 件（RSS の記事 {total} 件、いちばん新しいのは {newest}）')
    out.sort(key=lambda a: a['date'], reverse=True)
    return out


# ---------- 選手名の対応表（確かめた日本語表記だけ） ----------
def load_names():
    m = {}
    def add(en, ja):
        en, ja = (en or '').strip(), (ja or '').strip()
        if en and ja and re.search(r'[A-Za-z]', en) and not re.search(r'[A-Za-z]', ja) and len(en) >= 5:
            m.setdefault(en.lower(), set()).add(ja)
    def tsv(path):
        p = os.path.join(HERE, path)
        if not os.path.exists(p):
            return []
        with open(p, encoding='utf-8') as f:
            rows = [l.rstrip('\n').split('\t') for l in f]
        return [dict(zip(rows[0], r)) for r in rows[1:]]
    for r in tsv('data/en_links_manual.tsv'):
        add(r.get('name_en'), r.get('name_ja'))
    for r in tsv('data/bjjheroes/names.tsv'):
        add(r.get('name_en'), r.get('name'))
    for r in tsv('data/enwiki_names.tsv'):
        add(r.get('page'), r.get('name'))
    for r in tsv('data/en_links.tsv'):
        add(r.get('name_en'), r.get('name_ja'))
    # 1つの英字表記に日本語が2通り以上あるもの（同名の別人かもしれない）は使わない
    return {k: next(iter(v)) for k, v in m.items() if len(v) == 1}


def names_in(text, names):
    low = ' ' + re.sub(r'[^a-z\s]', ' ', text.lower()) + ' '
    low = re.sub(r'\s+', ' ', low)
    return {en: ja for en, ja in names.items() if ' ' + en + ' ' in low}


# ---------- AI ----------
def ask_ai(system, user):
    """Google の Gemini（無料の枠で足りる）。鍵は GitHub の Secrets の GEMINI_API_KEY"""
    key = (os.environ.get('GEMINI_API_KEY') or '').strip()
    if not key:
        raise RuntimeError('GEMINI_API_KEY が設定されていない（GitHub の Secrets に入れる）')
    last = None
    for model in MODELS:
        body = {'systemInstruction': {'parts': [{'text': system}]},
                'contents': [{'role': 'user', 'parts': [{'text': user}]}],
                'generationConfig': {'temperature': 0.3, 'responseMimeType': 'application/json'}}
        req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                                     method='POST', data=json.dumps(body).encode(),
                                     headers={'x-goog-api-key': key, 'Content-Type': 'application/json'})
        for i in range(3):
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    out = json.load(r)
                c = ''.join(pt.get('text', '') for pt in out['candidates'][0]['content']['parts'])
                m = re.search(r'\{.*\}', c, re.S)
                print('AI:', model)
                return json.loads(m.group(0) if m else c)
            except Exception as ex:
                last = ex
                detail = ex.read().decode('utf-8', 'replace')[:300] if hasattr(ex, 'read') else ''
                print(f'AI（{model}）に失敗: {ex} {detail}')
                if getattr(ex, 'code', 0) in (400, 403, 404):
                    break
                time.sleep(15 * (i + 1))
    raise RuntimeError(f'AI が使えなかった: {last}')


RULES = """あなたは日本の格闘技記録サイト「日本格闘技戦績録」のX（旧Twitter）担当です。
海外の柔術・グラップリングのニュース記事の一覧を渡すので、日本の柔術ファンに紹介する価値の高い記事を選び、日本語の投稿文を書いてください。

選び方:
- 試合結果、大会・興行の発表、注目の対戦、選手の移籍・引退・ケガ、ルール変更、選手や道場の話題、インタビューなど、柔術・グラップリングの話題なら広く選ぶ
- 選ばないものは、商品・セール・広告、テクニック解説、ポッドキャストの宣伝、食事や筋トレの記事、すでに紹介済みの話題だけ
- 候補に紹介できる記事があるかぎり、頼まれた件数をできるだけ選ぶ（少なめに絞らない）
- 同じ話題の記事が複数あれば1つだけ
- 日本の選手が関わる記事を優先する

投稿文の決まり（必ず守る）:
- 記事を訳さない。記事の文をそのまま日本語にせず、自分の言葉で要点だけを1〜2文（全体で70字以内。X の字数の上限があるので必ず守る）にまとめる。記事からの引用（「」で囲んだ言葉）も入れない
- 記事に書かれていないことは書かない。推測で数字・日付・結果を足さない。「初」「史上」「伝統的に」などの評価や歴史の話も、記事にはっきり書かれているときだけ書く
- 見出しは短く（20字以内）
- 絵文字・ハッシュタグは使わない。です・ます調ではなく「〜した。」「〜する。」の書き方
- 日本人（日本の選手・関係者）の名前：記事ごとに渡す「名前の表」にあるものは、その表の日本語表記をそのまま使う。表に無い日本人の名前は、記事に書かれたローマ字のまま書く（漢字やカタカナを推測で書かない。これは最も大切な決まり）
- 日本人以外の名前：カタカナにし、名と姓の間に必ず「・」を入れる（例：Gordon Ryan→ゴードン・ライアン、Kade Ruotolo→ケイド・ルオトロ）。読み方がわからない名前はローマ字のまま
- 大会名・団体名は通用している書き方（IBJJF、ADCC、CJI、UFC BJJ など）にする

答えは JSON だけで、次の形:
{"posts": [{"id": 記事の番号, "headline": "見出し", "text": "紹介文（見出しと1行目は含めない）"}]}
選ぶ記事が無ければ {"posts": []}。"""


def write_posts(arts, recent_titles, names, n):
    items = []
    for i, a in enumerate(arts):
        nm = names_in(a['title'] + ' ' + a['body'], names)
        items.append({'id': i, 'site': a['src'], 'title': a['title'], 'categories': a['cats'][:6],
                      'body': a['body'][:1800], '名前の表': nm})
    user = (f'いちばん紹介したい順に、最大{n}件選んでください。\n\n'
            '最近すでに紹介した記事の題名（同じ話題は選ばない）:\n' + '\n'.join('- ' + t for t in recent_titles[-40:]) +
            '\n\n記事の一覧（JSON）:\n' + json.dumps(items, ensure_ascii=False))
    res = ask_ai(RULES, user)
    out = []
    for p in (res.get('posts') or [])[:n]:
        try:
            a = arts[int(p['id'])]
        except Exception:
            continue
        head, text = (p.get('headline') or '').strip(), (p.get('text') or '').strip()
        if not head or not text:
            continue
        nm = names_in(a['title'] + ' ' + a['body'], names)
        if not names_ok(head + text, nm):
            print('日本の選手名に表に無い漢字が入っていそうなので、出さない:', head, '／', text.replace('\n', ' '))
            continue
        post = fit_x(head, text, a)
        if not post:
            print('X の字数に収まらないので、出さない:', head)
            continue
        out.append((a, post))
    return out


def fit_x(head, text, a):
    """X の字数の上限（全角140字・半角280、URLは23）に収める。長ければ紹介文を文の区切りで削る"""
    import xpost
    limit = 25000 if os.environ.get('X_LONG_POST', '0') == '1' else 280
    sents = [x for x in re.split(r'(?<=。)', text) if x.strip()]
    while sents:
        post = f'【柔術ニュース】{head}\n\n{"".join(sents)}\n\n出典：{a["src"]}\n{a["url"]}'
        if xpost.weight(post) <= limit:
            return post
        sents.pop()
    return ''


PERSON = re.compile(r'([一-龥々ァ-ヶー]{2,8})(選手(?!権|村|宣誓|層)|氏|さん|監督)')
NOT_NAME = ('日本人', '外国人', '女子', '男子', '若手', '出場', '有力', '人気', '注目', '代表', '同', '両', '各', '全', '一流',
            '黒帯', '茶帯', '紫帯', '青帯', '白帯', '柔術', '格闘技', '新人', '海外', '招待', '優勝', '準優勝', '王者', '世界',
            '米国', '英国', '地元', '現役', '元', '対戦', '相手', '所属', '契約', '階級', '無差別', '少年', 'キッズ')


def names_ok(text, nm):
    """念のための確かめ：「〇〇選手」「〇〇氏」の〇〇に漢字があり、名前の表の表記ではないものがあれば出さない
    （表に無い日本の選手の名前を AI が漢字にしてしまったおそれがあるため）"""
    allowed = set(nm.values())
    for m in PERSON.finditer(text):
        w = m.group(1)
        if any(w.endswith(x) for x in NOT_NAME):
            continue
        if re.search(r'[一-龥々]', w) and not any(ja in w or w in ja for ja in allowed):
            return False
    return True


# ---------- 投稿 ----------
def schedule(text, due):
    import xpost
    q = ('mutation($text: String!, $ch: ChannelId!, $due: DateTime!) { createPost(input: { text: $text, channelId: $ch, '
         'schedulingType: automatic, mode: customScheduled, dueAt: $due }) { __typename ... on MutationError { message } } }')
    r = xpost.buffer_call(q, {'text': text, 'ch': xpost.buffer_x_channel(),
                              'due': due.astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')})['createPost']
    # 予約できなかったとき（字数オーバーなど）も Buffer はエラーにせず別の種類の答えを返すので、ここで確かめる
    print('Buffer の答え:', r)
    if 'error' in str((r or {}).get('__typename', 'error')).lower():
        raise RuntimeError(f'Buffer が予約を受け付けなかった: {r}')
    return r


def due_times(day):
    """その日の投稿時刻のうち、まだ来ていない（5分以上先の）もの。過ぎた時刻の分は出さない"""
    now = datetime.datetime.now(JST)
    out = []
    for h in SLOTS:
        t = datetime.datetime(day.year, day.month, day.day, h, 0, tzinfo=JST)
        if t > now + datetime.timedelta(minutes=5):
            out.append(t)
    return out


def read_posted():
    if not os.path.exists(POSTED):
        return [], set()
    rows = [l.rstrip('\n').split('\t') for l in open(POSTED, encoding='utf-8') if l.strip()]
    return [r[3] for r in rows if len(r) > 3], {r[2] for r in rows if len(r) > 2}


def push(paths, msg):
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        return
    g = lambda *a: subprocess.run(['git', '-C', HERE, *a], capture_output=True, text=True)
    g('config', 'user.name', 'github-actions[bot]')
    g('config', 'user.email', '41898282+github-actions[bot]@users.noreply.github.com')
    g('add', *paths)
    if g('diff', '--cached', '--quiet').returncode == 0:
        return
    g('commit', '-m', msg)
    for i in range(5):
        g('pull', '--rebase', '-X', 'theirs', 'origin', 'main')
        if g('push', 'origin', 'HEAD:main').returncode == 0:
            return
        time.sleep(5 + i * 5)


def main():
    dry = '--dry' in sys.argv or not os.path.exists(PREVIEW)   # ためしの投稿文が一度もできていないうちは投稿しない
    # GitHub の決まった時刻の起動は何時間も遅れることがあるので、前の晩に「次の日」の分をまとめて予約する。
    # 日本時間 8:00 より前に動いたとき、または NEWS_DAY=today のときは、その日の残りの時刻の分を予約する
    nowj = datetime.datetime.now(JST)
    if os.environ.get('NEWS_DAY') == 'today' or nowj.hour < 8:
        day = nowj.date()
    else:
        day = nowj.date() + datetime.timedelta(days=1)
    dkey = day.isoformat()
    if not (os.environ.get('GEMINI_API_KEY') or '').strip():
        print('GEMINI_API_KEY がまだ GitHub の Secrets に無いので、何もしない')
        return
    # その日にもう予約した時刻は外す（1日に何回か動いて、記事が足りなかった時刻の分をあとで埋める）
    used, old = set(), 0
    if os.path.exists(POSTED):
        for l in open(POSTED, encoding='utf-8'):
            r = l.rstrip('\n').split('\t')
            if r[0] == dkey:
                if len(r) > 4:
                    used.add(r[4])
                else:
                    old += 1   # 時刻を書いていなかったころの記録は、早い時刻から使ったものとみなす
    slots = [t for t in due_times(day) if t.strftime('%H:%M') not in used]
    if old:
        first = [datetime.datetime(day.year, day.month, day.day, h, 0, tzinfo=JST) for h in SLOTS][:old]
        slots = [t for t in slots if t not in first]
    if not dry and not slots:
        print(f'{dkey} の投稿時刻はもう過ぎている')
        return
    titles, seen = read_posted()
    arts = [a for a in read_feeds(24 * 7 if dry else MAX_AGE_H) if a['url'] not in seen][:20]   # ためしは1週間分から選ぶ
    if not arts:
        print('新しい記事が無い')
        return
    posts = write_posts(arts, titles, load_names(), len(slots) if not dry else len(SLOTS))
    if dry:
        with open(PREVIEW, 'w', encoding='utf-8') as f:
            f.write(f'# ためしの投稿文（{nowj:%Y-%m-%d %H:%M}、投稿はしていない）\n\n')
            for a, t in posts:
                f.write(t + '\n\n----------\n\n')
        print(open(PREVIEW, encoding='utf-8').read())
        push([PREVIEW], 'ニュースの投稿文のためし（自動）')
        return
    failed = False
    with open(POSTED, 'a', encoding='utf-8') as f:
        for (a, text), due in zip(posts, slots):
            print(text, '\n→', due.strftime('%m/%d %H:%M'))
            try:
                schedule(text, due)
                f.write('\t'.join([dkey, a['src'], a['url'], a['title'].replace('\t', ' '), due.strftime('%H:%M')]) + '\n')
            except Exception as ex:
                print('Buffer への予約に失敗:', ex); failed = True
    if not failed:
        open(DONE, 'w').write(dkey + '\n')
    push([POSTED, DONE], f'柔術ニュースの X 投稿を予約した（{dkey}、自動）')
    if failed:
        sys.exit(1)


if __name__ == '__main__':
    main()
