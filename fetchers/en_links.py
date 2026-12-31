"""アルファベット表記の入賞者（ASJJF・IBJJF・SJJIF など）を、日本語名の選手につなぐ表を作る。

決まり（同じ人とみなすのは、フルネームと所属がどちらも合うときだけ）:
1. フルネームが同じ
   ・JBJJF の公式結果に「日本語名＋ローマ字」で載った選手は、そのローマ字と比べる。
   ・ほかの大会の公式ページに名前と読み（かな・ローマ字）が並んで載った選手（data/bjj_readings.tsv）も、同じように比べる。
   ・ローマ字が載っていない日本語名の選手は、名前の読み（JBJJF の公式結果で使われた読みと、漢字の読み）を
     ローマ字にして比べる（「石井晴」→ Ishii Haru）。
   ・姓と名の順番、大文字小文字、長音の書き方（Gotou/Goto、Yuuzirou/Yujiro、Ishii/Ishi など）の違いは同じとみなす。
   ・同じ所属に同じ読みの日本語名が2人以上いるときは、どちらか決められないのでつながない。
2. 所属が同じ … その選手が載ったどれかの所属と、読みを比べて同じ（「Tri-Force Ikebukuro」と「トライフォース池袋」）。
3. 2. で決まらないとき、名前の辞書の読み（data/name_readings.tsv。「陽翔」→ はると・ひなと など）でも比べる。
   同じ所属で同じ読みになる日本語名の選手が1人だけで、帯（下がらない）・年齢の区分・男女の流れにも無理がなく、
   同じ日の同じ区分に2人とも出ていないときだけつなぐ（作業H 2026-12-15 4回目）。
4. 3. でも決まらないとき、姓の読みが同じで、名の漢字1字ずつの読み（data/kanji_readings.tsv。頭の音だけも）をつなげると
   ローマ字の名になる選手（「陽真」→ はるま、「大雅」→ たいが など、辞書に無い名前）が同じ所属に1人だけで、
   2年以内に帯・年齢の区分・階級が続いているときもつなぐ。
5. data/en_links_manual.tsv に書いた組み合わせ（本人や管理者が同一人物と確かめたもの）は、そのままつなぐ。

6. ここまででつながらない選手は、同じジムから柔術でない大会（アマチュア修斗・キッズ修斗・アマチュア DEEP・キックなど。data/ のすべての
   bouts.tsv・gyms.tsv）に漢字の名前で出ている選手とも比べる（よく使う読み・同じ読みの人が1人だけ・3年以内・大人と子どもが合う。作業H 2026-12-16 9回目）。

7. 外国・日系の選手は、ローマ字をポルトガル語読みに寄せた音とカタカナの名前の音が同じで、同じ所属のカタカナの名前の選手が1人だけのときにつなぐ（作業10 2026-12-24）。
8. 同じローマ字の名前で、所属の書き方だけ違う入賞がもうつながっていれば、同じ人とする（帯・年齢の流れも見る。作業10 2026-12-24）。

使い方: pip install pykakasi && python3 fetchers/en_links.py
  → data/en_links.tsv（promotion, name_en, team, name_ja, team_ja）を作り直す。
"""
import csv, collections, difflib, json, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import bjjsame
import ibjjfjp
from divja import div_ja
DATA = os.path.join(HERE, 'data')
JP = re.compile(r'[ぁ-んァ-ヶ一-龥々]')
ML_JE = re.compile(r'^([ぁ-んァ-ヶー一-龥々\uf900-\ufaff・･\s　]*[ぁ-んァ-ヶー一-龥々\uf900-\ufaff][ぁ-んァ-ヶー一-龥々\uf900-\ufaff・･\s　]*?)[\s　]+([A-Za-z][A-Za-z .\'’\-]+)$')   # build.py の matchlog の読み直しと同じ形


def tsv(p):
    p = os.path.join(DATA, p)
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t')) if os.path.exists(p) else []


