"""パラエストラの公式ブログ（PARAESTRA NETWORK NEWS、blog.livedoor.jp/paraestra_news、EUC-JP、2004年〜）の試合結果の記事から、
6団体（JBJJF・ASJJF・SJJJF・IBJJF・SJJIF・JJFJ）以外の日本の柔術・グラップリングの大会の試合と入賞者を取り込む（作業F 2026-12-15）。

記事の形（2004年から同じ）：
  ［大会名］…　［日時］2016年11月6日（日）　［会場］東京/台東リバーサイドスポーツセンター
  ■白帯初級ルースター級 → 「優勝　名前（所属）」「準優勝　…」「３位　…」（３位の次の順位の無い行は、もう1人の3位）
  【第1試合】区分 → 「○名前（所属）」「決まり手」「×名前（所属）」（中が versus だけの試合は結果が分からないので入れない）
  または1行で「×名前（所属）[　9'48" 腕ひしぎ十字固め　] 名前（所属）○」
読むカテゴリー：試合結果/BJJ・試合結果/組技系・主催大会/結果・団体戦。総合・レスリング・サンボ・柔道・相撲・海外の大会は入れない。
パラエストラの選手だけの記事が多いので、大会の全部の結果ではない。前からサイトにある大会（同じ日に同じ名前の人がいる）は、
まだ載っていない人・試合だけを、その大会の名前で足す。
data/auto/paraestra_news/ の events・bouts・gyms・podium・done に書く（build.py が読む）。
使い方: python3 fetchers/paraestra_news.py [--pages 2] [--dump 本文のファイル（ldblog_dump.py の出力）] [--dry]
       _site/data の events.json・bouts.json・入賞者（data/podium.tsv と data/auto/*/podium.tsv）と突き合わせる。
"""
import csv
import datetime
import glob
import hashlib
import json
import os
import re
import sys
import unicodedata

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
sys.path.insert(0, os.path.dirname(here))
import methods   # noqa: E402

ROOT = os.path.dirname(here)
OUT = os.path.join(ROOT, 'data', 'auto', 'paraestra_news')
BASE = 'http://blog.livedoor.jp/paraestra_news/archives/'
CATS = ['cat_50026490', 'cat_50026496', 'cat_1121151', 'cat_1324847']
SIX = re.compile(r'MARIANAS|ヒクソン|REVERSAL JIU JITSU CUP|NEXUS (GAMES|FESTIVAL)|LITTLE SAMURAI|KONISHI|JBJJF|IBJJF|ASJJF|SJJJF|SJJIF|JJFJ|DUMAU|ドゥマウ|JIU-?JITSU JAPAN FEDERATION|全日本ブラジリアン柔術選手権|全日本(マスター|ジュニア|キッズ|ノーギ|青帯|紫帯|白帯|新人)|カンペオナート|CAMPEONATO|アジア(柔術)?選手権|ムンジアル|パンアメリカン|ヨーロピアン|世界柔術|ワールドマスター|ABU ?DHABI|アブダビ|(関東|関西|東北|北海道|中部|東海|中国|四国|九州|北陸|東日本|西日本|南日本|北日本|沖縄|東京|大阪|国際|新潟|静岡|愛知|千葉|埼玉|横浜|神戸|京都)(国際)?(柔術|ブラジリアン柔術)(選手権|オープン|国際|新人|マスター)|東京国際|大阪国際|RICKSON|JJFJ|コパ・?ド・?ジャパォン|全日本オープン', re.I)
OUTSIDE = re.compile(r'レスリング|サンボ|相撲|角力|柔道|空道|合気|コンバット|パンクラチオン|ボクシング|キック|プロレス')
MMA = re.compile(r'アマ(チュア)?修斗|修斗クラス|フリーファイト|総合|MMA|パンクラス|キックボク|打撃|クラス[BCD]|空道|レスリング|サンボ|ボクシング|SBルール|GLADIATOR \d', re.I)
GR = re.compile(r'グラップ|GRAPP|ノーギ|NO-?GI|サブミッション|SUBMISSION|QUINTET|クインテット|ADCC|UNRIVALED|FINISH|キャッチ|組み?技|Level-?G', re.I)
BJ = re.compile(r'柔術|BJJ|B\.J\.J|JIU|[白青紫茶黒灰黄橙緑]帯|オレンジ帯|ピーウィー|マイティー?マイト|帯混合|道衣|道着|カーニバル|ジャンボリー|JAM'
                r'|(?<!No-)(?<!No )(?<!No)\bGi\b|/\s*(White|Blue|Purple|Brown|Black|Grey|Gray|Yellow|Orange|Green)\b', re.I)   # Smoothcomp の英語の区分「Male Gi（大人男性ギ） / Blue / Adult / -76 kg」（作業8 2026-12-31。前は柔術と分からず入賞を落としていた）
FOREIGN = re.compile(r'韓国|EMIRATES|スウェーデン|SWEDISH|アジア競技大会|米国|アメリカ|ブラジル|中国/|中国・(上海|北京)|タイ/|フィリピン|台湾|香港|シンガポール|豪州|オーストラリア|ソウル|カザフ|UAE|アラブ|ポルトガル|英国|イギリス|フランス|ドイツ|イタリア|ロシア|グアム|サイパン|ハワイ|カリフォルニア|ロングビーチ|ニューヨーク|ラスベガス|アナハイム|アーバイン|リオ|サンパウロ|モンゴル', re.I)
KEN = '北海道|青森|岩手|宮城|秋田|山形|福島|茨城|栃木|群馬|埼玉|千葉|東京|神奈川|新潟|富山|石川|福井|山梨|長野|岐阜|静岡|愛知|三重|滋賀|京都|大阪|兵庫|奈良|和歌山|鳥取|島根|岡山|広島|山口|徳島|香川|愛媛|高知|福岡|佐賀|長崎|熊本|大分|宮崎|鹿児島|沖縄'
TREE = re.compile(r'[┏┓┗┛┃│┌└┐┘━─┫┠┨├┤]')
MARK = {'○': 'o', '◯': 'o', '〇': 'o', '●': 'x', '×': 'x', '✕': 'x', '✖': 'x', '△': 'd', '▲': 'd'}
PLACE = {'優勝': '1', '準優勝': '2', '1位': '1', '2位': '2', '3位': '3', '第3位': '3', '第1位': '1', '第2位': '2', '第三位': '3', '三位': '3'}
SUB = re.compile(r'十字|絡|挟み|絞|締|チョーク|三角|ロック|ヒール|キムラ|アメリカーナ|オモプラッタ|アームバー|固|タップ|カラー|スライサー|ギロチン|ダース|がらみ|搦|スリーパー|袈裟|クルスフィックス|ホールド')


