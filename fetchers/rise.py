"""RISE 公式（rise-rc.com）の大会結果を全部取り込む（2003年の R.I.S.E. から今の RISE・RISE WEST・RISE ZERO・RISE EVOL・RISE WORLD SERIES など）。

一覧 https://rise-rc.com/result/ と年ごとの一覧 /result/resultyear/<年>/ に出ている全大会の結果ページを読み、
data/rise/events.tsv（sb_id, date, name, venue, url）と
data/rise/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time, video）に書く
（K-1・シュートボクシングと同じ形。build.py が同じ方法で取り込む）。sb_id は公式の記事番号（postid）。

結果ページの形（2003年〜今まで同じ）：
  <h3 class="p-result__article-title">RISE192</h3> <span class="-date">2025年10月19日（日）</span> <span class="-location">東京・後楽園ホール</span>
  <h3 class="g-bar">▼メインイベント[第10試合]</h3> <h4>第7代RISE…王座決定トーナメント一回戦 3分3R延長1R</h4>
  <p class="c-flex__item -vs-data">○常陸飛雄馬（TARGET SHIBUYA／同級3位）<br />×GUMP（TEAM TEPPEN／同級4位）<br /><br />判定3-0［29-27、29-28、29-27］</p>
勝者は名前の前の印（○〇◎＝勝ち、×●＝負け、△＝引き分け）だけで決める（推測しない）。両方の印がそろわない試合は勝者を空にする。
不戦勝・中止の試合（試合が行われていない）は入れない。所属は（ ）の中の「／」の前（国名・肩書き・読み仮名は外す）。
動画（YouTube）は試合ごとの埋め込みがあれば video 列に入れる。

使い方: python3 fetchers/rise.py
"""
import csv
import html as H
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
BASE = 'https://rise-rc.com'
FOLDER = os.path.join(ROOT, 'data', 'rise')
WIN, LOSE, DRAW = '○〇◯◎⚪', '×✕●⚫', '△'   # ⚪︎（RISE170 の公式ページの勝ちの印。97回目）


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(5)
    return ''


def txt(s):
    s = re.sub(r'<br\s*/?>', ' ', s or '')
    s = re.sub(r'<[^>]+>', '', s)
    return re.sub(r'\s+', ' ', H.unescape(s)).strip()


def event_links(page):
    """一覧ページの大会結果ページの URL（年ごとの一覧・一覧そのものは除く）"""
    out = []
    for u in re.findall(r'href="(https?://(?:www\.)?rise-rc\.com/result/[^"#?]+)"', page):
        u = u.replace('://www.', '://').rstrip('/') + '/'
        if '/resultyear/' in u or u == BASE + '/result/' or u in out:
            continue
        out.append(u)
    return out


def year_links(page):
    return sorted(set(u.replace('://www.', '://') for u in re.findall(r'href="(https?://(?:www\.)?rise-rc\.com/result/resultyear/[^"]+)"', page)))


def norm_name(n):
    """選手名をこのサイトの書き方に。所属・肩書き・読み仮名・計量が名前の欄に付いていれば外す。
    名前でないもの（「…vs ○…」のつながった行、「コーチ:」）は空にする（その試合は入れない）"""
    n = unicodedata.normalize('NFKC', n or '').strip()
    n = re.sub(r'^\w*>', '', n)                           # 「strong>JOE」のタグの残り
    if re.search(r'vs|VS|コーチ\s*:', n):
        return ''
    n = re.sub(r'\s*[\[〔][^\]〕]*[\]〕]', '', n)          # 「LOMPETCH[ロンペット]」「佐藤九里虎〔ぐりこ〕」の読み
    n = re.sub(r'\s*[(\[〔].*$', '', n)                   # 「数島大陸(王者/及川道場)」「KING陸斗(ROYAL KINGS)/王者」「若林謙史朗[」
    n = re.sub(r'\s*[\d.]+\s*kg$', '', n)
    n = re.sub(r'\s*※.*$', '', n)
    n = re.sub(r'\[[ぁ-んー\s]+\]', '', n)   # 「山本槻[けやき]」の読み
    # 日本語どうしの間の空白は詰める（「加藤 雄」→「加藤雄」）。カタカナの外国人名の空白は「・」
    n = re.sub(r'(?<=[ァ-ヶー])[ 　]+(?=[ァ-ヶ])', '・', n)
    n = re.sub(r'(?<=[一-龥ぁ-んァ-ヶ々ー])[ 　]+(?=[一-龥ぁ-んァ-ヶ々])', '', n)
    return n.strip()


