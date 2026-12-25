"""BreakingDown（ブレイキングダウン、朝倉未来の1分間の格闘技大会）の全試合結果を、eFight（efight.jp）の「全試合結果」の記事から取り込む（作業E）。

eFight の BreakingDown のタグ（WordPress のタグ番号 809）の記事を WordPress の JSON（/wp-json/wp/v2/posts?tags=809）でまとめて取り、
住所が result- か breakingdown- で始まり、題名に「全」と「試合」がある記事（大会ごとの全試合結果）だけを読む。
data/breakingdown/events.tsv（sb_id, date, name, venue, url）と data/breakingdown/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1,
fighter2, gym2, winner, method, round, time, video）に書く（K-1・RISE と同じ形。build.py が同じ方法で取り込む）。sb_id は大会の日付（YYYYMMDD）。

記事の形（年によって2通り）：
  ▼第27試合　キックルール　バンタム級（61kg以下）トーナメント凖々決勝
  ○冨澤大智
  KO 1R
  ●虎之介
または（2021〜2022年ごろ）
  ▼第20試合　スーパーヘビー級 スペシャルワンマッチ　120kg超
  菊野克紀
  ◯
  KO　1R 59秒
  ●
  野尻和暉
勝者は印（○〇◯◎＝勝ち、●⚫＝負け、△＝引き分け、―＝無効試合）だけで決める（推測しない）。
見出しに「MMAルール」があれば MMA、「キックルール」「立ち技」などがあればキック（build.py の一覧でこのフォルダの決まりはキック。
見出しに MMA があると MMA になる）。見出しにルールが無い試合は、大会ごとの決まり（RULE_DEFAULT。Wikipedia の「BreakingDown」の記事の
ルールの節：第1回〜第3回は「1分間のMMA大会」）による。選手名の後ろの（ ）は経歴・チーム名なので所属にしない。
大会名・会場は Wikipedia の「BreakingDown」の記事の「大会一覧」の表（EVENTS）を使い、無い大会（新しい大会）は記事の『』の中の名前。
第1回〜第3回（Wikipedia では「BREAKING DOWN 第N回大会」）は BreakingDown1〜3 と書く（4 からと同じ形。サイトではアマチュアの団体の
「大会」と付く大会がトーナメントの表示になるため）。BreakingDown は data/site.json の amateur_promotions に入れてある
（Wikipedia の選手の記事でも「アマチュア総合格闘技」の戦績。プロの戦績に数えない）。

使い方: python3 fetchers/breakingdown.py [--jsonl ファイル]   （--jsonl は WordPress の JSON を前に保存したもの。調べもの用）
"""
import csv
import html as H
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'breakingdown')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
API = 'https://efight.jp/wp-json/wp/v2/posts?tags=809&per_page=100&page={}&_fields=id,date,link,title,content'