TEAM = re.compile(r'チーム柔術|団体対抗戦')


def nf(s):
    return unicodedata.normalize('NFKC', s).strip()


_DJ = None


def _divk(d):
    global _DJ
    if _DJ is None:
        try:
            from divja import div_ja as _DJ
        except Exception:
            _DJ = lambda x: x
    return re.sub(r'[\s　]', '', _DJ(d or '') or d or '')


def same_spot(have, p):
    """同じ大会・同じ区分の優勝・準優勝に、同じ所属のローマ字の名前の人がもういる（公式の結果の「Tanaka Ryou」と記事の「田中亮」。
    1人しかいない順位なので同じ人。作業8 2026-12-31：JHOOD DEVILOCK MASTER CUP 2024 のマスター4青帯フェザー級）"""
    d, pl, n, g = p
    if pl not in ('1', '2') or not g or not re.search(r'[^\x00-\x7f]', n):
        return False
    return (_divk(d), pl, gkey(g)) in have.get('spot', ())


def gkey(g):
    return re.sub(r'[\s　・･.\-_]', '', nf(g or '')).lower()


def key(n):
    n = nf(n)
    for a, b in (('髙', '高'), ('﨑', '崎'), ('澤', '沢'), ('邊', '辺'), ('邉', '辺'), ('齋', '斎'), ('齊', '斉'), ('廣', '広'), ('櫻', '桜'), ('眞', '真'), ('濱', '浜'), ('嶋', '島'), ('國', '国'), ('龍', '竜'), ('條', '条')):
        n = n.replace(a, b)
    return re.sub(r'[\s・･=.”“"\']', '', n).lower()


def gym(g):
    g = g.strip(' 　')
    for _ in range(2):   # 「ブラジル/神奈川/秋本道場」の国と県
        g = re.sub(r'^(ブラジル|アメリカ|米国|韓国|中国|オーストラリア|イギリス|カナダ|%s)[県都府]?\s*[/／・]\s*' % KEN, '', g)
    g = re.sub(r'\s*[/／・]\s*(%s)$' % KEN, '', g)
    return '' if re.fullmatch(r'(%s)|吉祥寺|松戸|無所属|フリー|所属なし|非公開|[?？・]*' % KEN, g) else g


def person(s):
    """「名前（所属）」→ (名前, 所属)。名前として読めなければ None"""
    s = re.sub(r'^[\s　\x00-\x1f]+|[\s　]+$', '', s)
    s = re.sub(r'\s*[※＊*].*$', '', s)
    if re.search(r'欠場|棄権|不戦', s):
        return None
    m = re.match(r'^([^（(）)]+?)[\s　]*[（(](.+?)[)）]?$', s)
    if not m:
        return None
    n, g = re.sub(r'[＜<].*$', '', m[1]).strip(' 　'), m[2].strip('）) 　')
    n = re.sub(r'(選手|さん|くん|君|ちゃん)$', '', n)
    _rg = re.match(r'^[ぁ-ゟァ-ヶー・･\s　]+[)）]\s*(?:[\d.]+\s*(?:歳|才|cm|kg)?\s*[/／]\s*)*(.+)$', g)
    if _rg:   # 「大和田聖（オオワダ・アキラ）29/160/58/グラバカ赤羽」：よみがな・年齢/身長/体重 のあとが所属（前は「オオワダ・アキラ）…」が所属に入っていた。作業8 2026-12-31）
        g = _rg[1]
    if re.fullmatch(r'[ぁ-ゟ・･\s　ー]+', g) and re.search(r'[一-鿿]', n):   # よみがな
        g = ''
    if not n or len(nf(n)) > 24 or re.search(r'[。、!！?？:：\d%]|参加|欠場|試合|大会|級|判定|ポイント|優勝|不明|棄権|代表|チーム|vs|versus|パラエストラ|パレストラ|パンクラス|一領具足|TEAM|BROTHERS|CARPEDIEM|パラガール', n):
        return None
    if re.search(r'[一-鿿ぁ-ゟ々]', n):
        n = re.sub(r'[\s　]+', '', n)
    elif re.search(r'[ァ-ヶ]', n):
        n = re.sub(r'[\s　]+', '・', nf(n))
    else:
        n = re.sub(r'\s+', ' ', nf(n))
    if len(n) < 2 or n.startswith('敢闘賞'):   # 「敢闘賞」は3位ではない（作業H 2026-12-15）
        return None
    return n, gym(g.split('/先鋒')[0]) if not re.search(r'/(先鋒|次鋒|中堅|副将|大将|.将|.+番手)$', g) else gym(g.rsplit('/', 1)[0])


