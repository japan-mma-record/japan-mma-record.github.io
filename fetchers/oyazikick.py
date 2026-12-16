"""オヤジキック・オナゴキック（35歳からのアマチュアキックボクシング大会）の公式サイトの試合結果を自動で取り込む（作業E 16回目）。

読む所：https://www.oyazikick.com/ の WordPress の投稿の一覧（JSON。本文は入っていない）から、住所が「…-result」の試合結果のページ。日付と会場は同じ大会の「…-summary」（大会概要）のページ。
書く所：data/mh_oyazikick/events.tsv・bouts.tsv（mh_* と同じ形）。大会の番号は「kantou-joint-18」のような公式の住所。
  2015〜2021年の大会（第1〜18回・関東第1〜3回）は前の形のページ（/result/）から手で一度だけ取り込んだ（番号は k日付）。2025年10月より前の大会の日付は、公式ブログ（oyazikick.hatenablog.com）で確かめて手で入れた。
ページの形：class="mbm" の枠が1試合。「第1試合」の横に階級、左右に 名前・ジム・印（◯＝勝ち、◎＝KO・TKO 勝ち、×、△、ドロー）。印の横に「1R TKO」「3-0判定勝利」など。
「○」だけの勝ちは、その大会に KO の印があれば「判定」と入れる。R は延長（本戦で引き分けのとき1分）の有無が書かれていないので入れない。
入れないもの：不戦勝・印の無いもの（エキシビション）。名前の後ろの①②（その日の何試合目か）と、名前の前の「」に入ったキャッチコピーは外す。
日付が分からない大会（大会概要のページがまだ無いもの）は入れず「日付が分からない」と出す。

使い方: python3 fetchers/oyazikick.py          まだ読んでいない大会だけ
        python3 fetchers/oyazikick.py フォルダ   保存したページから全部（ファイル名は …_kantou_joint_18_result_.html の形）
"""
import glob
import html
import json
import os
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S

OUT = os.path.join(S.ROOT, 'data', 'mh_oyazikick')
API = 'https://www.oyazikick.com/wp-json/wp/v2/posts?per_page=100&_fields=slug,link,title'
VEN = [('クレオ大阪東', '大阪・クレオ大阪東'), ('クレオ大阪西', '大阪・クレオ大阪西'), ('フェロージム豊中', '大阪・フェロージム豊中'), ('大森ゴールドジム', '東京・ゴールドジムサウス東京アネックス'), ('GENスポーツパレス', '東京・GENスポーツパレス'),
       ('北ガスアリーナ札幌46', '北海道・北ガスアリーナ札幌46'), ('旭川市新旭川地区センター', '北海道・旭川市新旭川地区センター'), ('おでんせプラザ', '岩手・おでんせプラザぐろーぶ'), ('GETOVER', '愛知・KICKBOXING GYM GETOVER'), ('千代田3丁目13', '愛知・KICKBOXING GYM GETOVER')]
EVH = 'sb_id date name venue url'.split()
BTH = 'sb_id match_no label title fighter1 gym1 fighter2 gym2 winner method round time video rule'.split()