def gym_of(inside):
    """（ ）の中から所属。「TARGET SHIBUYA／同級3位」「日本/team AKATSUKI／同級5位」「みつよし ざ そうる/練馬チャンデットムエタイジム」"""
    import shootboxing
    s = unicodedata.normalize('NFKC', inside or '').strip()
    s = s.split('／')[0] if '／' in (inside or '') else s
    parts = [x.strip() for x in s.split('/') if x.strip()]
    parts = [x for x in parts if not re.fullmatch(r'[ぁ-んー\s]+', x)]   # 読み仮名
    s = '/'.join(parts)
    g = shootboxing.gym(s) if s else ''
    if re.search(r'級|王者|優勝|位$|メダル|選手権', g):
        return ''
    return g


def split_fighter(line):
    """「○常陸飛雄馬（TARGET SHIBUYA／同級3位）」→ ('w', '常陸飛雄馬', 'TARGET SHIBUYA')"""
    t = txt(line)
    if not t:
        return None
    mark = ''
    if t[0] in WIN:
        mark = 'w'
    elif t[0] in LOSE:
        mark = 'l'
    elif t[0] in DRAW:
        mark = 'd'
    elif t[0] in 'ー－-―':
        mark = '-'
    else:
        return None
    t = re.sub(r'\)\]$', ')', t[1:].lstrip('\ufe0e\ufe0f').strip())   # 「小池空(IDEAL GYM)]」
    t = re.sub(r'\s*[\d.]+\s*(kg|㎏)\s*$', '', t)   # 「白石舜（TEAM TEPPEN／同級14位） 57.4kg」の計量
    m = re.match(r'^(.+?)\s*[（(](.*)[）)]\s*$', t)
    if m:
        name, g = m[1], gym_of(m[2])
    else:
        name, g = t, ''
    name = norm_name(name)
    if not name:
        return None
    return mark, name, g


def ext_part(s):
    """「判定1-0（29-29、30-29、29-29）延長3-0（三者とも10-9）」「本戦1-0 延長0-3」「判定1-0（…）延長 TKO 1分40秒」のように、勝ち負けの付かない本戦の判定の
    後ろに延長の結果が続く文 → 延長の結果だけの文（parse_method に渡せる形）。延長が無ければそのまま（作業B 14回目。前は本戦の「判定1-0」が勝ちの決まり手になっていた）。"""
    s = re.sub(r'^判定\s*延長\s*(?=\d\s*-\s*\d)', '延長判定', s)   # 「判定 延長3-0」（HOOST CUP 2019年）
    m = re.match(r'^(?:本戦)?\s*(?:R\s*)?(?:判定)?\s*(?:本戦)?\s*([01])\s*-\s*([01])(?!\d)(.*)$', s)
    if not m:
        return s
    e = re.search(r'(?:延長|EX|ex|Ex)\s*(?:\d*\s*R|戦)?\s*(?:判定)?\s*[:：]?\s*(\d)\s*-\s*(\d)(?!\d)(.*)$', m[3])
    if e:
        return f'延長判定{e[1]}-{e[2]}{e[3]}'
    e = re.search(r'(?:延長|EX|ex|Ex)\s*(?:\d*\s*R|戦)?\s*判定\s*(?=[(（])(.*)$', m[3])
    if e:
        return '延長判定' + ('3-0' if re.match(r'[(（]三者とも', e[1]) else '') + e[1]
    e = re.search(r'(?:延長|EX|ex|Ex)\s*(?:\d*\s*R|戦)?\s*(T?KO)\s*(?:EX|延長)?\s*(?:\d*\s*R)?\s*(\d+)分\s*(\d+)秒', m[3])
    if e:
        return f'{e[1]} 延長R{e[2]}分{e[3]}秒'
    return s