def method(s):
    """(決まり手, 時間, R)"""
    s = re.sub(r'\s*[=※(].*(最短|賞).*$', '', nf(s).strip('[]() '))
    s = re.sub(r"(\d+)\s*['’′分]\s*(\d{1,2})\s*(?:\"|”|″|''|秒)?", lambda m: f'{int(m[1])}:{int(m[2]):02d}', s)
    s = re.sub(r'\s+', ' ', s)
    rd = tm = ''
    m = re.match(r'^(\d)\s*R\s*', s)
    if m:
        rd, s = m[1], s[m.end():]
    m = re.search(r'(\d{1,2}:\d{2})', s)
    if m:
        tm = m[1]
        s = (s[:m.start()] + ' ' + s[m.end():]).strip(' /・、')
    s = re.sub(r'^一本\s*[(:、・]?\s*(?=\S)', '', s.strip(' /・、')).strip(' )') or '一本'*bool(re.match('一本', s))
    if not s or re.search(r'内容不明|不明|^[◎■【]|戦$', s):
        return '', tm, rd
    if re.search(r'引き?分け|ドロー', s):
        return '引き分け', tm, rd
    if re.search(r'不戦|欠場|棄権', s):
        return '不戦勝', tm, rd
    if re.search(r'反則|失格', s):
        return '反則', tm, rd
    m = re.search(r'(レフ[ェリ]*ー?|審判)?判定\s*(\d-\d)?', s)
    if m and not SUB.search(s):
        a = re.search(r'(?:P|ポイント)?\s*(\d+\s*-\s*\d+)', s[:m.start()])
        return (('ポイント ' + a[1].replace(' ', '') + '・') if a else '') + ('レフェリー判定' if m[1] else '判定') + ((' ' + m[2]) if m[2] else ''), tm, rd
    if SUB.search(s) and len(s) <= 24:
        return f'一本（{s}）', tm, rd
    m = re.match(r'^(?:P|ポイント|PT)?\s*[::]?\s*(\d+)\s*-\s*(\d+)(?:\s*[/・、 ]?\s*(?:A|アドバンテージ|ADV)\s*[::]?\s*(\d+)\s*-\s*(\d+))?', s, re.I)
    if m:
        return f'ポイント {m[1]}-{m[2]}' + (f' アドバンテージ {m[3]}-{m[4]}' if m[3] else ''), tm, rd
    if s in ('一本', 'ポイント', 'アドバンテージ', 'サドンデス'):
        return s, tm, rd
    return '', tm, rd


def meta(lines, posted, title=''):
    """(大会名, 日付, 会場)"""
    name = date = venue = ''
    for i, l in enumerate(lines):
        m = re.match(r'^[［\[]\s*(大会名|大会|イベント名)\s*[］\]]\s*(.*)$', l)
        if m and not name:
            name = nf(m[2])
        m = re.match(r'^[［\[]\s*(開催日時|日時|開催日|日程)\s*[］\]]\s*(.*)$', l)
        if m and not date:
            s = nf(m[2])
            d = re.search(r'(?:(20\d\d)\s*年)?\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日', s) or re.search(r'(?:(20\d\d)/)?(\d{1,2})/(\d{1,2})', s)
            if d and not re.search(r'日[^0-9]{0,8}[・~〜、,-]\s*(\d+月)?\d+日', s):
                w = re.search(r'日\s*\(([月火水木金土日])', s)
                py = int(posted[:4])
                # 書かれた年で曜日が合えばそのまま。合わなければ（年の書き間違い）、記事の日付から4か月以内で曜日の合う年
                for y in ([int(d[1])] if d[1] else []) + [py, py - 1]:
                    try:
                        x = datetime.date(y, int(d[2]), int(d[3]))
                    except ValueError:
                        continue
                    gap = (datetime.date.fromisoformat(posted) - x).days
                    if w and '月火水木金土日'[x.weekday()] != w[1]:
                        continue
                    if (d[1] and y == int(d[1]) and (w or gap <= 120)) or 0 <= gap <= 120:
                        date = x.isoformat()
                        break
        m = re.match(r'^[［\[]\s*(会場|場所)\s*[］\]]\s*(.*)$', l)
        if m and not venue:
            venue = nf(m[2])
    tm = re.search(r'(?<!\d)(\d{1,2})/(\d{1,2})(?!\d)', nf(title))
    if not date and tm:   # 日時の行が無い・曜日が合わない記事は、記事の年と題名の月日で決める
        for y in (int(posted[:4]), int(posted[:4]) - 1):
            try:
                x = datetime.date(y, int(tm[1]), int(tm[2]))
            except ValueError:
                continue
            if 0 <= (datetime.date.fromisoformat(posted) - x).days <= 120:
                date = x.isoformat()
                break
    return name, date, venue