def name_key(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return ' '.join(sorted(re.findall(r'[a-z]+', s)))


_K = None
def rom(s):
    global _K
    if _K is None:
        import pykakasi
        _K = pykakasi.kakasi()
    s = unicodedata.normalize('NFKC', s or '')
    return ''.join(x['hepburn'] for x in _K.convert(s)).lower()


def rn(x):
    """ローマ字の書き方の違いをそろえる"""
    x = re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', x or '').encode('ascii', 'ignore').decode().lower())
    for a, b in (('zy', 'j'), ('jy', 'j'), ('sy', 'sh'), ('ty', 'ch'), ('zi', 'ji'), ('di', 'ji'), ('du', 'zu'), ('tu', 'tsu'),
                 ('si', 'shi'), ('ti', 'chi'), ('hu', 'fu'), ('shhi', 'shi'), ('tsshu', 'tsu'), ('mb', 'nb'), ('mp', 'np'), ('mm', 'nm')):
        x = x.replace(a, b)
    x = re.sub(r'o[uoh](?![aiueo])|ou(?=ichi)', 'o', x)   # 「陽一朗」（youichirou）＝ Yoichiro
    x = re.sub(r'([aiue])\1', r'\1', x)
    x = re.sub(r'ei$', 'e', x)
    return x


WORDS = [(r'brazilian|burajirian', 'B'), (r'jiu-?jitsu|juu?ju?tsu|jiujitsu|juujitsu|jiujutsu', 'J'),
         (r'academy|akademii|akademi', 'A'), (r'doujou|dojo|doujyou', 'D'), (r'gracie|gureishii', 'G'),
         (r'barra|bahha|baha', 'b'), (r'team|chiimu', 'T'), (r'gym|jimu', 'M'), (r'club|kurabu', 'K'),
         (r'japan|japon|nippon|nihon', '')]


def team_key(s):
    s = re.sub(r'[^a-z]', '', rom(s))
    for a, b in WORDS:
        s = re.sub(a, b, s)
    s = s.replace('tch', 'C').replace('ch', 'C').replace('sh', 'S')
    s = re.sub(r'c(?=[eiy])', 's', s)
    for a, b in (('ck', 'k'), ('c', 'k'), ('l', 'r'), ('v', 'b'), ('ph', 'f'), ('th', 's'), ('x', 'ks'), ('q', 'k'),
                 ('tsu', 'ts'), ('si', 'shi'), ('z', 's'), ('j', 'd')):
        s = s.replace(a, b)
    s = re.sub(r'(?<=[a-z])h', '', s)
    s = re.sub(r'[aeiou]', '', s)
    return re.sub(r'(.)\1+', r'\1', s)


_TK = {}
_GAL = None
_gk = lambda s: re.sub(r'[/\s　・･.,\'’`\-‐‑‒–—―−ー]', '', unicodedata.normalize('NFKC', s or '').replace('會', '会')).lower()
def canon(s):
    """所属のそろえ先（data/gym_aliases.tsv。「Impacto Bjj Obu」→「IMPACTO JAPAN B.J.J」など。作業D 2026-12-15）"""
    global _GAL
    if _GAL is None:
        _GAL = {_gk(r['name']): r['to'].strip() for r in tsv('gym_aliases.tsv') if r.get('name') and r.get('to')}
    for _ in range(3):
        n = _GAL.get(_gk(s))
        if not n or n == s:
            break
        s = n
    return s


def tk(s):
    if s not in _TK:
        _TK[s] = team_key(s)
    return _TK[s]


def tks(s):
    """所属の読みの鍵（そのままの書き方と、そろえ先の書き方）"""
    return {x for x in (tk(s), tk(canon(s))) if x}


_KR, _KC = {}, {}


def _kana1(c):
    """漢字1字の読み（そのまま・頭の1〜2音）。「陽」→ you, hi, haru, ha …"""
    if c not in _KC:
        o = set()
        for raw in ([rom(c)] if re.match('[ぁ-んァ-ヶ]', c) else _KR.get(c, ())):
            o.add(raw)
            for n in (1, 2):
                m = re.match(r'(?:(?:[kstnhmrgzbpdyjwf]|sh|ch|ts)?y?[aiueo]n?){%d}' % n, raw)
                if m:
                    o |= {m[0], m[0].rstrip('n') if n == 1 else m[0]}
        _KC[c] = o
    return _KC[c]


def composes(g, b):
    """名 g の漢字の読みを1字ずつつなげると、ローマ字 b（rn でそろえたもの）になるか"""
    if not _KR:
        _KR.update({r['kanji']: r['readings'].split() for r in tsv('kanji_readings.tsv')})
    cur = {''}
    for i, c in enumerate(g):
        rs = _kana1(g[i - 1] if c == '々' and i else c)
        if i:   # 連濁（「大輝」→ だいき、「真悟」など）
            rs = rs | {re.sub(r'^(sh|ch|[ksth])', lambda m: {'k': 'g', 's': 'z', 't': 'd', 'h': 'b', 'sh': 'j', 'ch': 'j'}[m[0]], r) for r in rs}
        cur = {p + r for p in cur for r in rs if len(p + r) <= len(b) + 4}
        if not cur or len(cur) > 5000:
            return False
    return any(rn(x) == b for x in cur)


def same_team(a, b):
    return any(x == y or difflib.SequenceMatcher(None, x, y).ratio() >= 0.85 for x in tks(a) for y in tks(b))


def fedp(f):
    f = (f or '').upper()
    for k in ('ASJJF', 'SJJJF', 'IBJJF', 'JBJJF'):
        if k in f:
            return k.lower()
    return 'jbjjf'


def main():
    rows = []   # (promotion, name, team, name_en_of_jbjjf)
    recs = []   # rows と同じ順の（日付, 区分）。3. の帯・年齢の流れを確かめるのに使う
    for r in tsv('podium.tsv') + tsv('auto/jbjjf/podium.tsv') + tsv('auto/bullterrier/podium.tsv') + tsv('auto/ibjjf_gs/podium.tsv') + tsv('auto/paraestra_news/podium.tsv') + tsv('auto/btbrasil_local/podium.tsv') + tsv('auto/levelg/podium.tsv') + tsv('auto/adcc_japan/podium.tsv'):   # 自動で取り込む大会も全部見る（作業H 2026-12-15 6回目）
        recs.append(((r.get('date') or ''), r.get('division') or ''))
        # name_ja の列にローマ字の名前が入っている出典（ブルテリアのブログなど）は、ローマ字の名前として扱う。日本語の名前のつもりで飛ばしていた（作業H 2026-12-15 3回目）
        ja, en = (r.get('name_ja') or '').strip(), ibjjfjp.clean(r.get('name_en'))   # 「(repetido 123)」の印を外す。付いたままで約100人がつながらなかった（作業2 2026-12-17）
        if ja and not JP.search(ja):
            ja, en = '', ja
        rows.append((r.get('promotion') or 'jbjjf', ja, en, (r.get('team') or '').strip()))
        if ja and en and r.get('promotion') == 'ibjjf':
            # 取り込み（ibjjf_gs.py）がこの表を見て漢字を入れた行も、ローマ字の行としても数える。数えないと、作り直すたびに組み合わせが消えて、次の取り込みで名前がローマ字に戻る（作業H 2026-12-16 10回目）
            recs.append(recs[-1]); rows.append(('ibjjf', '', en, (r.get('team') or '').strip()))
    fed = {r['tid']: fedp(r.get('federation')) for r in tsv('matchlog/tournaments.tsv')}
    mdt = {r['tid']: r.get('date') or '' for r in tsv('matchlog/tournaments.tsv')}
    mdt.update({r['tid']: r['date'] for r in tsv('matchlog/dates.tsv')})
    g1 = collections.Counter((r['tid'], r.get('division')) for r in tsv('matchlog/podium.tsv') if str(r.get('place')) == '1')
    for r in tsv('matchlog/podium.tsv'):
        n = ibjjfjp.clean(re.sub(r'^#+\s*', '', r.get('name') or ''))
        # 1つの区分に優勝が3人以上いるのは、区分の見出しの読み落とし（男の子が「女子ティーン1黄帯」になっている など）なので、流れの確かめには使わない（作業H 2026-12-16 10回目）
        recs.append((mdt.get(r['tid'], ''), '' if g1[r['tid'], r.get('division')] > 2 else r.get('division') or ''))
        # 「伊原京輔 Ihara Kyousuke」のように日本語の名前の後ろに公式のローマ字が付いた行（JBJJF の2008〜2016年の結果ページ。約6,000行）は、
        # 日本語の名前とローマ字に分けて、ローマ字を JBJJF の公式結果のローマ字と同じに使う（作業10 2026-12-24。前は「伊原京輔IharaKyousuke」という
        # 1つの名前になっていて、読みに使われていなかった）。この形の行は区分を読み違えていることが多いので、帯・年齢の流れには使わない。
        # 書き写しのずれ（「中倉拓真 Takuma Nakamura」）を拾わないように、姓の読みがローマ字のどちらかと同じものだけ読みに使う。
        mj = ML_JE.match(n)
        if mj and len(re.sub(r'[\s　・･]', '', mj[1])) >= 2:
            ja_, en_ = mj[1].strip(), re.sub(r'\s+', ' ', mj[2]).strip()
            k_, tk_ = re.sub(r'[\s　・･]', '', ja_), {rn(x) for x in name_key(en_).split()}
            if not any(rn(rom(k_[:i])) in tk_ for i in range(1, len(k_))):
                en_ = ''
            recs[-1] = (recs[-1][0], '')
            rows.append((fed.get(r['tid'], 'jbjjf'), ja_, en_, (r.get('team') or '').strip()))
            continue
        rows.append((fed.get(r['tid'], 'jbjjf'), n if JP.search(n) else '', '' if JP.search(n) else n, (r.get('team') or '').strip()))
    # IBJJF の日本の大会の公式の全入賞者（data/auto/ibjjf_japan）。matchlog に無い名前・所属の書き方が約2,300件あり、読んでいなかったのでつながらなかった（作業2 2026-12-17）。
    # 日付は年だけ（同じ入賞が matchlog にもあるので、同じ日の同じ区分に2人とも出たと数えないように）
    _ml = {(name_key(en), t.lower()) for _, _, en, t in rows if en}
    for r in tsv('auto/ibjjf_japan/podium.tsv'):
        en, t = ibjjfjp.clean(r.get('name_en')), (r.get('team') or '').strip()
        if en and (name_key(en), t.lower()) not in _ml:
            recs.append((r.get('year') or '', r.get('division') or ''))
            rows.append(('ibjjf', '', en, t))
    # ASJJF・SJJIF・SJJJF のトーナメント表（data/auto/asjjf_bracket）だけに出て入賞の無い名前・所属は、上の入賞の一覧に無いので
    # en_links_manual.tsv に書いた行が表に出ず、ビルドの「入賞の無い試合のローマ字の選手をつなぐ」段で使えなかった。
    # 手の行（en_links_manual.tsv の名前と所属。「×」の行は除く）に当たるものだけ足す（自動のつなぎは今までどおり入賞だけで決める。作業10 2026-12-31 30回目）
    _mn = collections.defaultdict(list)
    for m in tsv('en_links_manual.tsv'):
        if m.get('name_en') and m.get('name_ja') and m['name_ja'] != '×':
            _mn[name_key(m['name_en'])].append(re.compile(m.get('team') or '.', re.I))
    _bp = {r['event_id']: r.get('promotion') or 'asjjf' for r in tsv('auto/asjjf_bracket/events.tsv')}
    _have = {(name_key(en), t) for _, _, en, t in rows if en}
    for r in tsv('auto/asjjf_bracket/gyms.tsv'):
        en, t = ibjjfjp.clean(r.get('name')), (r.get('gym') or '').strip()
        if en and t and not JP.search(en) and any(_x.search(t) for _x in _mn.get(name_key(en), ())) and (name_key(en), t) not in _have:
            _have.add((name_key(en), t))
            recs.append(('', ''))
            rows.append((_bp.get(r.get('event_id'), 'asjjf'), '', en, t))
    # 日本語名の選手：名前ごとに、使った所属と、JBJJF の公式結果に載ったローマ字
    jp = collections.defaultdict(lambda: {'teams': set(), 'en': set()})
    for p, ja, en, t in rows:
        if ja:
            k = re.sub(r'[\s　・･]', '', ja)
            if t:
                jp[k]['teams'].add(t)
            if en:
                jp[k]['en'].add(name_key(en))
    # 入賞していない選手も：JBJJF などのトーナメント表・試合の記録（2021年〜）に「日本語名（所属）」で出た選手（作業D 2026-12-15）。
    # JBJJF では入賞が無く ASJJF で入賞している選手が、ローマ字のままだった
    bjj = {'jbjjf', 'ibjjf', 'asjjf', 'sjjjf', 'sjjif', 'jjfj'}
    try:
        bjj |= set(json.load(open(os.path.join(DATA, 'site.json'), encoding='utf-8')).get('bjj_promotions') or [])
    except (OSError, ValueError):
        pass
    evs = {r['event_id'] for p in ('core/events.tsv', 'auto/jbjjf/events.tsv', 'auto/jbjjf_small/events.tsv', 'bjj_reports/events.tsv', 'jbjjf_old_bracket/events.tsv') for r in tsv(p)
           if (r.get('promotion') or 'jbjjf') in bjj}
    nb, ENT = 0, []
    for p in ('gyms.tsv', 'auto/jbjjf/gyms.tsv', 'auto/jbjjf_small/gyms.tsv', 'bjj_reports/gyms.tsv', 'jbjjf_old_bracket/gyms.tsv'):   # 作業G が入れた2016〜2021年の JBJJF のトーナメント表も（作業H 2026-12-16 9回目）
        for r in tsv(p):
            n, g = (r.get('name') or '').strip(), (r.get('gym') or '').strip()
            if p == 'gyms.tsv' and r.get('event_id') not in evs:
                continue
            k = re.sub(r'[\s　・･]', '', n)
            if JP.search(n) and g and len(k) >= 3:
                nb += k not in jp
                jp[k]['teams'].add(g)
    print('トーナメント表だけに出た日本語名の選手', nb)
    # JBJJF の2016〜2021年のエントリーリスト（fetchers/jbjjf_entries.py）に「日本語名（所属）」で載った選手。入賞していない選手も全員いる（作業H 2026-12-16 10回目）
    ne = 0
    for r in tsv('jbjjf_entries/entrants.tsv'):
        k = re.sub(r'[\s　・･]', '', r['name'])
        if JP.search(k) and len(k) >= 3:
            ne += k not in jp
            jp[k]['teams'].add(r['gym'])
            ENT.append((k, r['date'], r['division']))
    print('エントリーリストだけに出た日本語名の選手', ne)
    # ブルテリアの大会のトーナメント表（fetchers/bt_entries.py）の「漢字の名前 [ローマ字]・所属・区分」。入賞していない選手も全員いる（作業10 2026-12-25）。
    # 団体は 'bt_entry' として流れに入れる（同じ大会の入賞の行と「同じ日の同じ区分に2人」と数えないように）
    # 新しい名前として足すのは、ほかの出典に無い漢字の名前だけ。かなだけの名前（ヒシダケンジ）、異体字だけ違う名前（渡邊／渡邉）、
    # 同じ所属に同じ名字の選手がもういる名前（岸丸隼人／岸丸隼斗）は足さない（もうつながっている人が、2人のどちらか決まらなくなるため）
    _fold = str.maketrans('髙﨑齋齊邊邉濵濱澤廣國櫻眞嶋', '高崎斎斉辺辺浜浜沢広国桜真島')
    _fk = lambda x: ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in x.translate(_fold))   # 異体字とカタカナ・ひらがなの違いをそろえる（金城アユミ／金城あゆみ）
    _have = collections.Counter(_fk(x) for x in jp)
    _gk = lambda g: re.sub(r'[^0-9a-zぁ-んァ-ヶ一-鿿]', '', unicodedata.normalize('NFKC', g).lower())
    _sur = collections.defaultdict(set)
    for x, v in jp.items():
        for t in v['teams']:
            _sur[(x[:2], _gk(t))].add(x)
    nbt, BTR = 0, []
    for r in tsv('auto/bullterrier_bracket/entrants.tsv'):
        k = re.sub(r'[\s　・･]', '', r['name'])
        if JP.search(k) and len(k) >= 3:
            if not re.search(r'[一-鿿々]', k):
                continue   # かなだけの名前は使わない（漢字の名前の人と2人になって、つながりが外れる）
            if k not in jp:
                if not r.get('gym') or _fk(k) in _have or _sur.get((k[:2], _gk(r.get('gym') or ''))):
                    continue
                nbt += 1
            elif _have[_fk(k)] > 1:
                continue   # 異体字だけ違う名前がほかにもある（渡邊廣和／渡邉廣和）
            if r.get('gym'):
                jp[k]['teams'].add(r['gym'])
            if r.get('division'):
                ENT.append((k, r['date'], r['division'], 'bt_entry'))
            if r.get('reading'):
                BTR.append({'name_ja': r['name'], 'reading': r['reading']})
    print('ブルテリアの表だけに出た日本語名の選手', nbt)
    # King of Kids の大会の公式ページのエントリーリスト（data/auto/kok_entries/entrants.tsv：日付・日本語名・カナの読み・区分・所属。作業10 2026-12-25、
    # 15大会・約1,300行。Actions の textdump で読んだ）。読み（data/bjj_readings.tsv の king-of-kids.com の行）はあるのに、所属が分からずに
    # ASJJF などのローマ字のキッズとつながらなかった。足し方はブルテリアの表と同じ（かなだけ・異体字違い・同じ所属に同じ名字の名前は新しく足さない）
    nkk, KKR = 0, []
    for r in tsv('auto/kok_entries/entrants.tsv'):
        g = (r.get('gym') or '').strip()
        k = re.sub(r'[\s　・･]', '', r.get('name') or '')
        if not (g and JP.search(k) and len(k) >= 3 and re.search(r'[一-鿿々]', k)):
            continue
        if k not in jp:
            # 同じ所属に同じ名字の人がいても、名の読みがはっきり違えば足す（後藤勇心＝ユウシン／後藤晃心＝コウシン の兄弟）。
            # 名の最後の1字だけ違う（岸丸隼人／岸丸隼斗）・読みの分かる人と名の読みが同じなら足さない
            _kn = (r.get('kana') or '').split()
            _gv = rn(rom(_kn[1])) if len(_kn) == 2 else ''
            _sm = _sur.get((k[:2], _gk(g))) or set()
            if _fk(k) in _have or (_sm and not _gv) or any(x[:-1] == k[:-1] or any(_gv in {rn(w) for w in e.split()} for e in jp[x]['en']) for x in _sm):
                continue
            nkk += 1
        elif _have[_fk(k)] > 1:
            continue
        if not any(_gk(t) == _gk(g) for t in jp[k]['teams']):   # 「ABLAZE 八王子」と「ABLAZE八王子」のような書き方違いは足さない（つながった行の日本語の所属が変わらないように）
            jp[k]['teams'].add(g)
        if r.get('division'):
            ENT.append((k, r.get('date') or '', r['division'].replace('｜', ' '), 'kok_entry'))
        if len((r.get('kana') or '').split()) == 2:
            KKR.append({'name_ja': r['name'], 'reading': rom(r['kana'].split()[0]) + ' ' + rom(r['kana'].split()[1])})
    print('King of Kids の表だけに出た日本語名の選手', nkk)
    # JBJJF の 2011〜2015年のエントリーリスト（作業2 が保存サイトで読んだ data/team/work/jbjjf_entry_readings.tsv を
    # fetchers/jbjjf_old_entries.py で日付つきにした data/jbjjf_entries/entrants_old.tsv）。読みは無い。
    # 足し方はブルテリアの表と同じ（かなだけ・異体字違い・同じ所属に同じ名字の名前は新しく足さない。所属の書き方違いも足さない。作業10 2026-12-30）
    nold = 0
    for r in tsv('jbjjf_entries/entrants_old.tsv'):
        g = (r.get('gym') or '').strip()
        k = re.sub(r'[\s　・･]', '', r.get('name') or '')
        if not (g and JP.search(k) and len(k) >= 3 and re.search(r'[一-鿿々]', k)):
            continue
        _new = k not in jp
        if _new:
            if _fk(k) in _have or _sur.get((k[:2], _gk(g))):
                continue
            nold += 1
        elif _have[_fk(k)] > 1:
            continue
        # もういる人には、英字だけの所属（「TATORU」「FREE」）は足さない。「タトル」の人の日本語の所属が「TATORU」に変わらないように
        if not _new and not JP.search(g) and any(JP.search(t) for t in jp[k]['teams']):
            pass
        elif not any(_gk(t) == _gk(g) or set(tks(t)) & set(tks(g)) for t in jp[k]['teams']):
            jp[k]['teams'].add(g)
        if r.get('division'):
            ENT.append((k, r.get('date') or '', r['division'], 'jbjjf_old_entry'))
    print('JBJJF の 2011〜2015年のエントリーリストだけに出た日本語名の選手', nold)
    # 大会の公式ページに名前と読み（かな・ローマ字）が並んで載っている選手（King of Kids・ブルテリアのキッズ大会・デラヒーバカップなど。
    # data/bjj_readings.tsv：name_ja, reading〔姓 名〕, source_url。作業H 2026-12-15 5回目）。JBJJF の公式結果のローマ字と同じに使う
    nr = 0
    # data/auto/jbjjf/readings.tsv：JBJJF の公式のトーナメント表（2021年〜）の「漢字 ローマ字」。入賞していない選手も全員（作業2 2026-12-17）
    for r in tsv('bjj_readings.tsv') + tsv('auto/jbjjf/readings.tsv') + BTR + KKR:   # BTR＝ブルテリアの表の読み（作業10 2026-12-25）
        k = re.sub(r'[\s　・･]', '', r.get('name_ja') or '')
        if k in jp and r.get('reading'):
            jp[k]['en'].add(name_key(r['reading'])); nr += 1
    print('公式ページの読みを足した日本語名の選手', nr)
    # 読みを覚える（日本語名とローマ字の両方が載った選手から、姓・名の漢字の読み）
    SUR, GIV = collections.defaultdict(set), collections.defaultdict(set)
    for k, v in jp.items():
        for en in v['en']:
            toks = en.split()
            if len(toks) != 2 or not re.fullmatch(r'[一-龥々ヶ]+', k):
                continue
            for i in range(1, len(k)):
                s, g = k[:i], k[i:]
                rs = rn(rom(s))
                for a, b in (toks, toks[::-1]):
                    if rn(a) == rs:
                        SUR[s].add(rn(a)); GIV[g].add(rn(b))
    def readings(k):
        out = set()
        if not re.fullmatch(r'[一-龥々ヶぁ-んァ-ヶー]+', k):
            return out
        for i in range(1, len(k)):
            s, g = k[:i], k[i:]
            ss = SUR.get(s, set()) | {rn(rom(s))}
            gg = GIV.get(g, set()) | {rn(rom(g))}
            for a in ss:
                for b in gg:
                    if a and b:
                        out.add(frozenset((a, b)) if a != b else frozenset((a,)))
        return out
    # 名前の辞書の読み（data/name_readings.tsv）
    DS, DG = {}, {}
    for r in tsv('name_readings.tsv'):
        (DS if r['kind'] == '姓' else DG)[r['kanji']] = set(r['readings'].split())
    OLD = str.maketrans('﨑髙濵濱邉邊澤齋齊廣國眞德瀨惠瀧斉', '崎高浜浜辺辺沢斎斎広国真徳瀬恵滝斎')
    def readings2(k):
        out = set()
        if not re.fullmatch(r'[一-龥々ヶぁ-んァ-ヶー﨑]+', k):
            return out
        for i in range(1, len(k)):
            s, g = k[:i], k[i:]
            ss = SUR.get(s, set()) | DS.get(s, set()) | DS.get(s.translate(OLD), set()) | {rn(rom(s)), rn(rom(s.translate(OLD)))}
            gg = GIV.get(g, set()) | DG.get(g, set()) | DG.get(g.translate(OLD), set()) | {rn(rom(g)), rn(rom(g.translate(OLD)))}
            out |= {frozenset((a, b)) for a in ss for b in gg if a and b}
        return out
    # 名前の書き方をそろえる表（aliases.tsv・same_person.tsv）。書き方違いの同じ人が2人と数えられないように
    _nm = lambda x: re.sub(r'[\s　・･]', '', x or '')
    SAME = {_nm(r['name']): _nm(r['to']) for p in ('same_person.tsv', 'aliases.tsv') for r in tsv(p) if r.get('name') and r.get('to')}
    def root(k):
        for _ in range(5):
            if k not in SAME or SAME[k] == k:
                break
            k = SAME[k]
        return k
    # 帯・年齢の流れ：日本語名の選手の入賞と、ローマ字の名前＋所属の入賞
    JR, ER = collections.defaultdict(set), collections.defaultdict(set)
    for (p, ja, en, t), (d, dv) in zip(rows, recs):
        if ja and en and p == 'ibjjf':
            pass   # すぐ次に同じ入賞のローマ字の行がある（同じ日の同じ区分に2人とも出たと数えないように）
        elif ja:
            JR[root(_nm(ja))].add((d, dv, p))
        elif en:
            ER[(name_key(en), t)].add((d, dv, p))
    for k, d, dv, *pp in ENT:   # エントリーリストの帯・年齢も、その人の流れに入れる
        JR[root(k)].add((d, dv, pp[0] if pp else 'jbjjf'))
    _dj, _cj = {}, {}
    def conv(rs):
        out = []
        for d, dv, p in rs:
            if dv not in _dj:
                _dj[dv] = div_ja(dv)
            out.append((d, p, _dj[dv]))
        return out
    def fits(nk, t, k):
        if k not in _cj:
            _cj[k] = conv(JR.get(k, ()))
        a, b = conv(ER[(nk, t)]), _cj[k]
        if {x for x in a if len(x[0]) == 10} & set(b):
            return False   # 同じ団体の同じ日の同じ区分に2人とも出ている
        # 同じ団体の同じ日に違う帯で出ている（兄弟など、読みの似た別の人。「Sato Itsuki」と「佐藤樹生」＝さとう たつき）
        _b = lambda v: {(d, p, bjjsame.belt(x)) for d, p, x in v if len(d) == 10 and bjjsame.belt(x) and '/' not in x.split(' ')[0] and not re.search('ノーギ|グラップリング|ADCC', x)}
        ba, bb = _b(a), _b(b)
        if any(x[:2] == y[:2] and x[2] != y[2] for x in ba for y in bb):
            return False
        # キッズの区分から出した生まれ年も合うこと（2018年のピーウィー3の平田幸と、2025年のキッズ3の「Hirata Kou」は別の人。作業H 2026-12-16 10回目）
        u = [(d, i, v) for i, (d, _, v) in enumerate(a + b) if len(d) >= 4]
        return bjjsame.ok(u) and (bjjsame._born(u) or not bjjsame._born([x for x in u[len(a):]]))
    def born(nk, t, k):
        if k not in _cj:
            _cj[k] = conv(JR.get(k, ()))
        a, b = ([(d, i, v) for i, (d, _, v) in enumerate(x) if len(d) >= 4] for x in (conv(ER[(nk, t)]), _cj[k]))
        return bjjsame._born(a + b) or not bjjsame._born(a) or not bjjsame._born(b)
    # 所属ごとに、日本語名の選手を引けるようにする
    by_team = collections.defaultdict(set)
    for k, v in jp.items():
        for t in v['teams']:
            by_team[t].add(k)
    tkeys = collections.defaultdict(set)
    for t in by_team:
        for x in tks(t):
            tkeys[x].add(t)
    def teams_like(t):
        hit = set()
        for x in tks(t):
            hit |= tkeys.get(x, set())
            for y, ts in tkeys.items():
                if y != x and y[:2] == x[:2] and difflib.SequenceMatcher(None, x, y).ratio() >= 0.85:
                    hit |= ts
        return hit
    RD, RD2, pend = {}, {}, []
    manual = collections.defaultdict(list)   # ローマ字の名前ごと（行が多くなっても速く引けるように。作業H 2026-12-15 2回目）
    for m in tsv('en_links_manual.tsv') + tsv('auto/btb_links/links.tsv') + tsv('auto/paraestra_names/links.tsv'):   # 2つ目はブラジルブログ（fetchers/btb_links.py。作業D 2026-12-16 16回目）、3つ目はパラエストラのブログ（fetchers/paraestra_names.py。作業G 2026-12-16）から自動でつないだ人
        if m.get('name_en') and m.get('name_ja'):
            manual[name_key(m['name_en'])].append((re.compile(m.get('team') or '.', re.I), m['name_ja']))
    by_en = collections.defaultdict(set)
    for k, v in jp.items():
        for e in v['en']:
            by_en[e].add(k)
    out, st, tcache = {}, collections.Counter(), {}
    for p, ja, en, t in rows:
        if ja or not en:
            continue
        key = (p, re.sub(r'\s+', ' ', en).strip(), t)
        if key in out:
            continue
        nk = name_key(en)
        # 否定の先読みで書いた「×」（別の人）の行と、つなぐ行の両方が合うときは、つなぐ行を使う。「×」の行は否定の先読み（^(?!(Axis|AXIS|Carpe Diem)$)）で書かれていて、
        # あとから足した書き方違いの所属（Axis Jiu-Jitsu・Carpe Diem Mita など）のつなぐ行が効かなかった（作業10 2026-12-25。大村心人の3行）
        _ms = [m for m in manual.get(nk, ()) if m[0].search(t or '')]
        # ほかは今までどおり、表の上から最初に合う行（名指しの「×」とつなぐ行が両方合うときも、上の行）
        m = _ms[0] if _ms else None
        if m and m[1] == '×' and m[0].pattern.startswith('^(?!'):
            m = next((x for x in _ms if x[1] != '×'), m)
        if m and m[1] == '×':   # 読みと所属が合っても別の人と分かっているもの（自動でつながない。作業H 2026-12-15 4回目）
            continue
        if m:
            out[key] = (m[1], t); st['管理者が確かめた組み合わせ'] += 1; continue
        # 1) JBJJF の公式結果のローマ字が同じ
        cands = by_en.get(nk, set()) if nk else set()
        if len(cands) == 1:
            k = next(iter(cands))
            hit = next((x for x in sorted(jp[k]['teams']) if same_team(t, x)), None)
            if hit:
                out[key] = (k, hit); st['公式のローマ字と所属が同じ'] += 1; continue
        # 2) 同じ所属の日本語名の選手で、名前の読みが同じ人が1人だけ
        toks = [rn(x) for x in nk.split()]
        if len(toks) != 2 or not t:
            st['つながらない'] += 1; continue
        want = frozenset(toks) if toks[0] != toks[1] else frozenset(toks[:1])
        if t not in tcache:
            tcache[t] = teams_like(t)
        ks = set()
        for tt in tcache[t]:
            ks |= by_team[tt]
        hits = []
        for k in ks:
            if k not in RD:
                RD[k] = readings(k)
            if want in RD[k]:
                hits.append(k)
        if len(hits) > 1:
            # 同じ所属・同じ読みで、かな書きと漢字（「加藤チハヤ」と「加藤千早」）・字の形だけの違い（山﨑／山崎）は同じ選手なので、漢字の多い方・記録の所属の多い方にする（作業D 2026-12-15）
            kj = lambda x: len(re.findall(r'[一-龥々]', x))
            old = lambda x: x.translate(str.maketrans('﨑髙濵濱邉邊澤齋齊廣國眞德瀨惠瀧斉', '崎高浜浜辺辺沢斎斎広国真徳瀬恵滝斎'))
            full = [h for h in hits if kj(h) == len(h)]
            part = [h for h in hits if kj(h) < len(h)]
            if len({old(h) for h in full}) == 1 and all(not re.search(r'[一-龥々]', h) or h[0] == full[0][0] for h in part):
                hits = [max(full, key=lambda h: (len(jp[h]['teams']), h))]
        if len(hits) > 1 and len({root(h) for h in hits}) == 1:
            # 書き方違いの同じ人（aliases.tsv・same_person.tsv で1人にまとめた「井原京輔→伊原京輔」など）は1人と数える（作業10 2026-12-31）
            r0 = root(hits[0])
            hits = [r0 if (r0 in hits or r0 in jp) else max(hits, key=lambda h: (len(jp[h]['teams']), h))]
        if len(hits) == 1 and not born(nk, t, root(hits[0])):   # 同じジム・同じ読みでも、キッズの区分の年が合わない（別の子、または親子。作業H 2026-12-16 10回目）
            if os.environ.get('EN_DEBUG'):
                print('年が合わない', en, t, hits[0], conv(ER[(nk, t)]), _cj.get(root(hits[0])), sep='\t')
            st['年が合わない'] += 1
            continue
        if len(hits) == 1:
            k = hits[0]
            out[key] = (k, next((x for x in sorted(jp[k]['teams']) if x in tcache[t]), '')); st['読みと所属が同じ'] += 1
            continue
        if not hits:
            pend.append((key, nk, want, ks))
            continue
        # 同じ所属・同じ読みが2人以上いるときは、帯・年齢・男女・日付の流れに無理がない人が1人だけなら、その人にする（作業H 2026-12-15 4回目）
        h2 = [k for k in {root(k) for k in hits} if fits(nk, t, k)]
        if len(h2) == 1:
            out[key] = (h2[0], next((x for x in sorted(jp.get(h2[0], {'teams': ()})['teams']) if x in tcache[t]), '')); st['同じ読みの人のうち帯・年齢が合うのが1人'] += 1
            if os.environ.get('EN_DEBUG'):
                print('1人に', en, t, h2[0], hits, sep='\t')
            continue
        if os.environ.get('EN_DEBUG'):
            print('2人以上', en, t, hits)
        st['同じ所属に同じ読みが2人以上'] += 1
    # 3) 名前の辞書の読みで比べる。辞書には珍しい読み（「佐藤」＝さいとう、「英樹」＝よしき）もあるので、
    #    ここまでにつながった選手で実際に使われた読みを数え、よく出る漢字でその読みが一度も無いものは使わない
    SC, GC = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    def splits(k, w):
        w = tuple(w) if len(w) == 2 else tuple(w) * 2
        for i in range(1, len(k)):
            s, g = k[:i], k[i:]
            for a, b in {w, w[::-1]}:
                if (a in SUR.get(s, ()) or a in DS.get(s, ()) or a in DS.get(s.translate(OLD), ()) or a in (rn(rom(s)), rn(rom(s.translate(OLD))))) and \
                        (b in GIV.get(g, ()) or b in DG.get(g, ()) or b in DG.get(g.translate(OLD), ()) or b in (rn(rom(g)), rn(rom(g.translate(OLD))))):
                    yield s.translate(OLD), g.translate(OLD), a, b
    known = {(frozenset(rn(x) for x in e.split()), k) for k, v in jp.items() for e in v['en'] if len(e.split()) == 2}
    known |= {(frozenset(rn(x) for x in name_key(n).split()), _nm(j)) for (p, n, t), (j, _) in out.items() if len(name_key(n).split()) == 2}
    for w, k in known:
        for s, g, a, b in set(splits(k, w)):
            SC[s][a] += 1
            GC[g][b] += 1
    def usual(k, w):
        for s, g, a, b in splits(k, w):
            ns, ng = sum(SC[s].values()), sum(GC[g].values())
            if (SC[s][a] or ns < 5) and (GC[g][b] or ng < (2 if ns >= 25 else 8)):
                return True
        return False
    for (p, en, t), (j, _) in out.items():   # ここまでにつながった入賞も、その人の流れに足してから比べる（「Mami Hamada」がつながったあとの「Manami Hamada」など）
        JR[root(_nm(j))] |= ER[(name_key(en), t)]
    _cj.clear()
    done, SIDX, rest = set(), {}, []
    for key, nk, want, ks in pend:
        p, en, t = key
        if key in done:
            continue
        done.add(key)
        h2 = set()
        for k in ks:
            if k not in RD2:
                RD2[k] = readings2(k)
            if want in RD2[k]:
                if usual(k, want):
                    h2.add(root(k))
                elif os.environ.get('EN_DEBUG'):
                    print('珍しい読み', en, t, root(k), fits(nk, t, root(k)), sep='\t')
        h2 = [k for k in h2 if fits(nk, t, k)]
        lab = '辞書の読みと所属が同じ'
        if not h2 and not any(want in RD2[k] for k in ks):
            # 4) 名の漢字1字ずつの読みで比べる
            if t not in SIDX:
                SIDX[t] = collections.defaultdict(set)
                for k in ks:
                    if re.fullmatch(r'[一-龥々ヶぁ-んァ-ヶー﨑]+', k):
                        for i in range(1, len(k)):
                            s, g = k[:i].translate(OLD), k[i:].translate(OLD)
                            if s in DS or s in SUR or k[:i] in SUR:
                                for a in {rn(rom(s))} | {a for a, n in SC[s].items() if n} | (DS.get(s, set()) if sum(SC[s].values()) < 5 else set()):
                                    SIDX[t][a].add((root(k), g))
            toks = tuple(want) if len(want) == 2 else tuple(want) * 2
            h4 = {k for a, b in {toks, toks[::-1]} for k, g in SIDX[t].get(a, ()) if composes(g, b)}
            if len(h4) == 1:
                k = next(iter(h4))
                if fits(nk, t, k) and bjjsame.close([(d, 0, v) for d, _, v in conv(ER[(nk, t)])], [(d, 0, v) for d, _, v in conv(JR.get(k, ()))]):
                    h2, lab = [k], '1字ずつの読みと所属が同じ'
        if len(h2) == 1:
            out[key] = (h2[0], next((x for x in sorted(jp.get(h2[0], {'teams': ()})['teams']) if x in tcache[t]), '')); st[lab] += 1
            JR[h2[0]] |= ER[(nk, t)]; _cj.pop(h2[0], None)   # つないだ入賞も、その人の流れに足す
            if os.environ.get('EN_DEBUG'):
                print(lab[:2], en, t, h2[0], sep='\t')
        else:
            rest.append((key, nk, want))
    # 5) 柔術の大会には漢字の名前で出ていない選手を、同じジムのほかの競技（アマチュア修斗・キッズ修斗・アマチュア DEEP・キックなど）の試合の漢字の名前につなぐ
    #    （作業H 2026-12-16 9回目。手で見た約500人で間違いは1割未満だったので、条件をさらにきつくした：所属の鍵が同じ・よく使う読み・同じ読みの人が1人だけ・3年以内・大人と子どもが合う）
    KID = re.compile(r'キッズ|ジュニア(?!バンタム|フェザー|ライト|フライ|ウェルター|ミドル)|小学|中学|幼|[１-９1-9]年生|(?<!\d)[123]\d(?:\.\d)?\s*(?:kg|ｋｇ|㎏|キロ)|U-?\d\d')
    want5, pool5 = collections.defaultdict(list), collections.defaultdict(list)
    for key, nk, want in rest:
        if re.fullmatch(r'(free|other|フリー|無所属|no team|none)?', key[2].strip(), re.I):   # ジムの名前でないもの
            continue
        for x in tks(key[2]):
            want5[x].append((key, nk, want))
    ed = {}
    import glob
    for q in glob.glob(os.path.join(DATA, '**', 'events.tsv'), recursive=True):
        with open(q, encoding='utf-8') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                k = r.get('event_id') or r.get('sb_id')
                if k and r.get('date'):
                    ed.setdefault(k if r.get('event_id') else (os.path.dirname(q), k), r['date'])
    rows5 = []
    for q in sorted(glob.glob(os.path.join(DATA, '**', 'bouts.tsv'), recursive=True)) + sorted(glob.glob(os.path.join(DATA, '**', 'gyms.tsv'), recursive=True)):
        with open(q, encoding='utf-8') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                d = ed.get(r.get('event_id')) or ed.get((os.path.dirname(q), r.get('sb_id'))) or r.get('date') or ''
                t = ' '.join((r.get(c) or '') for c in ('label', 'title', 'weight'))
                if r.get('gym1') is not None:
                    rows5 += [(r.get('fighter1'), r['gym1'], d, t), (r.get('fighter2'), r.get('gym2'), d, t)]
                elif r.get('gym') is not None and r.get('name'):
                    rows5.append((r['name'], r['gym'], d, t))
    for n, g, d, t in rows5:
        n = _nm(n)
        if g and d and re.fullmatch(r'[一-龥々ヶぁ-んァ-ヶー﨑]{3,8}', n or '') and re.search('[一-龥]', n):
            for x in tks(g.strip()) & want5.keys():
                pool5[x].append((root(n), g.strip(), d, t))
    for x, ws in want5.items():
        ppl = collections.defaultdict(list)
        for n, g, d, t in pool5.get(x, ()):
            ppl[n].append((g, d, t))
        idx5, need = collections.defaultdict(list), {w for _, _, w in ws}
        for n in ppl:
            if n not in RD2:
                RD2[n] = readings2(n)
            for w in RD2[n] & need:
                idx5[w].append(n)
        for key, nk, want in ws:
            if key in out or len(x) < 2:
                continue
            c = idx5.get(want, [])
            if len({n.translate(OLD) for n in c}) != 1 or not usual(c[0], want) or not fits(nk, key[2], c[0]):
                continue
            mine = conv(ER[(nk, key[2])])
            kid = [bool(re.search(r'キッズ|ユース|ティーン|ジュニア|ピーウィー|キンダー|トドラー|マイティー|ミリン|インファン|小学|中学', v)) for d, _, v in mine]
            yr = lambda d: int(d[:4]) + (int(d[5:7] or 6) if len(d) > 6 else 6) / 12
            ys = [yr(d) for d, _, _ in mine if re.match(r'\d{4}', d)]
            hit = [g for g, d, t in ppl[c[0]] if re.match(r'\d{4}', d) and ys and min(abs(yr(d) - y) for y in ys) <= (2 if any(kid) else 3)
                   and (any(kid) if KID.search(t) else not all(kid) or not t)]
            if hit:
                out[key] = (c[0], hit[0]); st['ほかの競技の試合の名前と読み・所属が同じ'] += 1
                if os.environ.get('EN_DEBUG'):
                    print('ほか', *key, *c, hit[0], sep='\t')
    # 同じ名前・同じ所属の書き方なら、どの団体の入賞でも同じ人。片方の団体だけつながると、その入賞が先に日本語名の人の流れに入り、
    # 「同じ日の同じ区分に2人とも出ている」とみなされて、もう片方（AJP など）がつながらなかった（作業4 2026-12-17）
    same_nt = collections.defaultdict(set)
    for (p, n, t), v in out.items():
        same_nt[name_key(n), t].add(v)
    for key, nk, *_ in pend:
        if key not in out and key[2] and len({root(_nm(j)) for j, _ in same_nt.get((nk, key[2]), ())}) == 1:
            out[key] = sorted(same_nt[nk, key[2]])[0]; st['ほかの団体で同じ名前・所属がつながっている'] += 1
    # 7) 外国・日系の選手（Lucas Tahira、Kenny Ley など）は、日本の大会の結果やトーナメント表ではカタカナ（ルーカス・タヒラ、レイ・ケニー）で出ている。
    #    ローマ字をポルトガル語読みに寄せた音（rr→h、頭の r→h、e→i、o→u、子音だけのところに u）と、カタカナの音が同じで、
    #    同じ所属のカタカナの名前の選手が1人だけ、帯・年齢の流れにも無理がないときにつなぐ（作業10 2026-12-24。手で見た約700組と同じ決まり）。
    #    名前が日本語のローマ字だけでできている人（Sato Kenji など）は、漢字の読みの決まり（1〜6）に任せる。
    def _pt(x):
        x = rn(x)
        for a, b in (('rr', 'h'), ('lh', 'ri'), ('nh', 'ni'), ('ph', 'f'), ('th', 't'), ('w', 'u'), ('v', 'b'), ('y', 'i'), ('l', 'r'),
                     ('ck', 'k'), ('c', 'k'), ('q', 'k'), ('x', 'sh')):
            x = x.replace(a, b)
        x = re.sub(r'^r', 'h', x)
        x = re.sub(r'(?<=[^aiueo])(?=[^aiueon]|$)', 'u', x)
        return re.sub(r'(.)\1+', r'\1', x.replace('e', 'i').replace('o', 'u'))
    _syl = re.compile(r'^(?:(?:ky|gy|sh|sy|ch|ty|ny|hy|by|py|my|ry|j|ts|[kgsztdnhbpmyrwf])?[aiueo]|n)+$')
    # 名前も姓もよくある外国の名前（Bruno Pereira、Gustavo Silva など）は、同じジムに同じ名前の別の人がいることがあるのでつながない
    _com = set('silva santos oliveira pereira souza sousa costa lima ferreira rodrigues gomes martins alves ribeiro carvalho almeida lopes barbosa '
               'torres garcia smith johnson brown lee kim park williams jones martinez lopez gonzalez hernandez perez sanchez ramos cruz reyes dias nunes '
               'gustavo lucas gabriel rafael daniel thiago tiago bruno felipe pedro joao jose carlos marcos paulo rodrigo leonardo matheus mateus vinicius '
               'eduardo fernando diego andre ricardo marcelo luis luiz juan david michael john james thomas jonathan anderson alex alexandre victor vitor '
               'igor caio leandro ana maria julia beatriz mariana amanda camila isabella jessica xavier miguel'.split())
    KIDX = collections.defaultdict(set)
    for k, v in jp.items():
        if re.fullmatch(r'[ァ-ヶー]{4,}', k):
            w = _pt(rom(k))
            if len(w) >= 8:
                for t in v['teams']:
                    for x in tks(t):
                        KIDX[x, w].add(root(k))
    import itertools
    for p, ja, en, t in rows:
        if ja or not en or not t:
            continue
        key = (p, re.sub(r'\s+', ' ', en).strip(), t)
        if key in out:
            continue
        nk = name_key(en)
        toks = nk.split()
        if any(m[1] == '×' for m in manual.get(nk, ()) if m[0].search(t)):   # 別の人と分かっているもの
            continue
        if not 2 <= len(toks) <= 3 or all(_syl.match(rn(x)) for x in toks) or set(toks) <= _com or re.fullmatch(r'(free|other|フリー|無所属|no team|none)?', t.strip(), re.I):
            continue
        c = set()
        for q in itertools.permutations(toks):
            w = _pt(''.join(q))
            for x in tks(t):
                c |= KIDX.get((x, w), set())
        if len(c) == 1:
            k = next(iter(c))
            if fits(nk, t, k):
                out[key] = (k, next((x for x in sorted(jp.get(k, {'teams': ()})['teams']) if same_team(t, x)), '')); st['カタカナの名前と読み・所属が同じ'] += 1
                if os.environ.get('EN_DEBUG'):
                    print('カナ', *key, k, sep='\t')
    # 8) 同じローマ字の名前が、所属の書き方だけ違う入賞（インファイトジャパン と Infight Japan、Rul Bjj と Tree Rul Bjj など）で
    #    もうつながっているときは、同じ人とする（6. は所属の文字が同じときだけ。作業10 2026-12-24。手で見た約200組と同じ決まり）。
    #    つながっている先が2人以上・帯や年齢の流れに無理があるときはつながない。
    by_nk = collections.defaultdict(set)
    for (p, n, t), (j, _) in out.items():
        if t:
            by_nk[name_key(n)].add((t, root(_nm(j)), j))
    for p, ja, en, t in rows:
        if ja or not en or not t:
            continue
        key = (p, re.sub(r'\s+', ' ', en).strip(), t)
        nk = name_key(en)
        if key in out or nk not in by_nk or len(nk.split()) < 2 or set(nk.split()) <= _com:
            continue
        if any(m[1] == '×' for m in manual.get(nk, ()) if m[0].search(t)):
            continue
        hit = {(r, j) for t2, r, j in by_nk[nk] if same_team(t, t2)}
        if len({r for r, _ in hit}) == 1:
            r, j = sorted(hit)[0]
            if fits(nk, t, r):
                out[key] = (j, next((x for x in sorted(jp.get(r, {'teams': ()})['teams']) if same_team(t, x)), '')); st['同じ名前で所属の書き方違いがつながっている'] += 1
                if os.environ.get('EN_DEBUG'):
                    print('書き方', *key, j, sep='\t')
    # 9) IBJJF のキッズなどで名が頭文字だけの入賞（「K. Nitta」「A. Soshi」）。同じ所属（文字も同じ）でもうつながっているローマ字の名前のうち、
    #    名字が同じで名がその頭文字で始まる人が1人だけ、同じ所属の入賞に同じ形の別の名前（つながっていない人も）がなく、帯・年齢の流れに無理がないときにつなぐ
    #    （作業10 2026-12-25。手で見た約40人と同じ決まり。同じ所属に「Ryoji Okada」「Renji Okada」のように2人いるときはつながない）
    init_idx, init_ja = collections.defaultdict(set), {}
    for (p, n, t), (j, _) in out.items():
        tk_ = re.findall(r'[A-Za-z]+', n)
        if t and len(tk_) == 2 and '.' not in n:
            for g, s in ((tk_[0], tk_[1]), (tk_[1], tk_[0])):
                init_idx[(t.strip().lower(), s.lower(), g[0].lower())].add(root(_nm(j)))
                init_ja.setdefault(root(_nm(j)), j)
    names_at = collections.defaultdict(set)
    for p, ja, en, t in rows:
        if en and t and not ja and '.' not in en:
            names_at[t.strip().lower()].add(name_key(en))
    linked_at = collections.defaultdict(set)
    for (p, n, t), (j, _) in out.items():
        if t:
            linked_at[t.strip().lower(), name_key(n)].add(root(_nm(j)))
    for p, ja, en, t in rows:
        if ja or not en or not t:
            continue
        key = (p, re.sub(r'\s+', ' ', en).strip(), t)
        m = re.fullmatch(r'([A-Za-z])\.\s*([A-Za-z]+)', key[1])
        if key in out or not m:
            continue
        tl, ini, sur = t.strip().lower(), m[1].lower(), m[2].lower()
        c = init_idx.get((tl, sur, ini), set())
        if len(c) != 1:
            continue
        k = next(iter(c))
        same = [nk2 for nk2 in names_at[tl] if len(nk2.split()) == 2 and any(s == sur and g[0] == ini for g, s in (nk2.split(), nk2.split()[::-1]))]
        if any(linked_at.get((tl, nk2), set()) != {k} for nk2 in same):
            continue
        if fits(name_key(en), t, k):
            out[key] = (init_ja[k], next((x for x in sorted(jp.get(k, {'teams': ()})['teams']) if same_team(t, x)), '')); st['名が頭文字だけで同じ所属に1人'] += 1
            if os.environ.get('EN_DEBUG'):
                print('頭文字', *key, k, sep='\t')
    st['つながらない'] += sum(1 for key, _, _ in rest if key not in out)
    if os.environ.get('EN_CAND'):
        G = collections.defaultdict(set)
        for k in jp:
            if k not in RD: RD[k] = readings(k)
            for w in RD[k]: G[w].add(root(k))
        with open(os.environ['EN_CAND'], 'w') as f:
            for key, nk, want in rest:
                if key in out: continue
                c = {x for x in G.get(want, ()) if fits(nk, key[2], x)}
                if len(c) == 1:
                    k = next(iter(c))
                    a = sorted(conv(ER[(nk, key[2])])); b = sorted(_cj.get(k) or conv(JR.get(k, ())))
                    f.write('\t'.join([str(len(a)), *key, k, ' / '.join(sorted(jp.get(k, {'teams': ()})['teams']))[:200], ' | '.join(f'{d} {p} {v}' for d, p, v in a)[:300], ' | '.join(f'{d} {p} {v}' for d, p, v in b)[:400]]) + '\n')
    if os.environ.get('EN_REL'):
        # 関係の深いジム（つながった選手が、ローマ字の所属と日本語名の記録の所属の両方に3人以上いる組）の日本語名の選手で、
        # 読み（辞書の読みも）が合い、帯・年齢の流れが合う人が1人だけの組の一覧（作業10 2026-12-25。手で確かめて en_links_manual.tsv に足すための一覧）
        REL = collections.defaultdict(set)
        for (p, n, t), (ja, tj) in out.items():
            for t2 in jp.get(root(re.sub(r'[\s　・･]', '', ja)), {'teams': ()})['teams']:
                if t and not same_team(t, t2):
                    REL[(t, t2)].add(ja)
        rel = collections.defaultdict(set)
        for (a, b), v in REL.items():
            if len(v) >= int(os.environ.get('EN_REL_MIN') or 3):
                rel[a].add((b, len(v)))
        with open(os.environ['EN_REL'], 'w') as f:
            for key, nk, want in rest:
                if key in out or key[2] not in rel:
                    continue
                c = {}
                for b, nshare in rel[key[2]]:
                    for k in by_team.get(b, ()):
                        if k not in RD2:
                            RD2[k] = readings2(k)
                        if want in RD2[k] and fits(nk, key[2], root(k)):
                            c.setdefault(root(k), set()).add(f'{b}({nshare})')
                if len(c) == 1:
                    k, bs = next(iter(c.items()))
                    a = sorted(conv(ER[(nk, key[2])])); bb = sorted(_cj.get(k) or conv(JR.get(k, ())))
                    f.write('\t'.join([str(len(a)), *key, k, ' / '.join(sorted(bs))[:150], ' | '.join(f'{d} {p} {v}' for d, p, v in a)[:300], ' | '.join(f'{d} {p} {v}' for d, p, v in bb)[:400]]) + '\n')
    if os.environ.get('EN_SURN'):
        # 同じ所属（系列を含む）で、姓の読みだけ合い、名の漢字の読みが辞書で決まらない日本語名の選手（作業10 2026-12-24。手で名の読みを確かめるための一覧）
        PK = {key: ks for key, nk, want, ks in pend}
        JPY = {(name_key(r['name_en']), r['team']) for r in csv.DictReader(open(os.path.join(DATA, 'team/work/romaji_left.tsv'), encoding='utf-8'), delimiter='\t') if r.get('jp_name') == 'y'} if os.path.exists(os.path.join(DATA, 'team/work/romaji_left.tsv')) else None
        SKIP = {tuple(r[1:4]) for r in csv.reader(open(os.environ['EN_SURN_SKIP'], encoding='utf-8'), delimiter='\t')} if os.environ.get('EN_SURN_SKIP') else set()
        with open(os.environ['EN_SURN'], 'w') as f:
            for key, nk, want in rest:
                if key in out or key not in PK or key in SKIP or (JPY is not None and (nk, key[2]) not in JPY):
                    continue
                toks = tuple(want) if len(want) == 2 else tuple(want) * 2
                INIT = os.environ.get('EN_SURN_INIT')
                if INIT and not any(len(x) == 1 for x in toks):
                    continue
                c = set()
                for k in PK[key]:
                    if not re.fullmatch(r'[一-龥々ヶぁ-んァ-ヶー﨑]+', k):
                        continue
                    for i in range(1, len(k)):
                        s, g = k[:i], k[i:]
                        ss = SUR.get(s, set()) | DS.get(s, set()) | DS.get(s.translate(OLD), set()) | {rn(rom(s))}
                        for a, b in {toks, toks[::-1]}:
                            if a in ss and len(a) >= 3:
                                if INIT:   # 名が頭文字だけ（IBJJF のキッズ）：名の1字目の読みがその字で始まる人だけ
                                    if not _KR:
                                        _KR.update({r['kanji']: r['readings'].split() for r in tsv('kanji_readings.tsv')})
                                    if len(b) != 1 or not any(x.startswith(b) for x in _kana1(g[0]) | GIV.get(g, set()) | DG.get(g, set()) | {rn(rom(g))}):
                                        continue
                                c.add((root(k), k, g, b))
                if INIT:
                    c = {x for x in c if fits(nk, key[2], x[0])}
                    if c and len({x[0] for x in c}) <= 3:
                        a = sorted(conv(ER[(nk, key[2])]))
                        for r_, k, g, b in sorted(c):
                            bb = sorted(_cj.get(r_) or conv(JR.get(r_, ())))
                            f.write('\t'.join([str(len(a)), *key, b, k, g, str(len({x[0] for x in c})), ' / '.join(sorted(jp.get(k, {'teams': ()})['teams']))[:150], ' | '.join(f'{d} {p} {v}' for d, p, v in a)[:250], ' | '.join(f'{d} {p} {v}' for d, p, v in bb)[:300]]) + '\n')
                    continue
                # 書き間違いの近い読み（姓＋名のつなぎがローマ字とほぼ同じ）
                full = {rn(toks[0]) + rn(toks[1]), rn(toks[1]) + rn(toks[0])}
                for k in PK[key]:
                    if k not in RD2:
                        RD2[k] = readings2(k)
                    best = 0
                    for w in RD2[k]:
                        ww = tuple(w) if len(w) == 2 else tuple(w) * 2
                        for s in (ww[0] + ww[1], ww[1] + ww[0]):
                            best = max(best, max(difflib.SequenceMatcher(None, s, f).ratio() for f in full))
                    if best >= 0.86:
                        c.add((root(k), k, '~%.2f' % best, ''))
                c = {x for x in c if fits(nk, key[2], x[0])}
                if c and len({x[0] for x in c}) <= 3:
                    a = sorted(conv(ER[(nk, key[2])]))
                    for r_, k, g, b in sorted(c):
                        bb = sorted(_cj.get(r_) or conv(JR.get(r_, ())))
                        f.write('\t'.join([str(len(a)), *key, b, k, g, str(len({x[0] for x in c})), ' / '.join(sorted(jp.get(k, {'teams': ()})['teams']))[:150], ' | '.join(f'{d} {p} {v}' for d, p, v in a)[:250], ' | '.join(f'{d} {p} {v}' for d, p, v in bb)[:300]]) + '\n')
    with open(os.path.join(DATA, 'en_links.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['promotion', 'name_en', 'team', 'name_ja', 'team_ja'])
        for (p, n, t), (ja, tj) in sorted(out.items()):
            w.writerow([p, n, t, ja, tj])
    print(dict(st), '→', len(out), '通りの表記を data/en_links.tsv に書いた')


if __name__ == '__main__':
    main()