def parse_method(s, title=''):
    """決まり手の行 → (method, round, time)。「KO［1R 1分35秒］左フック」「判定 3-0（29-28、…）」「2R反則勝ち」「KO（延長R 0分33秒）」"""
    s = unicodedata.normalize('NFKC', s or '').strip()
    s = re.sub(r'^ドロー', '判定', s)                      # 「ドロー0-1」
    s = re.sub(r'[‐‑−–—ー](?=\d)', '-', s)
    s = re.sub(r'(延長|本戦)\s*R?\s*(?=判定)', r'\1', s)   # 「延長R判定」「本戦R 判定」
    s = re.sub(r'判定\s*-\s*(?=\d\s*-\s*\d(?!\d))', '判定', s)   # 「判定-3-0 (30-27/…)」（HOOST CUP 2021-12-12。余計な「-」で採点を数え「判定4-0」になっていた。作業5 2026-12-31・受け箱 643）
    s = ext_part(s)
    s = re.sub(r'^本戦\s*', '', s)
    s = re.sub(r'''(\d+)\s*['’′]\s*(\d{1,2})\s*["”″]''', r'\1分\2秒', s)   # 「4R 2’48” TKO」
    s = re.sub(r'''(\d+\s*R\s*)(\d+)\s*['’′]\s*(\d{2})(?![\d"”″])''', r'\1\2分\3秒', s)   # 「TKO 3R 2’49」（” が無い。NJKF。作業5 2026-12-23）
    s = re.sub(r'(\d+\s*R)\s*[.．]\s*(?=\d+\s*分)', r'\1', s)   # 「TKO 3R.0分54秒」（NJKF）
    s = re.sub(r'^(\d+)\s*R\s*(?=\d\s*-\s*\d\s*[【\[(（])', r'\1R 判定', s)   # 「3R 0-3【27-29、…】」（「判定」の字が無い。RISE 公式 2026-12-20。作業5 2026-12-24）
    # 「延長R KO［2分59秒］」「延長R TKO［3分00秒］ドクターストップ」「延長1R 1分14秒 KO」は「KO 延長R2分59秒」の形にする（前は決まり手が「延長」だけになっていた。作業1 2026-12-21）
    s = re.sub(r'^延長\s*(\d*)\s*R\s*(?:(\d+)\s*分\s*(\d+)\s*秒\s*)?(T?KO|一本)\s*(?:[\[(［（]\s*(\d+)\s*分\s*(\d+)\s*秒\s*[\])］）])?',
               lambda m: f'{m[4]} 延長{m[1]}R' + (f'{m[2] or m[5]}分{m[3] or m[6]}秒' if m[2] or m[5] else ''), s)
    s = re.sub(r'^(\d+)\s*R\s*[(（]\s*(T?KO|一本)\s*((?:\d+\s*分\s*)?\d+\s*秒)\s*[)）]', r'\2 \1R\3', s)   # 「2R(KO 0分25秒)」（RISE 公式。作業5 2026-12-23）
    # 「1R36秒 KO」「3R 0:03 ドクターストップ」のように R・時間が先の書き方は後ろに回す（作業B 15回目）
    s = re.sub(r'^(\d+)\s*R\s*((?:\d+\s*分\s*)?\d+\s*秒|\d+:\d{2})\s*(T?KO|一本|反則|失格|ドクターストップ)', r'\3 \1R\2', s)
    # 「1R終了時 TKO ※レフェリーストップ」「1R 終了時TKO」「4RTKO終了」「TKO 4R終了時」：ラウンドの終わり。時間は見出しのルールの1ラウンドの長さ（下。作業5 2026-12-23）
    endr = re.match(r'^(\d+)\s*R\s*(?:終了時?\s*(T?KO|ドクターストップ)|(T?KO)\s*終了(?!後))', s)
    if endr:
        s = f'{endr[2] or endr[3]} {endr[1]}R' + s[endr.end():]
    else:   # 「TKO 4R終了時」（NJKF）
        endr = re.match(r'^(T?KO|ドクターストップ)\s*(\d+)\s*R\s*終了時?(?!後)', s)
        if endr:
            s = f'{endr[1]} {endr[2]}R' + s[endr.end():]
    lead = re.match(r'^(\d+)\s*R\s*(?=判定|T?KO|反則|失格|ドクター|負傷)', s)   # 「3R 判定2-1」「2R KO」
    lead_rd = ''
    if lead:
        lead_rd, s = lead[1], s[lead.end():]
        # BOUTREVIEW の「4R 判定3-0（…）」「3R 判定1-0（…）」：ルールの「3分3R(延長1R)」より後のラウンドの判定は延長の判定（作業B 14回目）
        tr = re.findall(r'分(?:30秒)?\s*[×xX]?\s*(\d+)\s*R', re.sub(r'(?:延長|EX|ex)[^(（)）]*', '', unicodedata.normalize('NFKC', title or '')))
        if len(set(tr)) == 1 and int(lead_rd) > int(tr[0]) and s.startswith('判定'):
            s = {1: '', 2: '再'}.get(int(lead_rd) - int(tr[0]), '再々') + '延長' + s
    s = re.sub(r'^((?:再々|再)?延長|負傷)?判定\s*', lambda m: (m[1] or '') + '判定', s)
    rd, tm = '', ''
    m = re.search(r'(延長\s*)?(\d*)\s*R\s*(?:(\d+)\s*分\s*(\d+)\s*秒)?', s)
    if m and (m[2] or m[1]):
        if m[1]:   # 延長R：本戦のラウンド数＋延長の何ラウンド目
            base = re.search(r'(\d+)\s*R\s*延長', unicodedata.normalize('NFKC', title or ''))
            rd = str(int(base[1]) + int(m[2] or 1)) if base else ''
        else:
            rd = m[2]
        # 「1R36秒」（1分より前は「0分」を書かない記事が多い）「1R 0:36」「1R2分」も読む（作業B 15回目。約110試合で時間が落ちていた）
        t2 = re.match(r'(?:(\d+)\s*分\s*(?:(\d+)\s*秒)?|(\d+)\s*秒|(\d+):(\d{2}))(?!\s*[\d×xX]*\s*R)', s[m.start() + re.search(r'R\s*(?:[(（](?=\s*\d+\s*[分秒:]))?\s*', s[m.start():]).end():])
        if t2:
            tm = f'{int(t2[1] or t2[4] or 0)}:{int(t2[2] or t2[3] or t2[5] or 0):02d}'
    if lead_rd and not rd:
        rd = lead_rd
        # 「2R KO[2分41秒]」「2R KO [43秒]」「2RTKO 46秒」「1R KO【00分54秒】」（【】は 2026-12-24）：R が先で、時間が決まり手の後（RISE 公式の2023年ごろ・ジャパンキック。作業5 2026-12-23）
        bt = re.match(r'^\s*(?:T?KO|反則|失格|ドクターストップ|負傷)\s*[\[［(（【]?\s*(?:(\d+)\s*分\s*)?(\d+)\s*秒', s)
        if bt and not tm:
            tm = f'{int(bt[1] or 0)}:{int(bt[2]):02d}'
    if endr and rd and not tm:
        ln = {int(a) * 60 + int(b or 0) for a, b in re.findall(r'(\d+)\s*分\s*(?:(\d+)\s*秒)?\s*[×xX]?\s*\d+\s*R', unicodedata.normalize('NFKC', title or ''))}
        if len(ln) == 1:
            x = ln.pop()
            tm = f'{x // 60}:{x % 60:02d}'
    main = re.split(r'[［\[（(]', s)[0].strip()
    detail = ''
    dm = re.search(r'[］\]）)]\s*([^※（(［\[]+?)\s*$', s)
    if dm and not re.search(r'\d', dm[1]):
        detail = dm[1].strip()
    if re.match(r'^((?:再々|再)?延長|負傷)?判定', main):
        sm = re.match(r'^(?:(?:再々|再)?延長|負傷)?判定\s*(\d)\s*-\s*(\d)(?!\d)', s)
        if sm:
            a, b = int(sm[1]), int(sm[2])
        else:   # 「判定(29-28、29-28、30-28)」：採点から数える
            a = b = 0
            for x, y in re.findall(r'(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)', s):
                a += float(x) > float(y)
                b += float(y) > float(x)
        method = re.match(r'^((?:再々|再)?延長|負傷)?判定', main)[0] + (f'{max(a, b)}-{min(a, b)}' if a + b or sm else '')
    elif re.search(r'反則', main):
        method = '反則'
    elif re.search(r'失格', main):
        method = '失格'
    elif re.search(r'無効|ノーコンテスト', main):   # 「ノーコンテスト※偶然のローブローにより…ドクターストップ」は無効試合（98回目）
        method = '無効試合'
    elif re.search(r'ドクターストップ', main):
        method = 'TKO（ドクターストップ）'
    elif re.search(r'引き?分', main):
        method = '引き分け'
    elif main.startswith('TKO') or main.startswith('KO'):
        method = 'TKO' if main.startswith('TKO') else 'KO'
        if detail:
            method += '（' + detail + '）'
    else:
        method = re.sub(r'(?:(?<=.)\s*延長)?\s*\d*R.*$', '', main).strip() or main
    return method, rd, tm