def parse(lines, name):
    """(試合 [(番号, 区分, 名前1, 所属1, 名前2, 所属2, 勝者, 決まり手, 時間, R, ルール)], 入賞 [(区分, 順位, 名前, 所属)])"""
    bouts, pod = [], []
    trees = {}   # 区分 → 罫線の行
    sec = div = ''
    no, place = None, ''
    ev_rule = 'グラップリング' if GR.search(name) and not BJ.search(name) else '柔術' if BJ.search(name) and not GR.search(name) else ''
    if MMA.search(name):
        ev_rule = ''

    def rule(d):
        t = sec + ' ' + d
        if MMA.search(d) or (MMA.search(sec) and not (GR.search(d) or BJ.search(d))):
            return ''
        return 'グラップリング' if GR.search(t) else '柔術' if BJ.search(t) else ev_rule

    def add(a, b, ma, mb, me):
        w = {'ox': '1', 'xo': '2', 'dd': 'draw'}.get(ma + mb)
        r = rule(div)
        if not (w and a and b and r):
            return
        if '団体戦' in sec or '監督' in (a[1] or '') + (b[1] or ''):   # チームどうしの試合（PEACE CUP の「キッズ団体戦」。作業8 2026-12-31）
            return
        mt, tm, rd = method(me)
        if re.search(r'T?KO|パンチ|キック|ダウン', mt):   # 総合の試合
            return
        if w == 'draw' and not mt:
            mt = '引き分け'
        bouts.append([no, div, a[0], a[1], b[0], b[1], w, mt, tm, rd, r])
    i = 0
    while i < len(lines):
        l = re.sub(r'^[\s　\x00-\x1f]+', '', lines[i])
        if not l:
            i += 1; continue
        if TREE.search(l):
            place = ''
            if rule(div):
                trees.setdefault((div, rule(div)), []).append(l)
            i += 1; continue
        # 頭に「オープニングマッチ」「メイン」「第2マット」「柔術」などが付いた【第1試合】も読む（「柔術」「グラップリング」「キッズ」は区分に残す。作業8 2026-12-31）
        m = re.match(r'^([^。、【\[［]{0,20}?)\s*[【\[［]\s*第?\s*([0-9０-９]+)\s*試合[^】\]］]*[】\]］]\s*(.*)$', l) or re.match(r'^()第\s*([0-9０-９]+)\s*試合\s*(.*)$', l)
        if m:
            pre = nf(m[1]) if (GR.search(m[1]) or BJ.search(m[1]) or 'キッズ' in m[1]) else ''
            no, div, place = int(nf(m[2])), (pre + ' ' + nf(m[3]).strip('/ ')).strip(), ''
            i += 1; continue
        # 1行の試合
        m = re.match(r'^([○◯〇●×✕✖△▲])\s*(.+?[)）])\s*[\[［](.*?)[\]］]\s*(.+?[)）])\s*([○◯〇●×✕✖△▲])$', l)
        if m:
            add(person(m[2]), person(m[4]), MARK[m[1]], MARK[m[5]], m[3])
            i += 1; continue
        if l[0] in MARK and i + 1 < len(lines):
            a = person(l[1:])
            nx = [re.sub(r'^[\s　\x00-\x1f]+', '', x) for x in lines[i + 1:i + 3]]
            if nx and nx[0][:1] in MARK and nx[0]:
                add(a, person(nx[0][1:]), MARK[l[0]], MARK[nx[0][0]], '')
                i += 2; continue
            if len(nx) == 2 and nx[1][:1] in MARK and nx[1]:
                add(a, person(nx[1][1:]), MARK[l[0]], MARK[nx[1][0]], '' if re.match(r'(?i)versus|vs', nx[0]) else nx[0])
                i += 3; continue
        m = re.match(r'^(優勝|準優勝|第?[1-3１-３三]位)[\s　:：]*(.*)$', l)
        if m:
            place = PLACE.get(nf(m[1]), '')
            p = person(m[2]) if m[2] else None
            if m[2] and not p:   # チームの順位（下の行はチームの選手）
                place = ''
            if p and place and div and rule(div):
                pod.append((div, place, p[0], p[1]))
            i += 1; continue
        if l[0] in '■◎◆●□★◼▪◾' :   # 「◼️」（絵文字の四角。BRAVE-58 の記事。前は区分が変わらず前の試合の区分に入賞を入れていた。作業8 2026-12-31）
            div, place, no = nf(re.sub(r'^[■◎◆●□★◼▪◾]\ufe0f?\s*', '', l)), '', None
            div = re.sub(r'\s*/?\s*\d+名(参加)?.*$', '', div)
            i += 1; continue
        m = re.match(r'^[［\[<＜]\s*(.+?)\s*[］\]>＞]$', l)
        if m:
            sec, place = nf(m[1]), ''
            i += 1; continue
        p = person(l) if place == '3' else None
        if p and rule(div) and l[0] not in MARK:
            pod.append((div, '3', p[0], p[1]))
        elif not p:
            place = ''
        i += 1
    have = {frozenset((key(b[2]), key(b[4]))) for b in bouts}
    used = max((b[0] or 0 for b in bouts), default=0)
    for (d, r), L in trees.items():
        T = tree(L)
        top = {key(x[2]) for x in pod if x[0] == d and x[1] == '1'}
        if top and T and T[-1][6] and key(T[-1][0] if T[-1][4] == '1' else T[-1][2]) not in top:   # 表の勝者と優勝者の名前が違う記事
            continue
        for n1, g1, n2, g2, w, me, fin in T:
            if frozenset((key(n1), key(n2))) in have or TEAM.search(name) and '対抗戦' not in name:
                continue
            mt, tm, rnd = method(me)
            if mt == '不戦勝' or re.search(r'T?KO', mt):
                continue
            used += 1
            bouts.append([used, d + (' 決勝' if fin else ''), n1, g1, n2, g2, w, mt, tm, rnd, r])
    if TEAM.search(name):   # 団体戦の順位の下に並ぶのはチームの選手
        pod = [x for x in pod if '団体' not in x[0] and 'リーグ' not in x[0]] if '対抗戦' in name else []
    return bouts, pod


def tree(lines):
    """罫線のトーナメント表 → [(名前1, 所属1, 名前2, 所属2, 勝者, 決まり手の文字, 決勝からの深さ)]。
    表の行は、上の枝・試合・下の枝 の順に並んでいる（中順）。名前や試合の前の ┏┌（上の枝）・┗└（下の枝）で、どの試合につながるかが1つに決まる。
    太い線（┏┗）がその試合の勝者。読めない名前・欠場の枝の試合は出さない"""
    items = []   # ['leaf', 上下, 勝ち, 人] か ['node', 上下, 勝ち, 決まり手]
    for j, l in enumerate(lines):
        m = re.match(r'^(.*?)([┌┏└┗])?[─━]*[┫┤┨┥┓┛┐┘](.*)$', l)
        if m and not re.match(r'^\s*[3３]位', l):
            ud = {'┌': 'u', '┏': 'u', '└': 'd', '┗': 'd'}.get(m[2], '')
            win = None
            if ud:   # 試合の枝は角がいつも太いことがあるので、角の下（上の枝）・上（下の枝）の縦の線の太さを見る
                q = lines[j + 1] if ud == 'u' and j + 1 < len(lines) else lines[j - 1] if ud == 'd' and j else ''
                g = q[len(m[1])] if len(m[1]) < len(q) else ''
                win = m[2] in '┏┗' and (g != '│' if g in ('│', '┃') else True)
            items.append(['node', ud, win, m[3].strip(' 　')])
            continue
        m = re.match(r'^.*?([┌┏└┗])[─━\s　]*([^┌┏└┗─━│┃┫]+)$', l)
        if m and not re.match(r'^\s*[3３]位', l):
            items.append(['leaf', 'u' if m[1] in '┌┏' else 'd', m[1] in '┏┗', person(m[2])])
    out = []
    done = True
    while done:
        done = False
        for i in range(1, len(items) - 1):
            a, n, b = items[i - 1], items[i], items[i + 1]
            if n[0] == 'node' and a[0] == 'leaf' and b[0] == 'leaf' and a[1] == 'u' and b[1] == 'd':
                win = a if a[2] and not b[2] else b if b[2] and not a[2] else None
                if win and a[3] and b[3]:
                    out.append([a[3][0], a[3][1], b[3][0], b[3][1], '1' if win is a else '2', n[3], n[1] == ''])
                items[i - 1:i + 2] = [['leaf', n[1], n[2], win[3] if win else None]]
                done = True
                break
    # 1つにまとまらなかった表（読み落としがある）は使わない
    return out if len(items) == 1 else []