# Wikipedia（日本語）「BreakingDown」の「大会一覧」（2026-12-14 に読んだもの）：日付 → (大会名, 会場)。会場の「非公開」も表のとおり
EVENTS = {
    '2021-07-04': ('BreakingDown1', 'トライフォース赤坂'),
    '2021-09-26': ('BreakingDown2', '非公開'),
    '2021-11-27': ('BreakingDown3', '非公開'),
    '2022-03-21': ('BreakingDown4', '非公開'),
    '2022-07-17': ('BreakingDown5', '非公開'),
    '2022-08-16': ('BreakingDown5.5', '都内某所'),
    '2022-11-03': ('BreakingDown6', '非公開'),
    '2022-12-04': ('BreakingDown6.5', '非公開'),
    '2023-02-19': ('BreakingDown7', '幕張メッセ'),
    '2023-03-31': ('BreakingDown7.5', '非公開'),
    '2023-05-21': ('BreakingDown8', '東京ドームシティ内プリズムホール'),
    '2023-07-01': ('BreakingDown8.5', '都内某所'),
    '2023-08-26': ('BreakingDown9', 'アリーナ立川立飛'),
    '2023-10-08': ('BreakingDown9.5', '都内某所'),
    '2023-11-23': ('BreakingDown10', 'さいたまスーパーアリーナ・コミュニティアリーナ'),
    '2024-02-18': ('BreakingDown11', '東京ドームシティ内プリズムホール'),
    '2024-03-30': ('BreakingDown11.5', 'イメージスタジオ109 四谷スタジオ'),   # Wikipedia は「都内某所」。会場はゴング格闘技の大会ページ https://gonkaku.jp/events/ZosVxKkinl
    '2024-06-02': ('BreakingDown12', 'アリーナ立川立飛'),
    '2024-06-28': ('BreakingDown12.5', '都内某所'),
    '2024-09-01': ('BreakingDown13', 'アリーナ立川立飛'),
    '2024-10-05': ('BreakingDown13.5', 'イメージスタジオ109 四谷スタジオ'),   # Wikipedia は「都内某所」。会場はゴング格闘技の大会ページ https://gonkaku.jp/events/wNcPpVYTsM
    '2024-12-08': ('BreakingDown14', 'さいたまスーパーアリーナ・コミュニティアリーナ'),
    '2025-01-25': ('BreakingDown14.5', '都内某所'),
    '2025-03-02': ('BreakingDown15', '東京ドームシティ内プリズムホール'),
    '2025-05-10': ('BreakingDown15.5', 'イメージスタジオ109 四谷スタジオ'),   # Wikipedia は「都内某所」。会場はゴング格闘技の大会ページ https://gonkaku.jp/events/pCTavyrqgS
    '2025-07-13': ('BreakingDown16', 'おおきにアリーナ舞洲'),
    '2025-08-10': ('BreakingDown16.5', '都内某所'),
    '2025-09-27': ('BreakingDown17', 'アリーナ立川立飛'),
    '2025-11-01': ('BreakingDown17.5', '都内某所'),
    '2025-12-14': ('BreakingDown18', 'さいたまスーパーアリーナ・コミュニティアリーナ'),
    '2026-01-24': ('BreakingDown18.5', '都内某所'),
    '2026-03-20': ('BreakingDown19', 'IGアリーナ'),
    '2026-05-09': ('BreakingDown19.5', '都内某所'),
    '2026-06-14': ('BreakingDown20', 'マリンメッセ福岡A館'),
    '2026-09-19': ('BreakingDown21', '真駒内セキスイハイムアイスアリーナ'),
    '2026-10-31': ('BreakingDown LEGEND FIGHT', '都内某所'),
    '2026-12-13': ('BreakingDown22', 'GLION ARENA KOBE'),
}
# 見出しにルールの無い試合の決まり（'MMA' か 'キック'）。第1回〜第3回は「1分間のMMA大会」（eFight の記事の題名・Wikipedia）。
# 第4回からは立ち技（キック）のルールが基本（日本語版 Wikipedia「BreakingDown 出場者一覧」の「ルールの変遷」：「『BreakingDown4』（第4回大会）以降は
# キックボクシング（立ち技）ルールを基本ルールとしている」）。BreakingDown4〜9.5 は記事の見出しにルールが無いので、MMA の試合は同じ記事の
# 大会ごとの結果表で「MMA」と書かれた試合（MMA_BOUTS。breakingdown-result.com/archive/ の「（MMA）」と全部同じ16試合）だけにする。
# 一本・パウンドで決着した試合（BreakingDown4 の腕十字、5 のパウンド、7 の一本）はどれもこの16試合に入っている（作業14 2026-12-26。
# 前は 2023-10-08 までを全部 MMA にしていた）
MMA_UNTIL = '2021-11-27'
MMA_BOUTS = {
    ('2022-03-21', '池田大樹', '川島悠汰'), ('2022-03-21', '丸田喬仁', '安井飛馬'), ('2022-03-21', '啓之輔', '井土徹也'),
    ('2022-07-17', 'I', '岡迫大誠'), ('2022-08-16', '岡迫大誠', 'としぞう'),
    ('2022-11-03', '佐々木大', 'てる'), ('2022-11-03', 'ヒロヤ', '冨澤大智'),
    ('2023-02-19', '舞杞維沙耶', 'エドポロキング'), ('2023-02-19', '樋口武大', '近藤優太'), ('2023-02-19', 'ポーランドの刺客', '安井飛馬'),
    ('2023-02-19', '佐々木大', '川島悠汰'), ('2023-05-21', '安井飛馬', 'グレートサタ'), ('2023-05-21', 'ヒロヤ', 'ドンマイ川端'),
    ('2023-05-21', '樋口武大', 'イ・サンイル'), ('2023-08-26', '樋口武大', '森'), ('2023-08-26', '舞杞維沙耶', 'リオ・リチャードソン'),
}
MMA_KEYS = {(d, frozenset((a, b))) for d, a, b in MMA_BOUTS}
# 記事の印の付け間違いを手で直すもの（日付, 左の選手, 右の選手）→ 勝者（'1'・'2'）と理由
FIXES = {
    ('2024-12-08', '安保璃紅', '杉村昴汰'): ('2', '全試合結果の記事は「〇安保璃紅 延長判定0-5 ●杉村昴汰」だが、同じ記事の見出し「璃紅が敗北」、速報の記事'
                                          '（https://efight.jp/result_s-20241208_1562731 「●安保璃紅 延長判定0-5 〇杉村昴汰」）、のちの記事「杉村はBD14で安保璃紅に判定勝利」'
                                          '（https://efight.jp/result_s-20251101_1659048）、Wikipedia の安保璃紅の記事の戦績表で杉村の勝ち'),
}
# 記事の見出しに階級・ルールが無い試合の見出しを手で入れるもの（日付, 左の選手, 右の選手）→ 見出し
_LF = '75kg以下 / LEGEND FIGHTトーナメント {}/キックルール 75kg以下'   # 40歳以上・75kg以下のトーナメント（Wikipedia・breakingdown-result.com/archive/）
TITLES = {
    ('2026-09-19', '村田将一', '尾田優也'): 'ウェルター級 72kg以下 / ウェルター級ワンマッチ/ボクシングルール 72kg以下',   # sakkki の代役。Wikipedia「ボクシングルールで勝利」、breakingdown-result.com/archive/「72kg以下（ボクシング）」
    ('2026-10-31', 'cazya', '谷本涼介'): _LF.format('準々決勝'), ('2026-10-31', '石井修羅', 'OGJ'): _LF.format('準々決勝'),
    ('2026-10-31', '貴aka悪魔王子', 'かずきんぐ'): _LF.format('リザーブファイト'), ('2026-10-31', '啓之輔', '山本真司'): _LF.format('準々決勝'),
    ('2026-10-31', 'ヒロ三河', '拓己'): _LF.format('準々決勝'), ('2026-10-31', '啓之輔', 'OGJ'): _LF.format('準決勝'), ('2026-10-31', 'ヒロ三河', 'cazya'): _LF.format('準決勝'),
}
RULE_DEFAULT = {}
WIN = '○〇◯◎'
LOSE = '●⚫×✕'
NC = '―－—ー–-'
MK = {**{c: 'w' for c in WIN}, **{c: 'l' for c in LOSE}, '△': 'd', **{c: 'n' for c in NC}}
METH = r'^(再々延長|再延長|延長|本戦)?\s*(判定|T?KO|反則|失格|ドクター|ドロー|引き?分|無効|ノーコンテスト|一本|レフェリー|タオル|棄権|不戦|\d\s*[-−–]\s*\d|勝利)'