def parse_event(page, url):
    pid = re.search(r'postid-(\d+)', page) or re.search(r'\?p=(\d+)', page)
    t = re.search(r'<h3 class="p-result__article-title">(.*?)</h3>', page, re.S)
    name = unicodedata.normalize('NFKC', txt(t[1])) if t else ''
    dm = re.search(r'class="-date">\s*(\d{4})年(\d{1,2})月(\d{1,2})日?', page)   # RISE60 は「2009年11月22（日）」（日が無い。97回目）
    date = f'{dm[1]}-{int(dm[2]):02d}-{int(dm[3]):02d}' if dm else ''
    # 曜日が日付と合わない結果ページをログに出す（RISE61 は「2011年1月24日（日）」だが本当は2010年。直すのは data/event_fixes.tsv で手で。101回目）
    wm = re.search(r'class="-date">[^<]*?[（(]\s*([月火水木金土日])', page)
    if date and wm:
        try:
            import datetime as _dt
            if '月火水木金土日'[_dt.date.fromisoformat(date).weekday()] != wm[1]:
                print('曜日が合わない結果ページ（data/event_fixes.tsv で日付を確かめる）', url, date, wm[1], flush=True)
        except ValueError:
            pass
    lm = re.search(r'class="-location">(.*?)</span>', page, re.S)
    venue = txt(lm[1]) if lm else ''
    venue = '' if venue == '都道府県・会場名' else venue   # 公式が会場を書き忘れたときの初めの文字（2018年4月15日。120回目）
    sb_id = pid[1] if pid else ''
    ev = {'sb_id': sb_id, 'date': date, 'name': name, 'venue': venue, 'url': url}
    bouts = []
    blocks = page.split('<div class="p-result__article-heading">')[1:]
    seq = 0
    for blk in blocks:
        h3 = re.search(r'<h3[^>]*>(.*?)</h3>', blk, re.S)
        h4 = re.search(r'<h4[^>]*>(.*?)</h4>', blk, re.S)
        label = unicodedata.normalize('NFKC', txt(h3[1])).lstrip('▼').strip() if h3 else ''
        title = unicodedata.normalize('NFKC', txt(h4[1])) if h4 else ''
        vids = re.findall(r'data-id="([\w-]{11})"', blk)
        for p in re.findall(r'<p class="c-flex__item -vs-data">(.*?)</p>', blk, re.S):
            lines = [x for x in re.split(r'<br\s*/?>', p)]
            fs, rest = [], []
            sub = ''
            for ln in lines:
                f = split_fighter(ln) if len(fs) < 2 else None
                if f:
                    fs.append(f)
                elif txt(ln).startswith('▼') and not fs:   # 1つの枠に2試合あるとき、2試合目の見出しが枠の中にある（RISE120）
                    sub = unicodedata.normalize('NFKC', txt(ln)).lstrip('▼').strip()
                elif fs and len(fs) <= 2 and re.fullmatch(r'[（(].*[）)]', txt(ln)) and not fs[-1][2] and not rest:
                    g = gym_of(txt(ln)[1:-1])   # 所属が名前の次の行（「〇那須川天心」「（TARGET/Cygames／…）」）
                    fs[-1] = (fs[-1][0], fs[-1][1], re.split(r'・\d+歳', g)[0])
                elif txt(ln) and txt(ln).lower().rstrip('.') != 'vs':
                    rest.append(txt(ln))
            if len(fs) < 2 and re.search(r'ノーコンテスト|無効試合', unicodedata.normalize('NFKC', txt(p))):
                # 無効試合は名前の前に印が無い（「Melty輝（team AKATSUKI／…）」「YAYA…（…）」「ノーコンテスト（1R）」。RISE189・RISE187。120回目）
                nf = [split_fighter('ー' + txt(ln)) for ln in lines if re.fullmatch(r'[^※（(]{1,25}[（(].*[）)]', txt(ln)) and not re.search(r'ノーコンテスト|無効|KO|判定|延長|\d\s*R', unicodedata.normalize('NFKC', re.split('[（(]', txt(ln))[0]))]
                if len(nf) == 2 and all(nf):
                    fs = nf
                    rest = [x for x in map(txt, lines) if re.search(r'ノーコンテスト|無効試合', x)]
                    rest = [re.sub(r'^※\s*', '', rest[0])]
            if len(fs) < 2:
                continue
            seq += 1
            MP = r'^(延長|負傷|本戦)?\s*R?\s*(判定|T?KO|反則|失格|ドクター|ドロー|引き?分|無効|ノーコンテスト|一本|勝敗なし|不戦|中止|\d+\s*R|\d\s*[-‐−]\s*\d)'
            mline = next((x for x in rest if re.match(MP, unicodedata.normalize('NFKC', x))), '')   # 所属・肩書きの続きの行は決まり手にしない
            if not mline:   # 「※無効試合」「※ノーコンテスト」（志朗 vs 田丸辰 など。120回目）
                mline = next((re.sub(r'^※\s*', '', x) for x in rest if re.match(r'^※\s*(無効試合|ノーコンテスト)', x)), '')
            mline = re.sub(r'^延長\s*(\d\s*[-‐−]\s*\d)', r'延長判定\1', mline)
            ext = next((x for x in rest if re.match(r'^延長\s*R?\s*(判定|T?KO|反則)', x)), '')
            if ext and re.match(r'^本戦', mline):
                mline = ext   # 「本戦判定0-1」と「延長判定0-3」が両方あるときは延長の結果
            xko = next((m for m in (re.match(r'^(T?KO)\s*[\[(（［]\s*(?:EX|延長)\s*R?\s*(\d+)分\s*(\d+)秒', unicodedata.normalize('NFKC', x)) for x in rest) if m), None)
            if xko and re.match(r'^(本戦)?\s*判定', mline):
                mline = f'{xko[1]} 延長R{xko[2]}分{xko[3]}秒'   # 「本戦判定［30-29、29-29、29-30］」「KO［EXR1分50秒］」（2026年11月8日。作業B 14回目）
            if re.search(r'修斗|MMA|総合格闘技', label + ' ' + title + ' ' + sub):
                continue   # MMA の試合（修斗の提供試合など）は修斗・海外の記録サイトの側で入る
            if re.search(r'不戦|中止|延期|勝敗なし|エキシ', mline + title + label) or (not mline and not any(m in 'wd' for m, _, _ in fs)):
                continue
            method, rd, tm = parse_method(mline, title)
            (m1, n1, g1), (m2, n2, g2) = fs
            if '名前' in (n1, n2):
                continue   # 公式のページの作りかけのひな形の行（「名前 vs 名前」。91回目）
            winner = ''
            if m1 == 'w' and m2 == 'l':
                winner = '1'
            elif m1 == 'l' and m2 == 'w':
                winner = '2'
            elif m1 == 'd' and m2 == 'd' or method == '引き分け':
                winner = 'draw'
            elif method == '無効試合':
                winner = 'nc'
            mno = re.search(r'第\s*(\d+)\s*試合', sub or label)
            one = len(re.findall(r'-vs-data', blk)) == 1 or sub
            bouts.append({'sb_id': sb_id, 'match_no': mno[1] if mno and one else str(seq), 'label': re.split(r'\s', sub)[0] if sub else label, 'title': re.sub(r'^\S+\s*', '', sub) if sub else title,
                          'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': winner, 'method': method, 'round': rd, 'time': tm,
                          'video': ('https://youtu.be/' + vids[0]) if len(vids) == 1 else ''})
    # 試合番号が重なったら出てきた順の番号にする
    if len({b['match_no'] for b in bouts}) < len(bouts):
        for i, b in enumerate(bouts, 1):
            b['match_no'] = str(i)
    return ev, bouts