def articles(text):
    for a in re.split(r'(?m)^=== ', text)[1:]:
        L = re.sub(r'(?m)^== http.*$', '', a).split('\n')
        h = L[0].split('\t')
        if len(h) >= 3:
            yield h[0], h[1], h[2], L[1:]


def wanted(title, name, venue, lines):
    t = nf(title + ' ' + name)
    if SIX.search(t) or OUTSIDE.search(t) or FOREIGN.search(nf(venue) + ' ' + t):
        return False
    return not any(re.search(r'JBJJF|IBJJF|ASJJF|SJJJF|DUMAU', x) for x in lines[:8])


# 大会名の言葉 → 団体のキー（上から順に見る）。どれでもない大会は bjj_local（各地の柔術・グラップリング大会）
PROMO = [(r'MMA\s*西日本', 'mma_west_japan'), (r'BRAVE-\d|BRAVE \d', 'tohoku_brave'), (r'ADCC', 'adcc'), (r'PEACE ?CUP', 'peace_cup'), (r'CXBJJ', 'cxbjj'), (r'レグナム', 'legnum_jam'), (r'S-?ONE', 's_one'), (r'VALEKATA|バリカタ', 'barikata'),
         (r'THE柔術FIGHTERS', 'jiujitsu_fighters'), (r'白灰キッズカーニバル|新春杯|天皇誕生日杯|キング・オブ・ザ・キッズ|KOK|天下一|ガールズカップ', 'kok'),
         (r'JHOOD', 'jhood'), (r'COPA ALMA', 'alma'), (r'肉のふじた|NFC', 'nikunofujita'), (r'アミザデ|AMIZADE', 'amizade'),
         (r'\bADI|岐阜オープン|GIFU OPEN|愛知オープン|Aichi Open', 'aji_gifu'), (r'コパ・?バルボーザ|バルボーザ|BARBOSA', 'barbosa'),
         (r'GRAPPLERS LEAGUE', 'grapplers_league'), (r'GUNMA|SAITAMA', 'infight_japan'), (r'Priest', 'jiujitsu_priest'), (r'WEEKDAY OPEN', 'jlt'), (r'LAS CONCHAS|WHITE RIOT|LASCON', 'las_conchas'),
         (r'NEWAZA WORLD BJJ|ねわざワールド|[白色]帯カーニバル|品川区グラップリング', 'newaza_world'), (r'柔術新聞杯', 'jiujitsu_shinbun'), (r'(?i)COPA BULL ?TERRIER|コパブルテリア|BULL ?TERRIER|ブルテリア', 'bullterrier'),
         (r'CJCT|セントラル・?ジャパン', 'nbjc'), (r'マイルドカップ', 'mild_cup'), (r'大阪オープン', 'osaka_open_bjj'), (r'堺市|グラップルマニア|GRAPPLEMANIA', 'sakai_bjj'),
         (r'柔術甲子園', 'bjj_koshien'), (r'SOBJJ', 'sobjj_fes'), (r'長浜柔術', 'nagahama_bjj'), (r'COPA IF-PROJECT', 'copa_ifproject'), (r'Giアマチュア', 'gi_amateur'),
         (r'ポゴナ', 'pogona_cup'), (r'グラップリングツアー', 'grappling_tour'), (r'D-NET', 'dnet'), (r'SIT\(', 'sit_grappling'), (r'長崎BJJ', 'nagasaki_bjj'),
         (r'ARTチャレンジ|(?-i:\bART )', 'art'), (r'UFG GYM|UFC GYM', 'ufcgym_japan'), (r'JAPAN INVITES', 'ufcgym_japan'), (r'CARPE DIEM OPEN', 'carpediem_hope'), (r'GRAPPLERS LEAGUE', 'grapplers_league'),
         (r'ガナビー杯', 'cave_kids'), (r'ふくしま復興杯', 'fukushima_fukko'), (r'パラエストラ東大阪|東大阪', 'para_higashiosaka'), (r'昼柔術CUP|ゴールドエクスペリエンス|VILLAGE FIGHT|団体交流戦|定期戦|COPA PARAESTRA|コパ・?パラエストラ|コパ・?パレストラ|チーム柔術|団体対抗戦|パラエストラ', 'paraestra'),
         (r'QUINTET|クインテット', 'quintet'), (r'UNRIVALED', 'unrivaled'), (r'FINISH', 'finish')]