def get(url):
    err = ''
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            return urllib.request.urlopen(req, timeout=90).read().decode('utf-8', 'replace')
        except Exception as e:
            err = str(e)
            time.sleep(10)
    print('読めなかった', url, err)
    return ''


def text(h):
    h = re.sub(r'<script.*?</script>|<style.*?</style>', '', h, flags=re.S)
    h = re.sub(r'<br\s*/?>|</p>|</div>|</h\d>|</li>|</td>|</tr>', '\n', h)
    return H.unescape(re.sub(r'<[^>]+>', '', h))


def posts(jsonl=''):
    if jsonl:
        return [json.loads(x) for x in open(jsonl, encoding='utf-8')]
    out = []
    for n in range(1, 80):
        s = get(API.format(n))
        if not s.strip().lstrip('\ufeff').startswith('['):
            print('JSON でない', n, s[:200].replace('\n', ' '))
            break
        s = s.strip().lstrip('\ufeff')
        js = json.loads(s)
        if not js:
            break
        for p in js:
            out.append({'date': p['date'], 'link': p['link'], 'title': H.unescape(p['title']['rendered']), 'text': text(p['content']['rendered'])})
        time.sleep(1)
    return out


def clean(x):
    x = unicodedata.normalize('NFKC', x.replace('　', ' ')).replace('\xa0', ' ')
    x = re.sub('[︀-️​-‍⁠﻿]', '', x)   # 異体字セレクタ（「︎大輝」の見えない字）・幅の無い空白
    return re.sub(r'\s+', ' ', x).strip()


def name_of(x):
    """選手名（後ろの（ ）は経歴やチーム名なので外す）"""
    x = re.sub(r'\s*[(（].*$', '', x).strip()
    x = re.sub(r'(?<=[一-龥ぁ-んァ-ヶ々ー])\s+(?=[一-龥ぁ-んァ-ヶ々])', '', x)
    return x