def run():
    import common
    os.makedirs(FOLDER, exist_ok=True)
    top = get(BASE + '/result/')
    links = event_links(top)
    for y in year_links(top):
        for u in event_links(get(y)):
            if u not in links:
                links.append(u)
        time.sleep(1)
    print('RISE 大会の結果ページ', len(links))
    evs, bs, seen = [], [], set()
    for url in links:
        page = get(url)
        if not page:
            print('読み取り失敗', url)
            continue
        e, b = parse_event(page, urllib.parse.unquote(url))
        if not e['date'] or not e['sb_id'] or not b:
            print('読めなかった結果ページ（日付か試合が無い）', url, e['date'], len(b or []))   # RISE170 のような見落としを見つけるため（97回目）
        if not e['date'] or not e['sb_id'] or e['sb_id'] in seen or not b:
            continue
        seen.add(e['sb_id'])
        evs.append(e)
        bs.extend(b)
        time.sleep(0.7)
    bs = [b for b in bs if b['fighter1'] and b['fighter2']]   # 名前の読めなかった試合は入れない
    evs = [e for e in evs if any(b['sb_id'] == e['sb_id'] for b in bs)]
    evs.sort(key=lambda e: (e['date'], int(e['sb_id'])))
    if common.shrank(os.path.join(FOLDER, 'events.tsv'), len(evs)):
        print('!!! 読めた大会が前より大きく少ないので書き込まない', len(evs))
        sys.exit(1)
    with open(os.path.join(FOLDER, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(evs)
    with open(os.path.join(FOLDER, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(bs)
    print('RISE 大会', len(evs), '試合', len(bs), '勝者あり', sum(1 for b in bs if b['winner']))


if __name__ == '__main__':
    run()