# 総合・キックの興行の中のグラップリングの試合。大会がサイトにあるときだけ足し、無ければ新しい大会は作らない
PRO = re.compile(r'RIZIN|DEEP|JEWELS|ジュエルス|ZST|PRE STAGE|KROSS|BRAVE|パンクラス|修斗|SHOOTO|HEAT|GLADIATOR|IKIZAMA|MMA|GFC|NRC|BORDER|フリーファイト|バトルミックス|心技舘|敬天愛人|JMMA|極|Resilience|ライグラ|HOPE陸奥|おぎちゃん|M3 CUP|格闘技フェスティバル|JML|キッズ修斗', re.I)
# 大会名の行が無い記事・3つに分かれた記事の大会名（記事の番号 → 大会名, 日付, 試合の番号に足す数）
NAMES = {'52084116': ('コパ・パラエストラ・サウス・ジャパン 2016', '2016-06-19', 0), '50161007': ('函館フリーファイト5', '2005-10-23', 0),
         '51895033': ('第21回ポゴナ・カップ 柔術トーナメント＆無差別賞金マッチ', '2012-03-20', 0), '51895258': ('NEWAZA WORLD BJJ OPEN TOURNAMENT 2012', '2012-03-18', 0),
         '50528247': ('柔術団体対抗戦 其の四', '', 100), '50528479': ('柔術団体対抗戦 其の四', '', 200), '50528681': ('柔術団体対抗戦 其の四', '', 300),
         '51050760': ('柔術団体対抗戦 其の五', '2007-09-16', 100), '51050908': ('柔術団体対抗戦 其の五', '2007-09-16', 200), '51051113': ('柔術団体対抗戦 其の五', '2007-09-16', 300),
         '52272455': ('KOK キッズフェスティバル2026', '2026-12-27', 0)}   # 記事の大会名は「キッズフェスティバル」だけ（題名に KoK。作業8 2026-12-31）
EV = ['event_id', 'promotion', 'date', 'name', 'venue', 'sources']
BO = ['event_id', 'match_no', 'fighter1_id', 'fighter1', 'fighter2_id', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'note', 'rule']
GY = ['event_id', 'match_no', 'name', 'gym', 'source']
PO = ['promotion', 'date', 'event_name_ja', 'division', 'place', 'name_ja', 'name_en', 'team', 'source_url', 'venue', 'entrants']
FED = ('jbjjf', 'asjjf', 'ibjjf', 'sjjjf', 'sjjif', 'jjfj')


def promo_of(name, date=''):
    for pat, k in PROMO:
        if re.search(pat, name, re.I):
            return 'copa_de_saitama' if 'SAITAMA' in pat and 'SAITAMA' in name.upper() and date < '2013' else k
    return 'bjj_local'


def clean_name(name, title, date, venue=''):
    n = name
    if re.fullmatch(r'ブラジリアン柔術(オープン)?トーナメント(大会)?', n) and venue:
        n += '（' + re.sub(r'\(.*', '', re.split(r'[/・]', venue)[-1]).strip() + '）'
    if not n:
        n = re.sub(r'^([［\[【]結果[］\]】])?\s*(\d{1,2}/[\d・,-]+(\([^)]*\))?)?\s*', '', nf(title))
        m = re.search(r'「([^」]+)」', n)
        n = m[1] if m else re.sub(r'[\s/]*(公式結果|入賞者一覧|結果速報|試合結果|結果訂正|2日目|初日|で\S*支部).*$', '', n)
    n = re.sub(r'COPA PAEARSTRA|Copa Paearstra', 'COPA PARAESTRA', n).replace('0pen', 'OPEN').replace('rouond', 'round').replace('UFG GYM', 'UFC GYM')
    n = re.sub(r'\s+', ' ', n.replace('=', ' ') if 'ねわざワールド' in n else n).strip()
    if re.search(r'2日目', title) and '2日目' not in n:
        n += '（2日目）'
    elif re.search(r'初日', title) and '初日' not in n:
        n += '（初日）'
    return n


def rd(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))


def site():
    """今のサイトの大会 {(団体, 日付, 大会名): {id, who: 載っている人, fight: 試合に出た人}}。自分の分（data/auto/paraestra_news）は除く"""
    S = {}
    get = lambda k: S.setdefault(k, {'id': '', 'who': set(), 'fight': set()})
    mine = {r['event_id'] for r in rd(os.path.join(OUT, 'events.tsv')) if r['event_id'].startswith('j') and r['venue']}   # asg・asw・e で始まるのは前からある大会
    mine |= {'j' + hashlib.md5(f"{r['promotion']}|{r['date']}|{methods.event_name(r['event_name_ja'])}".encode()).hexdigest()[:8] for r in rd(os.path.join(OUT, 'podium.tsv')) if r['venue']}   # 自分で足した新しい大会（会場の列が入っている）
    own = {(r['event_id'], frozenset((key(r['fighter1']), key(r['fighter2'])))) for r in rd(os.path.join(OUT, 'bouts.tsv'))}
    for f in [os.path.join(ROOT, 'data', 'podium.tsv')] + glob.glob(os.path.join(ROOT, 'data', 'auto', '*', 'podium.tsv')):
        if 'paraestra_news' in f:
            continue
        for r in rd(f):
            if 'promotion' not in r or 'event_name_ja' not in r:   # data/auto/ibjjf_japan/podium.tsv など、列の違う表は読まない
                break
            get((r['promotion'], r['date'], r['event_name_ja']))['who'].add(key(r['name_ja'] or r.get('name_en') or ''))
    ev = {}
    for f in (['core', 'events.tsv'], ['bjj_reports', 'events.tsv'], ['auto', 'btbrasil_local', 'events.tsv'], ['auto', 'bullterrier_bracket', 'events.tsv']):
        for r in rd(os.path.join(ROOT, 'data', *f)):
            ev[r['event_id']] = (r['promotion'], r['date'], r['name'])
            get(ev[r['event_id']])['id'] = r['event_id']
    for f in (['core', 'bouts.tsv'], ['bjj_reports', 'bouts.tsv'], ['auto', 'btbrasil_local', 'bouts.tsv'], ['auto', 'bullterrier_bracket', 'bouts.tsv']):
        for r in rd(os.path.join(ROOT, 'data', *f)):
            if r['event_id'] in ev:
                x = get(ev[r['event_id']])
                x['fight'] |= {key(r['fighter1']), key(r['fighter2'])}
                x['who'] |= {key(r['fighter1']), key(r['fighter2'])}
    p = os.path.join(ROOT, '_site', 'data')   # 作ったサイトがあれば、ほかの取り込みの大会・試合も見る
    if os.path.exists(os.path.join(p, 'bouts.json')):
        bo = json.load(open(os.path.join(p, 'bouts.json'), encoding='utf-8'))
        for e in json.load(open(os.path.join(p, 'events.json'), encoding='utf-8')):
            if e[0] in mine:
                continue
            x = get((e[2], e[1], e[3]))
            x['id'] = x['id'] or e[0]
            pp = os.path.join(ROOT, '_site', 'pd', e[0] + '.json')
            if os.path.exists(pp):   # 入賞のうち英字の名前の人の（区分, 順位, 所属）。same_spot で使う
                x.setdefault('spot', set()).update((_divk(q[0]), q[1], gkey(q[3])) for q in json.load(open(pp, encoding='utf-8'))
                                                   if len(q) > 3 and q[3] and not re.search(r'[^\x00-\x7f]', q[2] or ''))
            for b in bo.get(e[0], []):
                if (e[0], frozenset((key(b[2]), key(b[4])))) in own or (str(b[0]).isdigit() and int(b[0]) >= 500 and any(k[0] == e[0] for k in own)):   # 前に自分で足した試合
                    continue
                x['fight'] |= {key(b[2]), key(b[4])}
                x['who'] |= {key(b[2]), key(b[4])}
    return S