def method_of(m, winner):
    """'KO 1R 59秒' → (決まり手, R, 時間)"""
    m = clean(m)
    note = ''
    k = m.find('※')
    if k >= 0:
        note, m = m[k + 1:].strip(), m[:k].strip()
    ext = re.match(r'^(再々延長|再延長|延長)', m)
    ext = ext[1] if ext else ''
    rd = tm = ''
    r = re.search(r'(\d+)\s*R', m)
    if r:
        rd = r[1]
    t = re.search(r'(\d+)\s*分\s*(\d+)\s*秒', m) or re.search(r'(\d+):(\d{2})', m)
    if t:
        tm = f'{int(t[1])}:{int(t[2]):02d}'
    else:
        t = re.search(r'(\d+)\s*秒', m)
        if t and int(t[1]) < 600:
            tm = f'{int(t[1]) // 60}:{int(t[1]) % 60:02d}'
    if re.match(r'^(?:再々延長|再延長|延長|本戦)?\s*\d\s*[-−–]\s*\d', m):
        m = re.sub(r'^((?:再々延長|再延長|延長|本戦)?\s*)', r'\1判定', m)
    base = re.match(r'^(?:再々延長|再延長|延長|本戦)?\s*(判定|TKO|KO|反則|失格|ドクターストップ|ドクター|ドロー|引き?分け?|無効試合|無効|ノーコンテスト|一本|レフェリーストップ|タオル投入|タオル|棄権|不戦)', m)
    kind = base[1] if base else ''
    if kind in ('無効', 'ノーコンテスト'):
        kind = '無効試合'
    if kind in ('ドロー', '引分', '引き分', '引分け'):
        kind = '引き分け'
    if kind == '判定':
        s = re.search(r'(\d)\s*[-−–―ー]\s*(\d)', m)
        sc = ''
        if s:
            a, b = sorted((int(s[1]), int(s[2])), reverse=True)   # 記事によって勝者の票が先のものと左の選手の票が先のものがあるので、多い方を先に
            sc = f'{a}-{b}'
        kind = ext + '判定' + sc
        rd = tm = ''
    elif kind:
        rest = m[base.end():] if base else m
        exr = bool(ext) or bool(re.search(r'延長\s*R', rest))
        rest = re.sub(r'\d+\s*R|\d+\s*分\s*\d+\s*秒|\d+:\d{2}|\d+\s*秒|再々延長\s*R?|再延長\s*R?|延長\s*R?|[()（）]', ' ', rest)
        rest = clean(rest).strip(' ・')
        det = '・'.join(x for x in (rest, note) if x)
        det = det.replace('ドククター', 'ドクター')
        det = re.sub(r'\s*[(/／・]?\s*トーナメント(?:準決勝)?は1ダウン(?:制|でKO)\)*', '', det).strip(' ・／/')   # 大会の決まりの注で、決まり手ではない
        det = re.sub(r'^勝ち(?:・|$)', '', det) if kind in ('反則', '失格') else det
        if exr:
            en = re.search(r'延長\s*(\d*)\s*R', m)
            det = '・'.join(x for x in (det, f'{ext or "延長"}{en[1] if en else ""}R') if x)
        if det:
            kind = f'{kind}（{det}）'
        if exr:
            rd = ''   # 延長の何ラウンド目かは本戦と数え方が違うので R の欄には入れない
    else:
        kind = ''   # 「延長勝利」など、決まり手の書いていないもの
        rd = tm = ''
    return kind, rd, tm


def blocks(lines):
    out, cur = [], None
    for x in lines:
        if x.startswith('▼'):
            cur = [x.lstrip('▼').strip()]
            out.append(cur)
        elif cur is not None:
            cur.append(x)
    return out


