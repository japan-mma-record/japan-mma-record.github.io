#!/usr/bin/env python3
"""日本格闘技戦績録：data/ の記録から公開サイト（_site/）を作るプログラム。

Pythonの標準機能だけで動きます（追加のインストールは不要）。
使い方:  python3 build.py
  → _site/ フォルダに、そのまま公開できるサイト一式ができます。

データの置き場所:
  data/core/   … 確かめ済みの記録（大会・試合・選手）。手で直すときもここ。
  data/auto/   … 公式サイトから自動で取り込んだ新しい大会（fetch.py が書き込む）。
  data/fixes.tsv … 個別の訂正（任意）。event_id・match_no・列名・正しい値。
  data/promotions.tsv … 団体の表示名。
  data/site.json … サイトの住所など。
"""
import csv, io, functools, json, glob, os, re, sys, shutil, html, datetime, collections, urllib.parse, unicodedata, hashlib, difflib
import methods
import bjjsame
import ibjjfjp
import tzlocal
import venues
import sdperson, gymperson
from htmlslim import slim
from divja import div_ja
import profiles

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, 'data')
OUT = os.path.join(ROOT, '_site')
TPL = os.path.join(ROOT, 'template')

if os.environ.get('BUILD_TIMING'):   # BUILD_TIMING=1 python3 build.py で、出力の行ごとに経過秒を出す（どこが遅いか調べる用）
    import builtins, time as _t
    _t0 = _t.time(); _p0 = builtins.print
    builtins.print = lambda *a, **k: _p0(f'[{_t.time() - _t0:7.1f}s]', *a, **k)



# 引き分けの決まり手の書き方をそろえる（いちばん多い「引き分け（判定1-0）」の形に。117回目）。海外の記録サイトの Draw (Split) は、
# 3人の採点が1人ずつ分かれた引き分けなので「判定1-1」（前は勝ちの Split と同じ「判定2-1」にしていた）
DRAWM = {'引き分け（判定 多数）': '引き分け（判定1-0）', '引き分け（判定・マジョリティ）': '引き分け（判定1-0）', '引き分け（判定・スプリット）': '引き分け（判定1-1）',
         '引き分け（判定2-1）': '引き分け（判定1-1）', '引き分け（判定・全員一致）': '引き分け（判定0-0）', '判定 -': '引き分け'}
def drawm(bouts):
    for bl in bouts.values():
        for b in bl:
            m = (b.get('method') or '').strip()
            if b.get('winner') == 'draw':
                b['method'] = DRAWM.get(m, m)
            elif m == '判定 -':
                b['method'] = '判定'
            else:   # 海外の記録サイトだけの試合の「判定（全員一致）」なども、いちばん多い「判定3-0」の形にする（管理者の指示。前は約350試合だけ残っていた）
                x = re.match(r'^(.*?)判定（(全員一致|スプリット|マジョリティ)）(?:\s*\[[^\]]*\])?$', m)
                if x:
                    b['method'] = x.group(1) + '判定' + {'全員一致': '3-0', 'スプリット': '2-1', 'マジョリティ': '2-0'}[x.group(2)]


def dec_full_time(title, method, winner):
    """判定（延長なし）で終わった試合の最終ラウンドと終了時間を、出典の見出しのルール（「3分3R」「1分30秒3R」）から出す（99回目）。
    HANDOVER.md の「空のラウンド・時間を埋めるとき」の決まりのとおり：見出しにルールが1つだけはっきり書かれていて、決まり手が「判定…」
    （延長・負傷・テクニカル・途中・ドクター・反則・ポイント・優勢・減点の無いもの）の試合だけ。ラウンドで時間が違うルール（「1R3分2R2分」）・
    延長のあるルールで勝者がいるのに採点が2票に届かないもの（延長で決まったかもしれない）は出さない。"""
    t = re.sub(r'\s', '', unicodedata.normalize('NFKC', title or ''))
    t = re.sub(r'\(?延長戦?R?(なし|無し)\)?', ' ', t)   # 「3分2回戦(延長Rなし)」（作業B 17回目）
    t = re.sub(r'(?<![\d.])(\d)\.5分', r'\1分30秒', t)   # 「1.5分2R」は1分30秒2R（「5分2R」と読まない。作業B 10回目）
    t = re.sub(r'(\d{1,2})min[×xX*](\d{1,2})R', r'\1分\2R', t)   # 「3min×3R」（GBR の RISE の見出し。103回目）
    t = re.sub(r'(\d{1,2})回戦\(1R(\d{1,2})分(?:(\d{1,2})秒)?\)', lambda k: f'{k[2]}分{k[3] + "秒" if k[3] else ""}{k[1]}R', t)   # 「3回戦(1R2分)」（古い BOUTREVIEW の MA日本キックなど。110回目）
    # 「3分3回戦」「3分×3R」「3分2ラウンド」（1ラウンドの分数とラウンド数が続けて書かれているもの。トーナメントの「1回戦」は分数のすぐ後ろに来ない）（作業B 12回目）
    t = re.sub(r'(\d{1,2}分(?:\d{1,2}秒)?)[×xX*]?([2-9])(?:回戦|ラウンド|R)(?!\d)', r'\1\2R', t)
    t = re.sub(r'延長(戦?)(\d)(?:ラウンド|回戦)', r'延長\1\2R', t)   # 「3分3回戦(延長1ラウンド)」「3分2ラウンド延長1ラウンド」（作業5 2026-12-26）
    t = re.sub(r'(?<![A-QS-Za-z])(?:EXR?|Ex|ex)(?:1R?|R1R)(?![\dA-Za-z])', '延長1R', t)   # 「3分3R(EX1)」「(ex1R)」「(EXR1R)」（NJKF・DEEP☆KICK。作業B 14回目）
    t = re.sub(r'延長(\d{1,2}分(?:\d{1,2}秒)?)(?!\d|[×x]?\d*R)', r'延長\g<1>1R', t)   # 「2分3R 延長1分」
    m = re.sub(r'\s', '', unicodedata.normalize('NFKC', method or ''))
    # 「延長判定3-0」で、見出しが「3分3R・延長1R」（延長は1回だけ、長さは本戦と同じ）の試合は、延長の1ラウンドまで（R4・3:00）（作業B 10回目）
    ext = bool(re.match(r'延長R?(終了)?(判定|$)', m)) and not re.search(r'\dR.*判定|\d回|\d分|引き分け.*引き分け', re.sub(r'[(（].*', '', m)) and len(re.findall('延長', t)) == 1 \
        and bool(re.search(r'R[・/、,+(（]*延長(1R|戦?R?[・:(（]*\d{1,2}分(\d{1,2}秒)?1R)(?!\d)', t)) and not re.search(r'最大|無制限|マスト|再延長|決勝のみ|のみ延長', t)
    # 「引き分け（判定1-0）」「引き分け（時間切れ）」で、見出しに延長が無いもの：本戦の最後まで戦っている（作業B 17回目）
    drw = bool(re.fullmatch(r'(引き?分け|ドロー)\((判定(\d[-‐−–]\d)?|時間切れ)[^)]*\)', m)) and not re.search(r'延長(?!R?な)|Extra|EX', t, re.I)
    if not (m.startswith('判定') and '延長' not in m or ext or drw) or re.search(r'負傷|テクニカル|途中|ドクター|反則|ポイント|優勢|減点|没収|無効|失格|一本|KO', m):
        return '', ''
    if re.search(r'\dR\d+分|R目|ラウンド毎|ラウンドごと|最終R|1R目', t):
        return '', ''
    # 「3分3R（延長2分1R）」の延長の分は別にして、本戦のルールだけを見る。「延長3分1Rあり」だけのものは本戦のルールが分からない（作業B 10回目）
    XR = r'延長戦?R?[・:(（]*(\d{1,2})分(?:(\d{1,2})秒)?(\d{1,2})R'
    xr = re.findall(XR, t)
    rr = set(re.findall(r'(\d{1,2})分(?:(\d{1,2})秒)?(\d{1,2})R', re.sub(XR, '延長', t)))
    if len(rr) != 1 or len(xr) > 1:
        return '', ''
    mi, se, n = rr.pop()
    if int(n) < 1 or int(n) > 12 or int(mi) > 10:
        return '', ''
    if ext:
        if xr:
            mi, se = xr[0][:2]
        return str(int(n) + 1), '%d:%02d' % (int(mi), int(se or 0))
    if '延長' in t and winner in ('1', '2'):
        sc = re.search(r'(\d)[-‐−–](\d)', m)
        if not sc or max(int(sc.group(1)), int(sc.group(2))) < 2:
            return '', ''
    return str(int(n)), '%d:%02d' % (int(mi), int(se or 0))

def kick_weight(title, label):
    """キックの公式・記事の取り込みの見出し（title）と「label」の欄から階級を読む（作業1 2027-01-01 の直しを関数にした。テストは fetchers/test_all.py。作業5 2027-01-02）"""
    wt = (title or '').split(' / ')[0] if re.search(r'kg|㎏|級', (title or '').split(' / ')[0], re.I) else ''   # 「69Kg契約3分3R」の大文字の Kg も（HOOST CUP 公式など。作業1 2027-01-01）
    if not wt and re.search(r'kg|㎏|級', label or '', re.I):
        # 取り込みで見出しが2つに割れ、階級が「label」の欄に入った試合（eFight の新日本キック「58.5kg契約 / 3分3R」、
        # K-1 公式の Krush「オープニングファイト第1試合 【64kg契約 / 3分3R・延長1R】」）。「【」の後ろ、または欄の全部が階級のときだけ（作業1 2027-01-01）
        lb = re.sub(r'&lt;br&gt;|<br\s*/?>', ' ', label).strip()   # Krush 公式の「オープニングファイト第1試合&lt;br&gt;Krush -53kg Fight」
        lb = re.split(r'【|◎', lb)[-1]   # 「プレリミナリーファイト第1試合◎Krush -53kg Fight」も
        # 頭の「メインイベント[第11試合] 」「セミファイナル(第9試合)」「第2試合」「プレリムファイト4 」を外す（RISE 公式・eFight。数字だけの「57kg契約」の数字は外さない）
        lb = re.sub(r'^(?:ダブル)?(?:メインイベント|セミファイナル|プレリム(?:ファイト)?\s*\d*|オープニング(?:ファイト|マッチ)?|OP)?\s*(?:[\[［(（]\s*第\d+試合\s*[\]］)）]|第\d+試合)?\s*', '', lb)
        lb = re.sub(r'^(?:SuperFight!|[/:：・])\s*', '', lb)
        # 「(第9試)/フェザー級」のような崩れた見出し・「オープニングファイト253kg契約」（試合番号と体重がつながって読めない）は使わない
        bad = re.match(r'[(（\[［<＜]\s*第', lb) or re.search(r'(?:ファイト|マッチ|プレリム|OP)\d+(?:\.\d+)?\s*kg', label, re.I)
        if not bad and not re.search(r'試合|メイン|セミ|ファイナル|オープニング|^OP', lb) and re.search(r'kg|㎏|級', lb, re.I):
            wt = lb.strip(' 　【】[]［］')
    wt = '' if re.search(r'\?\s*kg', wt, re.I) else re.sub(r'(?<=\d)\s*(?:Kg|KG|kG)', 'kg', wt)   # 大文字は kg にそろえる。「?Kg契約・?分3R」（GBR の分からない試合）は入れない
    return wt


def one_round_only(title):
    """出典の見出しのルールが1ラウンドだけ（「3分1R」「90秒1R」「KICKBOXING BOUT 3分1R」）で、延長・ラウンド無制限の書き方が無いか（作業5 2026-12-26）"""
    t = re.sub(r'\s', '', unicodedata.normalize('NFKC', title or ''))
    if re.search(r'延長|EX|ex|R目|最大|無制限|サバイバル|サドンデス', t):
        return False
    rr = set(re.findall(r'(?:\d{1,2}分(?:\d{1,2}秒)?|\d{2,3}秒)[×x]?(\d{1,2})(?:R|回戦|ラウンド)(?!\d)', t))
    return rr == {'1'}


def same_by_one(cur, a1, a2, x, sbn):
    """公式の一覧の試合 x（名前 a1・a2 はそろえたもの）と同じ試合を、前からある試合 cur から探す。
    片方の選手が同じ（一方の名前がもう一方を含むのも可。2字以上）で、その選手の勝ち負け・決まり手の種類（判定／KO など／引き分け）が同じ、R も（両方にあれば）同じで、
    候補がちょうど1つのときだけ。返すのは (試合, 左右が逆か)。見つからなければ (None, None)"""
    def same(p, q):
        return bool(p and q) and (p == q or (min(len(p), len(q)) >= 2 and (p in q or q in p)))

    def kind(m):
        m = m or ''
        return '判定' if '判定' in m else 'KO' if re.search(r'KO|ストップ|続行|タオル|反則|失格', m) else '分け' if re.search(r'分け|ドロー', m) else ''
    w = x.get('winner') or ''
    hits = []
    for b in cur:
        c1, c2, bw = sbn(b.get('fighter1')), sbn(b.get('fighter2')), b.get('winner') or ''
        for fl in (False, True):
            p, q = (c2, c1) if fl else (c1, c2)
            if not (same(p, a1) or same(q, a2)):
                continue
            if bw != ({'1': '2', '2': '1'}.get(w, w) if fl else w):
                continue
            kb, kx = kind(b.get('method')), kind(x.get('method'))
            if w in ('1', '2') and kb and kx and kb != kx:
                continue
            if 'KO' in (kb, kx) and b.get('round') and x.get('round') and str(b['round']) != str(x['round']):
                continue
            hits.append((b, fl))
            break
    return hits[0] if len(hits) == 1 else (None, None)


def dec_kind(m):
    """判定の試合の決まり手の種類（「延長判定…」か「判定…」か）。判定でないものはそのまま。採点の書き方の違いは同じとみなす。"""
    m = re.sub(r'\s', '', unicodedata.normalize('NFKC', m or ''))
    if re.search(r'負傷|テクニカル|途中|KO|反則|一本', m):
        return m
    return '延長' if '延長' in m else '判定' if '判定' in m else m


def read_tsv(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', newline='') as fp:
        txt = fp.read()
    # 見えない制御文字（U+0000〜U+001F のタブ・改行を除くもの・U+007F）は外す（村上\x08彗・齋\x7f齋藤匡康。受け箱 729・作業5 2027-01-01）
    if _CTRL.search(txt):
        txt = _CTRL.sub('', txt)
    return list(csv.DictReader(io.StringIO(txt, newline=''), delimiter='\t'))


_CTRL = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')


def wiki_rows():
    """Wikipedia の戦績表（data/sb_wiki/rows.tsv）。記事の日付が当時の記事・公式と違うと分かった試合は、data/wiki_dates.tsv
    （page, date, date_to, source）で正しい日付にする（別の大会として二重に入らないように。119回目）。"""
    # data/wiki_ng_pages.tsv（page, note）：戦績表にいたずらの行がある記事は、行を全部使わない（YUSHI (格闘家)。作業14 から・作業5 2026-12-26）
    ng = {r['page'] for r in read_tsv(os.path.join(DATA, 'wiki_ng_pages.tsv')) if r.get('page')} if os.path.exists(os.path.join(DATA, 'wiki_ng_pages.tsv')) else set()
    rows = [r for r in read_tsv(os.path.join(DATA, 'sb_wiki', 'rows.tsv')) if r.get('page') not in ng]
    fix = {(r['page'], r['date']): r['date_to'] for r in read_tsv(os.path.join(DATA, 'wiki_dates.tsv')) if r.get('page') and r.get('date_to')}
    for r in rows:
        if (r.get('page'), r.get('date')) in fix:
            r['date'] = fix[(r['page'], r['date'])]
    return rows


def en_method(m):
    """英語の決まり手（TKO (Punches) など）を日本語の書き方にそろえる。"""
    m = (m or '').strip()
    k = re.match(r'^([A-Za-z./ -]+?)\s*(?:\((.*)\))?$', m)
    if not k:
        return methods.tidy(m)
    head, inner = k.group(1).strip().lower(), (k.group(2) or '').strip()
    if head.startswith('submission') or head.startswith('technical submission'):
        return methods.tidy(f'一本（{inner}）' if inner else '一本')
    if head.startswith('tko') or head.startswith('technical knockout'):
        return 'TKO（ドクターストップ）' if 'doctor' in inner.lower() else 'TKO'
    if head.startswith('ko'):
        return 'KO'
    if head.startswith('decision') or head.startswith('technical decision'):
        il = inner.lower()
        return '判定2-1' if 'split' in il else '判定2-0' if 'majority' in il else '判定3-0' if 'unanimous' in il else '判定'
    if head.startswith('draw'):
        return '引き分け'
    if head.startswith('no contest') or head == 'nc':
        return 'ノーコンテスト'
    if head.startswith('dq') or 'disqualif' in head:
        return '反則'
    return methods.tidy(m)


def title_of(w):
    """階級の欄に書かれたタイトルマッチなどの文字を取り出す（titles.tsv にないもの用）。"""
    w2 = re.sub(r'(キング|クイーン)・オブ・(?=パンクラス)', '\\1\x02オブ\x02', w or '')
    # かぎかっこの中の「・」では区切らない（「「SHOOT BOXING CENTRAL・ワンデートーナメント」次期挑戦者決定トーナメント」が
    # 「ワンデートーナメント」次期…」に切れていた。作業5 2026-12-30 35回目）
    w2 = re.sub(r'[「『][^「」『』]*[」』]', lambda m: m.group(0).replace('・', '\x02'), w2)
    ps = [x.replace('\x02', '・') for x in w2.split('・')]
    for i, x in enumerate(ps):
        # 「ネオブラッド・トーナメント決勝戦」「キング・オブ・パンクラス・タイトルマッチ」のように、前の区切り（階級・ルールでない名前）と
        # つながった言葉は、前の区切りを付けて1つにする（「トーナメント決勝戦」「ウェルター級タイトルマッチ」だけになっていた。作業12 から・作業5 2026-12-26）
        pre = ''
        if i and re.match(r'(?:トーナメント|タイトルマッチ|王座)', x):
            pv = ps[i - 1]
            if re.fullmatch(r'(?:キング|クイーン)・オブ・パンクラス', pv):
                pre = pv
            elif re.fullmatch(r'(?:ネオブラッド|ネオ・?ブラッド)', pv):
                x = pv + '・' + x
        # 「ウェルター級・王座・次期挑戦者決定戦」のように「王座」だけの区切りの後ろに「挑戦者決定戦」「決定戦」が続くときは、つないで1つにする
        # （「王座」だけを拾ってタイトルマッチの印にしていた。パンクラス 5・KROSS×OVER 1。作業12 から・作業5 2026-12-26）
        if re.search(r'王座$', x) and not re.search(r'戦|マッチ', x) and i + 1 < len(ps) and re.search(r'挑戦者決定|決定戦|防衛戦|統一戦', ps[i + 1]):
            x = x + ps[i + 1]
        if re.search(r'タイトルマッチ|王座|挑戦者決定|選手権試合|GP決勝|グランプリ決勝|トーナメント決勝|防衛戦', x) and (len(x) <= 40 or len(x) <= 60 and re.search(r'[「『]', x)):
            x = re.sub(r'\s*\d+分\d*R?.*$|\s*\d+分1本勝負.*$', '', x).strip()
            x = re.sub(r'^(?:アマチュア)?(?:キック|ボクシング|MMA)\s*[(（]', '', x).strip(' )）')
            # 「AWA世界選手権試合(60分1本勝負)」「準決勝:2分3+1R」の試合時間を外した残りのかっこ・「:」（11試合。作業5 2026-12-26）
            x = re.sub(r'[:：]\s*\d+分.*$', '', x)
            x = re.sub(r'\s*[(（:：]\s*$', '', x).strip()
            cls = (w or '').split('・')[0]
            if '級' not in x and re.search(r'級$|kg契約$', cls) and not re.search(r'トーナメント|昇格', x):
                x = cls + x
            # 片方だけのかっこ（「…王座決定戦(10回戦」「バンタム級王座決定戦】」）をそろえる（作業5 2026-12-30）
            x = re.sub(r'[(（]\s*(?:本戦|[^()（）]*1本勝負|\d+分)[^()（）]*$', '', re.sub(r'[【】]', '', x)).strip()   # 試合時間の書きかけ「(本戦」「(時間無制限1本勝負」
            x = methods._paren_bal(x)
            return pre + x
    return ''


_NORM_RE = re.compile(r'[\s・･　]')


# 試合のルール（bouts の rule 列・data/fixes.tsv の field=rule）。空＝MMA（プロの MMA の戦績に数える）。
# 空でない値の試合は MMA の戦績に数えない（選手ページの c1・template/app.js の「!b[11]」）。キックの戦績に数えるのは
# 「キック」「ボクシング」「ラウェイ」（静的ページの k1）と、ルールの文字に キック・ムエタイ・ボクシング がある試合（app.js の kickRows。「ボクシング」だけは除く）。
# 2026-12-25 作業5（リーダー 24回目の指示）で2つ足した：
#   「アマチュア（MMA）」＝プロの大会の中のアマチュアの MMA の試合（出典に「アマチュア」「プロ昇格トーナメント（アマ）」「IMMAF アマチュアルール」などとあるもの）。
#       大会のページには出し、「アマチュア（MMA）・戦績に数えない」と印を付ける。プロの MMA の戦績にもキックの戦績にも数えない。
#   「特別ルール」＝RIZIN の MIX ルール（1R キック・2R から総合など）・スタンディングバウトのような混ぜたルール。MMA にもキックにも数えない。
# 値を試合に付けるのは各団体の係（data/fixes.tsv に event_id・match_no・rule・値・出典）。半角のかっこ「アマチュア(MMA)」などは下の RULE_FIX でそろえる。
RULE_FIX = {'アマチュア(MMA)': 'アマチュア（MMA）', 'アマチュア（ＭＭＡ）': 'アマチュア（MMA）', 'アマチュアMMA': 'アマチュア（MMA）', 'アマチュア（総合）': 'アマチュア（MMA）',
            'MIX': '特別ルール', 'MIXルール': '特別ルール', 'ミックスルール': '特別ルール', 'MMA': ''}


def rule_fix(f):
    """data/fixes.tsv の行で field=rule の値の書き方をそろえる（作業5 2026-12-25）"""
    if f.get('field') == 'rule':
        v = (f.get('value') or '').strip()
        f['value'] = RULE_FIX.get(v, v)
    return f


def norm(s):
    return _NORM_RE.sub('', s or '')


# 名前の異体字（同じ字の別の形）。所属の行を同じ大会・同じ試合番号の選手に当てるときだけ使う（2026-12-11・85回目）
ITAIJI = str.maketrans({'邊': '辺', '邉': '辺', '齋': '斎', '齊': '斎', '嶋': '島', '嶌': '島', '澤': '沢', '廣': '広', '濱': '浜', '關': '関',
                        '﨑': '崎', '嵜': '崎', '髙': '高', '國': '国', '櫻': '桜', '栁': '柳', '眞': '真', '德': '徳', '實': '実', '澁': '渋',
                        '晧': '皓', '舘': '館', '龍': '竜', '瀨': '瀬', '惠': '恵', '冨': '富', '條': '条', '槇': '槙', '藪': '薮', '靜': '静',
                        # 87回目：斉＝斎、濵＝浜、遙＝遥、凜＝凛、杰＝傑、榮＝栄、黑＝黒、薗＝園（所属の行の名前の当て方だけに使う）
                        '斉': '斎', '濵': '浜', '遙': '遥', '凜': '凛', '杰': '傑', '榮': '栄', '黑': '黒', '薗': '園'})


# 同じ人の名前の書き方をそろえる（data/aliases.tsv：name, to, note）
ALIAS = {}
_COMPAT = re.compile('[\uF900-\uFAFF]')
_TWICE = re.compile(r'^([A-Za-z]+(?:・[A-Za-z]+)+) ([A-Za-z]+(?:[ ・][A-Za-z]+)+)$')
NOT_NAME = re.compile(r'^(調整中|未定|対戦相手(未定|調整中))$|第\s*\d+\s*試合(の)?勝者$')   # 選手名ではない言葉（取り込みの元の記事のまま）


def alias(n):
    if not ALIAS:
        ALIAS[None] = None
        for r in read_tsv(os.path.join(DATA, 'aliases.tsv')):
            if r.get('name') and r.get('to'):
                ALIAS[norm(r['name']).lower()] = r['to'].strip()
    # 見た目が同じ互換漢字（「卯都木豪」の都 U+FA26・「大塚」の塚 U+FA10 など）は、ふつうの漢字にしてから引く（同じ選手のページが2つに分かれていた。作業H 2026-12-15 3回目）
    if n and _COMPAT.search(n):
        n = _COMPAT.sub(lambda m: unicodedata.normalize('NFKC', m.group()), n)
    if n and n[0] == '#':   # ASJJF の対戦表で名前の前に付く印（「# Sahashi Aiko」「## Yamada Eiji」）を外す（117回目）
        n = n.lstrip('# ') or n
    if n and n[0] in '王※○':   # 「王者・谷内雅紀」「※井上瑠良」「○諸澤和人」のように名前の前に残った肩書き・印を外す（作業A 122回目）
        n = re.sub(r'^(?:王者[・･]\s*|[※○]\s*(?=\S))', '', n) or n
    if n and '  ' in n:   # 「新井  拓巳」「榎本   明」のように空白が2つ以上続く出典の書き方（118回目）
        n = re.sub(r' {2,}', ' ', n).strip()
    m = _TWICE.match(n) if n and '・' in n else None   # 「Charles・Hamilton Charles Hamilton」（JBJJF の2016年の入賞者。同じ名前が2回）→「Charles Hamilton」（118回目）
    if m:
        one = m[1].replace('・', ' ')
        if one.lower().startswith(m[2].replace('・', ' ').lower()):
            n = one
    return ALIAS.get(norm(n).lower(), n) if n else n


BXPER = {}


def bxper(n, d):
    """ボクシングの同じ人の名前（data/boxing/person.tsv）。日付が範囲の中なら、まとめた先の名前。"""
    for lo, hi, to in BXPER.get(norm(n), ()):
        if lo <= (d or '') <= hi:
            return to
    return n


SD_NAME = {}   # 海外の記録サイトの選手番号 → (選手番号, 名前)。add_sherdog_only が作る（作業9 2026-12-25）


def _sd_kana_matcher(events, bouts, fighters, sd):
    """海外の記録サイトにしか無い大会（sd…）の、まだこのサイトの選手と結ばれていない選手（英字の名前）を、
    同じ団体のカタカナの名前の選手ページに当てる関数を返す（作業5 2026-12-25。作業4 の頼み：英字のページが増え続けるのを止める）。
    当てるのは次の全部に合うときだけ：(1) その団体のほかの大会（sd… 以外）にカタカナだけの名前で出ている、
    (2) 名前の読み（sdperson.sim。姓と名を入れかえたものも）が 0.7 以上、
    (3) あちらの選手の戦績（data/sherdog/fighters.tsv の record）に、そのカタカナの選手の試合と同じ日（前後1日）・同じ勝敗・似た名前の相手の試合が1つ以上ある、
    (4) 当てはまるページが1つだけ。fetchers/sd_latin_kana_pairs.py の候補（読みだけ）より厳しくした。"""
    rec = {}
    fpath = os.path.join(sd, 'fighters.tsv')
    if os.path.exists(fpath):
        for r in read_tsv(fpath):
            rs = set()
            for x in (r.get('record') or '').split('¦'):
                p = x.split('|')
                if len(p) >= 4 and re.match(r'\d{4}-\d\d-\d\d$', p[0]):
                    rs.add((p[0], p[1].lower(), p[3]))
            if rs:
                rec[r['url']] = rs
    pages = collections.defaultdict(lambda: collections.defaultdict(set))   # 団体 → (番号, 名前) → {(日, 勝敗)}
    for k, bl in bouts.items():
        e = events.get(k) or {}
        if k.startswith('sd') or not e.get('date'):
            continue
        for b in bl:
            w = b.get('winner') or ''
            for n, o in (('1', '2'), ('2', '1')):
                nm = (b.get(f'fighter{n}') or '').strip()
                if not nm or not re.search(r'[ァ-ヶ]', nm) or re.search(r'[一-龥々ぁ-んA-Za-z0-9]', nm):
                    continue
                res = 'win' if w == n else 'loss' if w == o else 'draw' if w == 'draw' else ''
                fid = b.get(f'fighter{n}_id') or ''
                pages[e.get('promotion')][(fid if fid.startswith('f') and fid in fighters else '', nm)].add((e['date'], res, (b.get(f'fighter{o}') or '').strip()))

    def near(d, ds):
        try:
            x = datetime.date.fromisoformat(d)
        except ValueError:
            return False
        return any((x + datetime.timedelta(days=j)).isoformat() in ds for j in (-1, 0, 1))

    def pick(promo, url, latin, date):
        rs = rec.get(url)
        if not rs or not latin or promo == 'overseas_mma':
            return None
        lat = re.sub(r'\s+', ' ', latin).strip()
        sw = ' '.join(lat.split(' ')[1:] + lat.split(' ')[:1])
        hits = []
        for (fid, nm), ds in (pages.get(promo) or {}).items():
            s = max(sdperson.sim(lat, nm), sdperson.sim(sw, nm))
            if s < 0.7:
                continue
            if any(d0 == date for d0, _, _ in ds):
                continue   # 同じ日に別の試合に出ている
            # 同じ日（前後1日）・同じ勝敗で、相手の名前も似ている（0.6 以上）試合があること（「Gary Rooney」を「ガブリエーレ・リオネッティ」に当てていた）
            same = [d0 for d0, r0, o0 in ds if r0 and any(r1 == r0 and near(d0, {d1}) and (sdperson.sim(o1, o0) >= 0.6 or sdperson.sim(' '.join(o1.split()[1:] + o1.split()[:1]), o0) >= 0.6) for d1, r1, o1 in rs)]
            if same:
                hits.append((s, fid, nm))
        if len({n for _, f, n in hits}) != 1 or len({f for _, f, n in hits if f}) > 1:
            return None
        _, fid, nm = max(hits, key=lambda h: bool(h[1]))   # 同じ名前で番号のある行と無い行があれば、番号のある方
        return (fid, fighters[fid]) if fid else ('', nm)
    return pick


def add_sherdog_only(site, events, bouts, fighters, today=None):
    """海外の記録サイトにしか無い日本の大会を、あちらの記録を出典として自動で足す（2026-12-09・66回目。年明けから Claude が手で足さなくなるため）。
    足すのは、日本で開かれた大会（と、これまで続けて載せてきた海外の団体の大会）で、日付が site.json の sherdog_auto_from（なければ 2026-11-01）から3日前までのもの、勝者の入った試合があり、
    このサイトの試合と1つも結ばれていない（data/sherdog/bout_map.tsv に無い）もの。団体はこれまでに結んだ試合で一番多いこのサイトの団体にし、
    分からない団体（初めての団体）は足さない。同じ団体の大会が前後1日にあれば（団体公式から自動で入った大会など）足さない。
    大会番号は sd＋あちらの大会の番号。選手は fighter_map.tsv で同じ人と分かった選手ならこのサイトの名前、ほかは英字の名前。
    fetchers/sherdog_match.py は sd の大会を突き合わせに使わないので、同じ大会がほかの資料で入って結ばれれば、ここでは足さなくなる。"""
    today = today or datetime.date.today()
    sd = os.path.join(DATA, 'sherdog')
    if not os.path.exists(os.path.join(sd, 'events.tsv')):
        return []
    cut = site.get('sherdog_auto_from') or '2026-11-01'
    last = (today - datetime.timedelta(days=3)).isoformat()
    sev = {r['url']: r for r in read_tsv(os.path.join(sd, 'events.tsv'))}
    bm = read_tsv(os.path.join(sd, 'bout_map.tsv'))
    mapped = {r['sd_event'] for r in bm if not r['event_id'].startswith('sd')}
    o2p = collections.defaultdict(collections.Counter)
    flast = {}   # 団体ごとの、結んだ海外の大会の一番新しい日（110回目）
    for r in bm:
        e = events.get(r['event_id'])
        se = sev.get(r['sd_event']) or {}
        o = se.get('org')
        if e and o:
            o2p[o][e.get('promotion')] += 1
            if 'Japan' not in (se.get('location') or '') and not r['event_id'].startswith('sd'):
                flast[o] = max(flast.get(o, ''), se.get('date') or '')
    fmap = {r['url']: r['fighter_id'] for r in read_tsv(os.path.join(sd, 'fighter_map.tsv'))}
    fl = collections.defaultdict(list)
    for f in read_tsv(os.path.join(sd, 'fights.tsv')):
        fl[f['event_url']].append(f)
    have = {(e.get('promotion'), e.get('date')) for e in events.values()}
    # fighter_map の選手番号が n…（選手番号の無い選手の、名前から作る番号）のときは、その番号になる名前（このサイトの試合での名前）を使う。
    # 英字の名前にすると、カタカナの名前で載っている同じ選手と別の選手ページになるため
    nid2name = {}
    for bl in bouts.values():
        for b0 in bl:
            for k in ('1', '2'):
                n0 = (b0.get(f'fighter{k}') or '').strip()
                if n0:
                    nid2name.setdefault('n' + hashlib.md5(norm(n0).encode()).hexdigest()[:9], n0)
    kana_pick = _sd_kana_matcher(events, bouts, fighters, sd)
    added = []
    sdadd = set()
    from fetchers.sherdog import FOLLOW_ORGS
    extra = set(site.get('sherdog_add') or [])   # 古い大会で、全部の試合が抜けていると分かったもの（UFC 307 など。site.json に住所を書く。124回目）
    for u, e in sorted(sev.items(), key=lambda x: x[1].get('date') or ''):
        d = e.get('date') or ''
        if not (cut <= d <= last or u in extra) or u in mapped:
            continue
        fs = fl.get(u, [])
        follow = (site.get('sherdog_org_promotions') or {}).get(e.get('org'))   # 続けて載せている海外の団体（fetchers/sherdog.py の FOLLOW_ORGS。119回目）
        if not fs or not any(f.get('winner') for f in fs) or not (follow or o2p.get(e.get('org'))):
            continue
        if follow and not any(re.match(rx, u) for o, rx in FOLLOW_ORGS.items() if o == e['org']):
            continue   # アカデミーなど載せていない大会
        # 海外の大会は、このサイトがこれまで続けて載せてきた団体（結んだ試合が20以上：UFC・ONE など）のものだけ
        if not follow and u not in extra and 'Japan' not in (e.get('location') or '') and sum(o2p[e['org']].values()) < 20:
            continue
        # 海外の大会は、その団体の海外の大会をこの3年のうちに載せているときだけ（K-1 は HERO'S の頃に海外の大会を載せていたので、
        # 2026年の「K-1 - Fighting Network Bulgaria」が HERO'S の大会として入っていた。110回目）
        if not follow and u not in extra and 'Japan' not in (e.get('location') or '') and flast.get(e['org'], '') < (datetime.date.fromisoformat(d) - datetime.timedelta(days=1095)).isoformat():
            continue
        promo = follow or o2p[e['org']].most_common(1)[0][0]
        # AFC（韓国の Angel's Fighting Championship）は、HEAT との合同大会だけがこのサイトにあり、そちらは HEAT にまとめている。
        # 海外での AFC だけの大会は、これまでと同じ「海外のMMA大会（日本の選手の試合だけ）」に入れる（add_sherdog_overseas。AFC 45 で団体が1大会だけできてテストが止まった。作業8 2026-12-22）
        if promo == 'angels_fighting_championship' and 'Japan' not in (e.get('location') or ''):
            continue
        dd = datetime.date.fromisoformat(d)
        near = have - sdadd if follow else have   # Cage Warriors は金・土と続けて別の大会を開くので、ここで足した大会とは比べない（番号が同じ大会だけ下で外す）
        if any((promo, (dd + datetime.timedelta(days=k)).isoformat()) in near for k in (-1, 0, 1)):
            continue
        eid = 'sd' + (re.search(r'-(\d+)$', u) or [None, re.sub(r'\W', '', u)[-12:]])[1]
        if eid in events:
            continue
        nm_ = re.search(r'\b(LFA|KSW|ACA|Oktagon|Cage Warriors) (\d+)', e.get('name') or '') if follow else None   # 「CW 214 - Cage Warriors 214: Unplugged」→「Cage Warriors 214」（これまでの書き方）
        events[eid] = {'event_id': eid, 'promotion': promo, 'date': d, 'name': f"{nm_[1].replace('Oktagon', 'OKTAGON')} {nm_[2]}" if nm_ else methods.event_name(e.get('name')),
                       'venue': _sdloc(e.get('location')).split(',')[0].strip(), 'sources': '海外の記録サイト', '_loc': e.get('location') or ''}
        for i, f in enumerate(sorted(fs, key=lambda f: int(f['match_no']) if str(f.get('match_no') or '').isdigit() else 0)):
            b = {'event_id': eid, 'match_no': f.get('match_no') or '', 'winner': f.get('winner') or '', 'method': f.get('method') or '',
                 'round': f.get('round') or '', 'time': f.get('time') or '', 'weight': '', 'note': '', 'rule': ''}
            for k, uk, nk in (('1', 'f1_url', 'f1_name'), ('2', 'f2_url', 'f2_name')):
                fid = fmap.get(f[uk]) or ''
                if fid and fighters.get(fid):
                    b[f'fighter{k}_id'], b[f'fighter{k}'] = fid, fighters[fid]
                elif fid.startswith('n') and nid2name.get(fid):
                    b[f'fighter{k}_id'], b[f'fighter{k}'] = '', nid2name[fid]
                elif not fid and (kp := kana_pick(promo, f[uk], f[nk], d)):
                    b[f'fighter{k}_id'], b[f'fighter{k}'] = kp   # 同じ団体のカタカナの選手ページ（読みと戦績の日で確かめたもの）
                else:
                    b[f'fighter{k}_id'], b[f'fighter{k}'] = '', alias(f[nk])
                _sdn = re.search(r'-(\d+)$', f[uk] or '')
                if _sdn:   # 海外の記録サイトの選手番号 → この大会での名前（団体公式の SNS を番号で結ぶため。作業9 2026-12-25）
                    SD_NAME.setdefault(_sdn.group(1), (b[f'fighter{k}_id'], b[f'fighter{k}']))
            bouts[eid].append(b)
        added.append(eid)
        sdadd.add((promo, d))
        have.add((promo, d))   # あちらで同じ大会が2つの番号で載っていることがある（UFC Fight Night 295）
    if added:
        print('海外の記録サイトにしか無い大会を足した:', ' '.join(added))
    return added


_OV_COUNTRY = {'United States': 'アメリカ', 'South Korea': '韓国', 'China': '中国', 'Australia': 'オーストラリア', 'Russia': 'ロシア', 'Guam': 'グアム', 'Brazil': 'ブラジル', 'England': 'イギリス',
               'Philippines': 'フィリピン', 'Thailand': 'タイ', 'Mexico': 'メキシコ', 'United Arab Emirates': 'アラブ首長国連邦', 'Singapore': 'シンガポール', 'Bahrain': 'バーレーン', 'Canada': 'カナダ',
               'Germany': 'ドイツ', 'Taiwan': '台湾', 'Lithuania': 'リトアニア', 'Malaysia': 'マレーシア', 'France': 'フランス', 'Netherlands': 'オランダ', 'Finland': 'フィンランド', 'Vietnam': 'ベトナム',
               'Sweden': 'スウェーデン', 'Indonesia': 'インドネシア', 'New Zealand': 'ニュージーランド', 'Italy': 'イタリア', 'Macau': 'マカオ', 'Kazakhstan': 'カザフスタン', 'Denmark': 'デンマーク',
               'Northern Mariana Islands': '北マリアナ諸島', 'Hong Kong': '香港', 'Serbia': 'セルビア', 'Costa Rica': 'コスタリカ', 'Dominican Republic': 'ドミニカ共和国', 'Poland': 'ポーランド',
               'Uzbekistan': 'ウズベキスタン', 'Honduras': 'ホンジュラス', 'Spain': 'スペイン', 'India': 'インド', 'Mongolia': 'モンゴル', 'Ukraine': 'ウクライナ', 'Belgium': 'ベルギー', 'Austria': 'オーストリア',
               'Qatar': 'カタール', 'Malta': 'マルタ', 'Croatia': 'クロアチア', 'Pakistan': 'パキスタン', 'Kyrgyzstan': 'キルギス', 'Tahiti': 'タヒチ', 'Argentina': 'アルゼンチン', 'Slovenia': 'スロベニア',
               'Myanmar': 'ミャンマー', 'Estonia': 'エストニア', 'Colombia': 'コロンビア', 'Scotland': 'イギリス', 'Wales': 'イギリス', 'Northern Ireland': 'イギリス', 'Ireland': 'アイルランド', 'Norway': 'ノルウェー',
               'Switzerland': 'スイス', 'Portugal': 'ポルトガル', 'Czech Republic': 'チェコ', 'Slovakia': 'スロバキア', 'Hungary': 'ハンガリー', 'Romania': 'ルーマニア', 'Bulgaria': 'ブルガリア', 'Greece': 'ギリシャ',
               'Turkey': 'トルコ', 'Israel': 'イスラエル', 'South Africa': '南アフリカ', 'Cambodia': 'カンボジア', 'Laos': 'ラオス', 'Latvia': 'ラトビア', 'Belarus': 'ベラルーシ', 'Georgia': 'ジョージア',
               'Saudi Arabia': 'サウジアラビア', 'Jordan': 'ヨルダン', 'Kuwait': 'クウェート', 'Peru': 'ペルー', 'Chile': 'チリ', 'Tajikistan': 'タジキスタン', 'Azerbaijan': 'アゼルバイジャン', 'Armenia': 'アルメニア',
               'USA': 'アメリカ', 'US': 'アメリカ', 'U.S.': 'アメリカ', 'Hawaii': 'アメリカ ハワイ', 'Hawai': 'アメリカ ハワイ', 'Nevada': 'アメリカ ネバダ', 'New York': 'アメリカ ニューヨーク', 'California': 'アメリカ カリフォルニア',
               'Korea': '韓国', 'Republic of Korea': '韓国', 'UK': 'イギリス', 'United Kingdom': 'イギリス', 'UAE': 'アラブ首長国連邦', 'Turkmenistan': 'トルクメニスタン', 'Monaco': 'モナコ', 'Morocco': 'モロッコ', 'Iran': 'イラン'}

_SDLOC_NAMES = None
def _sdloc(loc):
    """海外の記録サイトの会場で、会場名と町の名前がつながったもの（「Budokan HallTokyo, Tokyo, Japan」「Verizon Wireless TheaterHouston, Texas」
    「TroccaderosGold Coast, Australia」。あちらのページの区切りの抜け。約60大会）を「Budokan Hall, Tokyo, …」に分ける。
    町の名前は、区切りの正しい会場の2つ目より後ろに出てくる名前（4字以上）だけを使う（「BankAtlantic Center」「PalaCesaroni」は分けない。作業5 36回目）"""
    global _SDLOC_NAMES
    lo = [x.strip() for x in (loc or '').split(',')]
    if not lo or not re.search(r'[a-z.)][A-Z]', lo[0]):
        return loc or ''
    if _SDLOC_NAMES is None:
        _SDLOC_NAMES = set()
        for r in read_tsv(os.path.join(DATA, 'sherdog', 'events.tsv')):
            q = [x.strip() for x in (r.get('location') or '').split(',') if x.strip()]
            if len(q) >= 2 and not re.search(r'[a-z][A-Z]', q[0]):
                _SDLOC_NAMES.update(x for x in q[1:] if len(x) >= 4 and re.match('[A-Z]', x))
        _SDLOC_NAMES = sorted(_SDLOC_NAMES, key=len, reverse=True)
    c = next((c for c in _SDLOC_NAMES if lo[0].endswith(c) and len(lo[0]) > len(c) and re.match(r'[a-z.)\d]', lo[0][-len(c) - 1])), None)
    if not c:
        return loc
    return ', '.join([lo[0][:-len(c)].strip(), c] + (lo[2:] if len(lo) > 1 and lo[1] == c else lo[1:]))


_OV_CTRY_RE = re.compile(r'^(' + '|'.join(re.escape(v) for v in sorted(set(_OV_COUNTRY.values()), key=len, reverse=True)) + r') (?=[A-Za-z0-9"\'(])')   # 海外の会場の「国 会場名」（作業5 2026-12-30）


def add_sherdog_overseas(events, bouts, fighters, site=None, today=None):
    """日本の選手の海外の総合の試合のうち、このサイトに無いものを、海外の記録サイトの選手のページ（data/sherdog/fighters.tsv の record）から
    団体「海外のMMA大会（日本の選手の試合だけ）」（overseas_mma）に自動で足す（2026-12-16・作業A 124回目。年明けからも自動で増える）。
    足すのは、国籍が日本の選手（国籍が空で、このサイトの名前に漢字・ひらがながある選手も）の、日本の外で開かれた大会の、勝敗の付いた試合（3日前まで）。
    このサイトにある大会（bout_map.tsv で結ばれている大会）の試合なら、その大会に足す。
    入れないもの：その選手が前後1日にこのサイトのほかの大会に出ているもの（突き合わせの前の、手で入れた大会の二重を防ぐ）、
    大会の場所・日付の分からないもの。大会番号は add_sherdog_only と同じ sd＋あちらの大会の番号で、全部の試合で足す団体（UFC・KSW など）の大会があればそちらを使う。"""
    today = today or datetime.date.today()
    last = (today - datetime.timedelta(days=3)).isoformat()
    sd = os.path.join(DATA, 'sherdog')
    if not os.path.exists(os.path.join(sd, 'fighters.tsv')):
        return 0, 0
    sev = {r['url']: r for r in read_tsv(os.path.join(sd, 'events.tsv'))}
    m2, o2p = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for r in read_tsv(os.path.join(sd, 'bout_map.tsv')):
        if not r['event_id'].startswith('sd') and r['event_id'] in events:
            m2[r['sd_event']][r['event_id']] += 1
            o2p[(sev.get(r['sd_event']) or {}).get('org')][events[r['event_id']].get('promotion')] += 1
    # 結んだ試合が1つだけの大会は、その団体の大会（ONE など）と分かるときだけ同じ大会とみなす（名前の似た別の試合に当たっていることがある）
    mapped, linked = {}, {(r['sd_event'], frozenset((r['f1_url'], r['f2_url']))) for r in read_tsv(os.path.join(sd, 'bout_map.tsv'))}
    # 試合番号 0（空）の結びだけの試合。前のビルドでこの段が「このサイトの大会に足した」試合（番号が空）を sherdog_match.py が番号 0 で結んだもの
    # だと、次のビルドで足さなくなって消え、次の取り込みで結びが消えてまた足される、の行ったり来たりになる（作業4 の受け箱 779。19試合）。
    # 結んだ大会（mapped）の試合なら足す側に回し、二重はいつもの busy()・seen() で防ぐ（作業5 2027-01-01 55回目）
    _lk0 = collections.defaultdict(set)
    for r in read_tsv(os.path.join(sd, 'bout_map.tsv')):
        _lk0[(r['sd_event'], frozenset((r['f1_url'], r['f2_url'])))].add(r['match_no'] in ('', '0') and not r['event_id'].startswith('sd'))
    linked0 = {k for k, v in _lk0.items() if v == {True}}
    for u, c in m2.items():
        (k, n), = c.most_common(1)
        if n >= 2 or o2p[(sev.get(u) or {}).get('org')].most_common(1)[0] == (events[k].get('promotion'), o2p[(sev.get(u) or {}).get('org')][events[k].get('promotion')]) and sum(o2p[(sev.get(u) or {}).get('org')].values()) >= 20:
            mapped[u] = k
    fmap = {r['url']: r['fighter_id'] for r in read_tsv(os.path.join(sd, 'fighter_map.tsv'))}
    nid2name = {}
    day = collections.defaultdict(set)   # 選手（番号・名前）→ このサイトで試合のある日
    pday = collections.defaultdict(set)   # 団体と選手 → その団体の大会に出た日
    pairs = collections.defaultdict(list)   # 2人の名前 → (日付, 勝った選手)
    for k, bl in bouts.items():
        d, pk = (events.get(k) or {}).get('date') or '', (events.get(k) or {}).get('promotion')
        for b in bl:
            for n in ('1', '2'):
                nm = (b.get(f'fighter{n}') or '').strip()
                if nm:
                    nid = 'n' + hashlib.md5(norm(nm).encode()).hexdigest()[:9]
                    nid2name.setdefault(nid, nm)
                    day[nid].add(d)
                    pday[pk, nid].add(d)
                if b.get(f'fighter{n}_id'):
                    day[b[f'fighter{n}_id']].add(d)
                    pday[pk, b[f'fighter{n}_id']].add(d)
            p2 = [norm(b.get(f'fighter{n}') or '') for n in ('1', '2')]
            if d and all(p2):
                pairs[frozenset(p2)].append((d, {'1': p2[0], '2': p2[1]}.get(b.get('winner'), b.get('winner') or '')))
    full = set((site or {}).get('world_promotions') or []) - {'rajadamnern_stadium'}   # 海外の大会も全部の試合で載せている団体（UFC・ONE など）

    janame = {}   # 相手の選手の住所 → 日本語版 Wikipedia の戦績表での名前

    def who(u, n):   # （選手番号, 名前）。同じ人と分かった選手ならこのサイトの名前、次に Wikipedia の戦績表での名前、ほかは英字の名前
        fid = fmap.get(u) or ''
        if fid and fighters.get(fid):
            return fid, fighters[fid]
        if fid.startswith('n') and nid2name.get(fid):
            return '', nid2name[fid]
        return '', janame.get(u) or alias(n)

    def busy(u, n, d, pk=None, span=1):   # その選手が前後1日にこのサイトのほかの大会に出ているか（団体を書けば、その団体の大会に前後 span 日のうちに）
        fid, nm = who(u, n)
        ds = set()
        for i in (fid, fmap.get(u), 'n' + hashlib.md5(norm(nm).encode()).hexdigest()[:9]):
            ds |= (pday.get((pk, i), set()) if pk else day.get(i, set())) if i else set()
        d0 = datetime.date.fromisoformat(d)
        return any((d0 + datetime.timedelta(days=k)).isoformat() in ds for k in range(-span, span + 1))

    def seen(a, c, w, d):   # 同じ2人の、勝った選手も同じ試合が前後60日にある（大会の日と放送の日の違い・出典の日付の違い）
        d0 = datetime.date.fromisoformat(d)
        return any(w2 == w and abs((datetime.date.fromisoformat(x) - d0).days) <= 60 for x, w2 in pairs.get(frozenset((norm(a), norm(c))), ()) if re.match(r'\d{4}-\d\d-\d\d$', x))
    jpf = [r for r in sorted(read_tsv(os.path.join(sd, 'fighters.tsv')), key=lambda r: r['url'])
           if r.get('nationality') == 'Japan' or not r.get('nationality') and re.search(r'[ぁ-ん一-龥]', who(r['url'], '')[1] or '')]
    # 相手の名前：日本の選手の日本語版 Wikipedia の戦績表に、同じ日（前後1日）の試合が1つだけあり、勝敗も同じとき、その相手の名前（カタカナ・漢字）を使う
    wk = collections.defaultdict(list)
    for r in wiki_rows():
        if re.match(r'\d{4}-\d\d-\d\d$', r.get('date') or '') and not re.search(r'エキシ|グラップ|柔術|アマ', r.get('section') or ''):
            wk[norm(re.sub(r'\s*[（(].*$', '', r['page']))].append((r['date'], {'○': 'win', '〇': 'win', '×': 'loss', '✕': 'loss', '△': 'draw', '－': 'nc'}.get((r.get('result') or '')[:1]), re.sub(r'\s*[（(].*$', '', (r.get('opponent') or '').replace('（英語版）', '')).strip()))
    vote = collections.defaultdict(collections.Counter)
    for r in jpf:
        ws = wk.get(norm(who(r['url'], r['name'])[1]))
        if not ws:
            continue
        rec = [x.split('|') for x in (r.get('record') or '').split('¦')]
        for p in rec:
            if len(p) >= 8 and p[2] and re.match(r'\d{4}-\d\d-\d\d$', p[0]):
                d0 = datetime.date.fromisoformat(p[0])
                near = {(d0 + datetime.timedelta(days=k)).isoformat() for k in (-1, 0, 1)}
                h = {(w[1], w[2]) for w in ws if w[0] in near}
                if len(h) == 1 and sum(1 for q in rec if q[0] in near) == 1:
                    (w1, o1), = h
                    if w1 == p[1] and re.search(r'[ァ-ヶ一-龥]', o1) and not re.search(r'不明|[&＆？?]|選手$', o1):
                        vote[p[2]][o1] += 1
    janame.update({u: c.most_common(1)[0][0] for u, c in vote.items()})
    done, new, skip = {}, collections.defaultdict(list), []
    for r in jpf:
        for x in (r.get('record') or '').split('¦'):
            p = x.split('|')
            if len(p) < 8 or p[1] not in ('win', 'loss', 'draw', 'nc') or not p[2] or not p[4]:
                continue
            d, res, ou, on, u, me, rd, tm = p[:8]
            e = sev.get(u) or {}
            loc = e.get('location') or ''
            jp = re.search(r'Japan|Nagoya|Tokyo|Osaka|Aichi|Yokohama|Fukuoka', loc)   # 「Nagoya Congress Center, Nagoya, Aichi, United States」（HEAT 28）のように国だけ間違っているものがある
            eid = 'sd' + (re.search(r'-(\d+)$', u) or [None, ''])[1]
            if not re.match(r'\d{4}-\d\d-\d\d$', d) or d > last or not loc or jp or eid == 'sd' or events.get(eid) or (u, frozenset((r['url'], ou))) in linked and not ((u, frozenset((r['url'], ou))) in linked0 and u in mapped):
                continue
            if re.search(r'Ultimate-Fighter-Season|Road-to-UFC-Japan', u):
                continue   # 番組の中のエキシビション（プロの戦績に数えない）
            key = (u, frozenset((r['url'], ou)), rd, tm)
            if key in done:
                continue
            done[key] = 1
            pf = o2p[e.get('org')].most_common(1)[0][0] if o2p.get(e.get('org')) else None
            a_, c_ = who(r['url'], r['name'])[1], who(ou, on)[1]
            if busy(r['url'], r['name'], d) or (ou in fmap and busy(ou, on, d)) or seen(a_, c_, {'win': norm(a_), 'loss': norm(c_)}.get(res, res), d) or pf in full and busy(r['url'], r['name'], d, pf, 30):
                skip.append((d, r['name'], on, u))
                continue
            b = {'event_id': eid, 'match_no': '', 'winner': {'win': '1', 'loss': '2'}.get(res, res), 'method': me, 'round': rd, 'time': tm, 'weight': '', 'note': '', 'rule': ''}
            b['fighter1_id'], b['fighter1'] = who(r['url'], r['name'])
            b['fighter2_id'], b['fighter2'] = who(ou, on)
            if u in mapped:   # このサイトにある大会に、その選手の試合だけが無い
                b['event_id'] = mapped[u]
                bouts[mapped[u]].append(b)
                print('    このサイトの大会に足した', d, b['fighter1'], on, mapped[u])
                continue
            new[u, eid, d].append(b)
    for (u, eid, d), bl in sorted(new.items(), key=lambda x: (x[0][2], x[0][1])):
        if eid in events:
            continue   # 選手のページどうしで日付の違う大会（先の日付に入れた）
        e = sev[u]
        lo = [x.strip() for x in _sdloc(e['location']).split(',') if x.strip()]
        c = _OV_COUNTRY.get(lo[-1])
        if lo[-1] == 'China' and len(lo) > 1 and lo[-2] in ('Hong Kong', 'Macau', 'Macao'):   # 「…, Kowloon, Hong Kong, China」は香港・マカオ（ボクシングと同じ。36回目）
            c, lo = {'Hong Kong': '香港'}.get(lo[-2], 'マカオ'), lo[:-1]
        # 「Wonju Gymnasium, Wonju, Gangwon, South Korea」→「韓国 Wonju Gymnasium, Wonju」
        events[eid] = {"event_id": eid, "promotion": "immaf" if re.search(r'/events/IMMAF', u) else 'overseas_mma', 'date': d,   # IMMAF はアマチュアの世界大会（site.json の amateur_promotions）
                       'name': methods.event_name(e.get('name')),
                       'venue': (c + ' ' + ', '.join(lo[:-1][:2])).strip() if c else ', '.join(lo[:2]), 'sources': '海外の記録サイト', '_loc': e['location']}
        for i, b in enumerate(bl):
            b['match_no'] = str(i + 1)
        bouts[eid].extend(bl)
    n = sum(map(len, new.values()))
    print(f'日本の選手の海外の総合の試合を海外の記録サイトから足した: {len(new)}大会 {n}試合（同じ頃にこのサイトのほかの大会に出ているので入れなかった試合 {len(skip)}）')
    for s in skip[:20]:
        print('    入れない', *s)
    return len(new), n


# 日本の選手の海外のキック・ムエタイの大会と分かる大会名（日本語版 Wikipedia の戦績表の大会名の欄）
_OK_EV = re.compile(r"GLORY[\s:]*(?:\d|OF HEROES|COLLISION|RIVALS)|IT.?S SHOWTIME(?!.*(?:JAPAN|ジャパン))|武林風|武林风|\bWLF\b|WU LIN FENG|英雄伝説|HERO LEGENDS|EM.?LEGEND|KUNLUN FIGHT(?! - Cage)|湯都論剣|中日格闘技対抗戦|国際拳王|中日拳王|洄瀾勇士|"
                    r"SUPER ?LEAGUE|FIGHT CODE|NUIT DES CHAMPION|MTGP|THAI FIGHT|MAX MUAY ?THAI|MUAY ?THAI SUPER ?CHAMP|LION FIGHT|RAJADAMNERN|RAJADUMNERN|ラジャダムナン|\bRWS\b|ルンピニ|LUMPINEE|オムノイ|ランシット|サムロン|バンコク|パタヤ|プーケット|チェンマイ|タイ国|^タイ|"
                    r"RISING SUN|PAIN (?:AND|&) G|KOMBAT FESTIVAL|LUGANO|JANUS FIGHT|COMBAT AT THE CAPITALE|KICKBOXING MONDIALE|THAIBOX|THAI KICK ?BOX|PARTOUCHE|RUMBLE OF THE KINGS|W5 GRAND|WKN |MAX FC|OKTAGON|JOURNEY FIGHT|CAKMA|MUAY THAY MAYHEM|PLANET BATTLE|"
                    r"IN SYNG|KUN KHMER|CHANG MUAY|MBK FIGHT|S-1女子バンタム級|ムエマラソン|ムエタイマラソン|RUMBLE AT THE RIDGE|PALASPORT|XPLOSION SUPER|TECH-?KREP|ITALIA VS GIAPPONE|RFA 29|LEGEND OF RAJ|BEST OF FIGHT|SPORTS EXPO|"
                    r"ミャンマー|AIR KBZ|LWC|スッグ・?(?!ウィラ|・ウィラ)|スックムエタイ|力保健|搏击|搏擊|柏龍|龍行天下|KOMA GP|X.?PLOSION|J-GIRLS KOREA|一撃ブルガリア|WORLD KINGS OF MUAY|中国散打|WORLD CHAMPIONSHI?O?P MUAY ?THAI|マレーシア|スイス|TEAM SOUWER|蛮火豹|RUMBLE 10|MTL 15|拳星時代|クンクメール|SAMURAI VS KHMER|（香港）|オーストラリア|ドイツ|ベルギー|スペイン|"
                    r"K-1.*(?:KHAN|CZECH|LATVIA|WARSAW|PATTAYA|CHINA|SEOUL|BUSAN|HAWAII|LAS VEGAS|ラスベガス|オランダ|韓国|ソウル|ハワイ|台湾|香港)|王妃|クイーンズカップ|キングス・?バースデー|KING.?S CUP|KING.?S BIRTHDAY|QUEEN.?S CUP|韓国・|アメリカ|ラスベガス|オランダ|イタリア|フランス|スイス|クロアチア|イギリス|カンボジア", re.I)
_OK_NG = re.compile(r'LETHWEI ?IN|ラウェイ ?in|後楽園|ディファ|東京|大阪|名古屋|横浜|新宿|全日本キック|新日本キック|ニュージャパン|NJKF|J-NETWORK|マーシャルアーツ日本|日本キックボクシング|RISE |KNOCK ?OUT|REBELS|HOOST|SHOOT ?BOXING|シュートボクシング|アマチュア|AMATEUR|IFMA|WMF|WAKO|エキシ|EXHIBITION|MUAY ?THAI BORAN|MUAY BORAN|BOM |GAMES|ゲームズ|ONE CHAMPIONSHIP|ONE:|ONE FRIDAY|ONE FIGHT|KROSS|IKUSA GP', re.I)
_OK_SEC = re.compile(r'総合|MMA|グラップ|柔術|空手|プロレス|レスリング|エキシ|アマ|テコン|相撲|サンボ|柔道|U-STYLE|タッグ|主な|ベアナックル|ミックス|MIX|カスタム|グローブ')
_OK_NOTJP = {'張慶軍', '崔龍洙', 'Yasubei榎本', 'セドリック・ドゥンべ', 'レイ・クーパー3世', 'ポアイ菅沼'}


def add_overseas_kick(events, bouts):
    """日本の選手の海外のキック・ムエタイの試合のうち、このサイトに無いものを、日本語版 Wikipedia の戦績表（data/sb_wiki・data/fandom_wiki）と
    英語版 Wikipedia の戦績表（data/enwiki_kick/overseas.tsv。会場の欄があるので海外と分かる。fetchers/enwiki_overseas.py）と、
    eFight・BOUTREVIEW の結果の記事（data/overseas_news/bouts.tsv。fetchers/overseas_news.py。所属もある。記事にある試合はこちらを使う）から、
    団体「海外のキック・ムエタイ大会（日本の選手の試合だけ）」（overseas_kick）に足す（2026-12-16・作業A 124回目。毎月の取り込みで自動で増える）。
    日本語版の行は、大会名で海外の大会と分かるもの（_OK_EV）か、英語版に同じ選手の同じ頃の海外の試合があるものだけ。
    その選手か相手が前後1日にこのサイトのどれかの大会に出ている試合・アマチュア・エキシビション・相手の名前の無い試合は入れない。
    ONE・ラジャダムナンスタジアムのように、このサイトに同じ日の大会（全部の試合）がある団体の試合も入れない（名前の書き方違いの二重を防ぐ）。大会番号は ovk＋日付。"""
    RES = {'○': '1', '〇': '1', '◯': '1', '勝': '1', '×': '2', '✕': '2', '●': '2', '敗': '2', '△': 'draw', '分': 'draw', 'win': '1', 'loss': '2', 'draw': 'draw', 'nc': 'nc'}
    pn = lambda t: re.sub(r'\s*[（(].*$', '', re.sub(r'（英語版）', '', t or '')).strip()
    nk = lambda t: re.sub(r'[ーｰ－・\s"“”\'’.．=＝]', '', norm(t)).lower()
    d1 = lambda d, k: (datetime.date.fromisoformat(d) + datetime.timedelta(days=k)).isoformat()

    def okd(d):
        try:
            return bool(re.match(r'\d{4}-\d\d-\d\d$', d)) and bool(datetime.date.fromisoformat(d))
        except ValueError:   # 2月30日のような書き間違い
            return False
    day, proday = collections.defaultdict(set), collections.defaultdict(set)
    for k, bl in bouts.items():
        e = events.get(k) or {}
        proday[e.get('promotion')].add(e.get('date'))
        for b in bl:
            for n in ('1', '2'):
                if b.get(f'fighter{n}'):
                    day[nk(b[f'fighter{n}'])].add(e.get('date'))
    same = {nk(r['name']): nk(r['to']) for r in read_tsv(os.path.join(DATA, 'same_person.tsv')) if r.get('name') and r.get('to')}
    grp = collections.defaultdict(set)
    for a, b in same.items():
        grp[b] |= {a, b}
    ids = lambda n: {nk(n), nk(alias(n))} | grp.get(same.get(nk(n), nk(n)), set())
    busy = lambda n, d: any(d1(d, k) in day.get(x, ()) for x in ids(n) for k in (-1, 0, 1))
    pairs = collections.defaultdict(list)
    for k, bl in bouts.items():
        for b in bl:
            x = [nk(b.get(f'fighter{n}') or '') for n in ('1', '2')]
            if all(x) and okd((events.get(k) or {}).get('date') or ''):
                pairs[frozenset(x)].append((events[k]['date'], {'1': x[0], '2': x[1]}.get(b.get('winner'), b.get('winner') or ''), ''))

    def again(x):   # 同じ2人の、勝った選手も同じ試合が、前後60日のほかの大会（別の出典）にある（出典の日付の違い。英語版 Wikipedia の月と日の入れ違いなど）
        w = {'1': nk(x['a']), '2': nk(x['b'])}.get(x['w'], x['w'])
        return any(w2 == w and sr != x['src'] and abs((datetime.date.fromisoformat(d2) - datetime.date.fromisoformat(x['d'])).days) <= 60 for d2, w2, sr in pairs.get(frozenset((nk(x['a']), nk(x['b']))), ()))
    names = {r['page']: r['name'] for r in read_tsv(os.path.join(DATA, 'enwiki_names.tsv'))}
    en = collections.defaultdict(list)
    jpn = set()
    for r in read_tsv(os.path.join(DATA, 'enwiki_kick', 'overseas.tsv')):
        a = {'Nobu Hayashi': 'ノブ・ハヤシ'}.get(r['page']) or pn(r.get('ja_title')) or names.get(r['page']) or ''   # 英語版の Nobu Hayashi の言語間リンクが別人の「堀啓」（Hiraku Hori）を指している（ノブ・ハヤシの試合が堀啓のページに入り、K-1 の大会の試合と二重になっていた。作業3 2026-12-25）
        if a:
            jpn.add(a)
        lo = [x.strip() for x in (r.get('location') or '').split(',') if x.strip()]
        c = _OV_COUNTRY.get(lo[-1]) if lo else None
        if not c or not okd(r['date']) or (r['page'], r['date']) in {('Koichi (kickboxer)', '2009-08-09'), ('Hiroki Shishido', '2003-12-16')}:   # 2008年8月9日の K-1 ハワイ大会（サイトにある）の年の書き間違い、X-PLOSION 5 は日本語版では12月14日
            continue   # 列のずれた表・国の分からないもの
        a = a or pn(r['page'])
        en[nk(a)].append(dict(r, a=a, b=pn(r.get('opponent_ja')) or html.unescape(pn(r.get('opponent'))), venue=(c + ' ' + ', '.join(lo[:-1][:2])).strip(), loc=r['location'],
                              ev=html.unescape(re.sub(r',? ?(?:(?:Quarter|Semi)[- ]?finals?|Finals?|Tournament Final)$', '', r.get('event') or '', flags=re.I)).strip(' ,-')))
    todo = []
    news = collections.defaultdict(dict)   # 選手 → 記事のある日 → 出典
    for r in read_tsv(os.path.join(DATA, 'overseas_news', 'bouts.tsv')):
        if not okd(r['date']) or r['winner'] not in ('1', '2', 'draw', 'nc'):
            continue
        ks = ids(r['fighter1']) | ids(r['fighter2'])
        if any(news[k].get(d1(r['date'], q), r['url']) != r['url'] for k in ks for q in (-1, 0, 1)):
            continue   # 同じ試合がほかの記事にもある
        for k in ks:
            news[k][r['date']] = r['url']
        ti = re.search(r'\S*(?:タイトル|王座|王者)\S*', r['title'])
        todo.append({'d': r['date'], 'a': r['fighter1'], 'b': r['fighter2'], 'w': r['winner'], 'm': r['method'], 'r': r['round'], 't': r['time'], 'ev': re.sub(r'\s+', ' ', r['event']) or r['venue'], 'venue': r['venue'],
                     'loc': r['venue'], 'title': ti[0] if ti else '', 'g1': r['gym1'], 'g2': r['gym2'], 'wt': r['title'], 'src': r['url'], 'pri': 0})
    innews = lambda n, d: any(d1(d, q) in news.get(k, ()) for k in ids(n) for q in (-1, 0, 1))
    for r in wiki_rows() + read_tsv(os.path.join(DATA, 'fandom_wiki', 'rows.tsv')):
        d, raw = r.get('date') or '', r.get('event') or ''
        ev = re.sub(r'\s*【[^】]*】\s*', ' ', raw).strip()
        a, b0 = pn(r['page']), pn(re.sub(r'^[\W_]*\s', '', r.get('opponent') or '').strip())
        if not okd(d) or a in _OK_NOTJP or not (a in jpn or re.search(r'[ぁ-ん一-龥]', a)):
            continue
        res = next((v for k, v in RES.items() if (r.get('result') or '').startswith(k)), '')
        sec, me = r.get('section') or '', r.get('method') or ''
        if not res or not b0 or re.search(r'不明|^(?:タイ|モロッコ)人|選手$|級王者$|^[？?]', b0) or _OK_SEC.search(sec) or ('ボクシング' in sec and 'キック' not in sec and 'ムエタイ' not in sec and 'シュート' not in sec) \
                or _OK_NG.search(raw) or re.search(r'一本|固め|絞め|チョーク|タップ|ロック|不戦|エキシ|試合前', me):
            continue
        near = [x for x in en.get(nk(a), ()) if abs((datetime.date.fromisoformat(x['date']) - datetime.date.fromisoformat(d)).days) <= 1]
        for x in near:
            x['ja'] = True
        if not near and not _OK_EV.search(ev or raw) or innews(a, d) or innews(b0, d):
            continue
        rd, tm = re.search(r'(\d+)R', me), re.search(r'(\d+:\d{2})', me)
        ti = re.search(r'【([^】]*(?:タイトル|王座|王者)[^】]*)】', raw)
        todo.append({'d': d, 'a': a, 'b': b0, 'w': res, 'm': re.sub(r'^時\s*', '', re.sub(r'\d+分\s*\d+R\s*(終了)?\s*|\d+R\s*(終了後?)?\s*|\d+:\d{2}秒?\s*', '', me).strip()).lstrip('+＋').replace('延長R終了 ', '延長').replace('判定（ドロー）', '引き分け').replace('ドロー', '引き分け'), 'r': rd[1] if rd else '', 't': tm[1] if tm else '',
                     'ev': ev or (near[0]['ev'] if near else '') or raw.strip('【】「」 '), 'venue': near[0]['venue'] if near else '', 'loc': near[0]['loc'] if near else '', 'title': ti[1] if ti else '', 'rule': 'ラウェイ' if re.search(r'ラウェイ|LETHWEI|KBZ|LWC|ミャンマー', raw, re.I) else 'キック',
                     'src': r.get('src') or 'https://ja.wikipedia.org/wiki/' + urllib.parse.quote(r['page'].replace(' ', '_'))})
    for xs in en.values():
        for x in xs:
            if x.get('ja') or innews(x['a'], x['date']) or not x['b'] or _OK_NG.search(x['ev']) or x['result'] not in RES or re.match(r'\d+-\d+', x['b']):
                continue
            todo.append({'d': x['date'], 'a': x['a'], 'b': x['b'], 'w': RES[x['result']], 'm': en_method(html.unescape(x['method'])), 'r': re.sub(r'\D', '', x['round']), 't': x['time'] if re.match(r'\d+:\d\d$', x['time']) else '', 'ev': x['ev'],
                         'venue': x['venue'], 'loc': x['loc'], 'title': '', 'src': 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(x['page'].replace(' ', '_'))})
    new, skip, seen = [], collections.Counter(), {}
    for x in sorted(todo, key=lambda x: (x.get('pri', 2 if 'en.wikipedia' in x['src'] else 1), x['d'], x['ev'], x['a'], x['b'])):   # 日本語版を先に
        up = x['ev'].upper()
        if busy(x['a'], x['d']) or busy(x['b'], x['d']):
            skip['ほかの大会に出ている'] += 1
        elif any(re.search(rx, up) and any(d1(x['d'], k) in proday[p] for k in (-1, 0, 1)) for rx, p in ((r'\bONE\b', 'one'), (r'RAJAD|ラジャダム|RWS', 'rajadamnern_stadium'))):
            skip['同じ日に同じ団体の大会がある'] += 1
        else:
            k = next((k for q in (0, -1, 1) for k in [(d1(x['d'], q), frozenset((nk(x['a']), nk(x['b']))))] if k in seen), None)
            if k:
                y = seen[k]
                y['src2'] = x['src']
                w = x['w'] if y['a'] == x['a'] else {'1': '2', '2': '1'}.get(x['w'], x['w'])
                if x['src'] != y['src'] and w != y['w']:
                    y['w'] = ''   # 2人の記事で勝敗が食い違う
                if x['src'] != y['src'] or (x['r'], x['t']) == (y['r'], y['t']):
                    continue
            if again(x):
                skip['同じ試合が別の日にある'] += 1
                continue
            seen[x['d'], frozenset((nk(x['a']), nk(x['b'])))] = x
            pairs[frozenset((nk(x['a']), nk(x['b'])))].append((x['d'], {'1': nk(x['a']), '2': nk(x['b'])}.get(x['w'], x['w']), x['src']))
            new.append(x)
    evs = collections.defaultdict(list)
    new.sort(key=lambda x: (x['d'], x['ev'], x['a'], x['b']))
    for x in new:
        key = nk(x['ev'])
        z = x['ev'] + ' ' + x['venue']
        key = '_rajadamnern' if re.search(r'ラジャダムナン|Ra(?:j|tch)ad[au]mn|\bRWS\b', z, re.I) else '_lumpinee' if re.search(r'ルンピニ|Lumpinee', z, re.I) else key
        g = next((g for g in evs[x['d']] if g['key'] == key or (key and g['key'] and key[0] != '_' and g['key'][0] != '_' and difflib.SequenceMatcher(None, key, g['key']).ratio() >= 0.6)), None)
        if not g:
            g = {'key': key, 'xs': []}
            evs[x['d']].append(g)
        g['xs'].append(x)
    ne = 0
    for d, gs in sorted(evs.items()):
        for i, g in enumerate(gs):
            eid = 'ovk' + d.replace('-', '') + ('' if i == 0 else chr(97 + i))
            xs = g['xs']
            events[eid] = {'event_id': eid, 'promotion': 'overseas_kick', 'date': d, 'name': re.sub(r'^(?:不明|詳細不明|大会名不明)\s*[（(]([^()（）]+)[)）]$', r'\1', methods.event_name(next((x['ev'] for x in xs if re.search(r'[ぁ-んァ-ヶ一-龥]', x['ev'])), xs[0]['ev'])) or '海外のキックの大会'),   # 「不明（イタリア）」は国の名前だけに（36回目）
                           'venue': next((x['venue'] for x in xs if x['venue']), ''), 'sources': ' '.join(sorted({s for x in xs for s in (x['src'], x.get('src2')) if s})), '_loc': next((x['loc'] for x in xs if x['loc']), '')}
            if g['key'] == '_rajadamnern' or re.search(r'ラジャダムヌン', events[eid]['name']):
                events[eid].update(venue='ラジャダムナン・スタジアム（タイ・バンコク）', _loc=events[eid]['_loc'] or 'Bangkok, Thailand')
            elif g['key'] == '_lumpinee':
                events[eid].update(venue='ルンピニー・スタジアム（タイ・バンコク）', _loc=events[eid]['_loc'] or 'Bangkok, Thailand')
            if not events[eid]['venue']:   # 会場の分からない大会は、大会名に書かれた国だけ（「力保健搏擊之夜（香港）」「タイ・パタヤ」）
                cm = re.search(r'|'.join(sorted({v.split(' ')[0] for v in _OV_COUNTRY.values()} - {'インド'}, key=len, reverse=True)), re.sub(r'タイトル|.*?対抗戦', '', events[eid]['name']))
                pl = next((v for k, v in (('Prague|Czech', 'チェコ'), (r'\bROME\b|ITALIA', 'イタリア'), ('Latvia', 'ラトビア'), ('SEOUL|BUSAN|KOREA', '韓国'), (r'\bNY\b|ラスベガス', 'アメリカ'), ('Hong Kong', '香港'), ('KUN KHMER|クンクメール', 'カンボジア'),
                                          ('KBZ|ミャンマー', 'ミャンマー'), ('洛陽|佛山|永州', '中国'), ('Thai Fight Extreme in France', 'フランス')) if re.search(k, events[eid]['name'], re.I)), '')
                events[eid]['venue'] = pl or cm[0] if cm or pl else 'タイ' if re.search(r'王妃|国王|スッグ|スック|ムエマラソン|ムエタイマラソン|オムノーイ|ランシット|サムロ|クイーンズカップ', events[eid]['name']) else ''
            ne += 1
            for j, x in enumerate(xs):
                bouts[eid].append({'event_id': eid, 'match_no': str(j + 1), 'fighter1': alias(x['a']), 'fighter2': alias(x['b']), 'fighter1_id': '', 'fighter2_id': '', 'winner': x['w'], 'method': x['m'], 'round': x['r'],
                                   'time': x['t'], 'weight': x.get('wt') or '', 'note': '', 'rule': x.get('rule') or 'キック', 'title': x['title'], 'tnote': ''})
                for n in ('1', '2'):
                    if x.get('g' + n):
                        SBGYM.append((eid, str(j + 1), bouts[eid][-1]['fighter' + n], x['g' + n]))
    print(f'日本の選手の海外のキックの試合を足した: {ne}大会 {len(new)}試合（うち eFight・BOUTREVIEW の記事から {sum(1 for x in new if x.get("pri") == 0)}。入れなかった試合 {dict(skip)}）')
    return new


def load():
    site = json.load(open(os.path.join(DATA, 'site.json'), encoding='utf-8'))
    promos = {r['promotion']: r for r in read_tsv(os.path.join(DATA, 'promotions.tsv'))}
    events = {r['event_id']: r for r in read_tsv(os.path.join(DATA, 'core', 'events.tsv'))}
    for r in events.values():
        if r.get('promotion') == 'groundimpact':
            r['promotion'] = 'jbjjf'   # グランドインパクト・デラヒーバ杯の主催は JBJJF
        r['name'] = methods.event_name(r.get('name'))
        r['sources'] = methods.clean_sources(r.get('sources'))
    bouts = collections.defaultdict(list)
    for r in read_tsv(os.path.join(DATA, 'core', 'bouts.tsv')):
        r['fighter1'], r['fighter2'] = alias(r.get('fighter1')), alias(r.get('fighter2'))
        r['winner'] = {'d': 'draw', 'n': 'nc'}.get((r.get('winner') or '').strip().lower(), (r.get('winner') or '').strip().lower())   # 「D」「NC」と書いた行も引き分け・無効試合として読む（作業B 11回目）
        r['_core'] = 1   # data/core の表の行（下の柔術の同じ試合のまとめで、同じ表の番号の違う2行〔3人の区分の決勝の再戦〕をまとめないため。作業5 42回目）
        bouts[r['event_id']].append(r)
    fighters = {r['fighter_id']: r['name'] for r in read_tsv(os.path.join(DATA, 'core', 'fighters.tsv'))}
    renamed = {}
    for r in read_tsv(os.path.join(DATA, 'names.tsv')):   # 選手名の訂正・日本語表記（出典つき）
        if r.get('fighter_id') in fighters and r.get('name'):
            fighters[r['fighter_id']] = renamed[r['fighter_id']] = r['name']

    # 自動取り込み分：同じ団体・同じ日の大会が core にあれば core を優先
    have = {(e['promotion'], e['date']) for e in events.values()}
    by_name = collections.defaultdict(list)
    for fid, n in fighters.items():
        by_name[norm(n)].append(fid)
    auto_ev = read_tsv(os.path.join(DATA, 'auto', 'events.tsv'))
    auto_b = collections.defaultdict(list)
    for r in read_tsv(os.path.join(DATA, 'auto', 'bouts.tsv')):
        r['fighter1'], r['fighter2'] = alias(r.get('fighter1')), alias(r.get('fighter2'))
        if not r.get('time'):   # 判定の試合の R・時間を見出しのルール（weight 列の「DEEPフェザー級 5分2R」など）から（99回目）
            _r, _t = dec_full_time(r.get('weight'), r.get('method'), r.get('winner'))
            if _r and str(r.get('round') or _r) == _r:
                r['round'], r['time'] = _r, _t
        auto_b[r['event_id']].append(r)
    for e in auto_ev:
        if e.get('promotion') == 'groundimpact':
            e['promotion'] = 'jbjjf'
        if (e['promotion'], e['date']) in have:
            continue
        e['name'] = methods.event_name(e.get('name'))
        e['sources'] = methods.clean_sources(e.get('sources'))
        events[e['event_id']] = e
        for b in auto_b.get(e['event_id'], []):
            for k in ('1', '2'):
                if not b.get(f'fighter{k}_id'):
                    hit = by_name.get(norm(b[f'fighter{k}']), [])
                    if len(hit) == 1:          # 同じ名前の選手が一人だけなら同一人物として結ぶ
                        b[f'fighter{k}_id'] = hit[0]
            bouts[e['event_id']].append(b)

    # JBJJF のトーナメント表の自動の取り込み（data/auto/jbjjf/、fetchers/jbjjf_auto.py。66回目）。同じ日・同じ名前の JBJJF の大会が
    # data/core にあれば（手で入れたもの）使わない
    core_jb = {(e.get('date'), norm(e.get('name'))) for e in events.values() if e.get('promotion') == 'jbjjf'}
    jb_b = collections.defaultdict(list)
    for r in read_tsv(os.path.join(DATA, 'auto', 'jbjjf', 'bouts.tsv')):
        r['fighter1'], r['fighter2'] = alias(r.get('fighter1')), alias(r.get('fighter2'))
        jb_b[r['event_id']].append(r)
    for e in read_tsv(os.path.join(DATA, 'auto', 'jbjjf', 'events.tsv')):
        if (e.get('date'), norm(e.get('name'))) in core_jb or e['event_id'] in events:
            continue
        e['sources'] = methods.clean_sources(e.get('sources'))
        events[e['event_id']] = e
        bouts[e['event_id']].extend(jb_b.get(e['event_id'], []))   # 選手番号は手で入れた柔術の試合と同じく空（同じ名前の MMA の選手に結ばない）

    # IBJJF・ASJJF（SJJJF）の日本の大会のトーナメント表の自動の取り込み（data/auto/ibjjf_bracket/・asjjf_bracket/、
    # fetchers/ibjjf_bracket.py・asjjf_bracket.py。作業G 2026-12-15）。同じ大会番号（ibjjf.com/events/N・asjjf.org/main/eventResults/N）の大会が
    # すでにあれば（手で入れたもの）、そこに試合を足す。入賞者（data/podium.tsv・BJJ MATCH LOG）は同じ日付・名前・大会番号でこの大会にまとまる
    def _ibn(u):
        m = re.search(r'ibjjf(?:db)?\.com/(?:events|ChampionshipResults)/(\d+)', u or '')
        if m:
            return 'ib#' + m.group(1)
        m = re.search(r'asjjf\.org/main/event(?:Results|Info)/(\d+)', u or '')
        return 'as#' + m.group(1) if m else None
    have_ib = {}
    for k, e in events.items():
        for u in (e.get('sources') or '').split():
            if _ibn(u):
                have_ib.setdefault(_ibn(u), k)
    for _dir in ('ibjjf_bracket', 'asjjf_bracket'):
        ib_b = collections.defaultdict(list)
        for r in read_tsv(os.path.join(DATA, 'auto', _dir, 'bouts.tsv')):
            r['fighter1'], r['fighter2'] = alias(r.get('fighter1')), alias(r.get('fighter2'))
            r['_src'] = _dir   # 下で入賞者の足りない区分を補うとき（podium_from_bouts）に使う
            ib_b[r['event_id']].append(r)
        for e in read_tsv(os.path.join(DATA, 'auto', _dir, 'events.tsv')):
            n = next((_ibn(u) for u in (e.get('sources') or '').split() if _ibn(u)), None)
            k = have_ib.get(n) if n else None
            if k:
                for b in ib_b.get(e['event_id'], []):
                    b['_oeid'], b['_ono'] = e['event_id'], str(b.get('match_no') or '').strip()   # 所属（gyms.tsv）はもとの番号で引く
                bouts[k].extend(ib_b.get(e['event_id'], []))
                continue
            if e['event_id'] in events:
                continue
            e['name'] = methods.event_name(e.get('name'))
            e['sources'] = methods.clean_sources(e.get('sources'))
            events[e['event_id']] = e
            if n:
                have_ib[n] = e['event_id']
            bouts[e['event_id']].extend(ib_b.get(e['event_id'], []))   # 選手番号は空（ほかの柔術の試合と同じ）

    _divkey = functools.lru_cache(None)(lambda w: re.sub(r'[\s　]', '', div_ja(w or '') or w or ''))
    _enl = {}
    for r in read_tsv(os.path.join(DATA, 'en_links.tsv')):
        _enl.setdefault(' '.join(sorted(re.findall(r'[a-z]+', (r.get('name_en') or '').lower()))), r.get('name_ja') or '')
    def _enk(n):   # ローマ字の名前は、分かっていれば日本語の名前に（同じ人の試合か照らすため）
        w = ' '.join(sorted(re.findall(r'[a-z]+', (n or '').lower())))
        return re.sub(r'[\s　]', '', _enl.get(w) or w or n or '') if re.search('[A-Za-z]', n or '') else re.sub(r'[\s　]', '', n or '')

    # 柔術の大会の試合レポートの記事から入れた試合（data/bjj_reports/、作り方は HANDOVER.md の「柔術の試合レポート」。作業G 2026-12-15）。
    # event_id はサイトの大会番号そのもの（入賞者から作る j…・m… の大会も、同じ団体・日付・名前で先に作っておくので、入賞者は下で同じ大会にまとまる）
    _rp = collections.defaultdict(list)
    _late = {}
    # data/auto/bullterrier_bracket は、ブルテリアの大会のトーナメント表（PDF）と公式結果から入れた試合（fetchers/bt_bracket.py）、asjjf_pdf は ASJJF の2013〜2020年の対戦表（PDF）と入賞者から入れた試合（fetchers/asjjf_pdf.py）、kok_bracket は KOK（キッズの大会）のトーナメント表（PDF）と入賞者から入れた試合（fetchers/kok_bracket.py）、data/jbjjf_old_bracket は JBJJF の2016〜2021年の大会前のトーナメント表（PDF）と入賞者から入れた試合（fetchers/jbjjf_old_bracket.py）
    for r in read_tsv(os.path.join(DATA, 'bjj_reports', 'bouts.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'bjjheroes', 'bouts.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'bullterrier_bracket', 'bouts.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'kok_bracket', 'bouts.tsv')) + read_tsv(os.path.join(DATA, 'jbjjf_old_bracket', 'bouts.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'btbrasil_local', 'bouts.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'paraestra_news', 'bouts.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'asjjf_pdf', 'bouts.tsv')):
        r['fighter1'], r['fighter2'] = alias(r.get('fighter1')), alias(r.get('fighter2'))
        _rp[r['event_id']].append(r)
    for e in read_tsv(os.path.join(DATA, 'bjj_reports', 'events.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'bjjheroes', 'events.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'bullterrier_bracket', 'events.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'kok_bracket', 'events.tsv')) + read_tsv(os.path.join(DATA, 'jbjjf_old_bracket', 'events.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'btbrasil_local', 'events.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'paraestra_news', 'events.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'asjjf_pdf', 'events.tsv')):
        k = e['event_id']
        if k.startswith(('asw', 'asg')):   # アマチュア修斗・修斗グラップリングの大会は下で読むので、そのあとに足す（作業F 2026-12-15）
            _late[k] = (e, _rp.pop(k, []))
            continue
        # 同じ大会番号の大会に公式のトーナメント表（asjjf_bracket・ibjjf_bracket）の試合がもうあるときは、その大会にまとめる。
        # 表に試合のある区分の試合は足さない（同じ試合が二重になるため。決まり手が分かっていれば、同じ2人の表の試合に写す。作業G 2026-12-15）
        n = next((_ibn(u) for u in (e.get('sources') or '').split() if _ibn(u)), None)
        k2 = have_ib.get(n) if n else None
        if k2 and k2 != k and k not in events and k2 in events:
            _dv = collections.defaultdict(list)
            for b in bouts[k2]:
                _dv[_divkey(b.get('weight'))].append(b)
            for b in _rp.pop(k, []):
                L = _dv.get(_divkey(b.get('weight')))
                if not L:
                    b['_oeid'], b['_ono'] = k, str(b.get('match_no') or '').strip()
                    bouts[k2].append(b)
                elif b.get('method'):
                    p0 = {_enk(b['fighter1']), _enk(b['fighter2'])}
                    for x in L:
                        if {_enk(x['fighter1']), _enk(x['fighter2'])} == p0 and not x.get('method'):
                            x['method'], x['round'], x['time'] = b['method'], b.get('round') or '', b.get('time') or ''
            events[k2]['sources'] = ' '.join(dict.fromkeys(((events[k2].get('sources') or '') + ' ' + (e.get('sources') or '')).split()))
            continue
        if k in events:
            events[k]['sources'] = ' '.join(dict.fromkeys(((events[k].get('sources') or '') + ' ' + (e.get('sources') or '')).split()))
        else:
            e['name'] = methods.event_name(e.get('name'))
            events[k] = e
            if not re.search(r'jbjjf\.com|asjjf\.org|ibjjf(db)?\.com|sjjif\.com|adcombat\.com', e.get('sources') or ''):
                e['_noml'] = True   # 入賞者も記事から作った大会（BJJ MATCH LOG の同じ日の別の大会とまとめない）
        bouts[k].extend(_rp.pop(k, []))

    # BJJ Metrics（bjjmetrics.com）の選手ページに残っていた IBJJF のトーナメント表の試合（勝ち負けだけ。決まり手なし）。
    # 公式の表（bjjcompsystem.com）が大会後に消えたアジア選手権2026・東日本国際2025 の分を、ユーザーの Chrome で読んだ（会話の Claude 2026-12-23）。
    # event_id はサイトの大会番号。同じ大会に同じ2人の試合がもうあれば（記事から入れた試合など）足さない
    for e in read_tsv(os.path.join(DATA, 'bjjmetrics', 'events.tsv')) + read_tsv(os.path.join(DATA, 'bjjspace', 'events.tsv')):   # 入賞者だけで、この時点ではまだ無い大会（同じ大会番号で、あとで入賞者がまとまる）
        if e['event_id'] not in events:
            e['name'] = methods.event_name(e.get('name'))
            events[e['event_id']] = e
    for r in read_tsv(os.path.join(DATA, 'bjjmetrics', 'bouts.tsv')) + read_tsv(os.path.join(DATA, 'bjjspace', 'bouts.tsv')):   # bjjspace は JJFJ の昔の大会の対戦表（bjj.space の写し。fetchers/bjjspace_merge.py。会話の Claude 2026-12-24）
        k = r['event_id']
        if k not in events:
            continue
        r['fighter1'], r['fighter2'] = alias(r.get('fighter1')), alias(r.get('fighter2'))
        p0 = {_enk(r['fighter1']), _enk(r['fighter2'])}
        if any({_enk(x.get('fighter1')), _enk(x.get('fighter2'))} == p0 for x in bouts[k]):
            continue
        bouts[k].append(r)
        src = (r.get('source') or '').split()[0] if r.get('source') else ''
        if src and src not in (events[k].get('sources') or ''):
            events[k]['sources'] = ((events[k].get('sources') or '') + ' ' + src).strip()

    # JBJJF のトーナメント表の参加2人の区分の試合（data/auto/jbjjf_small/、fetchers/jbjjf_small.py。作業G 2026-12-15）。
    # 出典に同じ【公式結果】の記事の住所がある大会に足す（同じ区分・同じ2人の試合がすでにあれば足さない）
    _bysrc = {}
    for k, e in events.items():
        for u in (e.get('sources') or '').split():
            _bysrc.setdefault(u, k)
    _sm = collections.defaultdict(list)
    for r in read_tsv(os.path.join(DATA, 'auto', 'jbjjf_small', 'bouts.tsv')):
        r['fighter1'], r['fighter2'] = alias(r.get('fighter1')), alias(r.get('fighter2'))
        _sm[r['event_id']].append(r)
    for e in read_tsv(os.path.join(DATA, 'auto', 'jbjjf_small', 'events.tsv')):
        k = next((_bysrc[u] for u in (e.get('sources') or '').split() if u in _bysrc), None)
        if not k:
            # この時点ではまだ出典に記事の住所の無い大会（入賞の段であとから住所が付く e08544 第15回全日本マスター 2021 など）は、
            # JBJJF の同じ日・同じ名前の大会が1つだけならそこに足す（13大会 30試合が出ていなかった。作業5 2026-12-31）
            _c = [k2 for k2, e2 in events.items() if e2.get('promotion') == 'jbjjf' and e2.get('date') == e.get('date') and norm(e2.get('name')) == norm(e.get('name'))]
            k = _c[0] if len(_c) == 1 else None
        if not k:
            continue
        if e['event_id'] != k:
            EVMERGED.setdefault(e['event_id'], k)   # 足さなかった試合（すでにある）の所属の行も gyms_unmatched.tsv で「まとめた大会」と分かるように（no_event が約2万2千行。作業5 2026-12-31）
        # 「(No-Gi)マスター2紫帯…」はノーギの区分（かっこを外すと道着の区分と同じ鍵になり、再戦と見て足してしまう。作業5 2026-12-31）
        _dv = lambda w: re.sub(r'[（(][^）)]*[）)]|\s', '', re.sub(r'(?i)(?:ノーギ)?[（(]\s*no-?\s*gi\s*[）)]', 'ノーギ', unicodedata.normalize('NFKC', (w or '').split('・')[0])))
        # 1つの記事に2日分（別の日・別の会場）の結果がある大会は、もう1つの日の大会にある試合も「すでにある」とみなす
        # （記事は後の日の大会の出典なので、前の日の2人・3人の区分の265試合が両方の日に入っていた。作業A 122回目）
        _sib = [k2 for k2, e2 in events.items() if e2.get('promotion') == 'jbjjf' and norm(e2.get('name')) == norm(events[k].get('name'))
                and (e2.get('date') or '')[:4] == (events[k].get('date') or '')[:4]]
        # 数で照らす：同じ区分・同じ2人が2回（3人の区分の1回戦と決勝の再戦）あるとき、すでに1試合しか無ければ足りない1試合を足す（作業8 の受け箱 659。作業5 2026-12-31）
        #   どちらがすでにあるかは勝者で照らす（すでにある試合と同じ勝者の行を先に「すでにある」とする）
        _wn = lambda b: norm(b.get('fighter1') if str(b.get('winner')) == '1' else b.get('fighter2') if str(b.get('winner')) == '2' else '')
        _have = collections.defaultdict(list)
        for k2 in {k, *_sib}:
            for b in bouts.get(k2, ()):
                _have[(_dv(b.get('weight')), frozenset((norm(b.get('fighter1')), norm(b.get('fighter2')))))].append(_wn(b))
        _byk = collections.defaultdict(list)
        for b in _sm.get(e['event_id'], []):
            _byk[(_dv(b.get('weight')), frozenset((norm(b['fighter1']), norm(b['fighter2']))))].append(b)
        _skip = set()
        for _hk, _l in _byk.items():
            _ex = list(_have.get(_hk, ()))
            if not _ex:
                continue
            _rest = []
            for b in _l:
                if _wn(b) in _ex:
                    _ex.remove(_wn(b))
                    _skip.add(id(b))
                else:
                    _rest.append(b)
            for b in _rest[:max(0, len(_rest) - max(0, len(_l) - len(_have[_hk])))]:
                _skip.add(id(b))
        for b in _sm.get(e['event_id'], []):
            if id(b) in _skip:
                continue
            b['_oeid'], b['_ono'] = e['event_id'], str(b.get('match_no') or '').strip()
            bouts[k].append(b)

    add_sherdog_only(site, events, bouts, fighters)

    # 同じ人だと資料で確かめた試合を選手につなぐ（data/links.tsv：date, name, fighter_id, source_url）
    links = {(r['date'], norm(r['name'])): r['fighter_id'] for r in read_tsv(os.path.join(DATA, 'links.tsv'))}
    if links:
        for k in bouts:
            e = events.get(k) or {}
            for b in bouts[k]:
                for n in ('1', '2'):
                    fid = links.get((e.get('date'), norm(b[f'fighter{n}'])))
                    if fid and not b.get(f'fighter{n}_id'):
                        b[f'fighter{n}_id'] = fid
                        fighters.setdefault(fid, b[f'fighter{n}'].replace('　', '').replace(' ', ''))   # 記録のない選手は新しく作る
    # 名前が変わった同じ人（data/same_person.tsv：name, to, note）。試合での名前はそのまま残し、選手ページを1つにする（ページの名前は to）
    global SAMEID
    SAMEID = {}
    grp = collections.defaultdict(set)
    _sp = [(r['name'].strip(), r['to'].strip()) for r in read_tsv(os.path.join(DATA, 'same_person.tsv')) if r.get('name') and r.get('to')]
    _spm = {norm(a).lower(): b for a, b in _sp if norm(a).lower() != norm(b).lower()}
    for a, b in _sp:   # 「A→B」「B→C」と続く行は、A も C の選手ページにする（117回目）
        seen = {norm(a).lower(), norm(b).lower()}
        while norm(a).lower() != norm(b).lower() and norm(b).lower() in _spm and norm(_spm[norm(b).lower()]).lower() not in seen:
            b = _spm[norm(b).lower()]
            seen.add(norm(b).lower())
        grp[b].update(seen)
    # 試合の選手名から試合を引く表を先に1回だけ作る（名前ごとに全試合を見直すと、何分もかかっていた）
    BYNM = collections.defaultdict(list)
    for bl in bouts.values():
        for b in bl:
            for k in ('1', '2'):
                BYNM[norm(b.get(f'fighter{k}')).lower()].append((b, k))
    for to, names in grp.items():
        ids = {b.get(f'fighter{k}_id') for n in names for b, k in BYNM.get(n, ())
               if (b.get(f'fighter{k}_id') or '').startswith('f')}
        if not ids:   # 番号付きの選手が、あとで試合に付く（海外の記録サイトの突き合わせなど）ときは、選手の一覧の名前で探す（2026-12-14）
            ids = {i for i, nm in fighters.items() if i.startswith('f') and norm(nm or '').lower() in names}
            if len(ids) != 1:
                ids = set()
        if len(ids) > 1:   # 番号の付け間違い（data/id_fixes.tsv で後から外すもの）で f… が2つあるときは、名前が to と同じ選手の番号にする
            ids = {i for i in ids if norm(fighters.get(i) or '').lower() == norm(to).lower()} or ids
        tid = next(iter(ids)) if len(ids) == 1 else 'n' + hashlib.md5(norm(to).encode()).hexdigest()[:9]
        for n in names:
            for b, k in BYNM.get(n, ()):
                if not (b.get(f'fighter{k}_id') or '').startswith('f'):
                    b[f'fighter{k}_id'] = tid
        fighters[tid] = to
        for n in names:
            SAMEID[n] = tid
    # 柔術の試合番号（マット番号つき、data/bjj_mats.tsv：date, fighter1, fighter2, label 例「MAT2-33・準々決勝」）
    mats = {}
    matseq = {}   # 同じ2人・同じ区分の行を表の順に（作業8 2026-12-31）
    matori = {}   # 同じ2人・同じ区分の行の左の選手（表の向き。作業8 2027-01-01）
    mathash = set()
    for r in read_tsv(os.path.join(DATA, 'bjj_mats.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'jbjjf', 'mats.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'ibjjf_bracket', 'mats.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'asjjf_bracket', 'mats.tsv')) + read_tsv(os.path.join(DATA, 'bjj_reports', 'mats.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'bjjheroes', 'mats.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'bullterrier_bracket', 'mats.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'kok_bracket', 'mats.tsv')) + read_tsv(os.path.join(DATA, 'jbjjf_old_bracket', 'mats.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'asjjf_pdf', 'mats.tsv')):
        k0 = (r['date'], frozenset((norm(alias(r['fighter1'])), norm(alias(r['fighter2'])))), norm((r.get('division') or '').split('・')[0]))
        no = re.match(r'MAT\d+-(\d+)', r['label'])
        nh = re.match(r'#(\d+)・(.*)$', r['label'])   # 「#12・決勝」：同じ2人が同じ区分で2回あたったとき（1回戦と決勝）、試合の番号でどちらの試合かを書く（作業5 2026-12-24）
        if nh:
            mats[k0 + (nh.group(1),)] = nh.group(2)
            mathash.add(k0)
            continue
        if r.get('event_id'):   # 大会の番号のある行（IBJJF のトーナメント表）は、その大会の試合にだけ当てる（同じ日のギとノーギの大会で区分の名前が同じ。作業8 2026-12-30）
            k0 = (r['event_id'],) + k0
        mats[k0 + (no.group(1) if no else '',)] = r['label']
        mats.setdefault(k0, r['label'])
        matseq.setdefault(k0, []).append(r['label'])
        matori.setdefault(k0, []).append((norm(alias(r['fighter1'])), r['label']))
    for k in bouts:
        e = events.get(k) or {}
        seen_k0 = {}
        for b in sorted(bouts[k], key=lambda x: int(x['match_no']) if str(x.get('match_no') or '').isdigit() else 10 ** 9):
            k0 = (e.get('date'), frozenset((norm(b['fighter1']), norm(b['fighter2']))), norm((b.get('weight') or '').split('・')[0]))
            mn = str(b.get('match_no') or '')
            b['mat'] = mats.get((k,) + k0 + (mn,)) or mats.get((k,) + k0) or mats.get(k0 + (mn,)) or mats.get(k0, '')
            # 同じ2人が同じ区分で2回あたった試合（3人の区分の1回戦と決勝の再戦など）は、上の当て方だと2試合とも最初の行の番号になる。
            # 表の行の数とこの大会の試合の数が同じなら、試合の番号の順に表の行の順で当てる（作業8 2026-12-31）
            for kk in ((k,) + k0, k0):
                seq = matseq.get(kk)
                if seq and len(seq) > 1:
                    i = seen_k0.get(kk, 0)
                    seen_k0[kk] = i + 1
                    if k0 not in mathash and i < len(seq):   # 「#12・決勝」の行で当てた区分はそのまま
                        b['_matseq'] = (kk, i)
                    break
        # 数が合うときだけ順に当てる（数が合わないときは今までどおり）
        cnt = collections.Counter(b['_matseq'][0] for b in bouts[k] if b.get('_matseq'))
        for b in bouts[k]:
            ms = b.pop('_matseq', None)
            if ms and cnt[ms[0]] == len(matseq[ms[0]]):
                b['mat'] = matseq[ms[0]][ms[1]]
        # 同じ2人が同じ区分で2回あたったのに、表にマット番号の行が1つしか無いとき（再戦の枠にマット番号が書かれていない。ASJJF・SJJIF）、
        # 上の当て方だと2試合とも同じ番号になる。表の行の左右の向きと同じ向きの試合が1つだけなら、その試合にだけ当て、もう1つは空にする
        # （作業5 の same_mat_label_from_sagyo5.tsv。as1478 の Yoshikawa vs Yanagi＝MAT12-56 は 457 だけ。作業8 2027-01-01）
        grp = collections.defaultdict(list)
        for b in bouts[k]:
            k0 = (e.get('date'), frozenset((norm(b['fighter1']), norm(b['fighter2']))), norm((b.get('weight') or '').split('・')[0]))
            if len(k0[1]) == 2 and k0 not in mathash:
                grp[k0].append(b)
        for k0, bs in grp.items():
            if len(bs) < 2:
                continue
            rows_ = matori.get((k,) + k0) or matori.get(k0) or []
            if len(rows_) != 1 or len({b.get('mat') for b in bs}) != 1 or bs[0].get('mat') != rows_[0][1]:
                continue
            same = [b for b in bs if norm(b['fighter1']) == rows_[0][0]]
            if len(same) == 1 and (k[:2] == 'as' or all(b.get('_core') for b in bs)) and len({str(b.get('match_no') or '') for b in bs}) == len(bs):
                for b in bs:
                    b['_core'] = 1   # 同じ表の番号の違う行（3人の区分の決勝の再戦）。下の柔術の同じ試合のまとめで、マット番号が空になった方をまとめない
                    if b is not same[0]:
                        b['mat'] = ''
    # 大会をまとめる前の大会番号・試合番号を覚えておく（data/gyms.tsv はまとめる前の番号で書かれていることがあるので、所属を探すときにも使う）
    for k in bouts:
        for b in bouts[k]:
            b.setdefault('_oeid', k)
            b.setdefault('_ono', str(b.get('match_no') or '').strip())
    # 大会の名前・日付・会場の訂正（data/event_fixes.tsv：event_id, field, value, source）
    _PMERGE = {}
    MERGED_TO = {}   # event_fixes.tsv の merge でまとめた大会 → まとめ先
    for r in read_tsv(os.path.join(DATA, 'event_fixes.tsv')):
        e = events.get(r.get('event_id'))
        if not e and r.get('field') == 'merge' and (r.get('value') in events or (r.get('value') or '')[:1] == 'j' == r['event_id'][:1]):   # まとめ先も j… の大会のときは、data/podium.tsv で先に作られていればまとめる（作業D 19回目）
            _PMERGE[r['event_id']] = r['value']   # 入賞者だけの大会（番号が j… で、このあと data/podium.tsv から作る大会）を、試合のある同じ大会にまとめる（作業G 2026-12-16）
            if r['event_id'][:1] not in ('j', 'm'):   # 後で作られる大会（海外の記録サイトにしか無い sd… など）は、下の「後で入った大会にも当てる」でまとめる（作業7 から・作業5 2026-12-26）
                EVFIXMISS.append(r)
        elif not e:
            EVFIXMISS.append(r)
        if e and r.get('field') in ('name', 'date', 'venue', 'promotion') and (r.get('value') or '').strip():
            if r['field'] == 'name':   # 名前を変える前の名前（下の「同じ日の大会を1つにまとめる」で残す番号を、名前の訂正で変えないため。作業15 から・作業5 2026-12-26）
                e.setdefault('_name0', e.get('name') or '')
            e[r['field']] = r['value'].strip()
        elif e and r.get('field') == 'nomerge':   # 同じ日・同じ団体の別の大会（名古屋の公武堂ファイトなど）を、下の「同じ日の大会を1つにまとめる」から外す（2026-12-08）
            e['_nomerge'] = True
        elif e and r.get('field') == 'jst':   # 日付がもう日本時間の大会（現地の未明〜朝に行われた UFC のファイトアイランドの大会など）は、日本時間に直さない（117回目）
            e['_jst'] = True
        elif e and r.get('field') == 'source':   # 手で足した試合の出典を大会の出典に足す
            for u in (r.get('value') or '').split():
                if u not in (e.get('sources') or '').split():
                    e['sources'] = ((e.get('sources') or '') + ' ' + u).strip()
        elif e and r.get('field') == 'merge' and r.get('value') in events and r['value'] != r['event_id']:
            # 同じ大会が2つに分かれて登録されているとき、試合を1つの大会にまとめる
            tgt = r['value']
            have = {frozenset((b.get('fighter1'), b.get('fighter2'))): b for b in bouts.get(tgt, [])}
            src_b = bouts.pop(r['event_id'], [])
            MERGED_TO[r['event_id']] = tgt   # data/fixes.tsv のまとめる前の大会番号の行を、まとめ先の試合に当てるため（作業5 2026-12-26）
            EVMERGED.setdefault(r['event_id'], tgt)   # bout_ids.tsv のまとめる前の大会番号の行も（main の付け直しで使う。作業5 2027-01-01）
            for b in src_b:
                d = have.get(frozenset((b.get('fighter1'), b.get('fighter2'))), b)
                d.setdefault('_from', []).append((r['event_id'], str(b.get('match_no') or '')))
            mv = [b for b in src_b if frozenset((b.get('fighter1'), b.get('fighter2'))) not in have]
            used_no = {str(b.get('match_no')) for b in bouts.get(tgt, []) if str(b.get('match_no') or '') not in ('', '0')}
            n = max([int(x) for x in used_no if x.isdigit()] + [int(b['match_no']) for b in mv if str(b.get('match_no') or '').isdigit()] or [0])
            for b in mv:
                no = str(b.get('match_no') or '')
                # 試合番号が付いていて、まとめ先と重ならないときはそのまま使う（同じ大会の別の資料なので番号は共通）
                if no in ('', '0') or no in used_no:
                    n += 1
                    b['match_no'] = n
                used_no.add(str(b['match_no']))
                b['event_id'] = tgt
                bouts.setdefault(tgt, []).append(b)
            for u in (events[r['event_id']].get('sources') or '').split():
                if u not in (events[tgt].get('sources') or '').split():
                    events[tgt]['sources'] = ((events[tgt].get('sources') or '') + ' ' + u).strip()
            events.pop(r['event_id'], None)
            _PMERGE[r['event_id']] = tgt   # 同じ番号の大会を入賞者（data/podium.tsv）から作り直さず、まとめ先に入れる（IRE vol.2 → GRACHAN30 が空の大会で残っていた。作業8 2027-01-01）
    # 会場が空の大会を補う（data/venues.tsv：event_id, promotion, date, name, venue, source_url）
    for r in read_tsv(os.path.join(DATA, 'venues.tsv')):
        e = events.get(r.get('event_id'))
        if e and not (e.get('venue') or '').strip() and (r.get('venue') or '').strip():
            e['venue'] = r['venue'].strip()
            u = (r.get('source_url') or '').strip()
            if u and u not in (e.get('sources') or '').split():
                e['sources'] = ((e.get('sources') or '') + ' ' + u).strip()
    # 大会の試合をまるごと作り直す（data/replace_bouts.tsv：取り込んだ資料の組み合わせが崩れていた大会を、公式の資料から書き直したもの）
    rep = collections.defaultdict(list)
    for r in read_tsv(os.path.join(DATA, 'replace_bouts.tsv')):
        rep[r['event_id']].append(r)
    for eid, rows in rep.items():
        if eid in events:
            # 前の試合データに付いていた選手番号は、名前が同じならそのまま使う
            old = {}
            for x in bouts.get(eid, []):
                for k in ('1', '2'):
                    if x.get(f'fighter{k}_id'):
                        old.setdefault(re.sub(r'[\s　“”"]', '', x.get(f'fighter{k}') or ''), x[f'fighter{k}_id'])
            # 前のデータは組み合わせが崩れていたので、番号の選手名（選手名簿の名前）と一致するときだけ使う
            nn = lambda n: re.sub(r'[\s　“”"]', '', n or '')
            oid = lambda n: old.get(nn(n), '') if nn(fighters.get(old.get(nn(n), ''), '')) == nn(n) else ''
            bouts[eid] = [{'event_id': eid, 'match_no': r['match_no'], 'fighter1': r['fighter1'], 'fighter2': r['fighter2'], 'fighter1_id': r.get('fighter1_id') or oid(r['fighter1']), 'fighter2_id': r.get('fighter2_id') or oid(r['fighter2']),
                           'winner': r['winner'], 'method': r['method'], 'round': r['round'], 'time': r['time'], 'weight': r['weight'], 'note': '', 'rule': ''} for r in rows]
            for u in {r['source'] for r in rows if r.get('source')}:
                if u not in (events[eid].get('sources') or '').split():
                    events[eid]['sources'] = ((events[eid].get('sources') or '') + ' ' + u).strip()
    # シュートボクシング公式の試合結果（data/shootboxing/、fetchers/shootboxing.py が毎週取り込む）。
    # 公式の大会ページの試合で、まだない試合を足し、ある試合は空いている勝敗・決まり手・R・時間・階級を埋める。所属は SBGYM に入れる
    sbn = lambda x: re.sub(r'[\s　“”"・･•.．]', '', x or '').lower()   # 「ポー．アビシット」と「ポー.アビシット」、「ソー．ウドムソン」と「ソーウドムソン」も同じ
    # 公式サイトから取り込む団体（data/<フォルダ>/events.tsv・bouts.tsv）：フォルダ, 団体キー, 新しい大会の番号の頭, 試合のルール欄, 所属を使うか
    # K-1 JAPAN GROUP 公式（fetchers/k1group.py。K-1 WGP・Krush・Krush-EX）も同じ形で取り込む（管理者の指示 2026-12-12「日本の主なキックの団体も網羅して」）
    EVFIX_SRC = [(r.get('event_id'), r.get('value') or '') for r in read_tsv(os.path.join(DATA, 'event_fixes.tsv')) if r.get('field') == 'source']
    EVFIX_SEP = {r.get('value') or '' for r in read_tsv(os.path.join(DATA, 'event_fixes.tsv')) if r.get('field') == 'separate'}
    SAMEDAY = {'k1': ('k1', 'k1_max'), 'krush': ('krush',), 'khaos': ('khaos', 'krush'),
               'ajkf': ('ajkf', 'krush')}   # 2008〜2009年の Krush は全日本キックの主催で、GBR の速報は ajkf として載せている（K-1 公式の Krush の大会にまとめる。93回目）
    # KHAOS は K-1 公式では Krush-EX の一覧にある（eFight・BOUTREVIEW の記事の KHAOS は同じ日の公式の大会にまとめる。92回目）
    BMX = ('deep', 'nexus', 'grachan', 'shooto')
    OFFLATE = ('bom', 'mh_innovation', 'mh_inno_tenkaichi', 'mh_inno_smashers', 'mh_pfc', 'mh_kos', 'mh_ma_site', 'mh_shuken', 'mh_gekitotsu', 'mh_next_level_off', 'mh_yamato', 'mh_toikatsu', 'mh_kakumei')
    for SRCDIR, PKEY, EPRE, RULE, GYMOK in (('shootboxing', 'shoot_boxing', 'sb', 'キック', True), ('ganryujima', 'ganryujima', 'gr', '', False),
                                             ('k1wgp', 'k1', 'k1g', 'キック', False), ('krush', 'krush', 'kr', 'キック', False), ('krush_ex', 'krush', 'kx', 'キック', False),
                                             # UWF系（fetchers/uwf.py。プロレス試合結果データベースの各大会の記事）。UWFルールの試合は MMA の戦績に数えない（管理者の指示 2026-12-12「これも入れて」）
                                             ('pw_uwf_1st', 'uwf_1st', 'u1', 'UWF', False), ('pw_uwf', 'uwf', 'u2', 'UWF', False), ('pw_pwfg', 'pwfg', 'fg', 'UWF', False), ('pw_uwf_inter', 'uwf_inter', 'ui', 'UWF', False),
                                             # リングス（99回目）：プロレス試合結果データベースの記事。このサイトにまだ無い日（前後1日）の大会だけ入れる（海外の記録サイトから入った MMA の大会と二重にしない）
                                             ('pw_rings', 'rings', 'rg', 'UWF', False), ('pw_kingdom_uwf', 'kingdom_uwf', 'kd', 'UWF', False),   # キングダム（1997〜1998年、UWFインターの後の団体。99回目）
                                             # RISE 公式（fetchers/rise.py。2003年の R.I.S.E. からの全大会。毎週）。所属は公式の結果ページの（ ）の中
                                             ('rise', 'rise', 'rs', 'キック', True),
                                             # KNOCK OUT 公式（fetchers/knockout.py。公式サイトにある2021年からの全大会。毎週）。所属はページに無い
                                             ('knockout', 'knockout', 'ko', 'キック', False),
                                             # NJKF 公式（fetchers/njkf.py。2009年からの試合結果の記事。毎週）。所属は記事の（ ）の中
                                             ('njkf', 'njkf', 'nj', 'キック', True),
                                             # DEEP☆KICK 公式（fetchers/deepkick.py。2009年の旗揚げからの試合結果の記事。毎週）
                                             ('deepkick', 'deep_kick', 'dk', 'キック', True),
                                             # Bigbang 公式（fetchers/bigbang.py。2010年の Bigbang1 からの結果ページ。毎週）。所属はページに無い
                                             ('bigbang', 'bigbang', 'bb', 'キック', False),
                                             # HOOST CUP 公式（fetchers/hoostcup.py。公式サイトにある2023年からの大会。毎週）
                                             ('hoostcup', 'hoost_cup', 'hc', 'キック', False),
                                             # NKB（日本キックボクシング連盟）公式（fetchers/nkb.py。公式サイトにある2019年からの大会。毎週）
                                             ('nkb', 'nkb', 'nk', 'キック', True),
                                             # ジャパンキックボクシング協会 公式（fetchers/jka.py。KICK Insist など。毎週）
                                             ('jka', 'japan_kickboxing_association', 'ja', 'キック', True),
                                             # 公式に結果の一覧が無い団体：eFight の試合結果の記事（fetchers/efight_kick.py。毎週）。KNOCK OUT・REBELS は2020年まで（2021年からは上の KNOCK OUT 公式）
                                             ('efight_majkf', 'martial_arts_japan_kickboxing_federation', 'em', 'キック', True), ('efight_rebels', 'rebels', 'er', 'キック', True),
                                             ('efight_jnetwork', 'j_network', 'ej', 'キック', True), ('efight_knockout', 'knockout', 'ek', 'キック', True),
                                             ('efight_shinnihon', 'new_japan_kickboxing', 'es', 'キック', True), ('efight_khaos', 'khaos', 'eh', 'キック', True),
                                             ('efight_wpmf', 'wpmf_japan', 'ew', 'キック', True), ('efight_nkb', 'nkb', 'en', 'キック', True),
                                             ('efight_k1koshien', 'k1_koshien', 'eg', 'キック', True), ('efight_jka', 'japan_kickboxing_association', 'ea', 'キック', True),
                                             ('efight_innovation', 'japan_kickboxing_innovation', 'ei', 'キック', True),
                                             ('efight_sb', 'shoot_boxing', 'esb', 'キック', True), ('efight_njkf', 'njkf', 'enj', 'キック', True),
                                             ('efight_jgirls', 'j_network', 'ejg', 'キック', True), ('efight_ajkf', 'ajkf', 'eaj', 'キック', True),
                                             ('efight_muaylok', 'muay_lok', 'eml', 'キック', True), ('efight_bom', 'bom', 'ebm', 'キック', True),
                                             ('efight_m1muaythai', 'm1_muaythai', 'em1', 'キック', True),
                                             # 作業E：BreakingDown（eFight の全試合結果の記事。fetchers/breakingdown.py、毎週）。見出しに MMA のある試合は MMA
                                             ('breakingdown', 'breakingdown', 'bdn', 'キック', False),
                                             # 作業E：アマチュア修斗（日本修斗協会 j-shooto.com の試合結果の記事。fetchers/ama_shooto.py、毎週）。手で入れた大会（data/core）より後の新しい大会
                                             ('ama_shooto', 'shooto_ama', 'ash', '', True),
                                             # 作業F 2026-12-15：アマチュア修斗・修斗グラップリングの1996〜2011年の公式結果（「修斗クロニクル」の大会のページ。fetchers/shooto_wiki.py、一度だけ）
                                             ('ama_shootowiki', 'shooto_ama', 'asw', '', True), ('ama_shootowikig', 'shooto_grappling', 'asg', '', True),
                                             # 作業E：アマチュアDEEP公武堂ファイト（名古屋、ns-splash.com）と KROSS×OVER のアマチュア大会（公式ブログ）。fetchers/ama_mma.py、毎週。手で入れた大会より後の新しい大会
                                             ('ama_kobudo', 'deep_ama', 'akb', '', True), ('ama_kross', 'krossxover_ama', 'akx', '', True),
                                             ('ama_ammac', 'ammac', 'aam', '', True), ('ama_koshien', 'mma_koshien', 'amk', '', True), ('ama_paraestra', 'mma_west_japan', 'pmw', '', True),   # AMMAC（アマチュアMMAコンペティション）。同じ fetchers/ama_mma.py。ama_paraestra は MMA西日本アマチュア大会（fetchers/paraestra_mma.py、121回目）
                                             # 作業E 10回目：ONE 公式の日本語の大会ページ（fetchers/one.py、毎週2回）。手で入れた大会（2026年12月11日まで）より後の新しい大会
                                             ('one', 'one', 'oc', '', False),
                                             # 作業E 10回目：公式の結果を自動で読んでいない MMA の団体：BOUTREVIEW の試合結果の記事（fetchers/boutreview_mma.py、毎週2回）。2026年12月からの新しい大会
                                             *(('bm_' + k, k, 'bm', '', True) for k in ('krossxover', 'pound_4_pound_fighting_championship', 'roots_of_martial_arts_network', 'bloom_fighting_championship', 'heat',
                                                                                         'atoys_challenge_fight', 'poundout', 'breakthrough_combat', 'tribe_tokyo_fight', 'top_tier_fighting_championship', 'defeat', 'beast', 'style_fight_challenge',
                                                                                         'outsider', 'the_ace')),   # the_ace：THE ACE（2027年1月22日の THE ACE.1 から。修斗公式の結果の一覧に無い。下の ACE の段。作業5 2027-01-02 61回目）   # outsider：THE OUTSIDER 九州大会 熊本の陣（2015-08-30。リングス公式の結果ページを保存サイトで読んで data/bm_outsider に入れた。作業1 2026-12-25）
                                             # 同じ記事から、公式から毎日入る団体（DEEP・NEXUS・GRACHAN・修斗）の大会の中のキック・グラップリングの試合（公式の取り込みは MMA の試合だけ読むので）。
                                             # 既にある大会にだけ足す。MMA の試合は空いている欄を埋めるだけで、足さない（リングネームの違いで二重にならないように）
                                             *(('bm_' + k, k, 'bm', '', True) for k in BMX),
                                             # 公式に結果の一覧が無い団体・大会：BOUTREVIEW の試合結果の記事（fetchers/boutreview_kick.py。2018年から。毎週）
                                             ('br_knockout', 'knockout', 'bko', 'キック', True), ('br_rebels', 'rebels', 'bre', 'キック', True),
                                             ('br_hoostcup', 'hoost_cup', 'bhc', 'キック', True), ('br_shinnihon', 'new_japan_kickboxing', 'bsn', 'キック', True),
                                             ('br_majkf', 'martial_arts_japan_kickboxing_federation', 'bmj', 'キック', True), ('br_jnetwork', 'j_network', 'bjn', 'キック', True),
                                             ('br_nkb', 'nkb', 'bnk', 'キック', True), ('br_jka', 'japan_kickboxing_association', 'bja', 'キック', True),
                                             ('br_innovation', 'japan_kickboxing_innovation', 'bin', 'キック', True), ('br_khaos', 'khaos', 'bkh', 'キック', True),
                                             ('br_k1koshien', 'k1_koshien', 'bkk', 'キック', True), ('br_bom', 'bom', 'bom', 'キック', True),
                                             ('br_suk', 'suk_wankingthong', 'bsk', 'キック', True), ('br_kos', 'king_of_strikers', 'bks', 'キック', True),
                                             ('br_kpkb', 'kpkb', 'bkp', 'キック', True), ('br_zennihon', 'all_japan_kickboxing_association', 'bzn', 'キック', True),
                                             ('br_muaylok', 'muay_lok', 'bml', 'キック', True), ('br_mtopen', 'muaythai_open', 'bmo', 'キック', True),
                                             ('br_shuken', 'shuken', 'bsh', 'キック', True), ('br_nknl', 'no_kick_no_life', 'bnl', 'キック', True),
                                             ('br_seiiki', 'seiiki', 'bse', 'キック', True), ('br_sbattle', 's_battle', 'bsb', 'キック', True),
                                             ('br_kodo', 'kodo', 'bkd', 'キック', True),
                                             ('br_standup', 'stand_up', 'bsu', 'キック', True),
                                             ('br_xstream', 'xstream', 'bxs', 'キック', True),
                                             ('br_mtsf', 'muaythai_super_fight', 'bmsf', 'キック', True),
                                             ('br_norainu', 'norainu_matsuri', 'bnr', 'キック', True),
                                             ('br_legion', 'legion_japan', 'blg', 'キック', True),
                                             ('br_chakuriki', 'chakuriki', 'bck', 'キック', True),
                                             ('br_strikenexus', 'strike_nexus', 'bstn', 'キック', True),
                                             ('br_shizuokakick', 'shizuoka_kick', 'bszk', 'キック', True),
                                             ('br_jcupkick', 'martial_arts_japan_kickboxing_federation', 'bjck', 'キック', True),
                                             ('br_ajkn', 'ajkn', 'bajn', 'キック', True),
                                             ('br_ibusukick', 'ibusu_kick', 'bibk', 'キック', True),
                                             ('br_oceans', 'oceans', 'boc', 'キック', True),
                                             ('br_rks', 'rks', 'brks', 'キック', True),
                                             # 古い BOUTREVIEW（1999〜2004年）のキックの大会のレポート（fetchers/boutreview_old_kick.py。一度だけ読んだもの。毎週は動かさない）。当時の「日本キック」は NKB
                                             ('bro_ajkf', 'ajkf', 'oaj', 'キック', True), ('bro_shinnihon', 'new_japan_kickboxing', 'osn', 'キック', True),
                                             ('bro_majkf', 'martial_arts_japan_kickboxing_federation', 'omj', 'キック', True), ('bro_njkf', 'njkf', 'onj', 'キック', True),
                                             ('bro_sb', 'shoot_boxing', 'osb', 'キック', True), ('bro_jnetwork', 'j_network', 'ojn', 'キック', True),
                                             ('bro_rise', 'rise', 'ors', 'キック', True), ('bro_ikusa', 'ikusa', 'oik', 'キック', True), ('bro_nkb', 'nkb', 'onk', 'キック', True),
                                             ('bro_kickunion', 'kick_union', 'oku', 'キック', True),   # BOUTREVIEW の旧 DAGEKI のレポート（1998〜1999年。fetchers/dageki_old.py、104回目）
                                             # GBR の速報の試合結果（2004〜2012年。fetchers/boutreview_old_kick.py で probe-web の履歴に残っていたページを読んだもの。毎週は動かさない）
                                             ('gbr_ajkf', 'ajkf', 'gaj', 'キック', True), ('gbr_shinnihon', 'new_japan_kickboxing', 'gsn', 'キック', True),
                                             ('gbr_majkf', 'martial_arts_japan_kickboxing_federation', 'gmj', 'キック', True), ('gbr_njkf', 'njkf', 'gnj', 'キック', True),
                                             ('gbr_jnetwork', 'j_network', 'gjn', 'キック', True), ('gbr_nkb', 'nkb', 'gnk', 'キック', True),
                                             ('gbr_sb', 'shoot_boxing', 'gsb', 'キック', True), ('gbr_rise', 'rise', 'grs', 'キック', True),
                                             ('gbr_rebels', 'rebels', 'grb', 'キック', True), ('gbr_muaylok', 'muay_lok', 'gml', 'キック', True),
                                             ('gbr_nagoyakick', 'nagoya_kick', 'gnk2', 'キック', True),
                                             ('gbr_m1muaythai', 'm1_muaythai', 'gm1', 'キック', True), ('gbr_shuken', 'shuken', 'gsk', 'キック', True), ('gbr_kos', 'king_of_strikers', 'gks', 'キック', True),
                                             # eFight の試合結果の記事のうち probe-web の履歴に残っていたもの（タグの付いていない古い記事を含む。fetchers/boutreview_old_kick.py。毎週は動かさない）
                                             ('efh_rebels', 'rebels', 'hrb', 'キック', True), ('efh_shinnihon', 'new_japan_kickboxing', 'hsn', 'キック', True),
                                             ('efh_njkf', 'njkf', 'hnj', 'キック', True), ('efh_jnetwork', 'j_network', 'hjn', 'キック', True),
                                             ('efh_majkf', 'martial_arts_japan_kickboxing_federation', 'hmj', 'キック', True), ('efh_hoostcup', 'hoost_cup', 'hhc', 'キック', True),
                                             ('efh_innovation', 'japan_kickboxing_innovation', 'hin', 'キック', True), ('efh_nkb', 'nkb', 'hnk', 'キック', True),
                                             ('efh_jka', 'japan_kickboxing_association', 'hja', 'キック', True), ('efh_knockout', 'knockout', 'hko', 'キック', True),
                                             ('efh_bom', 'bom', 'hbm', 'キック', True), ('efh_muaylok', 'muay_lok', 'hml', 'キック', True),
                                             ('efh_shuken', 'shuken', 'hsh', 'キック', True), ('efh_mtopen', 'muaythai_open', 'hmo', 'キック', True),
                                             ('efh_ajkf', 'ajkf', 'haj', 'キック', True), ('efh_khaos', 'khaos', 'hkh', 'キック', True),
                                             ('efh_wpmf', 'wpmf_japan', 'hwp', 'キック', True),
                                             # バトル・ニュースの【試合結果】の記事（fetchers/battlenews_kick.py。一度だけ読んだもの。KNOCK OUT vol.0・vol.2）
                                             ('bn_knockout', 'knockout', 'bnko', 'キック', True),
                                             # eFight の試合結果の記事（WordPress の検索 API で一覧を取ったうちまだ読んでいなかったもの。93回目、一度だけ）：Stand up・TRIBELATE（2014年）
                                             ('efh_standup', 'stand_up', 'hsu', 'キック', True), ('efh_tribelate', 'tribelate', 'htr', 'キック', True),
                                             # eFight の1試合ごとの試合結果の記事（「試合結果個別」のカテゴリ。93回目、一度だけ）を大会ごとにまとめたもの
                                             ('efs_knockout', 'knockout', 'sko', 'キック', True), ('efs_nariagari', 'nariagari', 'sna', 'キック', True),
                                             ('efs_rws', 'rws_japan', 'srw', 'キック', True), ('efs_kwc', 'kickboxing_world_cup', 'skw', 'キック', True),
                                             ('efs_msf', 'muaythai_super_fight', 'smsf', 'キック', True), ('efs_njkf', 'njkf', 'snj', 'キック', True),
                                             # 108回目：eFight のタグ「ムエタイSF」の試合結果の記事（fetchers/efight_kick.py。毎週）。Suk Wanchai MuayThai Super Fight（名古屋）
                                             ('efight_mtsf', 'muaythai_super_fight', 'emt', 'キック', True),
                                             ('efs_senjo', 'senjo', 'ssj', 'キック', True), ('efs_kspirit', 'k_spirit', 'ksp', 'キック', True),
                                             ('efs_glory', 'glory', 'sgl', 'キック', True), ('efs_rise', 'rise', 'srs', 'キック', True),
                                             ('efs_jka', 'japan_kickboxing_association', 'sja', 'キック', True), ('efs_deepkick', 'deep_kick', 'skd', 'キック', True),
                                             ('efs_mtopen', 'muaythai_open', 'smo', 'キック', True), ('efs_thaifight', 'thai_fight', 'stf', 'キック', True),
                                             ('efs_shuken', 'shuken', 'ssh', 'キック', True), ('efs_wpmf', 'wpmf_japan', 'swp', 'キック', True),
                                             ('efs_lok', 'legend_of_kickboxer', 'slk', 'キック', True), ('efs_kos', 'king_of_strikers', 'sks', 'キック', True),
                                             ('efs_nknl', 'no_kick_no_life', 'snk', 'キック', True), ('efs_rebels', 'rebels', 'srb', 'キック', True),
                                             ('efs_highspeed', 'high_speed', 'shs', 'キック', True), ('efs_fg', 'fg', 'sfg', 'キック', True),
                                             ('efs_windy', 'windy_super_fight', 'swd', 'キック', True),
                                             ('efs_kickclasico', 'kick_clasico', 'skc', 'キック', True), ('efs_doonesbest', 'do_ones_best', 'sob', 'キック', True),
                                             ('gbr_survivor', 'survivor_kick', 'gsv', 'キック', True), ('gbr_sukdaawrung', 'suk_daawrung', 'gsd', 'キック', True),
                                             ('gbr_tenku', 'tenku', 'gtk', 'キック', True), ('gbr_roots', 'kick_the_roots', 'grt', 'キック', True), ('gbr_apkf', 'apkf', 'gap', 'キック', True),
                                             ('gbr_realdeal', 'realdeal_fukuoka', 'grd', 'キック', True),
                                             ('efs_lequio', 'lequio_battle', 'slq', 'キック', True),
                                             ('gbr_fujiwara', 'fujiwara_matsuri', 'gfj', 'キック', True), ('efs_carnivorous', 'carnivorous', 'scv', 'キック', True),
                                             ('efs_mat', 'mat_muaythai', 'smt', 'キック', True), ('efs_wml', 'ukf_japan', 'swm', 'キック', True),
                                             ('efs_kbfes', 'kickboxing_fes', 'skf', 'キック', True), ('gbr_tenkaichi', 'tenkaichi_fight', 'gtn', 'キック', True),
                                             ('gbr_legend', 'legend_takarazuka', 'glg', 'キック', True),
                                             ('gbr_windy', 'windy_super_fight', 'gwd', 'キック', True),
                                             # 95回目：GBR の速報から（fetchers/gbr_add.py、一度だけ）
                                             ('gbr_bout', 'bout', 'gbo', 'キック', True), ('gbr_chakuriki', 'chakuriki', 'gck', 'キック', True),
                                             ('gbr_utsunomiya', 'utsunomiya_shukenden', 'gut', 'キック', True), ('gbr_prokick', 'japan_pro_kickboxing', 'gpk', 'キック', True),
                                             ('gbr_dragon', 'breathless_muaythai', 'gbm', 'キック', True), ('gbr_ikusa', 'ikusa', 'gik', 'キック', True),
                                             ('gbr_angels', 'new_japan_kickboxing', 'gan', 'キック', True), ('gbr_hachioji', 'hachioji_kakuto_matsuri', 'ghc', 'キック', True),
                                             ('gbr_hamako', 'suk_daawrung', 'ghm', 'キック', True), ('gbr_rideontime', 'ride_on_time', 'gro', 'キック', True),
                                             ('gbr_oraora', 'oraora_colosseum', 'goc', 'キック', True),
                                             ('gbr_legend2', 'legend_takarazuka', 'glt', 'キック', True),
                                             # 95回目：eFight の記事から（fetchers/efs_add.py、一度だけ）
                                             ('efs_bungeling', 'bungeling_bay', 'sbg', 'キック', True), ('efs_fujiwara', 'fujiwara_matsuri', 'sfj', 'キック', True),
                                             ('efs_norainu', 'norainu_matsuri', 'snr', 'キック', True), ('efs_bout', 'bout', 'sbo', 'キック', True),
                                             ('efs_hoost', 'hoost_cup', 'shc', 'キック', True), ('efs_standup', 'stand_up', 'ssu', 'キック', True),
                                             ('efs_nkb', 'nkb', 'snb', 'キック', True), ('efs_skt', 'suk_wankingthong', 'swk', 'キック', True),
                                             ('efs_bigbang', 'bigbang', 'sbb', 'キック', True), ('efs_legend', 'road_to_legend', 'sle', 'キック', True),
                                             ('efs_jambull', 'korakuen_jambull', 'sjb', 'キック', True), ('efs_ajk', 'all_japan_kickboxing_association', 'saj', 'キック', True),
                                             ('efs_zaimax', 'zaimax_muaythai', 'szm', 'キック', True),
                                             # 95回目：BOUTREVIEW の記事から（fetchers/br_add.py、一度だけ）
                                             ('br95_rws', 'rws_japan', 'b9r', 'キック', True), ('br95_minerva', 'njkf', 'b9m', 'キック', True),
                                             ('br95_innovation', 'japan_kickboxing_innovation', 'b9i', 'キック', True), ('br95_gladiator', 'gladiator_kick', 'b9g', 'キック', True),
                                             # 97回目：BOUTREVIEW の記事から（手で書いた。「A vs B／判定3-0 勝者 A」の形・【判定】の形で br_add.py が読めない記事）
                                             ('br97_kos', 'king_of_strikers', 'b7k', 'キック', True), ('br97_innovation', 'japan_kickboxing_innovation', 'b7i', 'キック', True),
                                             ('br97_bout', 'bout', 'b7b', 'キック', True), ('br97_hkf', 'hkf', 'b7h', 'キック', True), ('br97_njkf', 'njkf', 'b7n', 'キック', True),
                                             ('br97_burst', 'burst', 'b7u', 'キック', True), ('br97_janjira', 'janjira_spirit', 'b7j', 'キック', True),
                                             ('br97_ajka', 'all_japan_kickboxing_association', 'b7a', 'キック', True), ('br97_legend', 'legend_japan', 'b7l', 'キック', True),
                                             ('br97_tenkaichi', 'tenkaichi_fight', 'b7t', 'キック', True), ('br97_legion', 'legion_japan', 'b7g', 'キック', True), ('br97_kpkb', 'kpkb', 'b7p', 'キック', True), ('br97_knockout', 'knockout', 'b7o', 'キック', True),
                                             # 99回目：BOUTREVIEW の記事から（fetchers/br_add.py、一度だけ。このサイトに無かった大会・試合）
                                             ('br99_tatsujin', 'pro_karatedo_tatsujin', 'b99t', 'キック', True), ('br99_legion', 'legion_japan', 'b99g', 'キック', True),
                                             ('br99_lequio', 'lequio_battle', 'b99q', 'キック', True), ('br99_arousal', 'japan_kickboxing_association', 'b99a', 'キック', True),
                                             ('br99_majkf', 'martial_arts_japan_kickboxing_federation', 'b99m', 'キック', True), ('br99_heat', 'heat', 'b99h', 'キック', True),
                                             # BOUTREVIEW の記事の本文は「2021年2月20日（日）」だが、題名の「2022 THE FIRST」・曜日・記事の日付（2022年2月21日）から2022年2月20日（99回目）
                                             ('br99_suk', 'suk_wankingthong', 'b99s', 'キック', True),
                                             # 100回目：BOUTREVIEW の記事で、見出しに「第N試合」が無くて毎週の取り込みが読めなかったもの（fetchers/br_free.py、一度だけ）。K-1甲子園の（ ）は高校名なので所属にしない
                                             ('br100_norainu', 'norainu_matsuri', 'b100n', 'キック', True), ('br100_chakuriki', 'chakuriki', 'b100c', 'キック', True),
                                             ('br100_k1koshien', 'k1_koshien', 'b100k', 'キック', False),
                                             # 100回目：K-1 アマチュア公式の大会ページ（img.k-1.co.jp/ama/event/番号）の K-1甲子園の試合（fetchers/k1koshien.py、一度だけ。2016〜2020年。所属はページに無い）
                                             ('k1ama_koshien', 'k1_koshien', 'k1a', 'キック', False),
                                             # 113回目：K-1 アマチュア公式のトーナメント表の PDF（2021年から）の K-1甲子園と、K-1カレッジの2016〜2026年（fetchers/k1koshien_pdf.py、一度だけ）
                                             ('k1ama_bracket', 'k1_koshien', 'k1p', 'キック', False), ('k1ama_college', 'k1_college', 'k1c', 'キック', False),
                                             # 100回目：eFight の【K-1甲子園】の全試合結果の記事（fetchers/ef_koshien.py、一度だけ。2011年の東日本ラウンド）。所属は（高校/ジム）のジムだけ
                                             ('efk_koshien', 'k1_koshien', 'efk', 'キック', True),
                                             # 100回目：GBR の K-1甲子園の地区予選（fetchers/gbr_koshien.py、一度だけ。2009年6月28日 関東地区予選の特別試合・査定試合、2010年8月25日 東日本ラウンド）
                                             ('gbr_koshien', 'k1_koshien', 'gbk', 'キック', True),
                                             # 100回目：GBR の速報で、毎週の取り込みの範囲の外で抜けていた大会（fetchers/gbr_one.py、一度だけ）：RISE 61（2010年1月24日。RISE 公式の一覧に無い）、仙台キックネットワーク FIGHTING SPIRITS 2009 IN SENDAI（2009年11月23日）
                                             ('gbr100_rise', 'rise', 'g1r', 'キック', True), ('gbr100_sendai', 'sendai_kick_network', 'g1s', 'キック', True),
                                             # 103回目：GBR の速報で、どの団体の目次にも当たらず抜けていた大会（fetchers/gbr_one.py、一度だけ）：バンゲリングベイの THE SMOKER’S PARTY（2008年5月23日・7月25日・10月31日 恵比寿。チーム対抗戦。所属の欄はチーム名が先なので入れない）
                                             ('gbr103_smokers', 'bungeling_bay', 'g3s', 'キック', False),
                                             # 103回目：GBR の速報の RISE の結果ページで、RISE 公式に無い試合：R.I.S.E.53 の夜の本戦（2009年3月29日、9試合。公式の rise53 は昼の RISING ROOKIES だけ）、RISE 57 のオープニングファイト4試合、RISE 62 の第7試合（公式は空の雛形）。公式と同じ試合は書かない（名前の書き方が違って二重になるので）
                                             ('gbr103_rise', 'rise', 'g3r', 'キック', True),
                                             # 100回目：GBR の Muay Thai WINDY Super Fight の vol.1（2009年12月6日）・vol.9・vol.11（住所は _family。2分2R・47kg以下・バチバチルール・ラウンドの無い試合は入れない）
                                             ('gbr100_windy', 'windy_super_fight', 'g1w', 'キック', True),
                                             ('br97_jka', 'japan_kickboxing_association', 'b7c', 'キック', True), ('br97_nkb', 'nkb', 'b7e', 'キック', True), ('br97_bigbang', 'bigbang', 'b7f', 'キック', True), ('br97_hoostcup', 'hoost_cup', 'b7q', 'キック', True), ('br97_rise', 'rise', 'b7r', 'キック', True),
                                             # 109回目：BOUTREVIEW の KROSS×OVER の結果記事で、このサイトに無かったキックの試合（ジュニアは入れない。手で、一度だけ。/tmp の kx.py で読んだ）
                                             ('br109_kross', 'krossxover', 'b9k', 'キック', True), ('br109_heat', 'heat', 'b9h', 'キック', True),   # 109回目：BOUTREVIEW の HEAT の結果記事（キックの試合だけ）
                                             # 113回目：GBR の速報の結果ページ2,955件を全部見直し、総合が中心の大会（HEAT・GLADIATOR・DEEP・天下一など）のキックの試合と、どの取り込みにも当たらなかったキックの大会（TOUITSU・Girls SHOCK・X-TRA など）を足した（fetchers/gbr_mixed.py、一度だけ）
                                             ('gbr113_ajkf', 'ajkf', 'g1300x', 'キック', True), ('gbr113_bigbang', 'bigbang', 'g1301x', 'キック', True), ('gbr113_breathless_muaythai', 'breathless_muaythai', 'g1302x', 'キック', True), ('gbr113_buraikan', 'buraikan', 'g1303x', 'キック', True), ('gbr113_cma', 'cma', 'g1304x', 'キック', True), ('gbr113_deep', 'deep', 'g1305x', 'キック', True), ('gbr113_gcm', 'gcm', 'g1306x', 'キック', True), ('gbr113_girls_shock', 'girls_shock', 'g1307x', 'キック', True), ('gbr113_gladiator', 'gladiator', 'g1308x', 'キック', True), ('gbr113_grachan', 'grachan', 'g1309x', 'キック', True), ('gbr113_heat', 'heat', 'g1310x', 'キック', True), ('gbr113_ichigeki', 'ichigeki', 'g1311x', 'キック', True), ('gbr113_ikusa', 'ikusa', 'g1312x', 'キック', True), ('gbr113_j_network', 'j_network', 'g1313x', 'キック', True), ('gbr113_jewels', 'jewels', 'g1314x', 'キック', True), ('gbr113_k1_max', 'k1_max', 'g1315x', 'キック', True), ('gbr113_kakidamishi', 'kakidamishi', 'g1316x', 'キック', True), ('gbr113_krush', 'krush', 'g1317x', 'キック', True), ('gbr113_m1_muaythai', 'm1_muaythai', 'g1318x', 'キック', True), ('gbr113_martial_arts_japan_kickboxing_federation', 'martial_arts_japan_kickboxing_federation', 'g1319x', 'キック', True), ('gbr113_njkf', 'njkf', 'g1320x', 'キック', True), ('gbr113_no_name_heroes', 'no_name_heroes', 'g1321x', 'キック', True), ('gbr113_realdeal_fukuoka', 'realdeal_fukuoka', 'g1322x', 'キック', True), ('gbr113_shakariki', 'shakariki', 'g1323x', 'キック', True), ('gbr113_shoot_boxing', 'shoot_boxing', 'g1324x', 'キック', True), ('gbr113_team_dragon', 'team_dragon', 'g1325x', 'キック', True), ('gbr113_tenkaichi_fight', 'tenkaichi_fight', 'g1326x', 'キック', True), ('gbr113_touitsu', 'touitsu', 'g1327x', 'キック', True), ('gbr113_trial', 'trial', 'g1328x', 'キック', True), ('gbr113_wko_wild', 'wko_wild', 'g1329x', 'キック', True), ('gbr113_wolf_revolution', 'wolf_revolution', 'g1330x', 'キック', True), ('gbr113_x_tra', 'x_tra', 'g1331x', 'キック', True), ('gbr113_yuuseikai', 'yuuseikai', 'g1332x', 'キック', True),
                                             # 113回目：同じく eFight の試合結果の記事約8,500本を見直して足したもの（fetchers/efight_mixed.py、一度だけ）
                                             ('eft113_accel', 'accel', 'e1300x', 'キック', True), ('eft113_k1_max', 'k1_max', 'e1333x', 'キック', True), ('eft113_dream', 'dream', 'e1334x', 'キック', True), ('eft113_bom', 'bom', 'e1301x', 'キック', True), ('eft113_bout', 'bout', 'e1302x', 'キック', True), ('eft113_brave_core', 'brave_core', 'e1303x', 'キック', True), ('eft113_deep', 'deep', 'e1304x', 'キック', True), ('eft113_demolition_xtreme_fighting_championship', 'demolition_xtreme_fighting_championship', 'e1305x', 'キック', True), ('eft113_fujiwara_matsuri', 'fujiwara_matsuri', 'e1306x', 'キック', True), ('eft113_gladiator', 'gladiator', 'e1307x', 'キック', True), ('eft113_grachan', 'grachan', 'e1308x', 'キック', True), ('eft113_heat', 'heat', 'e1309x', 'キック', True), ('eft113_hoost_cup', 'hoost_cup', 'e1310x', 'キック', True), ('eft113_its_showtime_japan', 'its_showtime_japan', 'e1311x', 'キック', True), ('eft113_j_network', 'j_network', 'e1312x', 'キック', True), ('eft113_k_spirit', 'k_spirit', 'e1313x', 'キック', True), ('eft113_kakidamishi', 'kakidamishi', 'e1314x', 'キック', True), ('eft113_king_charity', 'king_charity', 'e1315x', 'キック', True), ('eft113_krossxover', 'krossxover', 'e1316x', 'キック', True), ('eft113_krush', 'krush', 'e1317x', 'キック', True), ('eft113_legend_takarazuka', 'legend_takarazuka', 'e1318x', 'キック', True), ('eft113_lequio_battle', 'lequio_battle', 'e1319x', 'キック', True), ('eft113_m1_muaythai', 'm1_muaythai', 'e1320x', 'キック', True), ('eft113_martial_arts_expo', 'martial_arts_expo', 'e1321x', 'キック', True), ('eft113_expo_mma', 'martial_arts_expo', 'e1335x', '', True), ('eft113_max_muaythai', 'max_muaythai', 'e1322x', 'キック', True), ('eft113_new_japan_kickboxing', 'new_japan_kickboxing', 'e1323x', 'キック', True), ('eft113_njkf', 'njkf', 'e1324x', 'キック', True), ('eft113_rebels', 'rebels', 'e1325x', 'キック', True), ('eft113_road_to_legend', 'road_to_legend', 'e1326x', 'キック', True), ('eft113_shuken', 'shuken', 'e1327x', 'キック', True), ('eft113_striker_kansai', 'striker_kansai', 'e1328x', 'キック', True), ('eft113_suk_muaythailand', 'suk_muaythailand', 'e1329x', 'キック', True), ('eft113_tenkaichi_fight', 'tenkaichi_fight', 'e1330x', 'キック', True), ('eft113_tribelate', 'tribelate', 'e1331x', 'キック', True), ('eft113_wpmf_japan', 'wpmf_japan', 'e1332x', 'キック', True),
                                             # 113回目：同じく BOUTREVIEW の結果・レポートのページ約4,500本を見直して足したもの（fetchers/boutreview_mixed.py、一度だけ）
                                             ('brt113_ajkf', 'ajkf', 'b1300x', 'キック', True), ('brt113_apkf', 'apkf', 'b1301x', 'キック', True), ('brt113_atoys_challenge_fight', 'atoys_challenge_fight', 'b1302x', 'キック', True), ('brt113_deep', 'deep', 'b1303x', 'キック', True), ('brt113_fujiwara_matsuri', 'fujiwara_matsuri', 'b1304x', 'キック', True), ('brt113_girls_shock', 'girls_shock', 'b1305x', 'キック', True), ('brt113_ikusa', 'ikusa', 'b1306x', 'キック', True), ('brt113_j_network', 'j_network', 'b1307x', 'キック', True), ('brt113_kakutogi_no_saiten', 'kakutogi_no_saiten', 'b1308x', 'キック', True), ('brt113_knockout', 'knockout', 'b1309x', 'キック', True), ('brt113_krossxover', 'krossxover', 'b1310x', 'キック', True), ('brt113_martial_arts_japan_kickboxing_federation', 'martial_arts_japan_kickboxing_federation', 'b1311x', 'キック', True), ('brt113_new_japan_kickboxing', 'new_japan_kickboxing', 'b1312x', 'キック', True), ('brt113_nexus', 'nexus', 'b1313x', 'キック', True), ('brt113_njkf', 'njkf', 'b1314x', 'キック', True), ('brt113_nkb', 'nkb', 'b1315x', 'キック', True), ('brt113_powergate', 'powergate', 'b1316x', 'キック', True), ('brt113_realdeal_fukuoka', 'realdeal_fukuoka', 'b1317x', 'キック', True), ('brt113_tenkaichi_fight', 'tenkaichi_fight', 'b1319x', 'キック', True), ('brt113_trial', 'trial', 'b1320x', 'キック', True), ('brt113_wolf_revolution', 'wolf_revolution', 'b1321x', 'キック', True),
                                             # 113回目：女子格闘技の記録サイト「Gloved Girl's Square」の1998〜2014年の試合結果から足した女子のキックの試合（fetchers/ggs_women.py、一度だけ）
                                             ('ggs113_accel', 'accel', 'w1300x', 'キック', True), ('ggs113_ajkf', 'ajkf', 'w1301x', 'キック', True), ('ggs113_apkf', 'apkf', 'w1302x', 'キック', True), ('ggs113_atoys_challenge_fight', 'atoys_challenge_fight', 'w1303x', 'キック', True), ('ggs113_battle_code', 'battle_code', 'w1304x', 'キック', True), ('ggs113_bigbang', 'bigbang', 'w1305x', 'キック', True), ('ggs113_brave_core', 'brave_core', 'w1306x', 'キック', True), ('ggs113_brave_fight', 'brave_fight', 'w1307x', 'キック', True), ('ggs113_chakuriki', 'chakuriki', 'w1308x', 'キック', True), ('ggs113_deep', 'deep', 'w1309x', 'キック', True), ('ggs113_dramatic_night', 'dramatic_night', 'w1310x', 'キック', True), ('ggs113_fujiwara_matsuri', 'fujiwara_matsuri', 'w1311x', 'キック', True), ('ggs113_girls_shock', 'girls_shock', 'w1312x', 'キック', True), ('ggs113_gladiator', 'gladiator', 'w1313x', 'キック', True), ('ggs113_j_network', 'j_network', 'w1314x', 'キック', True), ('ggs113_japan_kickboxing_innovation', 'japan_kickboxing_innovation', 'w1315x', 'キック', True), ('ggs113_jd', 'jd', 'w1316x', 'キック', True), ('ggs113_jewels', 'jewels', 'w1317x', 'キック', True), ('ggs113_kakidamishi', 'kakidamishi', 'w1318x', 'キック', True), ('ggs113_kakumei', 'kakumei', 'w1319x', 'キック', True), ('ggs113_king_exceed', 'king_exceed', 'w1320x', 'キック', True), ('ggs113_king_of_strikers', 'king_of_strikers', 'w1321x', 'キック', True), ('ggs113_m1_muaythai', 'm1_muaythai', 'w1322x', 'キック', True), ('ggs113_mahoroba', 'mahoroba', 'w1323x', 'キック', True), ('ggs113_martial_arts_japan_kickboxing_federation', 'martial_arts_japan_kickboxing_federation', 'w1324x', 'キック', True), ('ggs113_muay_yoko', 'muay_yoko', 'w1325x', 'キック', True), ('ggs113_nagoya_kick', 'nagoya_kick', 'w1326x', 'キック', True), ('ggs113_new_japan_kickboxing', 'new_japan_kickboxing', 'w1327x', 'キック', True), ('ggs113_njkf', 'njkf', 'w1328x', 'キック', True), ('ggs113_no_name_heroes', 'no_name_heroes', 'w1329x', 'キック', True), ('ggs113_realdeal_fukuoka', 'realdeal_fukuoka', 'w1330x', 'キック', True), ('ggs113_rebels', 'rebels', 'w1331x', 'キック', True), ('ggs113_ricegate', 'ricegate', 'w1332x', 'キック', True), ('ggs113_sendai_aoba', 'sendai_aoba', 'w1333x', 'キック', True), ('ggs113_shoot_boxing', 'shoot_boxing', 'w1334x', 'キック', True), ('ggs113_trial', 'trial', 'w1335x', 'キック', True), ('ggs113_versus_speed', 'versus_speed', 'w1336x', 'キック', True), ('ggs113_windy_super_fight', 'windy_super_fight', 'w1337x', 'キック', True), ('ggs113_wolf_revolution', 'wolf_revolution', 'w1338x', 'キック', True), ('ggs113_wpmf_japan', 'wpmf_japan', 'w1339x', 'キック', True),
                                             # 104回目：デジタル鹿砦社通信（堀田春樹さんの観戦記、2014年〜）の全試合結果（fetchers/rokusaisha.py・roku_add.py、一度だけ）。同じ日の同じ団体の大会にまとめ、無い試合だけ足す
                                             ('roku_njkf', 'njkf', 'rkn', 'キック', True), ('roku_mto', 'muaythai_open', 'rkm', 'キック', True),
                                             ('roku_shinnihon', 'new_japan_kickboxing', 'rks', 'キック', True), ('roku_ajka', 'all_japan_kickboxing_association', 'rka', 'キック', True),
                                             ('roku_nkb', 'nkb', 'rke', 'キック', True), ('roku_jka', 'japan_kickboxing_association', 'rkj', 'キック', True),
                                             ('roku_wpmf', 'wpmf_japan', 'rkw', 'キック', True), ('roku_nknl', 'no_kick_no_life', 'rkl', 'キック', True), ('roku_chiba', 'chiba_kick', 'rkc', 'キック', True),
                                             # 106回目：古い BOUTREVIEW の data/reports05（2005〜2008年）のうち、GBR の速報などから入った大会がある日のレポート（104回目の2の残り①）。
                                             # 一番後に読むので、その日の同じ団体の大会にまとめて無い試合だけ足す（大会番号は変わらない）。fetchers/boutreview_old_kick.py で読んだもの
                                             ('br_r05_ajkf', 'ajkf', 'r5a', 'キック', True), ('br_r05_shinnihon', 'new_japan_kickboxing', 'r5s', 'キック', True),
                                             ('br_r05_majkf', 'martial_arts_japan_kickboxing_federation', 'r5m', 'キック', True), ('br_r05_njkf', 'njkf', 'r5n', 'キック', True),
                                             ('br_r05_jnetwork', 'j_network', 'r5j', 'キック', True), ('br_r05_rise', 'rise', 'r5r', 'キック', True), ('br_r05_nkb', 'nkb', 'r5k', 'キック', True),
                                             # 108回目：BOUTREVIEW の試合結果の記事（fetchers/boutreview_kick.py。毎週）に足した団体。前に一度だけ入れた大会（b7b・b7h・b99t・b95g など）より後に読むので、
                                             # 同じ日の大会があればそこに無い試合だけ足す（大会番号は変わらない）
                                             ('br_bout', 'bout', 'bbo', 'キック', True), ('br_tenkaichi', 'tenkaichi_fight', 'btk', 'キック', True),
                                             # 111回目：eFight の KING OF STRIKERS Round 13（2013年12月1日）の記事（手で一度だけ。第4試合の「延長R判定2-1」は読めないので手で足した）
                                             ('ef111_kos', 'king_of_strikers', 'e1k', 'キック', True),
                                             # 111回目：eFight の試合結果の記事の一覧（8,586本）を【】の団体名とこのサイトの大会で照らして見つけた、このサイトに無かった大会（手で一度だけ）。
                                             # レジェンド（宝塚）は空手の試合が混ざるので、見出しにシュートボクシング・キックボクシングとある試合だけ
                                             ('ef111_wpmf', 'wpmf_japan', 'e1w', 'キック', True), ('ef111_shuken', 'shuken', 'e1s', 'キック', True),
                                             ('ef111_bom', 'bom', 'e1b', 'キック', True), ('ef111_bout', 'bout', 'e1o', 'キック', True),
                                             # 111回目：BOUTREVIEW の試合結果の記事の一覧と大会名で照らして見つけた、このサイトに無かった大会（手で一度だけ。セミプロ・おやじバトルの試合は入れない）
                                             ('br111_ibusu', 'ibusu_kick', 'b1i', 'キック', True), ('br111_tatsujin', 'pro_karatedo_tatsujin', 'b1t', 'キック', True),
                                             ('br111_bigbang', 'bigbang', 'b1g', 'キック', True), ('br111_wclutch', 'w_clutch', 'b1w', 'キック', True),
                                             ('br111_njkf', 'njkf', 'b1n', 'キック', True), ('br111_musashi', 'musashi_rock_festival', 'b1m', 'キック', True),
                                             ('br111_kspirit', 'k_spirit', 'b1k', 'キック', True), ('br111_crazyking', 'crazy_king', 'b1c', 'キック', True),
                                             ('br111_rks', 'rks', 'b1r', 'キック', True), ('br111_border', 'japan_kickboxing_innovation', 'b1b', 'キック', True),
                                             ('br111_wmc', 'wmc_japan', 'b1x', 'キック', True),
                                             # 111回目：eFight の記事から（手で一度だけ）。大和（福岡）の子どもの試合（90秒・-55kg 以下・ジュニア）と聖域のチャレンジマッチ（アマチュア）は入れない
                                             ('ef111_yamato', 'yamato_fukuoka', 'e1y', 'キック', True), ('ef111_kakumei', 'martial_arts_japan_kickboxing_federation', 'e1m', 'キック', True),
                                             ('ef111_seiiki', 'seiiki', 'e1z', 'キック', True),
                                             ('ef111_tenkaichi', 'tenkaichi_fight', 'e1t', 'キック', True),   # TENKAICHI（群馬）2014年11月30日・2015年3月15日。アマチュアの試合（見出しに TENKAICHI・INNOVATION の無いもの）は入れない
                                             ('ef111_tnt', 'tnt_kick', 'e1n', 'キック', True), ('ef111_sfc', 'sfc_shonan', 'e1f', 'キック', True),   # オヤジ・アマ・グラップリングの試合は入れない
                                             ('ef111_toyota', 'toyota_superchamp', 'e1h', 'キック', True),
                                             # 112回目：eFight の記事から（手で一度だけ）。GO-1 spirits（2014年7月20日、田頭道場主催。1本の記事の第1部・第2部を1大会にまとめ、第2部は試合番号に8を足した。見出しの無いオープニングファイトは入れない）、
                                             # BRIDGE（名古屋、アマチュア大会）の中のプロの試合だけ（2014年10月12日 第17・18試合、2017年10月8日 第27試合）
                                             ('ef112_go1', 'go1_spirits', 'e2g', 'キック', True), ('ef112_bridge', 'bridge_nagoya', 'e2b', 'キック', True),
                                             ('ef111_legend', 'legend_takarazuka', 'e1l', 'キック', True), ('br_hkf', 'hkf', 'bhk', 'キック', True),
                                             ('br_tatsujin', 'pro_karatedo_tatsujin', 'btj', 'キック', True), ('br_gladiatorkick', 'gladiator_kick', 'bgk', 'キック', True),
                                             ('br_burst', 'burst', 'bbu', 'キック', True), ('br_kbfes', 'kickboxing_fes', 'bkf', 'キック', True),
                                             # 109回目：BOUTREVIEW の記事から（fetchers/boutreview_kick.py の PROMOS の109回目の行）
                                             ('br_rws', 'rws_japan', 'brw', 'キック', True), ('br_zaimax', 'zaimax_muaythai', 'bzx', 'キック', True), ('br_jambull', 'korakuen_jambull', 'bjb', 'キック', True),
                                             ('br_newgate', 'new_gate_kick', 'bng', 'キック', True), ('br_twofc', 'twofc', 'btf', 'キック', True), ('br_yamato', 'yamato_fukuoka', 'bym', 'キック', True),
                                             ('br_gaina', 'gaina_damashii', 'bgn', 'キック', True), ('br_prince', 'prince_revolution', 'bpr', 'キック', True), ('br_xfight', 'x_fight', 'bxf', 'キック', True),
                                             # 108回目：eFight のタグ（fetchers/efight_kick.py。毎週）に足した団体。同じく一番後に読む
                                             ('efight_jambull', 'korakuen_jambull', 'ejb', 'キック', True), ('efight_goat', 'kickboxing_fes', 'egt', 'キック', True),
                                             ('efight_burst', 'burst', 'ebu', 'キック', True),
                                             ('efight_tenkaichi', 'tenkaichi_fight', 'etk', 'キック', True), ('efight_bout1', 'bout', 'eba', 'キック', True), ('efight_bout2', 'bout', 'ebt', 'キック', True),
                                             ('efight_zone', 'zone_kick', 'ezn', 'キック', True), ('efight_nknl', 'no_kick_no_life', 'enl', 'キック', True),
                                             ('efight_sbattle', 's_battle', 'esbt', 'キック', True), ('efight_mone', 'wpmf_japan', 'emo', 'キック', True),
                                             ('efight_standup', 'stand_up', 'esu', 'キック', True), ('efight_suk', 'suk_wankingthong', 'esk', 'キック', True),
                                             ('efight_chakuriki', 'chakuriki', 'eck', 'キック', True), ('efight_norainu', 'norainu_matsuri', 'enr', 'キック', True),
                                             ('efight_bungeling', 'bungeling_bay', 'ebg', 'キック', True), ('efight_tribelate', 'tribelate', 'etr', 'キック', True),
                                             ('efight_oraora', 'oraora_colosseum', 'eoc', 'キック', True), ('efight_apkf', 'apkf', 'eap', 'キック', True),
                                             ('efight_blade', 'bigbang', 'ebl', 'キック', True),
                                             # AROUSAL（茨城・しもつま。INNOVATION の大会。AROUSAL-11 は ジャパンキック公式にあるので data/exclude.tsv で外す）
                                             ('efight_arousal', 'japan_kickboxing_innovation', 'ear', 'キック', True), ('efight_legend', 'legend_japan', 'elg', 'キック', True),
                                             # 作業E 11回目：週刊ファイト（miruhon.net）の2012〜2016年・2023〜2026年の結果の記事から、このサイトに無かった大会・試合（一度だけ。
                                             # bouts.tsv の rule の列がルール。「MMA」は総合）。一番後に読むので、同じ日の同じ団体の大会があればそこに無い試合だけ足す
                                             ('mh_bigbang', 'bigbang', 'mha', 'キック', True), ('mh_buyuden', 'buyuden', 'mhb', 'キック', True), ('mh_chakuriki', 'chakuriki', 'mhc', 'キック', True), ('mh_dmc_deaf', 'dmc_deaf', 'mhd', 'キック', True), ('mh_gladiator', 'gladiator', 'mhe', 'キック', True), ('mh_impact_japan', 'impact_japan', 'mhf', 'キック', True), ('mh_japan_muaythai_support', 'japan_muaythai_support', 'mhg', 'キック', True), ('mh_kjc_junior', 'kjc_junior', 'mhh', 'キック', True), ('mh_la_gym_japan', 'la_gym_japan', 'mhi', 'キック', True), ('mh_martial_arts_japan_kickboxing_federation', 'martial_arts_japan_kickboxing_federation', 'mhj', 'キック', True), ('mh_next_japan', 'next_japan', 'mhk', 'キック', True), ('mh_oobakamono', 'oobakamono', 'mhl', 'キック', True), ('mh_oraora_colosseum', 'oraora_colosseum', 'mhm', 'キック', True), ('mh_pro_karatedo_tatsujin', 'pro_karatedo_tatsujin', 'mhn', 'キック', True), ('mh_rising_on_fighting_championship', 'rising_on_fighting_championship', 'mho', 'キック', True), ('mh_rks', 'rks', 'mhp', 'キック', True), ('mh_senjo', 'senjo', 'mhq', 'キック', True), ('mh_striker_kansai', 'striker_kansai', 'mhr', 'キック', True), ('mh_suk_wankingthong', 'suk_wankingthong', 'mhs', 'キック', True), ('mh_tenkaichi_fight', 'tenkaichi_fight', 'mht', 'キック', True), ('mh_ukf_japan', 'ukf_japan', 'mhu', 'キック', True), ('mh_windy_super_fight', 'windy_super_fight', 'mhv', 'キック', True),
                                             # 2回目に足した団体（大会番号が変わらないように、上の文字は変えない）
                                             ('mh_apkf', 'apkf', 'mhw', 'キック', True), ('mh_atoys_challenge_fight', 'atoys_challenge_fight', 'mhx', 'キック', True), ('mh_chiba_kick_ama', 'chiba_kick_ama', 'mhy', 'キック', True), ('mh_cross_hokuriku', 'cross_hokuriku', 'mhz', 'キック', True), ('mh_deep_jewels_ama', 'deep_jewels_ama', 'mh2a', 'キック', True), ('mh_ganryujima', 'ganryujima', 'mh2b', 'キック', True), ('mh_grachan_ama', 'grachan_ama', 'mh2c', 'キック', True), ('mh_hatashiai', 'hatashiai', 'mh2d', 'キック', True), ('mh_king_charity', 'king_charity', 'mh2e', 'キック', True), ('mh_lequio_battle', 'lequio_battle', 'mh2f', 'キック', True), ('mh_next_level_kick', 'next_level_kick', 'mh2g', 'キック', True), ('mh_nexus_ama', 'nexus_ama', 'mh2h', 'キック', True), ('mh_njkf', 'njkf', 'mh2i', 'キック', True), ('mh_no_name_heroes', 'no_name_heroes', 'mh2j', 'キック', True), ('mh_rise_ama', 'rise_ama', 'mh2k', 'キック', True), ('mh_seikendo', 'seikendo', 'mh2l', 'キック', True), ('mh_the_ring_nagasaki', 'the_ring_nagasaki', 'mh2m', 'キック', True), ('mh_tribelate', 'tribelate', 'mh2n', 'キック', True), ('mh_twofc', 'twofc', 'mh2o', 'キック', True),
                                             # 3回目（前からある大会に、オープニングファイトなどの抜けた試合を足す）
                                             ('mh_beast', 'beast', 'mh2p', 'キック', True), ('mh_deep', 'deep', 'mh2q', 'キック', True), ('mh_grachan', 'grachan', 'mh2r', 'キック', True), ('mh_heat', 'heat', 'mh2s', 'キック', True), ('mh_hkf', 'hkf', 'mh2t', 'キック', True), ('mh_japan_kickboxing_association', 'japan_kickboxing_association', 'mh2u', 'キック', True), ('mh_krossxover', 'krossxover', 'mh2v', 'キック', True), ('mh_legion_japan', 'legion_japan', 'mh2w', 'キック', True), ('mh_m1_muaythai', 'm1_muaythai', 'mh2x', 'キック', True), ('mh_martial_type_jet', 'martial_type_jet', 'mh2y', 'キック', True), ('mh_muaythai_super_fight', 'muaythai_super_fight', 'mh2z', 'キック', True), ('mh_new_gate_kick', 'new_gate_kick', 'mh3a', 'キック', True), ('mh_nexus', 'nexus', 'mh3b', 'キック', True), ('mh_shuken', 'shuken', 'mh3c', 'キック', True), ('mh_tnt_kick', 'tnt_kick', 'mh3d', 'キック', True), ('mh_new_japan_kickboxing', 'new_japan_kickboxing', 'mh3e', 'キック', True),
                                             ('mh_kingdom', 'kingdom', 'mh3f', 'キック', True), ('mh_knockout', 'knockout', 'mh3g', 'キック', True), ('mh_kodo', 'kodo', 'mh3h', 'キック', True), ('mh_king_of_kings_tochigi', 'king_of_kings_tochigi', 'mh3i', 'キック', True), ('mh_japan_kickboxing_innovation', 'japan_kickboxing_innovation', 'mh3j', 'キック', True), ('mh_legend_japan', 'legend_japan', 'mh3k', 'キック', True),
                                             # 13回目：レキオバトル名護の公式ブログの全大会（fetchers/lequio.py、毎週）、ULTIMATE（広島、2026年5月の旗揚げ）、ムエタイオープン52、2022年の岡山の SCF、BOUTREVIEW の記事全部（3,797本）と試合ごとに比べて抜けていた試合
                                             ('mh_lequio_official', 'lequio_battle', 'mh3l', 'キック', True), ('mh_ultimate_hiroshima', 'ultimate_hiroshima', 'mh3m', 'キック', True), ('mh_muaythai_open', 'muaythai_open', 'mh3n', 'キック', True), ('mh_slope_cage_fight', 'slope_cage_fight', 'mh3o', 'キック', True), ('mh_yamato_fukuoka', 'yamato_fukuoka', 'mh3p', 'キック', True), ('mh_ajkn', 'ajkn', 'mh3q', 'キック', True), ('mh_crazy_king', 'crazy_king', 'mh3r', 'キック', True), ('mh_hope_aichi', 'hope_aichi', 'mh3s', 'キック', True), ('mh_freedom_oz', 'freedom_oz', 'mh3t', 'キック', True), ('mh_mma_koshien', 'mma_koshien', 'mh3u', 'キック', True), ('mh_kengun_originals', 'kengun_originals', 'mh3v', 'キック', True),
                                             ('mh_next_level_br', 'next_level_kick', 'mh3w', 'キック', True), ('mh_all_box_world', 'all_box_world', 'mh3x', 'キック', True), ('mh_w_clutch', 'w_clutch', 'mh3y', 'キック', True), ('mh_eruption', 'eruption', 'mh3z', 'キック', True), ('mh_rise_ama_br', 'rise_ama', 'mh4a', 'キック', True), ('mh_akc', 'akc_kick', 'mh4b', 'キック', True), ('mh_njkf_br', 'njkf', 'mh4c', 'キック', True), ('mh_fighting_agent_war', 'fighting_agent_war', 'mh4d', 'キック', True), ('mh_krossxover_br', 'krossxover', 'mh4e', 'キック', True), ('mh_rks_br', 'rks', 'mh4f', 'キック', True), ('mh_nexus_br', 'nexus', 'mh4g', 'キック', True), ('mh_k_spirit_br', 'k_spirit', 'mh4h', 'キック', True), ('mh_rise_br', 'rise', 'mh4i', 'キック', True), ('mh_seiiki', 'seiiki', 'mh4j', 'キック', True), ('mh_scrap_and_build', 'scrap_and_build', 'mh4k', 'キック', True), ('mh_go_one', 'go_one_osaka', 'mh4l', 'キック', True), ('mh_mondo_muyou', 'mondo_muyou', 'mh4m', 'キック', True), ('mh_rka', 'kakidamishi', 'mh4n', 'キック', True), ('mh_rka_ama', 'okinawa_ama_kick', 'mh4o', 'キック', True), ('mh_creed_cup', 'creed_cup', 'mh4p', 'キック', True), ('mh_nice_middle', 'nice_middle', 'mh4q', 'キック', True), ('mh_njkf_explosion', 'njkf_explosion', 'mh4r', 'キック', True), ('mh_rise_nova', 'rise_ama', 'mh4s', 'キック', True), ('mh_k_spirit_old', 'k_spirit', 'mh4t', 'キック', True), ('mh_nmf_brave', 'tohoku_brave', 'mh4u', 'キック', True), ('mh_pck_fight', 'pck_fight', 'mh4v', 'キック', True), ('mh_brave_heart_cup', 'brave_heart_cup', 'mh4w', 'キック', True),
                                             # 15回目：SK-チャレンジカップ（浜松、静岡KICK の公式ブログの PDF・画像）・STAY DREAM・四国アマの全試合（一度だけ）
                                             ('mh_sk_challenge', 'sk_challenge', 'mh5a', 'キック', True), ('mh_stay_dream', 'stay_dream', 'mh5b', 'キック', True), ('mh_shikoku_ama', 'shikoku_ama_kick', 'mh5c', 'キック', True), ('mh_shizuoka_kick', 'shizuoka_kick', 'mh5d', 'キック', True),
                                             ('mh_knockout_ama', 'knockout_ama', 'mh5e', 'キック', True), ('mh_firstmatch', 'firstmatch', 'mh5f', 'キック', True), ('mh_gkl', 'gkl', 'mh5g', 'キック', True), ('mh_kpkb_ama', 'kpkb_ama', 'mh5h', 'キック', True), ('mh_smashers', 'smashers', 'mh5i', 'キック', True), ('mh_kaiken', 'kaiken', 'mh5j', 'キック', True), ('mh_ama_kick_zenkoku', 'ama_kick_zenkoku', 'mh5k', 'キック', True), ('mh_bigbang_ama', 'bigbang_ama', 'mh5l', 'キック', True), ('mh_gakusei_kick', 'gakusei_kick', 'mh5m', 'キック', True), ('mh_gakusei_kick_old', 'gakusei_kick', 'mh5n', 'キック', True), ('mh_suk_ama', 'suk_wankingthong_ama', 'mh5o', 'キック', True), ('mh_jka_ama', 'jka_ama', 'mh5p', 'キック', True), ('mh_bom_ama', 'bom_ama', 'mh5q', 'キック', True), ('mh_saenchai_ama', 'muaythai_open_ama', 'mh5r', 'キック', True), ('mh_kaminarimon', 'kaminarimon', 'mh7k', 'キック', True), ('mh_killamuay', 'killamuay', 'mh7l', 'キック', True), ('mh_rebels_ama', 'rebels_ama', 'mh7m', 'キック', True), ('mh_wbc_junior', 'wbc_junior', 'mh7n', 'キック', True), ('mh_queens_fight', 'queens_fight', 'mh7q', 'キック', True), ('mh_ground', 'g_round', 'mh7r', 'キック', True), ('mh_green_boy', 'green_boy', 'mh7s', 'キック', True), ('mh_brave_pck', 'tohoku_brave', 'mh7t', 'キック', True), ('mh_tanaka_kick', 'kick_other', 'mh7u', 'キック', True), ('mh_tanaka_chiba', 'chiba_kick_ama', 'mh7v', 'キック', True), ('mh_ijkf', 'ijkf', 'mh7w', 'キック', True), ('mh_wmf_japan', 'wmf_japan', 'mh7x', 'キック', True), ('mh_onematch', 'open_onematch_sakai', 'mh8a', 'キック', True), ('mh_tbnation_off', 'tb_nation_cup', 'mh8b', 'キック', True), ('mh_kyoken', 'kyoken_ama', 'mh8c', 'キック', True), ('mh_kyoken_img', 'kyoken_ama', 'mh8d', 'キック', True), ('mh_chokushin_ama', 'chokushin_ama', 'mh7y', 'キック', True), ('mh_kakumei', 'japan_kickboxing_innovation', 'mh7z', 'キック', True), ('mh_oyazikick', 'oyaji_kick', 'mh5s', 'キック', True), ('mh_bridge', 'bridge_ama', 'mh5t', 'キック', True), ('mh_mondo_chihou', 'mondo_muyou', 'mh5u', 'キック', True), ('mh_jgrow', 'j_network_ama', 'mh5v', 'キック', True), ('mh_jgrow_old', 'j_network_ama', 'mh7j', 'キック', True), ('mh_fs_tbnation', 'tb_nation_cup', 'mh5w', 'キック', True), ('mh_fs_ajkn', 'ajkn', 'mh5x', 'キック', True), ('mh_fs_ajkn_ama', 'ajkn_ama', 'mh5y', 'キック', True), ('mh_fs_rks', 'rks', 'mh5z', 'キック', True), ('mh_fs_japancup', 'martial_arts_japan_kickboxing_federation', 'mh6a', 'キック', True), ('mh_fs_kaminarimon', 'kaminarimon', 'mh6b', 'キック', True), ('mh_fs_king', 'king_hakata', 'mh6c', 'キック', True), ('mh_fs_kyoken', 'kyoken_ama', 'mh6d', 'キック', True), ('mh_fs_wardog_junior', 'wardog_cage_fight', 'mh6e', 'MMA', True), ('mh_k1_ama', 'k1_ama', 'mh6f', 'キック', True), ('mh_jmmaf', 'jmmaf', 'mh6g', 'MMA', True), ('mh_nff', 'nagoya_fight_fes', 'mh6h', 'キック', True), ('mh_fhr', 'fhr', 'mh6i', 'キック', True), ('mh_ajkn_w', 'ajkn_ama', 'mh6j', 'キック', True), ('mh_burst_gate', 'burst', 'mh6k', 'キック', True), ('mh_dead_heat', 'dead_heat_amateur', 'mh6l', 'キック', True), ('mh_dead_heat_pro', 'dead_heat', 'mh6m', 'キック', True), ('mh_ajkba_ama', 'all_japan_kickboxing_association', 'mh6n', 'キック', True), ('mh_stc', 'striking_challenge', 'mh6o', 'キック', True), ('mh_windy', 'windy_super_fight', 'mh6p', 'キック', True),   # 12回目からは fetchers/miruhon.py が毎週足す（作業E）
                                             # 120回目：結果の記事の「第N試合」「▼」の区切りを全部このサイトの大会と照らして見つけた、読み落としの試合（無効試合・延長の試合・昔の記事の書き方の違い）。
                                             # sb_id がこのサイトの大会番号。新しい大会は作らない
                                             # TENKAICHI（沖縄・天下一ファイト）の公式ブログの2006年12月〜2019年3月の全試合結果（fetchers/tenkaichi_blog.py。手で一度だけ取り込んだ。作業B 17回目）
                                             ('mh_tenkaichi', 'tenkaichi_fight', 'mh5tn', 'キック', True),
                                             # 124回目：NAGOYA KICK（KCJ）の公式の大会データベースの27大会（fetchers/kcj.py、一度だけ）
                                             ('kcj_official', 'nagoya_kick', 'kcj', 'キック', True), ('kcj_ama', 'central_kick', 'kca', 'キック', True),
                                             # BOM 公式（fetchers/bom.py、毎週。作業A 125回目）。前からある大会（eFight・BOUTREVIEW）の番号が変わらないように後ろで読み、抜けた試合・所属・R・時間だけ足す
                                             ('bom', 'bom', 'bmt', 'キック', True),
                                             # INNOVATION 公式（fetchers/innovation.py、毎週。作業A 125回目）。同じく後ろで読む。TENKAICHI・SMASHERS は同じ公式に載っている昔の大会
                                             ('mh_innovation', 'japan_kickboxing_innovation', 'ink', 'キック', True), ('mh_inno_tenkaichi', 'tenkaichi_fight', 'int', 'キック', True),
                                             ('mh_inno_smashers', 'smashers', 'ins', 'キック', True),
                                             # PFC（札幌）公式（fetchers/pfc.py、毎週。作業A 125回目）。プロ・アマチュア・組技の G-FIGHT
                                             ('mh_pfc', 'pound_4_pound_fighting_championship', 'pfo', '', True),
                                             # KING OF STRIKERS（福岡）の主催者のブログの試合結果（2011〜2021年。fetchers/kos_blog.py。作業A 125回目）
                                             # MA日本キックの公式のトップページに載っていた過去の大会（2018〜2023年の6大会。手で一度だけ。作業A 125回目）
                                             ('mh_ma_site', 'martial_arts_japan_kickboxing_federation', 'mas', 'キック', True),
                                             # 蹴拳（エスジム）の主催者のブログの試合結果（2011〜2018年のアマチュア大会と、抜けていた蹴拳16・19・28。fetchers/shuken_blog.py。作業A 125回目）
                                             ('mh_shuken', 'shuken', 'skb', 'キック', True), ('mh_shuken_ama', 'shuken_ama', 'ska', 'アマチュア（立ち技）', True),
                                             ('mh_ajak', 'all_japan_ama_kick', 'skj', 'アマチュア（立ち技）', True), ('mh_njkf_explosion31', 'njkf_explosion', 'ske', 'アマチュア（立ち技）', True),
                                             # 激突（熊本・鹿児島、ネクストジャパン）の公式の「過去の試合」（2大会。日付の分からない激突in鹿児島2014・2015・八代大会は入れていない。作業A 125回目）
                                             ('mh_gekitotsu', 'next_japan', 'skg', 'キック', True),
                                             # アマチュアキック NEXT☆LEVEL の公式（関西 2012年〜・中四国 2010年〜。fetchers/next_level_official.py、毎週。BOUTREVIEW・週刊ファイトに無い大会だけ。作業A 125回目）
                                             ('mh_next_level_off', 'next_level_kick', 'nlo', 'アマチュア（立ち技）', True),
                                             # 神奈川のアマチュアキック THE TEMPEST の公式の PDF（2024年〜。fetchers/tempest.py、毎週。作業A 125回目）
                                             ('mh_tempest', 'tempest', 'tmp', 'アマチュア（立ち技）', True),
                                             # IMSA+SUKWANCHAI（WINDY SUPER FIGHT の公式。2024年〜。fetchers/windy.py、毎週。作業A 125回目）
                                             ('mh_imsa', 'imsa', 'ims', 'キック', True),
                                             # TNT アマチュアキックボクシング（Y'ZD ジム主催、2013年の2大会。手で一度だけ。作業A 125回目）
                                             ('mh_tnt', 'tnt_ama', 'tnt', 'アマチュア（立ち技）', True),
                                             # 大和〜YAMATO〜（九州。萬田道場の公式。2020年〜。fetchers/yamato.py、毎週。作業A 125回目）
                                             ('mh_yamato', 'yamato_fukuoka', 'ymt', 'キック', True),
                                             # トイカツファイト（トイカツ道場の会員のアマチュア大会。VOL.28〜。fetchers/toikatsu.py、毎週。作業F 14回目）
                                             ('mh_toikatsu', 'toikatsu_fight', 'tkf', 'アマチュア（立ち技）', True),
                                             ('mh_kos', 'king_of_strikers', 'kso', 'キック', True), ('mh_kos_ama', 'king_of_strikers_ama', 'ksa', 'アマチュア（立ち技）', True),
                                             # 新空手の公式ブログで勝敗の分かる試合（fetchers/shinkarate.py、毎週。作業E 19回目）
                                             ('mh_shinkarate', 'shinkarate', 'skr', 'キック', True),
                                             # 新空手・Stand up アマのワンマッチ（2021〜2026年。公式ブログの「対戦表」の画像と「ワンマッチ勝利者」の一覧を合わせたもの。手で一度だけ。作業E 20回目）
                                             ('mh_shinkarate_one', 'shinkarate', 'sko', 'キック', True), ('mh_standup_ama_one', 'stand_up_ama', 'suo', 'キック', True), ('mh_kudo', 'daidojuku', 'kdo', '空道・その他', True),
                                             # 極真会館・新極真会の全日本・全世界の試合（公式のトーナメント表・大会の記事から。作業K 2026-12-17）
                                             ('kyokushin', 'kyokushin', 'kyk', '空手（フルコンタクト）', True), ('shinkyokushin', 'shinkyokushin', 'skk', '空手（フルコンタクト）', True),
                                             # 極真館（盧山初雄館長）の全日本・全世界の顔面ありの大会（GBR の速報。作業2 が data/kyokushinkan に。決め事(af) 作業5 2026-12-31）
                                             ('kyokushinkan', 'kyokushinkan', 'kkn', '空手（フルコンタクト）', True),
                                             ('gap_bouts', 'kick_gap', 'gap', 'キック', True)):
        if not URLDATES:
            for p in sorted(glob.glob(os.path.join(DATA, '*', 'events.tsv'))):
                if os.sep + 'core' + os.sep in p:
                    continue
                for r in read_tsv(p):
                    if r.get('url') and r.get('date'):
                        URLDATES[r['url']].add(r['date'])
        EFIGHT108 = {'efight_mtsf', 'efight_jambull', 'efight_goat', 'efight_burst', 'efight_tenkaichi', 'efight_bout1', 'efight_bout2', 'efight_zone',
                     'efight_nknl', 'efight_sbattle', 'efight_mone', 'efight_standup', 'efight_suk', 'efight_chakuriki', 'efight_norainu', 'efight_bungeling',
                     'efight_tribelate', 'efight_oraora', 'efight_apkf', 'efight_blade', 'efight_arousal', 'efight_legend', 'bom'}
        sbb = collections.defaultdict(list)
        for r in read_tsv(os.path.join(DATA, SRCDIR, 'bouts.tsv')):
            if NOT_NAME.search(r.get('fighter1') or '') or NOT_NAME.search(r.get('fighter2') or ''):   # 記事に「調整中」「第5試合勝者」と書かれたままの試合は入れない（118回目）
                continue
            if r.get('winner') == 'd':   # 引き分けを「d」と書いた取り込み（BOUTREVIEW の旧 DAGEKI・104回目）も「draw」として読む（作業B）
                r['winner'] = 'draw'
            sbb[r['sb_id']].append(r)
        by_src = {}
        for eid, e in events.items():
            for u in (e.get('sources') or '').split():
                by_src[u] = eid
        # data/event_fixes.tsv の source の行は、先に別の公式の一覧から入った大会（nj…・k1g… など）にも当てる。
        # 同じ大会が2つの団体の公式の一覧に載っているとき、後から読む方をその大会にまとめるため（93回目）
        for r in EVFIX_SRC:
            if r[0] in events:
                for u in r[1].split():
                    by_src[u] = r[0]
        sb_day = collections.defaultdict(list)
        for eid, e in events.items():
            if e.get('promotion') in SAMEDAY.get(PKEY, (PKEY,)):
                sb_day[e['date']].append(eid)
        for r in read_tsv(os.path.join(DATA, SRCDIR, 'events.tsv')):
            # data/event_fixes.tsv の field=separate の行の出典（同じ日の同じ団体の別の大会。2025年3月16日の NJKF 堺と東京のミネルヴァ など。97回目）は、その日の大会にまとめない
            eid = by_src.get(r['url']) or (sb_day[r['date']][0] if len(sb_day.get(r['date'], [])) == 1 and r['url'] not in EVFIX_SEP else '')
            # 1つのページに何大会もの結果が載っている出典（女子キックの年ごとの結果 14143h/10_res.htm など）は、住所が同じでも日付の違う大会にはまとめない
            # （ggs113_* の約85大会の試合が、同じ年の1つの大会に全部入っていた。作業B 10回目）
            if SRCDIR == 'gap_bouts':
                # 大会の番号が変わったとき（別の出典から同じ大会が先に入った など）は、出典のページが同じ大会に入れる（121回目）
                eid = r['sb_id'] if r['sb_id'] in events else by_src.get(r['url']) if len(URLDATES[r['url']]) <= 1 and events.get(by_src.get(r['url']), {}).get('date') == r['date'] else ''
                if not eid:
                    print('data/gap_bouts：大会が無い', r['sb_id'])
                    continue
            elif eid and len(URLDATES[r['url']]) > 2 and (events[eid].get('date') != r['date'] or events[eid].get('promotion') not in SAMEDAY.get(PKEY, (PKEY,))):
                eid = max(sb_day[r['date']], key=lambda c: len(bouts[c])) if sb_day.get(r['date']) and r['url'] not in EVFIX_SEP else ''
            ace_fill = False
            if SRCDIR == 'bm_the_ace' and not by_src.get(r['url']):
                # THE ACE の記事の大会：同じ日に修斗公式（など）から同じ大会が先に入っていたら（選手が2人以上同じ）、そこの空欄を埋めるだけにする。
                # 無ければ新しい大会として入れる（同じ日の別の修斗の大会にまとめない。作業5 2027-01-02 61回目）
                mine = {sbn(alias(x[k])) for x in sbb.get(r['sb_id'], []) for k in ('fighter1', 'fighter2')}
                sc = sorted(((len(mine & {sbn(b.get(k)) for b in bouts[c] for k in ('fighter1', 'fighter2')}), c) for c, e0 in events.items()
                             if e0.get('date') == r['date'] and e0.get('promotion') in ('shooto', 'the_ace')), reverse=True)
                eid, ace_fill = (sc[0][1], True) if sc and sc[0][0] >= 2 else ('', False)
            if SRCDIR.startswith('bm_') and PKEY in BMX and not by_src.get(r['url']):
                mine = {sbn(alias(x[k])) for x in sbb.get(r['sb_id'], []) for k in ('fighter1', 'fighter2')}
                sc = sorted(((len(mine & {sbn(b.get(k)) for b in bouts[c] for k in ('fighter1', 'fighter2')}), c) for c in sb_day.get(r['date'], [])), reverse=True)
                if not sc or sc[0][0] < 2:
                    continue
                eid = sc[0][1]
            if SRCDIR.startswith('ama_') or SRCDIR in ('one', 'mh_fs_wardog_junior'):
                eid = by_src.get(r['url']) or ''   # アマ修斗は同じ日に別の会場で2つの大会があることが多い（東日本EXトーナメントと沖縄大会など）。記事の住所が同じときだけまとめる
            if SRCDIR in ('mh_kakumei', 'mh_mondo_chihou') and eid and not by_src.get(r['url']):
                eid = ''   # 同じ日の同じ団体の別の会場の大会（INNOVATION の雷舞15・戦闘甲斐士27、問答無用の大阪の大会）にまとめない。KAKUMEI は下の OFFLATE で選手の重なりで決める（作業A 127回目）
            if SRCDIR.startswith('roku_') and eid and not by_src.get(r['url']):
                eid = ''   # 鹿砦社通信の観戦記は、同じ日の大会が1つでも選手名で確かめる（同じ日の別の会場の大会にまとめない。DUEL.34 と岡山の NJKF west）
            if not eid and SRCDIR.startswith('roku_') and len(sb_day.get(r['date'], [])) >= 1:
                # 鹿砦社通信の観戦記（104回目）：同じ日に同じ団体の大会が2つ以上あるとき（NJKF の東京と大阪など）は、選手名が一番多く重なる大会にまとめる
                mine = {sbn(alias(x[k])) for x in sbb.get(r['sb_id'], []) for k in ('fighter1', 'fighter2')}
                sc = sorted(((len(mine & {sbn(b.get(k)) for b in bouts[c] for k in ('fighter1', 'fighter2')}), c) for c in sb_day[r['date']]), reverse=True)
                if sc and sc[0][0] >= 2:
                    eid = sc[0][1]
            if not eid and SRCDIR.startswith('roku_'):
                # 日付が後から data/event_fixes.tsv で直る大会（公式の結果ページの日付の書き間違い）もあるので、同じ団体の大会で組み合わせが半分以上同じものにまとめる
                mp = {frozenset((sbn(alias(x['fighter1'])), sbn(alias(x['fighter2'])))) for x in sbb.get(r['sb_id'], [])}
                for c, ce in events.items():
                    if ce.get('promotion') in SAMEDAY.get(PKEY, (PKEY,)) and abs((datetime.date.fromisoformat(ce['date']) - datetime.date.fromisoformat(r['date'])).days) <= 800:
                        if len(mp) >= 2 and len(mp & {frozenset((sbn(b.get('fighter1')), sbn(b.get('fighter2')))) for b in bouts[c]}) * 2 >= len(mp):
                            eid = c
                            break
            if SRCDIR == 'pw_rings' and not eid and any(sb_day.get((datetime.date.fromisoformat(r['date']) + datetime.timedelta(days=k)).isoformat()) for k in (-1, 0, 1)):
                continue
            if SRCDIR == 'pw_rings' and eid:
                continue
            if not eid and SRCDIR in OFFLATE and r['url'] not in EVFIX_SEP:
                # 公式のページの日付が記事を書いた日のことがある（INNOVATION）ので、前後5日の同じ団体の大会に、同じ選手が半分以上出ていればその大会（作業A 125回目）
                mine = {sbn(alias(x[k])) for x in sbb.get(r['sb_id'], []) for k in ('fighter1', 'fighter2')}
                for dd in (0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5):
                    for c in sb_day.get((datetime.date.fromisoformat(r['date']) + datetime.timedelta(days=dd)).isoformat(), []):
                        n0 = {sbn(b.get(k)) for b in bouts[c] for k in ('fighter1', 'fighter2')}
                        if not eid and len(mine & n0) >= max(3, min(len(mine), len(n0)) / 2):
                            eid = c
            newev = not eid
            if eid and eid != EPRE + r['sb_id']:
                EVMERGED.setdefault(EPRE + r['sb_id'], eid)   # 同じ日の大会に足した取り込みの大会（mh…・br… など）の番号 → 足した先（bout_ids.tsv の行の読み替えに使う。作業5 2027-01-01）
            if not eid:
                eid = EPRE + r['sb_id']
                events[eid] = {'event_id': eid, 'promotion': PKEY, 'date': r['date'], 'name': methods.event_name(r['name']), 'venue': r['venue'], 'sources': r['url']}
                if SRCDIR in OFFLATE and r['url'] not in EVFIX_SEP:
                    sb_day[r['date']].append(eid)   # 第1部・第2部が別のページの大会を1つにする（作業A 125回目）
            elif r['url'] not in (events[eid].get('sources') or '').split():
                events[eid]['sources'] = ((events[eid].get('sources') or '') + ' ' + r['url']).strip()
            if not events[eid].get('venue') and r.get('venue'):
                events[eid]['venue'] = r['venue']
            events[eid].setdefault('_offsrc', r['url'])   # 公式の結果ページ（同じ日の同じ団体の別の大会をまとめないため）
            cur = bouts[eid]
            ncur0 = len(cur)
            have = {frozenset((sbn(b.get('fighter1')), sbn(b.get('fighter2')))): b for b in cur}
            nmax = max([int(b['match_no']) for b in cur if str(b.get('match_no') or '').isdigit() and int(b['match_no']) < 9000] or [0])
            for x in sbb.get(r['sb_id'], []):
                if '【' in (x.get('title') or '') and re.search(r'presents', x['title'], re.I):
                    # 試合ごとの冠スポンサー（K-1・Krush 公式の「【KAISER GROUP PRESENTS】K-1 WORLD MAX 2026 …」）は階級・タイトルの欄に出さない（作業5 2026-12-30。前は「フェザー級・【明光電気株式会社・PRESENTS】…」）
                    x = dict(x, title=re.sub(r'【[^【】]*?presents\s*】\s*', '', x['title'], flags=re.I).strip())
                if SRCDIR in ('rise', 'hoostcup') and x.get('round') and not x.get('time') and re.match(r'(延長)?判定', x.get('method') or ''):
                    # RISE 公式の判定の試合の「R」は、最終ラウンドではなくダウンのあったラウンド（THE MATCH 2022 那須川天心 vs 武尊〔3分3R、1R にダウン〕が「1」）なので使わない。HOOST CUP 公式も同じ（2026-06-07 の 3分3R の判定が「1R」「2R」）（作業B 10回目）
                    x = dict(x, round='')
                if not x.get('time'):
                    _r, _t = dec_full_time(x.get('title'), x.get('method'), x.get('winner'))
                    if _r and str(x.get('round') or _r) == _r:   # R だけ書かれていて見出しのルールと合うときは時間だけ足す（作業B 10回目）
                        x = dict(x, round=_r, time=_t, _decfill=('time',) if x.get('round') else ('round', 'time'))
                if not x.get('round') and one_round_only(x.get('title')) and re.match(r'(T?KO|一本|反則|失格|ドクター|レフェリー|負傷|棄権|タオル)', (x.get('method') or '').strip()):
                    x = dict(x, round='1')   # 見出しのルールが「3分1R」「90秒1R」だけの試合の KO などは 1R（作業5 2026-12-26）
                # K-1 公式は「森川 絆」「ケンジ ザノリニ」のように名前の間に空白がある。このサイトの書き方（森川絆・ケンジ・ザノリニ）にそろえる
                jn = lambda n: re.sub(r'(?<=[ァ-ヶー])[ 　]+(?=[ァ-ヶ])', '・', re.sub(r'(?<=[一-龥ぁ-んァ-ヶ々ー])[ 　]+(?=[一-龥ぁ-ん々])|(?<=[一-龥々])[ 　]+(?=[ァ-ヶ])', '', (n or '').strip()))
                f1, f2 = alias(jn(x['fighter1'])), alias(jn(x['fighter2']))
                if PKEY in KARATE:
                    f1, f2 = KNAME.get(jn(x['fighter1']), jn(x['fighter1'])), KNAME.get(jn(x['fighter2']), jn(x['fighter2']))
                ama = bool(re.search(r'アマチュア|STC|Jr|ジュニア|キッズ|U-?1[0-9]', x['title'] or ''))
                wt = kick_weight(x.get('title'), x.get('label'))
                ob = have.get(frozenset((sbn(f1), sbn(f2))))
                # 同じ出典の中で試合番号の違う試合は別の試合（兄弟の「仁部遥眞」「仁部眞優」が同じ相手と戦った など）。前からある試合とだけ比べる（作業E 18回目）
                # 修斗クロニクル（ama_shootowiki・ama_shootowikig）も同じ：同じ大会のジャケットとネイキッドの決勝で同じ2人が戦った試合（2010 中国フレッシュマン 和田教良 vs 中田一誠 など10組）が1つにまとめられて消えていた（作業11 2026-12-27）
                cmpb = [b for b in cur if b.get('_mhsrc') != r['sb_id'] or b.get('_mhno') == str(x.get('match_no') or '')] if SRCDIR.startswith('mh_') or SRCDIR in ('ama_shootowiki', 'ama_shootowikig') else cur
                resc = False   # 前は同じ出典の中のほかの試合にまとめられて消えていた試合
                if not ob:   # 片方の名前が同じで、もう片方が「ピラポン」と「ピラポン・ノーナクシンジム」のように一方を含むなら同じ試合
                    a1, a2 = sbn(f1), sbn(f2)
                    for b in cmpb:
                        c1, c2 = sbn(b.get('fighter1')), sbn(b.get('fighter2'))
                        for p1, p2 in ((c1, c2), (c2, c1)):
                            if (p1 == a1 and p2 and a2 and (p2.startswith(a2) or a2.startswith(p2))) or (p2 == a2 and p1 and a1 and (p1.startswith(a1) or a1.startswith(p1))):
                                ob = b
                        if ob:
                            break
                fzflip = None
                # 108回目に足した eFight のタグの取り込み（efight_mtsf など）も、前からある大会に足すときは名前の似た試合を同じ試合とみなす
                if not ob and (SRCDIR.startswith(('gap_bouts', 'br_', 'bm_', 'mh_', 'bro_', 'gbr_', 'gbr113_', 'eft113_', 'brt113_', 'ggs113_', 'k1ama_bracket', 'efh_', 'roku_')) or SRCDIR in EFIGHT108):
                    # 記事から入る試合（BOUTREVIEW・GBR）は、同じ大会の別の出典と名前の字が少し違うことがある（「富樫龍一」と「冨樫龍一」、
                    # 「栗本直基」と「栗本直樹」）。片方の名前が同じで、もう片方がよく似ていれば同じ試合（91回目）
                    a1, a2 = sbn(f1), sbn(f2)
                    for b in cmpb:
                        c1, c2 = sbn(b.get('fighter1')), sbn(b.get('fighter2'))
                        for p1, p2, q1, q2, fl in ((c1, c2, a1, a2, False), (c2, c1, a1, a2, True), (c1, c2, a2, a1, True), (c2, c1, a2, a1, False)):
                            # 名前が短くて似ていると言えなくても（「吏佐」と「史佐」）、KO・一本で、相手と R が同じで時間の違いが2秒までなら同じ試合（判定の時間は決まっているので見ない。前からの取り込みには data/exclude.tsv で直した分があるので mh_ だけ）（作業E 12回目）
                            if p1 == q1 and p2 and q2 and (difflib.SequenceMatcher(None, p2, q2).ratio() >= 0.7 or (
                                    SRCDIR.startswith('mh_') and x.get('time') and not re.search('判定|分け|ドロー|無効', (x.get('method') or '') + (b.get('method') or '')) and str(b.get('round') or '') == str(x.get('round') or '-') and re.fullmatch(r'\d+:\d\d', b.get('time') or '') and re.fullmatch(r'\d+:\d\d', x['time'])
                                    and abs(int(x['time'].split(':')[0]) * 60 + int(x['time'].split(':')[1]) - int(b['time'].split(':')[0]) * 60 - int(b['time'].split(':')[1])) <= 2)):
                                ob, fzflip = b, fl
                                break
                        if ob:
                            break
                if not ob and SRCDIR in OFFLATE:   # 前からある大会に後から足す公式の一覧：片方の選手が同じで、勝ち負けと決まり手の種類が同じなら同じ試合（外国の選手・ジム名付きのリングネームの書き方が違うため。作業A 125回目）
                    ob, fzflip = same_by_one(cur[:ncur0], sbn(f1), sbn(f2), x, sbn)   # 同じ公式の中では見ない（トーナメントで何試合もする選手がいる）
                if not ob and len(cmpb) < len(cur) and not SRCDIR.startswith('mh_'):
                    # 修斗クロニクル：同じ2人の2試合目（ジャケットとネイキッドなど）だけを 9001 からの番号で残す。ほかの試合の番号は変えない（作業11 2026-12-27）
                    resc = any(frozenset((sbn(b.get('fighter1')), sbn(b.get('fighter2')))) == frozenset((sbn(f1), sbn(f2))) for b in cur)
                elif not ob and len(cmpb) < len(cur):
                    a1, a2 = sbn(f1), sbn(f2)
                    for b in cur:
                        c1, c2 = sbn(b.get('fighter1')), sbn(b.get('fighter2'))
                        resc = resc or any(p1 == q1 and p2 and q2 and (p2.startswith(q2) or q2.startswith(p2) or difflib.SequenceMatcher(None, p2, q2).ratio() >= 0.7 or bool(
                            x.get('time') and not re.search('判定|分け|ドロー|無効', (x.get('method') or '') + (b.get('method') or '')) and str(b.get('round') or '') == str(x.get('round') or '-') and re.fullmatch(r'\d+:\d\d', x['time']) and re.fullmatch(r'\d+:\d\d', b.get('time') or '')
                            and abs(int(x['time'].split(':')[0]) * 60 + int(x['time'].split(':')[1]) - int(b['time'].split(':')[0]) * 60 - int(b['time'].split(':')[1])) <= 2)) for p1, p2, q1, q2 in ((c1, c2, a1, a2), (c2, c1, a1, a2), (c1, c2, a2, a1), (c2, c1, a2, a1)))
                if ob:
                    c1 = sbn(ob.get('fighter1'))
                    flip = not (c1 == sbn(f1) or c1.startswith(sbn(f1)) or sbn(f1).startswith(c1))
                    if fzflip is not None:
                        flip = fzflip
                    w = x['winner']
                    if flip and w in ('1', '2'):
                        w = '2' if w == '1' else '1'
                    if ob.get('note') == 'uncertain' and w:
                        # 「未確定」の印の試合（海外の記録サイトなどから入ったもの）は、公式の結果ページに勝敗があれば公式に合わせて印を外す
                        if ob.get('winner') != w:
                            ob['winner'] = w
                            if x['method']:
                                ob['method'] = x['method']
                                if x['round']:
                                    ob['round'], ob['time'] = x['round'], x['time']
                        ob['note'] = ''
                    # 前からある記録が本戦・延長の区別の無い「判定3-0」で、勝者が同じ別の出典（公式など）に「延長R判定0-3」とあれば延長の判定にする。
                    # 前からある記録が「判定」だけなら、別の出典の「判定3-0」の点数を入れる（作業B 14回目。シュートボクシングで約60試合が「判定」のままだった）
                    if w in ('1', '2') and ob.get('winner') == w and re.match(r'^判定\s*(\d\s*[-‐−–－]\s*\d)?\s*$', ob.get('method') or ''):
                        mm = re.match(r'^(再々|再)?(延長)?[-‐]?\s*\d?R?\s*判定\s*(\d)\s*[-‐−–－]\s*(\d)(?!\d)', unicodedata.normalize('NFKC', x['method'] or ''))
                        if mm and (mm[2] or not re.search(r'\d', ob['method'])) and max(mm[3], mm[4]) >= '2':
                            ob['method'] = f"{mm[1] or ''}{mm[2] or ''}判定{max(mm[3], mm[4])}-{min(mm[3], mm[4])}"
                            if mm[2] and x['round'] and x['time']:
                                ob['round'], ob['time'] = x['round'], x['time']
                    for k, v in (('winner', w), ('method', x['method']), ('round', x['round']), ('time', x['time']), ('weight', wt)):
                        if k in (x.get('_decfill') or ()) and ((ob.get('round') and str(ob.get('round')) != x['round']) or ob.get('time') or (ob.get('winner') or '') != (w or '') or (ob.get('method') and dec_kind(ob.get('method')) != dec_kind(x['method']))):
                            continue   # 見出しのルールから出した R・時間は、ほかの出典の R・時間・決まり手がある試合には入れない（99回目）
                        if v and not ob.get(k):
                            ob[k] = v
                    if x.get('video'):
                        OFFVID[(eid, str(ob.get('match_no') or ''), sbn(ob.get('fighter1')))] = x['video']
                    mno = ob.get('match_no')
                    g1, g2 = (x['gym2'], x['gym1']) if flip else (x['gym1'], x['gym2'])
                    if GYMOK:
                        SBGYM.append((eid, str(mno or ''), ob.get('fighter1'), g1))
                        SBGYM.append((eid, str(mno or ''), ob.get('fighter2'), g2))
                    continue
                if SRCDIR.startswith('bm_') and (PKEY in BMX or ace_fill) and not re.search(r'キック|グラップリング|柔術', x['title'] or ''):
                    continue
                if SRCDIR.startswith('roku_') and not newev:
                    # 鹿砦社通信の観戦記（104回目）：既にある大会には、両方の選手とも、その大会のどの選手とも名前が似ていない、勝敗のある試合だけ足す
                    # （選手名の前の肩書き・外国人の書き方の違いで同じ試合が二重にならないように）
                    names0 = [sbn(b.get(k)) for b in cur for k in ('fighter1', 'fighter2')]
                    near = lambda a: any(a and c and (a in c or c in a or difflib.SequenceMatcher(None, a, c).ratio() >= 0.6) for c in names0)
                    if not x.get('winner') or near(sbn(f1)) or near(sbn(f2)):
                        continue
                if resc:   # ほかの試合の番号が変わると data/bout_ids.tsv・data/fixes.tsv の行がずれるので、9001 からの番号にする
                    mno_ = 9001 + sum(1 for b in cur if str(b.get('match_no') or '').isdigit() and int(b['match_no']) > 9000)
                    print('名前がよく似た別の試合を残した:', eid, mno_, x['title'], f1, f2)
                else:
                    nmax += 1
                    mno_ = nmax
                b = {'event_id': eid, 'match_no': str(mno_), 'fighter1': f1, 'fighter2': f2, 'fighter1_id': '', 'fighter2_id': '',
                     '_mhsrc': r['sb_id'], '_mhno': str(x.get('match_no') or ''),
                     'winner': x['winner'], 'method': x['method'], 'round': x['round'], 'time': x['time'], 'weight': wt, 'note': '',
                     'rule': RULE, 'title': '', 'tnote': ''}   # シュートボクシングの試合はキック（MMAの戦績に数えない）
                if re.search(r'MMA|修斗公式戦|総合格闘技|HERO[’\']?Sルール', x['title'] or ''):   # K-1 WORLD MAX 2025 の「HERO’Sルール」も MMA（98回目）   # 公式の見出しが「MMAルール」「修斗公式戦」の試合は MMA（2026-12-07・51回目。前はキックにしていた）
                    b['rule'] = ''
                if SRCDIR.startswith(('ama_', 'bm_', 'one')) and re.search(r'グラップリング|サブミッション|キック|柔術|KICK|BJJ|ネイキッド|ジャケット|ストライキング', x['title'] or ''):
                    b['rule'] = '柔術' if re.search('柔術|BJJ', x['title']) else 'キック' if re.search('キック|KICK|ストライキング', x['title']) else 'グラップリング'
                if SRCDIR.startswith('mh_') or SRCDIR == 'gap_bouts' and x.get('rule'):
                    v = x.get('rule') or RULE   # rule が空の行は、その取り込みの決まったルール（空＝MMA にしてしまい、RKS・JAPAN CUP KICK・AJKN などのキック約370試合が MMA の戦績に入っていた。作業A 125回目）
                    b['rule'] = '' if v == 'MMA' else v
                if not x['winner'] and re.search(r'エキ[シジ]ビ[シジ]ョン|特別試合', (x.get('label') or '') + (x['title'] or '') + (x['method'] or '')):
                    # 公式の表の見出しが「エキシビションマッチ」の試合（Krush.22 佐藤嘉洋 vs 大和哲也 など）がキックのまま、勝者の分からない試合になっていた（122回目）
                    b['rule'], b['method'] = 'エキシビション', 'エキシビション（勝敗なし）'
                elif not x['winner'] and SRCDIR in ('krush', 'krush_ex', 'k1wgp') and re.match(r'勝敗無し', x['method'] or ''):
                    # K-1・Krush 公式の一覧の「勝敗無し」は、1試合ごとのページの本文では「ノーコンテスト」（Krush.84 小只 vs 晃貴・Krush.169・183 で確認。122回目）
                    nt = re.sub(r'^勝敗無し\s*[（(]?※?|[)）]$|^（?勝敗なし）?$', '', x['method'])
                    b['winner'], b['method'] = 'nc', 'ノーコンテスト' + (f'（{nt}）' if nt and nt != '勝敗なし' else '')
                if SRCDIR.startswith(('ama_', 'bm_', 'one', 'mh_')) or PKEY in KARATE:
                    b['weight'] = x['title'] or ''   # 手で入れた大会と同じく、見出し（「ビギナー修斗 フライ級」）をそのまま
                for k in ('1', '2'):
                    hit = by_name.get(norm(b[f'fighter{k}']), [])
                    if SRCDIR == 'breakingdown' and len(norm(b[f'fighter{k}'])) < 4 or SRCDIR.startswith('mh_') and len(norm(b[f'fighter{k}'])) < 4 and not re.fullmatch(r'[一-龥々]{3}', norm(b[f'fighter{k}'])):
                        hit = []   # BreakingDown はリングネームの短い選手が多い（「武尊」「誠」「エリー」は別の人）。3字以下の名前は、同じ名前の選手に結びつけない（作業E）
                    if len(hit) == 1:
                        b[f'fighter{k}_id'] = hit[0]
                cur.append(b)
                if x.get('video'):
                    OFFVID[(eid, str(mno_), sbn(f1))] = x['video']
                if GYMOK:
                    SBGYM.append((eid, str(mno_), f1, x['gym1']))
                    SBGYM.append((eid, str(mno_), f2, x['gym2']))
    # プロボクシングの日本人の世界タイトルマッチ（data/boxing/、fetchers/boxing_wiki.py、毎週。作業J 2026-12-17）。MMA の戦績には数えない（ルールは「ボクシング」）
    for r in read_tsv(os.path.join(DATA, 'boxing', 'events.tsv')):
        events['bx' + r['sb_id']] = {'event_id': 'bx' + r['sb_id'], 'promotion': 'boxing_world', 'date': r['date'], 'name': r['name'], 'venue': r['venue'], 'sources': r['url'], '_offsrc': 'bx' + r['sb_id']}
    for r in read_tsv(os.path.join(DATA, 'boxing', 'bouts.tsv')):
        e = events['bx' + r['sb_id']]
        if r['url'] not in e['sources'].split():
            e['sources'] += ' ' + r['url']
        bouts[e['event_id']].append({'event_id': e['event_id'], 'match_no': r['match_no'], 'fighter1': r['fighter1'], 'fighter2': r['fighter2'], 'fighter1_id': '', 'fighter2_id': '', 'winner': r['winner'], 'method': r['method'],
                                     'round': r['round'], 'time': r['time'], 'weight': r['weight'], 'note': '', 'rule': 'ボクシング', 'title': r['title'], 'tnote': r['tnote'], '_bx': r['title'], '_champ': r['champ'], '_jp': r['jp']})
        # 所属（日本人・日本のジムの選手はジム名、世界戦・OPBF の海外の選手は国名。列 gym1・gym2。管理者の指示 2026-12-19）
        for _n in ('1', '2'):
            if r.get('gym' + _n):
                SBGYM.append((e['event_id'], str(r['match_no']), r['fighter' + _n], r['gym' + _n]))
    # ボクシングの日本タイトルマッチ・東洋太平洋（OPBF）タイトルマッチ・全日本新人王戦（data/boxing_japan/・boxing_opbf/・boxing_shinjinou/ の bouts.tsv。作業4・作業2 2026-12-19）。
    # 大会の id：同じ日・同じ会場の世界戦の大会（bx＋日付）があればそこに入れる。無ければ 団体の頭（bj・bo・bs）＋日付（同じ日に別の会場なら -2・-3）。
    # 世界戦の大会に入った試合は、世界戦の勝ち負け（下の bxw）には数えない（'_bxo'）。MMA の戦績には数えない（ルールは「ボクシング」）
    _vk = lambda v: re.sub(r'[\s・　]', '', v or '')
    # 新人王戦の同じ日・同じ大会名の会場の書き方の違い（「大阪府立体育会館第2競技場」「ボディメーカーコロシアム（大阪府立体育会館）第2競技場」
    # 「エディオンアリーナ大阪第2競技場（大阪府立体育会館）」「大阪府立体育会館」、頭の「大阪・」）は同じ会場とみなす（別の大会に分かれていた 6日。作業5 36回目）
    def _vk2(v):
        v = unicodedata.normalize('NFKC', v or '')
        v = re.sub(r'ボディメーカーコロシアム|エディオンアリーナ大阪|大阪府立体育会館', '大阪府立体育会館', v)
        v = re.sub(r'[(（][^()（）]*[)）]', '', v).replace('第一競技場', '第1競技場').replace('第二競技場', '第2競技場')
        v = re.sub(r'^(?:東京|大阪|愛知|兵庫|京都|神奈川|福岡|北海道|静岡|広島|岡山|沖縄)(?:都|府|県)?・', '', v)
        return _vk(v)
    _samev = lambda a, b: _vk(a) == _vk(b) or (_vk2(a) and _vk2(b) and (_vk2(a) == _vk2(b) or (_vk2(a).startswith(_vk2(b)) or _vk2(b).startswith(_vk2(a))) and '大阪府立体育会館' in _vk2(a)))
    # リングネーム・書き方の違う同じ人（data/boxing/person.tsv：name, to, from, until, source, note。日付の範囲の中だけ）。試合での名前はそのまま、選手ページを1つにする（作業5 2026-12-21）
    global BXPER
    BXPER = collections.defaultdict(list)
    for r in read_tsv(os.path.join(DATA, 'boxing', 'person.tsv')):
        BXPER[norm(r['name'])].append((r.get('from') or '', r.get('until') or '9999', r['to'].strip()))
    # 海外の会場（国名・海外の都市で始まる会場の書き方。作業5 54回目）
    global BX_ABROAD
    BX_ABROAD = re.compile(r'(韓国|アメリカ|タイ|メキシコ|フィリピン|イギリス|アルゼンチン|ドイツ|中国|オーストラリア|パナマ|南アフリカ|インドネシア|コスタリカ|ウクライナ|ベネズエラ|イタリア|プエルトリコ|フランス|デンマーク|ロシア|ガーナ|カナダ|カンボジア|ナミビア|トリニダード|シンガポール|モナコ|チリ|スリランカ|台湾|ベトナム|マカオ|ウズベキスタン|スイス|サウジアラビア|香港|エジプト|スペイン|アラブ首長国連邦|コロンビア|ニカラグア|ドミニカ|キューバ|ブラジル|ペルー|ハンガリー|カザフスタン|モンゴル|マレーシア|ニュージーランド|ソウル|釜山|マニラ|バンコク|ラジャダムナン|ルンピニー)')
    _seen = {}   # 日本王座と OPBF の統一戦などは両方の表にあるので1試合にまとめ、題を「OPBF東洋太平洋・日本〇〇級…」にする
    for _pk, _hd in (('boxing_japan', 'bj'), ('boxing_opbf', 'bo'), ('boxing_shinjinou', 'bs')):
        _no = collections.Counter()
        for r in read_tsv(os.path.join(DATA, _pk, 'bouts.tsv')):
            d, v = r['date'], r.get('venue') or ''
            _key = (d, frozenset((norm(bxper(r['fighter1'], d)), norm(bxper(r['fighter2'], d)))))
            if _key in _seen:
                _b = _seen[_key]
                if _pk == 'boxing_opbf' and 'OPBF' not in _b['title']:
                    _b['title'] = 'OPBF東洋太平洋・' + _b['title']
                continue
            eid = ''
            for k in ['bx' + d] + [f'bx{d}-{i}' for i in range(2, 5)]:   # 世界戦の大会（会場が空なら、その日に世界戦の大会が1つだけのとき）
                e = events.get(k)
                if e and (_vk(e['venue']) and _vk(v) and (_vk(v) in _vk(e['venue']) or _vk(e['venue']) in _vk(v)) or not v and 'bx' + d + '-2' not in events and _pk != 'boxing_shinjinou' and not BX_ABROAD.match(e['venue'] or '')):   # 会場の分からない日本王座・OPBF の試合は、海外の世界戦の大会には入れない（日本王座の安里 vs 佐野 1981-11-18 が釜山の世界戦の大会に入っていた。作業5 54回目）   # 新人王戦は会場が分かるときだけ世界戦の大会に入れる（作業2 2026-12-20）
                    eid = k
                    break
            if not eid:
                for i in range(1, 6):
                    k = _hd + d + ('' if i == 1 else f'-{i}')
                    if k not in events:
                        events[k] = {'event_id': k, 'promotion': _pk, 'date': d, 'name': r.get('event') or f"{r['fighter1']} vs {r['fighter2']}（{r['title']}）", 'venue': v, 'sources': r['url'], '_offsrc': k}
                    _abx = _pk == 'boxing_opbf' and (not v and BX_ABROAD.match(events[k]['venue'] or '') or v and BX_ABROAD.match(v) and not events[k]['venue'])   # OPBF：海外の会場の試合と会場の分からない試合は、同じ日でも同じ大会にしない（出典に会場の無い試合を海外の会場にしない。亀田 vs 金応植 1984-10-07 がジャカルタの大会に入っていた。作業5 54回目）
                    if not _abx and (_vk(events[k]['venue']) == _vk(v) or not v or not events[k]['venue'] or _pk == 'boxing_shinjinou' and _samev(events[k]['venue'], v)) and (_pk != 'boxing_shinjinou' or events[k]['name'] == r.get('event')):   # 新人王戦は大会名（〇年度 東日本新人王・全日本新人王決定戦など）が同じときだけ同じ大会（作業2 2026-12-20）
                        eid = k
                        if v and not events[k]['venue']:
                            events[k]['venue'] = v
                        break
            if not eid:
                continue
            e = events[eid]
            for u in r['url'].split():
                if u not in e['sources'].split():
                    e['sources'] += ' ' + u
            _no[eid] += 1
            bouts[eid].append({'event_id': eid, 'match_no': str(100 + _no[eid]) if eid.startswith('bx') else str(_no[eid]), 'fighter1': r['fighter1'], 'fighter2': r['fighter2'], 'fighter1_id': '', 'fighter2_id': '', 'winner': r['winner'], 'method': r['method'],
                               'round': r['round'], 'time': r['time'], 'weight': r['weight'], 'note': '', 'rule': 'ボクシング', 'title': r['title'], 'tnote': r.get('tnote') or '', '_bxo': _pk})
            _seen[_key] = bouts[eid][-1]
            for _n in ('1', '2'):   # 所属（ジム名、海外の選手は国名。列 gym1・gym2）
                if r.get('gym' + _n):
                    SBGYM.append((eid, bouts[eid][-1]['match_no'], r['fighter' + _n], r['gym' + _n]))
    for k, (e, L) in _late.items():   # 修斗クロニクルに無い、同じ大会の中の柔術の試合（パラエストラのブログ）
        if k in events and L:
            events[k]['sources'] = ' '.join(dict.fromkeys(((events[k].get('sources') or '') + ' ' + (e.get('sources') or '')).split()))
            bouts[k].extend(L)
    # Wikipedia（日本語）の選手の記事の戦績表から、シュートボクシングの2009年以前の試合（data/sb_wiki/rows.tsv、fetchers/sb_wiki.py）。
    # 両方の選手の記事に載っていて勝敗が食い違う試合は勝者を空にする。その日のシュートボクシングの大会がなければ大会を作る
    SBK = re.compile(r'SHOOT ?BOXING|SHOOTBOXING|シュートボクシング|S-?cup|GROUND ZERO|ヤングシーザー|INVADE|age of S|infinity|∞-S|ΟΡΘΡΟΖ|無双|MU-SO|火魂|武志道|BATTLE SUMMIT|Inspire-S|of the world|SB創立|BATTLE GAME|超合金|^SB|(?:ホーク|イーグル|ファルコン|カーディナル)級', re.I)   # ホーク級・イーグル級などはシュートボクシングの昔の階級名（「全日本イーグル級王座決定戦」）。超合金は龍生塾の「SHOOT!! ザ・超合金」（1999年）。BATTLE GAME!! は1990年ごろのシュートボクシングの大会
    RES = {'○': 'w', '〇': 'w', '◯': 'w', '勝': 'w', '×': 'l', '✕': 'l', '●': 'l', '敗': 'l', '△': 'd', '分': 'd'}
    pn = lambda t: re.sub(r'\s*[（(][^）)]*[）)]\s*$', '', t or '').strip()
    wk = {}
    # data/sb_official/rows.tsv：シュートボクシング公式の選手ページ・殿堂のページ（shootboxing.org/fighter/…・/hosb/…）の「全戦績」の表を同じ形にしたもの（2026-12-09・66回目）。
    # 出典は src 列のページ。勝敗は表の印（mark-win・mark-ko＝勝ち、mark-lose＝負け、mark-draw＝引き分け）
    for r in read_tsv(os.path.join(DATA, 'sb_official', 'rows.tsv')) + wiki_rows():   # 公式を先に読み、Wikipedia と食い違えば公式にする
        d, evn = r.get('date') or '', re.sub(r'\s*【[^】]*】\s*', ' ', r.get('event') or '').strip()   # 【1回戦】【シュートボクシングルール】などは大会名ではない
        psb = r.get('section') == 'プロシュートボクシング' and not SBK.search(evn)   # 松浦知希の記事のように、節がシュートボクシングの戦績で大会名の欄が会場名だけのもの
        if not d or d >= '2010-01-01' or not (SBK.search(evn) or psb) or re.search(r'SHOOTO|マーシャルアーツ|キックボクシング連盟|X-?\s?PLOSION|CONTENDERS|AOW|War of the Worlds', evn, re.I) or re.search(r'総合|MMA|プロレス', r.get('section') or ''):
            continue
        a, b0 = pn(r['page']), pn(re.sub(r'^[\W_]*\s', '', r.get('opponent') or '').strip())
        if not a or not b0:
            continue
        res = next((v for k, v in RES.items() if (r.get('result') or '').startswith(k)), '')
        meth = r.get('method') or ''
        rd = re.search(r'(\d+)R', meth)
        tm = re.search(r'(\d+:\d{2})', meth)
        m2 = re.sub(r'\d+分\s*\d+R\s*(終了)?\s*|\d+R\s*(終了後?)?\s*|\d+:\d{2}秒?\s*', '', meth).strip()   # 「2R1:21秒　KO」の「秒」も外す
        if psb:   # 松浦知希の記事の書き方（「判定勝ち」「1R O'17 KO勝ち」「5R(延長2R) 判定勝ち」）
            tm = tm or re.search(r"[O0]'(\d{2})", meth) and re.match(r'(.*)', '0:' + re.search(r"[O0]'(\d{2})", meth)[1])
            m2 = re.sub(r"[O0]'\d{2}\s*|[（(]延長\d*R?[）)]\s*|勝ち|負け", '', m2).strip()
        k = (d, frozenset((sbn(a), sbn(b0))))
        x = wk.setdefault(k, {'d': d, 'a': a, 'b': b0, 'res': res, 'm': m2, 'r': rd[1] if rd else '', 't': tm[1] if tm else '', 'ev': collections.Counter(), 'src': set(), 'bad': False, 'venue': ''})
        if r.get('venue') and not psb:
            x['venue'] = x['venue'] or r['venue']
        if psb:
            x['venue'] = x['venue'] or re.sub(r'^東京(?=後楽園)', '東京・', re.sub(r'^.*[(（]([^()（）]+)[)）]\s*$', r'\1', evn).strip())   # 「東京後楽園ホール」は「東京・後楽園ホール」とそろえる
        else:
            x['ev'][evn] += 1
        x['src'].add(r.get('src') or 'https://ja.wikipedia.org/wiki/' + urllib.parse.quote(r['page'].replace(' ', '_')))
        if x['a'] != a:   # 相手の記事から見た結果
            res = {'w': 'l', 'l': 'w'}.get(res, res)
        off = bool(r.get('src'))
        if off:
            x['off'] = True
        if res and x['res'] and res != x['res'] and (off or not x.get('off')):   # 公式どうし・Wikipedia どうしで食い違うときだけ勝者を空にする
            x['bad'] = True
        x['res'] = x['res'] or res
        for kk, vv in (('m', m2), ('r', rd[1] if rd else ''), ('t', tm[1] if tm else '')):
            x[kk] = x[kk] or vv
    sb_day = collections.defaultdict(list)
    for eid, e in events.items():
        if e.get('promotion') == 'shoot_boxing':
            sb_day[e['date']].append(eid)
    # その日にプロの大会が無く、アマチュアの大会（shoot_boxing_ama。第2回全日本アマチュアSB選手権 e09102 など）があれば、そこに入れる（107回目。
    # 前は Wikipedia の選手の記事のアマチュアの試合が、別のプロの大会 sbw…として入り、プロの戦績に数えられていた）
    for eid, e in events.items():
        if e.get('promotion') == 'shoot_boxing_ama' and not sb_day.get(e['date']):
            sb_day.setdefault('_ama_' + e['date'], []).append(eid)
    for k in [k for k in sb_day if k.startswith('_ama_')]:
        sb_day[k[5:]] = sb_day.pop(k)
    nwk = 0
    wk_added = {}
    for (d, _pair), x in sorted(wk.items(), key=lambda kv: kv[0][0]):
        eid = sb_day[d][0] if sb_day.get(d) else ''
        if not eid:
            eid = 'sbw' + d.replace('-', '')
            events[eid] = {'event_id': eid, 'promotion': 'shoot_boxing', 'date': d, 'name': methods.event_name(x['ev'].most_common(1)[0][0]) if x['ev'] else 'シュートボクシング', 'venue': x['venue'], 'sources': ''}
            sb_day[d].append(eid)
        if x['venue'] and not events[eid].get('venue'):
            events[eid]['venue'] = x['venue']
        for u in sorted(x['src']):
            if u not in (events[eid].get('sources') or '').split():
                events[eid]['sources'] = ((events[eid].get('sources') or '') + ' ' + u).strip()
        cur = bouts[eid]
        lk = lambda n: re.sub(r'[ーｰ－]', '', sbn(alias(n)))   # 「アンディー・サワー」と「アンディ・サワー」のような長音の有無は同じとみなす
        a1, a2 = lk(x['a']), lk(x['b'])
        def same(b):
            c1, c2 = lk(b.get('fighter1')), lk(b.get('fighter2'))
            for p1, p2 in ((c1, c2), (c2, c1)):
                if (p1 == a1 and p2 and a2 and (p2.startswith(a2) or a2.startswith(p2))) or (p2 == a2 and p1 and a1 and (p1.startswith(a1) or a1.startswith(p1))):
                    return True
                # 片方が同じで、もう片方が「北岡孝人」と「北岡考人」のように似ている（または同じラウンドで決着）なら同じ試合
                # （同じラウンドで決着、は同じ記事の表から足した2試合には使わない。1つの記事の表に同じ試合は2回載らず、トーナメントで同じ日に2試合した選手がいるため）
                rr = x['r'] and str(b.get('round') or '') == x['r'] and not (x['src'] & wk_added.get(id(b), set()))
                if p1 == a1 and p2 and a2 and (difflib.SequenceMatcher(None, p2, a2).ratio() >= 0.4 or rr):
                    return True
                if p2 == a2 and p1 and a1 and (difflib.SequenceMatcher(None, p1, a1).ratio() >= 0.4 or rr):
                    return True
            return False
        if any(frozenset((sbn(b.get('fighter1')), sbn(b.get('fighter2')))) == _pair or same(b) for b in cur):
            continue
        w = '' if x['bad'] else {'w': '1', 'l': '2', 'd': 'draw'}.get(x['res'], '')
        nmax = max([int(b['match_no']) for b in cur if str(b.get('match_no') or '').isdigit() and int(b['match_no']) < 9000] or [0])
        b = {'event_id': eid, 'match_no': str(nmax + 1), 'fighter1': alias(x['a']), 'fighter2': alias(x['b']), 'fighter1_id': '', 'fighter2_id': '',
             'winner': w, 'method': x['m'], 'round': x['r'], 'time': x['t'], 'weight': '', 'note': '', 'rule': 'キック', 'title': '', 'tnote': ''}
        for k in ('1', '2'):
            hit = by_name.get(norm(b[f'fighter{k}']), [])
            if len(hit) == 1:
                b[f'fighter{k}_id'] = hit[0]
        cur.append(b)
        wk_added[id(b)] = x['src']
        nwk += 1
    print(f'Wikipedia の戦績表から足したシュートボクシングの試合: {nwk}')
    # 同じように、2020年以前の日本のキックの団体（全日本キック・新日本キック・MA日本キック・NJKF・J-NETWORK・NKB・REBELS・KNOCK OUT など KWP の団体）の試合も Wikipedia の選手の記事の戦績表から足す（96回目）。
    # 大会名の欄に団体名が書かれている行だけ。その日のキックの大会のどれかに同じ組み合わせ（似た名前を含む）があれば足さない。
    # 両方の選手の記事に載っていて勝敗が食い違えば勝者を空にする。その日のその団体の大会が無ければ大会を作る（大会番号 kw＋団体の略＋日付）
    KWP = [('martial_arts_japan_kickboxing_federation', 'ma', r'MA日本キック|マーシャルアーツ日本キック|MAキック'),
           ('ajkf', 'aj', r'全日本キックボクシング連盟|全日本キック(?!ボクシング協会)'), ('new_japan_kickboxing', 'sn', r'新日本キック'),
           ('njkf', 'nj', r'ニュージャパンキック|NJKF'), ('j_network', 'jn', r'J-NETWORK|J－NETWORK'), ('nkb', 'nk', r'(?<![全新ツA])日本キックボクシング連盟|NKB'),
           ('m1_muaythai', 'm1', r'M-1 ?FAIRTEX|M-1ムエタイ|M-1 ムエタイ'), ('ikusa', 'ik', r'IKUSA'),
           ('rebels', 're', r'REBELS'), ('knockout', 'ko', r'KNOCK OUT'), ('wpmf_japan', 'wp', r'WPMF'), ('japan_kickboxing_innovation', 'in', r'INNOVATION|イノベーション'), ('japan_kickboxing_association', 'ja', r'ジャパンキック'),
           ('k1', '', r'K-1'), ('deep_kick', '', r'DEEP☆KICK'), ('bigbang', '', r'Bigbang|BigBang|ビッグバン'),
           ('hoost_cup', '', r'HOOST CUP'), ('bom', '', r'BOM|The Battle Of Muaythai'), ('muay_lok', '', r'ムエローク|Muay Lok')]   # 大会を作らず、その日の大会に足すだけ（略が空）   # K-1 は団体名の欄で海外の大会と分けられないので、その日（前後1日）に K-1 の大会があるときだけそこに足す（大会は作らない）
    KWSAME = {'k1': ('k1', 'k1_max')}   # Krush・RISE は公式の結果が全部あるので足さない
    kwk = {}
    # data/fandom_wiki/rows.tsv：格闘技 Wiki（bout.fandom.com/ja。2011年ごろの日本語版 Wikipedia の格闘家の記事の写し）の戦績表のうち、
    # 今の Wikipedia の記事（data/sb_wiki/rows.tsv）に無い試合（記事が消えた選手・今の記事から消えた行。106回目、fetchers/fandom_wiki.py）。出典は格闘技 Wiki の記事
    KWROWS = wiki_rows() + read_tsv(os.path.join(DATA, 'fandom_wiki', 'rows.tsv'))
    kwn = collections.Counter((r['page'], r.get('date') or '') for r in KWROWS)
    for r in KWROWS:
        d, evn = r.get('date') or '', re.sub(r'\s*【[^】]*】\s*', ' ', r.get('event') or '').strip()
        if not d or d >= '2021-01-01' or (d >= '2014-01-01' and re.search(r'K-1', evn)) or SBK.search(evn) or re.search(r'総合|MMA|プロレス', r.get('section') or '') or re.search(r'K-1甲子園|海外|タイ・|[（(]タイ|バンコク|ラジャダムナンスタジアム|ルンピニースタジアム|オランダ|イタリア|韓国|中国|アメリカ|フランス|ラスベガス|カナダ|Capitale', evn):
            continue
        pr = next(((p, ab) for p, ab, rx in KWP if re.search(rx, evn)), None)
        if not pr or re.search(r'アマ|ヤング|Young|記者会見|エキシ|ジュニア|キッズ', evn + ' ' + (r.get('section') or '')) or re.search(r'不戦|判定なし|エキシ|ノーコンテスト|無効|一本|固め|絞め|チョーク|タップ', r.get('method') or '') or kwn[(r['page'], d)] >= (3 if d >= '2010' else 4):
            continue   # アマチュア・エキシビション・不戦勝は入れない。同じ記事の同じ日に3試合以上（2010年以降）はアマチュアのトーナメントが多いので入れない
        a, b0 = pn(r['page']), pn(re.sub(r'^[\W_]*\s', '', r.get('opponent') or '').strip())
        if not a or not b0:
            continue
        res = next((v for k, v in RES.items() if (r.get('result') or '').startswith(k)), '')
        meth = r.get('method') or ''
        rd = re.search(r'(\d+)R', meth)
        tm = re.search(r'(\d+:\d{2})', meth)
        m2 = re.sub(r'^時\s*', '', re.sub(r'\d+分\s*\d+R\s*(終了)?\s*|\d+R\s*(終了後?)?\s*|\d+:\d{2}秒?\s*', '', meth).strip())
        k = (d, frozenset((sbn(a), sbn(b0))))
        x = kwk.setdefault(k, {'d': d, 'a': a, 'b': b0, 'res': res, 'm': m2, 'r': rd[1] if rd else '', 't': tm[1] if tm else '', 'ev': collections.Counter(), 'src': set(), 'bad': False, 'pr': pr})
        x['ev'][evn] += 1
        x['src'].add(r.get('src') or 'https://ja.wikipedia.org/wiki/' + urllib.parse.quote(r['page'].replace(' ', '_')))
        if x['a'] != a:
            res = {'w': 'l', 'l': 'w'}.get(res, res)
        if res and x['res'] and res != x['res']:
            x['bad'] = True
        x['res'] = x['res'] or res
        for kk, vv in (('m', m2), ('r', rd[1] if rd else ''), ('t', tm[1] if tm else '')):
            x[kk] = x[kk] or vv
    day_all = collections.defaultdict(list)
    for eid, e in events.items():
        day_all[e['date']].append(eid)
        mnd = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', e.get('name') or '')   # Krush-EX の公式の日付が大会名の日付と違うもの（後で大会名の日付に直る）
        if mnd:
            dn = f'{mnd[1]}-{int(mnd[2]):02d}-{int(mnd[3]):02d}'
            if dn != e['date']:
                day_all[dn].append(eid)
    nkw = collections.Counter()
    kw_added = {}
    KW_LOG = []
    for (d, _pair), x in sorted(kwk.items(), key=lambda kv: kv[0][0]):
        promo, ab = x['pr']
        lk = lambda n: re.sub(r'[ーｰ－・\s"“”\'’.．]', '', sbn(alias(n)))
        a1, a2 = lk(x['a']), lk(x['b'])
        sim = lambda p, q: bool(p and q) and (p == q or difflib.SequenceMatcher(None, p, q).ratio() >= 0.6 or (len(p) >= 3 and len(q) >= 3 and p[:2] == q[:2] and not re.match(r'[ァ-ヶA-Za-z]', p)))   # 鈴木充／鈴木ミツル（日本人の姓が同じ。両方の名前を比べるときだけ）
        simr = lambda p, q: bool(p and q) and (p == q or difflib.SequenceMatcher(None, p, q).ratio() >= 0.6)
        def same_kw(b):
            c1, c2 = lk(b.get('fighter1')), lk(b.get('fighter2'))
            for p1, p2 in ((c1, c2), (c2, c1)):
                for q1, q2, s1, s2 in ((p1, p2, a1, a2), (p2, p1, a2, a1)):
                    if q1 == s1 and q2 and s2 and (q2.startswith(s2) or s2.startswith(q2) or difflib.SequenceMatcher(None, q2, s2).ratio() >= 0.4):
                        return True
            return False
        # 前からある試合：どちらか一人でも同じ名前の選手の試合がその日（前後1日）にあれば足さない（記事名がリングネームと違う選手が多い：アマラ忍＝白鳥忍、羅紗陀＝赤十字竜、佐藤友則＝TOMONORI など）
        # Wikipedia から足した試合どうしは、組み合わせが似ているときだけ同じとみなす（トーナメントで同じ日に2試合した選手がいるため）
        def dup(b):
            c1, c2 = lk(b.get('fighter1')), lk(b.get('fighter2'))
            if (sim(a1, c1) and sim(a2, c2)) or (sim(a1, c2) and sim(a2, c1)):   # 両方の名前が似ている（富平辰文／富平辰丈、田嶋はる／田島はる）
                return True
            if (events.get(b.get('event_id')) or {}).get('promotion', '').endswith(('_ama', '_grappling')):   # アマチュア修斗などの同じ日の大会に名前の似た別の人がいても（川口雄太郎と川口雄介、2010年9月）、片方だけ似ているなら別の試合（作業F、2026-12-15）
                return False
            if id(b) in kw_added:
                if x['src'] & kw_added[id(b)]:
                    return False
                # 別の選手の記事から足した試合：一人が同じ名前で、ラウンドが同じで、その選手の勝ち負けも同じなら同じ試合（アマラ忍＝花戸忍 の記事と 大宮司進 の記事）
                w0 = {'w': '1', 'l': '2', 'd': 'draw'}.get(x['res'], '')
                for side, nm in (('1', c1), ('2', c2)):
                    for mine, myw in ((a1, w0), (a2, {'1': '2', '2': '1'}.get(w0, w0))):
                        if simr(nm, mine) and str(b.get('round') or '') == x['r'] and (x['r'] or sorted(re.sub(r'\D', '', b.get('method') or '')) == sorted(re.sub(r'\D', '', x['m']))):
                            bw = b.get('winner') or ''
                            mine_won = (myw == '1')
                            side_won = (bw == side)
                            if bw and myw and (bw == 'draw') == (myw == 'draw') and (bw == 'draw' or mine_won == side_won):
                                return True
                return same_kw(b)
            return any(simr(p, q) for p in (a1, a2) for q in (c1, c2))
        if any(dup(b) for de in profiles.near(d) for e0 in day_all.get(de, ()) for b in bouts[e0]):
            continue
        eid = next((e0 for de in profiles.near(d) for e0 in day_all.get(de, ()) if events[e0].get('promotion') in KWSAME.get(promo, (promo,))), '')
        if not ab:   # K-1：その日の K-1 の大会のうち、大会名に同じ言葉（地名・副題など）のある大会だけ（同じ日に別の国の K-1 の大会がある）
            CW = {'WORLD', 'GRAND', 'PRIX', 'FIGHTING', 'NETWORK', 'FINAL', 'ROUND', 'TOURNAMENT', '開幕戦', '決勝戦', '世界', '予選', '大会', '日本', '世界最強', '決定'}
            tok = lambda t: {w for w in re.findall(r'[A-Z]{4,}|[ァ-ヶ一-龥]{2,}', unicodedata.normalize('NFKC', t or '').upper()) if w not in CW}
            wt = tok(x['ev'].most_common(1)[0][0] if x['ev'] else '')
            eid = next((e0 for de in profiles.near(d) for e0 in day_all.get(de, ()) if events[e0].get('promotion') in KWSAME.get(promo, (promo,)) and wt & tok(events[e0].get('name'))), '')
            if not eid:
                continue
        if not eid:   # 記事の日付が数日ずれていることがある（REBELS.54）：前後7日に同じ団体の、大会名の番号まで同じ大会があればそこに入れる
            evk = re.sub(r'[^0-9A-Za-z]', '', unicodedata.normalize('NFKC', x['ev'].most_common(1)[0][0] if x['ev'] else '')).upper()
            dd0 = datetime.date.fromisoformat(d)
            for k0 in range(-7, 8):
                for e0 in day_all.get((dd0 + datetime.timedelta(days=k0)).isoformat(), ()):
                    nk0 = re.sub(r'[^0-9A-Za-z]', '', unicodedata.normalize('NFKC', events[e0].get('name') or '')).upper()
                    if events[e0].get('promotion') == promo and len(nk0) >= 6 and re.search(r'\d', nk0) and (nk0 in evk or evk in nk0) and not eid:
                        eid = e0
            if not eid:   # 2つの団体の合同の大会（「KICK the KICK 1999 Stage III」が全日本キックと J-NETWORK の記事に別々に書かれている）：同じ日に Wikipedia から作った名前の似た大会があればそこに入れる
                nm0 = re.sub(r'[^0-9A-Za-z]', '', unicodedata.normalize('NFKC', x['ev'].most_common(1)[0][0] if x['ev'] else '')).upper()
                eid = next((e0 for e0 in day_all.get(d, ()) if e0.startswith('kw') and len(nm0) >= 8 and difflib.SequenceMatcher(None, nm0, re.sub(r'[^0-9A-Za-z]', '', unicodedata.normalize('NFKC', events[e0].get('name') or '')).upper()).ratio() >= 0.7), '')
            if eid and any(dup(b) for b in bouts[eid]):
                continue
        if not eid:
            eid = 'kw' + ab + d.replace('-', '')
            vr = next((r0 for r0 in read_tsv(os.path.join(DATA, 'venues.tsv')) if r0.get('event_id') == eid), {})   # data/venues.tsv に会場を書いておけば入る
            events[eid] = {'event_id': eid, 'promotion': promo, 'date': d, 'name': methods.event_name(x['ev'].most_common(1)[0][0]) if x['ev'] else '', 'venue': (vr.get('venue') or '').strip(), 'sources': (vr.get('source_url') or '').strip()}
            day_all[d].append(eid)
        for u in sorted(x['src']):
            if u not in (events[eid].get('sources') or '').split():
                events[eid]['sources'] = ((events[eid].get('sources') or '') + ' ' + u).strip()
        cur = bouts[eid]
        w = '' if x['bad'] else {'w': '1', 'l': '2', 'd': 'draw'}.get(x['res'], '')
        nmax = max([int(b['match_no']) for b in cur if str(b.get('match_no') or '').isdigit() and int(b['match_no']) < 9000] or [0])
        b = {'event_id': eid, 'match_no': str(nmax + 1), 'fighter1': alias(x['a']), 'fighter2': alias(x['b']), 'fighter1_id': '', 'fighter2_id': '',
             'winner': w, 'method': x['m'], 'round': x['r'], 'time': x['t'], 'weight': '', 'note': '', 'rule': 'キック', 'title': '', 'tnote': ''}
        for k in ('1', '2'):
            hit = by_name.get(norm(b[f'fighter{k}']), [])
            if len(hit) == 1:
                b[f'fighter{k}_id'] = hit[0]
        cur.append(b)
        kw_added[id(b)] = x['src']
        nkw[promo] += 1
        KW_LOG.append((eid, events[eid]['date'], events[eid].get('name') or '', b['fighter1'], b['fighter2'], w, b['method'], ' '.join(sorted(x['src']))))
    print(f'Wikipedia の戦績表から足した2020年以前のキックの団体の試合: {sum(nkw.values())} {dict(nkw)}')
    globals()['KW_LOG'] = KW_LOG
    add_sherdog_overseas(events, bouts, fighters, site)
    add_overseas_kick(events, bouts)
    # 判定の数字は勝った選手の側を先に書く（「判定0-3」で青の勝ちなら「判定3-0」）
    for bl in bouts.values():
        for b in bl:
            if (b.get('method') or '').startswith('+延長') and '判定' in b['method']:   # 選手名鑑の「+延長R終了 判定3-0」「+延長1R 判定5-0」→「延長判定3-0」（112回目）
                b['method'] = re.sub(r'^\+延長[^判]*?(?:延長)?判定\s*', '延長判定', b['method'])
            if b.get('winner') in ('1', '2') and b.get('method'):
                b['method'] = winner_first_votes(b['method'])
    # 個別の訂正
    fix_miss = []   # どの試合にも当たらなかった訂正（まとめる前の別の大会番号の試合など）。_site/data/fixes_unmatched.tsv に書き出す
    # data/fixes_official.tsv：公式の結果ページを取り込みの道具（fetchers/official_rt.py）で読んで埋めた R・時間（同じ形。作業5 2026-12-23）
    for f in [rule_fix(x) for x in read_tsv(os.path.join(DATA, 'fixes.tsv')) + read_tsv(os.path.join(DATA, 'fixes_official.tsv'))]:
        n_hit, hits = 0, []
        hitb = []   # 当たった試合（あとで exclude.tsv で消える二重の行だけに当たった訂正を見つけるため。作業5 2027-01-02）
        FIXHITB.append((f, hitb))
        if f['event_id'] not in bouts and f['event_id'] in MERGED_TO:
            # まとめて無くなった大会の行は、まとめ先の試合に当てる（番号の行は、まとめる前のその大会のその番号だった試合にだけ。作業5 2026-12-26）
            f = dict(f, event_id=MERGED_TO[f['event_id']], _src=f['event_id'])
        for b in bouts.get(f['event_id'], []):
            mn = str(f['match_no'])
            if f.get('_src') and not mn.startswith('name:'):
                hit = (f['_src'], mn) in (b.get('_from') or [])
            else:
                hit = (mn[5:] in (b.get('fighter1') or '') + ' ' + (b.get('fighter2') or '')) if mn.startswith('name:') else str(b.get('match_no')) == mn   # 「name:選手名」なら名前で試合を特定する
            if hit and f['field'] in ('weight', 'title', 'note', 'public_note', 'rule', 'round', 'time', 'method', 'fighter1_id', 'fighter2_id', 'champ_holder'):
                b.setdefault(f['field'], '')   # 海外の記録サイトから入った試合には階級などの欄が無いことがある
            if hit and f['field'] in b:
                if f['field'] in ('fighter1', 'fighter2') and b[f['field']] and b[f['field']] != f['value']:
                    b.setdefault('_orig' + f['field'][-1], b[f['field']])   # 直す前の名前（所属の行を探すときに使う。87回目）
                hits.append(f"{b.get('fighter1')} vs {b.get('fighter2')}〔前は「{b[f['field']] or ''}」〕")
                hitb.append(b)
                b[f['field']] = f['value']
                if f['field'] == 'time' and f['value'].strip() in ('0:00', '00:00'):
                    b['_t0'] = 1   # 出典に「3R 0:00」（ラウンドの始まる前の TKO など）と書いてあると手で入れた時間は空にしない（作業12 から・作業5 2026-12-26）
                n_hit += 1
        if n_hit > 1 and f['field'] not in ('note', 'public_note', 'rule'):
            FIXMULTI.append(dict(f, hits=' / '.join(hits)))   # 試合番号が重なっている大会で、2つ以上の試合に当たった訂正（別の試合まで書き換えているかもしれない。作業B 10回目）
        if not n_hit and str(f['match_no']).startswith('name:'):
            # 名前の書き方違い（「マイティー・モー」と「マイティ・モー」など、aliases.tsv でそろえる前の名前）でも探す。
            # 「name:選手A 選手B」の各部分が、表記をそろえた名前で試合の2人のどちらかとちょうど同じで、それが1試合だけのときに当てる
            parts = [norm(alias(p)) for p in str(f['match_no'])[5:].split(' ') if p]
            cand = [b for b in bouts.get(f['event_id'], [])
                    if parts and all(p in (norm(alias(b.get('fighter1') or '')), norm(alias(b.get('fighter2') or ''))) for p in parts)]
            if not cand:   # 空白のあるローマ字の名前（「name:Lee Suna 川村竜子」など）は、2人の名前をつなげた形で比べる（作業G 2026-12-15）
                w = re.sub(r'[\s　]', '', str(f['match_no'])[5:])
                nm2 = lambda b: [re.sub(r'[\s　]', '', x + y) for x, y in ((b.get('fighter1') or '', b.get('fighter2') or ''), (alias(b.get('fighter1') or ''), alias(b.get('fighter2') or '')))]
                cand = [b for b in bouts.get(f['event_id'], []) if w in nm2(b)]
                if not cand:   # 異体字だけ違うもの（「吉田 滝介 齊藤優」と「齋藤 優」）
                    cand = [b for b in bouts.get(f['event_id'], []) if w.translate(ITAIJI) in [x.translate(ITAIJI) for x in nm2(b)]]
            if not cand and parts:   # 異体字だけ違う名前（「齊藤優」と「齋藤 優」など）も、同じ大会の中で1試合だけなら当てる（作業5 2026-12-26）
                pi = [p.translate(ITAIJI) for p in parts]
                cand = [b for b in bouts.get(f['event_id'], [])
                        if all(p in (norm(alias(b.get('fighter1') or '')).translate(ITAIJI), norm(alias(b.get('fighter2') or '')).translate(ITAIJI)) for p in pi)]
            if not cand and parts and f['event_id'] in events:
                # まとめる前は同じ日・同じ団体の別の大会番号に入っている試合（あとで1つの大会にまとめられるもの）も探す
                e0 = events[f['event_id']]
                for k2, e2 in events.items():
                    if k2 != f['event_id'] and e2.get('date') == e0.get('date') and e2.get('promotion') == e0.get('promotion'):
                        cand += [b for b in bouts.get(k2, [])
                                 if all(p in (norm(alias(b.get('fighter1') or '')), norm(alias(b.get('fighter2') or ''))) for p in parts)]
            if not cand and parts:   # same_person.tsv で同じ人とした別の書き方の名前（aliases.tsv から移した名前など。作業4 の頼み・作業5 39回目）
                spk = lambda n: frozenset(sp_group(re.sub(r'[\s　]', '', alias(n or ''))))
                ps2 = [spk(p) for p in str(f['match_no'])[5:].split(' ') if p]
                cand = [b for b in bouts.get(f['event_id'], []) if all(p in (spk(b.get('fighter1')), spk(b.get('fighter2'))) for p in ps2)]
            if len(cand) == 1 and f['field'] in ('weight', 'title', 'note', 'public_note', 'rule', 'round', 'time', 'method', 'champ_holder'):
                cand[0].setdefault(f['field'], '')
            if len(cand) == 1 and f['field'] in cand[0]:
                if f['field'] in ('fighter1', 'fighter2') and cand[0][f['field']] and cand[0][f['field']] != f['value']:
                    cand[0].setdefault('_orig' + f['field'][-1], cand[0][f['field']])
                cand[0][f['field']] = f['value']
                if f['field'] == 'time' and f['value'].strip() in ('0:00', '00:00'):
                    cand[0]['_t0'] = 1
                n_hit = 1
                hitb.append(cand[0])
        if not n_hit:
            fix_miss.append(f)
    FIXMISS[:] = fix_miss
    if fix_miss:
        print(f'注意: data/fixes.tsv のうち {len(fix_miss)} 行がどの試合にも当たらなかった（_site/data/fixes_unmatched.tsv）')
    # JBJJF のトーナメント表（Google スプレッドシート）の区分の見出しの試合時間（「アダルト茶帯フェザー級,-67.5kg,,8分」）。
    # JBJJF の大会は「試合は IBJJF が定めるブラジリアン柔術ルールに基づいて行われます」（大会の案内）で、IBJJF ルールは1本の試合で延長が無いので、
    # その表から入った試合の R を 1 に、ポイント・アドバンテージ・レフェリー判定で終わった試合の時間を区分の試合時間にする（作業8 2026-12-26。
    # 表は data/jbjjf_div_times.tsv：event_id・division・minutes・source。fetchers/jbjjf_div_times.py で作る）。data/fixes.tsv で入れた R・時間はそのまま（fixes のあとに動かすので、fixes で入った決まり手の時間も入る）。
    jdt = {(r['event_id'], r['division']): r['minutes'] for r in read_tsv(os.path.join(DATA, 'jbjjf_div_times.tsv')) if r.get('minutes')}
    njr = njt = 0
    jdt_ev = {k[0] for k in jdt}
    for eid in jdt_ev & set(bouts):
        for b in bouts[eid]:
            _wj = b.get('weight') or ''
            if '/' in _wj and re.search(r'[A-Za-z]', _wj):   # BJJ Metrics の英語の区分（作業8 2026-12-30）
                _wj = div_ja(_wj)
            _dv = re.sub(r'\s+', '', re.sub(r'（[^）]*）$', '', _wj.split('・')[0]))
            # 表の区分が「(No-Gi)アダルト青帯…」、試合の区分が「ノーギアダルト青帯…」の大会がある（修斗杯 2024 大阪。作業8 2026-12-26）
            mins = jdt.get((eid, _dv)) or (jdt.get((eid, '(No-Gi)' + _dv[3:])) if _dv.startswith('ノーギ') else None)
            if not mins or re.search(r'不戦|欠場|棄権|失格|反則|ノーコンテスト|無効|没収', b.get('method') or '') or b.get('winner') not in ('1', '2'):
                continue
            if not (b.get('round') or '').strip():
                b['round'] = '1'
                njr += 1
            if not (b.get('time') or '').strip() and re.match(r'(ポイント|アドバンテージ|レフェリー判定|判定)', b.get('method') or ''):
                b['time'] = f'{int(mins)}:00'
                njt += 1
    print('JBJJF のトーナメント表の区分の試合時間で入れた R・時間:', njr, njt)
    # IBJJF の大会（団体 ibjjf）の柔術の試合は、IBJJF のルールブック（General Competition Guidelines の Article 1 の試合時間の表、
    # 勝敗は「ポイント→アドバンテージ→ペナルティ→レフェリー判定」で延長・サドンデスが無い）なので R を 1 にする（リーダーの答え 2026-12-26 13:50。作業8）。
    # 時間は入れない（ルールブックの表に「決勝は試合時間の2倍」の欄があり、どの試合が決勝か分からない試合が多いため）。不戦・失格・反則・棄権などは除く。
    nir = 0
    for eid, bl in bouts.items():
        ev = events.get(eid) or {}
        # JBJJF の大会も同じ（https://www.jbjjf.com/rules/ibjjfrule/「JBJJFでは、IBJJF公式ルールブックを、JBJJF主催・公認大会において採用しています」）。ADCC の名の大会は ADCC ルール（延長あり）なので除く
        if ev.get('promotion') not in ('ibjjf', 'jbjjf') or re.search(r'Pro League|Grand Prix|Super ?fight|Superliga|ADCC|BJJ PRO', ev.get('name') or '', re.I):
            continue
        for b in bl:
            if (b.get('round') or '').strip() or not (b.get('rule') or '').startswith('柔術') or b.get('winner') not in ('1', '2'):
                continue
            if re.search(r'不戦|欠場|棄権|失格|反則|ノーコンテスト|無効|没収|DQ|W\.?O', b.get('method') or '', re.I):
                continue
            b['round'] = '1'
            nir += 1
    # ポイント・アドバンテージ・レフェリー判定で終わった試合の時間は、IBJJF のルールブック（2015年2月の版から。General Competition Guidelines の Article 1 の表）の
    # 区分の試合時間：アダルト 白5・青6・紫7・茶8・黒10分、ジュブナイル 5分、マスター1 白・青5・紫・茶・黒6分、マスター2〜7 5分。
    # JBJJF のトーナメント表の区分の見出しの時間（data/jbjjf_div_times.tsv の約2万区分）とも全部合う。2015年より前の大会と、区分の帯・年齢が分からない試合は入れない（作業8 2026-12-26）
    nit = 0
    for eid, bl in bouts.items():
        ev = events.get(eid) or {}
        if ev.get('promotion') not in ('ibjjf', 'jbjjf') or (ev.get('date') or '')[:4] < '2015' or re.search(r'Pro League|Grand Prix|Super ?fight|Superliga|ADCC|BJJ PRO', ev.get('name') or '', re.I):
            continue
        for b in bl:
            if (b.get('time') or '').strip() or b.get('round') != '1' or not (b.get('rule') or '').startswith('柔術') or b.get('winner') not in ('1', '2'):
                continue
            if not re.match(r'(ポイント|アドバンテージ|レフェリー判定|判定)', b.get('method') or ''):
                continue
            # IBJJF の大会の決勝（と、回戦の分からない試合）は時間を入れない。ルールブックの写しの表に「決勝は試合時間の2倍」に読める欄があり、
            # 確かでないため（リーダーの答え 2026-12-26 19:50 ①。R＝1 は残す。JBJJF は表の区分の時間が決勝も同じなのでそのまま。作業8）
            if ev.get('promotion') == 'ibjjf' and (re.search(r'決勝', b.get('mat') or '') and not re.search(r'準', b.get('mat') or '') or not (b.get('mat') or '').strip()):
                continue
            _wj = b.get('weight') or ''
            if '/' in _wj and re.search(r'[A-Za-z]', _wj):   # BJJ Metrics の試合の区分は英語（「Male / Adult / Black / Rooster」）なので日本語の書き方にしてから見る（作業8 2026-12-30）
                _wj = div_ja(_wj)
            m = re.match(r'(?:ノーギ)?(?:女子)?(アダルト|ジュブナイル|マスター([1-7]))(?:女子)?(白|青|紫|茶|黒)帯', re.sub(r'\s+', '', _wj))
            if not m:
                continue
            if m[1] == 'アダルト':
                mins = {'白': 5, '青': 6, '紫': 7, '茶': 8, '黒': 10}[m[3]]
            elif m[1] == 'ジュブナイル':
                mins = 5
            elif m[2] == '1':
                mins = 5 if m[3] in '白青' else 6
            else:
                mins = 5
            b['time'] = f'{mins}:00'
            nit += 1
    print('IBJJF・JBJJF の大会の柔術の試合で R を 1 にした（IBJJF のルールブックに延長なし）:', nir, '判定の時間（ルールブックの区分の試合時間）:', nit)
    # 海外の記録サイトの結果を一次情報として優先する（ユーザーの指示 2026-12-01）。fetchers/sherdog_match.py で同じ試合と分かったもの
    # （data/sherdog/bout_map.tsv）は、勝敗・R・時間をあちらに合わせ、決まり手は種類（KO・TKO・一本・判定など）が違うときだけあちらにする。直した内容は _site/data/sherdog_changes.tsv
    sdf = {(r['event_url'], r['f1_url'], r['f2_url']): r for r in read_tsv(os.path.join(DATA, 'sherdog', 'fights.tsv'))}
    kind = lambda m: next((k for k, rx in (('無効', r'無効|ノーコンテスト|No Contest'), ('ドロー', r'ドロー|引き分け|Draw'), ('判定', r'判定|Decision'), ('一本', r'一本|Submission|タップ'), ('TKO', r'TKO|レフェリーストップ|ドクターストップ'), ('KO', r'KO')) if re.search(rx, m or '', re.I)), '')
    SDCHG.clear()
    # 同じ大会に同じ試合番号が2つ以上あることがある（2日に分かれた大会をまとめたもの：PANCRASE 1997 NeoBlood など）。
    # 試合番号だけで選ぶと別の試合を直してしまうので、data/sherdog/fighter_map.tsv で選手番号が合う試合を選ぶ（合わないものは直さない）
    # また、bout_map の試合番号は「まとめた後の大会」のものなので、まとめる前のこの時点では別の試合を指すことがある（2026-12-02）。
    # 選手番号（f…）か、名前から作る番号（n…、norm した名前の md5）か、f番号の登録名で、少なくとも1人が合い、合わない人がいない試合だけを直す
    sd_ids = collections.defaultdict(set)
    for r in read_tsv(os.path.join(DATA, 'sherdog', 'fighter_map.tsv')):
        sd_ids[r['url']].add(r['fighter_id'])
    fid_name = {r['fighter_id']: norm(alias(r['name'])) for r in read_tsv(os.path.join(DATA, 'core', 'fighters.tsv'))}
    def sd_side(b, k, want):
        if not want:
            return None   # あちらの選手がこのサイトの誰か分からない
        i = b.get(f'fighter{k}_id')
        nm = norm(b.get(f'fighter{k}') or '')
        if i:
            return i in want
        nid = 'n' + hashlib.md5(nm.encode()).hexdigest()[:9]
        return nid in want or any(fid_name.get(w) == nm for w in want)
    def sd_ok(b, r):
        want = [sd_ids.get(r['f1_url'], set()), sd_ids.get(r['f2_url'], set())]
        if r.get('flip') == '1':
            want = want[::-1]
        res = [sd_side(b, 1, want[0]), sd_side(b, 2, want[1])]
        return False not in res and True in res
    # 公式の結果ページ・当時の結果記事で確かめて、あちらの結果（勝敗など）が違っていた試合は合わせない（data/sherdog_keep.tsv：event_id, match_no, fighter, note, source。2026-12-02）
    sd_keep = [(k['event_id'], str(k['match_no']), norm(k['fighter'])) for k in read_tsv(os.path.join(DATA, 'sherdog_keep.tsv'))] if os.path.exists(os.path.join(DATA, 'sherdog_keep.tsv')) else []
    def sd_kept(eid, b):
        # 試合番号の無い試合（この時点では空）は、表の match_no を 0 か空で書く（67回目）
        return any(e == eid and (m or '0') == str(b.get('match_no') or 0) and fn in (norm(b.get('fighter1') or ''), norm(b.get('fighter2') or '')) for e, m, fn in sd_keep)
    # 手で結んだ試合（data/sherdog_bout_links.tsv、bout_map の score が manual）は、選手番号が fighter_map に無くても（リングネームの選手など）、
    # 表に書いた2人の名前で試合を選ぶ（55回目。試合番号の無い試合は、この時点では空、bout_map では 0）
    sd_links = {(x['sd_event'], frozenset((x['f1_url'], x['f2_url']))): frozenset((norm(x['fighter1']), norm(x['fighter2'])))
                for x in read_tsv(os.path.join(DATA, 'sherdog_bout_links.tsv'))} if os.path.exists(os.path.join(DATA, 'sherdog_bout_links.tsv')) else {}
    for r in read_tsv(os.path.join(DATA, 'sherdog', 'bout_map.tsv')):
        f = sdf.get((r['sd_event'], r['f1_url'], r['f2_url']))
        if not f:
            continue
        lk = sd_links.get((r['sd_event'], frozenset((r['f1_url'], r['f2_url'])))) if r.get('score') == 'manual' else None
        if lk:
            cands = [b for b in bouts.get(r['event_id'], []) if str(b.get('match_no') or 0) == str(r['match_no'] or 0) and frozenset((norm(b.get('fighter1') or ''), norm(b.get('fighter2') or ''))) == lk and not sd_kept(r['event_id'], b)]
        else:
            cands = [b for b in bouts.get(r['event_id'], []) if str(b.get('match_no')) == str(r['match_no']) and sd_ok(b, r) and not sd_kept(r['event_id'], b)]
        if len(cands) != 1:
            continue
        for b in cands:
            w = f['winner']
            # あちらの決まり手が「Draw …」「No Contest …」なのに勝者が1になっている行がある（取り込みの読み違い）。決まり手のほうを信じる
            if re.match(r'\s*Draw', f.get('method') or '', re.I):
                w = 'draw'
            elif re.match(r'\s*No Contest', f.get('method') or '', re.I):
                w = 'nc'
            if r.get('flip') == '1' and w in ('1', '2'):
                w = '2' if w == '1' else '1'
            na = lambda v: '' if (v or '').strip().upper() in ('N/A', 'NA', '-') else v   # あちらの「N/A」（時間が書かれていない）は空とみなす
            # あちらの時間の「0:00」は、リングスの1995〜96年などで時間が分からない試合に入っている（公式の 14:19 などが 0:00 になっていた）。このサイトに時間があるときは合わせない（2026-12-02）
            nt = lambda v: '' if (re.fullmatch(r'0?0:00', (v or '').strip()) and (b.get('time') or '').strip()) or ((v or '').strip() and not re.fullmatch(r'\d{1,2}:\d\d', (v or '').strip())) else na(v)   # 「10:0」のような形の崩れた時間は使わない（2026-12-07）
            # あちらのラウンドの「0」も、リングスの1995〜98年などでラウンドが分からない試合に入っている。このサイトにラウンドがあるときは合わせない（2026-12-03）
            nr = lambda v: '' if (v or '').strip() == '0' and str(b.get('round') or '').strip() else na(v)
            new = {'winner': w if w else b.get('winner'), 'round': nr(f['round']) or b.get('round'), 'time': nt(f['time']) or b.get('time')}
            sm = methods.tidy(f['method']) if f.get('method') else ''
            if sm and kind(sm) and kind(sm) != kind(b.get('method')):
                new['method'] = sm
                # あちらが引き分けで、このサイトの決まり手が公式の「判定1-0」「判定1-1（19-19・…）」のような採点つきの判定のときは、
                # 「引き分け（判定・マジョリティ）」にせず、採点を残して「引き分け（判定1-0）」にする（2026-12-02）
                if kind(sm) == 'ドロー' and kind(b.get('method')) == '判定' and new['winner'] in ('draw', 'd'):
                    dm = methods.tidy('引き分け ' + (b.get('method') or ''))
                    if dm.startswith('引き分け（判定') and re.search(r'\d', dm):
                        new['method'] = dm
            elif sm and kind(sm) == kind(b.get('method')) and (b.get('method') or '').strip() in ('一本', 'TKO', 'KO', '判定') and '（' in sm:
                # このサイトの決まり手が「一本」「TKO」「KO」「判定」だけで、あちらに技・打撃の中身（判定は全員一致・スプリットなど）があるときは、あちらの書き方にする（89回目）
                new['method'] = sm
            for k, v in new.items():
                if v and str(v) != str(b.get(k) or ''):
                    SDCHG.append([r['event_id'], b.get('match_no'), b.get('fighter1'), b.get('fighter2'), k, b.get(k) or '', v])
                    b[k] = v
            break
    # 同じ団体・同じ日の大会で、出典が同じもの、または「海外の記録サイト」だけが出典のものは、1つの大会にまとめる（同じ試合は重ねない）
    byday = collections.defaultdict(list)
    # いろいろな団体の大会を集めた「海外のMMA大会」などは、同じ日・同じ名前（ラジャダムナン・スタジアム など）でも別の大会なので、まとめない（124回目）
    MIXED = {'overseas_mma', 'overseas_kick', 'kick_other', 'immaf'}
    for e in events.values():
        if not e.get('_nomerge') and e.get('promotion') not in MIXED:
            byday[(e['promotion'], e['date'])].append(e)
    _MV = {}   # 動かした試合の前と後の（大会番号, 試合番号）。公式の表などから読んだ所属（SBGYM）も一緒に動かす（下の2日間の大会のまとめのあとで直す。作業6 2026-12-24）
    for evs in byday.values():
        if len(evs) < 2:
            continue
        def src(e):
            return {t for t in (e.get('sources') or '').split() if t.startswith('http')}
        def jname(e, n=None):   # 日本の資料の名前（「ROMAN - …」のような海外式の名前でないもの）を優先
            n = n or e['name']
            return (not methods.headline(n), len(n.strip()) > 4, bool(re.search(r'[ぁ-んァ-ヶ一-龥]', n)), ' - ' not in n, len(src(e)))
        main = max(evs, key=jname)
        # data/event_fixes.tsv の name で名前を変えたため、残る番号が変わった大会（名前を変える前なら別の番号が残る）を
        # _site/data/sameday_name_main.tsv に出す（Dynamite!! 2003・2005・2006 の e04669→e02025 など。作業15 から・作業5 2026-12-26）。
        # 今ある番号を変えないため選び方はそのまま。大会名を直したら、この表に出た大会の番号で書いた fixes.tsv の行が当たっているか確かめる
        _m0 = max(evs, key=lambda e: jname(e, e.get('_name0')))
        if _m0 is not main:
            SAMEDAY_NAME.append((main['promotion'], main['date'], main['event_id'], main['name'], _m0['event_id'], _m0.get('_name0') or _m0['name']))
        for o in evs:
            if o is main:
                continue
            # 柔術は同じ日・同じ会場・同じトーナメント表で別の大会（ノービス選手権など）が行われるので、名前の違う大会はまとめない
            if o['promotion'] in (site.get('bjj_promotions') or []) and methods.event_name(o['name']) != methods.event_name(main['name']):
                continue
            same_su =o['promotion'] in (site.get('standup_promotions') or []) and not (re.search(r'第\d部', o['name']) and re.search(r'第\d部', main['name']))   # 立ち技は同じ日の同じ団体を1大会にまとめる
            # ただし片方が海外、片方が国内の会場の大会（2003年4月6日の K-1 山形とオランダの地区予選 など）はまとめない
            FRX = r'^(オランダ|アメリカ|米国|韓国|フランス|イタリア|スウェーデン|ロシア|オーストラリア|ドイツ|スイス|ブラジル|中国|タイ|イギリス|ポーランド|スペイン|ベルギー|チェコ|ハンガリー|クロアチア|ニュージーランド|ルーマニア|トルコ)'
            if same_su and o.get('venue') and main.get('venue') and bool(re.match(FRX, o['venue'])) != bool(re.match(FRX, main['venue'])):
                continue
            # 公式の結果ページが別々の大会（RISE と RISE ZERO が同じ日、NJKF の昼と夜の大会 など）はまとめない（90回目）
            if o.get('_offsrc') and main.get('_offsrc') and o['_offsrc'] != main['_offsrc']:
                continue
            # data/event_fixes.tsv の field=separate の出典の大会は、ここでもまとめない（2019年10月6日の KAMINARIMON 大森と福岡。作業B 17回目）
            if (src(o) ^ src(main)) & EVFIX_SEP:
                continue
            if not same_su and not (src(o) & src(main)) and src(o) and ' - ' not in o['name'] + main['name'] and not methods.headline(o['name']) and len(o['name'].strip()) > 4:
                continue
            main_id = main['event_id']
            have = {frozenset((norm(x['fighter1']), norm(x['fighter2']))) for x in bouts[main_id]}
            have |= {frozenset((x.get('fighter1_id'), x.get('fighter2_id'))) for x in bouts[main_id] if x.get('fighter1_id') and x.get('fighter2_id')}
            for x in bouts.pop(o['event_id'], []):
                k1 = frozenset((norm(x['fighter1']), norm(x['fighter2'])))
                k2 = frozenset((x.get('fighter1_id'), x.get('fighter2_id')))
                if k1 in have or (x.get('fighter1_id') and x.get('fighter2_id') and k2 in have):
                    continue
                _MV[(o['event_id'], str(x.get('match_no') or ''))] = (main_id, str(x.get('match_no') or ''))
                x['event_id'] = main_id
                bouts[main_id].append(x)
                have.add(k1)
            toks = (main.get('sources') or '').split()
            for t in (o.get('sources') or '').split():
                if t not in toks:
                    toks.append(t)
            main['sources'] = ' '.join(toks)
            if not main.get('venue'):
                main['venue'] = o.get('venue', '')
            EVMERGED[o['event_id']] = main_id   # まとめた大会 → まとめ先（gyms_unmatched.tsv の見張りで使う。作業8 2026-12-27）
            events.pop(o['event_id'], None)
    # 同じ団体・同じ名前で、日付が3日以内の大会（2日間開催など）は1つにまとめる（初日の日付にする）
    # （_MV は上の同じ日の大会のまとめで作ったもの。新人王戦の2日目の所属 約3,700人分が消えていた。作業6 2026-12-24）
    byname = collections.defaultdict(list)
    for e in events.values():
        if bouts.get(e['event_id']) and e.get('promotion') not in MIXED:
            byname[(e['promotion'], e['name'])].append(e)
    for evs in byname.values():
        if len(evs) < 2:
            continue
        evs.sort(key=lambda e: e['date'])
        main = evs[0]
        for o in evs[1:]:
            try:
                gap = (datetime.date.fromisoformat(o['date']) - datetime.date.fromisoformat(main['date'])).days
            except ValueError:
                continue
            # 会場が違うものは、名前が同じでも別の大会（「プロフェッショナル修斗公式戦」のような一般的な名前の別大会がある）
            v1, v2 = re.sub(r'\s', '', main.get('venue') or ''), re.sub(r'\s', '', o.get('venue') or '')
            # data/event_fixes.tsv の nomerge の大会（公式の結果ページも海外の記録サイトも1日ずつ別の大会のもの。パンクラスの 1994年の KING OF PANCRASE の2日目など）もまとめない（作業12 2026-12-25）
            # 新人王戦の予選は同じ大会名（「2007年度 東日本新人王」）で毎晩あるので、日付の違う夜をまとめない（1965-09-06 と 09-09 の後楽園ホールなどが
            # 初日の1大会になり、あとの夜の試合の日付が初日になっていた 約600夜・約2,200試合。作業5 41回目）
            if gap > 3 or (v1 and v2 and v1 not in v2 and v2 not in v1) or (gap > 0 and o.get('_nomerge')) or (gap > 0 and o.get('promotion') == 'boxing_shinjinou'):
                main = o
                continue
            n0 = len(bouts[main['event_id']])
            # 同じ日の同じ名前の大会（RISE 公式に同じ大会の結果ページが2つある RISE WEST.12 など）は、同じ組み合わせの試合を重ねない（91回目）
            have = {frozenset((norm(x['fighter1']), norm(x['fighter2']))) for x in bouts[main['event_id']]} if gap == 0 else set()
            # 日付のずれた Wikipedia の記事だけが出典の大会（KING OF KINGS TOUITSU 2008-12-23 が「河野雄大」の記事では12月26日）は、
            # 同じ2人（書き方違い：末広／末廣）で同じ勝ち方の試合を重ねない（作業5 2026-12-26）
            _wonly = all('wikipedia.org' in t for t in (o.get('sources') or '').split() if t.startswith('http')) and (o.get('sources') or '').strip()
            _aw = lambda x: (frozenset((norm(alias(x['fighter1'])), norm(alias(x['fighter2'])))), {'1': norm(alias(x['fighter1'])), '2': norm(alias(x['fighter2']))}.get(str(x.get('winner') or ''), str(x.get('winner') or '')))
            have_w = {_aw(x) for x in bouts[main['event_id']]} if gap > 0 and _wonly else set()
            for i, x in enumerate(bouts.pop(o['event_id'], [])):
                if frozenset((norm(x['fighter1']), norm(x['fighter2']))) in have or (have_w and _aw(x) in have_w):
                    continue
                _old = (o['event_id'], str(x.get('match_no') or ''))
                x['event_id'] = main['event_id']
                if str(x.get('match_no') or '').isdigit():
                    x['match_no'] = str(n0 + i + 1)
                _MV[_old] = (main['event_id'], str(x.get('match_no') or ''))
                bouts[main['event_id']].append(x)
            for t in (o.get('sources') or '').split():
                if t not in (main.get('sources') or '').split():
                    main['sources'] = ((main.get('sources') or '') + ' ' + t).strip()
            EVMERGED[o['event_id']] = main['event_id']
            events.pop(o['event_id'], None)
    for _j, (_e0, _m0, _n0, _g0) in enumerate(SBGYM):
        _k = (_e0, str(_m0))
        for _ in range(5):
            if _k not in _MV:
                break
            _k = _MV[_k]
        if _k != (_e0, str(_m0)):
            SBGYM[_j] = (_k[0], _k[1], _n0, _g0)
    # 柔術・グラップリング・エキシビションだけの大会は載せない（MMAの記録なので）
    gp = set(site.get('grappling_promotions') or []) | set(site.get('bjj_promotions') or []) | set(site.get('standup_promotions') or []) | set(site.get('keep_promotions') or [])   # QUINTET などグラップリングの団体は、そのまま載せる
    # 日本の大会は、キックやグラップリングの試合だけでも載せる（126回目。IGF の GENOME のキック、RED ZONE の組技、仙台の clubDEEP など、どこにも出ていなかった）。
    # 載せないのは、海外の団体（world_promotions）、エキシビションだけの大会と、同じ日の別の大会に同じ選手が出ているもの（Dynamite!! のキックの試合だけを集めた前の行など。もう片方に全部入っている）
    _world = set(site.get('world_promotions') or [])
    _only = {k for k in bouts if bouts[k] and all(b.get('rule') for b in bouts[k]) and (events.get(k) or {}).get('promotion') not in gp}
    _on = collections.defaultdict(set)
    for k, bl in bouts.items():
        if k not in _only:
            for b in bl:
                _on[(events.get(k) or {}).get('date')] |= {norm(b['fighter1']), norm(b['fighter2'])}
    for k in list(bouts):
        _e = events.get(k) or {}
        if k in _only and (_e.get('promotion') in _world or all(b.get('rule') == 'エキシビション' for b in bouts[k]) or any(norm(b[f]) in _on[_e.get('date')] for b in bouts[k] for f in ('fighter1', 'fighter2'))):
            DROPPED.append((k, events.get(k) or {}, len(bouts[k]), bouts[k][0]))
            del bouts[k]
            EVDROPPED.setdefault(k, '載せない大会（海外の団体のキック・組技だけ／エキシビションだけ／同じ日の別の大会と同じ選手。dropped_events.tsv）')
    # 立ち技の団体（K-1・SHOOT BOXINGなど）の大会で、MMAルールの試合があったものは名前に（MMAルールあり）と付ける
    su = set(site.get('standup_promotions') or [])
    for k, bl in bouts.items():
        e = events.get(k)
        if e and e.get('promotion') in su and any(not (b.get('rule') or '').strip() for b in bl) and 'MMAルールあり' not in e['name']:
            e['name'] = re.sub(r'（MMAは[^（）]*）', '', e['name']).strip() + '（MMAルールあり）'
    # 試合順が逆に記録されている大会（data/reorder.tsv：event_id, note）は番号を付け直す（メインが最後になるように）
    for x in read_tsv(os.path.join(DATA, 'reorder.tsv')):
        bl = bouts.get(x['event_id']) or []
        bl.sort(key=lambda b: int(b['match_no']) if str(b.get('match_no') or '').isdigit() else 0, reverse=True)
        for i, b in enumerate(bl, 1):
            b['match_no'] = str(i)
    # ジャパンキックボクシング協会の公式の結果一覧（fetchers/jka.py）には、所属選手が出た他の団体の大会（RISE182・NJKF・ONE など）の
    # 1〜2試合も大会として載っている。同じ日の別の大会に同じ組み合わせの試合があれば、そちらだけを残す（93回目）
    _day = collections.defaultdict(list)
    for k, e in events.items():
        _day[e.get('date')].append(k)
    for k in [k for k in list(events) if k.startswith('ja') and (events[k].get('promotion') == 'japan_kickboxing_association')]:
        oth = set()
        for k2 in _day.get(events[k].get('date'), []):
            if k2 != k and not k2.startswith('ja'):
                oth |= {frozenset((norm(b.get('fighter1')), norm(b.get('fighter2')))) for b in bouts.get(k2, [])}
        if not oth or k not in bouts:
            continue
        bouts[k] = [b for b in bouts[k] if frozenset((norm(b.get('fighter1')), norm(b.get('fighter2')))) not in oth]
        if not bouts[k]:
            bouts.pop(k, None)
            events.pop(k, None)
            EVDROPPED.setdefault(k, 'ほかの大会と同じ試合ばかりで消した')
    # 相手の名前が「-」の試合（ASJJF の対戦表の空いた枠）は試合ではないので入れない（作業A 122回目）
    for k in bouts:
        if any((b.get('fighter1') or '').strip() == '-' or (b.get('fighter2') or '').strip() == '-' for b in bouts[k]):
            bouts[k] = [b for b in bouts[k] if '-' not in ((b.get('fighter1') or '').strip(), (b.get('fighter2') or '').strip())]
    # 載せない大会・試合（data/exclude.tsv：event_id, fighter1, fighter2, reason。選手名が空なら大会ごと）…MMA以外の試合など
    for x in read_tsv(os.path.join(DATA, 'exclude.tsv')):
        k = x['event_id']
        if not (x.get('fighter1') or '').strip():
            bouts.pop(k, None)
            events.pop(k, None)
            EVDROPPED.setdefault(k, 'exclude.tsv で大会ごと外した')
        elif k in bouts:
            pair = frozenset((norm(x['fighter1']), norm(x['fighter2'])))
            n0 = len(bouts[k])
            EXREASON[(k, pair)] = x.get('reason') or ''
            if (x.get('keep_first') or '').strip():   # 5列目 keep_first に何か書くと、同じ組み合わせの最初の1試合を残して2つ目以降だけを外す（同じ試合が二重のとき。102回目）
                # keep_first が「last」なら、最後の1試合を残す（JBJJF の表で欠場の枠に選手を移したため、1回戦と準決勝に同じ2人の試合が出るときに準決勝を残す。作業8 2027-01-01）
                last = x['keep_first'].strip() == 'last'
                kept, nb = False, []
                for b in (reversed(bouts[k]) if last else bouts[k]):
                    if frozenset((norm(b['fighter1']), norm(b['fighter2']))) == pair:
                        if kept:
                            continue
                        kept = True
                    nb.append(b)
                bouts[k] = nb[::-1] if last else nb
                continue
            bouts[k] = [b for b in bouts[k] if frozenset((norm(b['fighter1']), norm(b['fighter2']))) != pair]
            # 理由の欄に「N試合の二重」と書いた行（同じ2人の試合が N 試合とも重複のもの。ねわざワールド84 の j089cc4bc など）は、その数を消しても注意を出さない（作業8 2026-12-26）
            _nd = re.search(r'(\d+)試合の二重', x.get('reason') or '')
            if n0 - len(bouts[k]) >= 2 and not (_nd and int(_nd[1]) == n0 - len(bouts[k])):   # 名前の書き方をそろえた（aliases.tsv）あとに、残すほうの試合まで消していないか
                print(f'注意: data/exclude.tsv の {k} {x["fighter1"]} vs {x["fighter2"]} で {n0 - len(bouts[k])} 試合を消した（重複を外すつもりなら残すほうも消えている）')
    # data/fixes.tsv の行で、当たった試合が全部 exclude.tsv で消えた（Wikipedia の戦績表から入った二重の行など）ものは、当たらなかった行（FIXMISS）に回す。
    # あとの段（名前をつないだあと）でもう一度名前で当てる。e08924 の「name:中川健太郎 KAZUTO」が消える二重の行にだけ当たって効いていなかった（作業5 2027-01-02 56回目）
    _alive = {id(b) for _bl in bouts.values() for b in _bl}
    for f, _hb in FIXHITB:
        if _hb and not any(id(b) in _alive for b in _hb) and f not in FIXMISS:
            # 残った同じ試合に同じ値がもう入っていれば害なし。そうでない行だけ書き出す（当て直しはしない：番号の行がほかの試合に当たる・選手番号が変わるので。作業5 2027-01-02）
            _nm = lambda b: {norm(b.get('fighter1') or ''), norm(b.get('fighter2') or '')} - {''}   # alias() はここで呼ばない（選手番号の選び方が変わった）
            _same = [b for b in bouts.get(f['event_id'], []) if any(_nm(b) & _nm(h) for h in _hb)]   # 残った試合のうち、2人のどちらかが同じもの
            _dup = any(re.search(r'二重|重複|同じ試合', EXREASON.get((f['event_id'], frozenset((norm(h.get('fighter1') or ''), norm(h.get('fighter2') or '')))), '')) for h in _hb)
            if _dup and not any(str(b.get(f['field']) or '') == str(f['value'] or '') for b in _same):   # 二重として消した試合だけ（キッズの試合などわざと消した試合の訂正は見ない）
                FIXGONE.append(dict(f, hits=' / '.join(f"{h.get('fighter1')} vs {h.get('fighter2')}" for h in _hb)))
    FIXHITB.clear()
    if FIXGONE:
        print(f'注意: data/fixes.tsv で、当たった試合が全部 exclude.tsv で消えて効いていない行: {len(FIXGONE)}（_site/data/fixes_gone.tsv。残った試合の名前で書き直す）')
    # タイトルマッチ・王座決定戦・次期挑戦者決定戦など（data/titles.tsv：promotion, date, fighter1_ja, fighter2_ja, label, source_url）
    titles = {}
    for t in read_tsv(os.path.join(DATA, 'titles.tsv')):
        if (t.get('label') or '').strip():
            titles[(t['date'], frozenset((norm(t['fighter1_ja']), norm(t['fighter2_ja']))))] = (t['label'].strip(), pub_note(t.get('note') or ''))
    for k in bouts:
        e = events.get(k) or {}
        for b in bouts[k]:
            if b.get('_bx') or b.get('_bxo'):   # ボクシングの世界戦・日本王座などは、取り込んだ題をそのまま使う
                continue
            b['title'], b['tnote'] = titles.get((e.get('date'), frozenset((norm(b['fighter1']), norm(b['fighter2'])))), ('', ''))
    # 空欄だったラウンド・時間・階級を、資料で確かめた値で埋める（data/fills.tsv：promotion, date, fighter1_ja, fighter2_ja, field, value）
    fills = {}
    for f in read_tsv(os.path.join(DATA, 'fills.tsv')):
        fills[(f['date'], frozenset((norm(f['fighter1_ja']), norm(f['fighter2_ja']))), f['field'])] = f['value']
    if fills:
        for k in bouts:
            if k in rep:   # 公式資料から作り直した大会には、ほかの資料からの補いを入れない
                continue
            e = events.get(k) or {}
            for b in bouts[k]:
                pair = frozenset((norm(b['fighter1']), norm(b['fighter2'])))
                for fld in ('round', 'time', 'weight'):
                    v = fills.get((e.get('date'), pair, fld))
                    if v and not (b.get(fld) or '').strip():
                        b[fld] = v
    bjjp = set(site.get('bjj_promotions') or [])
    for k in bouts:
        for b in bouts[k]:
            if re.fullmatch(r'[０-９]', str(b.get('round') or '').strip()):
                b['round'] = unicodedata.normalize('NFKC', str(b['round']).strip())   # 全角の「２」→「2」（79回目）
            b['method'], b['round'], b['time'] = methods.split_rt(b.get('method'), b.get('round'), b.get('time'))   # 決まり手の欄に書かれたラウンド・時間を欄に移す
            b['method'] = methods.tidy(b.get('method'))   # 決まり手の書き方をそろえる（methods.py）
            b['time'] = methods.time(b.get('time'))       # 時間の書き方をそろえる（「2分43秒」→「2:43」など）
            if re.fullmatch(r'[1-9]R', str(b.get('round') or '').strip()):
                b['round'] = str(b['round']).strip()[0]   # 「1R」→「1」（WARDOG の結果ページの書き方）
            if re.fullmatch(r'(?i)EXR?|延長R', str(b.get('round') or '').strip()):
                b['round'] = '延長'   # 英語の略「EXR」（RESILIENCE08 など）は「延長」にそろえる（作業5 2026-12-30 35回目）
            if b.get('winner') == 'draw' and (b.get('method') or '').strip() == '時間切れ':
                b['method'] = '引き分け（時間切れ）'
            # 引き分けの試合の決まり手が「判定1-1」「判定0-1（29-29・…）」だけのときは「引き分け（判定1-1）」の形にそろえる（2026-12-07）
            if b.get('winner') == 'draw' and re.match(r'判定(?!.*ドロー)', (b.get('method') or '').strip()):
                dm = methods.tidy('引き分け ' + b['method'].strip())
                if dm.startswith('引き分け（判定'):
                    b['method'] = dm
            # 引き分けの試合の「延長判定1-0」「延長判定1-1」「延長判定0-0」（勝ちの票が2つに届かない採点）は「引き分け（延長判定1-0）」に（RISE・NJKF。作業5 2026-12-26）
            dx = re.fullmatch(r'延長判定\s*(\d)\s*[-‐−–]\s*(\d)', (b.get('method') or '').strip()) if b.get('winner') == 'draw' else None
            if dx and max(int(dx[1]), int(dx[2])) < 2:
                b['method'] = f'引き分け（延長判定{dx[1]}-{dx[2]}）'
            # 「0ラウンド」「0:00」は資料に記録がないときの埋め草なので空欄（不明）にする
            if str(b.get('round') or '').strip() == '0':
                b['round'] = ''
            if str(b.get('time') or '').strip() in ('0:00', '00:00') and not b.get('_t0'):
                b['time'] = ''
            if (events.get(k) or {}).get('promotion') in ('kit', 'art', 'deepx', 'ifpro_gi'):   # プロ柔術・DEEP X：階級だけを書く（ノーギのときだけ「ノーギ」）
                w = re.sub(r'\s*[・/]\s*(柔術\s*[（(]道着[）)]|グラップリング\s*[（(][^）)]*[）)]|グラップリング$)', '', b.get('weight') or '')
                b['weight'] = re.sub(r'\s*[・/]\s*柔術\s*[（(]ノーギ[）)]', '', w).strip()
            elif (events.get(k) or {}).get('promotion') in bjjp:   # 柔術はカテゴリー名をそのまま（ルール名は書かない）
                b['weight'] = re.sub(r'\s*[・/]\s*柔術\s*[（(][^）)]*ルール[）)]|\s*[・/]\s*柔術ルール', '', b.get('weight') or '').strip()
                if b['weight']:   # 区分名を日本語の同じ書き方にそろえる（divja.py）
                    # かっこの中の「・」では分けない（「無差別（帯・体重の区分なし）」が「オープンクラス・体重の区分なし）」になっていた 30試合。作業5 2026-12-26）
                    _w, _d = b['weight'], 0
                    _i = next((i for i, ch in enumerate(_w) if (_d := _d + (ch in '（(') - (ch in '）)')) == 0 and ch == '・'), -1)
                    w0, rest = (_w[:_i], _w[_i + 1:]) if _i >= 0 else (_w, '')
                    w1 = div_ja(w0)
                    # 英語だけの区分（bjj.space の写しの「Male / Master 1 (30+) / Blue / Feather」）は、かっこから後ろの英語を足さない（前は「マスター1青帯 フェザー級(30+) / Blue / Feather」になり、同じ大会の同じ区分が2つに分かれていた 246試合。作業8 2027-01-01）
                    if re.search(r'[（(]', w0) and w1 != w0 and not re.search(r'[（(]', w1) and re.search(r'[ぁ-んァ-ヶ一-龥]', w0):   # かっこの中のことば（区分の説明）は残す
                        w1 += w0[re.search(r'[（(]', w0).start():]
                    b['weight'] = w1 + ('・' + rest if rest else '')
            elif (events.get(k) or {}).get('promotion') in KARATE:   # 極真は区分（男子・女子）をそのまま残す（作業K）
                b['weight'] = (b.get('weight') or '').replace(' ', '・', 1)
            else:
                b['weight'] = methods.weight(b.get('weight'))  # 階級の書き方をそろえる
        if any(str(b.get('match_no') or '').isdigit() and int(b['match_no']) > 0 for b in bouts[k]):
            bouts[k].sort(key=lambda b: int(b['match_no']) if str(b.get('match_no') or '').isdigit() else 999)
        else:   # 試合番号の記録がない大会は、トーナメントの段階（1回戦→準々決勝→準決勝→決勝）の順に並べる
            def stage(b):
                t = (b.get('weight') or '') + ' ' + (b.get('note') or '')
                for i, kw in enumerate(['オープニング', 'リザーブ', '1回戦', '一回戦', '2回戦', '二回戦', '準々決勝', '準決勝', '決勝']):
                    pass
                if re.search(r'オープニング|プレリミナリー', t): return 0
                if re.search(r'リザーブ', t): return 1
                if re.search(r'準々決勝', t): return 4
                if re.search(r'準決勝', t): return 5
                if re.search(r'決勝', t): return 7
                if re.search(r'[1１一]回戦', t): return 2
                if re.search(r'[2２二]回戦', t): return 3
                return 6
            bouts[k] = [b for _, b in sorted(enumerate(bouts[k]), key=lambda x: (stage(x[1]), x[0]))]
    merge_fighters(events, bouts, fighters)
    for bl in bouts.values():
        for b in bl:
            for k in ('1', '2'):
                if b.get(f'fighter{k}_id') in renamed:
                    b[f'fighter{k}'] = renamed[b[f'fighter{k}_id']]
    # bout_map で結びつかなかった試合（海外の大会や、大会どうしの突き合わせに漏れた試合）の、空の R・時間・決まり手だけを、
    # 選手ページの全試合（data/sherdog/fighters.tsv の record）で埋める（2026-12-07）。ほかの資料・決まり手の欄からの R・時間を入れ、選手をまとめた後に行う。
    # 選手番号が fighter_map であちらの選手と分かり、同じ日（前後1日）の試合が、相手もあちらの選手と分かるときはその相手との1試合、
    # 相手が分からないときはその日の1試合だけのとき（トーナメントで1日に何試合もした日は使わない）。勝敗が同じで、決まり手の種類が食い違わないものだけ。
    # このサイトにある R・時間は変えない。時間が5分を超える試合（初期の UFC・パンクラス・リングスのラウンド制でない試合）には R を入れない
    sd_rec = {}
    for x in read_tsv(os.path.join(DATA, 'sherdog', 'fighters.tsv')):
        sd_rec[x['url']] = [p for p in (y.split('|') for y in (x.get('record') or '').split('¦')) if len(p) >= 8 and re.match(r'\d{4}-\d\d-\d\d$', p[0])]
    fid_sd = collections.defaultdict(set)
    for u, ids in sd_ids.items():
        for i in ids:
            fid_sd[i].add(u)
    def _days(a, c):
        try:
            return abs((datetime.date.fromisoformat(a) - datetime.date.fromisoformat(c)).days)
        except ValueError:
            return 99
    def _mins(t):
        m = re.match(r'(\d+):\d\d$', t or '')
        return int(m.group(1)) if m else 0
    _nid = lambda b, j: b.get(f'fighter{j}_id') or ('n' + hashlib.md5(norm(b.get(f'fighter{j}') or '').encode()).hexdigest()[:9] if (b.get(f'fighter{j}') or '').strip() else '')
    day_n = collections.Counter()   # 選手ごと・日ごとの、このサイトの試合の数
    for eid, bl in bouts.items():
        ed = (events.get(eid) or {}).get('date') or ''
        for b in bl:
            for j in (1, 2):
                if _nid(b, j):
                    day_n[(_nid(b, j), ed)] += 1
    for eid, bl in bouts.items():
        ed = (events.get(eid) or {}).get('date') or ''
        if not re.match(r'\d{4}-\d\d-\d\d$', ed):
            continue
        for b in bl:
            if (b.get('round') and b.get('time') and (b.get('method') or '').strip()) or b.get('winner') not in ('1', '2', 'draw', 'nc'):
                continue
            if sd_kept(eid, b) or re.search(r'不戦|試合中止|欠場|棄権により', b.get('method') or ''):   # 不戦勝の試合には、その日の別の試合の R・時間を入れない
                continue
            got = set()
            for k in (1, 2):
                # 選手番号の無い選手は、名前から作る番号（n…、norm した名前の md5。サイトの選手ページと同じ）で探す
                mine, opp = _nid(b, k), _nid(b, 3 - k)
                for u in fid_sd.get(mine, ()) if mine else ():
                    es = [p for p in sd_rec.get(u, []) if _days(p[0], ed) <= 1]
                    ous = fid_sd.get(opp, set()) if opp else set()
                    w = b['winner']
                    res_ok = lambda p: (w in ('1', '2') and p[1].strip().lower() == ('win' if w == str(k) else 'loss')) or (w == 'draw' and p[1].strip().lower() == 'draw') or (w == 'nc' and p[1].strip().lower() in ('nc', 'no contest'))
                    k1 = kind(b.get('method'))
                    kind_ok = lambda p: not (k1 and kind(methods.tidy(p[5]) if p[5] else '') and k1 != kind(methods.tidy(p[5])) and {k1, kind(methods.tidy(p[5]))} != {'KO', 'TKO'})
                    if ous:
                        es = [p for p in es if p[2] in ous]
                    elif len(es) > 1 and k1 and len(es) == day_n.get((mine, ed), 0):
                        # 1日に何試合もした日（トーナメント）は、その日の試合の数がこのサイトと同じで、勝敗と決まり手の種類（同じ種類）で1つに決まるときだけ
                        es = [p for p in es if res_ok(p) and kind(methods.tidy(p[5]) if p[5] else '') == k1]
                    if not ous and len(es) == 1 and day_n.get((mine, ed), 0) > 1 and len([p for p in sd_rec.get(u, []) if _days(p[0], ed) <= 1]) != day_n.get((mine, ed), 0):
                        # 相手があちらの選手と分からず、その日のこのサイトの試合の方が多いときは、あちらの1試合がどの試合か分からない
                        # （DEEP フューチャーキング2023 で、準決勝に決勝の TKO 1R 4:29 が入っていた。117回目）
                        continue
                    if len(es) != 1:
                        continue
                    p = es[0]
                    if not res_ok(p) or not kind_ok(p):
                        continue
                    rd, tm = p[6].strip(), p[7].strip()
                    rd = '' if rd.upper() in ('N/A', 'NA', '-', '0') else rd
                    tm = '' if tm.upper() in ('N/A', 'NA', '-') or re.fullmatch(r'0?0:00', tm) else tm
                    got.add((rd, tm, (p[5] or '').strip()))
            if len(got) != 1:
                continue
            rd, tm, sm = got.pop()
            if b.get('round') and rd and str(b['round']) != rd:
                continue
            if not (b.get('method') or '').strip() and sm and sm.upper() not in ('N/A', 'NA', '-'):   # 決まり手が空なら、あちらの決まり手を入れる
                b['method'] = methods.tidy(sm)
                SDCHG.append([eid, b.get('match_no'), b.get('fighter1'), b.get('fighter2'), 'method', '', b['method']])
            new = {}
            tm = methods.time(tm)   # 「5;00」のような区切りの崩れを直す。秒が60以上・形の崩れた時間は使わない（88回目）
            if not b.get('time') and tm and re.fullmatch(r'\d{1,2}:[0-5]\d', tm):
                new['time'] = tm
            if not b.get('round') and rd and _mins(b.get('time') or tm) < 6:
                new['round'] = rd
            for k, v in new.items():
                SDCHG.append([eid, b.get('match_no'), b.get('fighter1'), b.get('fighter2'), k, '', v])
                b[k] = v
    # 柔術などの表彰台（data/podium.tsv：promotion, date, event_name_ja, division, place, name_ja, name_en, team, source_url）
    global PODIUM
    PODIUM = collections.defaultdict(list)
    key2id = {(e['promotion'], e['date'], methods.event_name(e['name'])): k for k, e in events.items()}
    # 後ろは JBJJF の【公式結果】の記事から毎日自動で読む入賞者（data/auto/jbjjf/podium.tsv、fetchers/jbjjf_auto.py。作業D 2026-12-14）と、
    # ブルテリアブログの公式結果から自動で読む入賞者（data/auto/bullterrier/podium.tsv、fetchers/bullterrier.py。作業F 2026-12-14）と、
    # Level-G のオープン大会の公式結果から自動で読む入賞者（data/auto/levelg/podium.tsv、fetchers/levelg.py。作業F 2026-12-14）と、
    # KOK（キッズの大会）の公式結果から自動で読む入賞者（data/auto/kok/podium.tsv、fetchers/kok.py。作業F 2026-12-15）と、
    # ブラジルブログの「【結果】」の記事から自動で読む ART・KIT・ADCC JAPAN などの試合と入賞者（data/auto/btbrasil_local/、fetchers/btbrasil_local.py。作業F 2026-12-15）と、
    # パラエストラのブログの試合結果の記事から自動で読むローカルの大会の試合と入賞者（data/auto/paraestra_news/、fetchers/paraestra_news.py。作業F 2026-12-15）と、
    # アマチュア修斗・キッズ修斗・修斗グラップリングの入賞者を日本修斗協会の記事から自動で読む（data/auto/shooto_podium/podium.tsv、fetchers/shooto_podium.py。作業F 2026-12-16）と、
    # IBJJF のグランドスラム大会の公式結果から毎週自動で読む日本の所属の選手の入賞（data/auto/ibjjf_gs/podium.tsv、fetchers/ibjjf_gs.py。作業D 2026-12-15）。
    # 新空手（全日本新空手道連盟）の公式サイト（1990〜2021年、手で一度）と公式ブログ（毎週）の入賞者（data/shinkarate/podium.tsv、fetchers/shinkarate.py。作業E 2026-12-16）と、
    # 空道（北斗旗・大道塾。1981年〜）の公式の大会結果の入賞者（data/kudo/podium.tsv、fetchers/kudo.py、毎週。作業E 2026-12-16）と、Stand up アマチュア（data/standup_ama、fetchers/standup_ama.py、毎週）・禅道会のリアルファイティング空手道選手権（data/zendokai_rf、公式の歴代入賞者から手で一度）。この4つの区分は書き直さずそのまま出す
    # 手で入れた data/podium.tsv と同じ大会・区分・順位・名前の行は重ねない
    _pseen = set()
    # JBJJF の2008年の道着の大会の記事には、同じ日のノーギの大会の結果も載っていて（第2回全日本柔術新人 と 第1回全日本ノーギ柔術新人 など）、
    # 同じ入賞が両方の大会に出ていた。帯の無い区分（ビギナー・アドバンス・エキスパート）で、同じ日（月）のノーギの大会に同じ入賞があるものは道着の大会に入れない（作業H 2026-12-15）
    _ngk = lambda d, pl, n, dv: ((d or '')[:7], str(pl or ''), norm(n).lower(), div_ja(dv))
    _ngs = {_ngk(r.get('date'), r.get('place'), r.get('name_ja') or r.get('name_en'), r.get('division')) for r in read_tsv(os.path.join(DATA, 'podium.tsv'))
            if r.get('promotion') == 'jbjjf' and 'ノーギ' in (r.get('event_name_ja') or '') and '帯' not in (r.get('division') or '')}
    # アマの MMA（JMMAF・DEEP・パンクラス・MMA甲子園 ほか）の入賞の区分は podium.tsv の書き方のまま（div_ja を通すと「フェザー級 MainTournament A」「フェザー級 OpenTournament B」が
    # 全部「フェザー級」に、「ライトフライ級」が「ライト級」に、「バンタム級・オープントーナメント・A」が「オープンクラス」になっていた。受け箱 584 行・作業6。作業5 2026-12-31）
    PODIUM_RAW_MMA = {'jmmaf', 'deep', 'deep_ama', 'pancrase', 'pancrase_ama', 'mma_koshien', 'rizin_koshien', 'shooto'}
    # JBJJF の記事から毎日読む入賞（data/auto/jbjjf/podium.tsv）も、記事とトーナメント表で順位が逆の区分は data/matchlog/podium_fix.tsv の順位にする
    # （記事の読み直し〔fetchers/jbjjf_auto.py の podium_recheck〕で手の直しが消えないように。決め事(at)・作業8 2027-01-01）
    _aj_tid = {(t.get('official_url') or '').strip(): t.get('tid') for t in read_tsv(os.path.join(DATA, 'matchlog', 'tournaments.tsv')) if (t.get('official_url') or '').strip()}
    _aj_pfx = {(r.get('tid'), r.get('division'), r.get('name')): r.get('place') for r in read_tsv(os.path.join(DATA, 'matchlog', 'podium_fix.tsv'))}
    _aj_rows = read_tsv(os.path.join(DATA, 'auto', 'jbjjf', 'podium.tsv'))
    for r in _aj_rows:
        _k = (_aj_tid.get((r.get('source_url') or '').strip()), r.get('division'), r.get('name_ja') or r.get('name_en'))
        if _k[0] and _k in _aj_pfx:
            r['place'] = _aj_pfx[_k]
    # podium_fix の順位が「x」の入賞は出さない（記事が準々決勝の敗者を3位にしていて、表の3位〔準決勝の敗者〕と違う区分。表の3位は data/podium.tsv に足す。作業8 2027-01-01）
    _aj_rows = [r for r in _aj_rows if r.get('place') != 'x']
    for r in read_tsv(os.path.join(DATA, 'podium.tsv')) + read_tsv(os.path.join(DATA, 'kyokushin', 'podium.tsv')) + read_tsv(os.path.join(DATA, 'shinkyokushin', 'podium.tsv')) + read_tsv(os.path.join(DATA, 'kyokushinkan', 'podium.tsv')) + _aj_rows + read_tsv(os.path.join(DATA, 'auto', 'bullterrier', 'podium.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'levelg', 'podium.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'kok', 'podium.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'btbrasil_local', 'podium.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'paraestra_news', 'podium.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'ibjjf_gs', 'podium.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'amaqui', 'podium.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'adcc_japan', 'podium.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'shooto_podium', 'podium.tsv')) + read_tsv(os.path.join(DATA, 'shinkarate', 'podium.tsv')) + read_tsv(os.path.join(DATA, 'kudo', 'podium.tsv')) + read_tsv(os.path.join(DATA, 'standup_ama', 'podium.tsv')) + read_tsv(os.path.join(DATA, 'zendokai_rf', 'podium.tsv')):
        if r.get('promotion') == 'jbjjf' and 'ノーギ' not in (r.get('event_name_ja') or '') and '帯' not in (r.get('division') or '') and \
                _ngk(r.get('date'), r.get('place'), r.get('name_ja') or r.get('name_en'), r.get('division')) in _ngs:
            continue
        _pk = (r.get('promotion'), r.get('date'), r.get('event_name_ja'), r.get('division'), r.get('place'), r.get('name_ja'), r.get('name_en'))
        if _pk in _pseen:
            continue
        _pseen.add(_pk)
        if r.get('promotion') in KARATE:   # 極真会館・新極真会（作業K）：名前の書き方は data/kyokushin/names.tsv でそろえる
            r['name_ja'] = KNAME.get(r.get('name_ja') or r.get('name_en')) or r.get('name_ja')
        elif alias(r.get('name_ja') or r.get('name_en')) != (r.get('name_ja') or r.get('name_en')):
            r['name_ja'] = alias(r.get('name_ja') or r.get('name_en'))
        pr, d, nm = r.get('promotion') or 'jbjjf', r.get('date', ''), methods.event_name(r.get('event_name_ja'))
        if pr == 'groundimpact':
            pr = 'jbjjf'   # グランドインパクト・デラヒーバ杯の主催は JBJJF
        k = key2id.get((pr, d, nm))
        if not k:
            k = 'j' + hashlib.md5(f"{pr}|{d}|{methods.event_name(r.get('event_name_ja'), fix=False)}".encode()).hexdigest()[:8]
            if k not in events and _PMERGE.get(k) in events:
                k = _PMERGE[k]
            if k not in events:   # data/bjj_reports の大会（日付を直した大会など）が先にあれば、それをそのまま使う（作業G 2026-12-15）
                events[k] = {'event_id': k, 'promotion': pr, 'date': d, 'name': nm, 'venue': r.get('venue', ''), 'sources': ''}
            key2id[(pr, d, nm)] = k
            if not re.search(r'jbjjf\.com|asjjf\.org|ibjjf(db)?\.com|sjjif\.com|adcombat\.com', r.get('source_url') or ''):
                events[k]['_noml'] = True   # 公式の結果ページではない記事から作った大会（BJJ MATCH LOG の同じ日の別の大会を名前の似ていないまままとめない。作業D 2026-12-14）
        e = events[k]
        u = r.get('source_url') or ''
        if u and u not in (e.get('sources') or '').split():
            e['sources'] = ((e.get('sources') or '') + ' ' + u).strip()
        if (r.get('name_en') or '').strip():
            _PODEN[(k, len(PODIUM[k]))] = r['name_en'].strip()   # ローマ字の名前（BJJ MATCH LOG の重なりを見つけるときだけ使う）
        _rd = r.get('division') or ''
        if re.search(r'ノーギ|no-?gi', nm, re.I) and not re.search(r'[&＆]\s*no-?gi|no-?gi\s*[&＆]|道着|グラップリング', nm, re.I):
            _rd = re.sub(r'(?i)ノーギ|no-?gi', '', _rd)   # ノーギだけの大会は、区分の「ノーギ」を外す（道着とノーギが両方ある大会だけ「ノーギ…」と分ける。作業D 2026-12-15）
        PODIUM[k].append([_rd if pr.startswith('boxing_') or pr in ('shinkarate', 'daidojuku', 'zendokai_rf', 'stand_up_ama', 'kyokushin', 'shinkyokushin', 'kyokushinkan') or pr in ('shooto_ama', 'shooto') and '帯' not in _rd and 'j-shooto.com' in (r.get('source_url') or '') or pr in PODIUM_RAW_MMA and '帯' not in _rd else div_ja(_rd), r.get('place', ''), re.sub(r'\s*\(?(?:DUPLICATED?|REPETIDO|REPITIDO)\b[\s:\-]*\d+\)?$', '', r.get('name_ja') or r.get('name_en', ''), flags=re.I), r.get('team', ''), (r.get('entrants') or '').strip()])
    # 柔術の入賞記録（data/matchlog/：BJJ MATCH LOG の全大会。サイトの管理者の了解済みで、出典には各大会の公式ページを書く）
    # 同じ団体・同じ日の大会がすでにあればそこに足し（同じ区分・同じ順位・同じ名前の入賞は重ねない）、なければ新しい大会にする。
    # 選手番号（athlete_id）が同じ入賞は同じ選手としてまとめる（PAID）。
    global PAID
    PAID = {}
    mt = read_tsv(os.path.join(DATA, 'matchlog', 'tournaments.tsv'))
    mp = collections.defaultdict(list)
    # JBJJF の【公式結果】の記事から毎日読む入賞（data/auto/jbjjf/podium.tsv）がある大会は、BJJ MATCH LOG の行のうち、記事の同じ区分に同じ順位・同じ名前が
    # 無いものを使わない（記事があとで直されたとき〔Kingz Cup WEST 2026 のマスター2白帯オープン・東日本2026 のマスター5黒帯オープンの優勝〕に、古い順位が重なって出ないように。作業8 2026-12-30）
    _ajn = lambda x: re.sub(r'[\s　]', '', x or '')
    _ajb = collections.defaultdict(lambda: collections.defaultdict(set))
    for r in read_tsv(os.path.join(DATA, 'auto', 'jbjjf', 'podium.tsv')):
        _k = (_aj_tid.get((r.get('source_url') or '').strip()), r.get('division'), r.get('name_ja') or r.get('name_en'))
        if _k[0] and _k in _aj_pfx:
            r['place'] = _aj_pfx[_k]   # 上と同じに podium_fix の順位にする
        _ajb[(r.get('source_url') or '').strip()][_ajn(r.get('division'))].add((r.get('place'), _ajn(r.get('name_ja') or r.get('name_en'))))
    _ajt = {t.get('tid'): _ajb[(t.get('official_url') or '').strip()] for t in mt if (t.get('official_url') or '').strip() in _ajb}
    # BJJ MATCH LOG の写しの順位が、当時の記事と大会の試合の表の決勝と逆の入賞（data/matchlog/podium_fix.tsv：tid, division, name, place, source）は順位を直す（作業8 2026-12-30）
    _pfx = {(r.get('tid'), r.get('division'), r.get('name')): r.get('place') for r in read_tsv(os.path.join(DATA, 'matchlog', 'podium_fix.tsv'))}
    for r in read_tsv(os.path.join(DATA, 'matchlog', 'podium.tsv')):
        if (r.get('tid'), r.get('division'), r.get('name')) in _pfx:
            r['place'] = _pfx[(r.get('tid'), r.get('division'), r.get('name'))]
            if r['place'] == 'x':
                continue
        _aj = _ajt.get(r.get('tid'))
        if _aj and _ajn(r.get('division')) in _aj and (r.get('place'), _ajn(r.get('name'))) not in _aj[_ajn(r.get('division'))]:
            continue
        if r.get('tid') == '510':
            continue   # GroundImpact WEST JAPAN 2016 のページには、2017年の East JAPAN 2017 の入賞者が丸ごと載っている（作業H 2026-12-15 4回目）
        if (r.get('tid'), re.sub(r'\s', '', r.get('name') or '')) == ('1022', '松田泰地'):
            continue   # 第1回全日本キッズ2007：公式結果はミリン男子～30.0kg の準優勝だけ。「ミリン女子～27.0kg」は読み違い（作業H 2026-12-15 6回目）
        if r.get('tid') == '353':   # 第1回西日本チーム対抗（団体戦）は、チーム名の後ろ半分（「GYM」「CORE」）が選手名になっているので、data/podium.tsv に書いたものを使う（作業H 2026-12-15 3回目）
            continue
        # 名前の読み違いを直す（作業H 2026-12-15）：①頭の「#」「##」（ASJJF の2026年の大会。印が名前に付いて別の選手ページになっていた）
        # ②「伊原京輔 Ihara Kyousuke」のように日本語の名前の後ろにローマ字が付いたもの（JBJJF の2008〜2016年の結果ページ。
        #   この形の行は区分も読み違えていることが多い〔キッズの入賞が「女子アダルト青帯アブソルート級」になっている〕ので、印を付けておき、
        #   下で data/podium.tsv の同じ大会・同じ順位・同じ名前・同じ所属の入賞があれば、区分が違っても同じ入賞として重ねない）
        _n0 = r.get('name') or ''
        _n1 = ibjjfjp.clean(re.sub(r'^#+\s*', '', _n0))   # IBJJF の結果ページの選手の登録の印も外す
        _mj = re.match(r'^([ぁ-んァ-ヶー一-龥々\uf900-\ufaff・･\s　]*[ぁ-んァ-ヶー一-龥々\uf900-\ufaff][ぁ-んァ-ヶー一-龥々\uf900-\ufaff・･\s　]*?)[\s　]+[A-Za-zＡ-Ｚａ-ｚ][A-Za-zＡ-Ｚａ-ｚ .　\'’\-]+$', _n1)
        if _mj and len(re.sub(r'[\s　・･]', '', _mj.group(1))) >= 2:
            _n1 = _mj.group(1).strip()
            r['_garbled'] = 1
        elif re.fullmatch(r'[ぁ-んァ-ヶー一-龥々]', _n1):
            r['_garbled'] = 1   # 名前の終わりの1字だけの行（第1回中部2007 の「耀」＝中串耀 が別の区分に出ていた。作業H 2026-12-15 6回目）
        r['name'] = _n1
        for nk in ('name', 'name_ja', 'fighter'):
            if r.get(nk):
                r[nk] = alias(r[nk])   # 名前の書き方をそろえる（data/aliases.tsv）
        mp[r['tid']].append(r)
    # ASJJF の選手の登録の名前が後で変わり（結婚・書き直し。「Arakawa Mika」→「Morishita Mika」、「Nagase Junior」→「Nagase Yuji」、「Aimi Valentina」→「Otake Aimi」など）、
    # 同じ入賞が前の名前と新しい名前（選手番号 94800〜97200 のもの）で2行あるものは、新しい名前の行だけにする（作業H 2026-12-15 6回目。1つの区分に優勝・準優勝が2人いるように見えていた）。
    # 3位は2人いるので、3人以上になっているか、優勝・準優勝で同じ組が見つかっているときだけ
    _nid = lambda r: int(r.get('athlete_id') or 0) if str(r.get('athlete_id') or '').isdigit() else 0
    _rk = lambda x: re.sub(r'\W', '', unicodedata.normalize('NFKC', x or '').lower())
    _rg = collections.defaultdict(list)
    for _t, _v in mp.items():
        for r in _v:
            _rg[(_t, r.get('division'), str(r.get('place')), _rk(r.get('team')))].append(r)
    _rp = [(k, a, b) for k, v in _rg.items() if 2 <= len(v) <= 4 for a in v for b in v
           if 0 < _nid(a) < 60000 and 94800 <= _nid(b) <= 97200 and _rk(a['name']) != _rk(b['name'])]
    _pl = collections.Counter((r['tid'], r.get('division'), str(r.get('place'))) for v in mp.values() for r in v)
    _known = {(_rk(a['name']), _rk(b['name'])) for k, a, b in _rp if k[2] in ('1', '2')}
    _tok = lambda x: set(re.findall(r'[a-z]{3,}', unicodedata.normalize('NFKD', x or '').lower()))
    _old = {id(a) for k, a, b in _rp if k[2] in ('1', '2') or (_rk(a['name']), _rk(b['name'])) in _known or (_pl[k[:3]] >= 3 and _tok(a['name']) & _tok(b['name']))}
    for _t in {a['tid'] for k, a, b in _rp if id(a) in _old}:
        mp[_t] = [r for r in mp[_t] if id(r) not in _old]
    print(f'ASJJF の選手の登録の名前が変わって2行になっていた入賞: {len(_old)}件は、新しい名前だけにした')
    def fedp(f):
        f = (f or '').upper()
        for k in ('ASJJF', 'SJJJF', 'IBJJF', 'JBJJF'):
            if k in f:
                return k.lower()
        return re.sub(r'[^a-z0-9]', '', f.lower()) or 'jbjjf'
    dn = lambda x: re.sub(r'[\s・･　()（）/]', '', unicodedata.normalize('NFKC', x or '')).lower()
    bypr = collections.defaultdict(list)
    by_src = {}
    # IBJJF の大会番号（ibjjf.com/events/N/results と ibjjfdb.com/ChampionshipResults/N/PublicResults は同じ大会）
    def ibk(u):
        m = re.search(r'ibjjf(?:db)?\.com/(?:events|ChampionshipResults)/(\d+)', u or '')
        return 'ibjjf#' + m.group(1) if m else None
    def _ask(u):
        m = re.search(r'asjjf\.org/main/event(?:Results|Info)/(\d+)', u or '')
        return m.group(1) if m else None
    for k, e in events.items():
        bypr[e.get('promotion')].append(k)
        for u in (e.get('sources') or '').split():
            by_src.setdefault(u, k)
            if ibk(u):
                by_src.setdefault(ibk(u), k)
    MLD = {r['tid']: r['date'] for r in read_tsv(os.path.join(DATA, 'matchlog', 'dates.tsv')) if r.get('date')}
    # ASJJF の大会名の、地名・シリーズ名の言葉だけ（年・団体名・柔術・大会・キッズ/マスターの部 などを外す）
    _core = lambda n: frozenset(re.findall(r'[a-z]{2,}', re.sub(r'\([^)]*\)', ' ', unicodedata.normalize('NFKC', n or '').lower()))) - {
        'asjjf', 'sjjjf', 'sjjcf', 'sjjif', 'jiu', 'jitsu', 'jiujitsu', 'bjj', 'championship', 'championships', 'tournament', 'the', 'of', 'in', 'and', 'no', 'gi', 'nogi',
        'event', 'only', 'kids', 'kid', 'master', 'masters', 'adult', 'adults', 'open', 'international', 'st', 'nd', 'rd', 'th', 'cup', 'day'}
    nml = 0
    nbroken = 0
    nfull = nsame2 = nbad2 = 0
    MLDUP = []
    PFULL = {ibk(r.get('url')) for r in read_tsv(os.path.join(DATA, 'podium_full.tsv'))} - {None}
    for t in mt:
        rows = mp.get(t['tid']) or []
        # 区分の読み違い（作業H 2026-12-15）：1つの区分に優勝が3人以上・準優勝が3人以上・3位が5人以上いるものは、結果ページの区分の見出しを
        # 読み落として、あとの区分の入賞がまとめて前の区分に入ったもの（第2回関東柔術選手権2008・広島国際2017・第14回全日本キッズ2022 など。
        # キッズの入賞が「女子マスター1青帯オープンクラス」の優勝11人などになっていた）。その区分の行は、下で区分を見ずに同じ入賞
        # （data/podium.tsv の同じ大会・同じ順位・同じ所属で、名前が同じか、名字だけ・名前だけのもの）を探し、あれば重ねない
        _pc = collections.Counter(((r.get('division') or '').strip(), str(r.get('place'))) for r in rows)
        _brk = {d for (d, pl), n in _pc.items() if (pl in ('1', '2') and n >= 3) or (pl == '3' and n >= 5)}
        d = t.get('date') or MLD.get(t['tid']) or ''
        if not rows or not re.match(r'\d{4}-\d{2}-\d{2}$', d):
            continue
        if re.match(r'JBJJFランキング', t.get('name') or ''):
            continue   # 年間ランキングのお知らせの記事（大会ではない。表彰式の案内の文が入賞者として読まれていた）
        pr = fedp(t.get('federation'))
        if re.match(r'\s*sjjif\b', t.get('name') or '', re.I):
            pr = 'sjjif'   # SJJIF（Sport Jiu-Jitsu International Federation）の世界大会は ASJJF とは別の団体として出す（管理者の指示 2026-12-11）
        nm = methods.event_name(re.sub(r'^【公式結果】\s*', '', t.get('name') or ''))
        nm = re.sub(r'\s{2,}', ' ', nm).strip()
        off = (t.get('official_url') or '').strip()
        # 名前に「[9/11開催分 青・紫帯]」のように開催日が書かれた分割の結果は、その日の大会として探す（名前の比べ方からもその部分を外す）
        nmc = nm
        mk = re.search(r'\[(\d{1,2})/(\d{1,2})開催分[^\]]*\]', nm)
        if mk and d[8:] == '01' and int(mk.group(1)) == int(d[5:7]):
            d = f'{d[:4]}-{int(mk.group(1)):02d}-{int(mk.group(2)):02d}'
            nmc = nm.replace(mk.group(0), '').strip()
        # 同じ大会を探す：①公式ページが同じ ②同じ団体で日付が35日以内・名前がよく似ている ③同じ団体・同じ日で1つだけ
        # （BJJ MATCH LOG の日付は月の1日になっているものがあるので、日付は近いものまで見る）
        k = by_src.get(off) if off else None
        if not k and ibk(off):
            k = by_src.get(ibk(off))
        if not k:
            dd = datetime.date.fromisoformat(d)
            near = []
            for c in bypr.get(pr, []):
                if c not in events:
                    continue
                cn = {ibk(u) for u in (events[c].get('sources') or '').split()} - {None}
                if ibk(off) and cn and ibk(off) not in cn:
                    continue   # IBJJF の大会番号が違う（別の大会）
                ca = {_ask(u) for u in (events[c].get('sources') or '').split()} - {None}
                # 番号が違い、大会名の地名などの言葉も違うもの（「Kansai International」と「Tokyo International Spring」、「Taiwan International」と「Sjjcf Tianjin」など。
                # 同じ週末に別の所で開かれた別の大会）は、日付が近くてもまとめない（優勝が3人いる区分ができ、東京の大会が関西の大会の中に出ていた。作業H 2026-12-15）
                if _ask(off) and ca and _ask(off) not in ca and _core(events[c]['name']) and _core(nmc) and _core(events[c]['name']) != _core(nmc):
                    continue
                if _ask(off) and ca and _ask(off) not in ca and d != events[c].get('date') and \
                        bool(re.search(r'international', events[c]['name'], re.I)) != bool(re.search(r'international', nmc, re.I)):
                    continue   # 「Tokyo Open 2025」（6月27日）と「Tokyo International 2025」（6月28日）は別の大会（1つにまとまり、優勝が2人の区分ができていた。作業D 2026-12-15）
                if _ask(off) and ca and _ask(off) not in ca and abs((datetime.date.fromisoformat(events[c]['date'][:10]) - dd).days if re.match(r'\d{4}-\d\d-\d\d', events[c].get('date') or '') else 99) > 3:
                    continue   # ASJJF の大会番号が違い、日付も4日以上離れている（別の大会。Asian Open 2026〔11月7日〕が Central Japan Open 2026〔12月12日〕にまとまっていた。
                               # 同じ日のキッズ・マスターの部〔番号が別〕は今までどおり1つの大会にまとめる。作業G 2026-12-15）
                try:
                    gap = abs((datetime.date.fromisoformat(events[c]['date']) - dd).days)
                except ValueError:
                    continue
                if bool(re.search(r'no-?gi|ノーギ', events[c]['name'], re.I)) != bool(re.search(r'no-?gi|ノーギ', nmc, re.I)):
                    continue   # 道着ありとノーギは別の大会（同じ日・同じ会場でも）
                n1 = re.findall(r'\d+', re.sub(r'(19|20)\d\d', '', dn(events[c]['name']))); n2 = re.findall(r'\d+', re.sub(r'(19|20)\d\d', '', dn(nmc)))
                if gap <= 35 and (not n1 or not n2 or n1[0] == n2[0]):
                    _sc = difflib.SequenceMatcher(None, dn(events[c]['name']), dn(nmc)).ratio()
                    if events[c].get('_noml') and (gap > 3 or _sc < 0.95):
                        continue   # 記事から作った大会には、名前がほぼ同じ・日付が3日以内の大会だけをまとめる（East Japan 2023 が Asian Open 2023 にまとまっていた）
                    near.append((_sc - gap / 1000, gap, c))
            near.sort(reverse=True)
            if near and near[0][0] >= 0.75:
                k = near[0][2]
            else:
                same = [x for x in near if x[1] == 0]
                if len(same) == 1 and same[0][0] >= 0.3:
                    k = same[0][2]
        if k and events[k]['date'][8:] != '01' and d[8:] == '01':
            pass   # 日付はもとの大会（日まで分かっているもの）を使う
        if not k:
            k = 'm' + t['tid']
            events[k] = {'event_id': k, 'promotion': pr, 'date': d, 'name': nm, 'venue': '', 'sources': ''}
            bypr[pr].append(k)
            if off:
                by_src[off] = k
                if ibk(off):
                    by_src[ibk(off)] = k
        e = events[k]
        if off.startswith('http') and off not in (e.get('sources') or '').split():
            e['sources'] = ((e.get('sources') or '') + ' ' + off).strip()
        # 2日に分かれた大会（同じ団体・同じ大会名で日付が90日以内の大会）は、区分ごとに開催日の大会に入賞者を分けている
        # （data/podium.tsv。作業D 2026-12-14）ので、もう片方の日の大会にある入賞も同じものとして重ねない
        def _gap(x, y):
            try:
                return abs((datetime.date.fromisoformat(x) - datetime.date.fromisoformat(y)).days)
            except (ValueError, TypeError):
                return 9999
        sib = [k] + [c for c in bypr.get(pr, []) if c != k and c in events and events[c].get('name') == e.get('name')
                     and _gap(events[c].get('date'), e.get('date')) <= 90]
        have = {}
        for c in sib:
            for i, p in enumerate(PODIUM[c]):
                have.setdefault((str(p[1]), norm(p[2]).lower()), []).append((c, i))
        offp = collections.defaultdict(list)   # JBJJF の公式結果（data/podium.tsv）の（区分, 優勝・準優勝）の人。下の (d) で使う
        if pr == 'jbjjf':
            for i, p in enumerate(PODIUM[k]):
                if str(p[1]) in ('1', '2'):
                    offp[(p[0], str(p[1]))].append((p[2], p[3]))
        for r in rows:
            name = alias(r.get('name') or '')
            if not name:
                continue
            _dv = (r.get('division') or '').strip()
            if _dv and (dn(_dv) == dn(t.get('name')) or re.search(r'トーナメント|選手権', _dv)):
                continue   # 区分の欄に大会名が入った行（キッズオープントーナメントなどで、名前が名字だけ。正しい区分の同じ入賞が data/podium.tsv にある。作業D 2026-12-14）
            if t.get('tid') in ('993', '995', '1000') and '帯' not in _dv:
                continue   # 2008年の道着の3大会（第2回全日本新人・第2回北海道・第1回九州オープン）に載っている、同じ日のノーギの大会の入賞（上の説明）
            if re.match(r'(団体|※)', _dv):
                continue   # 結果ページの「団体成績」「団体優勝」「※（1人の区分）」の見出しを区分と読んだ行（区分の違う同じ入賞が data/podium.tsv にある。作業D 2026-12-14）
            dv = div_ja(r.get('division'))
            hit = [ci for ci in have.get((str(r.get('place')), norm(name).lower()), [])
                   if dn(PODIUM[ci[0]][ci[1]][0]) == dn(dv) or difflib.SequenceMatcher(None, dn(PODIUM[ci[0]][ci[1]][0]), dn(dv)).ratio() >= 0.8]
            if not hit:
                # 昔の JBJJF の大会（1998年など）で、BJJ MATCH LOG の名前が名前の後ろの部分だけ（「畠山 ジュン」が「ジュン」）・
                # 区分が帯までのもの（「ジュブナイル白帯」）は、同じ順位・同じ所属で、名前の最後の語が同じ・区分がその続きの
                # data/podium.tsv の入賞と同じもの（作業D 2026-12-14。重ねて出ていた）
                _ws = lambda x: re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', x or '')).strip().lower()
                _mn, _mt, _md = _ws(name), dn(r.get('team')), dn(dv)
                if _mn:
                    for c in sib:
                        for i, p in enumerate(PODIUM[c]):
                            if str(p[1]) != str(r.get('place')):
                                continue
                            _pn = _ws(p[2])
                            _pe = _ws(_PODEN.get((c, i)))
                            if _pe and _pn != _mn and (_pe == _mn or _pe.endswith(' ' + _mn) or _pe.startswith(_mn + ' ')):
                                _pn = _mn if dn(p[3]) == _mt else _pn   # ローマ字の名前の名字・名前だけ（2015年の九州のキッズの「Fukuda」）。所属も同じもの
                            if not (_pn == _mn or _pn.endswith(' ' + _mn) or _mn.startswith(_pn + ' ')):
                                continue   # 「楠和久 Kusuki Kazuhisa」のようにローマ字が後ろに付いたものも
                            if _pn != _mn and dn(p[3]) != _mt:
                                continue
                            if _md and dn(p[0]).startswith(_md):
                                hit.append((c, i)); break
                            # 区分に階級の無い行（「マスター」「キッズ」だけ）で、名前・順位・所属が同じ入賞があるもの（RIZIN FF 2018 など。区分の読み違い）
                            if _pn == _mn and dn(p[3]) == _mt and _mt and not re.search(r'級|kg|オープン|open|absolute|無差別|クラス', _md, re.I):
                                hit.append((c, i)); break
                        if hit:
                            break
            if not hit:
                # 作業H（2026-12-15）：(a) 名前の後ろにローマ字が付いていた行（上の _garbled）は、同じ順位・同じ名前・同じ所属の入賞があれば、区分が違っても同じ入賞
                # （JBJJF の2008〜2011年の大会で、キッズの入賞が「女子アダルト青帯アブソルート級」などの大人の区分で重ねて出ていた）。
                # (b) 名前が名字だけ・名前だけ・終わりが欠けたもの（第1回関東柔術選手権2007 の「一弥」と data/podium.tsv の「森一弥」、
                # 「Ishida Satosh」と「Ishida Satoshi」）で、同じ順位・同じ所属・同じ区分の入賞があるもの
                _mn, _mt = dn(name), dn(r.get('team'))
                if _mn and (not _mt or _mt == '3rdplace') and _dv in _brk:   # 所属が無い（「3rd Place」と読んだ）行は、同じ順位・同じ名前だけで比べる（作業H 2026-12-15 6回目）
                    hit = [(c, i) for c in sib for i, p in enumerate(PODIUM[c]) if str(p[1]) == str(r.get('place')) and dn(p[2]) == _mn][:1]
                elif _mn and _mt:
                    _isjp = bool(re.search(r'[ぁ-んァ-ヶ一-龥]', _mn))
                    for c in sib:
                        for i, p in enumerate(PODIUM[c]):
                            if str(p[1]) != str(r.get('place')) or dn(p[3]) != _mt:
                                continue
                            _pn = dn(p[2])
                            if (r.get('_garbled') or _dv in _brk) and (_pn == _mn or (len(_mn) >= (1 if _isjp else 4) and (_pn.endswith(_mn) or _pn.startswith(_mn)))):
                                hit.append((c, i)); break
                            if _pn != _mn and (_pn.endswith(_mn) or _pn.startswith(_mn)) and len(_mn) >= (1 if _isjp else 4) \
                                    and (dn(p[0]) == dn(dv) or dn(p[0]).startswith(dn(dv)) or difflib.SequenceMatcher(None, dn(p[0]), dn(dv)).ratio() >= 0.8):
                                hit.append((c, i)); break
                        if hit:
                            break
            if not hit:
                # (b2) 所属の頭の語が名前に付いたもの（「Alexandre Avakiants CARPE」所属「DIEM」。第1回東日本マスター2017）：名前と所属をつなげた字が同じ・順位が同じ（作業D 2026-12-15）
                _nt = dn(name + (r.get('team') or ''))
                for c in sib:
                    _h = next(((c, i) for i, p in enumerate(PODIUM[c]) if str(p[1]) == str(r.get('place')) and dn(p[2] + (p[3] or '')) == _nt and dn(p[0]) == dn(dv)), None)
                    if _h:
                        hit.append(_h); break
            # (c) 名字だけ・名前だけのローマ字の行（第2回全日本キッズ2012 の「Takashima」など。区分も「女子ジュニア黄/オレンジ帯」などに読み違えている）で、
            # 同じ順位・同じ所属の入賞のローマ字の名前（data/podium.tsv の name_en）にその語があるもの。選手番号も別の大人の選手に付いているので使わない（作業H 2026-12-15）
            if not hit and re.fullmatch(r'[A-Za-z]{2,}', name.strip()):
                _mn, _mt = name.strip().lower(), dn(r.get('team'))
                for c in sib:
                    if any(str(p[1]) == str(r.get('place')) and _mt and dn(p[3]) == _mt and _mn in re.findall(r'[a-z]+', (_PODEN.get((c, i)) or '').lower())
                           for i, p in enumerate(PODIUM[c])):
                        hit.append(None); break
            if hit:
                # 名前の一部だけの行の選手番号は、別の人のことがあるので使わない
                if r.get('athlete_id') and hit[0] and (dn(PODIUM[hit[0][0]][hit[0][1]][2]) == dn(name) or dn(_PODEN.get(hit[0])) == dn(name)):
                    PAID[hit[0]] = r['athlete_id']
                continue
            # (d) JBJJF の公式結果にその区分の優勝・準優勝がもうあって、①この人が同じ大会の同じ順位で別の区分に入っている（区分の読み違い。
            # フルッタフルッタ柔術カップ2020 の「ピーウィー3灰帯ライト級」の人が「ピーウィー3白帯フェザー級」にも出ていた）
            # ②名前の読み違い（「川﨑淳平 Junpei Kawasaki」「岩本健汰 Kenta Iwamotoストライプル」「Denis Biryukov CARPE」「Jos辿 Sebasti達o」、
            # 名前だけの「シゲタカ」）なら重ねない。1つの区分に優勝が2人いるように見えていた（作業H 2026-12-15 4回目）
            _of = offp.get((dv, str(r.get('place'))))
            if _of:
                _j = lambda x: re.sub(r'[^ぁ-んァ-ヶー一-龥々]', '', re.split(r'[A-Za-z]', unicodedata.normalize('NFKC', x or ''), maxsplit=1)[0]).translate(ITAIJI)
                _l = lambda x: set(re.findall(r'[a-z]{3,}', unicodedata.normalize('NFKD', x or '').encode('ascii', 'ignore').decode().lower()))
                if have.get((str(r.get('place')), norm(name).lower())) or any(
                        (len(_j(name)) >= 3 and _j(name) == _j(o)) or len(_l(name) & _l(o)) >= 2
                        or (dn(ot) == dn(r.get('team')) and len(norm(name)) <= 4 and not re.search(r'[A-Za-z]', name) and d[:4] <= '2007' and _j(name)[-1:] == _j(o)[-1:])
                        or (dn(ot) == dn(r.get('team')) and re.fullmatch(r'[ァ-ヶー]{2,5}', norm(name) or '')) for o, ot in _of):
                    nbad2 += 1
                    continue
            if not PFULL.isdisjoint({ibk(u) for u in (e.get('sources') or '').split()}):
                # 公式の結果ページの全区分の入賞者が data/podium.tsv にある大会（data/podium_full.tsv。作業D 2026-12-15）。ここに残るのは、選手の登録の名前が
                # 後で変わって書き方が違うだけの同じ入賞（「Conrado Jonathon Aponte IV」と「Conrad Jonathon Aponte」など）なので足さない。
                # 同じ区分・同じ順位で名前の語が重なる入賞が1つだけなら、選手番号だけ使う
                _nw = set(re.findall(r'[a-z]{2,}', unicodedata.normalize('NFKD', name).lower()))
                _cd = [(c, i) for c in sib for i, p in enumerate(PODIUM[c]) if str(p[1]) == str(r.get('place')) and dn(p[0]) == dn(dv)
                       and len(_nw & set(re.findall(r'[a-z]{2,}', unicodedata.normalize('NFKD', _PODEN.get((c, i)) or p[2]).lower()))) >= 2]
                if len(_cd) == 1 and r.get('athlete_id'):
                    PAID.setdefault(_cd[0], r['athlete_id'])
                nfull += 1
                continue
            if pr in ('asjjf', 'sjjjf', 'sjjif'):
                # ASJJF の大会の結果で、同じ入賞が名前の書き方違いで2回入っているもの（「Cavalcante Alison」と「Cavalcanti Alison」、「Suzuki Toma」と「Toma Suzuki」、
                # 「Da Silva Dos Santos..」と「Dos Santos Pablio」。1つの区分に優勝が2人いるように見えていた。作業D 2026-12-15）は、同じ区分・同じ順位・同じ所属のときだけ重ねない
                _tk = lambda x: sorted(re.findall(r'[a-z]{2,}', unicodedata.normalize('NFKD', x or '').lower()))
                _rn = lambda v: re.sub(r'([aiueo])\1', r'\1', ''.join(v).replace('ou', 'o').replace('oh', 'o').replace('tsu', 'tu'))
                _a, _dup = _tk(name), None
                for i, p in enumerate(PODIUM[k]):
                    if str(p[1]) != str(r.get('place')) or dn(p[0]) != dn(dv) or dn(p[3]) != dn(r.get('team')) or not _a:
                        continue
                    _b = _tk(p[2])
                    if not _b:
                        continue
                    # 3位は2人いるので、兄弟姉妹（「Yuki Fujimoto」と「Yuri Fujimoto」）を落とさないように、ほとんど同じときだけ
                    _cut = name.endswith('..') or p[2].endswith('..')
                    if _rn(_a) == _rn(_b) or difflib.SequenceMatcher(None, ''.join(_a), ''.join(_b)).ratio() >= (0.95 if str(p[1]) == '3' else 0.88) \
                            or (_cut and str(p[1]) in ('1', '2') and any(len(x) >= 4 for x in set(_a) & set(_b))):
                        _dup = i; break
                if _dup is not None:
                    if PODIUM[k][_dup][2].endswith('..') and not name.endswith('..'):
                        PODIUM[k][_dup][2] = name
                    nsame2 += 1
                    MLDUP.append([k, dv, r.get('place'), PODIUM[k][_dup][2], name, r.get('team')])
                    continue
            if _dv in _brk:
                nbroken += 1   # 区分を読み違えたかもしれない行で、同じ入賞が見つからないもの（キッズのオープントーナメントは1つの区分に組が分かれて優勝が何人もいることがあるので、そのまま出す）
            PODIUM[k].append([div_ja(r.get('division', '')), r.get('place', ''), name, r.get('team', ''), ''])
            nml += 1
            if r.get('athlete_id'):
                PAID[(k, len(PODIUM[k]) - 1)] = r['athlete_id']
    if os.environ.get('MLDUP'):
        open(os.environ['MLDUP'], 'w').write('\n'.join('\t'.join(map(str, x)) for x in MLDUP))
    if mt:
        print(f'柔術の入賞記録（BJJ MATCH LOG）から足した入賞: {nml:,}件（1つの区分に優勝・準優勝が3人以上いて、data/podium.tsv に同じ入賞が見つからなかった行: {nbroken:,}件）・公式の全部の入賞がある大会で名前の書き方だけ違うもの {nfull:,}件、同じ大会の中で名前の書き方違いの二重 {nsame2:,}件、公式の優勝・準優勝がもういる区分の読み違い {nbad2:,}件は足さない')
    # 公式の入賞者の一覧に無い区分（Asia Jiu Jitsu Cup 2025 など、入賞者の出典が一部しかない大会）は、公式のトーナメント表の試合（data/auto/asjjf_bracket）から、
    # 優勝（その区分で負けの無い選手）と、1つ以上勝って決勝・準決勝まで進んだ準優勝・3位だけを足す。公式の入賞者が分かっている約230大会と比べて99%前後同じになる形だけにしている
    # （1回戦で負けただけの選手は、公式では順位が付かないことが約1割あるので入れない）。作業D 2026-12-15
    _wt = lambda d: re.sub(r'（[^（]*kg[^（]*）$', '', d or '', flags=re.I)
    _bgym = {}
    for r in read_tsv(os.path.join(DATA, 'auto', 'asjjf_bracket', 'gyms.tsv')):
        _bgym[(r.get('event_id'), str(r.get('match_no') or '').strip(), alias(r.get('name')))] = r.get('gym') or ''
    nbp = collections.Counter()
    for k in sorted(bouts):
        rows = [b for b in bouts[k] if str(b.get('_src') or '') == 'asjjf_bracket']
        if not rows or k not in events:
            continue
        have = {_wt(p[0]) for p in PODIUM.get(k) or []}
        dv = collections.defaultdict(list)
        for b in rows:
            dv[div_ja(b.get('weight') or '')].append(b)
        for d, bs in dv.items():
            if not d or _wt(d) in have:
                continue
            for pl, n in podium_from_bouts([(b.get('fighter1'), b.get('fighter2'), str(b.get('winner') or '')) for b in sorted(bs, key=lambda b: int(b.get('_ono') or b.get('match_no') or 0))]):
                g = next((_bgym[x] for b in reversed(bs) for x in [(b.get('_oeid') or b.get('event_id'), str(b.get('_ono') or b.get('match_no') or '').strip(), n)] if x in _bgym), '')
                PODIUM[k].append([d, str(pl), n, g, ''])
                nbp[k] += 1
    if nbp:
        print(f'公式のトーナメント表から足した入賞（入賞者の一覧に無い区分）: {sum(nbp.values()):,}件（{len(nbp)}大会）', dict(nbp.most_common(12)))
    # IBJJF の日本の大会の公式の結果ページの全入賞者（data/auto/ibjjf_japan、fetchers/ibjjf_japan.py）のうち、サイトに足りないもの（ジュブナイルの区分など）を足す（作業D 2026-12-16 21回目）
    _ijp = collections.defaultdict(list)
    for r in read_tsv(os.path.join(DATA, 'auto', 'ibjjf_japan', 'podium.tsv')):
        _ijp[r['event']].append(r)
    nij = collections.Counter()
    for k, e in list(events.items()):
        m = re.search(r'ibjjf\.com/events/(\d+)/results', e.get('sources') or '') if e.get('promotion') == 'ibjjf' else None
        if not m or m.group(1) not in _ijp:
            continue
        for d, pl, n, g in ibjjfjp.missing(_ijp[m.group(1)], PODIUM.get(k) or [], [(b.get('weight') or '', b.get('fighter1'), b.get('fighter2')) for b in bouts.get(k, [])], div_ja):
            PODIUM[k].append([d, pl, n, g, ''])
            nij[k] += 1
    print(f'IBJJF の日本の大会の公式の結果から足した入賞（サイトに足りなかったもの）: {sum(nij.values()):,}件', dict(nij))
    # 表彰台から作った大会（j…・m…）にも data/venues.tsv の会場を入れる（上の会場の補いはこれらの大会ができる前に動くため）
    for r in read_tsv(os.path.join(DATA, 'venues.tsv')):
        e = events.get(r.get('event_id'))
        if e and not (e.get('venue') or '').strip() and (r.get('venue') or '').strip():
            e['venue'] = r['venue'].strip()
            u = (r.get('source_url') or '').strip()
            if u and u not in (e.get('sources') or '').split():
                e['sources'] = ((e.get('sources') or '') + ' ' + u).strip()
    # 表彰台から作った大会（j…・m…）にも data/event_fixes.tsv の名前・日付・会場・出典を当てる（上の訂正はこれらの大会ができる前に動くため）
    for r in read_tsv(os.path.join(DATA, 'event_fixes.tsv')):
        k = r.get('event_id') or ''
        e = events.get(k)
        # 公式の一覧から後で入った大会（nj…・rs… など。上の訂正のときにはまだ無い）にも当てる（94回目）
        if not e or not (r in EVFIXMISS or (k[:1] in ('j', 'm') and k not in bouts)):
            continue
        if r in EVFIXMISS:
            EVFIXMISS.remove(r)
        v = (r.get('value') or '').strip()
        if r.get('field') in ('name', 'date', 'venue', 'promotion') and v:   # promotion も（102回目。ジャパンキック公式の ja… の大会）
            e[r['field']] = v
            u = re.match(r'https?://[^\s（「、]+|', (r.get('source') or '').strip()).group(0)   # 住所のあとの「（会場の書き方。118回目）」などのメモは付けない（122回目。約110大会で切れたリンクになっていた）
            if u.startswith('http') and u not in (e.get('sources') or '').split():
                e['sources'] = ((e.get('sources') or '') + ' ' + u).strip()
        elif r.get('field') == 'source':
            for u in v.split():
                if u not in (e.get('sources') or '').split():
                    e['sources'] = ((e.get('sources') or '') + ' ' + u).strip()
        elif r.get('field') == 'merge' and v in events and v != k and k in bouts:
            # 後で作られた大会（海外のキックの ovk… など。上の訂正のときにはまだ無い）を同じ大会にまとめる（Wu Lin Feng 536 の ovk20230422b→ovk20230422。作業5 2026-12-25）
            have = {frozenset((norm(b.get('fighter1') or ''), norm(b.get('fighter2') or ''))) for b in bouts.get(v, [])}
            mv = [b for b in bouts.pop(k) if frozenset((norm(b.get('fighter1') or ''), norm(b.get('fighter2') or ''))) not in have]
            n = max([int(b['match_no']) for b in bouts.get(v, []) if str(b.get('match_no') or '').isdigit()] or [0])
            for b in mv:
                n += 1
                b['match_no'], b['event_id'] = n, v
                bouts.setdefault(v, []).append(b)
            for u in (e.get('sources') or '').split():
                if u not in (events[v].get('sources') or '').split():
                    events[v]['sources'] = ((events[v].get('sources') or '') + ' ' + u).strip()
            events.pop(k, None)
    # 公式の一覧に年しか無い IBJJF の海外の大会に、公式の結果ページの「結果の確定した日」（大会の最後の日）を日付として入れる（作業D 2026-12-16 17回目）。
    # 使ってよい大会の決め方は fetchers/ibjjf_gs.py の final_dates。大会の番号（リンク）は変わらない
    sys.path.insert(0, os.path.join(ROOT, 'fetchers'))
    import ibjjf_gs as _gs
    gsman = read_tsv(os.path.join(DATA, 'ibjjf_gs', 'dates.tsv'))
    gsfin, gsven, ngs = _gs.final_dates(read_tsv(os.path.join(DATA, 'auto', 'ibjjf_gs', 'done.tsv')), gsman), {r['event']: r.get('venue') or '' for r in gsman}, 0
    # 公式の大会ページの日付（初日）と会場（fetchers/ibjjf_pages.py が、開かれる前に読んでためたもの。18回目）。手で書いた dates.tsv が先
    import ibjjf_pages as _gp
    gspg, gsnm = _gp.by_slug(), {r['event'] for r in gsman if r.get('date')}
    for r in read_tsv(os.path.join(DATA, 'auto', 'ibjjf_gs', 'done.tsv')):
        x = _gp.find(r['name'], r['year'], gspg)
        if x and r['event'] not in gsnm:
            gsfin[r['event']] = x['start'] if x['start'][:4] == r['year'] else x['end']
        if x and x['venue'] and not gsven.get(r['event']):
            gsven[r['event']] = x['venue']
    for e in events.values():
        m = re.search(r'ibjjf\.com/events/(\d+)/results', e.get('sources') or '') if e.get('promotion') == 'ibjjf' else None
        if not m:
            continue
        if len(e.get('date') or '') == 4 and gsfin.get(m.group(1), '')[:4] == e['date']:
            e['date'] = gsfin[m.group(1)]
            ngs += 1
        if not (e.get('venue') or '').strip() and gsven.get(m.group(1)):
            e['venue'] = gsven[m.group(1)]
    print('年だけだった IBJJF の海外の大会に日付を入れた:', ngs)
    # ASJJF・SJJJF の会場が空の大会に、公式の大会一覧（data/bjj_official/asjjf.tsv、同じ大会番号）の会場を入れる（作業D 2026-12-16 21回目）
    asven = {m.group(1): r['venue'].strip() for r in read_tsv(os.path.join(DATA, 'bjj_official', 'asjjf.tsv'))
             for m in [re.search(r'/event\w+/(\d+)$', r.get('url') or '')] if m and (r.get('venue') or '').strip()}
    nav = 0
    for e in events.values():
        if e.get('promotion') in ('asjjf', 'sjjjf', 'sjjif') and not (e.get('venue') or '').strip():
            v = next((asven[n] for n in re.findall(r'//(?:www\.)?asjjf\.org/main/event\w+/(\d+)', e.get('sources') or '') if n in asven), '')
            if v:
                e['venue'] = v
                nav += 1
    print('会場が空だった ASJJF・SJJJF の大会に公式の一覧の会場を入れた:', nav)
    # （公式の大会一覧 bjj_official/asjjf.tsv でも空のまま残った大会だけ）ASJJF・SJJJF の大会の案内ページ（eventInfo）の「Venue」の欄の会場（data/matchlog/asjjf_venues.tsv。fetchers/asjjf_venues.py が毎週読む）を、
    # 出典に同じ大会番号の asjjf.org の住所がある大会で会場が空のものに入れる（作業8 2026-12-27）
    # 案内ページの会場名は英字や書きかけのかっこ（「青山記念武道館 (aoyama」）のことがあるので、ほかの大会で同じ案内ページの会場名に
    # 日本語の会場がすでに入っているなら（1つに決まるときだけ）その書き方を使う
    _asv = {r['asjjf_id']: r for r in read_tsv(os.path.join(DATA, 'matchlog', 'asjjf_venues.tsv')) if (r.get('venue') or '').strip()}
    _asvc = lambda v: re.sub(r'[\s,.、]+$', '', re.sub(r'\s*[(（][^()（）]*$', '', v or '')).strip()
    _asvk = lambda v: re.sub(r'[\W_]+', '', unicodedata.normalize('NFKC', v or '')).lower()
    _asvmap = collections.defaultdict(collections.Counter)
    for k, e in events.items():
        if (e.get('venue') or '').strip() and re.search('[ぁ-んァ-ヶ一-龥]', e['venue']):
            for u in (e.get('sources') or '').split():
                a = _ask(u)
                if a in _asv:
                    _asvmap[_asvk(_asv[a]['venue'])][e['venue'].strip()] += 1
                    break
    # 英字の会場名を日本語に直す表（data/matchlog/asjjf_venue_ja.tsv：venue_en, venue_ja, note。作業8 2026-12-30）。上の対応で決まらないときだけ使う
    _asvja = {_asvk(r['venue_en']): r['venue_ja'].strip() for r in read_tsv(os.path.join(DATA, 'matchlog', 'asjjf_venue_ja.tsv')) if (r.get('venue_ja') or '').strip()}
    nasv = 0
    for k, e in events.items():
        if _asv and not (e.get('venue') or '').strip():
            for u in (e.get('sources') or '').split():
                a = _ask(u)
                if a in _asv:
                    _m = _asvmap.get(_asvk(_asv[a]['venue']))
                    e['venue'] = _m.most_common(1)[0][0] if _m and len(_m) == 1 else _asvja.get(_asvk(_asv[a]['venue'])) or _asvc(_asv[a]['venue'])
                    if _asv[a]['source'] not in (e.get('sources') or '').split():
                        e['sources'] = ((e.get('sources') or '') + ' ' + _asv[a]['source']).strip()
                    nasv += 1
                    break
    print(f'ASJJF の案内ページの会場を入れた大会: {nasv}')
    # 公式の一覧・案内ページから入った英字の会場名（日本の会場）を、上の表（asjjf_venue_ja.tsv）の日本語の書き方にする（作業8 2026-12-30）
    nvja = 0
    for e in events.values():
        if e.get('promotion') in ('asjjf', 'sjjjf', 'sjjif') and _asvja.get(_asvk(e.get('venue'))):
            e['venue'] = _asvja[_asvk(e['venue'])]
            nvja += 1
    print('ASJJF の英字の会場名を日本語にした大会:', nvja)
    for e in events.values():   # 同じ住所が何回も並ぶ出典（まとめた大会で50回など）を1つにする（122回目）
        e['sources'] = ' '.join(dict.fromkeys((e.get('sources') or '').split()))
    # SJJJF（スポーツ柔術日本連盟。ASJJF の日本の連盟）の名前の付いた大会は、SJJJF の大会として出す（作業D 2026-12-14。
    # 管理者の指示「JBJJF ASJJF SJJJF IBJJF SJJIF JJFJ の過去全ての大会の入賞者」で団体を分けて数えるため）
    for e in events.values():
        if e.get('promotion') == 'asjjf' and re.search(r'sjjjf', e.get('name') or '', re.I):
            e['promotion'] = 'sjjjf'
    # RISE VOA（40歳以上の大会、1分30秒2R）は RISE 公式のサイトで「アマチュア」の欄にある大会なので、アマチュアの団体 rise_ama にする（キックの戦績に数えない。106回目）
    for e in events.values():
        if e.get('promotion') == 'rise' and re.match(r'RISE\s*VOA', e.get('name') or '', re.I):
            e['promotion'] = 'rise_ama'
    # プロの団体の名前で入っていたアマチュアの大会を、アマチュアの団体にする（MMA の戦績に数えない。107回目）。大会名で決めるので、毎日の取り込みで新しく入る大会も同じになる。
    #   Fighting NEXUS の NexusSPROUT・NEXUS GAMES・NEXUS FESTIVAL・NEXUS JUNIOR JAPAN GP（公式の「アマチュア大会」）→ nexus_ama
    #   PFC の STONES・ROOKIES（大会名に「アマチュア大会」「アマチュアPFC」、STONES＆ROOKIES、Nexus SPROUT North）→ p4p_ama（G-FIGHT やプロの PFC と同じ日の大会はそのまま）
    #   RIZIN甲子園（高校生のアマチュアの大会。試合の欄に「アマチュア」）→ rizin_koshien
    #   アマチュアDEEP（第1回・西調布）→ deep_ama、DEEP JEWELS アマチュア → deep_jewels_ama、スマックガールのアマチュア大会 → smackgirl_ama
    for e in events.values():
        pr0, nm0 = e.get('promotion'), e.get('name') or ''
        if pr0 == 'nexus' and re.search(r'Nexus\s*SPROUT|NEXUS\s*(GAMES|FESTIVAL|JUNIOR)', nm0, re.I):
            e['promotion'] = 'nexus_ama'
        elif pr0 == 'pound_4_pound_fighting_championship' and re.search(r'アマチュア大会|^(.*[Pp]resents\s*)?(アマチュアPFC|STONES＆ROOKIES|Nexus SPROUT)|第1部 SPROUT', nm0):
            e['promotion'] = 'p4p_ama'
        elif pr0 == 'rizin' and re.match(r'(.*presents\s*)?RIZIN甲子園', nm0, re.I):
            e['promotion'] = 'rizin_koshien'
        elif pr0 == 'deep' and re.match(r'DEEP\s*JEWELS', nm0, re.I) and 'アマチュア' not in nm0:
            # 公式の新しい結果から自動で入った DEEP JEWELS（DEEP JEWELS 55 など）が deep のままだったので、DEEP JEWELS にする（作業13 2026-12-25）
            e['promotion'] = 'deep_jewels'
        elif pr0 == 'deep' and (re.match(r'(第\d+回)?アマチュアDEEP', nm0) or re.search(r'フューチャーキング|FUTURE KING|フューチャートーナメント', nm0, re.I) or ('公武堂' in nm0 and not re.search(r'IMPACT|club\s*DEEP', nm0, re.I))):
            # DEEP 公式の過去の大会の一覧（https://www.deep2001.com/past-deep-jewels/）に「フューチャーキングトーナメント ※アマチュアオープントーナメント大会」、
            # 「アマチュア大会：DEEP公武堂ファイト（中部地区）」とある（「DEEP NAGOYA IMPACT 公武堂ファイト」「clubDEEP 公武堂ファイト」はプロの大会なので外す）
            e['promotion'] = 'deep_ama'
        elif pr0 == 'deep_jewels' and 'アマチュア' in nm0:
            e['promotion'] = 'deep_jewels_ama'
        elif pr0 == 'smackgirl' and 'アマチュア' in nm0:
            e['promotion'] = 'smackgirl_ama'
        elif pr0 == 'battle_code' and re.search(r'Amateur Fighters', nm0, re.I):   # Battle Code - Grow Up Bout: Amateur Fighters
            e['promotion'] = 'battle_code_ama'
        elif pr0 == 'grachan' and (re.search(r'SCRAMBLE AMATEUR', nm0, re.I) or re.match(r'(第\d+回)?\s*GRACHAN\s*(チャレンジ|CHALLENGE)', nm0, re.I)):
            # GRACHAN & KROSS×OVER SCRAMBLE AMATEUR と、GRACHANチャレンジだけの大会（公式のルール https://grachan.jp/challenge-rule/ に「アマチュア全クラス」。
            # 「GRACHAN49 ＆ 第22回GRACHANチャレンジ」「GRACHAN 66 × GRACHANchallenge」のようなプロの大会と一緒のものはそのまま）
            e['promotion'] = 'grachan_ama'
    # 大会名の頭の日付「2009年3月14日（土）Krush.2」「2017年02月12日 DUEL.9」と「次回興行 DUEL.13 …」を外す（公式の結果一覧の見出しの形がそのまま入っていたもの。111回目）
    for e in events.values():
        nm = e.get('name') or ''
        nn = re.sub(r'^(?:\d{4}年\s*\d{1,2}月\s*\d{1,2}日?\s*(?:[（(][^）)]{1,6}[）)])?|次回(?:興行|大会)[\s:：]*)\s*', '', nm)
        if nn != nm and len(nn) >= 3:
            e['name'] = nn
    # 公開を保留している団体（site.json の hidden_promotions）は載せない
    hide = set(site.get('hidden_promotions') or [])
    for k in [k for k, e in events.items() if e.get('promotion') in hide]:
        events.pop(k, None); bouts.pop(k, None); PODIUM.pop(k, None)
        EVDROPPED.setdefault(k, '公開を保留している団体（hidden_promotions）')
    # キックのアマチュアは載せない（管理者の指示 2026-12-19「キックのアマチュアは全て削除していい。今後も更新しなくていい」）。
    # MMA のアマチュアも、修斗・パンクラス・DEEP・JMMAF・MMA甲子園・RIZIN甲子園・アジア競技大会・BreakingDown・コンプリートファイティング・リングスアマチュアと
    # アマチュアシュートボクシングのほかは載せない（同 16:24）。kick_amateur_drop はアマチュアの団体のうち残すもの以外のすべて
    # site.json の kick_amateur_drop の団体は大会ごと消し、ほかの大会でもルールが「アマチュア（立ち技）」の試合は消す
    # （BreakingDown と新空手は対象外）。試合が無くなった大会も消す
    kdrop = set(site.get('kick_amateur_drop') or [])
    kkeep = {'breakingdown', 'shinkarate', 'shoot_boxing_ama'}   # アマチュアシュートボクシングは残す（管理者の指示 2026-12-19 16:24）
    for k in list(events):
        pk = events[k].get('promotion')
        if pk in kdrop:
            events.pop(k, None); bouts.pop(k, None); PODIUM.pop(k, None)
            EVDROPPED.setdefault(k, f'載せないアマの団体（kick_amateur_drop：{pk}）')
            continue
        if pk in kkeep or k not in bouts:
            continue
        L = bouts[k]
        _AB = re.compile(r'アマチュア|アマキック|サマックレン|(?:ジュニア|キッズ|Jr\.?\s*)セミプロ|クラス[BC](?![a-zA-Z])|NEXT[☆・]?LEVEL|TOP☆RUN|KAMINARIMON|キッズ|中学生|ジュニアハイスクール|(ジュニア|Jr\.?)\s*[-‐－]?\s*\d+(\.\d+)?\s*([kK]g|㎏|ｋｇ)')   # TOP☆RUN は DEEP☆KICK の「アマチュア選手のみの大会」（公式 https://www.deep-kick.com/2023/02/05/article-1001294086/）
        # 「セミプロ」の試合は残す（決め事(s) 2026-12-30：SB・Stand up・BURST・LEGEND・RISE・MA日本のセミプロはプロと同じに数える。
        # ジュニアセミプロ・Jr. のセミプロは子どもの試合なので外す。受け箱 466 行。作業5 37回目）
        _AP = set(site.get('amateur_promotions') or [])
        def _kama(b):
            r = b.get('rule') or ''
            # シュートボクシングの大会の中の SB アマチュアの試合（オープニングマッチ・アマチュアクラス・Jr・キッズなど）は、
            # 「アマチュアシュートボクシング」として残す（12-19 16:24 の決まり）。消さずに、プロの戦績に数えない印 _sbama を付ける
            # （公開用の bouts.json ではルールを「アマチュア（立ち技）」に、選手の静的ページのキックの戦績にも数えない。受け箱 340・341 行。作業5 2026-12-30）
            if pk == 'shoot_boxing' and re.search('キック|ムエタイ|シュート', r):
                if _AB.search((b.get('weight') or '') + ' ' + (b.get('title') or '')) or SB_AMA_NOTE.search(b.get('note') or ''):
                    b['_sbama'] = True
                return False
            if r == 'アマチュア（立ち技）':
                return True
            if r == 'ボクシング':   # アマチュアのボクシングも載せない（決め事(n) 2026-12-30。残す12団体に無い。作業5）
                return not (pk or '').startswith('boxing_') and (pk in _AP or bool(_AB.search((b.get('weight') or '') + ' ' + (b.get('title') or '') + ' ' + (events[k].get('name') or ''))))
            return r != 'ボクシング' and bool(re.search('キック|ムエタイ|ボクシング', r)) and (pk in _AP or bool(_AB.search((b.get('weight') or '') + ' ' + (b.get('title') or ''))))
        L2 = [b for b in L if not _kama(b)]
        if len(L2) != len(L):
            bouts[k] = L2
            if not L2 and not PODIUM.get(k):
                events.pop(k, None); bouts.pop(k, None)
                EVDROPPED.setdefault(k, 'アマの試合を外して試合が無くなった大会')
    # プロの団体の大会の中の、階級・題の欄に「アマチュアSルール」「アマチュアMMA」「アマ修斗」などとある MMA の試合（ルールが空＝プロの MMA）は
    # 「アマチュア（MMA）」にする（DEEP・DEEP JEWELS の大会の「アマチュアSルール」の試合が取り込みのたびにプロの MMA で入っていた。決め事(w)。作業5 36回目）
    _APR = set(site.get('amateur_promotions') or [])
    _AMX = re.compile(r'アマチュア|アマ修斗|アマ\s*MMA|アマ総合|アマDEEP|アマパンクラス')
    _namx = []
    for k, L in bouts.items():
        if (events.get(k) or {}).get('promotion') in _APR:
            continue
        for b in L:
            if not (b.get('rule') or '').strip() and _AMX.search((b.get('weight') or '') + ' ' + (b.get('title') or '')):
                b['rule'] = 'アマチュア（MMA）'
                _namx.append((k, b.get('fighter1'), b.get('fighter2'), (b.get('weight') or '')[:30]))
    print('プロの大会の中の「アマチュア…ルール」の MMA の試合をアマチュア（MMA）にした:', len(_namx), _namx[:10])
    _sba = [(k, b.get('fighter1'), b.get('fighter2')) for k, L in bouts.items() for b in L if b.get('_sbama')]
    print('シュートボクシングの大会の中の SB アマチュアの試合（残してプロの戦績に数えない）:', len(_sba), _sba[:12])
    return site, promos, events, bouts, fighters


# シュートボクシングの大会の試合の備考で、SB アマチュアの試合と分かる書き方（GSB のブログの「オープニングマッチ OP1（アマチュア）」
# 「アマチュアクラス第1試合」「オープニングアマチュアファイト」、GBR・eFight の「SBアマチュアワンマッチルール」など。作業5 2026-12-30）
SB_AMA_NOTE = re.compile(r'（アマチュア）|アマチュアクラス|アマチュアファイト|アマチュアワンマッチ|SBアマチュア|アマチュア\s*(ルール|の部|クラス|部門)|オープニングマッチ\s*OP\d')
PODIUM = {}
# 極真会館・新極真会（作業K 2026-12-17）。大会に出た選手は、このサイトの同じ名前の柔術・キック・MMA の選手と同じ人かどうか名前だけでは分からないので、
# 出典で同じ人と確かめた選手（data/kyokushin/same_person.tsv：name, fighter_id, note）のほかは、空手だけの選手ページにする
KARATE = {'kyokushin', 'shinkyokushin', 'kyokushinkan'}   # 極真館は決め事(af)
KNAME = {r['name']: r['to'] for r in read_tsv(os.path.join(DATA, 'kyokushin', 'names.tsv'))}
_PODEN = {}   # 表彰台（data/podium.tsv）の入賞のローマ字の名前（大会, 何番目）
PAID = {}
LD = {}
SAMEID = {}
PRO = {}
SDCHG = []
EVMERGED = {}   # 同じ日・同じ団体などでまとめた大会 → まとめ先の大会番号（作業8 2026-12-27）
BIDNEW = set()   # data/bout_ids.tsv で、まだ無い番号（入賞だけの名前のページ n… など）に試合を付けたときの番号（名前は試合の仮の名前。作業5 2027-01-02 57回目）


def bidname(fout, fid, nm):
    """bout_ids で試合を付けた入賞だけのページ（BIDNEW）は、ページ名を入賞の名前（日本語名・空白のある英字）にする。
    試合のローマ字から作った仮の名前が「IdaTakeshi」「HAYATEKAKESU」のようになっていた（井田武・掛須颯 ほか。作業4 の受け箱 786・814）。
    仮の名前が日本語なら、入賞の名前がローマ字のときは変えない"""
    if fid not in BIDNEW or fid not in fout or not nm:
        return
    cur = fout[fid][0] or ''
    jp = lambda x: bool(re.search(r'[ぁ-んァ-ヶ一-龥]', x or ''))
    if jp(cur):   # 試合の名前が日本語なら今までどおり（武尊・淺野重光 などは試合の書き方のまま。直すなら page_names.tsv）
        BIDNEW.discard(fid)
        return
    if jp(nm):
        BIDNEW.discard(fid)   # 日本語名の入賞が来たら決まり（ローマ字の入賞が先に来ても、あとの日本語名の入賞を使う）
    elif fid in BIDROMA:
        return   # ローマ字の入賞は最初の1つだけ（入賞のページを作るときと同じ。区分ごとに書き方が違って行ったり来たりしないように）
    else:
        BIDROMA.add(fid)
    new = re.sub(r'[\s　]+', '', nm) if jp(nm) else re.sub(r'\s+', ' ', nm).strip()
    if new != cur:
        BIDRENAMED.append(f'{fid} {cur}→{new}')
    fout[fid][0] = new


BIDRENAMED = []
BIDROMA = set()


def space_names(fout):
    """日本語の選手ページの名前に残った姓と名のあいだの空白（半角・全角）を外す（塩津 奏太 → 塩津奏太。作業4 の受け箱 828。作業5 2027-01-02 58回目）。
    漢字・ひらがなを含む名前は空白を外し、カタカナだけの名前は「・」でつなぐ（イム ドンジュ → イム・ドンジュ）。字は変えない。
    英字・数字のまざる名前と、外すとほかのページと同じ名前になるもの（「駒津 純二」と「駒津純二」は別の人かもしれない）は変えない"""
    key = lambda x: re.sub(r'[\s　・･]', '', x or '')
    taken = collections.Counter(key(v[0]) for v in fout.values() if v and v[0])
    done = []
    for fid, v in fout.items():
        nm = (v[0] or '') if v else ''
        if not re.search(r'[ 　]', nm.strip()) or re.search(r'[A-Za-zＡ-Ｚａ-ｚ0-9０-９]', nm):
            continue
        parts = re.split(r'[ 　]+', nm.strip())
        if len(parts) < 2 or not all(re.fullmatch(r'[ぁ-んァ-ヶー\u3400-\u9fff\uf900-\ufaff々〆・･＝=]+', p) for p in parts):
            continue
        if taken[key(nm)] > 1:
            continue
        new = '・'.join(parts) if all(re.fullmatch(r'[ァ-ヶー・･]+', p) for p in parts) else ''.join(parts)
        if new != nm:
            v[0] = new
            done.append(f'{fid} {nm}→{new}')
    return done


EVDROPPED = {}   # ビルドで消した大会 → 消した理由（bout_ids_unmatched.tsv の「大会が無い」に書く。作業5 2027-01-01 51回目）
GYM_USED = set()   # 所属を当てた（大会, 名前）。使われなかった data/gyms.tsv の行は _site/data/gyms_unmatched.tsv
GYM_ROWS = []
URLDATES = collections.defaultdict(set)   # 取り込みの出典のページの住所 → 載っている大会の日付（1ページに何大会も載る出典を見分ける。作業B 10回目）
DROPPED = []   # キック・グラップリングだけなので載せなかった、海外の団体の大会と、同じ日の別の大会に入っている試合だけの大会（_site/data/dropped_events.tsv。作業B 10回目）
FIXMULTI = []  # data/fixes.tsv で、2つ以上の試合に当たった行（_site/data/fixes_multi.tsv）
_RDLINK = []   # IBJJF のトーナメント表のローマ字の選手を JBJJF の読みでつないだ組（_site/data/ibjjf_reading_links.tsv に書く。作業8 2026-12-30）
EVFIXMISS = []   # data/event_fixes.tsv で、大会番号が見つからなかった行（_site/data/fixes_unmatched.tsv の後ろに event_fixes として書く）
SAMEDAY_NAME = []   # 大会名の訂正で、同じ日の大会のまとめで残る番号が変わったもの（_site/data/sameday_name_main.tsv。作業5 2026-12-26）
FIXMISS = []   # data/fixes.tsv で、どの試合にも当たらなかった行（_site/data/fixes_unmatched.tsv）
FIXHITB = []   # data/fixes.tsv の行と当たった試合（作業5 2027-01-02）
FIXGONE = []   # 当たった試合が全部 exclude.tsv で消えた行（作業5 2027-01-02）
EXREASON = {}   # exclude.tsv で消した試合（大会, 2人）→ 理由
SDBIRTH = {}
SBGYM = []
CORE_ROW = {}   # data/core の表から来た試合の行（bout_out の行の id）。作業5 42回目
BXONLY = set()   # ボクシングだけの選手ページの番号（「ボクシング|名前」から作ったもの。aliases.tsv で名前を変えない。作業5 42回目）
OFFVID = {}   # 公式の結果ページの試合動画（大会id, 試合番号, 選手1の名前）→ URL
GNAME = lambda x: x


def winner_first_votes(meth):
    """判定の数字を勝った選手の側を先に（「判定0-3」→「判定3-0」。試合に勝者がいるときだけ呼ぶ）。
    採点が3つ並ぶ形（修斗 2001年ごろの「判定 19-20 18-20 18-19」）は、前は最初の組だけ入れ替えて「判定20-19 18-20 18-19」になっていた。
    勝った側が先の組と負けた側が先の組を数え、負けた側が先の方が多いときだけ全部の組を入れ替える（作業5 2027-01-01 53回目）"""
    m = re.match(r'^(.*?判定)\s*(\d+)\s*[-－]\s*(\d+)(.*)$', meth or '')
    if not m:
        return meth
    pp = list(re.finditer(r'(?<![\d.])(\d{1,3})\s*([-－])\s*(\d{1,3})(?![\d.])', m[4]))
    if pp and re.search(r'\d', m[4][:pp[0].start()]) is None and not re.match(r'\s*[（(]', m[4]):
        al = [(int(m[2]), int(m[3]))] + [(int(p0[1]), int(p0[3])) for p0 in pp]
        if sum(a < c for a, c in al) <= sum(a > c for a, c in al):
            return meth
        out, last = [], 0
        for p0 in pp:
            out.append(m[4][last:p0.start()] + p0[3] + p0[2] + p0[1])
            last = p0.end()
        return f'{m[1]}{m[3]}-{m[2]}' + ''.join(out) + m[4][last:]
    x, y = sorted((int(m[2]), int(m[3])), reverse=True)
    return f'{m[1]}{x}-{y}{m[4]}'


def cancel_upcoming(upcoming, rows, evdate):
    """data/cancelled_bouts.tsv の行（event_id, fighter1, fighter2, …）の2人の今後の予定のカードに【中止】を付け、付けた数を返す。
    大会の日は、その大会がサイトにあればその日（evdate）、無ければ大会番号の中の8桁の日付。どちらも無い行は同じ2人のカードならどの日でも（作業5 2027-01-01 53回目）"""
    ck = lambda x: re.sub(r'[\s・･　]', '', x or '')
    cx = []
    for r in rows:
        eid = (r.get('event_id') or '').strip()
        m8 = re.search(r'(20\d\d)(\d\d)(\d\d)', eid)
        d = evdate.get(eid) or (f'{m8[1]}-{m8[2]}-{m8[3]}' if m8 else '')
        if (r.get('fighter1') or '').strip() and (r.get('fighter2') or '').strip():
            cx.append((d, frozenset((ck(r['fighter1']), ck(r['fighter2'])))))
    n = 0
    for u in upcoming:
        for c in u.get('c') or []:
            if len(c) >= 2 and any((not d0 or d0 == u.get('d')) and pr == frozenset((ck(c[0]), ck(c[1]))) for d0, pr in cx) \
                    and not str(c[2] if len(c) > 2 else '').startswith('【中止】'):
                if len(c) > 2:
                    c[2] = '【中止】' + (c[2] or '')
                else:
                    c.append('【中止】')
                n += 1
    return n


def gym_cut(x):
    """所属の後ろに続く体重・学年・電話番号などを外す（「GSB多治見）69.0kg」「NEW GROUND）139/35・小4」。開くかっこの無い「）」から後ろを切る。118回目）"""
    d = 0
    for i, c in enumerate(x):
        if c in '（(':
            d += 1
        elif c in '）)':
            if d == 0:
                x = x[:i]   # ここで終わらず、残りの「藤原/50・2kg」も下で外す（作業B 15回目）
                break
            d -= 1
    x = re.sub('[\ue000-\uf8ff]', '', x)
    x = re.sub(r'^\s*\d{1,2}\s*[=＝]\s*(?=\S)', '', x)   # eFight の「27=タイ」「22=真門」の頭の年齢（国名だけの所属を下で空にするため、先に外す。作業7 の気づき・作業5 43回目）
    x = re.sub(r'(?<=[A-Za-zァ-ヶー])[?？](?=柔術)', '', x)   # 「Golleta?柔術」「ゴロッタ?柔術」（出典の字化けの「?」。作業5 2026-12-26）
    x = re.sub(r'(?<=.)[/／]\s*(?:\d{2,3}(?:[.・]\d+)?\s*kg|\d{1,2}歳|\d{1,2}位|\d{1,2}点|戦極育成選手|戦極トライアウト生|(?:トライアウト)?20\d\d[^/／]*)$', '', x)
    x = re.sub(r'^(?:KOR|THA|CHN|JPN|BRA|USA|RUS)[/／](?=.)', '', x)   # 国の記号「KOR/KHANジム」（作業B 15回目）
    x = '' if re.fullmatch(r'\d{2,3}cm(?:/[\d.]+kg)?|(?:戦極|SRC|GRACHAN)育成選手', x.strip()) else x   # 「藤原/50・2kg」「y-park/22歳」「截空道/6位」（119回目）
    x = re.sub(r'^(?:白|灰|黄|青|紫|茶|黒)[/／](?=.{2})|(?<=.{2})[/／](?:白|灰|黄|青|紫|茶|黒)帯$', '', x.strip())   # 「青/GRABAKA柔術クラブ」「グラスコ柔術アカデミー/青帯」（帯と所属が続けて書かれた出典。作業H 2026-12-16 7回目）
    return '' if GYM_COUNTRY.fullmatch(x.strip()) else x


# 所属の「フリー」「無所属」（とその書き方違い）は所属ではないので、サイトには出さない（25日 01:50 の決まり「フリーは入れない」を、ビルドで全部空にする。
# リーダー 27回目・作業5 2026-12-26）。build.py の中の選手の分け（split_person.tsv の「フリー」「無所属」の行）・同じ所属でつなぐ処理には元の値を使い、
# 書き出す直前（bouts.json・入賞の pd/・選手の pf/・選手の所属）だけで空にする
FREE_GYM = re.compile(r'(?:フリー|フリーランス|無所属|無所属orフリー|free|freelance|所属なし|不明|[?？]+|[-－―ー]+)', re.I)   # 「--」（BOM の結果の空きの印）・「不明」も（作業5 2026-12-26）   # 「???」（出典の字化けだけのもの）も


def gym_show(x):
    """書き出す所属：「フリー」「無所属」などは空にする（作業5 2026-12-26）"""
    return '' if x and FREE_GYM.fullmatch(unicodedata.normalize('NFKC', x).strip()) else x


# 所属の欄に国の名前だけが書かれているもの（外国人選手の「（タイ）」）。所属ではないので空にする（119回目）
GYM_COUNTRY = re.compile(r'(?:タイ|韓国|中国|台湾|香港|モンゴル|ベトナム|ミャンマー|カンボジア|フィリピン|アメリカ|米国|カナダ|メキシコ|ブラジル|ロシア|ウクライナ|ポーランド|イラン|トルコ|モロッコ|オランダ|フランス|イギリス|英国|ドイツ|イタリア|'
                         r'スペイン|ベルギー|スウェーデン|オーストラリア|豪州|ノルウェー|フィンランド|デンマーク|ギリシャ|カザフスタン|アルメニア|スロバキア|オーストリア|リトアニア|チュニジア|ポルトガル|ベラルーシ|ニュージーランド|ブルガリア|'
                         r'日本|アルゼンチン|チリ|ペルー|コロンビア|ベネズエラ|キューバ|エジプト|ナイジェリア|ガーナ|南アフリカ|インドネシア|マレーシア|シンガポール|インド|キルギス|ウズベキスタン|タジキスタン|ジョージア|アゼルバイジャン|'
                         r'ルーマニア|セルビア|クロアチア|チェコ|ハンガリー|スイス|アイルランド|イスラエル|モルドバ|ラトビア|エストニア)(?:王国|国|共和国|連邦)?(?:出身|代表)?|\d{1,2}歳'
                         r'|U\.?K\.?|THA|KOR|ITA|FRA')   # 国名・国の記号だけのもの（K-1 の海外予選の「ノルウェー」、RISE の「THA」、マット・スケルトンの「U.K.」。作業3 2026-12-25）


def records_owner(fid, merged, remap):
    """data/records の戦績を出す選手番号（作業1 の data/records/remap.tsv。作業5 2026-12-26）。
    remap の行は元の番号でも、まとめた後の番号でも当たる。行き先（to）がまとめられて消えた番号なら、まとめ先に出す。to が空なら ''（出さない）"""
    for k in (fid, merged.get(fid, fid)):
        if k in remap:
            to = remap[k]
            return merged.get(to, to) if to else ''
    return merged.get(fid, fid)


MERGED = {}   # 消えた選手番号 → まとめ先の選手番号（Wikipediaの記録の付け替えに使う）


def merge_fighters(events, bouts, fighters):
    """同じ選手が2つの番号に分かれているものをまとめ、番号のない名前を選手につなぐ。
    推測で別人をまとめないよう、次のときだけまとめる：
      ・名前が4文字以上（「アキラ」「豪」のようなリングネームは別人の可能性があるので除く）
      ・同じ日に両方の番号が試合をしていない
      ・同じ団体で試合をしていて、活動した年が重なるか5年以内に続いている"""
    dates = collections.defaultdict(set)
    proms = collections.defaultdict(set)
    for eid, bl in bouts.items():
        d = (events.get(eid) or {}).get('date', '')
        pr = (events.get(eid) or {}).get('promotion', '')
        for b in bl:
            for k in ('1', '2'):
                if b.get(f'fighter{k}_id'):
                    dates[b[f'fighter{k}_id']].add(d)
                    proms[b[f'fighter{k}_id']].add(pr)
    def key(n):
        return re.sub(r'[\s・･=＝.．　]', '', unicodedata.normalize('NFKC', n or '')).lower()
    groups = collections.defaultdict(list)
    for fid, n in fighters.items():
        if dates.get(fid):
            groups[key(n)].append(fid)
    for k, ids in groups.items():
        if len(ids) < 2 or len(k) < 4 or re.match(r'(?:キム|イ|パク|チェ|チョン|カン|リー|リ|ユン|ハン)[・･]', fighters[ids[0]]):
            continue   # 同じ名前の多い韓国・中国系の名前はまとめない
        ids.sort(key=lambda i: -len(dates[i]))
        main = ids[0]
        for o in ids[1:]:
            a, b = dates[main], dates[o]
            if a & b or not (proms[main] & proms[o]):
                continue
            ya = [int(x[:4]) for x in a if x[:4].isdigit()]; yb = [int(x[:4]) for x in b if x[:4].isdigit()]
            if not ya or not yb or min(yb) > max(ya) + 5 or min(ya) > max(yb) + 5:
                continue
            MERGED[o] = main
            dates[main] |= b
            proms[main] |= proms[o]
    uniq = {k: ids[0] for k, ids in groups.items() if len(k) >= 4 and len({MERGED.get(i, i) for i in ids}) == 1}
    for eid, bl in bouts.items():
        pr = (events.get(eid) or {}).get('promotion', '')
        for b in bl:
            for k in ('1', '2'):
                f = b.get(f'fighter{k}_id')
                if f in MERGED:
                    b[f'fighter{k}_id'] = MERGED[f]
                elif not f:
                    hit = uniq.get(key(b.get(f'fighter{k}')))
                    if not hit:
                        continue
                    h = MERGED.get(hit, hit)
                    d = (events.get(eid) or {}).get('date', '')
                    ys = [int(x[:4]) for x in dates[h] if x[:4].isdigit()]
                    # 同じ団体に出ている同じ名前の選手につなぐ。別の団体でも、名前が4文字以上で、
                    # その選手の活動期間（前後3年）の中の試合で、同じ日に別の試合をしていなければつなぐ
                    near = d[:4].isdigit() and ys and min(ys) - 3 <= int(d[:4]) <= max(ys) + 3 and d not in dates[h]
                    if pr in proms[h] or near:
                        b[f'fighter{k}_id'] = h


STATIC = set()   # 静的ページ（f/…html）がある選手
# 選手ページを作らない・名前にリンクを付けない選手（data/nolink.tsv。管理者の指示 2026-12-16「石井基善のリンクを外して」）。
# 名前は大会の試合の一覧などにそのまま文字で出る
NOLINK_NAMES = set()
NOLINK_IDS = set()


def fhref(fid, pre='../'):
    return f'{pre}f/{fid}.html' if fid in STATIC else f'{pre}index.html#f-{fid}'


# 王座の名前 → その王座を持つ団体（歴代王者をどの団体の大会で争われても1本にする。認定団体〔WPMF・WMC・WBCムエタイ・ラジャダムナン など〕は入れない）
_BELT_OWNER = [(r'^Bellator', 'bellator'), (r'^DEEP ?JEWELS', 'deep_jewels'), (r'^DEEP(?!☆| ?☆)(?!.*JEWELS)', 'deep'), (r'^DREAM', 'dream'), (r'^修斗', 'shooto'),
               (r'^WSOF', 'wsof'), (r'^キング・オブ・パンクラス', 'pancrase'), (r'級NKB$', 'nkb'), (r'級J-NETWORK$', 'j_network'),
               (r'級INNOVATION(日本)?$', 'japan_kickboxing_innovation'), (r'級NJKF$', 'njkf'), (r'^REBELS|級REBELS(-MUAYTHAI)?$', 'rebels')]


# キックの認定団体の王座の歴代の見出しにする鍵（決め事(aa)。kick_title_bodies.tsv の「認定団体」→ 団体の鍵。興行の団体と同じ名前のものはその鍵、
# ほかは歴代王者だけに出す鍵〔promotions.tsv に表示名、main は空＝団体の一覧に出さない〕。作業5 39回目）
KICK_BODY_KEY = {'WPMF日本': 'wpmf_japan', 'WPMF世界': 'wpmf_world', 'WBCムエタイ日本': 'wbc_muaythai', 'WBCムエタイ日本統一': 'wbc_muaythai', 'WBCムエタイ世界': 'wbc_muaythai',
                 '全日本キックボクシング連盟': 'ajkf', 'ラジャダムナンスタジアム': 'rajadamnern_stadium', 'ルンピニースタジアム': 'lumpinee_stadium',
                 'WMC日本': 'wmc_japan', 'WMC世界': 'wmc', 'WMCインターコンチネンタル': 'wmc', 'M-1': 'm1_muaythai', 'M-1世界': 'm1_muaythai', 'WKA世界': 'wka',
                 'WBKF': 'wbkf', 'DBS': 'dbs', '西日本統一': 'west_japan_unified', 'ミネルヴァ': 'minerva', 'RKA': 'rka', 'RKS': 'rks', '聖域統一': 'seiiki',
                 'プロムエタイ協会': 'pro_muaythai_association', 'WKBA': 'wkba', 'W clutch': 'w_clutch', 'ISKA': 'iska'}


_SPG = None
def sp_group(name):
    """data/same_person.tsv で同じ人とした名前の組（空白を外した名前の集まり。自分を含む）。名前で当てる fixes・gyms の行が、
    aliases.tsv から same_person.tsv へ移した名前（試合の名前が元の書き方に戻る）でも当たるように使う（作業4 の頼み。作業5 39回目）"""
    global _SPG
    if _SPG is None:
        _SPG = {}
        par = {}
        def root(x):
            while par.get(x, x) != x:
                x = par[x]
            return x
        for r in read_tsv(os.path.join(DATA, 'same_person.tsv')):
            a, b = re.sub(r'[\s　]', '', r.get('name') or ''), re.sub(r'[\s　]', '', r.get('to') or '')
            if a and b and a != b:
                ra, rb = root(a), root(b)
                if ra != rb:
                    par[ra] = rb
                par.setdefault(a, a); par.setdefault(b, b)
        grp = collections.defaultdict(set)
        for x in par:
            grp[root(x)].add(x)
        for g in grp.values():
            for x in g:
                _SPG[x] = g
    k = re.sub(r'[\s　]', '', name or '')
    return _SPG.get(k) or {k}


_ROWRULE = {}   # 歴代王者の行（id）→ 試合のルール（作業5 39回目）


def kick_div(pr, div, date, weight=''):
    """K-1・Krush の歴代王者の階級の書き方をそろえる（作業5 2026-12-30）。同じベルトが「K-1 WORLD GPライト級」「ライト級K-1 WORLD GP」「ライト級」
    「フェザー級第7代K-1 WORLD GP」「スーパーウェルター級第7代Krush」に分かれ、防衛が数えられていなかった。
    K-1 WORLD GP のベルトは k1 と k1_max（K-1 WORLD MAX の大会）のどちらで争われても k1 の1本にまとめる。
    団体名の無い階級だけの書き方は、K-1 は今の K-1（2014年から）の大会、Krush は Krush の大会のものだけ、その団体のベルトとみなす"""
    div = re.sub(r'^[&＆]\s*|(?<=[^\d\s])[‐\-－]+$', '', div).strip() or div
    div = re.sub(r'(?<=[A-Za-z])\s+(?=[ァ-ヶ一-龥])', '', div)   # 「GRACHAN バンタム級」と「GRACHANバンタム級」は同じ   # 「ライトヘビー級‐」「フェザー級ISSHIN-」「&WPMF世界フライ級ダブル」の切れ残り
    if pr == 'one' and re.fullmatch(r'(?:女子)?(?:スーパー)?[ァ-ヶー]+級', div):
        # 取り込みの ONE の大会（Friday Fights など）は階級の欄が「フライ級・キック(ONEムエタイ)・タイトルマッチ」。ほかの ONE の王座の書き方「ONEフライ級（ムエタイ）」にそろえる（作業5 2026-12-30）
        m = re.search(r'ONE\s*(ムエタイ|キックボクシング|サブミッション・?グラップリング|MMA)', weight or '')
        if m:
            return pr, f"ONE{div}（{'グラップリング' if 'グラップリング' in m[1] else m[1]}）"
        return pr, div
    if pr == 'bellator':   # Bellator のベルトは世界王座だけ（「Bellatorバンタム級」と「Bellator世界バンタム級」は同じ）
        return pr, re.sub(r'^Bellator(?!世界)\s*', 'Bellator世界', div)
    if pr == 'bigbang':   # Bigbang の大会の団体名の無い階級は Bigbang のベルト（「ウェルター級Bigbang」と「ウェルター級」は同じ）
        return pr, re.sub(r'^((?:女子)?(?:スーパー)?[ァ-ヶー]+級)\s*Bigbang$', r'\1', div)
    if pr not in ('k1', 'k1_max', 'krush'):
        return pr, div
    d = re.sub(r'第\d+代', '', div).strip()
    d = re.sub(r'スーパー・?(?=[ァ-ヶ])', 'スーパー・', d)
    d = re.sub(r'(-\d+(?:\.\d+)?kg)級$', r'\1', d)
    m = re.fullmatch(r'(K-1 WORLD GP|Krush)\s*(女子)?\s*((?:スーパー・)?[ァ-ヶー]+級|-\d+(?:\.\d+)?kg)', d)
    if m:
        brand, w = m[1], (m[2] or '') + m[3]
    else:
        m = re.fullmatch(r'(女子)?\s*((?:スーパー・)?[ァ-ヶー]+級|-\d+(?:\.\d+)?kg)\s*(K-1 WORLD GP|Krush)', d)
        if m:
            brand, w = m[3], (m[1] or '') + m[2]
        else:
            m = re.fullmatch(r'(女子)?((?:スーパー・)?[ァ-ヶー]+級|-\d+(?:\.\d+)?kg)', d)
            if not m:
                return pr, div
            if pr == 'krush':
                brand = 'Krush'
            elif date >= '2014':
                brand = 'K-1 WORLD GP'
            else:
                return pr, d
            w = (m[1] or '') + m[2]
    return ('k1' if brand == 'K-1 WORLD GP' else 'krush'), brand + (' ' if w[0] == '-' else '') + w


def strip_sponsor(n):
    """大会名から冠スポンサー（「○○ Presents」「（○○ presents）」）を外す。外すと空になるときはそのまま"""
    if not n or not re.search(r'presents', n, re.I):
        return n
    m = re.sub(r'[（(]\s*[^（）()]*?\s*presents\s*[）)]', '', n, flags=re.I)
    m = re.sub(r'^[「『]?\s*[^「」『』]*?\s*presents\s*[:：]?\s*', '', m, flags=re.I) if not re.search(r'[（(][^（）()]*presents', n, re.I) else m
    m = re.sub(r'\s+', ' ', m).strip(' 　')
    if n.startswith('「') and not m.startswith('「') and m.endswith('」'):
        m = m[:-1]
    return m or n


def podium_from_bouts(bs):
    """1つの区分の全試合（(選手1, 選手2, 勝者 '1'/'2') を試合の順に並べたもの）から、はっきり決まる順位だけ [(順位, 名前)] を返す。
    勝ち抜き戦と3人の組（負けた選手が3人目と戦う形）だけを読み、勝敗の分からない試合・組がいくつもある区分は読まない。
    準優勝・3位は、その区分で1つ以上勝った選手だけ（1つも勝っていない選手は、公式の入賞者に入っていないことがあるため）。作業D 2026-12-15"""
    won, lost = collections.Counter(), collections.Counter()
    for a, b, w in bs:
        if w not in ('1', '2') or not a or not b or a == b:
            return []
        won[a if w == '1' else b] += 1
        lost[b if w == '1' else a] += 1
    ppl = set(won) | set(lost)
    und = [p for p in ppl if not lost[p]]
    if len(und) != 1:
        return []
    ch = und[0]
    a, b, w = bs[-1]
    if (a if w == '1' else b) != ch:   # 最後の試合が決勝のはず
        return []
    ru = b if w == '1' else a
    out = [(1, ch)]
    if len(ppl) == 3 and len(bs) == 3 and sorted(won[p] for p in ppl) == [0, 1, 2]:
        return out + [(2, p) for p in ppl if won[p] == 1]
    if len(bs) != len(ppl) - 1 or max(lost.values()) > 1:
        return out if len(ppl) == 2 else []
    if won[ru]:
        out.append((2, ru))
    semi = []
    for p in (ch, ru):
        prev = [x for x in bs[:-1] if p in x[:2]]
        if prev:
            semi.append(prev[-1][1] if prev[-1][0] == p else prev[-1][0])
    if len(semi) == 2:   # 準決勝が2つあるときだけ（3人の区分は、3人目の順位が公式でまちまち）
        out += [(3, p) for p in semi if won[p]]
    return out
def podium_html(ps, fout=None):
    if not ps:
        return ''
    ja = lambda x: bool(re.search(r'[ぁ-んァ-ヶ一-龥]', x or ''))
    PL = {'1': '優勝', '2': '準優勝', '3': '3位'}
    def nm(p):   # 選手ページ（静的ページがあるのは選手番号 f の選手だけ。名前だけのページはサイト内の画面）
        f = p[5] if len(p) > 5 else ''
        if f and f not in NOLINK_IDS:
            n = ((fout or {}).get(f) or [''])[0]   # 公式の結果がローマ字だけでも、日本語の名前が分かっていれば「池田海南江（Kanae Ikeda）」と出す（app.js の bname と同じ。作業D 21回目）
            t = f'{n}（{p[2]}）' if p[2] and ja(n) and not ja(p[2]) else p[2]
            return f'<a class="u nb" href="{fhref(f)}">{html.escape(t)}</a>'
        return html.escape(p[2])
    rows = ''.join(f'<tr><td>{html.escape(div_ja(p[0]))}{"（" + p[4] + "人参加）" if len(p) > 4 and p[4] else ""}</td><td>{PL.get(str(p[1]), html.escape(str(p[1])))}</td><td>{nm(p)}</td><td>{html.escape(gym_show(GNAME((p[3] or '').strip())) if len(p) > 3 else '')}</td></tr>' for p in ps)   # 静的ページの入賞の所属も、画面（pd の JSON）と同じく書き方をそろえる（作業7 40回目）
    return f'<h2 class="sec">入賞者</h2><div class="tbl"><table><thead><tr><th>階級</th><th>順位</th><th>選手</th><th>所属</th></tr></thead><tbody>{rows}</tbody></table></div>'


def team_html(ts):
    if not ts:
        return ''
    rows = ''.join(f'<tr><td>{html.escape(t[0])}</td><td>{html.escape(t[1])}</td><td>{html.escape(t[2])}</td></tr>' for t in ts)
    return f'<h2 class="sec">出場チーム</h2><div class="tbl"><table><thead><tr><th>チーム</th><th>メンバー</th><th>成績</th></tr></thead><tbody>{rows}</tbody></table></div>'


def pname(promos, p):
    r = promos.get(p)
    return r['name'] if r and r.get('name') else p.replace('_', ' ').upper()


def write_json(name, obj):
    with open(os.path.join(OUT, 'data', name), 'w', encoding='utf-8') as fp:
        json.dump(obj, fp, ensure_ascii=False, separators=(',', ':'))


WIN = {'1': 1, '2': 2, 'draw': 'd', 'nc': 'nc'}


def head(site, title, desc, path, css_prefix='', ld=None):
    url = site['base_url'].rstrip('/') + '/' + path
    # 検索エンジン向けの構造化データ（JSON-LD）。</ を含む文字はエスケープする
    ldh = ''.join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + '</script>\n' for x in (ld or []))
    return f'''<!doctype html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{html.escape(url)}">
{'' if path.startswith('f/') else f'<link rel="alternate" type="application/rss+xml" title="本日の大会・過去のこの日の大会" href="{site["base_url"].rstrip("/")}/onthisday.xml">' + chr(10)}<meta property="og:title" content="{html.escape(title)}"><meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="website"><meta property="og:url" content="{html.escape(url)}">
{'' if path.startswith('f/n') else f'<meta property="og:image" content="{site["base_url"].rstrip("/")}/card.png"><meta name="twitter:card" content="summary_large_image">' + chr(10)}<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Anton&family=Dela+Gothic+One&family=Noto+Sans+JP:wght@400;500;700;900&display=swap">
<link rel="stylesheet" href="{css_prefix}style.css">
{ldh}</head><body>'''


def static_header(pre):
    return f'''<header class="top"><div class="wrap">
<a class="logo" href="{pre}index.html"><b>日本格闘技戦績録</b><span>JAPAN FIGHT RECORD</span></a>
<nav class="main" aria-label="メニュー"><a class="lnk" href="{pre}index.html#events">大会</a><a class="lnk" href="{pre}index.html#fighters">選手</a><a class="lnk" href="{pre}index.html#promotions">団体</a><a class="lnk" href="{pre}index.html#champions">歴代王者</a><a class="lnk" href="{pre}index.html#upcoming">今後の予定</a><a class="lnk" href="{pre}index.html#about">このサイトについて</a></nav>
<form class="hsearch" role="search" action="{pre}index.html" method="get"><label for="hq" style="position:absolute;left:-9999px">選手名・大会名で検索</label><input id="hq" name="q" type="search" placeholder="選手名・大会名で検索"><button type="submit">検索</button></form>
</div></header>'''


def foot(site, n_ev, n_b):
    return f'''<footer class="ft"><div class="wrap"><b>日本格闘技戦績録</b><span>{n_ev:,}興行・{n_b:,}試合を収録　データ更新日 {site["built"]}　記録の出典は各大会ページに記載</span><span>お問い合わせ：japan.mma.record@gmail.com</span><span>X（毎日の「本日の大会・過去のこの日の大会」）：<a class="lnk" href="https://x.com/japanmmarecord" target="_blank" rel="noopener">@japanmmarecord</a></span></div></footer></body></html>'''


def rt(b):
    r = b.get('round') or ''
    if r and not r.upper().endswith('R'):
        r += 'R'
    return ' '.join(x for x in (r, b.get('time') or '') if x)


# titles.tsv の note（サイトのタイトルの欄の「〜が王座獲得」など）から、調べた人の名前と日付（「。作業15 2026-12-26」など）を外す（作業5 2026-12-26）
# 出典のメモ（「（出典表記: …）」「（公式の結果ページの…）」「。別出典では…と記載」など）も外す（作業15 の知らせ。作業5 2026-12-26）
# 「（修斗クロニクルの試合の見出し「…」。リングネームの違いは…で合わせた）」も外す（作業11 の 429行。作業8 2026-12-27）
PUB_NOTE_MEMO = re.compile(r'日付は|出典|公式|Wikipedia|表記|記事|協会|ページ|資料|記載|記述|不明|作業|見出し|クロニクル|で合わせた')


# 決まり手の欄の調べたメモのかっこ（「判定3-0（記事表記は清水側から0-3）」「エキシビション（結果記載なし）」「一本（「ALL一本での優勝」と記載、技・時間の記載なし）」。
# 約45試合）はサイトに出さない。「結果記載なし」だけのものは空に（作業8 2026-12-27）
_METHOD_MEMO = re.compile(r'記事|出典|記載')


def method_show(m):
    m = m or ''
    if not _METHOD_MEMO.search(m):
        return m
    out, depth, buf = [], 0, ''
    for ch in m:
        if ch in '（(':
            depth += 1
        if depth:
            buf += ch
        else:
            out.append(ch)
        if ch in '）)' and depth:
            depth -= 1
            if not depth:
                if not _METHOD_MEMO.search(buf):
                    out.append(buf)
                buf = ''
    m = (''.join(out) + buf).strip()
    return '' if _METHOD_MEMO.search(m) else m


def pub_note(s):
    s = re.sub(r'[。、]?\s*作業[0-9０-９A-Z]+(?:\s*\d{4}-\d{2}-\d{2})?(?:\s*\d+回目)?', '', s or '')
    # いちばん外のかっこごとに見て、出典のメモなら丸ごと外す（入れ子のかっこも中に含める）
    out, depth, buf = [], 0, ''
    for ch in s:
        if ch == '（':
            depth += 1
        if depth:
            buf += ch
        else:
            out.append(ch)
        if ch == '）' and depth:
            depth -= 1
            if not depth:
                if not PUB_NOTE_MEMO.search(buf):
                    out.append(buf)
                buf = ''
    s = ''.join(out) + buf
    s = re.sub(r'\s*（\s*）', '', s)
    parts = [x for x in re.split(r'(?<=。)', s) if x.strip() and not PUB_NOTE_MEMO.search(x)]
    return ''.join(parts).strip().rstrip('。').strip()

# 出典の住所だけを残す（venues.tsv・event_fixes.tsv の出典の欄の住所のあとのメモ「（「Venue: …」。作業7）」などが空白で切れて、
# 住所でない切れ端がサイトの出典に並んでいた〔約60種類。メモの中の調べものサイトの名前も出ていた〕。住所は「（」「「」「、」の前で切り、
# 同じ住所は1つに。住所でないものは「海外の記録サイト」だけ残す。作業5 2026-12-26）
def src_tokens(s):
    out = []
    for t in s.split():
        if t.startswith(('http://', 'https://')):
            t = re.split(r'[（「、]', t)[0].rstrip('）」。')
        elif t != '海外の記録サイト':
            continue
        if t and t not in out:
            out.append(t)
    return out


def main():
    site, promos, events, bouts, fighters = load()
    site['built'] = datetime.date.today().isoformat()
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, 'data'))
    os.makedirs(os.path.join(OUT, 'e'))
    os.makedirs(os.path.join(OUT, 'f'))

    # 団体戦の結果（data/teams.tsv）だけがある大会も載せる
    team_keys = {(r.get('date', ''), methods.event_name(r.get('event_name_ja'))) for r in read_tsv(os.path.join(DATA, 'teams.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'amaqui', 'teams.tsv'))}
    # 海外で開かれた大会の日付は日本時間にする（現地の日付は LD に残し、カッコで出す）。開催地の決め方と始まる時刻の目安は tzlocal.py
    global LD
    LD = {}
    from zoneinfo import ZoneInfo
    abroad0 = set(site.get('world_promotions') or []) | set(site.get('grappling_promotions') or []) | set(site.get('bjj_promotions') or [])
    bjj0 = set(site.get('bjj_promotions') or [])
    for e in events.values():
        if e.get('promotion') not in abroad0 or not re.match(r'\d{4}-\d{2}-\d{2}$', e.get('date') or ''):
            continue
        lo_ = (e.get('_loc') or '').split(',', 1)   # 海外の記録サイトの「会場, 市, 国」。市と国を先に見る（O2 Arena はプラハにもロンドンにもある）
        z = (len(lo_) > 1 and tzlocal.zone_of(lo_[1])) or tzlocal.zone_of(e.get('_loc') or e.get('venue'), e.get('name'))
        if not z or e.get('_jst'):
            continue
        y, m, d = map(int, e['date'].split('-'))
        loc = datetime.datetime(y, m, d, 9 if e['promotion'] in bjj0 else 19, 0, tzinfo=ZoneInfo(z))
        jst = loc.astimezone(ZoneInfo('Asia/Tokyo')).date().isoformat()
        if jst != e['date']:
            LD[e['event_id']] = e['date']
            e['date'] = jst
    print(f'日付を日本時間にした海外の大会: {len(LD):,}')
    ev = sorted((e for e in events.values() if bouts.get(e['event_id']) or PODIUM.get(e['event_id'])
                 or (e['date'], methods.event_name(e['name'])) in team_keys), key=lambda e: (e['date'], e['event_id']))
    for e in ev:
        bouts.setdefault(e['event_id'], [])
    # 会場の欄の後ろの調べたメモのかっこ（「（CDF2記事の告知による）」など）は出さない（作業5 2026-12-26）
    for e in ev:
        if e.get('venue'):
            e['venue'] = re.sub(r'\s*（[^（）]*(?:記事|出典|告知|による|作業\d)[^（）]*）\s*$', '', e['venue'])
            # 海外の会場の国と会場名の間の区切りを「・」にそろえる（「韓国 Jangchung Gymnasium, Seoul」→「韓国・…」。海外の記録サイトから足した大会 約830。
            # ほかの大会は「アメリカ・…」で書いていた。作業5 2026-12-30 35回目）
            e['venue'] = _OV_CTRY_RE.sub(lambda m: m[1].replace(' ', '・') + '・', e['venue'])
    # 同じ会場の書き方（「東京・後楽園ホール」「後楽園ホール」「東京都・後楽園ホール」）を1通りにする（venues.py、data/venue_aliases.tsv。作業B 15回目）
    print('会場の書き方をそろえた大会:', venues.unify(ev, [(r.get('name'), r.get('to')) for r in read_tsv(os.path.join(DATA, 'venue_aliases.tsv'))]))
    # 冠スポンサーの名前（「宗明建設 Presents」「Yogibo presents」など）は大会名に出さない（管理者の指示 2026-12-11）
    for e in ev:
        e['name_full'] = e['name']
        e['name'] = strip_sponsor(e['name'])
        # THE ACE（Lemino修斗が 2027年1月22日の大会から独立した団体。管理者の指示 2026-12-16）は、修斗とは別の団体にする
        if e['date'] >= '2027-01-22' and re.search(r'THE ACE|Lemino修斗|Lemino ?Shooto', e['name'], re.I):
            e['promotion'] = 'the_ace'
    ev_list = [[e['event_id'], e['date'], e['promotion'], e['name'], e.get('venue', ''),
                src_tokens(e.get('sources') or ''), len(bouts[e['event_id']])] for e in ev]
    # 世界の団体・グラップリングの大会には、出場した日本人選手の名前を添える（一覧で見つけやすくするため）
    abroad = set(site.get('world_promotions') or []) | set(site.get('grappling_promotions') or []) | set(site.get('bjj_promotions') or [])
    in_jp = set()
    for e in ev:
        if e['promotion'] not in abroad:
            for b in bouts[e['event_id']]:
                in_jp.update(x for x in (b.get('fighter1_id'), b.get('fighter2_id')) if x)
    def is_jp(fid, n):
        if re.search(r'[ぁ-ん一-龥々]', n or '') and not re.match(r'(?:キム|イ|パク|チェ|チョン|カン|リー|リ|ソン|ワン|チャン|ジャン|リウ|リュウ)[・･]', n):
            return True
        return bool(fid and fid in in_jp and re.fullmatch(r'[A-Z0-9.\-"“” ]{2,}', n or ''))
    for row, e in zip(ev_list, ev):
        if e['promotion'] in abroad:
            names = []
            for b in bouts[e['event_id']]:
                for k in ('1', '2'):
                    n = b[f'fighter{k}']
                    if is_jp(b.get(f'fighter{k}_id'), n) and n not in names:
                        names.append(n)
            row.append(names)
        else:
            row.append([])
    # 団体公式のYouTube動画（data/videos.tsv：promotion, date, fighter1, fighter2, url, title, channel）
    vids = {}
    for r in read_tsv(os.path.join(DATA, 'videos.tsv')):
        u = r.get('url') or ''
        if not re.match(r'https://(www\.)?(youtube\.com|youtu\.be)/', u):
            continue
        vids[(r.get('date', ''), frozenset((norm(r.get('fighter1')), norm(r.get('fighter2')))))] = u
    for e in ev:
        for b in bouts[e['event_id']]:
            b['video'] = vids.get((e['date'], frozenset((norm(b['fighter1']), norm(b['fighter2'])))), '') or OFFVID.get((e['event_id'], str(b.get('match_no') or ''), re.sub(r'[\s　“”"・･•.．]', '', b.get('fighter1') or '').lower()), '')   # 公式の結果ページの動画（K-1 公式チャンネル）
    # 団体公式チャンネルの動画の一覧（data/yt/list.tsv、fetchers/yt_videos.py）：題名に両方の選手名が入っていて、
    # その団体の試合で当てはまるのが1試合だけのとき、その試合の公式動画にする
    used = set(vids.values())
    byp = collections.defaultdict(list)
    for e in ev:
        for b in bouts[e['event_id']]:
            n1, n2 = norm(b['fighter1']), norm(b['fighter2'])
            if len(n1) >= 2 and len(n2) >= 2:
                byp[e.get('promotion')].append((n1, n2, b))
    nyt = 0
    for r in read_tsv(os.path.join(DATA, 'yt', 'list.tsv')):
        if r['url'] in used:
            continue
        t = norm(r.get('title') or '')
        if 'FIGHT PASS' in (r.get('channel') or '').upper() and r['promotion'].replace('_', ' ').upper() not in (r.get('title') or '').upper().replace('-', ' '):
            continue   # いろいろな団体の動画が入るチャンネルは、題名に団体名があるものだけ
        hit = [b for n1, n2, b in byp.get(r['promotion'], []) if n1 in t and n2 in t]
        if len(hit) == 1 and not hit[0].get('video'):
            hit[0]['video'] = r['url']
            used.add(r['url'])
            nyt += 1
    print(f'公式チャンネルの一覧から付けた動画: {nyt}')
    # ボクシングの世界戦の選手：このサイトのほかの競技に同じ名前の人がいても、出典で同じ人と確かめた選手（data/boxing/same.tsv）だけを同じ選手ページにつなぐ。
    # それ以外は、ボクシングだけの選手ページにする（同じ名前の別の人とまとめないため。作業J 2026-12-17）
    _bxsame = {norm(r['name']) for r in read_tsv(os.path.join(DATA, 'boxing', 'same.tsv'))}
    _bxhit = collections.defaultdict(list)
    for fid, n in fighters.items():
        if isinstance(n, str) and norm(n) in _bxsame:
            _bxhit[norm(n)].append(fid)
    for e in ev:
        for b in bouts[e['event_id']]:
            for k in ('1', '2') if b.get('_bx') or b.get('_bxo') else ():   # 日本王座・OPBF・新人王も同じ（作業4）
                _pn = bxper(b[f'fighter{k}'], e['date'])
                n = norm(_pn)
                if n in _bxsame:
                    h = sorted(_bxhit[n], key=lambda x: (not x.startswith('f'), x))
                    b[f'fighter{k}_id'] = SAMEID.get(n.lower()) or (h[0] if h else '')
                else:
                    nid = 'n' + hashlib.md5(('ボクシング|' + n).encode()).hexdigest()[:9]
                    b[f'fighter{k}_id'] = nid
                    fighters.setdefault(nid, _pn)
                    BXONLY.add(nid)
    # 選手番号のない名前にも選手ページを作る（同じ名前の試合を名前だけでまとめる。番号は n＋名前から作る）
    for e in ev:
        for b in bouts[e['event_id']]:
            for k in ('1', '2'):
                if not b.get(f'fighter{k}_id') and norm(b[f'fighter{k}']):
                    if e.get('promotion') not in KARATE:
                        b[f'fighter{k}'] = alias(b[f'fighter{k}'])   # 書き方をそろえずに入った試合（柔術のトーナメント表など）もここでそろえる
                    # data/same_person.tsv の名前は、あとから入った試合（シュートボクシング公式の取り込みなど）もその選手ページにつなぐ
                    nid = SAMEID.get(norm(b[f'fighter{k}']).lower()) or 'n' + hashlib.md5(norm(b[f'fighter{k}']).encode()).hexdigest()[:9]
                    b[f'fighter{k}_id'] = nid
                    fighters.setdefault(nid, re.sub(r'[\s　]+', '', b[f'fighter{k}']) if re.search(r'[ぁ-んァ-ヶ一-龥]', b[f'fighter{k}']) else b[f'fighter{k}'].strip())
    # 同じ大会の同じ試合が2回入っているもの（同じ試合番号・同じ2人・同じ勝者）は1つにする。
    # 2つの資料から同じ大会を取り込んだときに起きる。情報の多い方を残す。柔術は同じ2人が階級別と無差別で2回戦うことがあるので対象外。
    # 選手番号の付け間違いの取り消し（data/id_fixes.tsv：その大会で、その名前の選手に付いている番号を外す。別人の選手ページにまとめられないようにする）
    for f in read_tsv(os.path.join(DATA, 'id_fixes.tsv')):
        for b in bouts.get(f['event_id'], []):
            for k in ('1', '2'):
                if b.get(f'fighter{k}_id') == f['wrong_id'] and re.sub(r'[\s　]', '', b.get(f'fighter{k}') or '') == re.sub(r'[\s　]', '', f['name']):
                    # 同じ名前の選手がいればその選手に、いなければ名前だけの選手ページにつなぐ
                    same = [fid for fid, fn in fighters.items() if fid.startswith('f') and fid != f['wrong_id'] and norm(fn) == norm(b[f'fighter{k}'])]
                    nid = (SAMEID.get(norm(b[f'fighter{k}']).lower()) if SAMEID.get(norm(b[f'fighter{k}']).lower()) != f['wrong_id'] else None) or (same[0] if len(same) == 1 else 'n' + hashlib.md5(norm(b[f'fighter{k}']).encode()).hexdigest()[:9])   # data/same_person.tsv の名前ならその選手に
                    b[f'fighter{k}_id'] = nid
                    fighters.setdefault(nid, re.sub(r'[\s　]+', '', b[f'fighter{k}']))
    # 試合ごとに選手ページを付け直す（data/bout_ids.tsv：event_id, match_no, name, fighter_id, name_to, source）。
    # 同じ人だと海外の記録サイト・Wikipedia・公式で確かめた試合を、その選手ページにつなぐ。name_to があれば名前もその表記に直す
    nbid = 0
    # 海外の記録サイトにしか無い大会（sd…）の試合番号は、あちらの読み直しで変わることがある。その番号の試合にその名前が無く、
    # 同じ大会でその名前の試合が1つだけなら、その試合の番号に読み替える（作業4 の頼み。作業8 2026-12-27）
    _BIDROWS = []
    nbidsd = 0
    nbidbx, _bxbidmiss, _BXNI = 0, [], collections.defaultdict(list)
    nbidmg = 0
    # 番号がずれた同じ選手の行が同じ大会に何行かあり、その名前の試合の数と行の数が同じで、どの行も同じ選手ページを指すときは、
    # 番号の順に読み替える（JBJJF の表の大会で1人が2〜5試合ある 堀口由莉菜・野村優眞・森井翼 など。作業5 2027-01-01）
    _BIDALL = read_tsv(os.path.join(DATA, 'bout_ids.tsv'))
    _bmis = collections.defaultdict(list)
    for r in _BIDALL:
        if r['event_id'] in bouts and r.get('name') and not any(str(b.get('match_no') or '0') == str(r['match_no'] or '0') and norm(r['name']) in (norm(b.get('fighter1')), norm(b.get('fighter2'))) for b in bouts[r['event_id']]):
            _bmis[(r['event_id'], norm(r['name']))].append(r)
    _ino = lambda x: int(x) if str(x or '').isdigit() else 10 ** 9
    nbidmany = 0
    for (_ek, _nk), _rs in _bmis.items():
        _cb = sorted([b for b in bouts[_ek] if _nk in (norm(b.get('fighter1')), norm(b.get('fighter2')))], key=lambda b: _ino(b.get('match_no')))
        if len(_rs) >= 2 and len(_rs) == len(_cb) and len({r.get('fighter_id') for r in _rs}) == 1:
            for r, b in zip(sorted(_rs, key=lambda r: _ino(r.get('match_no'))), _cb):
                r['match_no'] = str(b.get('match_no') or '0')
                nbidmany += 1
    print(f'bout_ids.tsv の同じ選手の番号のずれた何行かを、その名前の試合に番号の順に当て直した行: {nbidmany}')
    for r in _BIDALL:
        # sd… 以外の大会も同じ（取り込みの番号のずれ。その大会でその名前の試合が1つだけなら同じ人。bout_ids_unmatched.tsv の「その番号の試合にその名前が無い」。作業5 2027-01-01）
        if r['event_id'] in bouts and r.get('name'):
            _bl = bouts.get(r['event_id'], [])
            if not any(str(b.get('match_no') or '0') == str(r['match_no'] or '0') and norm(r['name']) in (norm(b.get('fighter1')), norm(b.get('fighter2'))) for b in _bl):
                _c = [b for b in _bl if norm(r['name']) in (norm(b.get('fighter1')), norm(b.get('fighter2')))]
                if len(_c) == 1:
                    r = dict(r, match_no=str(_c[0].get('match_no') or '0'))
                    nbidsd += 1
        # まとめて無くなった大会（同じ日・同じ団体の大会のまとめ〔EVMERGED〕・event_fixes の merge〔MERGED_TO〕。週刊ファイトの mh… など）の行は、
        # まとめ先の大会でその名前の試合が1つだけなら、その試合に読み替える（bout_ids_unmatched.tsv で「大会が無い」約880行の大半。作業5 2027-01-01）
        if r['event_id'] not in bouts and r.get('name'):
            _t, _seen = r['event_id'], set()
            while _t not in bouts and _t not in _seen and _t in EVMERGED:
                _seen.add(_t)
                _t = EVMERGED[_t]
            if _t in bouts:
                _c = [b for b in bouts[_t] if norm(r['name']) in (norm(b.get('fighter1')), norm(b.get('fighter2')))]
                if len(_c) > 1:   # 同じ名前の試合が2つ以上：まとめる前の番号（_from・_oeid/_ono）が同じ試合
                    _c = [b for b in _c if (r['event_id'], str(r['match_no'] or '')) in (b.get('_from') or []) or (b.get('_oeid'), b.get('_ono')) == (r['event_id'], str(r['match_no'] or '')) or (b.get('_mhsrc') and r['event_id'].endswith(str(b['_mhsrc'])) and str(b.get('_mhno') or '') == str(r['match_no'] or ''))]
                if len(_c) == 1:
                    r = dict(r, event_id=_t, match_no=str(_c[0].get('match_no') or '0'))
                    nbidmg += 1
        # ボクシングの大会（bx・bj・bo・bs＋日付）は、新人王戦の別の夜を分けるなどで大会の番号（日付・-2）と試合番号が変わることがある。
        # その番号の試合にその名前が無ければ、日付の前後3日のボクシングの大会でその名前の試合が1つだけのとき、その試合に読み替える
        # （作業4 の頼み 2026-12-31：bs2010-03-30→bs2010-03-31 など5行が黙って効かなくなっていた。作業5 42回目）
        _bm = re.match(r'b[xjos](\d{4}-\d\d-\d\d)', r['event_id'])
        if _bm and r.get('name') and not any(str(b.get('match_no') or '0') == str(r['match_no'] or '0') and norm(r['name']) in (norm(b.get('fighter1')), norm(b.get('fighter2'))) for b in bouts.get(r['event_id'], [])):
            if not _BXNI:
                for _ek, _bl2 in bouts.items():
                    if re.match(r'b[xjos]\d{4}-\d\d-\d\d', _ek):
                        for _b2 in _bl2:
                            for _kk in ('1', '2'):
                                _BXNI[norm(_b2.get('fighter' + _kk))].append((_ek, _b2))
            _d0 = datetime.date.fromisoformat(_bm.group(1))
            _c = [(_ek, _b2) for _ek, _b2 in _BXNI.get(norm(r['name']), []) if abs((datetime.date.fromisoformat(_ek[2:12]) - _d0).days) <= 3]
            if len(_c) == 1:
                r = dict(r, event_id=_c[0][0], match_no=str(_c[0][1].get('match_no') or '0'))
                nbidbx += 1
            else:
                _bxbidmiss.append(r)
        _BIDROWS.append(r)
    print(f'bout_ids.tsv の試合番号が変わっていたので、同じ大会の同じ名前の試合（1つだけ）に当て直した行: {nbidsd}')
    print(f'bout_ids.tsv のまとめて無くなった大会の行を、まとめ先の大会の同じ名前の試合に当て直した行: {nbidmg}')
    print(f'bout_ids.tsv のボクシングの大会で、大会の番号・試合番号が変わっていたので前後3日の同じ名前の試合に当て直した行: {nbidbx}・当たらない行: {len(_bxbidmiss)}', ' / '.join(f"{x['event_id']} {x['name']}" for x in _bxbidmiss[:20]))
    _bidmiss = []   # どの試合にも当たらなかった行（決め事(be)。data/team/work/bout_ids_unmatched.tsv に書き出す。作業5 2027-01-01）
    for r in _BIDROWS:
        _hit = False
        for b in bouts.get(r['event_id'], []):
            if str(b.get('match_no') or '0') != str(r['match_no'] or '0'):
                continue
            for k in ('1', '2'):
                # 試合の名前がもう name_to の書き方に直っている行（data/fixes.tsv で名前を直した試合）も当てる（作業5 2027-01-01）
                if norm(b.get(f'fighter{k}')) in {norm(r['name']), norm(r.get('name_to') or r['name'])}:
                    _hit = True
                    _n = norm(r.get('name_to') or r['name'])
                    # 名前だけから作った番号（n…）を書いた行は、その名前があとで same_person.tsv でまとめられていれば、まとめた先のページにつなぐ（作業B 11回目）
                    b[f'fighter{k}_id'] = SAMEID.get(_n.lower(), r['fighter_id']) if r['fighter_id'] == 'n' + hashlib.md5(_n.encode()).hexdigest()[:9] else r['fighter_id']
                    if r.get('name_to'):
                        b.setdefault(f'_orig{k}', b[f'fighter{k}'])   # 直す前の名前（data/gyms.tsv の行は直す前の名前で書かれていることがあるので、所属を探すときに使う。87回目）
                        b[f'fighter{k}'] = r['name_to']
                    # 付け先がまだ無い番号（入賞だけの名前のページ n… など）のときは仮の名前。ローマ字は空白を残す（「IdaTakeshi」「RowlandLee」になっていた。
                    # 入賞の段でそのページの入賞の名前があればそちらにする〔BIDNEW・bidname〕。作業4 の受け箱 786・814。作業5 2027-01-02 57回目）
                    if r['fighter_id'] not in fighters:
                        BIDNEW.add(r['fighter_id'])
                    _bnm = r.get('name_to') or b[f'fighter{k}']
                    fighters.setdefault(r['fighter_id'], re.sub(r'[\s　]+', '', _bnm) if re.search(r'[ぁ-んァ-ヶ一-龥]', _bnm) else re.sub(r'\s+', ' ', _bnm).strip())
                    nbid += 1
        if not _hit:
            _bl = bouts.get(r['event_id'])
            if _bl is None:
                # 消した理由が分かれば書く（アマの団体・exclude.tsv など。直す要らない行の見分けに。作業5 2027-01-01 51回目）
                _why = '大会が無い' + (f'（{EVDROPPED[r["event_id"]]}）' if r["event_id"] in EVDROPPED else '')
            else:
                _same = [str(b.get('match_no') or '0') for b in _bl if norm(r['name']) in (norm(b.get('fighter1')), norm(b.get('fighter2')))]
                _why = ('その番号の試合にその名前が無い（同じ大会のその名前の試合の番号：' + '・'.join(_same) + '）') if _same else \
                    ('その名前の試合が大会に無い（名前が直された・試合が外された見込み）' if any(str(b.get('match_no') or '0') == str(r['match_no'] or '0') for b in _bl) else 'その番号の試合が無い・その名前の試合も無い')
            if _bl:   # 付け先のページにもうつながっている試合があれば、直さなくてよい行と分かるように書く（作業5 2027-01-01 51回目）
                _have = [str(b.get('match_no') or '0') for b in _bl if r['fighter_id'] in (b.get('fighter1_id'), b.get('fighter2_id'))]
                if str(r['match_no'] or '0') in _have:
                    _why = '害なし（その番号の試合はもう付け先のページ。名前の書き方が変わっただけ）'
                elif _have:
                    _why += '／同じ大会の試合 ' + '・'.join(_have) + ' はもう付け先のページ'
            _bidmiss.append(dict(r, why=_why))
    print(f'試合ごとに付け直した選手ページ: {nbid}・当たらなかった行: {len(_bidmiss)}（data/team/work/bout_ids_unmatched.tsv）')
    try:   # 決め事(be)：ビルドのたびに上書き（作業4 が毎回見て直す。作業5 2027-01-01）
        with open(os.path.join(DATA, 'team', 'work', 'bout_ids_unmatched.tsv'), 'w', encoding='utf-8', newline='') as _f:
            _f.write('event_id\tmatch_no\tname\tfighter_id\tname_to\tsource\twhy\n')
            for _r in _bidmiss:
                _f.write('\t'.join(str(_r.get(c) or '').replace('\t', ' ').replace('\n', ' ') for c in ('event_id', 'match_no', 'name', 'fighter_id', 'name_to', 'source', 'why')) + '\n')
    except OSError:
        pass
    # 外国人選手のページを、海外の記録サイトの選手番号で自動でまとめる・分ける（sdperson.py。117回目）。bout_ids.tsv で手で決めた試合は動かさない
    _nm, _ns, _sdlog = sdperson.link(events, bouts, fighters, DATA, read_tsv, norm, {(r['event_id'], str(r['match_no'] or '0'), norm(x)) for r in _BIDROWS for x in (r['name'], r.get('name_to') or r['name'])})
    print(f'海外の記録サイトの選手番号でつないだ外国人選手: {_nm}組・分けた同じ名前の別の人: {_ns}人')
    for x in _sdlog[:40]:
        print('   ', *x)
    _bxna = []
    for fid0, nm0 in list(fighters.items()):
        if isinstance(nm0, str) and alias(nm0) != nm0:
            # ボクシングだけの選手ページ（上の「ボクシング|名前」の番号）は、aliases.tsv（ほかの競技の名前のそろえ）で名前を変えない。
            # 大橋秀行（ボクシングの世界王者）が キングダムの MMA の行「大橋秀行→大橋秀幸」で、伊藤俊介（日本ライト級王者）が 柔術の行「伊藤俊介→伊藤俊亮」で、
            # ボクシングの選手ページの名前が別の字になっていた（試合の名前は元のまま）。ボクシングの同じ人の書き方は data/boxing/person.tsv で書く（作業5 42回目）
            if fid0 in BXONLY:
                _bxna.append(f'{nm0}→{alias(nm0)}')
                continue
            fighters[fid0] = alias(nm0)   # 選手名簿の名前も data/aliases.tsv の書き方にそろえる
    print(f'ボクシングだけの選手ページで aliases.tsv の名前に変えなかった: {len(_bxna)}', ' / '.join(_bxna[:60]))
    bjj_set = set(site.get('bjj_promotions') or []) | set(site.get('grappling_promotions') or [])
    ndup = 0
    _dup_head = []   # 番号の違う2行をまとめたもの（作業5 62回目。ビルドの記録で確かめる）
    for e in ev:
        if e.get('promotion') in bjj_set:
            continue
        keep, seen = [], {}
        def core(m):   # 決まり手の大まかな種類（判定・KO・TKO・一本・引き分けなど）
            m = re.sub(r'[\s　（）()]', '', m or '')
            for kw in ('引き分け', 'ドロー', 'ノーコンテスト', '無効', '判定', 'ポイント', 'TKO', 'KO', '一本', 'サブミッション', 'タップ', '反則', '失格', '棄権'):
                if kw in m:
                    return {'ドロー': '引き分け', '無効': 'ノーコンテスト', 'タップ': '一本', 'サブミッション': '一本', 'ポイント': '判定'}.get(kw, kw)
            return m[:4]
        for b in bouts[e['event_id']]:
            ids = (b.get('fighter1_id'), b.get('fighter2_id'))
            wid = ids[0] if b.get('winner') == '1' else ids[1] if b.get('winner') == '2' else b.get('winner') or ''
            no = str(b.get('match_no') or '')
            no = '' if no in ('', '0') else no
            k = (frozenset(ids), wid)
            hit = None
            if all(ids):
                for o in seen.get(k, []):
                    ob = keep[o]
                    ono = str(ob.get('match_no') or '')
                    ono = '' if ono in ('', '0') else ono
                    # 試合番号が同じか、どちらかに番号がない。決まり手の種類も食い違わない（片方が空でもよい）
                    same_detail = b.get('method') and b.get('method') == ob.get('method') and (b.get('time') or '') == (ob.get('time') or '') and (b.get('round') or '') == (ob.get('round') or '') and (b.get('time') or b.get('round')) \
                        and (b.get('rule') or '') == (ob.get('rule') or '')   # ルールの違う試合（キッズのグラップリングと修斗の同じ2人など）はまとめない（67回目）
                    # 番号の違う2行でも、片方の決まり手がもう片方の頭と同じ（「判定3-0」と「判定3-0（30-28・30-28・30-28）」）で、R・時間・ルール・階級の頭が同じなら同じ試合
                    # （GBR の速報の MA日本 2011-06-18 の 6試合・eFight の J-NETWORK 2013-12-14 の 3試合が、採点のある行と無い行の2つずつ入っていた。作業5 2027-01-02 62回目）
                    _wh = lambda x: re.split(r'[・]', str(x.get('weight') or ''))[0]
                    same_head = b.get('method') and ob.get('method') and (str(b['method']).startswith(str(ob['method'])) or str(ob['method']).startswith(str(b['method']))) \
                        and b.get('round') and (b.get('round') or '') == (ob.get('round') or '') and (b.get('time') or '') == (ob.get('time') or '') \
                        and (b.get('rule') or '') == (ob.get('rule') or '') and _wh(b) == _wh(ob)
                    if same_detail or same_head or ((no == ono or not no or not ono) and (not b.get('method') or not ob.get('method') or core(b.get('method')) == core(ob.get('method')))):
                        hit = o
                        break
            if hit is not None:
                ob = keep[hit]
                if no and str(ob.get('match_no') or '') not in ('', '0', no) and b.get('method') != ob.get('method'):
                    _dup_head.append((e['event_id'], no, str(ob.get('match_no')), b.get('fighter1'), b.get('fighter2'), b.get('method'), ob.get('method')))
                # 試合番号のある方、次に情報の多い方を残す
                if (bool(no), sum(bool(v) for k_, v in b.items() if not k_.startswith('_'))) > (bool(str(ob.get('match_no') or '') not in ('', '0')), sum(bool(v) for k_, v in ob.items() if not k_.startswith('_'))):
                    keep[hit] = b
                ndup += 1
                continue
            seen.setdefault(k, []).append(len(keep))
            keep.append(b)
        bouts[e['event_id']] = keep
    print(f'重複していた試合を1つにまとめた: {ndup}（うち番号の違う2行で決まり手の書き方が違うもの {len(_dup_head)}）')
    for x in _dup_head[:40]:
        print('   ', *x)
    # 所属（data/gyms.tsv：event_id, match_no, name, gym, source）。試合ごとの所属なので、移籍の流れもたどれる
    GYM = {}
    # 所属の書き方をそろえる：点・空白・大文字小文字だけ違うもの（TRIBE TOKYO MMA と TRIBE TOKYO M.M.A など）は同じ所属とし、
    # data/gym_aliases.tsv（name, to）に書いた書き方、なければいちばん多く使われている書き方にする
    # 87回目：アポストロフィの違い（K'z＝K’z＝K`z）、會＝会、英字の間の「ー」（T-Pleasure＝TーPleasure）、「/」の有無（リバーサルジム新宿/Me,We）も同じ所属とする
    _GKT = str.maketrans({'會': '会', '’': '', '‘': '', '`': '', "'": '', '′': '', '´': '', '\u0301': '', '−': '-', '／': '/'})
    gkey = lambda x: re.sub(r'[\s.．・･\-‐‑‒–—―−/]', '', re.sub(r'(?<=[A-Za-z])ー(?=[A-Za-z])', '-', unicodedata.normalize('NFKC', x or '').translate(_GKT))).lower()
    gcnt = collections.Counter((r.get('gym') or '').strip() for r in read_tsv(os.path.join(DATA, 'gyms.tsv')) if (r.get('gym') or '').strip())
    GCANON = {}
    for g0, _c in gcnt.most_common():
        GCANON.setdefault(gkey(g0), g0)
    # 柔術の入賞者の所属も、大文字小文字・空白・点・アクセントだけの違い（Club Barbarian と CLUB BARBARIAN）は、いちばん多い書き方にそろえる（作業H 2026-12-15）
    for g0, _c in sorted(collections.Counter((p[3] or '').strip() for ps in PODIUM.values() for p in ps if len(p) > 3 and (p[3] or '').strip()).items(), key=lambda x: (-x[1], x[0])):
        GCANON.setdefault(gkey(g0), g0)
    # 自動の取り込み（柔術のトーナメント表・修斗などの公式・data/auto/gyms.tsv）と公式の表から読んだ所属（SBGYM：ボクシング・キックの公式の結果など）だけに出る書き方も、
    # 点・空白・全角・大文字小文字だけの違いはいちばん多い書き方にそろえる（data/gyms.tsv・入賞に出る書き方があればそちらのまま。作業7 の頼み。作業5 2026-12-31 46回目）
    _gx = collections.Counter()
    for _f in (('auto', 'jbjjf'), ('auto', 'ibjjf_bracket'), ('bjjmetrics',), ('bjjspace',), ('auto', 'asjjf_bracket'), ('auto', 'jbjjf_small'), ('bjj_reports',),
               ('auto', 'bullterrier_bracket'), ('auto', 'kok_bracket'), ('jbjjf_old_bracket',), ('auto', 'btbrasil_local'), ('auto', 'paraestra_news'), ('auto', 'asjjf_pdf'), ('auto',)):
        for r in read_tsv(os.path.join(DATA, *_f, 'gyms.tsv')):
            if (r.get('gym') or '').strip():
                _gx[r['gym'].strip()] += 1
    for _e0, _m0, _n0, _g0 in SBGYM:
        if (_g0 or '').strip() and not (re.match(r'b[xjos]\d', _e0 or '') and GYM_COUNTRY.fullmatch(_g0.strip())):
            _gx[_g0.strip()] += 1
    _ngx = 0
    for g0, _c in sorted(_gx.items(), key=lambda x: (-x[1], -len(x[0]), x[0])):   # 同じ数なら空白・点のある長い書き方（「3RD Place okinawa」）
        if gkey(g0) not in GCANON:
            _ngx += 1
        GCANON.setdefault(gkey(g0), g0)
    print(f'所属のそろえ先に、自動の取り込み・公式の表だけに出る書き方を足した: {_ngx:,}種')
    # data/gym_aliases.tsv の to（そろえ先）。87回目にアポストロフィ・會＝会などを同じとみなしたので、同じ所属に2つのそろえ先（DRAGON'S DEN と DRAGON’S DEN など）が
    # できたときは、ユーザーの指示の行、次に data/gyms.tsv で多い書き方を使う
    GAL = [(r['name'].strip(), r['to'].strip(), 'ユーザーの指示' in (r.get('note') or '')) for r in read_tsv(os.path.join(DATA, 'gym_aliases.tsv')) if r.get('name') and r.get('to')]
    GBEST = {}
    for _n, _t, _u in GAL:
        _k = gkey(_t)
        if _k not in GBEST or (_u, gcnt[_t]) > GBEST[_k][1]:
            GBEST[_k] = (_t, (_u, gcnt[_t]))
    for _n, _t, _u in GAL:
        GCANON[gkey(_n)] = GBEST[gkey(_t)][0]
        GCANON[gkey(_t)] = GBEST[gkey(_t)][0]
    # そろえ先の書き方が、別の行でさらに別の書き方にそろえてあるとき（A→B と B→C）は、最後の書き方にする。ぐるぐる回る組は今までどおり（作業H 2026-12-16 12回目）
    _GM = {gkey(_n): gkey(_t) for _n, _t, _u in GAL if gkey(_n) != gkey(_t)}
    for _k in list(GCANON):
        _j, _s = _k, {_k}
        while _j in _GM and _GM[_j] not in _s:
            _j = _GM[_j]
            _s.add(_j)
        if _j != _k and _j not in _GM and _j in GBEST and GBEST[_j][0] != '（所属なし）':
            GCANON[_k] = GBEST[_j][0]
    global GNAME
    # そろえ先が「（所属なし）」の書き方（戦績・体重・職業だけのもの）は所属を空にする。目に見えない字（ゼロ幅の空白など）は外す（作業B 10回目）
    GEMPTY = {gkey(_n) for _n, _t, _u in GAL if _t == '（所属なし）'}
    GEMPTY |= {gkey(x) for x in ('TEAM', 'ジム', 'GYM', 'チーム')}   # 名前の無い「TEAM」「ジム」だけの所属（取り込みで後ろが切れたもの。8試合。作業5 2026-12-31）
    _GZW = re.compile('[\u200b-\u200f\u2060\ufeff\ufe0e\ufe0f]')
    GNAME = lambda x: (lambda y: '' if gkey(y) in GEMPTY else GCANON.get(gkey(y), y))(gym_cut(_GZW.sub('', x)).strip()) if x else x
    GYM_ROWS[:] = []
    # 同じ大会・同じ試合番号の行で、名前が異体字（渡邊＝渡辺、齋藤＝斎藤、嶋＝島 など）だけ違うときにも当てるための索引（2026-12-11・85回目）
    GYMV = {}
    _GYMHAND = set()   # data/gyms.tsv（手の表）の行の鍵。後ろの自動の取り込みの行（「Free」など）で上書きしない（作業7 の頼み。作業5 2027-01-01 53回目）
    _NHAND = len(read_tsv(os.path.join(DATA, 'gyms.tsv')))
    def vkey(n):
        return unicodedata.normalize('NFKC', re.sub(r'[\s・･　]', '', n or '')).translate(ITAIJI).lower()
    for _ri, r in enumerate(read_tsv(os.path.join(DATA, 'gyms.tsv')) +read_tsv(os.path.join(DATA, 'auto', 'jbjjf', 'gyms.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'ibjjf_bracket', 'gyms.tsv')) + read_tsv(os.path.join(DATA, 'bjjmetrics', 'gyms.tsv')) + read_tsv(os.path.join(DATA, 'bjjspace', 'gyms.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'asjjf_bracket', 'gyms.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'jbjjf_small', 'gyms.tsv')) + read_tsv(os.path.join(DATA, 'bjj_reports', 'gyms.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'bullterrier_bracket', 'gyms.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'kok_bracket', 'gyms.tsv')) + read_tsv(os.path.join(DATA, 'jbjjf_old_bracket', 'gyms.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'btbrasil_local', 'gyms.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'paraestra_news', 'gyms.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'asjjf_pdf', 'gyms.tsv'))):   # 後ろは JBJJF・IBJJF・ASJJF の日本の大会のトーナメント表の自動の取り込み（fetchers/jbjjf_auto.py・ibjjf_bracket.py）
        g = GNAME((r.get('gym') or '').strip())
        if re.match(r'b[xjos]\d', r.get('event_id') or '') and GYM_COUNTRY.fullmatch((r.get('gym') or '').strip()):
            g = r['gym'].strip()   # ボクシングの世界戦・OPBF の海外の選手の国名は data/gyms.tsv の行でもそのまま（下の SBGYM と同じ。作業5 41回目）
        if not g or not r.get('event_id') or not r.get('name'):
            continue
        k = re.sub(r'\s', '', alias(r['name']))
        GYM_ROWS.append((r['event_id'], str(r.get('match_no') or '').strip(), r['name'], k, g))
        _gk = (r['event_id'], str(r.get('match_no') or '').strip(), k)
        if _gk not in _GYMHAND or _ri < _NHAND:
            GYM[_gk] = g
        if _ri < _NHAND:
            _GYMHAND.add(_gk)
        GYM.setdefault((r['event_id'], '', k), g)
        GYMV.setdefault((r['event_id'], str(r.get('match_no') or '').strip(), vkey(k)), []).append((k, g))
        if str(r.get('match_no') or '').strip():   # 試合番号の書いてある行も、番号なしで探せるようにする（87回目）
            GYMV.setdefault((r['event_id'], '', vkey(k)), []).append((k, g))
    # 自動の取り込み（fetchers/ の修斗・DEEP・パンクラス・GRACHAN・WARDOG）が公式の結果ページから読んだ所属（data/auto/gyms.tsv）。
    # data/gyms.tsv に同じ大会・同じ選手の行があればそちらを使う。自動の大会が手で入れた大会（同じ団体・同じ日）に置きかわったときは、その大会の同じ名前の選手に当てる
    sys.path.insert(0, os.path.join(ROOT, 'fetchers'))
    from common import clean_gym
    evids = {e0['event_id'] for e0 in ev}
    ev_by_pd = {}
    for e0 in ev:
        ev_by_pd.setdefault((e0.get('promotion'), e0.get('date')), e0['event_id'])
    auto_pd = {r['event_id']: (r.get('promotion'), r.get('date')) for r in read_tsv(os.path.join(DATA, 'auto', 'events.tsv'))}
    for r in read_tsv(os.path.join(DATA, 'auto', 'gyms.tsv')):
        g = GNAME(clean_gym(r.get('gym')))
        eid, mno = r.get('event_id') or '', str(r.get('match_no') or '').strip()
        if not g or not eid or not r.get('name'):
            continue
        if eid not in evids:
            eid, mno = ev_by_pd.get(auto_pd.get(eid), ''), ''
            if not eid:
                continue
        k = re.sub(r'\s', '', alias(r['name']))
        if (eid, '', k) in GYM:
            continue
        GYM.setdefault((eid, mno, k), g)
        GYM.setdefault((eid, '', k), g)
    for eid0, mno0, nm0, g0 in SBGYM:
        if g0 and nm0:
            k0 = re.sub(r'\s', '', alias(nm0))
            # ボクシングの世界戦・OPBF の海外の選手は国名を所属の欄に出す（ユーザーの指示 2026-12-19 15:10「世界タイトル、東洋太平洋の外人は国名」。
            # ほかの団体では国名だけの所属は空にしている〔gym_cut〕ので、ボクシングの大会〔bx・bj・bo・bs〕だけそのまま。作業6）
            gv = g0.strip() if re.match(r'b[xjos]\d', eid0 or '') and GYM_COUNTRY.fullmatch(g0.strip()) else GNAME(g0)
            # aliases.tsv で別の名前に変わる選手でも、試合の名前がそのまま（ボクシングの大会など）のときに当たるよう、元の名前でも引けるようにする
            # （大橋秀行〔ボクシング〕が aliases.tsv の 大橋秀行→大橋秀幸〔キングダムの MMA〕で 大橋秀幸 の鍵になり、世界戦 7試合の所属 ヨネクラ が空だった。作業5 42回目）
            for _kk in dict.fromkeys((k0, re.sub(r'\s', '', nm0))):
                GYM.setdefault((eid0, mno0, _kk), gv)
                GYM.setdefault((eid0, '', _kk), gv)
    # ローマ字だけで載っている入賞者（IBJJF の公式結果など）を、日本語の名前が分かっている選手（data/en_links.tsv：
    # 同じローマ字の名前と日本語の名前が並んで載っている出典から作った対応表）なら日本語の名前にする。
    # そうしないと、日本の選手の入賞が選手ページに付かない（管理者の指示 2026-12-16「選手の戦績にIBJJF ASIAの結果が反映されてない人が多い」）。
    # 同じローマ字に日本語の名前が2つ以上あるときは、所属が同じものだけを使い、それでも決まらなければ変えない
    _rk = lambda n: ' '.join(sorted(re.findall(r'[a-z]+', unicodedata.normalize('NFKC', n or '').lower())))
    _gk = lambda g: gkey(g) if g else '-'   # 日本語の所属名も比べる（空どうしは同じにしない。作業D 21回目）
    _r2j = collections.defaultdict(set)
    _r2jg = collections.defaultdict(set)
    for r in read_tsv(os.path.join(DATA, 'en_links.tsv')):
        j = re.sub(r'[\s　]', '', r.get('name_ja') or '')
        if j and re.search(r'[一-鿿ぁ-ゟ゠-ヿ]', j) and r.get('name_en'):
            _r2j[_rk(r['name_en'])].add(j)
            _r2jg[(_rk(r['name_en']), _gk(r.get('team')))].add(j)
    _nr2j = 0
    for k, ps in PODIUM.items():
        if (events.get(k) or {}).get('promotion') != 'ibjjf':   # IBJJF の公式結果（ローマ字だけの大会）に限る。ほかの大会はこれまでの名寄せのまま
            continue
        for p in ps:
            nm = p[2] or ''
            if not nm or not re.fullmatch(r"[A-Za-z .'\-]+", nm.strip()) or len(re.findall(r'[A-Za-z]+', nm)) < 2:
                continue
            rk = _rk(nm)
            c = _r2j.get(rk) or set()
            t = _r2jg.get((rk, _gk(GNAME(p[3]) if p[3] else '')), set()) or _r2jg.get((rk, _gk(p[3])), set())
            if len(c) != 1:
                c = t
            elif not t and (len(rk.split()) < 3 or re.search(r'[一-龥]', next(iter(c))) or re.search(r'\b[A-Za-z]\.', nm)):
                c = set()   # 対応表の所属と違うときは、ローマ字が同じだけの別の人かもしれないので漢字にしない（海外のジムの Makoto Sato を佐藤誠、頭文字だけの Y. Ozaki を尾崎裕二郎にしていた。作業D 2026-12-16 21回目）
            if len(c) == 1:
                p[2] = alias(next(iter(c)))
                _nr2j += 1
    print('ローマ字の入賞者を日本語の名前にした:', _nr2j)
    # 柔術の大会は、公式の表彰台に書かれた所属をその大会の試合にも使う（同じ大会・同じ名前のときだけ）
    for k, ps in PODIUM.items():
        for p in ps:
            if p[2] and p[3] and p[3].strip() not in ('-', '－', '無所属', 'なし'):
                GYM.setdefault((k, '', re.sub(r'\s', '', p[2])), GNAME(p[3].strip()))
    def gym_of(eid, no, name):
        k = re.sub(r'\s', '', name or '')
        g = GYM.get((eid, str(no or '').strip(), k)) or GYM.get((eid, '', k)) or ''
        if not g:   # same_person.tsv で同じ人とした別の書き方の名前で書いた行（作業5 39回目）
            for k2 in sorted(sp_group(k) - {k}):
                g = GYM.get((eid, str(no or '').strip(), k2)) or GYM.get((eid, '', k2)) or ''
                if g:
                    k = k2; break
        if g:
            GYM_USED.add((eid, k))
        else:
            # 異体字（渡邊＝渡辺 など）だけ違う名前の行：同じ試合番号の行、なければ同じ大会の番号なしの行（どちらも所属が1つに決まるときだけ）。
            # 試合番号 0（番号の無い大会）も番号として探す（87回目。前は 0 を「番号なし」と見ていて当たらなかった）
            sno = '' if no is None else str(no).strip()
            hit = (GYMV.get((eid, sno, vkey(k))) or []) if sno else []
            if not hit or len({x[1] for x in hit}) != 1:
                hit = GYMV.get((eid, '', vkey(k))) or []
            if len({x[1] for x in hit}) == 1:
                g = hit[0][1]
                for k1, _g in hit:
                    GYM_USED.add((eid, k1))
        return g
    # 選手ページへのリンクを付けない選手（data/nolink.tsv：name, scope[bjj＝柔術・グラップリングの大会だけ／all], note）
    NOLINK = {}
    for r in read_tsv(os.path.join(DATA, 'nolink.tsv')):
        if r.get('name'):
            NOLINK[re.sub(r'\s', '', r['name'])] = (r.get('scope') or 'all').strip()
    def nolink(e, name):
        sc = NOLINK.get(re.sub(r'\s', '', name or ''))
        return sc == 'all' or (sc == 'bjj' and e.get('promotion') in bjj_set) or (e.get('promotion') or '-') in (sc or '').split('|')   # 団体のキー（「fmw|w_ing」）なら、その団体の大会だけ（123回目）
    # 上の訂正のあとに足された試合（海外の記録サイトだけにある試合など）に書かれた「name:選手A 選手B」の訂正は、ここでもう一度当てる（117回目）
    for f in list(FIXMISS):
        ps = [norm(alias(p)) for p in str(f['match_no'])[5:].split(' ') if p] if str(f['match_no']).startswith('name:') else []
        hit = [b for b in bouts.get(f['event_id'], []) if len(ps) == 2 and sorted(ps) == sorted((norm(alias(b.get('fighter1') or '')), norm(alias(b.get('fighter2') or ''))))]
        if not hit and ps:   # 空白のあるローマ字の名前（作業G 2026-12-15）
            hit = [b for b in bouts.get(f['event_id'], []) if re.sub(r'[\s　]', '', str(f['match_no'])[5:]) in
                   (re.sub(r'[\s　]', '', (b.get('fighter1') or '') + (b.get('fighter2') or '')), re.sub(r'[\s　]', '', alias(b.get('fighter1') or '') + alias(b.get('fighter2') or '')))]
        if not hit and ps:   # 「ヴィ」と「ビ」の書き方違い（巌流島 2022 e01604 の「メルヴィン・マヌーフ」と、あとから足された試合の「メルビン・マヌーフ」。作業6 から・作業5 2026-12-26）
            _vn = lambda x: re.sub('ヴ', 'ブ', re.sub('ヴ([ァィェォ])', lambda m: 'バビベボ'['ァィェォ'.index(m[1])], x))
            hit = [b for b in bouts.get(f['event_id'], []) if len(ps) == 2 and sorted(map(_vn, ps)) == sorted((_vn(norm(alias(b.get('fighter1') or ''))), _vn(norm(alias(b.get('fighter2') or '')))))]
        if not ps and str(f['match_no']).isdigit():
            # 試合番号で書いた訂正で、その番号の試合が後から足された試合（CJI の 25試合目から〔ほかの出典の分〕など）のときは、サイトに出る番号で当てる。
            # 書いた人はサイト（bouts.json）の番号を見て書くので、その番号の試合がちょうど1つのときだけ（作業5 2026-12-25。作業8 の CJI 1・2 の 20行など）
            hit = [b for b in bouts.get(f['event_id'], []) if str(b.get('match_no')) == str(f['match_no'])]
        if len(hit) == 1 and f['field'] in ('weight', 'title', 'note', 'public_note', 'rule', 'round', 'time', 'method', 'winner'):
            hit[0][f['field']] = f['value']
            FIXMISS.remove(f)
    drawm(bouts)
    # 同じ名前の別の人（data/split_person.tsv：name, gym, note）。その名前でその所属の試合・入賞は、別の人として名前だけのページにまとめる
    SPLIT = collections.defaultdict(list)
    SPLITID = set()   # 分けた人の選手ページ。所属の合わない入賞を、同じ名前だからとこのページにつながないため（作業H 2026-12-15）
    for r in read_tsv(os.path.join(DATA, 'split_person.tsv')):
        if r.get('name') and r.get('gym'):
            # 「WSR荒川|フェアテックス」のように | で区切った所属は、同じ1人の所属の書き方違い・移籍先としてまとめる（作業B 12回目）
            # 「所属@区分の正規表現」：同じジムの親子など、所属では分けられない人を区分（キッズ・マスターなど）で分ける（作業H 2026-12-15 4回目）
            _g, _, _d = r['gym'].replace('FREEDOM@OZ', 'FREEDOM＠OZ').partition('@')   # 「FREEDOM@OZ」はジムの名前（122回目）
            SPLIT[norm(unicodedata.normalize('NFKC', r['name'])).lower()].append((norm(r['name']), [x for x in map(gkey, _g.split('|')) if x], _d))
    for _v in SPLIT.values():
        _v.sort(key=lambda x: not x[2])   # 区分まで書いた行を先に見る
    KSAME = {norm(r['name']).lower(): r['fighter_id'] for r in read_tsv(os.path.join(DATA, 'kyokushin', 'same_person.tsv')) if r.get('fighter_id')}
    def karate_id(name):
        k = norm(name or '').lower()
        if not k:
            return ''
        if KSAME.get(k) in fighters or (KSAME.get(k) or '')[:1] == 'n':
            fighters.setdefault(KSAME[k], name)
            return KSAME[k]
        fid = 'n' + hashlib.md5(('極真|' + k).encode()).hexdigest()[:9]
        SPLITID.add(fid)
        fighters.setdefault(fid, name)
        return fid
    def split_id(name, gym, div=''):
        gs = SPLIT.get(norm(unicodedata.normalize('NFKC', name or '')).lower())
        if not gs or not gym:
            return ''
        g, g0 = gkey(GNAME(gym)), gkey(gym)   # 所属の書き方をそろえる前の名前でも見る（作業H 2026-12-15）
        hit = next(((nm, xs[0] + ('@' + d if d else '')) for nm, xs, d in gs if any(x in g or x in g0 for x in xs) and (not d or re.search(d, div or ''))), None)
        if not hit:
            return ''
        fid = 'n' + hashlib.md5('|'.join(hit).encode()).hexdigest()[:9]   # 番号は表に書いた名前で作る（「HAYATO」と「hayato」を同じページにする。作業B 12回目）
        SPLITID.add(fid)
        fighters[fid] = re.sub(r'[\s　]+', '', name) if re.search(r'[ぁ-んァ-ヶ一-龥]', name) else re.sub(r'\s+', ' ', name).strip()   # ローマ字の名前は姓と名の間を空ける（「HigaDavi」のように出ていた184人。作業H 2026-12-15 6回目）
        return fid
    ngym, ngx = 0, [0]
    # source に「split_person」と書いた bout_ids.tsv の行（split_person.tsv の分け方を見たうえで手で決めた試合）だけ。ほかの行は今までどおり split_person.tsv を先にする（作業4 2026-12-24）
    BIDPIN = {(r['event_id'], str(r['match_no'] or '0'), norm(x)) for r in _BIDROWS if r.get('fighter_id') and 'split_person' in (r.get('source') or '') for x in (r['name'], r.get('name_to') or r['name'])}
    nbidpin = [0]
    nnogi = [0]
    OE2E = collections.defaultdict(set)
    NOGI_RX = re.compile(r'ノーギ|no[-‐ ]?gi', re.I)
    NOGI_BOTH_RX = re.compile(r'(\bgi|bjj|jiu[- ]?jitsu|柔術|道着)[^&＆・/+]{0,8}?\s*(&|＆|・|/|\+|\band\b)\s*(no[-‐ ]?gi|ノーギ)|(no[-‐ ]?gi|ノーギ)\s*(&|＆|・|/|\+|\band\b)\s*(gi\b|道着|柔術|bjj)', re.I)
    bout_out = {}
    used = set()
    AMA_PROMOS = set(site.get('amateur_promotions') or [])
    AMA_BOUT = re.compile(r'アマチュア|アマキック|サマックレン|(?:ジュニア|キッズ|Jr\.?\s*)セミプロ|クラス[BC](?![a-zA-Z])|NEXT[☆・]?LEVEL|TOP☆RUN|KAMINARIMON|キッズ|中学生|ジュニアハイスクール|(ジュニア|Jr\.?)\s*[-‐－]?\s*\d+(\.\d+)?\s*([kK]g|㎏|ｋｇ)')   # TOP☆RUN は DEEP☆KICK の「アマチュア選手のみの大会」（公式 https://www.deep-kick.com/2023/02/05/article-1001294086/）
    # タッグマッチ（名前が「A＆B」）の試合は、組んだ選手それぞれの戦績にも入れる（管理者の指示 2026-12-11）
    NAMEID = collections.defaultdict(set)
    for fid0, nm0 in fighters.items():
        nm0 = nm0 if isinstance(nm0, str) else ''
        if nm0 and '＆' not in nm0 and '&' not in nm0:
            NAMEID[norm(nm0).lower()].add(fid0)
    # 「＆」の入った1人のリングネーム（ユータ＆ロック・タッキー＆ケンタ ほか）はタッグとして分けない（data/amp_single_names.tsv。作業4 の受け箱・作業5 59回目）
    AMP_SINGLE = {norm(r['name']) for r in read_tsv(os.path.join(DATA, 'amp_single_names.tsv')) if r.get('name')}
    def team_ids(name):
        if not name or not re.search(r'[＆&]', name) or not re.search(r'[ぁ-んァ-ヶ一-龥]', name) or norm(name) in AMP_SINGLE:
            return []
        out = []
        for part in re.split(r'[＆&]', name):
            pa = alias(part.strip())
            if not norm(pa):
                continue
            k0 = norm(pa).lower()
            cand = NAMEID.get(k0, set())
            fs = [c for c in cand if c.startswith('f')]
            fid0 = SAMEID.get(k0) or (fs[0] if len(fs) == 1 else (next(iter(cand)) if len(cand) == 1 else ''))
            if not fid0 and not cand:
                fid0 = 'n' + hashlib.md5(norm(pa).encode()).hexdigest()[:9]
                fighters.setdefault(fid0, re.sub(r'[\s　]+', '', pa))
            if fid0:
                out.append(fid0)
        return out
    SAMEGYM = {(r['event_id'], r['match_no']): (r['gym1'], r['gym2']) for r in read_tsv(os.path.join(DATA, 'samename_gyms.tsv'))}
    nteam = 0
    # 中止になって行われなかった試合（勝者が空で、決まり手の欄が「試合中止」「計量オーバーにより試合中止」など）はサイトに出さない
    # （リーダー 27回目の決まり「中止になって行われなかった試合はサイトに残さない」。パンクラス公式の取り込みなど 約45試合。作業5 2026-12-26）。
    # 「無効（ドクターストップによる試合中止）」のように勝敗（nc）のあるものは残す
    _ncan = 0
    for _k in list(bouts):
        _n0 = len(bouts[_k])
        bouts[_k] = [b for b in bouts[_k] if (b.get('winner') or '').strip() or not re.search(r'試合中止|^中止|により中止', b.get('method') or '')]
        _ncan += _n0 - len(bouts[_k])
    print(f'中止になった試合を出さなかった: {_ncan}')
    # プロボクシングの日本王座・OPBF・世界戦・新人王の判定・引き分け（負傷・技術・途中の判定を除く。最後のラウンドを戦い切った試合）で、R があり時間が空のものに
    # 新人王（全部男子の階級。題に「日本」の無い 1948・1954年の「関西〇〇級新人王」も。作業5 43回目）も同じ。1ラウンドの長さ（男子 3:00・女子 2:00）を入れる（出典：プロボクシングのルール「男子の場合は1ラウンドを3分」「女子の場合は1ラウンド2分」
    # https://spaia.jp/column/boxing/1937 。キックの団体のルールで判定の時間を入れたのと同じ形。作業5 2026-12-26）
    _bxw = {norm(b.get(f'fighter{k}') or '') for _L in bouts.values() for b in _L if b.get('rule') == 'ボクシング'
            and '女子' in (b.get('title') or '') + (b.get('weight') or '') for k in (1, 2)}
    _nbxt = 0
    for _k, _L in bouts.items():
        for b in _L:
            _rtd = re.search(r'(\d{1,2})R終了', b.get('method') or '')   # 「TKO（9R終了）」（ラウンドの間の棄権・ストップ）も、そのラウンドの終わりの時間
            if (b.get('rule') != 'ボクシング' or (b.get('time') or '').strip() or not re.fullmatch(r'\d{1,2}', (b.get('round') or '').strip())
                    or (not (_rtd and _rtd.group(1) == b['round'].strip()) and (not re.match(r'(?:判定|引き分け)', b.get('method') or '') or re.search(r'負傷|技術|途中|反則|失格|棄権|ストップ|無効', b.get('method') or '')))
                    or not re.search(r'日本|OPBF|東洋|世界|新人王', b.get('title') or '')):
                continue
            _wm = '女子' in (b.get('title') or '') + (b.get('weight') or '')
            if not _wm and (norm(b.get('fighter1') or '') in _bxw or norm(b.get('fighter2') or '') in _bxw):
                continue   # 女子の試合のある選手なのに題に「女子」が無いものは入れない
            b['time'] = '2:00' if _wm else '3:00'
            _nbxt += 1
    print(f'ボクシングの判定の時間（1ラウンドの長さ）を入れた: {_nbxt}')
    # どの取り込みから来た試合でも、判定で時間が空のものは見出しのルール（階級の欄・題の「3分3R」「4分2R」「3分3回戦(延長1ラウンド)」）から
    # R・時間を足す（R が書かれていて見出しと合わないものは足さない。前は取り込みごとに dec_full_time を呼んでいて、data/core などの試合に効いていなかった。作業5 2026-12-26）
    _ndf = 0
    for _L in bouts.values():
        for b in _L:
            if (b.get('time') or '').strip() or b.get('winner') not in ('1', '2', 'draw', 'd') or b.get('rule') == 'ボクシング':
                continue
            _r, _t = dec_full_time(((b.get('weight') or '') + ' ' + (b.get('title') or '')).strip(), b.get('method'), b.get('winner') if b.get('winner') in ('1', '2') else '')
            if _r and str(b.get('round') or _r).strip() == _r:
                b['round'], b['time'] = _r, _t
                _ndf += 1
    print(f'判定の R・時間を見出しのルールから足した（最後のまとめ）: {_ndf}')
    # IBJJF・JBJJF の大会の柔術の判定の R・時間（上の「ルールブックの区分の試合時間」と同じ決まり）を、まとめたあとの大会にももう一度当てる。
    # 2日目の大会（e08380 など）からまとめられた試合や、あとの段で決まり手が入った試合（BJJ Metrics・記事の決まり手）に入っていなかった（作業8 2026-12-30）
    _evp = {e['event_id']: e for e in ev}
    _nrb = _nrr = 0
    for _k, _L in bouts.items():
        _e = _evp.get(_k) or {}
        if _e.get('promotion') not in ('ibjjf', 'jbjjf') or re.search(r'Pro League|Grand Prix|Super ?fight|Superliga|ADCC|BJJ PRO', _e.get('name') or '', re.I):
            continue
        for b in _L:
            if (not (b.get('round') or '').strip() and (b.get('rule') or '').startswith('柔術') and b.get('winner') in ('1', '2')
                    and not re.search(r'不戦|欠場|棄権|失格|反則|ノーコンテスト|無効|没収|DQ|W\.?O', b.get('method') or '', re.I)):
                b['round'] = '1'   # 延長の無いルール（上の「R を 1 にした」と同じ決まり）
                _nrr += 1
            if (_e.get('date') or '')[:4] < '2015':
                continue
            if (b.get('time') or '').strip() or (b.get('round') or '1').strip() != '1' or not (b.get('rule') or '').startswith('柔術') or b.get('winner') not in ('1', '2'):
                continue
            if not re.match(r'(ポイント|アドバンテージ|レフェリー判定|判定)', b.get('method') or '') or re.search(r'不戦|欠場|棄権|失格|反則|延長|サドンデス', b.get('method') or ''):
                continue
            if _e.get('promotion') == 'ibjjf' and (re.search(r'決勝', b.get('mat') or '') and not re.search(r'準', b.get('mat') or '') or not (b.get('mat') or '').strip()):
                continue
            _wj = b.get('weight') or ''
            if '/' in _wj and re.search(r'[A-Za-z]', _wj):
                _wj = div_ja(_wj)
            m = re.match(r'(?:ノーギ)?(?:女子)?(アダルト|ジュブナイル|マスター([1-7]))(?:女子)?(白|青|紫|茶|黒)帯', re.sub(r'\s+', '', _wj))
            if not m:
                continue
            if m[1] == 'アダルト':
                mins = {'白': 5, '青': 6, '紫': 7, '茶': 8, '黒': 10}[m[3]]
            elif m[1] == 'ジュブナイル' or m[2] != '1':
                mins = 5
            else:
                mins = 5 if m[3] in '白青' else 6
            b['round'], b['time'] = '1', f'{mins}:00'
            _nrb += 1
    print(f'IBJJF・JBJJF の柔術の判定の R・時間（まとめたあとの試合）: {_nrb}、R だけ: {_nrr}')
    for e in ev:
        rows = []
        for b in bouts[e['event_id']]:
            for k in (1, 2):
                if nolink(e, b.get(f'fighter{k}')):
                    b[f'fighter{k}_id'] = ''
            g1, g2 = gym_of(e['event_id'], b.get('match_no'), b['fighter1']), gym_of(e['event_id'], b.get('match_no'), b['fighter2'])
            if b.get('_oeid') and b['_oeid'] != e['event_id']:   # まとめられた大会の試合は、まとめる前の番号でも探す
                # まとめる前の番号の行も「当たった」と記録する（まとめ先の番号・表彰台で先に所属が決まっても、gyms_unmatched.tsv に出さないため。2026-12-11）
                o1, o2 = gym_of(b['_oeid'], b.get('_ono'), b['fighter1']), gym_of(b['_oeid'], b.get('_ono'), b['fighter2'])
                g1, g2 = g1 or o1, g2 or o2
            # まとめる前の番号の行（その試合そのものの所属）があれば、それを先にする。前は名前だけで当てた別の日の同じ名前の人の所属が付いていた
            # （全日本マスター2023の中村洋介は3人いて、全部 DRAGON'S DEN になっていた。作業H 2026-12-16 10回目）
            if b.get('_oeid') and str(b.get('_ono') or '').strip():
                _x = [GYM.get((b['_oeid'], str(b['_ono']).strip(), re.sub(r'\s', '', b[f'fighter{k}'] or ''))) for k in (1, 2)]
                ngx[0] += bool(_x[0] and g1 and gkey(_x[0]) != gkey(g1)) + bool(_x[1] and g2 and gkey(_x[1]) != gkey(g2))
                g1, g2 = _x[0] or g1, _x[1] or g2
            # 同じ名前の2人の試合は、名前で引く gyms.tsv では所属が両方同じになるので、data/samename_gyms.tsv の所属を使う（作業1 2回目）
            if (e['event_id'], str(b.get('match_no') or '')) in SAMEGYM:
                g1, g2 = SAMEGYM[(e['event_id'], str(b.get('match_no') or ''))]
            # data/bout_ids.tsv で名前を直した選手は、直す前の名前の data/gyms.tsv の行も探す（87回目）
            if b.get('_orig1'):
                g1 = g1 or gym_of(e['event_id'], b.get('match_no'), b['_orig1']) or (gym_of(b['_oeid'], b.get('_ono'), b['_orig1']) if b.get('_oeid') and b['_oeid'] != e['event_id'] else '')
            if b.get('_orig2'):
                g2 = g2 or gym_of(e['event_id'], b.get('match_no'), b['_orig2']) or (gym_of(b['_oeid'], b.get('_ono'), b['_orig2']) if b.get('_oeid') and b['_oeid'] != e['event_id'] else '')
            for k, g in (('1', g1), ('2', g2)):
                sid = split_id(b.get(f'fighter{k}'), g if g and g != 'フリー' else '記載なし' + (e.get('promotion') or ''), b.get('weight') or '') or split_id(b.get(f'fighter{k}'), g, b.get('weight') or '')   # 所属の書かれていない大会の同じリングネームの別の人は、表に「記載なし＋団体の番号」と書く（Queen's Fight。作業A 126回目）
                if e.get('promotion') in KARATE:
                    sid = karate_id(b.get(f'fighter{k}'))
                # data/bout_ids.tsv で試合ごとに手で決めた選手ページ（source に split_person と書いた行）は、split_person.tsv の所属での分け方より先にする（作業4 2026-12-24。
                # 吉田和行・長谷川蓮のように、分ける行の所属の書き方違いで同じ人が2ページになっていたのを bout_ids でつないでも、ここで戻っていた）
                if sid and (e['event_id'], str(b.get('match_no') or '0'), norm(b.get(f'fighter{k}'))) in BIDPIN and b.get(f'fighter{k}_id') != sid:
                    nbidpin[0] += 1
                    sid = ''
                if sid:
                    b[f'fighter{k}_id'] = sid
            ngym += bool(g1) + bool(g2)
            b['gym1'], b['gym2'] = g1, g2
            # アマチュアの団体（data/site.json の amateur_promotions）の立ち技の試合は、画面の「キック戦績」（template/app.js の kickRows はルールの文字に
            # キック・ムエタイ・ボクシングがあれば数える）に入らないように、公開用の bouts.json ではルールを「アマチュア（立ち技）」にする（107回目）。
            # 選手の静的ページ（下の k1）は前からアマチュアの団体を数えていない。data/ の元の表と build.py の中の突き合わせは「キック」のまま。
            _rule = b.get('rule') or ''
            # プロの大会の中のアマチュアの試合（階級・題の欄に「アマチュア」「NEXT☆LEVEL」「キッズ」「中学生」などと書かれたもの。DEEP☆KICK の
            # NEXT☆LEVEL 提供試合・NJKF のアマチュア王座決定戦・GRACHAN などの「キック(アマチュア)」）も同じにする。
            # 「ジュニア」「Jr」は、すぐ後に体重（kg）が続くもの（子どもの部。NJKF の Jr.40kg級・MAJr28kg級・DEEP☆KICK のジュニア-30kg 日本統一王座など）だけ見る
            # （ジュニアカーディナル級・WMAF世界Jr王座のような重さの階級の名前は見ない）。
            if _rule and _rule != 'ボクシング' and re.search('キック|ムエタイ|ボクシング', _rule) and (
                    e.get('promotion') in AMA_PROMOS or b.get('_sbama') or AMA_BOUT.search((b.get('weight') or '') + ' ' + (b.get('title') or ''))):
                _rule = 'アマチュア（立ち技）'
            # ノーギの区分の試合は、公開用の bouts.json ではルールを「グラップリング」にする（リーダーの決め事 2026-12-27 07:50 (i)。作業8）。
            # 区分名か大会名に「ノーギ」「No-Gi」「NOGI」とあるものだけ。道着とノーギの両方がある大会（「Gi & No-Gi」など）は区分名だけで見る。
            # build.py の中（静的ページを作る選手・突き合わせ）は「柔術」のまま。選手一覧（template/app.js の NOTBJJ）はどちらも数えないので変わらない
            # 決まった値に無いルールの書き方（「柔術（ノーギ）」「キッズMMA」）を決まった値に（作業5 2026-12-30。合わせて6試合）
            _rule = {'柔術（ノーギ）': 'グラップリング', 'キッズMMA': 'アマチュア（MMA）'}.get(_rule, _rule)
            if _rule == '柔術' and (NOGI_RX.search(b.get('weight') or '') or NOGI_RX.search(e.get('name') or '') and not NOGI_BOTH_RX.search(e.get('name') or '')):
                _rule = 'グラップリング'
                nnogi[0] += 1
            b['method'] = method_show(b.get('method') or '')
            rows.append([int(b['match_no']) if str(b.get('match_no') or '').isdigit() else 0,
                         b.get('fighter1_id') or '', b['fighter1'], b.get('fighter2_id') or '', b['fighter2'],
                         WIN.get(b.get('winner') or '', ''), b.get('method') or '', b.get('round') or '',
                         b.get('time') or '', b.get('weight') or '', 1 if (b.get('note') or '') == 'uncertain' else b.get('public_note') or 0, _rule, b.get('video') or '', b.get('title') or title_of(b.get('weight')), b.get('tnote') or '', b.get('mat') or '', g1, g2])
            t1, t2 = team_ids(b['fighter1']), team_ids(b['fighter2'])
            if t1 or t2:
                b['team1'], b['team2'] = t1, t2
                rows[-1] += [t1, t2]
                used.update(t1 + t2)
                nteam += 1
            used.update(x for x in (b.get('fighter1_id'), b.get('fighter2_id')) if x)
            if b.get('_core') and str(b.get('match_no') or '').isdigit():
                CORE_ROW[id(rows[-1])] = b.get('_oeid') or e['event_id']   # まとめる前の大会の番号
        bout_out[e['event_id']] = rows
        for b in bouts[e['event_id']]:
            if b.get('_oeid') and b['_oeid'] != e['event_id']:
                OE2E[b['_oeid']].add(e['event_id'])   # まとめる前の大会番号 → まとめ先（gyms_unmatched.tsv の見張りで使う）
    print(f'所属が入った選手（試合ごと）: {ngym}')
    print(f'bout_ids.tsv で手で決めたので、split_person.tsv の所属での分け方をしなかった試合: {nbidpin[0]}')
    print(f'ノーギの区分・大会の柔術の試合を、公開用のルールの欄で「グラップリング」にした: {nnogi[0]:,}')
    # 同じ名前・同じ所属で選手ページが分かれている選手を自動でつなぐ（gymperson.py。117回目）
    _pin = {r['fighter_id'] for r in read_tsv(os.path.join(DATA, 'bout_ids.tsv')) if (r.get('fighter_id') or '').startswith('n') and re.search('別|海外の記録サイトで同じ選手', r.get('source') or '')} | SPLITID   # 「別の人」と決めた行のページだけ
    _gp, _gplog = gymperson.link(ev, bout_out, vkey, gkey, {r['name'] for r in read_tsv(os.path.join(DATA, 'split_person.tsv')) if r.get('name') and 'リングネームの別の人' not in (r.get('note') or '')}, _pin,
                                 {r['fighter_id']: r['url'] for r in read_tsv(os.path.join(DATA, 'sherdog', 'fighter_map.tsv'))}, bjj_set)
    for (eid0, i0, k0), fid in _gp.items():
        bout_out[eid0][i0][2 * k0 - 1] = fid
        bouts[eid0][i0][f'fighter{k0}_id'] = fid
    _nr = sum(gymperson.fix_rounds(bout_out[e['event_id']]) for e in ev if e.get('promotion') in bjj_set)
    print(f'柔術の回戦の名前を直した試合: {_nr}')
    used = {x for rows0 in bout_out.values() for r in rows0 for x in (r[1], r[3], *(r[18] if len(r) > 18 else []), *(r[19] if len(r) > 19 else [])) if x}
    print(f'同じ名前・同じ所属でつないだ選手: {len(_gplog)}組（{len(_gp)}試合）')
    with open('/tmp/gymperson.log', 'w') as fp:
        fp.writelines('\t'.join(x) + '\n' for x in _gplog)
    print(f'タッグの試合（組んだ選手それぞれの戦績にも入れた）: {nteam}')
    fout = {i: [fighters.get(i, ''), '', 1] for i in used if fighters.get(i)}
    # 柔術などの表彰台の選手を選手ページにつなぐ
    # 1) 同じ大会の試合に同じ名前の選手がいればその選手
    # 2) 柔術・グラップリングの試合がある選手で、同じ名前が一人だけならその選手（名前だけでまとめたページを含む）
    # 3) どちらもなければ、名前だけでまとめた選手ページ（同じ名前の表彰台をまとめる）
    ev_ids = {e['event_id'] for e in ev}
    ev_by_id = {e['event_id']: e for e in ev}
    grap = collections.defaultdict(list)
    for e in ev:
        if e.get('promotion') not in bjj_set:
            continue
        for b in bouts[e['event_id']]:
            for k in ('1', '2'):
                fid = b.get(f'fighter{k}_id')
                if fid and fid in fout and fid not in SPLITID and fid not in grap[norm(fout[fid][0]).lower()]:
                    grap[norm(fout[fid][0]).lower()].append(fid)
    # 空道・禅道会・新空手・Stand up アマの入賞者：同じ名前の番号付きの選手が1人だけいて、その人の試合の所属に「大道塾」「禅道会」（団体と同じ流派）か、
    # 入賞と同じジムがあるときは、その選手のページにつなぐ（岩﨑大河・森直樹・熊谷真尚 など。作業E 2026-12-16）
    _okf, _okg = collections.defaultdict(list), collections.defaultdict(set)
    for i in fout:
        if i.startswith('f'):
            _okf[norm(fout[i][0]).lower()].append(i)
    for rows0 in bout_out.values():
        for r in rows0:
            for _i, _g in ((r[1], r[16] if len(r) > 16 else ''), (r[3], r[17] if len(r) > 17 else '')):
                if _i and _i.startswith('f') and _g:
                    _okg[_i].add(gkey(GNAME(_g)))
    def okid(pr, key, gym):
        c = _okf.get(key) or []
        if pr not in ('daidojuku', 'zendokai_rf', 'shinkarate', 'stand_up_ama') or len(c) != 1 or c[0] in SPLITID:
            return ''
        w = {'daidojuku': gkey('大道塾'), 'zendokai_rf': gkey('禅道会')}.get(pr)
        g = gkey(GNAME(gym)) if gym else ''
        return c[0] if any((w and w in x) or (g and g == x) for x in _okg[c[0]]) else ''
    # アルファベット表記の入賞者を日本語名の選手につなぐ表（data/en_links.tsv、fetchers/en_links.py で作る。フルネームと所属が同じものだけ）
    ENJA = {(r['promotion'], re.sub(r'\s+', ' ', r['name_en']).strip().lower(), r['team'].strip()): r['name_ja']
            for r in read_tsv(os.path.join(DATA, 'en_links.tsv')) if r.get('name_ja')}
    # 団体を見ずに「英字の名前と所属」だけで引く表（作業H 2026-12-15）。SJJJF の名前の付いた ASJJF の大会は上で団体を sjjjf に変えるので、
    # en_links.tsv（団体は asjjf）の行に当たらず、ローマ字のままの選手ページが残っていた（MOYA BRAND CUP 2018 の Kunihiro Sasaki など）。
    # 名前と所属が同じで日本語の名前が1つに決まるときだけ使う
    # 姓と名の順番・大文字小文字・所属の書き方（点・空白・大文字小文字）だけが違うもの（「Matsumura Masashi」と「Masashi Matsumura」）も同じに引く
    _enk = lambda n: ' '.join(sorted(re.findall(r'[a-z]+', unicodedata.normalize('NFKD', n or '').encode('ascii', 'ignore').decode().lower())))
    _enja2 = collections.defaultdict(set)
    _enja3 = collections.defaultdict(set)
    for (_p, _n, _t), _j in ENJA.items():
        _enja2[(_n, _t)].add(_j)
        _enja3[(_enk(_n), gkey(_t))].add(norm(_j))
    def enja(pr, raw, team):
        n, t = re.sub(r'\s+', ' ', (raw or '').strip()).lower(), (team or '').strip()
        j = ENJA.get((pr, n, t))
        if j:
            return j
        c = _enja2.get((n, t))
        if c and len(c) == 1:
            return next(iter(c))
        c = _enja3.get((_enk(n), gkey(t))) if len(_enk(n).split()) >= 2 and gkey(t) else None
        return next(iter(c)) if c and len(c) == 1 else None
    # 同じ選手番号（BJJ MATCH LOG）の入賞は、いちばん多く使われた名前（日本語の名前を優先）にそろえてつなぐ
    acnt = collections.defaultdict(collections.Counter)
    for (k, i), aid in PAID.items():
        if k in PODIUM and i < len(PODIUM[k]):
            acnt[aid][PODIUM[k][i][2].strip()] += 1
    ACAN = {aid: max(c.items(), key=lambda x: (bool(re.search(r'[ぁ-んァ-ヶ一-龥]', x[0])), x[1]))[0] for aid, c in acnt.items()}
    # 同じ選手番号のどれかの入賞が日本語名につながったら、その選手番号の入賞はぜんぶその日本語名にする（1つに決まるときだけ）
    aja = collections.defaultdict(set)
    for (k, i), aid in PAID.items():
        if k in ev_by_id and k in PODIUM and i < len(PODIUM[k]):
            j = enja(ev_by_id[k].get('promotion'), PODIUM[k][i][2], PODIUM[k][i][3])
            if j:
                aja[aid].add(j)
    AJA = {aid: next(iter(v)) for aid, v in aja.items() if len(v) == 1}
    BADAID = {(r['name'].strip(), norm(r['to'])) for r in read_tsv(os.path.join(DATA, 'matchlog_id_bad.tsv')) if r.get('name') and r.get('to')}   # 選手番号が別の人に付いているもの（name＝結果の名前, to＝その番号のほかの入賞の名前）
    _jpn = lambda x: bool(re.search(r'[ぁ-んァ-ヶ一-龥]', x or ''))
    def _samejp(a, b):
        a, b = [re.sub(r'[A-Za-z\s　・･]', '', unicodedata.normalize('NFKC', x or '')).translate(ITAIJI) for x in (a, b)]
        return a == b or norm(alias(a)) == norm(alias(b)) or (SAMEID.get(norm(a).lower()) or 1) == (SAMEID.get(norm(b).lower()) or 2)
    INITP = collections.defaultdict(list)   # 頭文字だけの名前（「J. Choi」）のページ：名前@ジム → [[生まれ年, 女子か, ページの元の字], …]
    PF = collections.defaultdict(list)
    OLDID = collections.defaultdict(collections.Counter)   # 名前をそろえる前の選手ページの番号 → まとめ先（data/sns/manual.tsv などの古い番号をつなぐため。作業H 2026-12-15）
    for k, ps in PODIUM.items():
        if k not in ev_ids:
            continue
        here = {}
        for b in bouts.get(k, []):
            for n in ('1', '2'):
                if b.get(f'fighter{n}_id') and b.get(f'fighter{n}_id') in fout and b.get(f'fighter{n}_id') not in SPLITID:   # 所属・区分で分けた別の人のページには、名前だけではつながない（同じ大会に出ている同じ名前の親子。作業H 2026-12-15 6回目）
                    here.setdefault(norm(b[f'fighter{n}']).lower(), b[f'fighter{n}_id'])
        for pi, p in enumerate(ps):
            raw = (p[2] or '').strip()
            nm = raw
            aid = PAID.get((k, pi))
            if aid:
                # 選手番号は、兄弟・同じ名字の別の人（「内藤一葉」と「内藤大介」、「渡辺高志」と「渡邉志登」など）に同じ番号が付いていることがあるので、
                # どちらも日本語の名前で、異体字・後ろのローマ字のほかに違いがあるときは、結果の名前のまま使う（作業H 2026-12-15）
                _c = ACAN.get(aid, nm)
                if (raw, norm(_c)) in BADAID or (_jpn(raw) and _jpn(_c) and not _samejp(raw, _c)):
                    aid = None
                else:
                    nm = _c
            ja = enja(ev_by_id[k].get('promotion'), raw, p[3]) if k in ev_by_id else None
            ja = ja or (AJA.get(aid) if aid else None)
            # data/split_person.tsv に区分（@…）まで書いて分けたローマ字の名前は、その区分の入賞を英字のつなぐ表・選手番号で日本語名にしない
            # （Urakawa Tatsumasa：G-face のキッズ6 の浦川辰誠と同じ選手番号だが、同じ年の大人の青帯は別の人。作業10 2026-12-31）
            if ja and not _jpn(raw) and any(_d for _n, _xs, _d in SPLIT.get(norm(unicodedata.normalize('NFKC', raw)).lower(), ())) and split_id(raw, p[3] or '', p[0]):
                ja, nm = None, raw
            if ja:
                nm = ja
            if k in ev_by_id and ev_by_id[k].get('promotion') in KARATE:   # 極真（作業K）
                fid = karate_id(raw)
                if fid not in fout:
                    fout[fid] = [fighters.get(fid, raw), '', 1]
                while len(p) < 5:
                    p.append('')
                p[5:] = [fid]
                PF[fid].append([ev_by_id[k]['date'], k, p[0], str(p[1]), GNAME((p[3] or '').strip())])
                continue
            nm = alias(nm)   # 名前の書き方をそろえる（data/aliases.tsv）
            key = norm(nm).lower()
            if not key or re.fullmatch(r'-+|\[\[removed\]\]', key):   # 公式の結果で名前が消されている入賞（「--- ---」「[[removed]]」）は、別の人が1つのページにまとまらないように、選手ページにつながない（作業H 2026-12-15 3回目）
                while len(p) < 5:
                    p.append('')
                p[5:] = ['']
                continue
            _bxfid = ''
            if str((ev_by_id.get(k) or {}).get('promotion') or '').startswith('boxing') and norm(bxper(nm, ev_by_id[k]['date'])) not in _bxsame:
                # ボクシングの新人王の表彰などは、同じ名前のほかの競技の選手（same_person.tsv でまとめた名前）より先に、その人のボクシングの試合のページにつなぐ
                # （前田稔輝の新人王 2019 の三賞が DEEP☆KICK の前田稔揮のページに付いていた。作業4 2026-12-30）
                for _c in (nm, nm.replace('・', '')):
                    _b0 = 'n' + hashlib.md5(('ボクシング|' + norm(bxper(_c, ev_by_id[k]['date']))).encode()).hexdigest()[:9]
                    if _b0 in fout:
                        _bxfid = _b0
                        break
            if not _bxfid and (key in SAMEID or norm(raw).lower() in SAMEID):
                fid = SAMEID.get(key) or SAMEID[norm(raw).lower()]
                fid = split_id(nm, p[3] or '', p[0]) or split_id(fighters.get(fid) or nm, p[3] or '', p[0]) or (split_id(nm, '記載なし' + str((ev_by_id.get(k) or {}).get('promotion') or ''), p[0]) if not (p[3] or '').strip() else '') or fid   # data/split_person.tsv に所属まで書いた同じ名前の別の人は、分けるほうを先にする（山田将大・鈴木洋平 など。作業H 2026-12-15 3回目）
                if fid not in fout:
                    fout[fid] = [fighters.get(fid, nm), '', 1]
                bidname(fout, fid, nm)
                while len(p) < 5:
                    p.append('')
                p[5:] = [fid]
                e = ev_by_id[k]
                PF[fid].append([e['date'], k, p[0], str(p[1]), GNAME((p[3] or '').strip())])   # 所属の書き方をそろえる（管理者の指示 2026-12-11）
                continue
            if not key:
                continue
            fid = _bxfid or split_id(nm, p[3] or '', p[0]) or (split_id(nm, '記載なし' + str((ev_by_id.get(k) or {}).get('promotion') or ''), p[0]) if not (p[3] or '').strip() else '') or here.get(key) or okid((ev_by_id.get(k) or {}).get('promotion'), key, (p[3] or '').strip()) or (grap[key][0] if len(grap.get(key, [])) == 1 else '')   # 所属の書かれていない入賞も、試合と同じく split_person.tsv の「記載なし＋団体の番号」で分ける（空道のジュニアの今井悠太。作業4 2026-12-30）
            if not fid and str((ev_by_id.get(k) or {}).get('promotion') or '').startswith('boxing'):
                # ボクシング（新人王の表彰など）：試合の選手ページは「ボクシング|名前」から作る番号なので、同じ番号のページがあればそこにつなぐ。
                # その日の試合が世界戦の大会（bx…）に入っていて、同じ大会の試合で見つからない人（ユーリ阿久井政悟など）・「ジョージ・橋本」と「ジョージ橋本」の中黒の違い（作業5 2026-12-25）
                for _c in (nm, nm.replace('・', '')):
                    _bf = 'n' + hashlib.md5(('ボクシング|' + norm(bxper(_c, ev_by_id[k]['date']))).encode()).hexdigest()[:9]
                    if _bf in fout:
                        fid = _bf
                        break
            if fid and fid not in fout:
                fout[fid] = [fighters.get(fid, nm), '', 1]
            if re.fullmatch(r'[A-Z]\. ?\S+', nm) and not fid.startswith('f'):   # IBJJF がキッズの名前を頭文字だけにしているもの（「J. Choi」など）は、ジムが違えば別の人なので、ジムごとに分ける（作業H 2026-12-16 10回目）
                _ik = norm(nm) + '@' + gkey(p[3] or '')
                # 同じジムでも、区分（ピーウィー1＝7歳 など）から出した生まれ年が2年より離れる人・男女が違う人は別の人（「L. Motta」がピーウィー1の男子とティーン2の女子など。作業H 2026-12-16 13回目）
                _iy, _is = bjjsame.kidborn(ev_by_id[k]['date'], p[0]), '女' in (p[0] or '')
                _iw = next((w for w in INITP[_ik] if w[1] == _is and (_iy is None or w[0] is None or abs(w[0] - _iy) <= 2)), None)
                if _iw is None:
                    _iw = [_iy, _is, _ik + (f'#{len(INITP[_ik])}' if INITP[_ik] else '')]
                    INITP[_ik].append(_iw)
                elif _iw[0] is None:
                    _iw[0] = _iy
                fid = 'n' + hashlib.md5(_iw[2].encode()).hexdigest()[:9]
                SPLITID.add(fid)
                if fid not in fout:
                    fout[fid] = [nm, '', 1]
            if not fid:
                fid = 'n' + hashlib.md5(norm(nm).encode()).hexdigest()[:9]
                if fid not in fout:
                    fout[fid] = [re.sub(r'[\s　]+', '', nm) if re.search(r'[ぁ-んァ-ヶ一-龥]', nm) else re.sub(r'\s+', ' ', nm), '', 1]
            bidname(fout, fid, nm)
            while len(p) < 5:
                p.append('')
            p[5:] = [fid]
            e = ev_by_id[k]
            PF[fid].append([e['date'], k, p[0], str(p[1]), GNAME((p[3] or '').strip())])   # 所属の書き方をそろえる（管理者の指示 2026-12-11）
    for k, ps in PODIUM.items():
        if k in ev_ids:
            for p in ps:
                if len(p) > 5 and p[5]:
                    OLDID['n' + hashlib.md5(norm((p[2] or '').strip()).encode()).hexdigest()[:9]][p[5]] += 1
    # ローマ字の名前の、姓と名の順番・大文字小文字・長音の書き方だけが違う選手ページを1つにする（bjjsame.py。同じジム・帯・年齢・男女が合うときだけ。作業H 2026-12-15）
    ENSAME = bjjsame.merge_map(PF, {f: v[0] for f, v in fout.items()}, gkey, ITAIJI, set(SPLITID))
    if ENSAME:
        for a, b in ENSAME.items():
            PF[b] += PF.pop(a)
            OLDID[a][b] += 1
            fout.pop(a, None)
        for c in OLDID.values():
            for a in [x for x in c if x in ENSAME]:
                c[ENSAME[a]] += c.pop(a)
        for k, ps in PODIUM.items():
            for p in ps:
                if len(p) > 5 and p[5] in ENSAME:
                    p[5] = ENSAME[p[5]]
        for bl in bouts.values():
            for b in bl:
                for n in ('fighter1_id', 'fighter2_id'):
                    if b.get(n) in ENSAME:
                        b[n] = ENSAME[b[n]]
        for rows in bout_out.values():
            for r in rows:
                for n in (1, 3):
                    if r[n] in ENSAME:
                        r[n] = ENSAME[r[n]]
        print(f'ローマ字の書き方だけが違う選手ページをまとめた: {len(ENSAME):,}ページ')
    # 途中で切れた所属（ASJJF のトーナメント表の「Over Limit Jiu Jitsu Sa..」など）を、公式の結果の所属から元の名前にする（bjjsame.full_gyms。作業H 2026-12-16 7回目）
    print(f'まとめた大会で、同じ名前の別の人の所属が付いていた試合を、その試合の所属に直した: {ngx[0]:,}人分')
    _dt = {e['event_id']: e['date'] for e in ev if e.get('promotion') in bjj_set}

    def _fullgym():
        at, best = bjjsame.full_gyms(bout_out, PODIUM, _dt, GNAME, gkey)
        for (k, i, g), x in at.items():
            bout_out[k][i][g] = x
        n = 0
        for k, ps in PODIUM.items():
            if k in _dt:
                for p in ps:
                    if len(p) > 3 and (p[3] or '').strip().endswith('..') and GNAME(p[3].strip()) in best:
                        x = best[GNAME(p[3].strip())]
                        for v in PF.get(p[5], ()) if len(p) > 5 else ():
                            if v[1] == k and v[2] == p[0] and v[4] == GNAME(p[3].strip()):
                                v[4] = x
                        p[3] = x
                        n += 1
        return len(at), n
    _fg = [_fullgym()]
    # 柔術の試合（トーナメント表）のローマ字の選手を、入賞者と同じ日本語名の選手ページにつなぐ（作業G 2026-12-15 5回目）。
    # 入賞者は上で日本語名につながるのに、同じ大会の試合の「Hiroaki Otsuka」などはローマ字だけの別のページに付いたままだった。
    #   1) 同じ大会の入賞者に、同じ書き方の名前の選手が1人だけいれば、その選手ページ
    #   2) 入賞していない大会の試合は、名前（姓と名の順番は見ない）と所属がどちらも同じ入賞者が、サイトじゅうで1人の選手ページに決まるときだけ
    # どちらも、つなぎ先が日本語の名前のページのときだけ。対戦相手と同じ人になるときはつながない
    _by_team = collections.defaultdict(set)
    for k, ps in PODIUM.items():
        if k in ev_ids:
            for p in ps:
                if len(p) > 5 and p[5] and not _jpn(p[2]) and len(_enk(p[2]).split()) >= 2 and gkey(p[3] or ''):
                    _by_team[(_enk(p[2]), gkey(GNAME((p[3] or '').strip())))].add(p[5])
    nbl = [0, 0]
    _moved = set()
    for k, rows in bout_out.items():
        here = collections.defaultdict(set)
        for p in PODIUM.get(k, []):
            if len(p) > 5 and p[5]:
                here[norm(p[2] or '').lower()].add(p[5])
                if gkey(p[3] or ''):
                    here[norm(p[2] or '').lower() + '@' + gkey(GNAME((p[3] or '').strip()))].add(p[5])
        for r in rows:
            for n, o, g in ((1, 3, 16), (3, 1, 17)):
                if not r[n + 1] or _jpn(r[n + 1]) or _jpn((fout.get(r[n]) or [''])[0]):
                    continue
                c, w = here.get(norm(r[n + 1]).lower()), 0
                if c and len(c) > 1 and len(r) > g and r[g]:   # 同じ名前の別の人が2人入賞している大会は、所属の合う方（作業H 2026-12-16 13回目）
                    c = here.get(norm(r[n + 1]).lower() + '@' + gkey(GNAME(r[g])))
                if not c and len(r) > g and r[g]:
                    c, w = _by_team.get((_enk(r[n + 1]), gkey(GNAME(r[g])))), 1
                if not c or len(c) != 1:
                    continue
                f = next(iter(c))
                if (r[n] in SPLITID or f in SPLITID) and k in _dt and not bjjsame.ok(list({(v[1], v[2]): v for v in PF.get(f, ()) if not (v[1] == k and v[2] == r[9])}.values()) + [[_dt[k], k, div_ja(r[9] or '') or r[9] or '', '']]):
                    continue   # 分けた人のページに、年齢・帯の合わない試合を戻さない（同じ名前の親子「Ishii Hirohisa」のキッズ2とマスター4。作業H 2026-12-16 13回目）
                if r[n] in SPLITID and f not in SPLITID:   # data/split_person.tsv で分けた別の人を、同じ大会の同じ名前の入賞者に戻さない（「Suzuki Ichiro」のキッズとマスター7。作業A 122回目）
                    continue
                # ローマ字のままのページどうしは、帯・年齢に無理がないときだけ（姓と名の順番だけ違う「Walker James」と「James Walker」など。作業H 2026-12-16 7回目）
                if f != r[n] and f != r[o] and f in fout and (_jpn(fout[f][0]) or (w and k in _dt and f not in SPLITID and bjjsame.ok([v for v in PF.get(f, ()) if not (v[1] == k and v[2] == r[9])] + [[_dt[k], k, r[9] or '', '']]))):
                    _moved.add(r[n])
                    if r[n]:
                        OLDID[r[n]][f] += 1
                    r[n] = f
                    nbl[w] += 1
    # IBJJF の大会のトーナメント表で、入賞していないためにローマ字のまま残った選手（上の 1)・2) は入賞者の名前と所属だけで引く）を、
    # JBJJF の公式のトーナメント表・大会の公式ページの「漢字＋ローマ字」の読み（data/auto/jbjjf/readings.tsv・data/bjj_readings.tsv）が
    # 1人の日本語名に決まり、その日本語名の選手ページ（1つだけ）がサイトの柔術の試合で同じ所属に出ていて、帯・年齢の流れに無理がないときだけつなぐ（作業8 2026-12-30）。
    # 読みは、姓と名の順番・大文字小文字・長音（ou・oo・uu）・訓令式（si・ti・tu・hu・zi）の違いだけを同じとみなす
    def _rdk(x):
        x = re.sub(r'[^a-z ]', '', unicodedata.normalize('NFKD', x or '').encode('ascii', 'ignore').decode().lower())
        for a, b in (('ou', 'o'), ('oo', 'o'), ('uu', 'u'), ('si', 'shi'), ('ti', 'chi'), ('tu', 'tsu'), ('hu', 'fu'), ('zi', 'ji'), ('shii', 'shi')):
            x = x.replace(a, b)
        return ' '.join(sorted(x.split()))
    _rd2j = collections.defaultdict(set)
    for _r in read_tsv(os.path.join(DATA, 'auto', 'jbjjf', 'readings.tsv')) + read_tsv(os.path.join(DATA, 'bjj_readings.tsv')):
        if _r.get('reading') and _jpn(_r.get('name_ja')) and len(_rdk(_r['reading']).split()) >= 2:
            _rd2j[_rdk(_r['reading'])].add(re.sub(r'[\s　]', '', _r['name_ja']))
    _rjx = re.compile(r'^([ぁ-んァ-ヶー一-龥々\uf900-\ufaff・･\s　]*[ぁ-んァ-ヶー一-龥々\uf900-\ufaff][ぁ-んァ-ヶー一-龥々\uf900-\ufaff・･\s　]*?)[\s　]+([A-Za-z][A-Za-z .\'’\-]+)$')
    for _r in read_tsv(os.path.join(DATA, 'matchlog', 'podium.tsv')):   # JBJJF の公式結果のページ（2008〜2016年ごろ）の「伊原京輔 Ihara Kyousuke」の形の入賞者の名前も読みとして使う（作業8 2026-12-30 33回目）
        _m = _rjx.match((_r.get('name') or '').strip())
        if _m and len(_rdk(_m.group(2)).split()) >= 2 and len(re.sub(r'[\s　・･]', '', _m.group(1))) >= 2:
            _rd2j[_rdk(_m.group(2))].add(re.sub(r'[\s　]', '', _m.group(1)))
    for _r in read_tsv(os.path.join(DATA, 'en_links.tsv')):   # つなぐ表（名前と所属で確かめた組）の英字の名前も読みとして使う（所属は下で試合の所属と照らす）
        if _r.get('name_en') and _jpn(_r.get('name_ja')) and len(_rdk(_r['name_en']).split()) >= 2:
            _rd2j[_rdk(_r['name_en'])].add(re.sub(r'[\s　]', '', _r['name_ja']))
    _j2f = collections.defaultdict(set)
    _fg2 = collections.defaultdict(set)
    _fhist = collections.defaultdict(list)
    def _okrows(L):   # 同じ大会・同じ区分の行は1つに（入賞とその区分の試合、同じ区分の何試合かは同じ人の記録で、bjjsame.ok の「同じ区分に2人」に当てない。作業10 2026-12-31 30回目）
        _s, _o = set(), []
        for _x in L:
            _kx = (_x[1], re.sub(r'[\s　]', '', _x[2] or ''))
            if _kx not in _s:
                _s.add(_kx)
                _o.append(_x)
        return _o
    for k, rows in bout_out.items():
        if k not in _dt:
            continue
        for r in rows:
            for n, g in ((1, 16), (3, 17)):
                if r[n] and _jpn(r[n + 1]):
                    _j2f[re.sub(r'[\s　]', '', r[n + 1])].add(r[n])
                    if len(r) > g and r[g]:
                        _fg2[r[n]].add(gkey(GNAME(r[g])))
                    _fhist[r[n]].append([_dt[k], k, r[9] or '', ''])
    _ibk = {e['event_id'] for e in ev if e.get('promotion') in ('ibjjf', 'jjfj', 'asjjf', 'sjjjf', 'sjjif')}   # ASJJF・SJJJF・SJJIF のトーナメント表も同じにつなぐ（作業8 の提案。作業10 2026-12-30 23回目：約650試合・約150人。キッズの頭文字だけの名前はつながない）
    _ibk2 = {e['event_id'] for e in ev if e.get('promotion') in ('ajp_tokyo', 'ajp_world')}   # AJP の大会は、下の「同じ大会・区分の入賞」でつなぐ分だけ（作業8 2026-12-30 34回目）
    nrd = 0
    _RDLINK.clear()
    for k, rows in bout_out.items():
        if (k not in _ibk and k not in _ibk2) or k not in _dt:
            continue
        for r in rows:
            for n, o, g in ((1, 3, 16), (3, 1, 17)):
                if not r[n + 1] or _jpn(r[n + 1]) or _jpn((fout.get(r[n]) or [''])[0]):
                    continue
                if r[n] in SPLITID:   # data/split_person.tsv で分けた別の人（区分で分けた Urakawa Tatsumasa の大人の分など）は、読みで日本語名のページに戻さない（作業10 2026-12-31）
                    continue
                js = _rd2j.get(_rdk(r[n + 1])) or set()
                if len(js) != 1:
                    continue
                # 同じ大会・同じ区分の入賞にその日本語名の選手が1人だけいれば、その選手ページにつなぐ（所属の照らしは要らない。
                # Master International Asia 2026 の「Kenji Hirai」＝優勝の平井見治 が、別の人〔Carpe Diem Okinawa の白帯〕のページに付いていた。作業8 2026-12-30 34回目）
                _dv = bjjsame._dk(div_ja(r[9] or '') or r[9] or '')
                _pp = {p[5] for p in PODIUM.get(k, []) if len(p) > 5 and p[5] and re.sub(r'[\s　]', '', p[2] or '') == next(iter(js)) and bjjsame._dk(div_ja(p[0] or '') or p[0] or '') == _dv}
                if len(_pp) == 1 and not re.match(r'[A-Z]\.? \S+$', r[n + 1] or ''):   # 公式が頭文字だけにした名前（キッズ）はつながない（bjjsame.finals と同じ）
                    f = next(iter(_pp))
                    if f != r[n] and f != r[o] and f not in SPLITID and f in fout:
                        _moved.add(r[n])
                        if r[n]:
                            OLDID[r[n]][f] += 1
                        _RDLINK.append((k, r[0], r[n + 1], r[g], r[n], f, next(iter(js)) + '（同じ大会・区分の入賞）'))
                        r[n] = f
                        nrd += 1
                        if len(r) > g and not r[g]:   # 試合に所属が無ければ、その入賞の所属（同じ大会・区分の公式の結果）を入れる
                            _pg = next((p[3] for p in PODIUM.get(k, []) if len(p) > 5 and p[5] == f and p[3]), '')
                            if _pg:
                                r[g] = GNAME(_pg.strip())
                    continue
                if k in _ibk2 or not (len(r) > g and r[g]):   # 下の読みと所属でつなぐ分は、試合に所属があるときだけ
                    continue
                fs = _j2f.get(next(iter(js))) or set()
                if len(fs) != 1:
                    continue
                f = next(iter(fs))
                if f == r[n] or f == r[o] or f in SPLITID or f not in fout or gkey(GNAME(r[g])) not in _fg2.get(f, ()):
                    continue
                if not bjjsame.ok(_okrows(list(PF.get(f, ())) + _fhist.get(f, []) + [[_dt[k], k, r[9] or '', '']])):
                    continue
                _moved.add(r[n])
                if r[n]:
                    OLDID[r[n]][f] += 1
                _RDLINK.append((k, r[0], r[n + 1], r[g], r[n], f, next(iter(js))))
                r[n] = f
                nrd += 1
    # 入賞していない試合（トーナメント表）のローマ字の選手を、つなぐ表（data/en_links.tsv：名前と所属で確かめた組）の日本語名の選手ページにつなぐ（作業10 2026-12-31 28回目）。
    # 上の 2) と読みの段は、つなぎ先のページに入賞者の同じローマ字の名前・日本語の名前の試合があるときしか当たらず、入賞が日本語名につながっただけの
    # 選手（伊藤浩二〔Taisho〕・伊東慶・大貫健一〔リバーサル立川ALPHA〕・遠藤亮平〔NEVER QUIT〕など。作業4 の受け箱 2026-12-31）の、入賞の無い大会の試合が
    # ローマ字だけの別のページに残っていた。つなぐ表の（名前・所属）が1つの日本語名に決まり、その名前の選手ページがサイトに1つだけで、帯・年齢の流れに無理がないときだけ
    _jpage = collections.defaultdict(set)
    for _f, _v in fout.items():
        if _v and _jpn(_v[0]) and _f not in SPLITID:
            _jpage[re.sub(r'[\s　・･]', '', _v[0])].add(_f)
    _enja4 = collections.defaultdict(set)
    for (_p, _n, _t), _j in ENJA.items():
        if gkey(GNAME(_t)):
            _enja4[(_enk(_n), gkey(GNAME(_t)))].add(re.sub(r'[\s　]', '', _j))
    _ENMAN = collections.defaultdict(list)   # data/en_links_manual.tsv の手の行（下の「表に無い所属」のとき。作業10 2026-12-31 31回目）
    for _m in read_tsv(os.path.join(DATA, 'en_links_manual.tsv')):
        if _m.get('name_en') and _m.get('name_ja') and (_m.get('team') or '').strip() not in ('', '.', '.*'):   # 所属を問わない行（「.」）は使わない
            try:
                _ENMAN[_enk(_m['name_en'])].append((re.compile(_m.get('team') or '.', re.I), re.sub(r'[\s　]', '', _m['name_ja'])))
            except re.error:
                pass
    nenl = 0
    _ENLSKIP = []
    ENL_PAGENAME = collections.defaultdict(collections.Counter)
    _enkn = collections.defaultdict(set)
    for (_p, _n, _t), _j in ENJA.items():
        if _jpn(_j):
            _enkn[_enk(_n)].add(_t + '→' + _j)
    _enkt = collections.defaultdict(set)
    for (_p, _n, _t), _j in ENJA.items():
        if _jpn(_j):
            _enkt[_enk(_n)].add((gkey(_t), re.sub(r'[\s　]', '', _j)))
            if gkey(GNAME(_t)):
                _enkt[_enk(_n)].add((gkey(GNAME(_t)), re.sub(r'[\s　]', '', _j)))
    for k, rows in bout_out.items():
        if k not in _dt or k not in ev_by_id:
            continue
        for r in rows:
            for n, o, g in ((1, 3, 16), (3, 1, 17)):
                if not r[n + 1] or _jpn(r[n + 1]) or _jpn((fout.get(r[n]) or [''])[0]) or r[n] in SPLITID:
                    continue
                if not (len(r) > g and r[g]) or re.match(r'[A-Z]\.? \S+$', r[n + 1] or ''):
                    continue
                j = enja(ev_by_id[k].get('promotion'), r[n + 1], r[g])
                if not j:   # 試合の所属は日本語の書き方にそろえてあることがあるので、つなぐ表の所属もそろえて引く
                    _c = _enja4.get((_enk(r[n + 1]), gkey(GNAME(r[g])))) if len(_enk(r[n + 1]).split()) >= 2 else None
                    j = next(iter(_c)) if _c and len(_c) == 1 else None
                if not j and (r[g] or '').rstrip().endswith('..') and len(gkey(r[g].rstrip()[:-2])) >= 8:   # ASJJF の表で途中で切れた所属（「Reversal Gym Tachikawa ..」）は、表の所属の頭と照らす
                    _px = gkey(r[g].rstrip()[:-2])
                    _c = {_j for _t, _j in _enkt.get(_enk(r[n + 1]), ()) if _t.startswith(_px)}
                    j = next(iter(_c)) if len(_c) == 1 else None
                if not j and len(_enk(r[n + 1]).split()) >= 2:   # 試合の所属と表の所属の一方が他方の頭（8字以上）：「Paraestra Chiba Network」と「Paraestra Chiba」、「CARPE DIEM SETAGAYA」と「Carpe Diem」など（作業10 2026-12-31 29回目。下でページが1つ・帯と年齢の流れも確かめる）
                    _bks = {x for x in (gkey(r[g]), gkey(GNAME(r[g]))) if x}
                    _c = {_j for _t, _j in _enkt.get(_enk(r[n + 1]), ()) if _t and any(len(min(_t, _b, key=len)) >= 8 and (_t.startswith(_b) or _b.startswith(_t)) for _b in _bks)}
                    j = next(iter(_c)) if len(_c) == 1 else None
                _vm = not j
                if not j and len(_enk(r[n + 1]).split()) >= 2:   # つなぐ表（en_links.tsv）は入賞と ASJJF の表の名前・所属だけで作るので、ほかのトーナメント表（ヒクソン杯・BJJ Metrics・JBJJF の表など）の
                    # 所属の書き方は表に無い。data/en_links_manual.tsv の手の行（名前と所属の正規表現。「×」は除く）に、試合の所属（元の書き方か日本語の書き方）が当たり、1つの日本語名に決まるときも使う（作業10 2026-12-31 31回目）
                    _c = {_j for _rx, _j in _ENMAN.get(_enk(r[n + 1]), ()) if _rx.search(r[g] or '') or _rx.search(GNAME(r[g]) or '')}
                    j = next(iter(_c)) if len(_c) == 1 and '×' not in _c else None
                    _vm = _vm and bool(j)
                if not j or not _jpn(j):
                    if not j and _enk(r[n + 1]) in _enkn:
                        _ENLSKIP.append((k, r[0], r[n + 1], r[g], r[n], '', '所属が表と違う（表の所属：' + ' / '.join(sorted(_enkn[_enk(r[n + 1])]))[:80] + '）'))
                    continue
                fs = _jpage.get(re.sub(r'[\s　・･]', '', alias(j))) or _jpage.get(re.sub(r'[\s　・･]', '', j)) or set()
                if len(fs) != 1:
                    _ENLSKIP.append((k, r[0], r[n + 1], r[g], r[n], j, 'ページが%d' % len(fs) + ' '.join(sorted(fs))[:60]))
                    if not fs and r[n]:   # その日本語名のページが無い：ローマ字のページの名前だけを日本語名にする候補（下の「ページの名前」の段。作業10 2026-12-31 29回目）
                        ENL_PAGENAME[r[n]][(re.sub(r'[\s　]+', '', j), _enk(r[n + 1]))] += 1
                    continue
                f = next(iter(fs))
                if f == r[n] or f == r[o] or f not in fout:
                    continue
                if not bjjsame.ok(_okrows(list(PF.get(f, ())) + _fhist.get(f, []) + [[_dt[k], k, r[9] or '', '']])):
                    _ENLSKIP.append((k, r[0], r[n + 1], r[g], r[n], j, '帯・年齢の流れ ' + f))
                    continue
                _moved.add(r[n])
                if r[n]:
                    OLDID[r[n]][f] += 1
                _RDLINK.append((k, r[0], r[n + 1], r[g], r[n], f, j + ('（手の行）' if _vm else '（つなぐ表）')))
                r[n] = f
                nenl += 1
    print(f'入賞の無い試合のローマ字の選手を、つなぐ表（en_links.tsv）の日本語名の選手ページにつないだ: {nenl:,}人分')
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'data', 'enl_bout_skip.tsv') if os.path.isdir(os.path.join(OUT, 'data')) else os.path.join(OUT, 'enl_bout_skip.tsv'), 'w', encoding='utf-8') as _fo:   # つながなかった理由（確かめ用）
        _fo.write('event_id\tmatch_no\tname_en\tgym\tfrom_page\tname_ja\treason\n' + ''.join('\t'.join(map(str, x)) + '\n' for x in _ENLSKIP))
    print(f'IBJJF・JJFJ・ASJJF・SJJJF・SJJIF のトーナメント表のローマ字の選手を、JBJJF の読み・つなぐ表と所属で日本語名の選手ページにつないだ: {nrd:,}人分')
    # 決勝の勝ち負けと優勝・準優勝の突き合わせ（bjjsame.finals。作業H 2026-12-16 7回目）：
    #   同じ大会・同じ区分の同じ名前の選手は、試合も入賞の選手ページにつなぐ（同じ名前の別の人が2人出ている大会で、試合だけもう1人のページに付いていた）。
    #   「クレイグ・ハッチソン」（記事の試合）と「Craig Hutchison」（公式の結果）のように書き方が違う同じ人のページは1つにする
    def _samediv():   # 試合の区分の書き方を、入賞者の一覧の区分にそろえる（bjjsame.divisions）
        o = bjjsame.divisions(bout_out, PODIUM, _dt)
        for (k, i), d in o.items():
            _w0.setdefault((k, i), bout_out[k][i][9])   # もとの試合の表（bouts）の区分の書き方
            bout_out[k][i][9] = d
        return len(o)
    _w0 = {}
    _ndv = _samediv()
    _alt = collections.defaultdict(set)   # ローマ字の名前のページ → その試合の日本語の名前（bjjsame.finals の手の行に当てるため。作業5 2026-12-25）
    for _rows in bout_out.values():
        for _r in _rows:
            for _n in (1, 3):
                if _r[_n] in fout and _r[_n + 1] and _jpn(_r[_n + 1]) and not _jpn(fout[_r[_n]][0]):
                    _alt[_r[_n]].add(re.sub(r'[\s　]+', '', _r[_n + 1]))
    if os.environ.get('BJJ_PICKLE'):   # 確かめ用：finals に渡す値を保存して止める（作業5 2026-12-25）
        import pickle
        with open(os.environ['BJJ_PICKLE'], 'wb') as _fp:
            pickle.dump((bout_out, {k: v for k, v in PODIUM.items() if k in ev_ids}, PF, {f: v[0] for f, v in fout.items()},
                         {e['event_id']: e['date'] for e in ev}, set(SPLITID),
                         [(r['name'], r['to']) for r in read_tsv(os.path.join(DATA, 'bjj_same_page.tsv')) if r.get('name') and r.get('to')],
                         [r['name'] for r in read_tsv(os.path.join(DATA, 'split_person.tsv')) if r.get('name')], dict(_alt), _GKT), _fp)
        sys.exit(0)
    _fsame, _fmap = bjjsame.finals(bout_out, {k: v for k, v in PODIUM.items() if k in ev_ids}, PF, {f: v[0] for f, v in fout.items()}, gkey,
                                   {e['event_id']: e['date'] for e in ev}, set(SPLITID),
                                   [(r['name'], r['to']) for r in read_tsv(os.path.join(DATA, 'bjj_same_page.tsv')) if r.get('name') and r.get('to')],
                                   [r['name'] for r in read_tsv(os.path.join(DATA, 'split_person.tsv')) if r.get('name')], alt=_alt)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'bjj_same_manual_skip.tsv'), 'w', encoding='utf-8') as _fo:   # 手の行が当たらなかった理由（作業5 2026-12-25）
        _fo.write('name\tto\treason\tpages\n' + ''.join('\t'.join(map(str, x)) + '\n' for x in bjjsame.MANUAL_LOG))
    _nfskip = 0
    for (k, i, n), f in _fsame.items():
        r = bout_out[k][i]
        if r[n] in SPLITID and f != r[n] and f not in SPLITID:
            # data/split_person.tsv で分けた別の人の試合は、同じ区分の入賞者のページ・所属に付け直さない（大阪国際2024 e08434 第3試合の村田浩一〔パラエストラ和泉〕が
            # 準優勝の村田浩一〔ラグナロク柔術〕の所属で出ていた。gyms.tsv 216179行が効かなかった理由。作業4・作業8 の頼み。作業5 2027-01-01 52回目）
            _nfskip += 1
            continue
        for b in bouts.get(k, []):
            for x in ('1', '2'):
                if b.get(f'fighter{x}') == r[n + 1] and b.get(f'fighter{x}_id') == r[n] and (b.get('weight') or '') == (_w0.get((k, i), r[9]) or ''):
                    b[f'fighter{x}_id'] = f
        r[n] = f
        g = next((p[3] for p in PODIUM[k] if len(p) > 5 and p[5] == f and bjjsame._dk(p[0]) == bjjsame._dk(r[9]) and p[3]), '')
        if g and len(r) > 17:
            r[16 if n == 1 else 17] = GNAME(g.strip())
    print(f'柔術の決勝の入賞者とのつなぎで、split_person.tsv で分けた別の人の試合なので付け直さなかった: {_nfskip}')
    def _merge(mp):   # {消える番号: 残る番号} のとおりに選手ページを1つにする
        for a, b in mp.items():
            PF[b] += PF.pop(a, [])
            OLDID[a][b] += 1
        for c in OLDID.values():
            for a in [x for x in c if x in mp]:
                c[mp[a]] += c.pop(a)
        for ps in PODIUM.values():
            for p in ps:
                if len(p) > 5 and p[5] in mp:
                    p[5] = mp[p[5]]
        for bl in bouts.values():
            for b in bl:
                for n in ('fighter1_id', 'fighter2_id'):
                    if b.get(n) in mp:
                        b[n] = mp[b[n]]
        for rows in bout_out.values():
            for r in rows:
                for n in (1, 3):
                    if r[n] in mp:
                        r[n] = mp[r[n]]
        for a in mp:
            fout.pop(a, None)
    _merge(_fmap)
    _fg.append(_fullgym())
    _ndv += _samediv()
    # ローマ字の名前が同じだけの別の人の試合を、別の選手ページに分ける（bjjsame.strays。作業H 2026-12-16 10回目）。分けたあと、同じジムの同じ読みの選手がいれば下の by_reading がつなぐ
    _sto, _snew = bjjsame.strays(bout_out, PF, {f: v[0] for f, v in fout.items()}, gkey, _dt)
    for f, nm in _snew.items():
        if f not in fout:
            fout[f] = [nm, '', 1]
    for (k, i, n), f in _sto.items():
        r = bout_out[k][i]
        for b in bouts.get(k, []):
            for x in ('1', '2'):
                if b.get(f'fighter{x}') == r[n + 1] and b.get(f'fighter{x}_id') == r[n] and (b.get('weight') or '') == (_w0.get((k, i), r[9]) or ''):
                    b[f'fighter{x}_id'] = f
        _moved.add(r[n])
        r[n] = f
    print(f'ローマ字の名前が同じだけの別の人に付いていた試合を分けた: {len(_sto):,}人分（{len(_snew):,}ページ）')
    # 手で確かめた組（data/bjj_same_page.tsv の name → to）のローマ字の名前が上でまた分けられたときは、まとめ先の名前のページが1つだけなら、そこへ戻す
    # （Hayashi Kohei → 林昂平、RASOU MURAKAMI → 村上樂壮 が、ジムの書き方が違うので別のページに分かれていた。作業4 2026-12-24）
    _man = {norm(r['name']): r['to'].strip() for r in read_tsv(os.path.join(DATA, 'bjj_same_page.tsv')) if r.get('name') and r.get('to')}
    _byn = collections.defaultdict(set)
    for f, v in fout.items():
        _byn[norm(v[0])].add(f)
    _back = {}
    for f, nm in _snew.items():
        t = _man.get(norm(nm))
        c = (({t} if t in fout else _byn.get(norm(t), set())) - {f}) if t else set()   # まとめ先に選手番号を書いた行も（作業4 の受け箱 691。作業5 2027-01-01）
        if len(c) == 1:
            _back[f] = next(iter(c))
    # 「名前@所属」と書いた行（同じ名前の別の人がいるローマ字の名前）は、その所属の試合・入賞だけのページを、まとめ先の名前のページが1つだけならそこへまとめる
    # （Sasaki Takuto@CARPE DIEM KURUME → 佐々木拓斗。キッズの同じ名前の別の人と1ページになっていて、上の分けで大人の分だけのページになったもの。作業5 2026-12-24）
    _manq = collections.defaultdict(list)
    for r in read_tsv(os.path.join(DATA, 'bjj_same_page.tsv')):
        if r.get('name') and r.get('to') and '@' in r['name']:
            _b, _, _g = r['name'].partition('@')
            if gkey(_g):
                _manq[norm(_b)].append((gkey(_g), r['to'].strip()))
    if _manq:
        _pg = collections.defaultdict(set)
        _psz = collections.Counter()   # ページの試合・入賞の数（同じ名前どうしの「名前@所属 → 名前」で、大きいほうを小さいほうへ動かさないため。作業4 2026-12-30）
        for rows in bout_out.values():
            for r in rows:
                for n, g in ((1, 16), (3, 17)):
                    if len(r) > g and r[g] and norm(fout.get(r[n], [''])[0]) in _manq:
                        _pg[r[n]].add(gkey(r[g]))
                        _psz[r[n]] += 1
        for f, v in PF.items():
            if f in fout and norm(fout[f][0]) in _manq:
                _pg[f] |= {gkey(p[4]) for p in v if len(p) > 4 and p[4]}
                _psz[f] += len(v)
        for f, gs in _pg.items():
            if f in _back:
                continue
            for gq, t in _manq[norm(fout[f][0])]:
                if gs and all(any(q in h or h in q for q in gq.split('|') if q) for h in gs):   # 「名前@所属A|所属B」と | で区切れば、どれかの所属に当たればよい（松井崇の MAX柔術と B-CLUB。作業4 2026-12-30）
                    c = ({t} if t in fout else _byn.get(norm(t), set())) - {f}   # まとめ先に選手ページの番号も書ける（同じ名前の別の人のページが3つ以上ある大橋秀幸・山内雄輔 など。作業4 2026-12-30）
                    if len(c) == 1 and not (norm(t) == norm(fout[f][0]) and (_psz[f] > _psz[next(iter(c))] or _back.get(next(iter(c))) == f)):
                        _back[f] = next(iter(c))
                    break
    _merge(_back)
    print(f'手で確かめたローマ字の名前を、分けたあとにまとめ先のページへ戻した: {len(_back)}')
    # ローマ字だけの小さい選手ページ（5件以下）を、同じ読みのローマ字・同じジムの選手のページにつなぐ（bjjsame.by_reading。作業H 2026-12-16 7回目）
    _rmap = bjjsame.by_reading(bout_out, {k: v for k, v in PODIUM.items() if k in ev_ids}, PF, {f: v[0] for f, v in fout.items()}, gkey, _dt, set(SPLITID))
    _merge(_rmap)
    _rmap2 = bjjsame.by_reading(bout_out, {k: v for k, v in PODIUM.items() if k in ev_ids}, PF, {f: v[0] for f, v in fout.items()}, gkey, _dt, set(SPLITID))   # 1回目でまとまって、つなぎ先が1人に決まった人（作業H 12回目）
    _merge(_rmap2)
    print(f'同じ読みのローマ字・同じジムの選手ページを1つにまとめた: {len(_rmap) + len(_rmap2)}')
    # ASJJF・SJJIF の結果で20字で切れた名前（「Dantas Lima Felipe ..」）を、同じ選手のほかの大会の切れていない名前にする（bjjsame.cut_names。作業H 2026-12-16 12回目）
    _cmap, _cful = bjjsame.cut_names(bout_out, {k: v for k, v in PODIUM.items() if k in ev_ids}, PF, {f: v[0] for f, v in fout.items()}, gkey, _dt, set(SPLITID))
    _merge(_cmap)
    for f, nm in _cful.items():
        if f in fout:
            fout[f][0] = nm
    _ncut = 0
    for ps in PODIUM.values():
        for p in ps:
            if len(p) > 5 and (p[2] or '').endswith('..') and p[5] in fout and not fout[p[5]][0].endswith('..'):
                p[2] = fout[p[5]][0]
                _ncut += 1
    print(f'20字で切れた名前を元の名前にした: {len(_cful)}人・まとめたページ {len(_cmap)}・入賞の行 {_ncut:,}件')
    print(f'試合の区分の書き方を入賞者の一覧にそろえた: {_ndv}試合')
    print(f'途中で切れた所属を元の名前にした: 試合 {sum(x[0] for x in _fg):,}人分・入賞 {sum(x[1] for x in _fg)}件')
    print(f'決勝と入賞者の突き合わせ：同じ名前の別のページに付いていた試合 {len(_fsame):,}人分をつなぎ直し、書き方違いの選手ページ {len(_fmap):,}をまとめた')
    # 同じ大会・同じ区分に同じ選手が2回入っている入賞は、上の順位の1つだけにする：公式の一覧が同じ人を2位と3位の両方に書いているもの（3人の区分など）と、
    # 階級の重さの書き方・名字（旧姓）だけが違う二重の行。1位と2位の両方に書いてあるスプラッシュ主催のキッズ大会は2つの区分がまざったものなので残す（作業H 2026-12-16 13回目）
    _n2 = 0
    for k, ps in PODIUM.items():
        if k not in ev_ids or (ev_by_id.get(k) or {}).get('promotion') == 'splash':
            continue
        _bp = collections.defaultdict(list)
        for p in ps:
            if len(p) > 5 and p[5] and str(p[1]).isdigit():
                _bp[(p[5], re.sub(r'(?<=級)（[^）]*\d[^）]*）|\s', '', p[0] or ''))].append(p)
        _rm = set()
        for v in _bp.values():
            if len(v) > 1 and not re.search('団体', v[0][0] or ''):
                v.sort(key=lambda p: (int(p[1]), -len(p[0] or '')))
                _rm |= {id(p) for p in v[1:]}
        if _rm:
            _n2 += len(_rm)
            for p in ps:
                if id(p) in _rm:   # 選手ページの入賞の一覧からも外す
                    i = next((i for i, x in enumerate(PF.get(p[5]) or []) if x[1] == k and x[2] == p[0] and str(x[3]) == str(p[1])), None)
                    if i is not None:
                        PF[p[5]].pop(i)
            ps[:] = [p for p in ps if id(p) not in _rm]
    print(f'同じ大会・同じ区分に同じ選手が2回入っていた入賞を1つにした: {_n2}件')
    # つないだことで分かった同じ試合（記事からの「大宮優」と表からの「Yuu Oomiya」など。同じ2人・同じ区分・同じ回〔片方が空でもよい〕・同じ勝者）は1つにし、
    # 決まり手・時間・所属は書かれている方を残す。同じ区分で2回戦うことのある3人の区分は、回やマットの番号が違うので残る
    _rd = lambda s: re.sub(r'^MAT[\d\-A-Z]*・?', '', s or '')
    _mt = lambda s: (re.match(r'MAT[\d\-A-Z]*', s or '') or [''])[0]
    ndb, _ncore = 0, [0]
    for k, rows in bout_out.items():
        if (ev_by_id.get(k) or {}).get('promotion') not in bjj_set:
            continue
        seen2, keep2, _dead = collections.defaultdict(list), [], set()
        for r in rows:
            w = r[1] if r[5] == 1 else r[3] if r[5] == 2 else ''
            q = (frozenset((r[1], r[3])), re.sub(r'（.*?）|アダルト|\s', '', r[9] or ''))
            d = None
            if r[1] and r[3] and w:
                for o in seen2[q]:
                    if (o[1] if o[5] == 1 else o[3] if o[5] == 2 else '') != w or (o[6] and r[6] and o[6] != r[6] and not o[6].startswith(r[6]) and not r[6].startswith(o[6])):
                        continue
                    x, y = _rd(o[15]), _rd(r[15])
                    # 同じ data/core の表の、試合番号の違う2行は別の試合（3人の区分の「1試合目 A vs B → 決勝 A vs B」の再戦）。まとめない
                    # （作業8 の受け箱 2026-12-31：JBJJF の 10組の決勝が消えていた。作業5 42回目）
                    if id(o) in CORE_ROW and CORE_ROW[id(o)] == CORE_ROW.get(id(r)) and o[0] != r[0]:
                        _ncore[0] += 1
                        continue
                    if (x == y or not x or not y) and (not _mt(o[15]) or not _mt(r[15]) or _mt(o[15]) == _mt(r[15])) and not (_mt(o[15]) and _mt(o[15]) == _mt(r[15]) and o[0] != r[0]):
                        d = o
                        break
            if d is None:
                keep2.append(r)
                seen2[q].append(r)
                continue
            ndb += 1
            _dead.add((str(r[0]), r[2], r[4]))
            if len(r[6] or '') > len(d[6] or ''):
                d[6] = r[6]
            for n in (7, 8, 12, 15):
                if not d[n] and r[n]:
                    d[n] = r[n]
            for n, g in ((1, 16), (3, 17)):
                m = n if r[n] == d[n] else 4 - n
                if not d[g] and r[16 if m == 1 else 17]:
                    d[g] = r[16 if m == 1 else 17]
                if not _jpn(d[n + 1]) and _jpn(r[m + 1]):
                    d[n + 1] = r[m + 1]
        if len(keep2) != len(rows):
            rows[:] = keep2
            bouts[k] = [b for b in bouts[k] if (str(int(b['match_no']) if str(b.get('match_no') or '').isdigit() else 0), b['fighter1'], b['fighter2']) not in _dead]
    print(f'柔術の同じ試合が名前の書き方違いで2つあったもの（1つにした）: {ndb:,}試合')
    print(f'  うち同じ data/core の表の番号の違う2行なのでまとめなかった（3人の区分の再戦など）: {_ncore[0]:,}組')
    for k, bl in bouts.items():   # 大会のもとの試合の表にも同じ番号を付ける（試合の並びは bout_out と同じとは限らないので、名前で合わせる）
        m = {r[n + 1]: r[n] for r in bout_out.get(k, []) for n in (1, 3) if r[n + 1] and not _jpn(r[n + 1])}
        for b in bl:
            for n in ('1', '2'):
                if b.get(f'fighter{n}_id') in _moved and m.get(b.get(f'fighter{n}')):
                    b[f'fighter{n}_id'] = m[b[f'fighter{n}']]
    _used = {r[n] for rows in bout_out.values() for r in rows for n in (1, 3)} | set(PF)
    for f in _moved:
        if f not in _used and f.startswith('n'):
            fout.pop(f, None)
    print(f'柔術の試合のローマ字の選手を日本語名の選手ページにつないだ: 同じ大会の入賞者 {nbl[0]:,}人分・名前と所属 {nbl[1]:,}人分（空になったページ {sum(f not in _used for f in _moved):,}）')
    # bout_ids.tsv の source に「最後まで」と書いた行は、ここ（ローマ字のまとめ・帯の照らし・入賞者とのつなぎのあと）でもう一度その選手ページに付け直す。
    # ASJJF（as…）の試合は前の段で付け直しても、あとの段で戻されることがあった（Sato Takumi のカタナジム・Kikuchi Bruno のマスター黒帯 など。
    # 作業4 の頼み。作業5 2026-12-31 46回目）。付け先のページがもう無いとき（ほかのページにまとめられた）は付け直さずログに出す
    _fin, _finmiss, _fnew = 0, [], [0]
    for r in read_tsv(os.path.join(DATA, 'bout_ids.tsv')):
        if '最後まで' not in (r.get('source') or ''):
            continue
        _fid = r.get('fighter_id') or ''
        _nms = {norm(r.get('name')), norm(r.get('name_to') or r.get('name'))}
        _hit = False
        for row in bout_out.get(r['event_id'], []):
            if str(row[0]) != str(r.get('match_no') or '0'):
                continue
            for n in (1, 3):
                if norm(row[n + 1]) in _nms:
                    _hit = True
                    if _fid not in fout and _fid and '新しいページ' in (r.get('source') or ''):
                        # source に「新しいページ」と書いた行は、まだ無い番号（n…・x… など）の選手ページをここで作る（同じ名前の別の人を分けるため。
                        # 加藤惇 f09589 とセイゴ道場の Katou Atsushi。作業4 の頼み。作業5 2027-01-01 52回目）
                        fout[_fid] = [re.sub(r'[\s　]+', '', r.get('name_to') or r['name']) if re.search(r'[ぁ-んァ-ヶ一-龥]', r.get('name_to') or r['name']) else re.sub(r'\s+', ' ', r.get('name_to') or r['name']), '', 1]
                        fighters.setdefault(_fid, fout[_fid][0])
                        _fnew[0] += 1
                    if _fid not in fout:
                        _finmiss.append(f"{r['event_id']} {r['name']}→{_fid}（ページが無い）")
                    elif row[n] != _fid:
                        _old = row[n]
                        row[n] = _fid
                        _fin += 1
                        if r.get('name_to'):
                            row[n + 1] = r['name_to']
                        if _old and _old.startswith('n') and _old not in PF and not any(_old in (x[1], x[3]) for rows in bout_out.values() for x in rows):
                            fout.pop(_old, None)
        if not _hit:
            _finmiss.append(f"{r['event_id']} {r.get('match_no')} {r['name']}（試合が無い）")
    print(f'bout_ids.tsv の「最後まで・新しいページ」の行で作った選手ページ: {_fnew[0]}')
    print(f'bout_ids.tsv の「最後まで」の行で、最後の段でもう一度付け直した試合: {_fin}・当たらない行: {len(_finmiss)}', ' / '.join(_finmiss[:20]))
    # 入賞を選手番号のページへ付ける手の表（data/podium_ids.tsv：event_id〔空なら日付で探す〕, date, division, name, fighter_id, source）。
    # 所属の空いた入賞・同じ大会に試合の無い入賞は bjj_same_page の「名前@所属」でも当てられないので、行ごとに付け先を書く（外岡真徳の正道会館の全日本・
    # Kikuchi Bruno の ASJJF のマスター黒帯 など。作業4 の受け箱 692。作業5 2027-01-01）。最後の段（ほかのまとめのあと）で付け直す
    _pid, _pidmiss = 0, []
    _pidp = os.path.join(DATA, 'podium_ids.tsv')
    for r in (read_tsv(_pidp) if os.path.exists(_pidp) else []):
        _fid = (r.get('fighter_id') or '').strip()
        _dv = (r.get('division') or '').strip()
        _ks = [r['event_id'].strip()] if (r.get('event_id') or '').strip() else [k for k in PODIUM if k in ev_ids and (ev_by_id.get(k) or {}).get('date') == (r.get('date') or '').strip()]
        _hit = 0
        for k in _ks:
            for p in PODIUM.get(k, []):
                if norm(p[2]) != norm(r.get('name')) or not (p[0] == _dv or norm(p[0]) == norm(div_ja(_dv)) or norm(p[0]) == norm(_dv)):
                    continue
                _hit += 1
                if _fid not in fout and _fid and '新しいページ' in (r.get('source') or ''):   # まだ無い番号のページを作る（bout_ids の「新しいページ」と同じ。作業5 2027-01-01 52回目）
                    fout[_fid] = [fighters.get(_fid) or (re.sub(r'[\s　]+', '', r['name']) if re.search(r'[ぁ-んァ-ヶ一-龥]', r['name']) else re.sub(r'\s+', ' ', r['name'])), '', 1]
                if _fid not in fout:
                    _pidmiss.append(f"{k} {r.get('name')}→{_fid}（ページが無い）")
                    continue
                _old = p[5] if len(p) > 5 else ''
                if _old == _fid:
                    continue
                while len(p) < 5:
                    p.append('')
                p[5:] = [_fid]
                _mv = [x for x in PF.get(_old, []) if x[1] == k and x[2] == p[0] and str(x[3]) == str(p[1])] if _old else []
                if _old:
                    PF[_old] = [x for x in PF.get(_old, []) if x not in _mv]
                    if not PF[_old]:
                        PF.pop(_old, None)
                PF[_fid].extend(_mv or [[(ev_by_id.get(k) or {}).get('date', ''), k, p[0], str(p[1]), GNAME((p[3] or '').strip())]])
                if _old and _old.startswith('n') and _old not in PF and not any(_old in (x[1], x[3]) for rows in bout_out.values() for x in rows):
                    fout.pop(_old, None)
                _pid += 1
        if not _hit:
            _pidmiss.append(f"{r.get('date')} {r.get('division')} {r.get('name')}（入賞が無い）")
    print(f'podium_ids.tsv で入賞を付け直した: {_pid}・当たらない行: {len(_pidmiss)}', ' / '.join(_pidmiss[:20]))
    # 同じ大会・同じ区分・同じ順位・同じ所属に、同じ選手が名前の書き方違い（「Moribe Shinsuke」と「Shinsuke Moribe」など）で2行あるものは1行にする（作業H 2026-12-15）
    ndup = nfillt = nfillb = 0
    for k, ps in PODIUM.items():
        if k not in ev_ids:
            continue
        # 所属が空の入賞は、同じ大会の同じ選手のほかの入賞（階級別と無差別など）に所属が1つだけ書かれていれば、それを入れる（作業H 2026-12-15 4回目）
        _tm = collections.defaultdict(set)
        for p in ps:
            if len(p) > 5 and p[5] and GNAME((p[3] or '').strip()):
                _tm[p[5]].add(p[3].strip())
        # 同じ大会の試合（トーナメント表）に書かれた所属も使い、試合の空いた所属も、同じ大会の入賞・ほかの試合の所属が1つだけなら入れる（作業H 2026-12-16 7回目）
        if (ev_by_id.get(k) or {}).get('promotion') in bjj_set:
            for r in bout_out.get(k, ()):
                for n, g in ((1, 16), (3, 17)):
                    if r[n] and len(r) > g and GNAME((r[g] or '').strip()):
                        _tm[r[n]].add(r[g].strip())
            for r in bout_out.get(k, ()):
                for n, g in ((1, 16), (3, 17)):
                    if r[n] and len(r) > g and not (r[g] or '').strip() and len({gkey(GNAME(x)) for x in _tm.get(r[n], ())}) == 1:
                        r[g] = GNAME(min(_tm[r[n]]))
                        nfillb += 1
        for p in ps:
            if len(p) > 5 and p[5] and not GNAME((p[3] or '').strip()) and len({gkey(GNAME(x)) for x in _tm.get(p[5], ())}) == 1:
                p[3] = min(_tm[p[5]])
                nfillt += 1
                for v in PF[p[5]]:
                    if v[1] == k and v[2] == p[0] and v[3] == str(p[1]) and not v[4]:
                        v[4] = GNAME(p[3])
        seen1, keep1 = {}, []
        for p in ps:
            if len(p) > 5 and p[5]:
                q = (p[0], str(p[1]), p[5])
                _o = seen1.get(q)
                # 所属の書き方が違っても、ローマ字と日本語の名前の組（JHOOD CUP 2023 の「Takasu Shota（The Black Beltmerge）」と「高須将大（パラエストラ千葉）」）か同じ名前なら同じ入賞（作業H 2026-12-15 6回目）。日本語の名前の行を残す
                if _o is not None and (gkey(GNAME((p[3] or '').strip())) == gkey(GNAME((_o[3] or '').strip())) or _jpn(p[2]) != _jpn(_o[2]) or norm(p[2]).lower() == norm(_o[2]).lower()):
                    ndup += 1
                    _x = p
                    if _jpn(p[2]) and not _jpn(_o[2]):
                        _x = list(_o)
                        _o[:] = list(p)
                    v = PF[_x[5]]
                    i = next((i for i in range(len(v) - 1, -1, -1) if v[i][1] == k and v[i][2] == _x[0] and v[i][3] == str(_x[1]) and v[i][4] == GNAME((_x[3] or '').strip())),
                             next((i for i in range(len(v) - 1, -1, -1) if v[i][1] == k and v[i][2] == _x[0] and v[i][3] == str(_x[1])), None))
                    if i is not None:
                        v.pop(i)
                    continue
                seen1.setdefault(q, p)
            keep1.append(p)
        ps[:] = keep1
    print(f'同じ入賞が名前の書き方違いで2行あったもの（1行にした）: {ndup}件、空いた所属を同じ大会のほかの入賞・試合から入れた: 入賞 {nfillt}件・試合 {nfillb}人分')
    for fid, v in PF.items():
        v.sort(reverse=True)
        fout[fid] = fout[fid][:3] + [len(v)]
    print(f'表彰台の選手を選手ページにつないだ: {sum(len(v) for v in PF.values()):,}件（{len(PF):,}人）')
    # 歴代王者（タイトルマッチ・王座決定戦の勝者を、団体と階級ごとに古い順にたどる）
    champs = collections.defaultdict(list)
    bx_rows = []
    for e in sorted(ev, key=lambda x: x['date']):
        for b in bouts[e['event_id']]:
            if b.get('_bx'):
                for c in (b.get('_champ') or '').split(';'):
                    m = re.match(r'(.*):(獲得|防衛)', c)
                    if m:
                        bx_rows.append((m[1], m[2], e, b))
                continue
            lab = b.get('title') or title_of(b.get('weight'))
            if not lab and b.get('champ_holder'):   # 「アトム級・ミネルヴァ・王者決定戦」（title_of は「王者決定戦」を拾わない）
                lab = re.sub(r'\s*\d+回戦$', '', re.sub(r'[・･]', '', b.get('weight') or ''))
            # 王座の名前の頭・間の冠スポンサー（「風間印房presents KNOCK OUT-RED…」「株式会社永和presents DEEP☆KICK-70kg…」「(株式会社ファイティングロードPRESENTS)」）は
            # 王座の名前でないので外す（前からの歴代と別の1本に分かれていた 16本。作業1 の受け箱 565行・作業5 40回目）
            _nopres = lambda x: (re.sub(r'^(?:株式会社|有限会社)\s*', '', re.sub(r'[^\s・級【】（）()]*?\s*presents\s*[:：]?\s*', '', re.sub(
                r'[（(【][^（）()【】]*?presents\s*[）)】]', '', x, flags=re.I), flags=re.I).strip()) or x) if x and re.search(r'presents', x, re.I) else x
            lab = _nopres(lab)
            # 「SBスーパーライト級王座戦」「パンクラス…暫定王座戦」「第2代ZSTフェザー級王者決定戦」「GRACHANライト級暫定王者決定戦」「NJKF王座認定試合」も王座の試合（語の終わりにあるときだけ。
            # 「王者決定戦進出試合」「王座決定リーグ戦」「全沖縄王座決定（トーナメントの各試合）」は入れない。作業5 37回目）
            if not lab or not (re.search(r'タイトルマッチ|王座決定戦|王座統一|防衛戦' + ('|王者決定戦' if b.get('champ_holder') else ''), lab)
                               or re.search(r'(?:王座戦|王者決定戦|王座認定(?:試合|戦)|王座決戦)$', lab.strip()) and not re.search(r'挑戦|リーグ|準決勝|進出', lab)) or re.search(r'挑戦者|トーナメント|前哨戦|ノンタイトル|準々?決勝|ブロック|(?<![0-9０-９])(?:一|二|1|2|１|２)回戦|進出|出場者決定|選考試合', lab) \
                    or re.search(r'ノンタイトル|進出|出場者決定|選考試合', b.get('weight') or ''):   # 「…タイトルマッチ・ISKA世界前哨戦」（HEAT 2015 皇治）は王座の試合なので、階級の欄の「前哨戦」では外さない
                # 「…タイトルマッチ前哨戦」「ノンタイトルマッチ」、王座決定戦の「一回戦Aブロック」「準決勝」（HOOST CUP・MA日本）、
                # 「次期王座決定戦進出査定試合」（INNOVATION）・「王座決定戦・出場者決定戦」（Krush）・「王座決定戦選考試合」（IT'S SHOWTIME JAPAN）は王座の試合でない（作業5 39回目）
                continue   # 「王者決定戦」（DUEL.8 ミネルヴァ アトム級 C-CHAN）は champ_holder の行がある試合だけ（「王者決定戦進出試合」なども多いので。作業5 37回目）
            w = WIN.get(b.get('winner') or '', '')
            # 公式記録は引き分けでも、延長の優勢・規定で王座を得た選手（data/fixes.tsv の field=champ_holder に王座を得た選手の名前と出典）は、
            # その選手を王者として歴代に入れ、相手の欄に「引き分け・王座獲得」と書く（受け箱 462 行。NJKF の梅沢武彦 2021-02-12 ほか。作業5 37回目）
            dnote = ''
            # 決まり手の欄に「（延長戦で大沢が勝者扱い）」のように王座を得た選手が書いてある引き分けも同じ（名前が2人のうち1人だけに当たるとき。作業5 37回目）
            _mh = re.search(r'([^\s（(、・]+?)が(?:勝者扱い|新王者|王座獲得)', b.get('method') or '') if w not in (1, 2) and not b.get('champ_holder') else None
            if _mh:
                _nm = lambda i: re.sub(r'[\s　]', '', b.get(f'fighter{i}') or '')
                _hh = [i for i in (1, 2) if _nm(i) and (_nm(i) in _mh[1] or any(_mh[1].endswith(_nm(i)[:n]) for n in range(2, len(_nm(i)) + 1)))]
                if len(_hh) == 1:
                    b['champ_holder'] = b[f'fighter{_hh[0]}']
            if w not in (1, 2) and b.get('champ_holder') and re.search(r'引き分け|ドロー|draw', (b.get('winner') or '') + (b.get('method') or ''), re.I):
                ch = norm(alias(re.sub(r'\s*[（(]暫定[）)]\s*$', '', b['champ_holder'])))   # 「佐藤嘉洋（暫定）」は暫定王者の認定（作業3 の頼み・作業5 40回目）
                w = next((i for i in (1, 2) if ch and ch in (norm(alias(b.get(f'fighter{i}') or '')), norm(b.get(f'fighter{i}') or ''))), '')
                dnote = '引き分け・王座獲得' if w else ''
            # タイトルマッチ・防衛戦の引き分けは、王者がそのまま防衛したものとして防衛の数に入れる（ボクシングの世界戦と同じ。王座決定戦の引き分けは入れない。作業5 37回目）
            # 正規と暫定の「王座統一戦」の引き分けも、正規の王者の防衛（日本スーパーフェザー級 末吉大 vs 三代大訓 2018-10-06。記事の「4度目の防衛」と数が合う。作業5 38回目）
            if w not in (1, 2) and b.get('winner') == 'draw' and re.search(r'タイトルマッチ|防衛戦|王座統一戦', lab) and not re.search(r'決定戦', lab):
                w, dnote = 1, '\x00draw'
            if w not in (1, 2):
                continue
            # 題が「バンタム級タイトルマッチ」だけで、階級の欄に別の認定団体・世界・インターの王座の名前がある試合（「バンタム級・RISE世界・タイトルマッチ」
            # 「スーパーフェザー級・WMC日本・タイトルマッチ」「フライ級・S1・世界タイトルマッチ」）は、その名前を王座に付ける。付けないと団体の自分の王座の歴代に混ざり、
            # 同じ王者の王座が間にはさまった別の王座で2つに分かれていた（RISE バンタム級 志朗、NJKF フライ級 西田光汰、BOM スーパーフェザー級 梅沢武彦 など 約170試合。作業5 38回目）
            if b.get('weight') and re.fullmatch(r'(?:女子)?[^\s・]*級(?:世界)?(?:タイトルマッチ|王座決定戦)', lab):
                _bp = [x for x in b['weight'].split('・') if '級' not in x and x != '世界' and re.search(
                    r'世界|WMC|WPMF|WBC|S1|ISKA|WKA|WKBA|WPKC|WMF|WMO|UKF|U\.K\.F|ラジャダムナン|ルンピニー|ランシット|インター|イーストアジア|Energy Fight|イノベーション|CMA', x)
                       and not re.search(r'タイトル|決定戦|ルール|ヒジ|回戦|メイン|PRESENTS|kg|^\d+$', x)]
                if _bp:
                    lab = _nopres(''.join(x.strip() for x in _bp)) + lab   # 「WBCムエタイ・インターナショナル」は2つをつなぐ（冠スポンサーは外す）
            interim = '暫定' in lab or bool(re.search(r'[（(]暫定[）)]\s*$', b.get('champ_holder') or ''))
            # 王座の名前に付いた試合の順番・回戦の数・副題（「ダブルメインイベントI」「トリプルメインイベントII」「メインイベント2nd」「セミファイナル」
            # 「…タイトルマッチ5回戦」「…王座決定戦(10回戦)」「~王座統一戦~」）は王座の名前でないので、歴代の分け方からは外す（表に出す題はそのまま。
            # MA日本・NJKF・KOS・W clutch・KODO などで同じ王座が1試合ずつの別の歴代に分かれていた。作業5 45回目）
            _lab0 = re.sub(r'[~〜～][^~〜～]*[~〜～]', '', lab)
            _lab0 = re.sub(r'(?:ダブル|トリプル|W|4大|1部)?(?:メインイベント|セミファイナル)\s*(?:IV|I{1,3}|\d+(?:st|nd|rd|th)?|[１-９])?\s*', '', _lab0)
            _lab0 = re.sub(r'\s*[（(]?\d+回戦[）)]?\s*$', '', _lab0).strip() or lab
            div = re.sub(r'[（(]?(初代|第\d+代|暫定|世界)?(王座決定戦|王者決定戦|タイトルマッチ|王座統一戦|防衛戦|王座戦|王座認定試合|王座認定戦|王座決戦)[）)]?$', '', _lab0).replace('暫定', '').strip() or lab
            div = div if re.search(r'\s[A-Z]王座$', div) else re.sub(r'(?<=\S)王座$', '', div).strip() or div   # 「スーパーバンタム級ジャパンカップ王座」「バンタム級RKS王座」（「ACF D王座」はそのまま）
            div = re.sub(r'(?:初代|第\d+代)\s*', '', div).strip() or div   # 「第2代ZSTウェルター級」「GRACHAN初代ライト級」も同じ王座の歴代に（作業5 37回目）
            row = [e['date'], e['event_id'], b.get(f'fighter{w}_id') or '', b[f'fighter{w}'], b.get(f'fighter{3-w}_id') or '', b[f'fighter{3-w}'], 1 if interim else 0, lab, dnote, b.get('tnote') or '']
            # ボクシングの日本王座・OPBF は、どの表の大会（世界戦の興行 bx… など）でも、同じ王座の1本の歴代にする。
            # 「OPBF東洋太平洋・日本スーパーフライ級」（2つの王座を懸けた試合）は両方の王座の歴代に入れる（2026-04-14 吉田京太郎が獲得 → 12-29 の初防衛が
            # 別の王座の新しい王者として出ていた。世界戦の興行の中の日本王座・OPBF も「boxing_world」の別の歴代になっていた。作業5 2026-12-30 35回目）
            bm = re.fullmatch(r'((?:(?:OPBF東洋太平洋|WBOアジアパシフィック|日本)・?)+)(女子.+級|.+級)', div) if e['promotion'].startswith('boxing') and '世界' not in div else None
            if bm and re.search(r'日本|OPBF', bm[1]):
                for org, pk in (('日本', 'boxing_japan'), ('OPBF東洋太平洋', 'boxing_opbf')):
                    if org in bm[1]:
                        champs[(pk, org + bm[2])].append(row)
                continue
            # PFL の大会で懸けた Bellator の王座（2024年 PFL vs Bellator）は Bellator の歴代に（作業5 2026-12-30 35回目）
            kd = kick_div(e['promotion'], div, e['date'], b.get('weight') or '')
            # ほかの団体の大会で懸けた、団体の名前の付いた王座（DEEP JEWELS の王座を DEEP の大会で、修斗の世界王座を VTJ・海外の大会で、
            # NKB・J-NETWORK・INNOVATION・NJKF・REBELS の王座をほかの団体との合同の大会で）は、その団体の歴代に（作業5 2026-12-30 35回目）
            own = next((k for rx, k in _BELT_OWNER if re.search(rx, kd[1])), None)
            champs[kick_div(own, kd[1], e['date']) if own and own != kd[0] else kd].append(row)
            _ROWRULE[id(row)] = b.get('rule') or ''
    # MMA の王座とキック・グラップリングなどの王座の両方がある団体（GLADIATOR・ACF・HEAT・TRIBELATE・IMPACT ほか）で、階級の欄に競技の名前が無く
    # 同じ「ウェルター級」の歴代にまざっていた MMA 以外の王座は、「ウェルター級（グラップリング）」のように競技の名前を付けて分ける（作業5 39回目）
    _rcl = lambda rr: 'MMA' if rr in ('', 'アマチュア（MMA）') else {'空手（フルコンタクト）': '空手', '空道・その他': '空道ほか', 'アマチュア（立ち技）': 'キック'}.get(rr, rr)
    _pkr = collections.defaultdict(collections.Counter)
    for (pk, dv), rows in champs.items():
        for r in rows:
            if id(r) in _ROWRULE:
                _pkr[pk][_rcl(_ROWRULE[id(r)])] += 1
    _nrs = 0
    for (pk, dv) in list(champs):
        if len(_pkr.get(pk) or ()) < 2:
            continue
        # いちばん多い競技はそのまま、ほかの競技の王座に名前を付ける。MMA の王座が全体の4分の1以上あれば MMA をそのまま（GLADIATOR・HEAT）
        major = 'MMA' if _pkr[pk]['MMA'] >= max(3, sum(_pkr[pk].values()) / 4) else _pkr[pk].most_common(1)[0][0]
        keep, move = [], collections.defaultdict(list)
        for r in champs[(pk, dv)]:
            rc = _rcl(_ROWRULE.get(id(r), ''))
            if rc == major or id(r) not in _ROWRULE or re.search(r'キック|KICK|Kick|ムエタイ|グラップリング|空手|ボクシング|柔術|MMA|総合|[(（]', dv):
                keep.append(r)
            else:
                move[dv + '（' + rc + '）'].append(r)
        for nd, rows in move.items():
            champs[(pk, nd)] = sorted(champs.get((pk, nd), []) + rows, key=lambda r: r[0])
            _nrs += len(rows)
        if move:
            if keep:
                champs[(pk, dv)] = keep
            else:
                del champs[(pk, dv)]
    print('MMA とほかの競技の王座がまざっていた歴代を競技で分けた王者:', _nrs)
    # キックの認定団体の王座（WPMF日本・WMC日本・WBCムエタイ日本・ラジャダムナン認定・全日本キック など）は、興行の団体が違っても1本の歴代に
    # （決め事(u)。表は作業3 の data/team/work/kick_title_bodies.tsv：今の鍵〔団体, 階級名〕→ まとめた後の階級名。まとめた歴代の団体は、
    # その王座の試合がいちばん多い団体〔同じ数なら名前の順〕。作業5 36回目）
    _ktb = os.path.join(DATA, 'team', 'work', 'kick_title_bodies.tsv')
    if os.path.exists(_ktb):
        with open(_ktb, encoding='utf-8') as fp:
            _kr = [r for r in csv.reader((l for l in fp if not l.startswith('#')), delimiter='\t') if len(r) >= 8 and r[7].startswith('まとめる')]
        _to = {(r[1], r[0]): r[3] for r in _kr if r[3]}
        _bodyof = {r[3]: r[2] for r in _kr if r[3]}
        _cnt = collections.Counter()
        for (pk, dv), rows in champs.items():
            if (pk, dv) in _to:
                _cnt[(_to[(pk, dv)], pk)] += len(rows)
        _home = {}
        for (m, pk), n in sorted(_cnt.items(), key=lambda kv: (-kv[1], kv[0][1])):
            _home.setdefault(m, pk)
        _nk = 0
        for key in [k for k in champs if k in _to and _to[k] in _home]:
            # 歴代の見出しは認定団体の名前で（決め事(aa)。鍵は KICK_BODY_KEY、表示名は promotions.tsv。大会の一覧・団体のページには出さない。作業5 39回目）
            nk = (KICK_BODY_KEY.get(_bodyof.get(_to[key]), _home[_to[key]]), _to[key])
            if nk != key:
                champs[nk] = sorted(champs.pop(key) + champs.get(nk, []), key=lambda r: r[0])
                _nk += 1
        print('キックの認定団体の王座を1本の歴代にまとめた（kick_title_bodies.tsv）:', _nk, '本 →', len(_home), '本')
    # 表（kick_title_bodies.tsv）に無い、1つの興行の団体だけに出る認定団体の王座も、階級名が「階級＋認定団体」「認定団体＋階級」だけのものは
    # その認定団体の見出しの歴代に（bom の「WMC日本ウェルター級」、njkf の「ウェルター級WBCムエタイ日本」など。決め事(aa)。作業5 39回目）
    _bre = '|'.join(re.escape(b) for b in sorted(KICK_BODY_KEY, key=len, reverse=True))
    _nb = 0
    for (pk, dv) in sorted(champs):
        m = re.fullmatch(rf'((?:女子)?(?:スーパー・?|ジュニア|ライト)?[ァ-ヶー]+級)({_bre})', dv) or re.fullmatch(rf'({_bre})((?:女子)?(?:スーパー・?|ジュニア|ライト)?[ァ-ヶー]+級)', dv)
        if not m:
            continue
        body, cls = (m[2], m[1]) if m[2] in KICK_BODY_KEY else (m[1], m[2])
        nk = (KICK_BODY_KEY[body], body + cls)
        if nk != (pk, dv):
            champs[nk] = sorted(champs.pop((pk, dv)) + champs.get(nk, []), key=lambda r: r[0])
            _nb += 1
    print('認定団体の王座を認定団体の見出しの歴代に移した（表に無い分）:', _nb)
    # 同じ団体の同じ王座が「アトム級ミネルヴァ」と「ミネルヴァアトム級」、「フェザー級SB日本」と「SB日本フェザー級」のように
    # 階級と王座の名前の順だけ違う2本（kick_title_bodies.tsv でまとめた後も）に分かれていたものを、両方あるときだけ「王座の名前＋階級」の1本にする（作業5 37回目）
    _nsw = 0
    for (pk, dv) in list(champs):
        m = re.fullmatch(r'((?:女子)?(?:スーパー・?)?[ァ-ヶー]+級)\s*([^\s級\d]{2,20})', dv)
        if m and (pk, m[2] + m[1]) in champs and (pk, dv) in champs:
            nk = (pk, m[2] + m[1])
            champs[nk] = sorted(champs.pop((pk, dv)) + champs[nk], key=lambda r: r[0])
            _nsw += 1
    print('階級と王座の名前の順だけ違う歴代王者を1本にした:', _nsw)
    champ_out = []
    bxline = collections.defaultdict(list)   # ボクシング：団体と階級ごとの日本の世界王者（相手の国の王者は、日本の選手と戦った試合しか無いので出さない）
    for (pr, div), rows in champs.items():
        line = []; cur = None; curi = None
        for r in rows:
            if r[8] == '\x00draw':   # 引き分けの防衛戦：今の王者が2人のどちらかなら防衛に数える。そうでなければ何もしない
                if cur and not r[6] and (cur['f'] and cur['f'] in (r[2], r[4]) or norm(cur['n']) in (norm(r[3]), norm(r[5]))):
                    cur['def'] += 1
                continue
            if r[6]:   # 暫定王者はその行だけ記す
                # 同じ暫定王者が続けて暫定王座を守った試合（「暫定タイトルマッチ」の防衛）は、その暫定王者の防衛に数える
                # （日本スーパーウェルター級 クレイジー・キム 2003〜2006 の暫定の防衛 6 が別々の暫定王者として6行に出ていた。「暫定王座決定戦」で取り直したのは別の行。作業5 38回目）
                if curi and (norm(curi['n']) == norm(r[3]) or curi['f'] and curi['f'] == r[2]) and not re.search(r'(?:王座|王者)決定戦', r[7] or ''):
                    curi['def'] += 1; continue
                curi = {'d': r[0], 'e': r[1], 'f': r[2], 'n': r[3], 'o': r[5], 'i': 1, 'def': 0, 'x': r[8]}; line.append(curi); continue
            # 改名した王者の防衛（DEEP メガトン級 どすこい羅頭魔勢→レヴァン・ラズマゼ）も、選手ページが同じなら防衛に数える（作業8 2026-12-27）
            # ただし同じ選手でも、別の日の「王座決定戦」「王者決定戦」で勝ったのは返上・剥奪のあとに取り直した新しい戴冠（防衛ではない）。
            # OPBF の歴代は日本の選手の出た試合だけなので、間の外国の王者が無くて同じ選手が続くことがある（淵上誠 OPBF ミドル級 2011・2012、清田祐三 2013 など。作業5 38回目）
            if cur and (norm(cur['n']) == norm(r[3]) or cur['f'] and cur['f'] == r[2]) and not (re.search(r'(?:王座|王者)決定戦', r[7] or '') and r[0] != cur['d'] and '防衛' not in (r[9] if len(r) > 9 else '')):   # 備考に「防衛」とあれば防衛（寺地拳四朗 2016-08-07 日本・OPBF）
                cur['def'] += 1; continue
            cur = {'d': r[0], 'e': r[1], 'f': r[2], 'n': r[3], 'o': r[5], 'i': 0, 'def': 0, 'x': r[8]}; line.append(cur); curi = None   # 正規の王者が替われば暫定は終わり
        if line:   # 引き分けの防衛戦の行だけで王者のいない歴代は出さない（作業5 37回目）
            champ_out.append([pr, div, [[c['d'], c['e'], c['f'], c['n'], c['o'], c['i'], c['def']] + ([c['x']] if c.get('x') else []) for c in line]])
    bxcur = {}
    for org, act, e, b in bx_rows:
        m = re.match(r'[A-Z・]*(女子)?世界(.+?級)(暫定)?', b['_bx'])
        div = f"{org}{m[1] or ''}世界{m[2]}"
        w = WIN.get(b.get('winner') or '', '')
        cur = bxcur.get(div)
        if w in (1, 2) and str(w) in b['_jp']:
            f = b.get(f'fighter{w}_id') or ''
            if act == '防衛' and cur and cur['f'] == f:
                cur['def'] += 1
            elif act == '獲得':
                bxcur[div] = cur = {'d': e['date'], 'e': e['event_id'], 'f': f, 'n': b[f'fighter{w}'], 'o': b[f'fighter{3-w}'], 'i': 1 if m[3] else 0, 'def': 0}
                bxline[div].append(cur)
        elif b.get('winner') == 'draw' and cur and act == '防衛' and cur['f'] in (b.get('fighter1_id'), b.get('fighter2_id')):
            cur['def'] += 1
        elif w in (1, 2) and act == '獲得':
            bxcur.pop(div, None)
    BXD = 'ヘビー クルーザー ライトヘビー スーパーミドル ミドル スーパーウェルター ウェルター スーパーライト ライト スーパーフェザー フェザー スーパーバンタム バンタム スーパーフライ フライ ライトフライ ミニマム アトム'.split()
    champ_bx = [['boxing_world', div, [[c['d'], c['e'], c['f'], c['n'], c['o'], c['i'], c['def']] for c in line]] for div, line in bxline.items()]
    champ_bx.sort(key=lambda x: ('女子' in x[1], -BXD.index(re.search(r'世界(.+)級', x[1])[1]), x[1]))
    champ_out.sort(key=lambda x: (x[0], x[1]))
    champ_out += champ_bx
    write_json('champs.json', champ_out)
    meta = {'built': site['built'], 'plabel': {p: pname(promos, p) for p in {e['promotion'] for e in ev} | {c[0] for c in champ_out}},
            'listed': [p for p, r in promos.items() if r.get('main')],
            'world': site.get('world_promotions') or [], 'grappling': site.get('grappling_promotions') or [], 'bjj': site.get('bjj_promotions') or [], 'standup': site.get('standup_promotions') or [], 'amateur': site.get('amateur_promotions') or [], 'first': site.get('first_promotions') or []}
    # 団体戦のチームとメンバー（data/teams.tsv）
    teams = collections.defaultdict(list)
    by_dn = {}
    for e in ev:
        by_dn.setdefault((e['date'], methods.event_name(e.get('name_full') or e['name'])), e['event_id'])
        by_dn.setdefault(('', methods.event_name(e.get('name_full') or e['name'])), e['event_id'])
    for r in read_tsv(os.path.join(DATA, 'teams.tsv')) + read_tsv(os.path.join(DATA, 'auto', 'amaqui', 'teams.tsv')):
        nm = methods.event_name(r.get('event_name_ja'))
        eid = by_dn.get((r.get('date', ''), nm)) or by_dn.get(('', nm))
        if eid:
            teams[eid].append([r.get('team', ''), r.get('members', ''), r.get('result', '')])
    meta['teams'] = teams
    # 中止になった試合（data/cancelled_bouts.tsv：event_id, fighter1, fighter2, weight, note, source）。大会のページに訂正線で出す。
    # 戦績には数えない（ユーザーの指示 2027-01-01「中止になったよ。訂正線でいい」超RIZIN.6 の朝倉未来 vs ルイス・グスタボ）
    _evids = {e0['event_id'] for e0 in ev}
    _bypd = {}
    for e0 in ev:
        _bypd.setdefault((e0.get('promotion'), e0.get('date')), e0['event_id'])
    _apd = {r['event_id']: (r.get('promotion'), r.get('date')) for r in read_tsv(os.path.join(DATA, 'auto', 'events.tsv'))}
    CX = collections.defaultdict(list)
    for r in read_tsv(os.path.join(DATA, 'cancelled_bouts.tsv')):
        eid = (r.get('event_id') or '').strip()
        if eid not in _evids:
            eid = _bypd.get(_apd.get(eid), '')
        if eid and r.get('fighter1') and r.get('fighter2'):
            CX[eid].append([r['fighter1'].strip(), r['fighter2'].strip(), (r.get('weight') or '').strip(), (r.get('note') or '').strip()])
    meta['cx'] = CX
    print(f'中止の試合（訂正線で出す）: {sum(len(v) for v in CX.values())}')
    upcoming = []
    up_path = os.path.join(DATA, 'upcoming.json')
    if os.path.exists(up_path):
        today = site['built']
        upcoming = [u for u in json.load(open(up_path, encoding='utf-8')) if (u.get('d') or '') >= today]
        for u in upcoming:
            u['n'] = methods.event_name(u.get('n'))   # 「X X I V Copa Dumau」などの崩れた書き方（119回目）
            u['n'] = strip_sponsor(u.get('n') or '')
            # Lemino修斗は 2027年1月22日の大会から「THE ACE」に名前が変わる（管理者の指示 2026-12-16。ゴング格闘技 gonkaku.jp/articles/25712：
            # 「NTTドコモ presents THE ACE.1」2027年1月22日・後楽園ホール）。番号は出典で確かめられた THE ACE.1 だけ付ける
            if 'Lemino修斗' in u['n'] and (u.get('d') or '') >= '2027-01-22':
                u['n'] = 'THE ACE.1' if u.get('d') == '2027-01-22' else 'THE ACE'
                u['p'] = 'THE ACE'
                if u.get('d') == '2027-01-22':
                    u['v'] = '後楽園ホール（東京）'
                u.setdefault('src', []).append('https://gonkaku.jp/articles/25712')
        # 取り込みが THE ACE を団体「THE ACE」として読むようになった（作業5 2027-01-02 58回目）。前の回の Lemino修斗 の行が残っていても、同じ日の THE ACE の行があれば二重にしない
        _ace = collections.Counter(u.get('d') for u in upcoming if u.get('p') == 'THE ACE')
        upcoming = [u for u in upcoming if not (u.get('p') == 'THE ACE' and _ace[u.get('d')] > 1 and 'articles/25712' in ' '.join(u.get('src') or []) and not u.get('c'))]
        # data/cancelled_bouts.tsv の中止の試合は、今後の予定（upcoming）のカードにも【中止】を付ける（cancel_upcoming。作業5 2027-01-01 53回目）
        _evd = {e0['event_id']: e0.get('date') or '' for e0 in ev}
        _evd.update({k0: v0[1] for k0, v0 in _apd.items() if k0 not in _evd and v0[1]})
        _ncx = cancel_upcoming(upcoming, read_tsv(os.path.join(DATA, 'cancelled_bouts.tsv')), _evd)
        print(f'今後の予定のカードに data/cancelled_bouts.tsv で【中止】を付けた: {_ncx}')
    write_json('events.json', ev_list)
    _nfree = 0
    for _rows in bout_out.values():   # 所属の「フリー」「無所属」を空にする（gym_show。作業5 2026-12-26）
        for r in _rows:
            for _j in (16, 17):
                if len(r) > _j and r[_j] and not gym_show(r[_j]):
                    r[_j] = ''
                    _nfree += 1
    print(f'所属の「フリー」「無所属」を空にした（試合ごと）: {_nfree}')
    # 英語のまま残った決まり手（海外の記録サイトの大会の「一本（Bulldog Choke）」「DQ (Illegal Elbow)」など。tidy のあとに入るもの）を、書き出す直前にもう一度そろえる（作業5 2026-12-26）
    for _rows in bout_out.values():
        for r in _rows:
            # 全体が1つのかっこの決まり手「（レフェリーストップ 肩固め）」・アマ修斗の表の字の残り「TKO（s  パンチ）」・かっこの中の2つ以上の空白も（作業5 2027-01-01）
            if len(r) > 6 and r[6] and (re.search(r'[A-Za-z]{4,}', str(r[6])) or re.match(r'^[（(]|^(?:T)?KO（s\s', str(r[6])) or re.search(r'（[^（）]*\S\s{2,}\S', str(r[6]))):
                r[6] = methods.tidy(r[6])
            # 決まり手の頭の「ドロー」は、サイトのほかの試合と同じ「引き分け（…）」に（「ドロー 判定1-1 (30:29 29:30 30:30)」「ドロー レフェリー判定」など 9試合。作業5 2027-01-01 53回目）
            if len(r) > 6 and r[5] == 'd' and str(r[6] or '').startswith('ドロー'):
                _dr = re.sub(r'^ドロー\s*', '', str(r[6])).strip()
                r[6] = '引き分け' + (_dr if _dr.startswith('（') else f'（{_dr}）' if _dr else '')
            # 引き分けの「負傷判定ドロー」（海外の大会 3試合）→ ほかの 66試合と同じ「引き分け（負傷判定）」、Krush の「引き分け（負傷判定0-0 20:20/20:20/19:19）」→「引き分け（負傷判定0-0・20-20・20-20・19-19）」（作業5 2027-01-02 61回目）
            if len(r) > 6 and r[5] == 'd' and r[6]:
                r[6] = methods.draw_shape(r[6])
            if len(r) > 6 and r[6] and '(' in str(r[6]):
                r[6] = methods.paren_shape(r[6])   # 決まり手の半角かっこを全角に（作業5 2027-01-02 61回目）
            if len(r) > 6 and r[6] and re.search(r'[０-９]', str(r[6])):
                r[6] = str(r[6]).translate(str.maketrans('０１２３４５６７８９', '0123456789'))   # 「KO（３ノックダウン）」「ポイント２-０」の全角の数字（4試合。作業5 61回目）
            # 判定の票の数は勝った選手の側を先に（「延長判定0-3」「延長判定（1-2 10:9/9:10/9:10）」→「延長判定3-0」「延長判定（2-1 …）」。Krush・RISE 約75試合。
            # 前の段の並べ替えは「判定x-y」の形だけで、かっこで始まる形と後から入った決まり手に効いていなかった。出典のまま残す「表記」の書いたものは触らない。作業5 2026-12-26）
            if len(r) > 6 and r[5] in (1, 2, '1', '2') and r[6] and '表記' not in str(r[6]):
                _x = re.match(r'^((?:延長|再延長|負傷|本戦)?判定)([（(]?)\s*(\d)\s*[-－]\s*(\d)(?=[\s/／）)]|（本戦|$)', str(r[6]))   # 「延長判定0-3（本戦1-1）」も（作業5 2027-01-02）
                if _x and int(_x[3]) < int(_x[4]):
                    r[6] = f'{_x[1]}{_x[2]}{_x[4]}-{_x[3]}' + str(r[6])[_x.end():]
                r[6] = methods.winner_first_scores(str(r[6]))
                # 柔術の「ポイント2-4」（勝者がいて、負けた側の数が先）も勝った側を先に。ポイントの勝ちは勝者の数が多い。アドバンテージが続く形は両方の組を一緒に入れ替える
                # （JJFJ の表の写し・シュートボクシングのアマなどの 約570試合が選手の並びの順で、ほかの大会の「勝者が先」と混ざっていた。作業8 2027-01-01）
                _pt = re.fullmatch(r'ポイント(\d+)-(\d+)(?:([・ ])アドバンテージ( ?)(\d+)-(\d+))?(（延長）)?', str(r[6]))
                if _pt and int(_pt[1]) < int(_pt[2]) and len(r) > 11 and r[11] in ('柔術', 'グラップリング'):   # アマ修斗の昔の MMA の「ポイント」は触らない
                    r[6] = f'ポイント{_pt[2]}-{_pt[1]}' + (f'{_pt[3]}アドバンテージ{_pt[4]}{_pt[6]}-{_pt[5]}' if _pt[5] else '') + (_pt[7] or '')
                # 判定の採点の書き方の揺れ（「判定3-0 (30-28,30-29,30-27)」「延長判定（2-1 10:9/9:10/10:9）」「判定3-0 ※三者共に10-8」など 約200試合）を
                # ほかの試合と同じ「判定3-0（30-28・30-29・30-27）」に。勝者のいる試合だけ（作業5 2027-01-01 55回目。methods.judge_shape）
                r[6] = methods.judge_shape(r[6])
    write_json('bouts.json', bout_out)
    # 画面を速くするため、試合の記録を分けて書く（管理者の指示 2026-12-11「ページの記録の読み込みも遅い」）
    #   data/b/<年>.json … その年の大会の全試合（大会のページで使う）
    #   data/fb/<xx>.json … 選手ごとの試合（選手のページで使う。xx は選手番号から作る2桁の16進数。app.js の fbKey と同じ計算）
    #   data/mb.json … 大会ごとのメイン・セミ・タイトル戦の要点（トップ・大会一覧・団体ページで使う）
    def fb_key(fid):
        h = 0
        for ch in fid:
            h = (h * 31 + ord(ch)) & 0xffffffff
        return '%02x' % (h % 256)
    ev_date = {e['event_id']: e['date'] for e in ev}
    for sub in ('b', 'fb'):
        d0 = os.path.join(OUT, 'data', sub)
        if os.path.isdir(d0):
            shutil.rmtree(d0)
        os.makedirs(d0)
    by_year = collections.defaultdict(dict)
    by_fb = collections.defaultdict(lambda: collections.defaultdict(list))
    MBO = {}
    BJJP = set(site.get('bjj_promotions') or [])
    ev_promo = {e['event_id']: e['promotion'] for e in ev}
    for eid, rows in bout_out.items():
        by_year[(ev_date.get(eid) or 'x')[:4]][eid] = rows
        for i, r in enumerate(rows):
            seen0 = set()
            for side, fi, ti in ((1, 1, 18), (2, 3, 19)):
                for f0 in [r[fi]] + (r[ti] if len(r) > ti else []):
                    if f0 and (f0, side) not in seen0:
                        seen0.add((f0, side))
                        by_fb[fb_key(f0)][f0].append([eid, i, side, r])
        if rows and ev_promo.get(eid) not in BJJP:
            pool = [r for r in rows if not r[11]] or rows
            pool = [r for _, r in sorted(enumerate(pool), key=lambda x: ((x[1][0] or 0), x[0]))]
            m = pool[-1]; se = pool[-2] if len(pool) > 2 else None
            t = [r for r in pool if r is not m and r is not se and r[13] and re.search(r'タイトル|王座', r[13])]
            pick = lambda r: [r[2], r[4], r[5], r[6], r[13], r[10]] if r else None
            MBO[eid] = [pick(m), pick(se), pick(t[-1] if t else None), pick(rows[-1])]
    for y, d in by_year.items():
        with open(os.path.join(OUT, 'data', 'b', f'{y}.json'), 'w', encoding='utf-8') as fp:
            json.dump(d, fp, ensure_ascii=False, separators=(',', ':'))
    for k, d in by_fb.items():
        with open(os.path.join(OUT, 'data', 'fb', f'{k}.json'), 'w', encoding='utf-8') as fp:
            json.dump(d, fp, ensure_ascii=False, separators=(',', ':'))
    write_json('mb.json', MBO)
    # 選手ごとの試合の数（検索の並び・選手一覧で使う）：fighters.json の [4]=全試合、[5]=柔術・グラップリング以外の試合
    FCNT = collections.Counter(); FCNTNB = collections.Counter()
    for k, d in by_fb.items():
        for f0, L in d.items():
            FCNT[f0] = len(L)
            FCNTNB[f0] = sum(1 for x in L if x[3][11] not in ('柔術', 'グラップリング'))
    # 選手のほかの競技の試合（data/other_bouts.tsv：fighter_id, date, event, opponent, result(勝/敗/分/無効), method, round, time, rule, source_url）
    other = collections.defaultdict(list)
    for r in read_tsv(os.path.join(DATA, 'other_bouts.tsv')):
        other[MERGED.get(r['fighter_id'], r['fighter_id'])].append([r.get('date', ''), r.get('event', ''), r.get('opponent', ''), r.get('result', ''), r.get('method', ''), r.get('round', ''), r.get('time', ''), r.get('rule', ''), r.get('source_url', '')])
    meta['other'] = {k: sorted(v, reverse=True) for k, v in other.items() if k in fout}
    # 選手名鑑（FIGHT BASE・Mニュース）の選手と結びつけ、英字の名前の選手に日本語の名前、日本語の名前の選手に英語表記を足す（profiles.py）
    global PRO
    PRO = profiles.match(ev, bouts, fout, alias)
    JP = re.compile(r'[ぁ-んァ-ヶ一-龥]')
    for fid, r in PRO.items():
        ja, en = r['p'].get('ja') or '', r['p'].get('en') or ''
        cur = fout[fid][0]
        if not JP.search(cur) and JP.search(ja):
            fout[fid][0], fout[fid][1] = re.sub(r'\s+', '', ja), cur
        elif JP.search(cur) and en and not JP.search(en):
            fout[fid][1] = en
    print(f'選手名鑑と結びついた選手: {len(PRO)}')
    # 大会の試合では日本語の名前に直してあるのに、選手ページの名前だけがローマ字のままの選手（data/bout_ids.tsv の name_to で直した「Hajime Sakurada」→櫻田元 など）は、
    # その選手の全部の試合の名前が日本語のとき、いちばん多い書き方をページの名前にする（作業6 2026-12-22）
    nja = 0
    for d in by_fb.values():
        for fid, L in d.items():
            if fid not in fout or JP.search(fout[fid][0] or ''):
                continue
            c = collections.Counter(re.sub(r'[\s　]+', '', (x[3][2] if x[3][1] == fid else x[3][4] if x[3][3] == fid else '') or '') for x in L)
            c.pop('', None)
            if c and all(JP.search(n) for n in c):
                fout[fid][0], fout[fid][1] = c.most_common(1)[0][0], fout[fid][1] or fout[fid][0]
                nja += 1
    print(f'試合の名前に合わせて、選手ページのローマ字の名前を日本語にした: {nja}')
    # 上の続き：試合の名前に海外の記録の英字（「Toru Nakamura」など）が少し残っているだけで、ページの名前が英字のままの選手
    # （中村亨 27試合・Toru Nakamura 1試合 など）は、日本語の名前の試合のほうが多く、ページの名前が「名 姓」の英字（リングネームの大文字・記号の入った名前は除く）なら、
    # いちばん多い日本語の書き方をページの名前にする（試合の表記は変えない。作業10 2026-12-31）
    nja2 = 0
    _cnt = collections.defaultdict(collections.Counter)
    _cntb = collections.defaultdict(collections.Counter)
    for d in by_fb.values():
        for fid, L in d.items():
            if fid not in fout or JP.search(fout[fid][0] or '') or not re.fullmatch(r"[A-Z][a-z]+(?: [A-Z][a-z]+)+", fout[fid][0] or ''):
                continue
            for x in L:
                n = re.sub(r'[\s　]+', '', (x[3][2] if x[3][1] == fid else x[3][4] if x[3][3] == fid else '') or '')
                if n:
                    _cnt[fid][n] += 1
                    # 柔術の大会で所属のある試合だけ、下でつなぐ表の名前を日本語の側に数える（同じ英字の総合の試合〔P4P の Masayuki Maeda など〕は数えない）
                    if not JP.search(n) and ev_promo.get(x[0]) in BJJP and ((x[3][16] if x[3][1] == fid else x[3][17]) if len(x[3]) > 17 else ''):
                        _cntb[fid][n] += 1
    # つなぐ表（data/en_links.tsv）でそのページの日本語の名前につながるローマ字の試合の名前（トーナメント表の「Matsuura Masakazu」→松浦將和 など）は日本語の名前の側に数える（作業10 2026-12-31 29回目）
    _enr = collections.defaultdict(set)
    for (_p, _n, _t), _j in ENJA.items():
        if _n and _j and JP.search(_j):
            _enr[re.sub(r'\s+', '', _n).lower()].add(re.sub(r'[\s　]+', '', _j))
    for fid, c in _cnt.items():
        _jn = {n for n in c if JP.search(n)}
        j = sum(v for n, v in c.items() if JP.search(n)) + sum(v for n, v in _cntb[fid].items() if _enr.get(n.lower(), set()) & _jn)
        if j > sum(c.values()) - j:
            fout[fid][0], fout[fid][1] = max((n for n in c if JP.search(n)), key=lambda n: c[n]), fout[fid][1] or fout[fid][0]
            nja2 += 1
    print(f'日本語の名前の試合のほうが多いのに英字のままだった選手ページの名前を日本語にした: {nja2}')
    # 入賞の無い試合のローマ字の選手で、つなぐ表（data/en_links.tsv：名前と所属で確かめた組）が1つの日本語名に決まるのに、その日本語名の選手ページがサイトに無かった
    # （入賞もローマ字のページにまとまった「Gomes Heitor」→ヘイトール・ゴメス など）は、ページの名前がその英字の名前のままで、つなぐ表で当たった試合がそのページの試合の半分以上
    # （ほかの名前・所属の試合が多くない）なら、ページの名前だけをその日本語名にする（試合の表記は変えない。作業10 2026-12-31 29回目）
    nja3 = 0
    _pn = collections.defaultdict(collections.Counter)
    for f0, c in ENL_PAGENAME.items():
        _pn[MERGED.get(f0, f0)].update(c)
    _tot = collections.Counter()   # そのページの、ページの名前と同じ英字の名前の試合の数
    for d in by_fb.values():
        for fid, L in d.items():
            if fid in _pn and fid in fout:
                _pk = set(_enk(fout[fid][0]).split())
                _tot[fid] += sum(1 for x in L if (lambda e: e and set(e.split()) <= _pk)(_enk(x[3][2] if x[3][1] == fid else x[3][4] if x[3][3] == fid else '')))
    _names = {re.sub(r'[\s　・･]', '', v[0]) for v in fout.values() if v and v[0]}
    for fid, c in _pn.items():
        if fid not in fout or JP.search(fout[fid][0] or ''):
            continue
        js = {re.sub(r'[・･]', '', j) for j, _ in c}   # 「ヘイトール・ゴメス」「ヘイトールゴメス」は同じ名前
        if len(js) != 1:
            continue
        _pk = set(_enk(fout[fid][0]).split())   # ページの名前の語が試合の名前の語を全部含む（「David Lamar Harris」と「Harris David」）
        _ok = lambda e: len(e.split()) >= 2 and set(e.split()) <= _pk
        j = max((j for j, e in c if _ok(e)), key=lambda j: (sum(v for (j2, e), v in c.items() if j2 == j and _ok(e)), '・' in j), default=None)
        if not j or re.sub(r'[・･]', '', j) in _names:
            continue
        if sum(v for (_, e), v in c.items() if _ok(e)) * 2 < _tot.get(fid, 0):
            continue
        fout[fid][0], fout[fid][1] = j, fout[fid][1] or fout[fid][0]
        _names.add(re.sub(r'[・･]', '', j))
        nja3 += 1
    print(f'つなぐ表で日本語名に決まるのに、その名前のページが無く英字のままだった選手ページの名前を日本語にした: {nja3}')
    nsp = space_names(fout)
    print(f'日本語の選手ページの名前の姓と名のあいだの空白を外した（カタカナだけの名前は・）: {len(nsp)}', ' / '.join(nsp[:30]))
    # 選手ページの名前だけを「いちばん新しい公式の書き方」にする（data/page_names.tsv：fighter_id, name, source。試合の表記は変えない。
    # names.tsv は試合の表記も変えるので、旧字・異体字だけ違う名前はこちらに書く。リーダーの決まり 2026-12-26 19:50。作業4）
    npn = 0
    for r in read_tsv(os.path.join(DATA, 'page_names.tsv')):
        f0 = MERGED.get(r.get('fighter_id'), r.get('fighter_id'))
        if f0 in fout and (r.get('name') or '').strip() and fout[f0][0] != r['name'].strip():
            fout[f0][0] = r['name'].strip()
            npn += 1
    print(f'選手ページの名前をいちばん新しい公式の書き方にした（page_names.tsv）: {npn}')
    print(f'bout_ids で試合を付けた入賞だけのページの名前を入賞の名前にした（bidname）: {len(BIDRENAMED)}', ' / '.join(BIDRENAMED[:40]))
    for fid in fout:
        v = fout[fid]
        while len(v) < 4:
            v.append(0)
        fout[fid] = v[:4] + [FCNT.get(fid, 0), FCNTNB.get(fid, 0)]
    NOLINK_NAMES.update(r['name'] for r in read_tsv(os.path.join(DATA, 'nolink.tsv')) if r.get('name'))
    for f0 in [f0 for f0, v in fout.items() if v and v[0] in NOLINK_NAMES]:
        NOLINK_IDS.add(f0)
        del fout[f0]
    meta['nolink'] = sorted(NOLINK_NAMES)
    meta['topf'] = [f0 for f0, n in sorted(FCNTNB.items(), key=lambda x: -x[1]) if n and f0 in fout][:300]
    write_json('fighters.json', fout)
    meta['ld'] = {k: v for k, v in LD.items() if k in ev_by_id}   # 海外の大会の現地の日付（日付は日本時間）
    meta['pd'] = sorted(k for k in PODIUM if k in {e['event_id'] for e in ev})
    pdn = collections.Counter()
    for k in meta['pd']:
        pdn[ev_by_id[k]['promotion']] += len(PODIUM[k])
    meta['pdn'] = dict(pdn)   # 団体ごとの入賞の数（団体の一覧に出す）
    os.makedirs(os.path.join(OUT, 'pd'), exist_ok=True)
    # 同じ大会・同じ区分・同じ順位で、同じ選手ページの入賞が2行あるもの（別の出典の名前の書き方違い：ADCC JAPAN の公式の「Hikaru Sakamoto」とパラエストラのブログの「坂本輝」など）は1行にする（作業8 2026-12-30）
    _pdd = 0
    # 入賞の所属が空のものに、同じ選手の前と後ろ（1年以内）の柔術・グラップリングの大会の所属が全部同じときの所属（data/podium_gyms.tsv：event_id, name, gym, source。作業8 2026-12-30）
    _pgy = {(r.get('event_id'), re.sub(r'[\s　]', '', r.get('name') or '')): (r.get('gym') or '').strip() for r in read_tsv(os.path.join(DATA, 'podium_gyms.tsv'))}
    _pgn = 0
    for k in meta['pd']:
        for p in PODIUM[k]:
            if len(p) > 3 and not (p[3] or '').strip() and (k, re.sub(r'[\s　]', '', p[2] or '')) in _pgy:
                p[3] = _pgy[(k, re.sub(r'[\s　]', '', p[2] or ''))]
                _pgn += 1
    print(f'入賞の空の所属を data/podium_gyms.tsv で入れた: {_pgn}（表の行 {len(_pgy)}）')
    # 入賞の所属が空で、同じ大会の試合に同じ選手ページの試合があり、その試合の所属が1つだけのときは、その所属を入れる
    # （同じ大会の出典の所属。修斗アマ・新極真・空道・JMMAF・極真 ほか 約1,160行。作業8 の頼み・作業5 40回目）
    _pbg = 0
    for k in meta['pd']:
        _rows = bout_out.get(k) or []
        if not _rows:
            continue
        _gby = collections.defaultdict(set)
        for r in _rows:
            for _i, _g in ((1, 16), (3, 17)):
                if len(r) > _g and r[_i] and (r[_g] or '').strip() and not re.fullmatch(r'(?:フリー|無所属|なし|-|－)', (r[_g] or '').strip()):
                    _gby[r[_i]].add(r[_g].strip())
        for p in PODIUM[k]:
            if len(p) > 5 and p[5] and not (p[3] or '').strip() and len(_gby.get(p[5], ())) == 1:
                p[3] = next(iter(_gby[p[5]]))
                _pbg += 1
    print(f'入賞の空の所属を、同じ大会の同じ選手の試合の所属で入れた: {_pbg}')
    for k in meta['pd']:
        _s, _o = set(), []
        for p in PODIUM[k]:
            _q = (p[0], str(p[1]), p[5]) if len(p) > 5 and p[5] else None
            if _q and _q in _s:
                _pdd += 1
                continue
            _s.add(_q)
            _o.append(p)
        PODIUM[k][:] = _o
    print(f'同じ大会・区分・順位で同じ選手ページの入賞の二重を外した: {_pdd}')
    for k in meta['pd']:
        with open(os.path.join(OUT, 'pd', f'{k}.json'), 'w', encoding='utf-8') as fp:
            json.dump([p[:3] + [gym_show(GNAME((p[3] or '').strip()))] + p[4:] if len(p) > 3 else p for p in PODIUM[k]], fp, ensure_ascii=False, separators=(',', ':'))   # 所属の書き方をそろえる（「フリー」は空に）
    os.makedirs(os.path.join(OUT, 'pf'), exist_ok=True)
    # 同じ道場の選手（いちばん新しい入賞の所属が同じ選手。入賞の多い順に8人）
    tkey = lambda t: re.sub(r'[\s・･　\-_.,]', '', unicodedata.normalize('NFKC', t or '')).lower()
    cur_team = {fid: tkey(v[0][4]) for fid, v in PF.items() if v and gym_show(v[0][4])}
    by_team = collections.defaultdict(list)
    for fid, t in cur_team.items():
        by_team[t].append(fid)
    for fid, v in PF.items():
        same = []
        t = cur_team.get(fid)
        if t:
            ids = sorted((x for x in by_team[t] if x != fid), key=lambda x: (-len(PF[x]), x))[:8]
            same = [[x, fout[x][0], sum(1 for r in PF[x] if r[3] == '1'), len(PF[x])] for x in ids if x in fout]
        with open(os.path.join(OUT, 'pf', f'{fid}.json'), 'w', encoding='utf-8') as fp:
            json.dump({'r': [x[:4] + [gym_show(x[4])] + x[5:] if len(x) > 4 else x for x in v], 's': same}, fp, ensure_ascii=False, separators=(',', ':'))   # 所属の「フリー」は空に（作業5 2026-12-26）
    write_json('meta.json', meta)
    write_json('upcoming.json', upcoming)

    n_b = sum(len(v) for v in bout_out.values())
    # トップ（検索・一覧つきのページ）
    shutil.copy(os.path.join(TPL, 'style.css'), os.path.join(OUT, 'style.css'))
    shutil.copy(os.path.join(TPL, 'app.js'), os.path.join(OUT, 'app.js'))
    shutil.copy(os.path.join(TPL, 'card.png'), os.path.join(OUT, 'card.png'))   # X などにリンクを貼ったときに出る画像（1200×630）
    # Buffer の許可（OAuth）を出す1回きりのページ（人の手なしで鍵を新しくし続けるための最初の許可）
    if os.path.exists(os.path.join(TPL, 'buffer-oauth.html')):
        shutil.copy(os.path.join(TPL, 'buffer-oauth.html'), os.path.join(OUT, 'buffer-oauth.html'))
        os.makedirs(os.path.join(OUT, 'data'), exist_ok=True)
        shutil.copy(os.path.join(DATA, 'buffer_oauth.json'), os.path.join(OUT, 'data', 'buffer_oauth.json'))
    body = open(os.path.join(TPL, 'body.html'), encoding='utf-8').read()
    desc = f'1989年の修斗から最新の大会まで、日本の総合格闘技（MMA）・キックボクシング・柔術など{len(ev_list):,}興行・{n_b:,}試合の記録を出典つきで検索できるデータベース。'
    with open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8') as fp:
        fp.write(head(site, '日本格闘技戦績録', desc, '', '', [
            {'@context': 'https://schema.org', '@type': 'WebSite', 'name': '日本格闘技戦績録', 'alternateName': 'JAPAN FIGHT RECORD',
             'url': site['base_url'].rstrip('/') + '/', 'inLanguage': 'ja', 'description': desc}]) + body + '<script src="app.js"></script></body></html>')

    # 大会ごとの静的ページ（検索エンジン用・リンク共有用）
    e_by = collections.defaultdict(list)
    for e in ev:
        for b in bouts[e['event_id']]:
            for k in ('1', '2'):
                if b.get(f'fighter{k}_id'):
                    e_by[b[f'fighter{k}_id']].append((e, b, int(k)))
                for t in b.get(f'team{k}') or []:
                    if t != b.get(f'fighter{k}_id'):
                        e_by[t].append((e, b, int(k)))
    # 静的ページを作る選手：選手番号 f の選手全員と、名前だけの選手のうち柔術以外の試合がある選手。
    # それ以外の選手（柔術だけの選手など）へのリンクはサイト内の画面（index.html#f-…）に向ける（存在しないページへのリンクを作らない）
    STATIC.clear()
    STATIC.update(f for f in fout if f.startswith('f'))
    STATIC.update(f for f, L in e_by.items() if f.startswith('n') and f in fout and any(b.get('rule') != '柔術' for e, b, s in L))
    print(f'静的ページを作る選手: {len(STATIC):,}（名前だけの選手 {sum(1 for f in STATIC if f.startswith("n")):,}）')
    urls = ['']
    p_ev = collections.defaultdict(list)   # 団体ごとの大会（団体ページ用）
    for e in ev:
        eid = e['event_id']
        rows = []
        for b in bouts[eid]:
            w = b.get('winner') or ''
            a, c = ('1', '2') if w != '2' else ('2', '1')
            res = 'WIN' if w in ('1', '2') else {'draw': '引分', 'nc': '無効'}.get(w, '—')
            def fl(k):
                fid = b.get(f'fighter{k}_id')
                n = html.escape(b[f'fighter{k}'])
                g = b.get(f'gym{k}') or ''
                gh = f'<br><small class="gy">{html.escape(g)}</small>' if g else ''
                return (f'<a class="u nb" href="{fhref(fid)}">{n}</a>' if fid and fid in fout else f'<span class="nb">{n}</span>') + gh
            unc = '<span class="unc">未確定</span>' if b.get('note') == 'uncertain' else f'<span class="bnote">{html.escape(b["public_note"])}</span>' if b.get('public_note') else ''
            rtag = f'<span class="unc">{html.escape(b["rule"])}・戦績に数えない</span>' if b.get('rule') else ''
            if b.get('video'):
                rtag += f' <a class="vid" href="{html.escape(b["video"])}" target="_blank" rel="noopener">▶ 公式動画</a>'
            rows.append(f'<tr><td class="num">{html.escape(str(b.get("match_no") or ""))}</td><td><span class="rs {"w" if res == "WIN" else "o"}">{res}</span></td>'
                        f'<td>{fl(a)}</td><td><span class="def">{"def." if res == "WIN" else "vs"}</span> {fl(c)}{unc}</td>'
                        f'<td>{html.escape(b.get("method") or "")}{rtag}</td><td class="num">{html.escape(rt(b))}</td><td>{html.escape(b.get("weight") or "")}</td></tr>')
        for _c in (meta.get('cx') or {}).get(eid, []):
            rows.append(f'<tr class="cx" style="text-decoration:line-through;opacity:.6"><td class="num"></td><td><span class="rs o">中止</span></td>'
                        f'<td><span class="nb">{html.escape(_c[0])}</span></td><td><span class="def">vs</span> <span class="nb">{html.escape(_c[1])}</span></td>'
                        f'<td>{html.escape(_c[3])}</td><td class="num"></td><td>{html.escape(_c[2])}</td></tr>')
        srcs = src_tokens(e.get('sources') or '')
        src_html = '　'.join(f'<a href="{html.escape(s)}" rel="noopener">{html.escape(re.sub("^https?://", "", urllib.parse.unquote(s))[:70])}</a>' if s.startswith('http') else html.escape(s) for s in srcs)
        pn = pname(promos, e['promotion'])
        title = f'{e["name"]}（{e["date"]}）｜日本格闘技戦績録'
        base_u = site['base_url'].rstrip('/') + '/'
        ld = [{'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': e['name'], 'startDate': e['date'], 'url': base_u + f'e/{eid}.html',
               'sport': 'Mixed Martial Arts', 'eventStatus': 'https://schema.org/EventScheduled', 'organizer': {'@type': 'Organization', 'name': pn},
               'location': {'@type': 'Place', 'name': e.get('venue') or '不明', 'address': e.get('venue') or '不明'}},
              {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
                  {'@type': 'ListItem', 'position': 1, 'name': 'トップ', 'item': base_u},
                  {'@type': 'ListItem', 'position': 2, 'name': pn, 'item': base_u + f'p/{e["promotion"]}.html'},
                  {'@type': 'ListItem', 'position': 3, 'name': e['name'], 'item': base_u + f'e/{eid}.html'}]}]
        p_ev[e['promotion']].append(e)
        page = (head(site, title, f'{pn} {e["name"]} {e["date"]} の全試合結果（{len(bouts[eid])}試合）', f'e/{eid}.html', '../', ld) + static_header('../') +
                f'<main class="wrap"><p class="crumb"><a class="lnk" href="../index.html">トップ</a>　›　<a class="lnk" href="../p/{e["promotion"]}.html">{html.escape(pn)}</a></p>'
                f'<div class="ph"><div><span class="badge">{html.escape(pn)}</span><h1>{html.escape(e["name"])}</h1><p class="sub">{html.escape(e["date"])}{"（日本時間。現地時間 " + LD[e["event_id"]] + "）" if e["event_id"] in LD else ""}　{html.escape(e.get("venue") or "")}</p></div></div>'
                f'<div class="tbl"><table><thead><tr><th class="num">No.</th><th>結果</th><th>勝者</th><th>対戦相手</th><th>決まり手</th><th class="num">R・時間</th><th>階級・ルール</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
                + team_html(teams.get(eid)) + podium_html(PODIUM.get(eid), fout) +
                f'<p class="src">出典：{src_html}</p></main>' + foot(site, len(ev_list), n_b))
        with open(os.path.join(OUT, 'e', f'{eid}.html'), 'w', encoding='utf-8') as fp:
            fp.write(slim(page))
        urls.append(f'e/{eid}.html')

    # Wikipediaの通算戦績（wiki_fetch.py が取り込んだもの）
    os.makedirs(os.path.join(OUT, 'w'), exist_ok=True)
    wrec = {}
    for r in read_tsv(os.path.join(DATA, 'wiki', 'records.tsv')):
        r['fighter_id'] = MERGED.get(r['fighter_id'], r['fighter_id'])
        wrec.setdefault(r['fighter_id'], r)
    wb = collections.defaultdict(list)
    for r in read_tsv(os.path.join(DATA, 'wiki', 'bouts.tsv')):
        wb[MERGED.get(r['fighter_id'], r['fighter_id'])].append(r)
    # 海外の記録サイトの通算戦績（data/records/records.tsv・bouts.tsv）。あればこちらを優先する（出典名は出さない）
    # data/records/remap.tsv（fighter_id, to, note）：選手番号のページに別の人が出ていて、海外の記録サイトの戦績の本人は分けたページ（to）にいるときに、戦績をそちらに出す。to が空なら出さない（作業1 2026-12-26。K-1 の武尊 f10295 に総合の別の武尊の「1勝1敗」が出ていた など）
    RREMAP = {r['fighter_id']: (r.get('to') or '') for r in read_tsv(os.path.join(DATA, 'records', 'remap.tsv')) if r.get('fighter_id')} if os.path.exists(os.path.join(DATA, 'records', 'remap.tsv')) else {}
    for r in read_tsv(os.path.join(DATA, 'records', 'records.tsv')):
        f = records_owner(r['fighter_id'], MERGED, RREMAP)
        if not f:
            continue
        wrec[f] = {'wiki_title': '', 'source_url': '', 'wins': r['wins'], 'losses': r['losses'], 'draws': r['draws'], 'no_contests': r['no_contests']}
        wb[f] = []
    for r in read_tsv(os.path.join(DATA, 'records', 'bouts.tsv')):
        f = records_owner(r['fighter_id'], MERGED, RREMAP)
        if f and wrec.get(f, {}).get('wiki_title') == '':
            wb[f].append({'date': r['date'], 'result': r['result'], 'opponent': r['opponent'], 'method': en_method(r['method']), 'event': r['event'],
                          'rt': (f"{r['round']}R {r['time']}" if r.get('round') else '')})
    # 海外の記録サイトの選手ページの全試合（data/sherdog/fighters.tsv の record）。fighter_map で同じ人と分かった選手は、こちらで通算戦績を作り直す
    sdmap = {r['fighter_id']: r['url'] for r in read_tsv(os.path.join(DATA, 'sherdog', 'fighter_map.tsv'))}
    url2f = {u: f for f, u in sdmap.items()}
    sdfr = {r['url']: r for r in read_tsv(os.path.join(DATA, 'sherdog', 'fighters.tsv'))}
    sdev = {r['url']: r for r in read_tsv(os.path.join(DATA, 'sherdog', 'events.tsv'))}
    SDBIRTH.clear()
    for fid0, u in sdmap.items():
        fid = MERGED.get(fid0, fid0)
        x = sdfr.get(u) or {}
        if x.get('birth'):
            y, m_, d_ = x['birth'].split('-')
            SDBIRTH[fid] = f'{int(y)}年{int(m_)}月{int(d_)}日'
        if not x.get('record'):
            continue
        W = L_ = Dr = NC = 0
        lst = []
        for rr in x['record'].split('¦'):
            p_ = rr.split('|')
            if len(p_) < 8:
                continue
            dt, res, ou, on, eu, meth, rd, tm = p_[:8]
            W += res == 'win'; L_ += res == 'loss'; Dr += res == 'draw'; NC += res == 'nc'
            opp = fout[url2f[ou]][0] if url2f.get(ou) in fout else on
            evn = (sdev.get(eu) or {}).get('name') or re.sub(r'-\d+$', '', eu.split('/')[-1]).replace('-', ' ')
            lst.append({'date': dt, 'result': res, 'opponent': opp, 'method': en_method(meth), 'event': evn, 'rt': (f'{rd}R {tm}' if rd else '')})
        wrec[fid] = {'wiki_title': '', 'source_url': '', 'wins': W, 'losses': L_, 'draws': Dr, 'no_contests': NC}
        wb[fid] = lst
    wextra = {}
    for fid, r in wrec.items():
        if fid not in fout:
            continue
        have = set()
        for e, b, side in e_by.get(fid, []):
            o = b['fighter2'] if side == 1 else b['fighter1']
            have.add((e['date'], norm(o)))
        dates = {d for e, b, side in e_by.get(fid, []) for d in profiles.near(e['date'])}   # 海外の大会は日本時間にしてあるので前後1日も同じ日とみなす
        x = [[w['date'], w['result'], w['opponent'], w['method'] if w.get('rt') is not None else methods.tidy(w['method']), w['event'], w.get('rt', '')] for w in wb.get(fid, [])
             if (w['date'], norm(w['opponent'])) not in have and w['date'] not in dates]
        wextra[fid] = x
        with open(os.path.join(OUT, 'w', f'{fid}.json'), 'w', encoding='utf-8') as fp:
            json.dump({'t': r['wiki_title'], 'u': r['source_url'],
                       'rec': [int(r['wins']), int(r['losses']), int(r['draws']), int(r['no_contests'])], 'x': x}, fp, ensure_ascii=False, separators=(',', ':'))

    # 選手名鑑のプロフィールと、このサイトにない試合（pr/選手番号.json）
    os.makedirs(os.path.join(OUT, 'pr'), exist_ok=True)
    # Wikipedia（日本語）の選手の記事の戦績表（data/sb_wiki/rows.tsv）。記事名と名前が同じ選手が一人だけなら、その選手の「このサイトにない試合」に足す
    wpn = lambda t: re.sub(r'\s*[（(][^）)]*[）)]\s*$', '', t or '').strip()
    WROWS = collections.defaultdict(list)
    WTITLES = collections.defaultdict(set)   # 同じ名前（かっこの前）で別の記事が2つ以上あるとき（「マイケル・マクドナルド (キックボクサー)」と「(総合格闘家)」など）は、記事ごとに分けて、日・相手が合う選手にだけ付ける（作業1 2026-12-26）
    for r in wiki_rows() + read_tsv(os.path.join(DATA, 'wiki_manual.tsv')):   # wiki_manual.tsv：記事の本文（表でない所）に書かれた試合を手で書き写したもの
        if r.get('date'):
            WROWS[norm(alias(wpn(r['page'])))].append(r)
            WTITLES[norm(alias(wpn(r['page'])))].add(r['page'])
    nm2f = collections.defaultdict(set)
    for fid, v in fout.items():
        for n0 in (v[0], v[1] if len(v) > 1 else ''):
            if n0:
                nm2f[norm(n0)].add(fid)
    # 試合ごとの名前（大原樹理／大原樹里 のように、選手番号の付いた選手の試合で書き方が違う名前）からも選手番号を引く
    bn2f = collections.defaultdict(set)
    for e in ev:
        for b in bouts[e['event_id']]:
            for k in ('1', '2'):
                i0 = b.get(f'fighter{k}_id') or ''
                if i0 and not i0.startswith('n') and b.get(f'fighter{k}'):
                    bn2f[norm(alias(b[f'fighter{k}']))].add(i0)
    WRES = {'○': 'win', '〇': 'win', '◯': 'win', '×': 'loss', '✕': 'loss', '●': 'loss', '△': 'draw'}
    late = []
    WCHK = {}
    d2side = collections.defaultdict(list)   # 日 → (相手の名前, 選手番号)
    for e in ev:
        for b in bouts[e['event_id']]:
            for k, o in (('1', '2'), ('2', '1')):
                i0 = b.get(f'fighter{k}_id') or ''
                if i0:
                    d2side[e['date']].append((norm(alias(b.get(f'fighter{o}') or '')), i0))

    def by_opp(rows):   # 記事の戦績表の「日・相手」がこのサイトの試合と合う選手番号を数え、はっきり一人に決まればその選手（新居すぐる＝新居卓、ミノワマン＝美濃輪育久 など、リングネームが違う選手）
        cnt = collections.Counter()
        for w in rows:
            wo = norm(alias(re.sub(r'\s*[（(][^）)]*[）)]\s*$', '', re.sub(r'^[\W_]*\s', '', w.get('opponent') or '')).strip()))
            if len(wo) < 2:
                continue
            hit = set()
            for dd in profiles.near(w['date']):
                lst = d2side.get(dd, ())
                hit |= {i0 for on, i0 in lst if on == wo}
                if not hit and len(lst) < 400:
                    hit |= {i0 for on, i0 in lst if len(on) >= 2 and (wo in on or on in wo)}
            for i0 in hit:
                cnt[i0] += 1
        top0 = max(cnt.values()) if cnt else 0
        for i0, c0 in cnt.items():   # 突き合わせ（wiki_check.tsv）だけに使う：記事の「日・相手」が3試合以上合い、いちばん多く合う選手の6割以上合う選手（名前だけの選手も。トーナメントで同じ日に同じ相手と戦った別の選手を拾わないように）
            if c0 >= 3 and c0 >= 0.6 * top0:
                WCHK.setdefault(i0, rows)
        cnt = collections.Counter({i0: c0 for i0, c0 in cnt.items() if not i0.startswith('n')})
        top = cnt.most_common(2)
        if top and top[0][1] >= 3 and (len(top) == 1 or top[0][1] >= 3 * top[1][1]):
            return top[0][0]
        return ''
    nwamb = 0
    WPIN = set()
    nmd = collections.defaultdict(set)   # (名前, 日) → 相手の名前（名前の同じ別の記事のうち、どれがこの名前の試合と合うかを見るため）
    for e in ev:
        for b in bouts[e['event_id']]:
            for k, o in (('1', '2'), ('2', '1')):
                if b.get(f'fighter{k}'):
                    nmd[(norm(alias(b[f'fighter{k}'])), e['date'])].add(norm(alias(b.get(f'fighter{o}') or '')))
    # data/wiki_pin.tsv（page, fighter_id, note）：同じ名前の別の選手のページに付いてしまう記事を、決めた選手ページに付ける
    # （「武蔵 (格闘家)」＝K-1 の武蔵 nace923a11 が、名前だけで 2024年からの DEEP の武蔵 f11310 に付いていた。作業4 2026-12-27）
    _wpin = {r['page']: r['fighter_id'] for r in read_tsv(os.path.join(DATA, 'wiki_pin.tsv')) if r.get('page') and r.get('fighter_id')} if os.path.exists(os.path.join(DATA, 'wiki_pin.tsv')) else {}
    for _pg, _pf in _wpin.items():
        _k = norm(alias(wpn(_pg)))
        _rs = [w for w in WROWS.get(_k, ()) if w['page'] == _pg]
        if not _rs:
            continue
        PRO.setdefault(_pf, {'p': {}, 'b': [], 'src': []})['w'] = _rs
        WPIN.add(_pf)
        WROWS[_k] = [w for w in WROWS[_k] if w['page'] != _pg]
        WTITLES[_k].discard(_pg)
        if not WROWS[_k]:
            del WROWS[_k]
    for k0, rows in list(WROWS.items()):
        if len(WTITLES.get(k0, ())) > 1:
            best, bestc, keep = '', 0, []
            for t0 in sorted(WTITLES[k0]):
                rs0 = [w for w in rows if w['page'] == t0]
                c0 = 0
                for w in rs0:
                    wo = norm(alias(re.sub(r'\s*[（(][^）)]*[）)]\s*$', '', re.sub(r'^[\W_]*\s', '', w.get('opponent') or '')).strip()))
                    if wo and any(wo in nmd.get((k0, dd), ()) for dd in profiles.near(w['date'])):
                        c0 += 1
                f0 = by_opp(rs0)
                if f0:   # 日・相手で選手が一人に決まった記事は、その選手に付ける（ほかの名前で先に付いた記事より先にする）
                    PRO.setdefault(f0, {'p': {}, 'b': [], 'src': []})['w'] = rs0
                    WPIN.add(f0)
                    continue
                keep.append((c0, t0, rs0))
            keep.sort(key=lambda x: -x[0])
            if len(keep) < len(WTITLES[k0]):   # どれかの記事が日・相手で選手に決まったときは、残りの記事は付けない（マイケル・マクドナルド：キックボクサーの記事が決まり、総合格闘家の記事を同じページに付けていた）
                nwamb += len(keep)
                continue
            if keep and keep[0][0] >= 2 and (len(keep) == 1 or keep[0][0] >= 2 * keep[1][0]):
                WROWS[k0] = keep[0][2]   # この名前の試合といちばん合う記事だけを、今までどおりの決め方で付ける
                nwamb += len(keep) - 1
            else:
                nwamb += len(keep)
                continue
        rows = WROWS[k0]
        ids = nm2f.get(k0, set())
        fs = [i for i in ids if not i.startswith('n')]
        if not fs and len(bn2f.get(k0, ())) == 1:   # 名鑑の名前では選手番号の付いた選手が見つからないとき、試合の名前で一人に決まればその選手（あとで、ほかの記事が付いていなければ）
            late.append((next(iter(bn2f[k0])), rows))
            continue
        f0 = by_opp(rows)
        if not fs:
            if f0:
                late.append((f0, rows))
                continue
        fid = fs[0] if len(fs) == 1 else (next(iter(ids)) if len(ids) == 1 else '')
        if not fid:
            continue
        if fid in WPIN:
            continue
        x = PRO.setdefault(fid, {'p': {}, 'b': [], 'src': []})
        x['w'] = rows
    for fid, rows in late:
        x = PRO.setdefault(fid, {'p': {}, 'b': [], 'src': []})
        if not x.get('w'):
            x['w'] = rows
    print(f'同じ名前の別の記事が2つ以上あって、日・相手で選手が決まらず戦績表を付けなかった記事: {nwamb}')
    # 本人の SNS は Wikidata（記事に結ばれたもの）を優先する（data/sns/wikidata.tsv、fetchers/sns_wikidata.py）
    WSNS = {r['page']: r for r in read_tsv(os.path.join(DATA, 'sns', 'wikidata.tsv'))}
    # data/sns/ng.tsv（本人のものでないアカウント）の組は、Wikidata・記事の外部リンクからも付けない（作業9 2026-12-25 7回目。
    # 記事が同じ名前の別の選手のページに結ばれたときや、Wikidata の項目に別の人のアカウントが入っていたとき）
    _NGW = {(norm(unicodedata.normalize('NFKC', r['name_ja'] or '')), (r['handle'] or '').lower()) for r in read_tsv(os.path.join(DATA, 'sns', 'ng.tsv'))} if os.path.exists(os.path.join(DATA, 'sns', 'ng.tsv')) else set()
    _ngw = lambda fid, h: (norm(unicodedata.normalize('NFKC', (fout.get(fid) or [''])[0] or '')), (h or '').lower()) in _NGW
    for fid, x in PRO.items():
        ws = WSNS.get((x.get('w') or [{}])[0].get('page') or '')
        if ws:
            if ws.get('x') and not _ngw(fid, ws['x']):
                x['p']['x'] = ws['x']
            if ws.get('instagram') and not _ngw(fid, ws['instagram']):
                x['p']['ig'] = ws['instagram']
    # Wikidata に無いものは、記事の「外部リンク」の節のアカウント（data/sns/wikipedia.tsv、fetchers/sns_wikipedia.py。作業9 2026-12-25）
    WPSNS = {r['page']: r for r in read_tsv(os.path.join(DATA, 'sns', 'wikipedia.tsv'))} if os.path.exists(os.path.join(DATA, 'sns', 'wikipedia.tsv')) else {}
    nwp = 0
    for fid, x in PRO.items():
        ws = WPSNS.get((x.get('w') or [{}])[0].get('page') or '')
        if ws:
            for key, col in (('x', 'x'), ('ig', 'instagram')):
                if ws.get(col) and not x['p'].get(key) and not _ngw(fid, ws[col]):
                    x['p'][key] = ws[col]
                    nwp += 1
    if WPSNS:
        print(f'Wikipedia の外部リンクから付けた SNS: {nwp}')
    # 次に、海外の選手：Wikidata の項目を海外の記録サイトの選手番号で結んだもの（data/sns/wikidata_sherdog.tsv、fetchers/sns_wikidata_sherdog.py。作業9 2026-12-25）。無い方だけ足す
    # 選手番号の無い項目を英字の名前と生年月日で結んだもの（data/sns/wikidata_en.tsv、fetchers/sns_wikidata_en.py。作業9 2026-12-25 9回目）も同じ形で続けて読む
    _wsd = os.path.join(DATA, 'sns', 'wikidata_sherdog.tsv')
    _wen = os.path.join(DATA, 'sns', 'wikidata_en.tsv')
    _ngh_wd = {(r['handle'] or '').lower() for r in read_tsv(os.path.join(DATA, 'sns', 'ng.tsv'))} if os.path.exists(os.path.join(DATA, 'sns', 'ng.tsv')) else set()
    if os.path.exists(_wsd):
        nsd = 0
        for r in read_tsv(_wsd) + (read_tsv(_wen) if os.path.exists(_wen) else []):
            if (r.get('x') or '').lower() in _ngh_wd:
                r = dict(r, x='')
            if (r.get('instagram') or '').lower() in _ngh_wd:
                r = dict(r, instagram='')
            fid = r['fighter_id']
            if fid not in fout and len(OLDID.get(fid) or ()) == 1:
                fid = next(iter(OLDID[fid]))
            if fid not in fout:
                continue
            x = PRO.setdefault(fid, {'p': {}, 'b': [], 'src': []})
            for key, col in (('x', 'x'), ('ig', 'instagram')):
                if r.get(col) and not x['p'].get(key):
                    x['p'][key] = r[col]
                    nsd += 1
        print(f'Wikidata（海外の記録サイトの選手番号）から付けた SNS: {nsd}')
    # 次に、OKTAGON 公式の選手ページの SNS（data/sns/oktagon.tsv、fetchers/sns_oktagon.py。作業9 2026-12-25）。海外の記録サイトの選手番号で結ぶ。
    # このサイトの選手番号が無い（あちらにしかない大会の選手）ときは、その大会での名前から選手番号を出す。無い方だけ足す
    # PFL・KSW 公式の選手ページの SNS（data/sns/pfl.tsv・ksw.tsv、fetchers/sns_pfl.py・sns_ksw.py）も同じ形（作業9 2026-12-25）
    # AgentMMA の選手ページの SNS（data/sns/agentmma.tsv、fetchers/sns_agentmma.py。作業9 2026-12-26）も同じ形
    # Wikidata の項目の X・Instagram を、海外の記録サイトの選手番号で「名前だけの選手ページ」（n…。UFC ほかの海外の選手）に付ける（data/sns/wikidata_sd_npages.tsv。作業9 2027-01-01）。
    # wikidata_sherdog.tsv は選手番号の対応表（fighter_map）のある f… のページだけなので、n… のページは試合の対応（bout_map）で作業9 が結んだ：
    # その選手番号がそのページの試合の3分の2以上で、(1) Wikidata の日本語の名前がページの名前と同じ、(2) 英語の名前の読みの近さ 0.6 以上、(3) 2試合以上で同じ番号だけ、のどれか。
    # ほかのページに付いているアカウント・2つ以上の項目に出るアカウントは入れていない。兄弟（ダギ／サイギッド・アルスラナリエフ）など名前が違うものは外した
    # ほかの言語版（英・葡・露・瑞・西 ほか）の Wikipedia の選手の記事の外部リンクの節の SNS（data/sns/wikipedia_other.tsv。記事に海外の記録サイトの選手ページへのリンクが1つだけあるものを、その選手番号で結ぶ。作業9 2027-01-01）も同じ形
    # 選手番号で結べない行は、その団体の大会のこのサイトの試合の選手（カタカナ・英字の名前）と、公式の住所の英字の名前で照らす
    # （近さ 0.85 以上が1人だけで、2番目と 0.1 以上はなれているときだけ。作業9 の提案・作業5 39回目）
    _okpk = {'OKTAGON': 'oktagon', 'PFL': 'pfl', 'KSW': 'ksw'}
    _okc = collections.defaultdict(dict)
    for e in ev:
        if e.get('promotion') in _okpk.values():
            for rw in bout_out.get(e['event_id'], []):
                for i, n in ((1, 2), (3, 4)):
                    if rw[i] in fout and (sdperson.foreign(rw[n]) or re.fullmatch(r"[A-Za-z][A-Za-z .'-]+", rw[n] or '')):
                        _okc[e['promotion']][rw[i]] = rw[n]
    _okused = collections.defaultdict(set)
    _okname = collections.Counter()
    for _okn in _okpk:
        if os.path.exists(os.path.join(DATA, 'sns', _okpk[_okn] + '.tsv')):
            for r in read_tsv(os.path.join(DATA, 'sns', _okpk[_okn] + '.tsv')):
                _okname[(_okn, re.sub(r'-\d+$', '', (r.get('page_url') or '').rstrip('/').rsplit('/', 1)[-1]))] += 1
    def _okmatch(okn, r):
        pk = _okpk.get(okn)
        slug = re.sub(r'-\d+$', '', (r.get('page_url') or '').rstrip('/').rsplit('/', 1)[-1])
        if not pk or not slug or _okname[(okn, slug)] > 1:
            return ''
        sc = sorted(((sdperson.sim(slug.replace('-', ' '), v), f) for f, v in _okc[pk].items()), reverse=True)[:2]
        if sc and sc[0][0] >= 0.85 and (len(sc) < 2 or sc[0][0] - sc[1][0] >= 0.1):
            return sc[0][1]
        return ''
    # 選手番号 → 名前だけの選手ページ（n…）：海外の記録サイトだけの大会の名前（SD_NAME）で結べない番号を、
    # このサイトの試合と海外の記録サイトの試合の対応（data/sherdog/bout_map.tsv）で結ぶ。2試合以上が同じ番号で、ほかの番号が無く、
    # その番号のページが1つだけのときだけ（1試合だけの対応は相手の番号のことがある。作業9 2027-01-01）
    SD_NPAGE = {}
    _bmp = os.path.join(DATA, 'sherdog', 'bout_map.tsv')
    if os.path.exists(_bmp):
        _bm = {}
        for r in read_tsv(_bmp):
            u1, u2 = r.get('f1_url') or '', r.get('f2_url') or ''
            if r.get('flip'):
                u1, u2 = u2, u1
            _bk = (r.get('event_id') or '', str(r.get('match_no') or ''))
            # 同じ大会に同じ試合番号が2つ以上ある結び（番号の無い試合の 0・オープニングファイトと本戦の番号の重なり）は、番号だけではどの試合か決まらないので使わない（作業5 2027-01-01 52回目）
            _bm[_bk] = None if _bk in _bm or _bk[1] in ('', '0') else (u1, u2)
        _npc = collections.defaultdict(collections.Counter)
        for _eid, _rws in bout_out.items():
            for rw in _rws:
                _m = _bm.get((_eid, str(rw[0])))
                if not _m:
                    continue
                for _f, _u in ((rw[1], _m[0]), (rw[3], _m[1])):
                    _s = re.search(r'-(\d+)$', _u)
                    if _f and _f.startswith('n') and _s:
                        _npc[_f][_s.group(1)] += 1
        _sdc = collections.defaultdict(list)
        for _f, _c in _npc.items():
            if len(_c) == 1 and sum(_c.values()) >= 2:
                _sdc[next(iter(_c))].append(_f)
        SD_NPAGE = {k: v[0] for k, v in _sdc.items() if len(v) == 1}
    nsdnp = 0
    nokm = 0
    for _okn, _okt in (('OKTAGON', os.path.join(DATA, 'sns', 'oktagon.tsv')), ('PFL', os.path.join(DATA, 'sns', 'pfl.tsv')), ('KSW', os.path.join(DATA, 'sns', 'ksw.tsv')), ('AgentMMA', os.path.join(DATA, 'sns', 'agentmma.tsv')), ('ほかの言語版の Wikipedia', os.path.join(DATA, 'sns', 'wikipedia_other.tsv')), ('Wikidata', os.path.join(DATA, 'sns', 'wikidata_sd_npages.tsv'))):
        if not os.path.exists(_okt):
            continue
        nok = 0
        for r in read_tsv(_okt):
            fid = r.get('fighter_id') or ''
            if not fid and SD_NAME.get(r.get('sd_id') or ''):
                fid0, nm0 = SD_NAME[r['sd_id']]
                fid = fid0 or ('n' + hashlib.md5(norm(nm0).encode()).hexdigest()[:9] if (nm0 or '').strip() else '')
            if fid not in fout and len(OLDID.get(fid) or ()) == 1:
                fid = next(iter(OLDID[fid]))
            if (not fid or fid not in fout) and SD_NPAGE.get(r.get('sd_id') or '') in fout:
                fid = SD_NPAGE[r['sd_id']]
                nsdnp += 1
            if (not fid or fid not in fout) and _okn in _okpk:
                fid = _okmatch(_okn, r)
                if fid:
                    nokm += 1
            if not fid or fid not in fout:
                continue
            x = PRO.setdefault(fid, {'p': {}, 'b': [], 'src': []})
            for key, col in (('x', 'x'), ('ig', 'instagram')):
                if r.get(col) and not x['p'].get(key):
                    x['p'][key] = r[col]
                    nok += 1
        print(f'{_okn} ' + ('の記事' if 'Wikipedia' in _okn else 'の項目（海外の記録サイトの選手番号を、試合の対応〔data/sherdog/bout_map.tsv〕で名前だけの選手ページに結んだもの）' if _okn == 'Wikidata' else '公式の選手ページ') + f'から付けた SNS: {nok}')
    print(f'OKTAGON・PFL・KSW 公式の選手ページを、その団体の試合の選手の名前で結んだ行: {nokm}')
    print(f'団体公式・ほかの言語版の Wikipedia の行の選手番号を、試合の対応（bout_map）で名前だけの選手ページに結んだ行: {nsdnp}（番号が2試合以上で同じページ {len(SD_NPAGE)}）')
    # 次に、職業が格闘技の選手の Wikidata の項目の日本語の名前（data/sns/wikidata_occ.tsv、fetchers/sns_wikidata_occ.py。作業9 2026-12-25）。無い方だけ足す。
    # 名前がこのサイトに1人だけで、その職業の試合（ボクサー＝ボクシング、柔術家＝柔術・グラップリング、ほか＝それ以外）があり、
    # 生年月日が両方にあれば同じときだけ。カタカナ・英字だけの名前（外国の同じ名前の別人が多い）は、生年月日が両方にあって同じときだけ
    _wocc = os.path.join(DATA, 'sns', 'wikidata_occ.tsv')
    if os.path.exists(_wocc):
        SNG_EARLY = {(norm(unicodedata.normalize('NFKC', r['name_ja'] or '')), (r['handle'] or '').lower()) for r in read_tsv(os.path.join(DATA, 'sns', 'ng.tsv'))} if os.path.exists(os.path.join(DATA, 'sns', 'ng.tsv')) else set()

        def _bkey(s):
            m = re.match(r'(\d{4})[-年](\d{1,2})[-月](\d{1,2})', s or '')
            return f'{int(m.group(1))}-{int(m.group(2))}-{int(m.group(3))}' if m else ''
        fkind = collections.defaultdict(set)
        fbyname = collections.defaultdict(set)
        for e in ev:
            for b in bouts[e['event_id']]:
                for k in ('1', '2'):
                    fid = b.get(f'fighter{k}_id')
                    if not fid:
                        continue
                    fbyname[norm(unicodedata.normalize('NFKC', fighters.get(fid) or b.get(f'fighter{k}') or ''))].add(fid)
                    if str(e.get('promotion') or '').startswith('boxing'):
                        fkind[fid].add('boxing')
                    elif b.get('rule') in ('柔術', 'グラップリング'):
                        fkind[fid].add('bjj')
                    elif re.search(r'キック|立ち技|ムエタイ|シュートボクシング|ラウェイ', b.get('rule') or ''):
                        fkind[fid].add('kick')
                    else:
                        fkind[fid].add('fight')
        # プロレスラー（pro）は立ち技以外の試合（総合・UWF・異種格闘技戦など）がある選手だけ（同じ名前のキックの選手に当たったため）
        kmap = {'mma': {'fight', 'kick'}, 'kick': {'fight', 'kick'}, 'pro': {'fight'}, 'boxing': {'boxing'}, 'bjj': {'bjj'}}
        nocc = 0
        # 日本語の別名（data/sns/wikidata_occ_alias.tsv。リングネームなど。作業9 2026-12-25 9回目）は、漢字・かなを含む3文字以上か、生年月日が両方にあって同じときだけ
        _wocca = os.path.join(DATA, 'sns', 'wikidata_occ_alias.tsv')
        _woccq = {r['qid']: norm(unicodedata.normalize('NFKC', r.get('name_ja') or '')) for r in read_tsv(_wocc)}
        for r in read_tsv(_wocc) + [dict(r, _alias='1') for r in read_tsv(_wocca)]:
            nm = norm(unicodedata.normalize('NFKC', r.get('name_ja') or ''))
            fs = fbyname.get(nm) or set()
            if len(nm) < 2 or len(fs) != 1:
                continue
            if r.get('_alias'):
                _lab = _woccq.get(r.get('qid') or '')
                if _lab and fbyname.get(_lab):   # 本名の選手がサイトにいれば別名では結ばない（同じアカウントが2人に付かないように）
                    continue
                _f0 = next(iter(fs))
                _b1, _b2 = _bkey(r.get('birth')), _bkey(SDBIRTH.get(_f0) or (PRO.get(_f0) or {}).get('p', {}).get('birth') or '')
                if not ((_b1 and _b1 == _b2) or (len(nm) >= 3 and re.search(r'[\u4e00-\u9fff]', nm) and not (_b1 and _b2 and _b1 != _b2))):
                    continue
            fid = next(iter(fs))
            if fid not in fout or not (set().union(*[kmap.get(k, set()) for k in (r.get('kinds') or '').split()]) & fkind[fid]):
                continue
            x = PRO.setdefault(fid, {'p': {}, 'b': [], 'src': []})
            b1, b2 = _bkey(r.get('birth')), _bkey(SDBIRTH.get(fid) or x['p'].get('birth') or '')
            if b1 and b2 and b1 != b2:
                continue
            if not re.search(r'[\u3040-\u309f\u4e00-\u9fff]', nm) and not (b1 and b1 == b2):
                continue
            for key, col in (('x', 'x'), ('ig', 'instagram')):
                if r.get(col) and not x['p'].get(key) and (nm, r[col].lower()) not in SNG_EARLY:
                    x['p'][key] = r[col]
                    nocc += 1
        print(f'Wikidata（職業が格闘技の項目の日本語の名前）から付けた SNS: {nocc}')
    # 次に、海外の選手：記録サイト gidstats の選手ページの SNS（data/sns/gidstats.tsv、fetchers/sns_gidstats.py。作業9 2026-12-25）。無い方だけ足す。
    # data/sns/manual.tsv で gidstats を出典に確かめた選手を出発点に、同じ日（前後1日）の試合の相手をたどって結ぶ。
    # 結ぶのは、その相手の試合の日がこのサイトの試合の日と2つ以上合うときだけ。ng.tsv のアカウントは付けない
    _gid = os.path.join(DATA, 'sns', 'gidstats.tsv')
    if os.path.exists(_gid):
        GD, GN = {}, {}
        for r in read_tsv(_gid):
            fl = []
            for p_ in (r.get('fights') or '').split(';'):
                if ':' in p_:
                    d_, o_ = p_.split(':', 1)
                    fl.append((d_, o_))
            GD[r['url']] = (r.get('x') or '', r.get('instagram') or '', fl)
            GN[r['url']] = r.get('name') or ''
        sfights = collections.defaultdict(list)
        for e in ev:
            for b in bouts[e['event_id']]:
                f1, f2 = b.get('fighter1_id'), b.get('fighter2_id')
                if f1 and f2:
                    sfights[f1].append((e['date'], f2))
                    sfights[f2].append((e['date'], f1))

        def _near(d1, d2):
            try:
                return abs((datetime.date.fromisoformat(d1) - datetime.date.fromisoformat(d2)).days) <= 1
            except Exception:
                return False
        g2f, f2g = {}, {}
        for r in read_tsv(os.path.join(DATA, 'sns', 'manual.tsv')):
            m = re.match(r'https?://(?:www\.)?gidstats\.com(?:/[a-z]{2})?/fighters/([^/?#]+\.html)', r.get('source_url') or '')
            fid = r['fighter_id']
            if fid not in fout and len(OLDID.get(fid) or ()) == 1:
                fid = next(iter(OLDID[fid]))
            if m and fid in fout:
                u = 'https://gidstats.com/fighters/' + m.group(1)
                g2f[u], f2g[fid] = fid, u
        anchors0 = set(g2f.values())
        # 出発点を増やす：gidstats の英字の名前が、海外の記録サイトの選手番号で結んだ選手（data/sherdog/fighter_map.tsv）の名前と同じで、
        # 試合の日が2つ以上合う選手（RIZIN・UFC などの日本の選手。作業9 2026-12-25）。名前はどちらも1人だけのときだけ
        def _ek(s_):
            s_ = unicodedata.normalize('NFKD', s_ or '').encode('ascii', 'ignore').decode().lower()
            t_ = re.findall(r'[a-z]+', s_)
            return ' '.join(sorted(t_)) if len(t_) >= 2 else ''
        _sdk = collections.defaultdict(set)
        for r in read_tsv(os.path.join(DATA, 'sherdog', 'fighter_map.tsv')):
            m = re.match(r'/fighter/(.+)-\d+$', r.get('url') or '')
            fid = r['fighter_id']
            if fid not in fout and len(OLDID.get(fid) or ()) == 1:
                fid = next(iter(OLDID[fid]))
            if m and fid in fout:
                k_ = _ek(m.group(1).replace('-', ' '))
                if k_:
                    _sdk[k_].add(fid)
        # 英字だけの名前の選手（海外の大会の名前のままの選手）と、選手ページの英字の名前（p['en']）も使う（作業9 2026-12-25 7回目）
        for fid, v_ in fout.items():
            for s_ in ((v_ or [''])[0], ((PRO.get(fid) or {}).get('p') or {}).get('en') or ''):
                if s_ and re.fullmatch(r"[A-Za-zÀ-ÿĀ-žḀ-ỿ .'\-]+", s_):
                    k_ = _ek(s_)
                    if k_:
                        _sdk[k_].add(fid)
        _gk = collections.defaultdict(list)
        for u, nm_ in GN.items():
            k_ = _ek(nm_)
            if k_:
                _gk[k_].append(u)
        nname = 0
        for k_, us in _gk.items():
            fs = _sdk.get(k_) or ()
            if len(us) != 1 or len(fs) != 1:
                continue
            u, fid = us[0], next(iter(fs))
            if u in g2f or fid in f2g:
                continue
            gdates = [d_ for d_, _o in GD[u][2]]
            ov = len({dd for dd, _o in sfights.get(fid, ()) if any(_near(dd, g_) for g_ in gdates)})
            if ov >= 1:   # 英字の名前がどちらも1人だけで同じなら、試合の日が1つ合えば結ぶ（作業9 2026-12-25 7回目。前は2つ）
                g2f[u], f2g[fid] = fid, u
                nname += 1
        print(f'gidstats の選手ページを英字の名前と試合の日で結んだ選手: {nname}')

        # 試合の日が1つしか合わない選手（このサイトに試合が1つだけの海外の選手など）は、カタカナの名前をローマ字にして gidstats の英字の名前と
        # 似ているとき（0.6 以上）だけ結ぶ（作業9 2026-12-25 7回目。漢字の名前は比べられないので結ばない）
        def _gsimp(s_):
            s_ = re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s_ or '').encode('ascii', 'ignore').decode().lower())
            for a_, b_ in (('ou', 'o'), ('oo', 'o'), ('uu', 'u'), ('aa', 'a'), ('ii', 'i'), ('ee', 'e'), ('mb', 'nb'), ('mp', 'np'), ('mm', 'nm'),
                           ('jy', 'j'), ('sy', 'sh'), ('ty', 'ch'), ('si', 'shi'), ('ti', 'chi'), ('tu', 'tsu'), ('hu', 'fu'), ('v', 'b'), ('l', 'r')):
                s_ = s_.replace(a_, b_)
            return re.sub(r'(.)\1+', r'\1', s_)

        def _gname_ok(fid, u):
            ps_ = [p for p in re.split(r'[\s・･=＝“”"\'()（）.．]+', unicodedata.normalize('NFKC', (fout.get(fid) or [''])[0])) if p]
            rs_ = [bjjsame.romaji(p) for p in ps_]
            es_ = (GN.get(u) or '').split()
            if not rs_ or not es_ or any(r_ is None for r_ in rs_):
                return False
            a_ = {_gsimp(''.join(rs_)), _gsimp(''.join(reversed(rs_)))}
            b_ = {_gsimp(''.join(es_)), _gsimp(''.join(reversed(es_)))}
            return max(difflib.SequenceMatcher(None, x_, y_).ratio() for x_ in a_ for y_ in b_) >= 0.6

        def _gname_far(fid, u):
            # カタカナの名前のローマ字と gidstats の英字の名前がまったく違う（0.35 より下）ときは、試合の日が合っても結ばない
            # （試合の相手のたどり違いで、同じ大会の別の選手に結んだ例：スティーブン・クルト＝Tagir Machmudov など。作業9 2026-12-25 10回目）
            ps_ = [p for p in re.split(r'[\s・･=＝“”"\'()（）.．]+', unicodedata.normalize('NFKC', (fout.get(fid) or [''])[0])) if p]
            rs_ = [bjjsame.romaji(p) for p in ps_]
            es_ = (GN.get(u) or '').split()
            if not rs_ or not es_ or any(r_ is None for r_ in rs_):
                return False
            a_ = {_gsimp(''.join(rs_)), _gsimp(''.join(reversed(rs_)))}
            b_ = {_gsimp(''.join(es_)), _gsimp(''.join(reversed(es_)))}
            return max(difflib.SequenceMatcher(None, x_, y_).ratio() for x_ in a_ for y_ in b_) < 0.35
        def _trav():   # 試合の相手のたどり（名前のローマ字で結んだあとにもう一度回す。作業9 2026-12-26）
            for _minov in (2, 1):
              while True:
                  votes = collections.defaultdict(collections.Counter)
                  for u, fid in list(g2f.items()):
                      for d_, ou in (GD.get(u) or ('', '', []))[2]:
                          if ou in g2f or ou not in GD:
                              continue
                          opp = [o for dd, o in sfights.get(fid, ()) if _near(dd, d_)]
                          if len(opp) == 1:
                              votes[ou][opp[0]] += 1
                  new = 0
                  for ou, c in votes.items():
                      if len(c) != 1:
                          continue
                      fid, nv = next(iter(c.items()))
                      if fid in f2g:
                          continue
                      gdates = [d_ for d_, _o in GD[ou][2]]
                      ov = sum(1 for dd, _o in sfights.get(fid, ()) if any(_near(dd, g_) for g_ in gdates))
                      if (ov >= 2 and not _gname_far(fid, ou)) or (_minov == 1 and ov >= 1 and _gname_ok(fid, ou)):
                          g2f[ou], f2g[fid] = fid, ou
                          new += 1
                  if not new:
                      break
        _trav()
        # 試合の相手でたどれなかった選手：カタカナの名前のローマ字が gidstats の英字の名前と近く、試合の日が合う選手を結ぶ（作業9 2026-12-25 7回目）。
        # 近さ 0.85 以上ならこのサイトの試合の日が全部合うとき、0.73 以上なら3試合以上・半分以上の日が合うとき。候補が1つだけのときだけ
        def _gsim(fid, u):
            ps_ = [p for p in re.split(r'[\s・･=＝“”"\'()（）.．]+', unicodedata.normalize('NFKC', (fout.get(fid) or [''])[0])) if p]
            rs_ = [bjjsame.romaji(p) for p in ps_]
            es_ = (GN.get(u) or '').split()
            if not rs_ or not es_ or any(r_ is None for r_ in rs_):
                return 0.0
            a_ = {_gsimp(''.join(rs_)), _gsimp(''.join(reversed(rs_)))}
            b_ = {_gsimp(''.join(es_)), _gsimp(''.join(reversed(es_)))}
            return max(difflib.SequenceMatcher(None, x_, y_).ratio() for x_ in a_ for y_ in b_)
        _gbd = collections.defaultdict(set)
        for u, v_ in GD.items():
            if u in g2f or not (v_[0] or v_[1]):
                continue
            for d_, _o in v_[2]:
                try:
                    dd_ = datetime.date.fromisoformat(d_)
                except Exception:
                    continue
                for k_ in (-1, 0, 1):
                    _gbd[(dd_ + datetime.timedelta(k_)).isoformat()].add(u)
        nkana = 0
        _mmaf = {b.get(f'fighter{k}_id') for e in ev for b in bouts[e['event_id']] if not (b.get('rule') or '').strip() for k in ('1', '2')}   # 総合の試合のある選手だけ
        for fid, fl_ in sfights.items():
            if fid in f2g or fid not in _mmaf or not re.search(r'[ァ-ヶ]', (fout.get(fid) or [''])[0]):
                continue
            ds_ = {d_ for d_, _o in fl_}
            c_ = collections.Counter(u for d_ in ds_ for u in _gbd.get(d_, ()))
            best = []
            for u, n_ in c_.items():
                if u in g2f:
                    continue
                s_ = _gsim(fid, u)
                if (s_ >= 0.85 and n_ == len(ds_)) or (s_ >= 0.73 and n_ >= 3 and n_ * 2 >= len(ds_)):
                    best.append(u)
                elif s_ >= 0.7:
                    best.append(None)   # 近い名前の別の候補があるときは決めない
            if len(best) == 1 and best[0]:
                g2f[best[0]], f2g[fid] = fid, best[0]
                nkana += 1
        print(f'gidstats の選手ページを名前のローマ字と試合の日で結んだ選手: {nkana}')
        _n0 = len(g2f)
        _trav()   # 名前で結んだ選手からも、試合の相手をたどる（前は名前で結ぶ前の1回だけで、その相手が結ばれずに残っていた。作業9 2026-12-26）
        print(f'gidstats の選手ページを名前で結んだ選手の試合の相手から結んだ選手: {len(g2f) - _n0}')
        ngid = 0
        _ngh = {(r['handle'] or '').lower() for r in read_tsv(os.path.join(DATA, 'sns', 'ng.tsv'))} if os.path.exists(os.path.join(DATA, 'sns', 'ng.tsv')) else set()
        _hc = collections.Counter(v.lower() for u, fid in g2f.items() for v in (GD.get(u) or ('', '', []))[:2] if v)   # 2人以上の選手に結んだアカウントは付けない
        for u, fid in g2f.items():
            if fid in anchors0 or u not in GD:
                continue
            x = PRO.setdefault(fid, {'p': {}, 'b': [], 'src': []})
            for key, val in (('x', (GD.get(u) or ('', ''))[0]), ('ig', (GD.get(u) or ('', ''))[1])):
                if val and not x['p'].get(key) and val.lower() not in _ngh and _hc[val.lower()] == 1:
                    x['p'][key] = val
                    ngid += 1
        print(f'gidstats の選手ページから付けた SNS: {ngid}（結んだ選手 {len(g2f) - len(anchors0)}）')
        if os.environ.get('GID_DUMP'):  # 確かめ用：結んだ選手の一覧（作業9）
            with open(os.environ['GID_DUMP'], 'w', encoding='utf-8') as f_:
                for u, fid in g2f.items():
                    f_.write(f"{u}\t{fid}\t{(fout.get(fid) or [''])[0]}\t{int(fid in anchors0)}\t{GD.get(u, ('', '', []))[1]}\n")
    # 次に、団体公式の選手ページの SNS（data/sns/official_*.tsv、fetchers/sns_official.py）。名前がちょうど同じで、その団体に試合があり、
    # その名前の選手が1人だけのときに付ける。Wikidata で付いたものは変えず、選手名鑑（FIGHT BASE）のものより優先する
    def _pkey(pr):
        pr = (pr or '').lower()
        return 'k1' if pr.startswith('k1') or pr.startswith('krush') else pr
    OS = collections.defaultdict(lambda: {'x': set(), 'ig': set()})
    import glob as _glob
    # 自動の取り込みに入るが本人のものでないアカウント（data/sns/ng.tsv：name_ja, handle, reason。作業9 2026-12-25）
    SNG = {(norm(unicodedata.normalize('NFKC', r['name_ja'] or '')), (r['handle'] or '').lower()) for r in read_tsv(os.path.join(DATA, 'sns', 'ng.tsv'))} if os.path.exists(os.path.join(DATA, 'sns', 'ng.tsv')) else set()
    for r in [r for fn in sorted(_glob.glob(os.path.join(DATA, 'sns', 'official_*.tsv'))) for r in read_tsv(fn)]:
        k = (_pkey(r['promotion']), norm(unicodedata.normalize('NFKC', r['name_ja'] or '')))
        for col in ('x', 'instagram'):
            if (k[1], (r.get(col) or '').lower()) in SNG:
                r[col] = ''
        if r.get('x'):
            OS[k]['x'].add(r['x'])
        if r.get('instagram'):
            OS[k]['ig'].add(r['instagram'])
    if OS:
        cand = collections.defaultdict(set)
        candb = collections.defaultdict(set)   # 試合の欄に書かれた名前（リングネームなど。選手ページの名前が本名のとき）→ 選手番号（作業9 2026-12-26）
        for e in ev:
            for b in bouts[e['event_id']]:
                for k in ('1', '2'):
                    fid = b.get(f'fighter{k}_id')
                    if fid:
                        nmk = norm(unicodedata.normalize('NFKC', fighters.get(fid) or b.get(f'fighter{k}') or ''))
                        cand[(_pkey(e.get('promotion')), nmk)].add(fid)
                        bnk = norm(unicodedata.normalize('NFKC', b.get(f'fighter{k}') or ''))
                        if bnk and bnk != nmk:
                            candb[(_pkey(e.get('promotion')), bnk)].add(fid)
                        if b.get('rule') not in ('柔術', 'グラップリング'):
                            cand[('any', nmk)].add(fid)   # DATA MMA（data/sns/official_datamma.tsv）は団体を問わず、柔術以外の試合がある同じ名前の選手が1人だけのとき
        wsfid = {fid for fid, x in PRO.items() if WSNS.get((x.get('w') or [{}])[0].get('page') or '')}
        # 名前の書き方が少し違うだけの組（髙/高・﨑/崎などの異体字、“KID”のような引用符の中のあだ名の有る無し、&quot; などの文字参照）も、
        # その団体に試合がある選手が1人に決まれば付ける（作業9 2026-12-25）
        def _okey(s):
            s = unicodedata.normalize('NFKC', html.unescape(s or '')).translate(ITAIJI)
            s = re.sub(r'[“”"\'’‘「」『』][^“”"\'’‘「」『』]{1,20}[“”"\'’‘「」『』]', '', s)
            return norm(re.sub(r'[\s・･=＝.\-☆★♡&＆]', '', s))
        cand2 = collections.defaultdict(set)
        for (pk0, nmk), fs0 in cand.items():
            for fid0 in fs0:
                cand2[(pk0, _okey(fighters.get(fid0) or nmk))].add(fid0)
        OS2 = collections.defaultdict(lambda: {'x': set(), 'ig': set()})
        for k, v in OS.items():
            if len(cand.get(k) or ()) == 0:
                k2 = (k[0], _okey(k[1]))
                OS2[k2]['x'] |= v['x']
                OS2[k2]['ig'] |= v['ig']
        for k2, v in OS2.items():
            if len(cand2.get(k2) or ()) == 1:
                OS[('~',) + k2] = v
                cand[('~',) + k2] = cand2[k2]
        # 公式の名前がその団体の試合の欄の名前（リングネーム）と同じで、選手ページの名前（本名）とは違う選手も、
        # その団体にその名前で出た選手が1人に決まり、同じ名前の選手ページがその団体に無いときは付ける
        # （RIZIN の「ベンジャミン」＝水杉泰誠・「秀義」＝岡本秀義 など。作業9 2026-12-26）
        _okd = {k2 for k2 in OS2 if len(cand2.get(k2) or ()) == 1}
        _bk = collections.defaultdict(list)
        for k, v in list(OS.items()):
            if k[0] in ('~', 'any') or len(cand.get(k) or ()) or (k[0], _okey(k[1])) in _okd:
                continue
            fs = candb.get(k) or set()
            if len(fs) == 1:
                _bk[next(iter(fs))].append((k, v))
        for fid, kvs in _bk.items():
            # 2つの団体の公式で違うアカウントのときは決めない（RISE と RIZIN の「愛翔」など）
            if len({(tuple(sorted(v['x'])), tuple(sorted(v['ig']))) for _k, v in kvs}) > 1:
                continue
            for k, v in kvs:
                OS[('b',) + k] = v
                cand[('b',) + k] = {fid}
        print(f'団体公式の名前を試合の欄の名前（リングネーム）で結んだ選手: {sum(1 for k in OS if k[0] == "b")}')
        if os.environ.get('SNS_B_DUMP'):  # 確かめ用（作業9）
            with open(os.environ['SNS_B_DUMP'], 'w', encoding='utf-8') as f_:
                for k in OS:
                    if k[0] == 'b':
                        f_.write(f"{k[1]}\t{k[2]}\t{next(iter(cand[k]))}\t{fighters.get(next(iter(cand[k]))) or ''}\t{','.join(OS[k]['x'])}\t{','.join(OS[k]['ig'])}\n")
        nos = 0
        for k, v in OS.items():
            fs = cand.get(k) or set()
            if len(fs) != 1:
                continue
            fid = next(iter(fs))
            x = PRO.setdefault(fid, {'p': {}, 'b': [], 'src': []})
            for key in ('x', 'ig'):
                if fid in wsfid and x['p'].get(key):
                    continue   # Wikidata で付いたものは変えない（無い方だけ足す）
                if len(v[key]) == 1:
                    x['p'][key] = next(iter(v[key]))
            nos += 1
        print(f'団体公式の選手ページから付けた SNS: {nos}')
    # 英字の名前のページが日本語の名前のページにつながって（data/en_links.tsv・en_links_manual.tsv・same_person.tsv）番号が変わったとき、
    # manual.tsv の古い番号（英字の名前の番号）を、つないだ先の日本語の名前のページに付け直すための表（作業9 2027-01-01。
    # クレイグ・ハッチソン・コール・アバテ・杉野亜蓮・龍之介〔中島龍之介〕ほかの SNS が、番号が変わって消えていた）
    _ENID = collections.defaultdict(set)
    _nh = lambda s_: 'n' + hashlib.md5(norm((s_ or '').strip()).encode()).hexdigest()[:9]
    _nm2f = collections.defaultdict(set)
    for _f, _v in fout.items():
        _nm2f[norm((_v[0] if isinstance(_v, (list, tuple)) else (_v.get('name') if isinstance(_v, dict) else '')) or '')].add(_f)
    for _fn, _a, _b in (('en_links.tsv', 'name_en', 'name_ja'), ('en_links_manual.tsv', 'name_en', 'name_ja'), ('same_person.tsv', 'name', 'to')):
        if os.path.exists(os.path.join(DATA, _fn)):
            for r in read_tsv(os.path.join(DATA, _fn)):
                if r.get(_a) and r.get(_b):
                    _t = {i for i in ({_nh(r[_b])} | _nm2f.get(norm(r[_b].strip()), set())) if i in fout}
                    _ENID[_nh(r[_a])] |= _t
    # 最後に、出典で確かめて手で足した SNS（data/sns/manual.tsv：fighter_id, x, instagram, source_url）。いちばん優先する
    _nenid = 0
    for r in read_tsv(os.path.join(DATA, 'sns', 'manual.tsv')):
        if r['fighter_id'] not in fout and len(OLDID.get(r['fighter_id']) or ()) == 1:   # 名前をそろえて消えた選手ページの番号は、まとめ先に付ける
            r['fighter_id'] = next(iter(OLDID[r['fighter_id']]))
        if r['fighter_id'] not in fout and len(_ENID.get(r['fighter_id']) or ()) == 1:
            # 英字の名前から日本語の名前につないで消えた番号：つないだ先に、まだ無い方だけ付ける（つないだ先の今の SNS は変えない）
            fid = next(iter(_ENID[r['fighter_id']]))
            x = PRO.setdefault(fid, {'p': {}, 'b': [], 'src': []})
            for key, col in (('x', 'x'), ('ig', 'instagram')):
                if r.get(col) and not x['p'].get(key):
                    x['p'][key] = r[col].lstrip('@')
                    _nenid += 1
            continue
        fid = alias_id(r['fighter_id']) if 'alias_id' in globals() else r['fighter_id']
        x = PRO.setdefault(fid, {'p': {}, 'b': [], 'src': []})
        if r.get('x'):
            x['p']['x'] = r['x'].lstrip('@')
        if r.get('instagram'):
            x['p']['ig'] = r['instagram'].lstrip('@')
    print(f'manual.tsv の SNS で、英字の名前から日本語の名前につないで番号が変わったページに付けた: {_nenid}')
    # data/sns/ng.tsv の name_ja の欄に選手番号（f01234・n0123abcd）を書いた行は、その選手ページだけからそのアカウントを外す
    # （同じ名前の別の選手が2ページあり、名前で外すと本人のページからも消えるとき。作業9 2026-12-26）
    if os.path.exists(os.path.join(DATA, 'sns', 'ng.tsv')):
        for r in read_tsv(os.path.join(DATA, 'sns', 'ng.tsv')):
            fid = (r.get('name_ja') or '').strip()
            if not re.fullmatch(r'[fn][0-9a-f]{5,9}', fid):
                continue
            if fid not in fout and len(OLDID.get(fid) or ()) == 1:
                fid = next(iter(OLDID[fid]))
            x = PRO.get(fid)
            if not x:
                continue
            for key in ('x', 'ig'):
                if (x['p'].get(key) or '').lower() == (r.get('handle') or '').lstrip('@').lower():
                    x['p'].pop(key, None)
    # X のアカウント名は英数字と _ の15文字まで。それより長いもの・ほかの文字の入るもの（Wikidata などで Instagram の名前が X の欄に
    # 入っていたもの）は X としては付けない。Instagram の名前の終わりの「.」（文の句点が混ざったもの）は外す（作業9 2027-01-01）
    for x in PRO.values():
        p = x.get('p') or {}
        if p.get('x') and not re.fullmatch(r'[A-Za-z0-9_]{1,15}', p['x']):
            p.pop('x', None)
        if p.get('ig') and p['ig'].endswith('.'):
            p['ig'] = p['ig'].rstrip('.')
    fdates = collections.defaultdict(set)   # 選手ごとの、このサイトにある試合の日（名前だけの選手も）
    for e in ev:
        for b in bouts[e['event_id']]:
            for k in ('1', '2'):
                if b.get(f'fighter{k}_id'):
                    fdates[b[f'fighter{k}_id']].update(profiles.near(e['date']))
    for fid in SDBIRTH:
        if fid in fout:
            PRO.setdefault(fid, {'p': {}, 'b': [], 'src': []})
    DOPP = collections.defaultdict(list)   # (日, 相手の名前) → (選手番号, 選手の名前)。記事の試合が別の選手番号・別の書き方でこのサイトにあるかを見る
    for e in ev:
        for b in bouts[e['event_id']]:
            for k, o in (('1', '2'), ('2', '1')):
                DOPP[(e['date'], norm(alias(b.get(f'fighter{o}') or '')))].append((b.get(f'fighter{k}_id') or '', norm(alias(b.get(f'fighter{k}') or ''))))
    wopp = lambda w: norm(alias(re.sub(r'\s*[（(][^）)]*[）)]\s*$', '', re.sub(r'^[\W_]*\s', '', w.get('opponent') or '')).strip()))
    TODAY_JST = (datetime.datetime.utcnow() + datetime.timedelta(hours=9)).strftime('%Y-%m-%d')
    for fid, r in PRO.items():
        have = set(fdates.get(fid, ()))
        have.update(x[0] for x in wextra.get(fid, []))
        fnm = {norm(alias(x0)) for x0 in (fout.get(fid) or ['', ''])[:2] if x0}
        if r.get('w'):
            fnm.add(norm(alias(wpn(r['w'][0].get('page') or ''))))
            for w in r['w']:   # 記事の試合が、同じ名前の別の選手番号（キックは名前だけの選手 など）でこのサイトにあれば「このサイトにない試合」に出さない
                wo = wopp(w)
                if wo and any(i0 == fid or nm0 in fnm or WCHK.get(i0) is r['w'] for dd in profiles.near(w['date']) for i0, nm0 in DOPP.get((dd, wo), ())):
                    have.add(w['date'])
        if SDBIRTH.get(fid):   # 生年月日は海外の記録サイトを優先
            r['p']['birth'] = SDBIRTH[fid]
        pr = {k: (gym_show(GNAME(v)) if k == 'gym' else v) for k, v in r['p'].items() if k not in ('ja', 'h', 'u')}
        with open(os.path.join(OUT, 'pr', f'{fid}.json'), 'w', encoding='utf-8') as fp:
            xs = profiles.extras(r, have)
            got = {x0[0] for x0 in xs} | have
            for w in r.get('w', []):
                if w['date'] in got or w['date'] > TODAY_JST:   # 同じ日の試合を2回出さない・まだ行われていない試合（記事の「試合前」）は出さない
                    continue
                got.add(w['date'])
                meth = w.get('method') or ''
                rd = re.search(r'(\d+)R\s*(\d+:\d{2})?', meth)
                sec = w.get('section') or ''
                kind = '総合' if re.search(r'総合|MMA', sec) else 'キック' if re.search(r'キック|シュート|ムエタイ', sec) else ''
                xs.append([w['date'], WRES.get((w.get('result') or '')[:1], ''), re.sub(r'^[\W_]*\s', '', w.get('opponent') or '').strip(), meth, re.sub(r'\s*【[^】]*】', '', w.get('event') or '').strip(), '', kind, 'w'])
            xs = [x0 for x0 in xs if (x0[0] or '') <= TODAY_JST]   # まだ行われていない試合は出さない
            xs.sort(reverse=True)
            json.dump({'p': pr, 's': sorted(set(r['src'])), 'x': xs}, fp, ensure_ascii=False, separators=(',', ':'))

    # Wikipedia の戦績表との突き合わせ（_site/data/wiki_check.tsv）：同じ日・同じ相手の試合で、勝敗が食い違うもの・このサイトで勝者が空のもの
    chk = []
    ok_n = 0
    for e in ev:
        for b in bouts[e['event_id']]:
            for k, o in (('1', '2'), ('2', '1')):
                fid = b.get(f'fighter{k}_id')
                ws = (PRO.get(fid) or {}).get('w') if fid else None
                if not ws:   # 記事が別の選手番号に付いたとき（同じ名前で総合は選手番号、キックは名前だけ など）は、試合の名前で記事の戦績表を引く
                    ws = WROWS.get(norm(alias(b.get(f'fighter{k}') or '')))
                if not ws and fid:
                    ws = WCHK.get(fid)
                if not ws:
                    continue
                dd = set(profiles.near(e['date']))
                on = norm(alias(b.get(f'fighter{o}') or ''))
                for w in ws:
                    if w['date'] not in dd:
                        continue
                    wo = norm(alias(re.sub(r'\s*[（(][^）)]*[）)]\s*$', '', re.sub(r'^[\W_]*\s', '', w.get('opponent') or '')).strip()))
                    if not wo or not (wo == on or wo in on or on in wo):
                        continue
                    wr = WRES.get((w.get('result') or '')[:1], '')
                    if 'エキシビション' in (w.get('section') or '') + (b.get('method') or '') and not b.get('winner'):   # エキシビション（記事は△、このサイトは勝者なし）は一致とみなす
                        wr = ''
                    ours = 'win' if b.get('winner') == k else 'loss' if b.get('winner') == o else 'draw' if b.get('winner') in ('d', 'draw') else ''
                    if wr and ours and wr != ours:
                        chk.append(['食い違い', e['event_id'], e['date'], b.get('match_no'), b.get(f'fighter{k}'), b.get(f'fighter{o}'), ours, wr, w['page']])
                    elif wr and not ours and b.get('winner') not in ('nc',):
                        chk.append(['勝者が空', e['event_id'], e['date'], b.get('match_no'), b.get(f'fighter{k}'), b.get(f'fighter{o}'), ours, wr, w['page']])
                    else:
                        ok_n += 1
                    break
    with open(os.path.join(OUT, 'data', 'wiki_kick_added.tsv'), 'w', encoding='utf-8') as fp:   # Wikipedia の戦績表から足した2009年以前のキックの試合の一覧（確かめる用。96回目）
        fp.write('event_id\tdate\tevent\tfighter1\tfighter2\twinner\tmethod\tsrc\n')
        for row in globals().get('KW_LOG', []):
            fp.write('\t'.join(row) + '\n')
    with open(os.path.join(OUT, 'data', 'wiki_check.tsv'), 'w', encoding='utf-8') as fp:
        fp.write('kind\tevent_id\tdate\tmatch_no\tfighter\topponent\tours\twiki\tpage\n')
        for c in chk:
            fp.write('\t'.join(str(x or '') for x in c) + '\n')
    with open(os.path.join(OUT, 'data', 'dropped_events.tsv'), 'w', encoding='utf-8') as fp:
        fp.write('event_id\tdate\tpromotion\tname\tbouts\tfirst\trule\tsources\n')
        for k, e, n, b in DROPPED:
            fp.write('\t'.join(re.sub(r'[\t\n]', ' ', str(x or '')) for x in (k, e.get('date'), e.get('promotion'), e.get('name'), n, f"{b.get('fighter1')} vs {b.get('fighter2')}", b.get('rule'), e.get('sources'))) + '\n')
    with open(os.path.join(OUT, 'data', 'sameday_name_main.tsv'), 'w', encoding='utf-8') as fp:   # 作業5 2026-12-26
        fp.write('promotion\tdate\tkept_id\tkept_name\tid_without_name_fix\tname_before_fix\n')
        for x in SAMEDAY_NAME:
            fp.write('\t'.join(re.sub(r'[\t\n]', ' ', str(v or '')) for v in x) + '\n')
    with open(os.path.join(OUT, 'data', 'ibjjf_reading_links.tsv'), 'w', encoding='utf-8') as fp:   # 作業8 2026-12-30
        fp.write('event_id\tmatch_no\tname_en\tgym\tfrom_page\tto_page\tname_ja\n')
        for x in _RDLINK:
            fp.write('\t'.join(re.sub(r'[\t\n]', ' ', str(v or '')) for v in x) + '\n')
    with open(os.path.join(OUT, 'data', 'fixes_multi.tsv'), 'w', encoding='utf-8') as fp:
        fp.write('event_id\tmatch_no\tfield\tvalue\tsource\thits\n')
        for r in FIXMULTI:
            fp.write('\t'.join(re.sub(r'[\t\n]', ' ', str(r.get(k) or '')) for k in ('event_id', 'match_no', 'field', 'value', 'source', 'hits')) + '\n')
    with open(os.path.join(OUT, 'data', 'fixes_gone.tsv'), 'w', encoding='utf-8') as fp:   # 当たった試合が全部 exclude.tsv で消えて効いていない訂正（作業5 2027-01-02）
        fp.write('event_id\tmatch_no\tfield\tvalue\thits\tsource\n')
        for f in FIXGONE:
            fp.write('\t'.join(str(f.get(c) or '').replace('\t', ' ').replace('\n', ' ') for c in ('event_id', 'match_no', 'field', 'value', 'hits', 'source')) + '\n')
    with open(os.path.join(OUT, 'data', 'fixes_unmatched.tsv'), 'w', encoding='utf-8') as fp:
        fp.write('event_id\tmatch_no\tfield\tvalue\n')
        for f in FIXMISS:
            fp.write(f"{f['event_id']}\t{f['match_no']}\t{f['field']}\t{f['value']}\n")
        for f in EVFIXMISS:
            fp.write(f"{f.get('event_id')}\tevent_fixes\t{f.get('field')}\t{f.get('value')}\n")
    # JBJJF のトーナメント表の参加2人の区分の大会（jb…）は、出典の【公式結果】の記事の住所でサイトの大会を引き、まとめた大会として数える
    # （試合はほかの取り込みですでにあり、jb… の番号の所属の行が no_event に約2万行数えられていた。作業5 2026-12-31）
    _jbsrc = {}
    for e in ev:
        for u in (e.get('sources') or '').split():
            _jbsrc.setdefault(u.rstrip('/'), e['event_id'])
    for e in read_tsv(os.path.join(DATA, 'auto', 'jbjjf_small', 'events.tsv')):
        _k = next((_jbsrc[u.rstrip('/')] for u in (e.get('sources') or '').split() if u.rstrip('/') in _jbsrc), None)
        if _k and e['event_id'] not in bout_out:
            EVMERGED.setdefault(e['event_id'], _k)
    with open(os.path.join(OUT, 'data', 'gyms_unmatched.tsv'), 'w', encoding='utf-8') as fp:
        # note 列（87回目）：same_gym＝その大会（同じ試合番号）の選手にすでに同じ所属が入っている（名前の違う2つの出典の行で、害は無い）、
        # no_event＝その大会番号がサイトに無い（ほかの大会にまとめた・グラップリングだけで載せない大会）。空のものが本当に当たっていない行
        fp.write('event_id\tmatch_no\tname\tgym\tnote\n')
        nun = nreal = 0
        gk2 = lambda x: re.sub(r'[\s.．・･\-‐]', '', unicodedata.normalize('NFKC', x or '')).lower()
        for eid0, no0, nm0, k0, g0 in GYM_ROWS:
            if (eid0, k0) not in GYM_USED:
                rows0 = bout_out.get(eid0)
                _t = eid0
                for _ in range(5):
                    if _t in EVMERGED:
                        _t = EVMERGED[_t]; OE2E[eid0].add(_t)
                if rows0 is None and eid0 in OE2E:
                    # まとめられた大会のもとの番号の行：まとめ先の大会で同じ名前の選手に同じ所属が入っていれば merged_same_gym、ほかは merged（作業8 2026-12-27。
                    # 前は no_event に数えていて、見張りの「大会が無い」が 1,260行と多く見えた）
                    _nm = gk2(nm0)
                    note = 'merged_same_gym' if any(gk2(g0) and (_nm == gk2(r0[2]) and gk2(g0) == gk2(r0[16]) or _nm == gk2(r0[4]) and gk2(g0) == gk2(r0[17])) for t0 in OE2E[eid0] for r0 in bout_out.get(t0, [])) else 'merged'
                elif rows0 is None:
                    note = 'no_event'
                else:
                    cand = [r0 for r0 in rows0 if not no0 or str(r0[0]) == str(no0)]
                    note = 'same_gym' if any(gk2(g0) and gk2(g0) in (gk2(r0[16]), gk2(r0[17])) for r0 in cand) else ''
                fp.write(f'{eid0}\t{no0}\t{nm0}\t{g0}\t{note}\n'); nun += 1; nreal += not note
    print(f'data/gyms.tsv で、どの試合の選手にも当たらなかった行: {nun}（_site/data/gyms_unmatched.tsv。note 列が空の本当に当たっていない行は {nreal}）')
    with open(os.path.join(OUT, 'data', 'sherdog_changes.tsv'), 'w', encoding='utf-8') as fp:
        fp.write('event_id\tmatch_no\tfighter1\tfighter2\tfield\tbefore\tafter\n')
        for c in SDCHG:
            fp.write('\t'.join(str(x or '') for x in c) + '\n')
    print(f'海外の記録サイトに合わせて直した項目: {len(SDCHG)}（勝敗 {sum(c[4] == "winner" for c in SDCHG)}）')
    print(f'Wikipedia の戦績表との突き合わせ: 一致 {ok_n}・食い違い {sum(c[0] == "食い違い" for c in chk)}・勝者が空 {sum(c[0] == "勝者が空" for c in chk)}')

    # 選手ごとの静的ページ
    for fid, _v in fout.items():
        if fid not in STATIC:   # 柔術だけの選手などは静的ページを作らない（画面はサイト内で表示）
            continue
        name = _v[0]
        lst = sorted(e_by.get(fid, []), key=lambda x: x[0]['date'], reverse=True)
        w = l = d = nc = 0
        bxw = collections.Counter()   # ボクシングの世界タイトルマッチの勝ち負け
        kw = collections.Counter()   # キックなど MMA 以外のプロの試合の勝ち負け（MMA の試合が無い選手の戦績に使う）
        rows = []
        for e, b, side in lst:
            win = b.get('winner') or ''
            ok = 'o'
            ama = e.get('promotion') in (site.get('amateur_promotions') or [])
            c1 = 0 if (b.get('rule') or ama) else 1          # 柔術・グラップリング・エキシビション・アマチュアは戦績に数えない
            x1 = e.get('promotion') == 'boxing_world' and not b.get('_bxo')   # ボクシングの世界戦はキックの戦績と分けて数える（作業J）
            if x1:
                bxw[{str(side): '勝', 'draw': '分', 'nc': '無効試合'}.get(win, '敗')] += 1
            k1 = 1 if (not ama and not x1 and b.get('rule') in ('キック', 'ボクシング', 'ラウェイ') and not b.get('_sbama') and not AMA_BOUT.search((b.get('weight') or '') + ' ' + (b.get('title') or ''))) else 0   # プロの大会の中のアマチュアの試合も数えない（107回目）
            if win == str(side): w += c1; kw['w'] += k1; r = '勝'; ok = 'w'
            elif win in ('1', '2'): l += c1; kw['l'] += k1; r = '負'; ok = 'l'
            elif win == 'draw': d += c1; kw['d'] += k1; r = '分'
            elif win == 'nc': nc += c1; kw['nc'] += k1; r = '無効'
            else: r = '—'
            rtag = f'<span class="unc">{html.escape(b["rule"] or "アマチュア")}・戦績に数えない</span>' if (b.get('rule') or ama) else ''
            ok2 = '2' if side == 1 else '1'
            oid = b.get(f'fighter{ok2}_id'); on = html.escape(b[f'fighter{ok2}'])
            opp = f'<a class="u nb" href="{fhref(oid)}">{on}</a>' if oid and oid in fout else f'<span class="nb">{on}</span>'
            rows.append((e['date'], f'<tr><td><span class="rs {ok}">{r}</span></td><td>{opp}</td><td><a class="u" href="../e/{e["event_id"]}.html">{html.escape(e["name"])}</a></td>'
                        f'<td class="num">{html.escape(e["date"])}</td><td>{html.escape(b.get("method") or "")}{rtag}</td><td class="num">{html.escape(rt(b))}</td></tr>'))
        # 所属の変遷（試合ごとの所属を古い順にたどり、変わったところで区切る）
        ghist = []
        for e, b, side in sorted(lst, key=lambda x: x[0]['date']):
            g = b.get(f'gym{side}') or ''
            if not g:
                continue
            if ghist and ghist[-1][0] == g:
                ghist[-1][2] = e['date']
            else:
                ghist.append([g, e['date'], e['date']])
        # リングネームの変遷（試合ごとの表記。空白・中黒の違いと、日本語名の選手の英字表記は数えない）
        # 1試合だけの表記（誤記・表記ゆれのことが多い）は数えず、2試合以上で使われた名前だけでたどる
        nkey = lambda x: unicodedata.normalize('NFKC', re.sub(r'[\s・･=＝.．"“”\'’]', '', x or '')).lower()
        jp = re.search(r'[぀-ヿ一-鿿]', name or '')
        ncnt = collections.Counter(nkey(b.get(f'fighter{side}')) for e, b, side in lst)
        nhist = []
        for e, b, side in sorted(lst, key=lambda x: x[0]['date']):
            n0 = (b.get(f'fighter{side}') or '').strip()
            if not n0 or (jp and not re.search(r'[぀-ヿ一-鿿]', n0)) or ncnt[nkey(n0)] < 2:
                continue
            # 同じ名前は1行にまとめ、最初に使った日と最後に使った日を出す
            hit = next((x for x in nhist if nkey(x[0]) == nkey(n0)), None)
            if hit:
                hit[2] = e['date']
            else:
                nhist.append([n0, e['date'], e['date']])
        if len({nkey(x[0]) for x in nhist}) >= 2:
            gym_name = ('<h2 class="sec">リングネームの変遷</h2><div class="tbl"><table><thead><tr><th>名前（試合での表記）</th><th class="num">期間（試合の日付）</th></tr></thead><tbody>'
                        + ''.join(f'<tr><td>{html.escape(n)}</td><td class="num">{a[:7].replace("-", ".")}{"" if a[:7] == z[:7] else "〜" + z[:7].replace("-", ".")}</td></tr>' for n, a, z in reversed(nhist))
                        + '</tbody></table></div>')
        else:
            gym_name = ''
        gym_html = ''
        if ghist:
            gseen = []
            for g, a, z in reversed(ghist):
                if g not in gseen:
                    gseen.append(g)
            gym_html = ('<h2 class="sec">所属</h2><div class="tbl"><table><tbody>'
                        + ''.join(f'<tr><td>{html.escape(g)}</td></tr>' for g in gseen)
                        + '</tbody></table></div>')
        pod_html = ''
        if PF.get(fid):
            PLB = {'1': '優勝', '2': '準優勝', '3': '3位'}
            pod_html = (f'<h2 class="sec">入賞歴（{len(PF[fid])}）</h2><div class="tbl"><table><thead><tr><th>順位</th><th>階級</th><th>大会</th><th class="num">日付</th><th>所属</th></tr></thead><tbody>'
                        + ''.join(f'<tr><td>{PLB.get(x[3], html.escape(x[3]))}</td><td>{html.escape(div_ja(x[2]))}</td><td><a class="u" href="../e/{x[1]}.html">{html.escape(ev_by_id[x[1]]["name"])}</a></td><td class="num">{html.escape(x[0])}</td><td>{html.escape(x[4])}</td></tr>' for x in PF[fid])
                        + '</tbody></table></div>')
        pp = (PRO.get(fid) or {}).get('p') or {}
        same = ([f'https://x.com/{pp["x"]}'] if pp.get('x') else []) + ([f'https://www.instagram.com/{pp["ig"]}/'] if pp.get('ig') else [])
        if same:
            gym_name = ('<p class="sub">' + '　'.join(f'<a class="u" href="{html.escape(u)}" target="_blank" rel="noopener">{"X" if "x.com" in u else "Instagram"}：@{html.escape(pp["x"] if "x.com" in u else pp["ig"])}</a>' for u in same) + '</p>') + gym_name
        bd = ((PRO.get(fid) or {}).get('p') or {}).get('birth') or ''
        mb = re.search(r'(\d{4})\D+(\d{1,2})\D+(\d{1,2})', bd)
        if mb:   # 年齢は毎日のビルドで計算し直すので、誕生日が来れば自動で増える（画面でも見るたびに計算する）
            td = datetime.date.today()
            age = td.year - int(mb[1]) - ((td.month, td.day) < (int(mb[2]), int(mb[3])))
            gym_name = f'<p class="sub">生年月日：{html.escape(bd)}（{age}歳）</p>' + gym_name
        gym_html = gym_name + gym_html + pod_html + (('<h2 class="sec">主な試合結果</h2><p class="sub" style="font-size:13px">勝ち負けまで分かる試合だけを載せています。柔術の大会は、トーナメント表が残っていない大会が多いため、入賞していても試合の記録がないことがあります（入賞は上の「入賞歴」にすべて載せています）。</p>' if pod_html else '<h2 class="sec">全試合</h2>') if (gym_name or gym_html or pod_html) else '')
        rec = f'{w}勝{l}敗{d}分' + (f'{nc}無効試合' if nc else '')
        if not (w or l or d or nc) and sum(kw.values()):   # MMA の試合が無く、キックなどの試合がある選手は、そちらの戦績を出す
            rec = f'キック {kw["w"]}勝{kw["l"]}敗{kw["d"]}分' + (f'{kw["nc"]}無効試合' if kw['nc'] else '')
        elif not (w or l or d or nc) and bxw:
            rec = f'世界タイトルマッチ {bxw["勝"]}勝{bxw["敗"]}敗{bxw["分"]}分' + (f'{bxw["無効試合"]}無効試合' if bxw['無効試合'] else '')
        note = '※日本で開かれた大会・日本の団体の大会と、世界の主要団体（UFC・ONE・PFL・Bellatorなど）での試合の戦績です。そのほかの海外の大会での試合は含みません'
        if fid in wrec:
            r0 = wrec[fid]
            rec = f'通算 {r0["wins"]}勝{r0["losses"]}敗{r0["draws"]}分' + (f'{r0["no_contests"]}無効試合' if r0['no_contests'] not in ('0', '') else '')
            note = (f'通算戦績はWikipedia「<a class="u" href="{html.escape(r0["source_url"])}">{html.escape(r0["wiki_title"])}</a>」の戦績表によります（海外の試合を含む）。印のついた試合はWikipediaからの記録です。'
                    if r0.get('wiki_title') else '通算戦績は海外の大会を含むプロの全試合です。印のついた試合は、このサイトに大会がない試合です。')
            RS = {'win': ('w', '勝'), 'loss': ('l', '負'), 'draw': ('o', '分'), 'nc': ('o', '無効')}
            for x in wextra.get(fid, []):
                c, t = RS.get(x[1], ('o', '—'))
                rows.append((x[0], f'<tr><td><span class="rs {c}">{t}</span></td><td><span class="nb">{html.escape(x[2])}</span></td><td>{html.escape(x[4])}<span class="unc">{'Wikipedia' if r0.get('wiki_title') else '海外の大会'}</span></td>'
                                   f'<td class="num">{html.escape(x[0])}</td><td>{html.escape(x[3])}</td><td class="num"></td></tr>'))
        SPORT = {'': '総合格闘技', 'アマチュア（MMA）': '総合格闘技', 'キック': 'キックボクシング', 'グラップリング': 'グラップリング', '柔術': '柔術', 'ボクシング': 'ボクシング', 'ラウェイ': 'ラウェイ', '空道・その他': '空道', 'UWF': 'UWF', '異種格闘技戦': '異種格闘技戦'}
        sc = collections.Counter(SPORT[b.get('rule') or ''] for e, b, s in lst if (b.get('rule') or '') in SPORT)
        sport = '・'.join(k for k, v in sc.most_common(2) if v * 4 >= max(sc.values())) if sc else '総合格闘技'
        base_u = site['base_url'].rstrip('/') + '/'
        ld = [{'@context': 'https://schema.org', '@type': 'ProfilePage', 'url': base_u + f'f/{fid}.html', 'name': f'{name}の戦績',
               'mainEntity': dict({'@type': 'Person', 'name': name, 'description': f'{sport}の選手。戦績 {rec}'}, **({'sameAs': same} if same else {}))},
              {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
                  {'@type': 'ListItem', 'position': 1, 'name': 'トップ', 'item': base_u},
                  {'@type': 'ListItem', 'position': 2, 'name': name, 'item': base_u + f'f/{fid}.html'}]}]
        if not fid.startswith('f'):   # 名前だけの選手のページ（5万以上）は、サイト全体の大きさ（GitHub Pages は1GBまで）のため、パンくずの構造化データを付けない（作業G 2026-12-15）
            ld = ld[:1]
        page = (head(site, f'{name}の戦績｜日本格闘技戦績録', f'{name}（{sport}）の戦績 {rec}。全{len(lst)}試合の結果と出典。', f'f/{fid}.html', '../', ld) + static_header('../') +
                f'<main class="wrap"><p class="crumb"><a class="lnk" href="../index.html">トップ</a>　›　<a class="lnk" href="../index.html#fighters">選手</a></p>'
                f'<div class="ph"><div><h1>{html.escape(name)}</h1><p class="sub">{rec}{"　所属：" + html.escape(ghist[-1][0]) if ghist else ""}</p><p class="sub" style="font-size:13px;color:var(--fg3)">{note}</p></div></div>'
                + gym_html +
                f'<div class="tbl"><table><thead><tr><th>結果</th><th>対戦相手</th><th>大会</th><th class="num">日付</th><th>決まり手</th><th class="num">R・時間</th></tr></thead><tbody>{"".join(h for d, h in sorted(rows, key=lambda t: t[0], reverse=True))}</tbody></table></div></main>'
                + foot(site, len(ev_list), n_b))
        with open(os.path.join(OUT, 'f', f'{fid}.html'), 'w', encoding='utf-8') as fp:
            fp.write(slim(page))
        urls.append(f'f/{fid}.html')

    # 団体ごとの静的ページ（大会の一覧。年ごと・新しい順）
    os.makedirs(os.path.join(OUT, 'p'), exist_ok=True)
    plinks = []
    for pk, lst in sorted(p_ev.items(), key=lambda t: (-len(t[1]), t[0])):
        pn = pname(promos, pk)
        by_y = collections.defaultdict(list)
        for e in lst:
            by_y[e['date'][:4]].append(e)
        secs = []
        for y in sorted(by_y, reverse=True):
            items = ''.join(f'<tr><td class="num">{html.escape(e["date"])}</td><td><a class="u" href="../e/{e["event_id"]}.html">{html.escape(e["name"])}</a></td><td>{html.escape(e.get("venue") or "")}</td><td class="num">{len(bouts[e["event_id"]])}</td></tr>'
                            for e in sorted(by_y[y], key=lambda x: x['date'], reverse=True))
            secs.append(f'<h2>{y}年</h2><div class="tbl"><table><thead><tr><th class="num">日付</th><th>大会</th><th>会場</th><th class="num">試合数</th></tr></thead><tbody>{items}</tbody></table></div>')
        yrs = sorted(by_y)
        span = f'{yrs[0]}年〜{yrs[-1]}年' if yrs[0] != yrs[-1] else f'{yrs[0]}年'
        nb = sum(len(bouts[e['event_id']]) for e in lst)
        base_u = site['base_url'].rstrip('/') + '/'
        ld = [{'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': f'{pn}の大会一覧', 'url': base_u + f'p/{pk}.html'},
              {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
                  {'@type': 'ListItem', 'position': 1, 'name': 'トップ', 'item': base_u},
                  {'@type': 'ListItem', 'position': 2, 'name': pn, 'item': base_u + f'p/{pk}.html'}]}]
        page = (head(site, f'{pn}の大会一覧・全試合結果｜日本格闘技戦績録', f'{pn}の全{len(lst):,}大会・{nb:,}試合の結果（{span}）。大会ごとの全試合結果と出典。', f'p/{pk}.html', '../', ld) + static_header('../') +
                f'<main class="wrap"><p class="crumb"><a class="lnk" href="../index.html">トップ</a>　›　<a class="lnk" href="../index.html#promotions">団体</a></p>'
                f'<div class="ph"><div><h1>{html.escape(pn)}</h1><p class="sub">{len(lst):,}大会・{nb:,}試合（{span}）</p>'
                f'<p class="sub"><a class="lnk" href="../index.html#p-{pk.replace("_", "-")}">検索・絞り込みつきの一覧を開く</a></p></div></div>'
                + ''.join(secs) + '</main>' + foot(site, len(ev_list), n_b))
        with open(os.path.join(OUT, 'p', f'{pk}.html'), 'w', encoding='utf-8') as fp:
            fp.write(slim(page))
        urls.append(f'p/{pk}.html')
        plinks.append(f'<a href="p/{pk}.html">{html.escape(pn)}</a>')
    # 団体ページへのリンクの一覧はトップに出さない（ユーザーの指示 2026-12-09）。検索エンジンには下のサイトマップで知らせる

    # 検索エンジン向け
    base = site['base_url'].rstrip('/') + '/'
    chunk = 40000
    maps = []
    for i in range(0, len(urls), chunk):
        name = f'sitemap-{i // chunk + 1}.xml'
        with open(os.path.join(OUT, name), 'w', encoding='utf-8') as fp:
            fp.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
            for u in urls[i:i + chunk]:
                fp.write(f'<url><loc>{html.escape(base + u)}</loc></url>\n')
            fp.write('</urlset>\n')
        maps.append(name)
    with open(os.path.join(OUT, 'sitemap.xml'), 'w', encoding='utf-8') as fp:
        fp.write('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for m in maps:
            fp.write(f'<sitemap><loc>{html.escape(base + m)}</loc></sitemap>\n')
        fp.write('</sitemapindex>\n')
    # 「本日の大会・過去のこの日の大会」の RSS（無料でずっと続く配信。X・Bluesky・読者のアプリがここから拾える）
    try:
        import xpost
        xpost.get = lambda path: json.load(open(os.path.join(OUT, path), encoding='utf-8'))
        today = datetime.datetime.now(xpost.JST).date()
        items = []
        for i in range(7):
            d = today - datetime.timedelta(days=i)
            t = xpost.build_text(d, True, False)
            if not t:
                continue
            pub = datetime.datetime(d.year, d.month, d.day, 6, 0, tzinfo=xpost.JST).strftime('%a, %d %b %Y %H:%M:%S %z')
            items.append(f'<item><title>{d.month}月{d.day}日の大会（本日の大会・過去のこの日の大会）</title><link>{base}</link>'
                         f'<guid isPermaLink="false">onthisday-{d.isoformat()}</guid><pubDate>{pub}</pubDate><description>{html.escape(t)}</description></item>')
        with open(os.path.join(OUT, 'onthisday.xml'), 'w', encoding='utf-8') as fp:
            fp.write('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>日本格闘技戦績録 本日の大会・過去のこの日の大会</title>'
                     f'<link>{base}</link><description>毎日、その日に開かれる大会と、過去の同じ日に開かれた大会のお知らせ</description><language>ja</language>'
                     + ''.join(items) + '</channel></rss>\n')
        print(f'RSS（本日の大会・過去のこの日の大会）: {len(items)}日分')
    except Exception as ex:
        print('RSS を作れなかった:', ex)
    with open(os.path.join(OUT, 'robots.txt'), 'w', encoding='utf-8') as fp:
        fp.write(f'User-agent: *\nAllow: /\nSitemap: {base}sitemap.xml\n')
    if site.get('google_site_verification'):   # Google Search Console の所有権の確認ファイル（消さないこと）
        g = site['google_site_verification']
        with open(os.path.join(OUT, g + '.html'), 'w') as fp:
            fp.write(f'google-site-verification: {g}.html')
    if site.get('indexnow_key'):   # 検索エンジン（Bingなど）に新しいページを知らせる仕組み（IndexNow）の鍵ファイル
        with open(os.path.join(OUT, site['indexnow_key'] + '.txt'), 'w') as fp:
            fp.write(site['indexnow_key'])
    with open(os.path.join(OUT, '.nojekyll'), 'w') as fp:
        fp.write('')
    if site.get('custom_domain'):
        with open(os.path.join(OUT, 'CNAME'), 'w') as fp:
            fp.write(site['custom_domain'].strip() + '\n')
    # 404
    with open(os.path.join(OUT, '404.html'), 'w', encoding='utf-8') as fp:
        fp.write(head(site, 'ページが見つかりません｜日本格闘技戦績録', 'ページが見つかりません', '404.html', '/') + static_header('/') +
                 '<main class="wrap"><div class="sh"><h1>ページが見つかりません</h1></div><p class="note" style="margin-top:20px"><a class="u" href="/">トップに戻る</a></p></main>'
                 # 選手や大会のページが無いとき（選手ページをまとめて番号が変わったときなど）は、サイト内の画面に移す
                 '<script>(function(){var m=location.pathname.match(/\\/(f|e)\\/([A-Za-z0-9]+)\\.html$/);if(m)location.replace("/index.html#"+m[1]+"-"+m[2]);})();</script>'
                 + foot(site, len(ev_list), n_b))
    print(f'完成: {len(ev_list):,}興行・{n_b:,}試合・{len(fout):,}選手、ページ数 {len(urls):,} → {OUT}')


if __name__ == '__main__':
    main()
