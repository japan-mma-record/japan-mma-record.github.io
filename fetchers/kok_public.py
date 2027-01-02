"""KOK（king-of-kids.com）の2026年12月の大会（キッズフェスティバル2026）からの「TOURNAMENT SYSTEM」の公開ページ
（大会のページの「トーナメント結果」＝ comp/<大会>/tournament/?view=public）を読む（作業8 2027-01-02）。

このページには区分ごとに、試合（番号・「準決勝 A」「決勝」「初戦」「敗者復活戦」「3位決定戦」・勝者）と表彰者（優勝・準優勝・３位と所属）が
HTML の属性ではっきり書かれている：
  <section class="tournament-content" id="category-gi-2"> … <span class="category-badge category-badge-gi">柔術部門</span>
  <span class="category-badge category-badge-boys">男子</span> … <h2 class="category-title">マイティーマイト3 ｜ 白帯 ｜ フェザー級（22.00 kg以下）</h2>
  選手の札 <div class="classic-entrant" data-key="gi-2-1:side_a"><b>名前</b><span>所属</span>
  試合 <div class="classic-match" data-key="gi-2-3" data-first="gi-2-1" data-second="gi-2-4" data-number="19" data-winning-side="side_b">
       （data-first / data-second は選手の札〔「…:side_a」〕か、その試合の勝者〔試合の data-key〕）
  表彰者 <aside class="awards"><li><strong>優勝</strong><span><b>名前</b><small>所属</small></span>
fetchers/kok.py（入賞）と fetchers/kok_bracket.py（試合）が使う。試合の無い区分（一人優勝）は入賞も試合も出さない。
"""
import html as H
import re
import unicodedata


def _t(s):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', H.unescape(re.sub(r'<[^>]+>', '', s or '')))).strip()


def name(s):
    """漢字・かなの名前は空白を取る（「江戸 義希」「江戸義希」の両方の書き方がある）。英字はそのまま"""
    s = _t(s)
    return s.replace(' ', '') if re.search(r'[一-鿿ぁ-ゟ゠-ヿ]', s) else s


def division(title, girls):
    """「ピーウィー1 ｜ 白帯 ｜ ヘビー級（36.20 kg以下）」→「ピーウィー1白帯 ヘビー級（-36.20kg）」（kok.py の書き方Bと同じ形）"""
    f = [x.replace(' ', '') for x in _t(title).split('|') if x.strip()]
    if len(f) < 3:
        return ''
    cls = re.sub(r'\((\d+(?:\.\d+)?)kg以下\)', r'（-\1kg）', f[2])
    cls = re.sub(r'\(([^()]*)\)', r'（\1）', cls)
    age = '' if f[1].startswith(f[0]) else f[0]   # 「ジュブナイル ｜ ジュブナイル青帯」は「ジュブナイル青帯」
    return ('女子' if girls else '') + age + f[1] + ' ' + cls


def sections(page):
    """→ [dict(nogi, division, awards=[(順位, 名前, 所属)], bouts=[(番号, 見出し, (勝者, 所属), (敗者, 所属))])]"""
    out = []
    parts = re.split(r'<section class="tournament-content"', page)[1:]
    for b in parts:
        nogi = 'category-badge-nogi' in b[:3000]
        girls = 'category-badge-girls' in b[:3000]
        t = re.search(r'<h2 class="category-title"[^>]*>(.*?)</h2>', b, re.S)
        if not t:
            continue
        d = division(t[1], girls)
        ent = {}
        for m in re.finditer(r'<div class="classic-entrant[^"]*"\s+data-key="([^"]+)"[^>]*>\s*<b>(.*?)</b>\s*(?:<span>(.*?)</span>)?', b, re.S):
            ent[m[1]] = (name(m[2]), _t(m[3]))
        mt = {}
        for m in re.finditer(r'<div class="classic-match"([^>]*)>(.*?)</div>', b, re.S):
            a = dict(re.findall(r'data-([a-z-]+)="([^"]*)"', m[1]))
            lab = re.search(r'classic-sr-only">\s*([^<]*)</span>', m[2])
            mt[a.get('key')] = (a.get('first'), a.get('second'), a.get('winning-side'), a.get('number', ''), _t(lab[1]) if lab else '')

        def who(k, depth=0):
            if k in ent:
                return ent[k]
            if k in mt and depth < 10:
                f, s, w, _, _ = mt[k]
                if w in ('side_a', 'side_b'):
                    return who(f if w == 'side_a' else s, depth + 1)
            return None
        bouts = []
        for k, (f, s, w, no, lab) in mt.items():
            if w not in ('side_a', 'side_b'):
                continue
            x, y = who(f), who(s)
            if not x or not y or not x[0] or not y[0]:
                continue
            bouts.append((no, lab, x, y) if w == 'side_a' else (no, lab, y, x))
        bouts.sort(key=lambda r: int(r[0]) if r[0].isdigit() else 999)
        aw = []
        a = re.search(r'<aside class="awards".*?</aside>', b, re.S)
        if a:
            for m in re.finditer(r'<li><strong>(.*?)</strong>\s*<span><b>(.*?)</b>\s*(?:<small>(.*?)</small>)?', a[0], re.S):
                p = {'優勝': '1', '準優勝': '2', '3位': '3'}.get(_t(m[1]))
                if p:
                    aw.append((p, name(m[2]), _t(m[3])))
        if not bouts:   # 一人優勝（相手のいない区分）
            aw = []
        if d:
            out.append(dict(nogi=nogi, division=d, awards=aw, bouts=bouts))
    return out


def link(page):
    """大会のページに「トーナメント結果」の公開ページのリンクがあるか"""
    return bool(re.search(r'href="[^"]*tournament/\?view=public', page))