def parse_block(b):
    head = b[0]
    toks = []
    for x in b[1:]:
        x = re.sub(r'^[/>\s]+', '', x)
        if not x:
            continue
        if not toks and re.search(r'級|ルール', x) and re.search(r'ワンマッチ|トーナメント|ルール', x):
            head = f'{head} {x.lstrip("・/ ")}'   # 「▼第14試合（対抗戦）」の次の行の「・キックルール　バンタム級ワンマッチ」は見出しの続き
            continue
        if x.startswith('【') or x.startswith('▶') or x.startswith('※') or len(x) > 45 or '続きを読む' in x:
            if toks and any(t[0] == 'X' for t in toks) and sum(t[0] == 'N' for t in toks) >= 2:
                break
            continue
        if x.startswith('『') or re.match(r'^\d{4}年', x):
            break
        m = re.match(r'^([' + WIN + LOSE + '△' + re.escape(NC) + r'])\s*(\S.*)?$', x)
        if m:
            toks.append(('M', MK[m[1]]))
            if (m[2] or '').strip():
                toks.append(('N', m[2].strip()))
            continue
        m2 = re.match(r'^(.+?)\s*([' + WIN + LOSE + '△])$', x)   # 「山口裕人●」の形
        if m2 and len(m2[1]) <= 30 and not re.match(METH, x):
            toks.append(('N', m2[1].strip()))
            toks.append(('M', MK[m2[2]]))
            continue
        if re.match(METH, x) or re.match(r'^\d+\s*R', x):
            if not any(t[0] == 'X' for t in toks):
                toks.append(('X', x))
            continue
        if x.startswith(('(', '（')):
            continue   # 経歴・チーム名
        if any(t[0] == 'X' for t in toks) and sum(t[0] == 'N' for t in toks) >= 2:
            break
        toks.append(('N', x))
    names = [t[1] for t in toks if t[0] == 'N']
    marks = [t[1] for t in toks if t[0] == 'M']
    meth = [t[1] for t in toks if t[0] == 'X']
    if len(names) != 2 or len(marks) != 2 or not meth:
        return None
    k1, k2 = marks
    winner = '1' if (k1, k2) == ('w', 'l') else '2' if (k1, k2) == ('l', 'w') else 'draw' if (k1, k2) == ('d', 'd') else 'nc' if (k1, k2) == ('n', 'n') else ''
    if re.search(r'無効|ノーコンテスト', meth[0]):
        winner = 'nc'
    if not winner:
        return None
    method, rd, tm = method_of(meth[0], winner)
    if winner == 'draw' and (not method or method.startswith('判定')):
        method = '引き分け'
    n1, n2 = name_of(names[0]), name_of(names[1])
    if n2 and n1.endswith(n2) and len(n1) > len(n2):   # 「ダンチメン・あつきMASAMUNE」（記事の書き間違いで相手の名前が付いたもの。BreakingDown8.5）
        n1 = n1[:-len(n2)]
    return head, n1, n2, winner, method, rd, tm


def parse(txt, date_hint=''):
    lines = [clean(x) for x in txt.split('\n') if clean(x)]
    ev = {'date': '', 'name': '', 'venue': ''}
    for i, x in enumerate(lines[:30]):
        m = re.match(r'^(\d{4})年(\d{1,2})月(\d{1,2})日\s*(?:\(([^)]*)\))?\s*(.*)$', x)
        if m and len(x) < 60:
            ev['date'] = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
            ev['venue'] = re.sub(r'^\S{2,3}・', '', m[5].strip())   # 「兵庫・GLION ARENA KOBE」の県名を外す
            break
    for x in lines[:30]:
        m = re.search(r'『([^』]+)』', x)
        if m and re.search(r'(?i)breaking', m[1]):
            ev['name'] = m[1]
            break
    out = []
    bl = blocks(lines)
    for b in bl:
        r = parse_block(b)
        if not r:
            continue
        head, f1, f2, winner, method, rd, tm = r
        if re.search(r'エキシ|勝敗な|中止|2on2|2対2|タッグ|\d\s*(vs|対)\s*\d', head) or re.search(r'[&＆、]', f1 + f2):
            continue   # 2人対2人の試合・2対3の変則マッチ（BreakingDown13 の「瓜田純士、貴 aka悪魔王子」対「源太郎七瀬 嘛雪璃、さわむー、Yoshihito」）は入れない
        mno = re.search(r'第\s*(\d+)\s*試合', head)
        lab = re.match(r'^(メインイベント|セミファイナル|オープニングファイト)', head)
        h = re.sub(r'^(本戦)?[(【]?第\s*\d+\s*試合[)】]?\s*[:：]?\s*', '', head)
        h = re.sub(r'^(メインイベント|セミファイナル)\s*[(（]第\s*\d+\s*試合[)）]\s*', '', h).strip()
        out.append({'match_no': mno[1] if mno else '', 'label': lab[1] if lab else (f'第{mno[1]}試合' if mno else ''), 'head': h,
                    'fighter1': f1, 'fighter2': f2, 'winner': winner, 'method': method, 'round': rd, 'time': tm})
    return ev, out


def explicit_rule(head):
    """見出しに書いてあるルール（書いていなければ ''）"""
    if re.search(r'MMA|総合', head):
        return 'MMA'
    if re.search(r'キック|立ち技|ボクシング|ベアナックル', head):
        return 'キック'
    return ''


def rule_of(head, date):
    if re.search(r'MMA|総合', head):
        return 'MMA'
    if re.search(r'キック|立ち技|ボクシング|ベアナックル', head):
        return 'キック'
    return RULE_DEFAULT.get(date) or ('MMA' if date <= MMA_UNTIL else 'キック')


T_WIN = r'勝利|撃破|制す|制する|制し|下す|下し|完勝|快勝|圧勝|勝ち|沈める|沈め|粉砕|退け|返り討ち|葬|リベンジ|雪辱|倒す|KO勝'
T_LOSE = r'敗北|敗れ|負け|沈む|屈する|屈し|散る|黒星|陥落|惜敗|完敗|担架'