def _near(a, b, days=2):
    try:
        return abs((datetime.date.fromisoformat(a[:10]) - datetime.date.fromisoformat(b[:10])).days) <= days
    except ValueError:
        return True


def _prev_month(d):
    try:
        return (datetime.date.fromisoformat(d[:8] + '01') - datetime.timedelta(days=1)).isoformat()[:7]
    except ValueError:
        return ''


def matchlog():
    """月 → [(大会名, 入賞した人)]（data/matchlog。もうサイトに出ている大会）"""
    T = {r['tid']: r for r in rd(os.path.join(ROOT, 'data', 'matchlog', 'tournaments.tsv'))}
    W = {}
    for r in rd(os.path.join(ROOT, 'data', 'matchlog', 'podium.tsv')):
        W.setdefault(r['tid'], set()).add(key(r['name']))
    M = {}
    for t, r in T.items():
        M.setdefault(r['date'][:7], []).append((r['name'], W.get(t, set()), r['date']))
    return M


def words(n):
    return re.sub(r'20\d\d|[\s〜~\-・.,()（）「」#=/+＋&＆]|第\d+回|ver|vol', '', nf(n).lower())


def find(S, byd, name, date, who, pk):
    """同じ大会を探す → (大会のキー, どう見つけたか)"""
    best = (0, None)
    for o in (0, -1, 1):
        d = (datetime.date.fromisoformat(date) + datetime.timedelta(o)).isoformat()
        for k in byd.get(d, ()):
            s = len(who & S[k]['who']) - abs(o) * .1
            if s > best[0]:
                best = (s, k)
    w = words(name)
    if best[1]:
        v = words(best[1][2])
        like = best[1][0] == pk or len(os.path.commonprefix([v, w])) >= 4 or (len(v) >= 4 and (v in w or w in v))
        # 名前の似ていない大会は、載っている人の4分の1以上（2人以上）が同じときだけ同じ大会とみる
        if best[0] >= (.12 * len(who) if like else max(1.5, .25 * len(who))) or (len(who) == 1 and not PRO.search(best[1][2])):
            return best[1], '名前'
    for k in byd.get(date, ()):
        v = words(k[2])
        if (k[0] == pk and pk not in ('bjj_local', 'paraestra', 'kok', 'mma_west_japan', 'shooto_ama')
                and all((z in nf(name).upper()) == (z in nf(k[2]).upper()) for z in ('ALTANA', 'チャレンジ', 'NO-GI', 'ノーギ', 'キッズ', 'JR'))):
            return k, '団体'
        if len(v) >= 4 and (v in w or w in v):
            return k, '大会名'
    if 'BRAVE' in name.upper():
        for k in byd.get(date, ()):
            if k[0] in ('tohoku_brave', 'nmf_brave'):
                return k, '団体'
    return None, ''