def clean(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<!--.*?-->', '', s)))).strip()


def person(s):
    n = re.sub(r'[①-⑳]', '', s)
    n = unicodedata.normalize('NFKC', n.replace('～', '〜')).strip()
    n = re.sub(r'^「[^」]*」\s*(?=\S)', '', n)
    return S.name(re.sub(r'\s+', ' ', n))


def mark(m):
    """印の文字：(勝ち/負け/分け/不戦/空, 決まり手, R)"""
    t = unicodedata.normalize('NFKC', m).replace('〇', '○').replace('◯', '○')
    if '不戦' in t:
        return '不戦', '', ''
    if re.search('ドロー|△|draw', t):
        return '分', '', ''
    if not re.search('[○◎]', t):
        return ('負' if '×' in t else ''), '', ''
    r = re.search(r'(\d)\s*R', t)
    if '反則' in t:
        return '勝', '反則', r[1] if r else ''
    k = re.search(r'T?KO', t)
    if k or '◎' in t:
        return '勝', k[0] if k else 'KO', r[1] if r else ''
    p = re.search(r'(\d)\s*-\s*(\d)', t)
    if p:
        return '勝', '判定%s-%s' % (p[1], p[2]), ''
    return '勝', '判定' if '判定' in t else '', ''


def bouts(page, sid):
    out = []
    for n, x in enumerate(re.split(r'<div[^>]*class="mbm"[^>]*>', page)[1:]):
        x = x.split('<footer')[0]
        h = re.search(r'(?s)class="number"[^>]*>(.*?)</div>', x)
        hd = clean(h[1]) if h else ''
        m = re.match(r'第\s*(\d+)\s*試合\s*(.*)', unicodedata.normalize('NFKC', hd))
        title = re.sub(r'\s+', ' ', m[2] if m else unicodedata.normalize('NFKC', hd)).strip()
        side = []
        for c, p in re.findall(r'(?s)<p\b([^>]*)>(.*?)</p>', x[h.end():] if h else x):
            if 'oyazi-' in c:
                break
            g = (list(re.finditer(r'(?s)<small[^>]*>(.*?)</small>', p)) or [None])[-1]   # 最後の small がジム。名前の前の small はキャッチコピー
            if re.search(r'win|lose|draw', c) or side and re.fullmatch(r'[○◯〇◎×△ー\-]?.{0,14}', clean(p)) and re.match(r'[○◯〇◎×△ー]|ドロー', clean(p)):
                if side and len(side[-1]) == 2:
                    side[-1].append(clean(p))
            else:
                q = p[:g.start()] if g else p
                nm = person(clean(re.sub(r'(?s)<small[^>]*>.*?</small>', '', q)))
                if nm and len(nm) <= 3 and '<small' in q:   # 「ターミネーター・タダヒロ T.T」のように、名前が短いときは前の文字も名前に入れる
                    nm = person(clean(q))
                if nm:
                    side.append([nm, unicodedata.normalize('NFKC', clean(g[1])) if g else ''])
        if len(side) != 2:
            if any(len(s) > 2 for s in side):
                print('  読めない枠', sid, hd, side)
            continue
        a, b = [mark(s[2]) if len(s) > 2 else ('', '', '') for s in side]
        w = 'draw' if a[0] == b[0] == '分' or '分' in (a[0], b[0]) and '勝' not in (a[0], b[0]) else '1' if a[0] == '勝' and b[0] in ('負', '') else '2' if b[0] == '勝' and a[0] in ('負', '') else ''
        if not w:
            if '不戦' not in (a[0], b[0]) and (a[0] or b[0]):
                print('  勝ち負けが決められない', sid, hd, side)
            continue
        me, rd = ('引き分け', '') if w == 'draw' else (a if w == '1' else b)[1:]
        out.append(dict(zip(BTH, [sid, m[1] if m else str(n + 1), '', title, side[0][0], side[0][1], side[1][0], side[1][1], w, me, rd, '', '', 'アマチュア（立ち技）'])))
    # KO・TKO・反則は必ず書かれる（2026年12月に58大会を確かめた）ので、KO の印がある大会の「○」だけの勝ちは判定。KO の印が1つも無い大会は書き忘れかもしれないので空のまま
    if any('KO' in b['method'] for b in out):
        for b in out:
            if b['winner'] in ('1', '2') and not b['method']:
                b['method'] = '判定'
    seen = set()   # 番号の無い試合・同じ番号が2つある大会
    for b in out:
        while b['match_no'] in seen:
            b['match_no'] = str(int(b['match_no']) + 100)
        seen.add(b['match_no'])
    return out


def when(page):
    """大会概要のページから (日付, 会場)"""
    t = unicodedata.normalize('NFKC', clean(re.sub(r'(?s)<(script|style)\b.*?</\1>', '', page)))
    i = t.find('マーシャルワールドpresents')
    t = t[i:i + 500] if i >= 0 else ''
    d = re.search(r'(20\d\d)年\s*(\d+)月\s*(\d+)日', t)
    return ('%s-%02d-%02d' % (d[1], int(d[2]), int(d[3])) if d else ''), next((b for a, b in VEN if a in t), '')


def evname(t):
    t = unicodedata.normalize('NFKC', html.unescape(t))
    t = re.sub(r'\s*(?:試合結果|結果)$', '', re.sub(r'\s+', ' ', t)).strip()
    if 'キック' not in t and 'EX' not in t:
        t = re.sub(r'^(第\d+回)(.+)$', r'\1オヤジ・オナゴキック \2', t)
    return re.sub(r'(?<=キック)\s*(?=(?:関西|関東|東海|東北|北海道)大会)', ' ', t)


def save(E, B):
    os.makedirs(OUT, exist_ok=True)
    order = sorted(E.values(), key=lambda e: (e['date'], e['sb_id']))
    for p, h, rs in (('events.tsv', EVH, order), ('bouts.tsv', BTH, [b for e in order for b in B.get(e['sb_id'], [])])):
        with open(os.path.join(OUT, p), 'w', encoding='utf-8', newline='') as f:
            f.write('\t'.join(h) + '\n' + ''.join('\t'.join(re.sub(r'[\t\r\n]', ' ', str(r.get(k) or '')) for k in h) + '\n' for r in rs))


def main():
    E = {e['sb_id']: e for e in S.read(os.path.join(OUT, 'events.tsv'))}
    B = {}
    for b in S.read(os.path.join(OUT, 'bouts.tsv')):
        B.setdefault(b['sb_id'], []).append(b)
    if len(sys.argv) > 1:
        fs = {re.sub(r'.*oyazikick_com_|_\.html$', '', f).replace('_', '-'): f for d in sys.argv[1:] for f in glob.glob(d + '/*')}
        rd = lambda s: open(fs[s], encoding='utf-8', errors='replace').read() if s in fs else ''
        todo = [(s, 'https://www.oyazikick.com/%s/' % s, clean(re.search(r'(?s)<title>(.*?)</title>', rd(s))[1]).split(' | ')[0]) for s in fs if s.endswith('-result')]
    else:
        J = json.loads(S.get(API))
        links = {p['slug']: p['link'] for p in J}

        def rd(s):
            time.sleep(1)
            return S.get(links[s]) if s in links else ''
        todo = [(p['slug'], p['link'], p['title']['rendered']) for p in J if p['slug'].endswith('-result') and p['slug'][:-7] not in E]
        if not J:
            sys.exit('投稿の一覧が読めない')
    for s, url, t in todo:
        sid = s[:-7]
        rows = bouts(rd(s), sid)
        d, v = when(rd(sid + '-summary'))
        old = E.get(sid, {})
        d, v = d or old.get('date', ''), v or old.get('venue', '')
        print(d or '日付が分からない', sid, evname(t), v, len(rows))
        if rows and (d or len(sys.argv) > 1):
            nm = evname(t).replace('オヤジ・オナゴキック', 'オヤジキック') if '-oyaji-' in sid else evname(t)
            E[sid], B[sid] = dict(sb_id=sid, date=d, name=nm, venue=v, url=url), rows
    save(E, B)


if __name__ == '__main__':
    main()