def title_winner(title, f1, f2):
    """記事の題名（「【BD】HIROTO、…ユージシャンを撃破！」）から勝者を読む。題名の最初に出る選手が主語で、勝ちの言葉だけ・負けの言葉だけがあるときだけ。分からなければ ''"""
    t = re.sub(r'^【[^】]*】', '', title)
    tt = norm_name(t)
    i1, i2 = tt.find(norm_name(f1)), tt.find(norm_name(f2))
    if i1 < 0 and i2 < 0:
        return ''
    subj = '1' if (i1 >= 0 and (i2 < 0 or i1 < i2)) else '2'
    w, l = bool(re.search(T_WIN, t)), bool(re.search(T_LOSE, t))
    if w and not l:
        return subj
    if l and not w:
        return {'1': '2', '2': '1'}[subj]
    return ''


def norm_name(n):
    return re.sub(r'[\s・･.．=＝“”"]', '', n).lower().replace('冨', '富').replace('齋', '斎')


# 速報の記事の本文で、その試合が延長になったと分かる書き方（文の始めの「延長では、」「延長戦は」「延長R、」など）。過去の試合の話（「延長判定負け」）は文の始めに来ないので入らない
EXT_BODY = re.compile(r'(?:^|[。／\n!！」])\s*延長(?:戦|R|ラウンド)?(?:では|は|も|、|,)')
_KO = re.compile(r'^(KO|TKO)(?:（(.*)）)?$')


def better_method(old, new, body=''):
    """全試合結果の決まり手 old に、同じ試合の速報の記事の決まり手 new と本文から分かること（延長・KO の技・採点）を足したもの。勝者が同じときだけ使う。
    全試合結果の記事は「延長判定5-0」を「5-0」とだけ書くことがよくあり、KO の技も書かない（作業E 9回目）"""
    ext = bool(EXT_BODY.search(body))
    po, pn = (re.match(r'^(再々延長|再延長|延長)?判定(\d-\d)?$', x) for x in (old, new))
    if po:
        e = po[1] or ''
        if pn and len(pn[1] or '') > len(e):
            e = pn[1]
        sc = po[2] or ''
        if pn and pn[2] and pn[2] != sc:
            # 採点が違うときは、速報の本文にも同じ採点が書いてあるか、「5者」がそろって支持と書いてあるときだけ速報に合わせる
            a, b = pn[2].split('-')
            rest = re.sub(rf'(?:{a}\s*[-－―]\s*{b}|{b}\s*[-－―]\s*{a})', '', body, count=1)   # 見出しの採点（最初の1つ）は数えない
            if not sc or re.search(rf'判定\s*は?\s*(?:{a}\s*[-－―]\s*{b}|{b}\s*[-－―]\s*{a})', rest) or (pn[2] == '5-0' and re.search(r'(?:5者|5名)(?:と|全員|そろ)', rest)):
                sc = pn[2]
        return (e or ('延長' if ext else '')) + '判定' + sc
    if old == '延長勝利' or not old:
        return old
    ko, kn = _KO.match(old), _KO.match(new)
    if ko:
        kind, parts = ko[1], [x for x in (ko[2] or '').split('・') if x]
        er = [x for x in parts if re.fullmatch(r'(?:再々|再)?延長\d*R', x)]
        det = [x for x in parts if x not in er]
        if kn:
            np = [x for x in (kn[2] or '').split('・') if x]
            ner = [x for x in np if re.fullmatch(r'(?:再々|再)?延長\d*R', x)]
            nd = [x for x in np if x not in ner]
            er = er or ner
            if nd and not det:
                kind, det = kn[1], nd
        if ext and not er:
            er = ['延長R']
        det += er
        return f'{kind}（{"・".join(det)}）' if det else kind
    for k in ('一本', '反則'):
        if old == k and new.startswith(k + '（'):
            return new
    return old


def key(a, b):
    return frozenset((norm_name(a), norm_name(b)))


def title_of(head, date):
    """見出し → 「階級 / 見出し（ / MMAルール）」"""
    g = re.search(r'(無差別級|[^\s(（:：】]*級)', head)
    kg = re.search(r'(\d+(?:\.\d+)?)\s*[kK]g\s*(以下|超|未満)?', head)
    weight = ' '.join(v for v in ((g[1] if g else ''), (kg[1] + 'kg' + (kg[2] or '') if kg else '')) if v)
    return (weight + ' / ' if weight else '') + head + (' / MMAルール' if rule_of(head, date) == 'MMA' and not re.search(r'MMA|総合', head) else '')