def build(arts, old=None, log=print):
    S, M = site(), matchlog()
    byd = {}
    for k in S:
        byd.setdefault(k[1], []).append(k)
    ev, bo, gy, po, done = old or ([], [], [], [], [])
    mine = {(r[1], r[2], r[3]): r[0] for r in ev}
    dup_p = {(r[0], r[1], r[2], r[3], key(r[5] or r[6])) for r in po}
    for aid, posted, title, lines in arts:
        url = BASE + aid + '.html'
        name, date, venue = meta(lines, posted, title)
        if not wanted(title, name, venue, lines):
            continue
        add = 0
        raw = name
        if aid in NAMES:
            raw, d2, add = NAMES[aid]
            date = d2 or date
        bs, ps = parse(lines, (raw or '') + ' ' + nf(title))
        if aid == '52153212':   # ADCC アジア・オセアニア予選2019：試合の区分が読めない
            bs = []
        if not (bs or ps):
            continue
        if not date:
            log('日付なし', aid, title); continue
        nm = clean_name(raw, title, date, venue)
        who = {key(x[2]) for x in ps} | {key(x[2]) for x in bs} | {key(x[4]) for x in bs}
        pk = promo_of(nm + ' ' + (nf(title) if not raw else ''), date)
        k, how = find(S, byd, nm, date, who, pk)
        # 同じ人が同じ月のほかの大会で入賞しているだけで「もうある」にしない（日付が3日以内の大会だけ。
        # 前は ZST PRE-STAGE 87・心技舘JOF・極 其之十三 などの試合を落としていた。作業8 2026-12-31）
        if not k and any(_near(d2, date, 3) and (len(who & w) >= max(2, .3 * len(who)) or (len(who) <= 2 and who & w)) for _, w, d2 in M.get(date[:7], []) + M.get(_prev_month(date), [])):
            log('もうある（入賞の記録）', aid, date, nm); continue
        if k and k[0] in FED:
            continue
        if not k and PRO.search(nm) and not re.search(r'パラエストラ|PARAESTRA|柔術|BJJ', nm) and (
                re.search(r'RIZIN|DEEP|JEWELS|ジュエルス|KROSS|パンクラス|プロフェッショナル修斗|HEAT', nm)):
            log('総合の興行で大会が見つからない', aid, date, nm, len(bs), len(ps)); continue
        src_ev = k or (pk, date, nm)
        kind = ('足す/' + how) if k else '新しい'
        have = S[k] if k else {'id': '', 'who': set(), 'fight': set()}
        nb = [b for b in bs if not ({key(b[2]), key(b[4])} & have['fight'])] if k else bs
        if k and PRO.search(k[2]) and not (how == '名前' or 'BRAVE' in nm.upper()):
            nb = []
        np_ = [p for p in ps if key(p[2]) not in have['who'] and not same_spot(have, p)]
        if k and len({key(p[2]) for p in np_}) <= .5 * len({key(p[2]) for p in ps}):   # 半分以上がもう載っている大会は公式の全部の結果があるので、残りは名前の書き方違い
            np_ = []
        if not (nb or np_):
            done.append([aid, posted, title, '全部前からある']); continue
        if nb:
            eid = have['id'] or mine.get(src_ev) or 'j' + hashlib.md5(f'{src_ev[0]}|{src_ev[1]}|{methods.event_name(src_ev[2])}'.encode()).hexdigest()[:8]   # 入賞者だけの大会と同じ番号の作り方（build.py）
            mine[src_ev] = eid
            row = next((r for r in ev if r[0] == eid), None)   # 前からある大会にも行を作る（build.py は events にある大会の試合だけを読む）
            if not row:
                ev.append([eid, src_ev[0], src_ev[1], src_ev[2], '' if k else re.sub(r'\s*/\s*', '・', venue), url])
            elif url not in row[5]:
                row[5] += ' ' + url
            base = add or (500 if have['id'] else 0)
            used = {r[1] for r in bo if r[0] == eid}
            for i, b in enumerate(nb):
                no = str((b[0] or i + 1) + base)
                while no in used:
                    no = str(int(no) + 50)
                used.add(no)
                bo.append([eid, no, '', b[2], '', b[4], b[6], b[7], b[9], b[8], b[1], '', b[10]])
                gy += [[eid, no, n, g, url] for n, g in ((b[2], b[3]), (b[4], b[5])) if g]
        for d, pl, n, g in np_:
            q = (src_ev[0], src_ev[1], src_ev[2], d, key(n))
            if q in dup_p:
                continue
            dup_p.add(q)
            ja, en = (n, '') if re.search(r'[^\x00-\x7f]', n) else ('', n)
            po.append([src_ev[0], src_ev[1], src_ev[2], d, pl, ja, en, g, url, '' if k else re.sub(r'\s*/\s*', '・', venue), ''])
        done.append([aid, posted, title, f'{kind} {src_ev[0]} {src_ev[2]} 試合{len(nb)}/{len(bs)} 入賞{len(np_)}/{len(ps)}'])
        log(kind, aid, date, src_ev[0], src_ev[2], '|', nm if k else venue, '| 試合', len(nb), len(bs), '入賞', len(np_), len(ps))
    return ev, bo, gy, po, done


def read(name):
    p = os.path.join(OUT, name)
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8') as f:
        return list(csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE))[1:]


def write(name, head, rows):
    with open(os.path.join(OUT, name), 'w', encoding='utf-8') as f:
        f.write('\n'.join('\t'.join(str(c).replace('\t', ' ') for c in r) for r in [head] + rows) + '\n')


def main():
    a = sys.argv[1:]
    dry = '--dry' in a
    os.makedirs(OUT, exist_ok=True)
    if '--dump' in a:   # はじめの一括の取り込み（全部作り直す）
        seen, arts = set(), []
        for f in a[a.index('--dump') + 1:]:
            if f.startswith('--'):
                break
            for x in articles(open(f, encoding='utf-8', errors='replace').read()):
                if x[0] not in seen:
                    seen.add(x[0]); arts.append(x)
        old = None
    else:
        from ldblog_dump import body, get
        from ldblog_titles import titles
        pages = int(a[a.index('--pages') + 1]) if '--pages' in a else 2
        old = [read(x) for x in ('events.tsv', 'bouts.tsv', 'gyms.tsv', 'podium.tsv', 'done.tsv')]
        seen = {r[0] for r in old[4]}
        arts = []
        n = 0
        for c in CATS:
            for p in range(1, pages + 1):
                for x in titles(get(f'{BASE}{c}.html?p={p}')):
                    n += 1
                    if x[0] in seen or SIX.search(nf(x[2])):
                        continue
                    seen.add(x[0])
                    arts.append((x[0], x[1], x[2], body(get(f'{BASE}{x[0]}.html'))))
        print('記事の題名', n, '読んだ記事', len(arts))
        if not n:
            sys.exit('記事の一覧が読めない')
    arts.sort(key=lambda x: (x[1], x[0]))
    ev, bo, gy, po, done = build(arts, old)
    print('大会', len(ev), '試合', len(bo), '入賞', len(po), '記事', len(done))
    if not dry:
        write('events.tsv', EV, ev); write('bouts.tsv', BO, bo); write('gyms.tsv', GY, gy); write('podium.tsv', PO, po)
        write('done.tsv', ['id', 'posted', 'title', 'note'], done)


if __name__ == '__main__':
    main()