def add(cur, x, d, unknown, extra=False):
    have = {key(b['fighter1'], b['fighter2']): b for b in cur['bouts']}
    old = have.get(key(x['fighter1'], x['fighter2']))
    if old:
        if extra:
            # 全試合結果の記事の見出しにルールが無く（大会ごとの決まりで入れた試合）、速報の記事の見出しにルールが書いてあるときは、速報の方に合わせる
            # （BreakingDown5.5 の「スペシャルワンマッチ キックボクシングルール」3試合、BreakingDown4 の井原涼 vs 渡部隼、
            #   BreakingDown13.5・15.5 の「MMAルール」「ベアナックルMMA」の4試合。作業E 4回目）
            oh = re.sub(r' / MMAルール$', '', old['title'])
            xr = explicit_rule(x['head'])
            if not re.search(r'級|kg', old['title']) and 'SLAP' not in old['title'] and re.search(r'\d\s*[kK]g', x['head']):
                # 全試合結果の記事の見出しに階級が無く、速報の記事の見出し（「▼第1試合 ウェルター級キック 75kg以下」）にあるもの（BreakingDown13.5 の7試合。作業E 11回目）
                old['title'] = title_of(x['head'], d)
                print('速報の記事の見出しで階級を入れた試合', d, old['fighter1'], 'vs', old['fighter2'], old['title'])
                oh = old['title']
            if xr and not explicit_rule(oh) and xr != rule_of(oh, d):
                old['title'] = (oh + (' / MMAルール' if xr == 'MMA' else ' / キックルール')) if oh else x['head']
                print('速報の記事の見出しでルールを直した試合', d, old['fighter1'], 'vs', old['fighter2'], '→', xr)
        if extra and x['winner']:
            # 全試合結果の記事は印の付け間違いがある（BreakingDown14 の安保璃紅 vs 杉村昴汰は「〇安保璃紅 延長判定0-5 ●杉村昴汰」で、記事の見出しは「璃紅が敗北」）。
            # 1試合ごとの速報の記事（写真と本文つき）の方を正しいとして勝敗・決まり手を合わせる（Wikipedia の選手の記事の戦績表とも合う。作業E）
            w = x['winner']
            if norm_name(x['fighter1']) != norm_name(old['fighter1']):
                w = {'1': '2', '2': '1'}.get(w, w)
            if w != old['winner']:
                # 速報の記事も印を付け間違えることがある（BreakingDown22 の山本隆寛 vs ほっそんは本文・題名とも山本の勝ちだが印は逆）。
                # 速報の記事の題名から読んだ勝者が速報の印と同じときだけ直す
                tw = title_winner(x.get('_title', ''), x['fighter1'], x['fighter2'])
                if tw != x['winner']:
                    print('全試合結果と速報の記事で勝敗が違うが、題名で決められないので直さない', d, old['fighter1'], 'vs', old['fighter2'], x.get('_title', '')[:60])
                    return False
                print('速報の記事で勝敗を直した試合', d, old['fighter1'], 'vs', old['fighter2'], old['winner'], '→', w)
                old['winner'], old['method'] = w, x['method'] or old['method']
                if x['round'] or x['time']:
                    old['round'], old['time'] = x['round'], x['time']
                return 'fix'
            if w in ('1', '2'):
                bm = better_method(old['method'], x['method'], x.get('_text', ''))
                if bm != old['method']:
                    print('速報の記事で決まり手を詳しくした試合', d, old['fighter1'], 'vs', old['fighter2'], old['method'], '→', bm)
                    old['method'] = bm
                if '延長' in bm and '判定' not in bm:
                    old['round'] = ''   # 延長の KO は R の欄に入れない（method_of と同じ）
                    x['round'] = ''
            if w == old['winner'] and not old['round'] and not old['time'] and (x['round'] or x['time']) and x['method'][:2] == old['method'][:2]:
                old['round'], old['time'] = x['round'], x['time']   # 全試合結果の記事に R・時間が無く、速報の記事にあるもの
                if len(x['method']) > len(old['method']) and x['method'].startswith(old['method']):
                    old['method'] = x['method']
                return 'fill'
        return False
    if extra:
        used = {b['match_no'] for b in cur['bouts']}
        if not x['match_no'] or x['match_no'] in used:
            return False   # 番号の分からない速報は、同じ試合の書き方違いかもしれないので足さない
    rule = rule_of(x['head'], d)
    if not re.search(r'MMA|総合|キック|立ち技|ボクシング|ベアナックル', x['head']):
        unknown.append((d, rule, x['head']))
    title = title_of(x['head'], d)
    if (d, frozenset((x['fighter1'], x['fighter2']))) in MMA_KEYS and not re.search(r'MMA|総合', title):
        title += ' / MMAルール'   # BreakingDown4〜9.5 の MMA の試合（MMA_BOUTS）
    cur['bouts'].append({'sb_id': cur['ev']['sb_id'], 'match_no': x['match_no'], 'label': x['label'], 'title': title, 'fighter1': x['fighter1'], 'gym1': '',
                         'fighter2': x['fighter2'], 'gym2': '', 'winner': x['winner'], 'method': x['method'], 'round': x['round'], 'time': x['time'], 'video': ''})
    return True


def run(jsonl=''):
    ps = posts(jsonl)
    print('記事', len(ps))
    arts = [p for p in ps if re.search(r'efight\.jp/(result|breakingdown)-\d{8}_\d+', p['link']) and '全' in p['title'] and '試合' in p['title']]
    byday = {}
    unknown = []
    for p in sorted(arts, key=lambda p: p['date']):
        ev, bs = parse(p['text'])
        d = ev['date'] or p['date'][:10]
        if not bs:
            print('試合が読めなかった記事', p['link'])
            continue
        name, venue = EVENTS.get(d, (ev['name'] or 'BreakingDown', ev['venue']))
        venue = venue or ''
        sid = d.replace('-', '')
        cur = byday.setdefault(sid, {'ev': {'sb_id': sid, 'date': d, 'name': name, 'venue': venue, 'url': p['link']}, 'bouts': []})
        nums = [x['match_no'] for x in bs]
        if not all(nums) or len(set(nums)) < len(nums):
            for i, x in enumerate(bs):
                x['match_no'] = str(len(bs) - i)
        for x in bs:
            add(cur, x, d, unknown)
    # 1試合ごとの速報の記事（result_s-）で、全試合結果の記事に無い試合（印の片方が抜けていた BreakingDown13 の SATORU vs ナサンマーティン など）を足す。
    # 記事の中の日付（無ければ記事の出た日）が全試合結果のある大会の日と同じで、題名に【BD】か BreakingDown・ブレイキングダウンがある記事だけ
    extra = filled = 0
    for p in sorted(ps, key=lambda p: p['date']):
        if not re.search(r'efight\.jp/result_s-\d{8}_\d+', p['link']) or not re.search(r'【BD|(?i:breaking ?down)|ブレイキングダウン|ブレダウ', p['title'] + p['text'][:300]):
            continue
        ev, bs = parse(p['text'])
        d = ev['date'] or p['date'][:10]
        sid = d.replace('-', '')
        if sid not in byday or len(bs) != 1:
            continue
        x = bs[0]
        x['match_no'] = x['match_no'] or ''
        x['_title'] = p['title']
        x['_text'] = '\n'.join(clean(v) for v in p['text'].split('\n'))
        r = add(byday[sid], x, d, unknown, extra=True)
        if r in ('fix', 'fill'):
            filled += r == 'fill'
            continue
        if r:
            extra += 1
            print('速報の記事から足した試合', d, x['fighter1'], 'vs', x['fighter2'], p['link'])
    print('速報の記事から足した試合', extra, '速報の記事で R・時間を入れた試合', filled)
    if unknown:
        print('見出しにルールの書いていない試合（大会ごとの決まりで入る）', len(unknown))
        for u in unknown[:20]:
            print('  ', *u)
    for (d, a, b), (w, why) in FIXES.items():
        for x in byday.get(d.replace('-', ''), {}).get('bouts', []):
            if (x['fighter1'], x['fighter2']) == (a, b) and x['winner'] != w:
                x['winner'] = w
                print('手で直した試合', d, a, 'vs', b, '→', w)
    for (d, a, b), t in TITLES.items():
        for x in byday.get(d.replace('-', ''), {}).get('bouts', []):
            if (x['fighter1'], x['fighter2']) == (a, b):
                x['title'] = t
    evs, bs = [], []
    for sid, v in sorted(byday.items()):
        evs.append(v['ev'])
        bs.extend(sorted(v['bouts'], key=lambda b: int(b['match_no']) if b['match_no'].isdigit() else 0))   # 第1試合から（build.py はこの順に番号を付ける）
    if len(evs) < 20:
        print('!!! 読めた大会が少ないので書き込まない', len(evs))
        return False
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(evs)
    with open(os.path.join(OUT, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(bs)
    print('大会', len(evs), '試合', len(bs))
    return True


if __name__ == '__main__':
    a = sys.argv[1:]
    sys.exit(0 if run(a[1] if a[:1] == ['--jsonl'] else '') else 1)
