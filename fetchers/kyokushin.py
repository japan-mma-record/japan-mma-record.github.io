#!/usr/bin/env python3
"""極真会館・新極真会の全日本・全世界（オープン、ウエイト制、女子）の公式の記録から、大会の入賞者を取り込む（作業K、2026-12-17 から）。
GitHub の自動実行（.github/workflows/kyokushin.yml）で毎週動く。Python の標準機能だけで動く。

  極真会館：https://www.kyokushinkaikan.org/news/record/ の一覧（1ページ目）から、全日本・全世界の大会の「入賞者」の記事を読む
  新極真会：https://www.shinkyokushinkai.co.jp/archive/records/ の大会ごとの公式記録のページを読む

  書き出し：data/kyokushin/podium.tsv・data/shinkyokushin/podium.tsv（書式は data/podium.tsv と同じ）と events.tsv（大会。sb_id・date・name・venue・url）
  すでに書き出してある大会は書き直さない（名前の書き方を手で直した行を残すため）。新しい大会だけ足す。
  試合（bouts.tsv）は手で足したもの。

  python3 fetchers/kyokushin.py            … 新しい大会を読む（ネットが要る）
  python3 fetchers/kyokushin.py local <k|s> <文字にしたページ>…   … 保存したページ（1行目が URL）から読む
"""
import csv, html, os, re, sys, time, unicodedata, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'JapanMMARecordBot/1.0 (https://japan-mma-record.github.io/; record archive)'
KLIST = 'https://www.kyokushinkaikan.org/news/record/'
KTOUR = 'https://www.kyokushinkaikan.org/news/tournament/'   # 公式記録の一覧に載るのが遅れる大会（第58回全日本など）があるので、公式大会の一覧の「入賞者」の記事も見る
SREC = 'https://www.shinkyokushinkai.co.jp/archive/records/%s/'
SPAGES = {'1214': '全日本空手道選手権大会', '51586': '全世界空手道選手権大会', '51587': '全世界ウエイト制', '1216': '全日本ウエイト制空手道選手権大会', '1218': '全日本女子'}
COLS = ['promotion', 'date', 'event_name_ja', 'division', 'place', 'name_ja', 'name_en', 'team', 'source_url', 'venue', 'entrants']
ECOLS = ['sb_id', 'date', 'name', 'venue', 'url']
NFK = lambda s: unicodedata.normalize('NFKC', s or '')
KAN = {'一': '1', '二': '2', '三': '3', '四': '4', '五': '5', '六': '6', '七': '7', '八': '8'}
AW = r'敢闘賞|技能賞|試[し割]*割り?賞|試割り?賞|新人賞|若獅子賞|マス大山賞|特別賞|最優秀選手賞'
PLACE = re.compile(r'(優\s*勝|準\s*優\s*勝|第\s*[1-8一二三四五六七八]\s*位|[1-8]\s*位|' + AW + r')(?:\s*(?:1st|2nd|3r?[dt]h?|[4-8]th)\s*Pl[ae]ce)?\s*(?:[/:]|(?=\s))\s*')
COUNTRY = ('日本 ロシア ブラジル ブルガリア リトアニア カザフスタン カザフスンタン ポーランド ハンガリー ドイツ フランス スペイン オランダ イギリス 英国 イラン カナダ アメリカ オーストラリア ウクライナ ジョージア グルジア アゼルバイジャン '
           'アルメニア デンマーク スウェーデン ノルウェー スイス ベルギー イタリア ルーマニア チリ アルゼンチン 南アフリカ 中国 台湾 インド ニュージーランド セルビア クロアチア チェコ スロバキア ラトビア エストニア ベラルーシ モンゴル 米国 USA '
           'ギリシャ ギリシア フィンランド キルギス ウズベキスタン モルドバ モロッコ コンゴ バングラデシュ スリランカ パキスタン シンガポール 韓国 香港 ベトナム ポルトガル オーストリア アイルランド スコットランド トルコ レバノン シリア イスラエル エジプト ボツワナ コスタリカ コロンビア ペルー メキシコ 無所属 フリー').split()


def lines(h):
    """ページの HTML を1行ずつの文字にする（.github/workflows/textdump.yml と同じ）"""
    h = re.sub(r'(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->', '', h)
    h = re.sub(r'(?i)<br\s*/?>|</p>|</div>|</tr>|</li>|</h\d>|</dd>|</dt>', '\n', h)
    h = html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'(?i)</td>|</th>', '\t', h)))
    return [x.strip() for x in h.split('\n') if x.strip()]


def dates(s):
    """「2002年11月23日(土)24日(日)」「1984年1月20～22日」「1992年10月31日～11月1日」の最後の日"""
    s = re.sub(r'[（(][月火水木金土日・祝/振休]+[）)]', '', NFK(s))
    m = re.search(r'(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})(.*)', s)
    if not m:
        return ''
    y, mo, d = int(m[1]), int(m[2]), int(m[3])
    t = re.split(r'[=/]|場所|出場|主催', m[4])[0]
    for x in re.finditer(r'(?:(\d{1,2})月)?\s*(\d{1,2})日?', t):
        if not re.match(r'^[\s日、,・･~〜～\-–()（）\d月]*$', t[:x.end()]):
            break
        mo, d = int(x[1] or mo), int(x[2])
    return f'{y:04d}-{mo:02d}-{d:02d}'


def jname(n):
    n = re.sub(r'\s*[・･]\s*', '・', re.sub(r'\s+', ' ', n).strip(' 　、,.・'))
    if re.search(r'[ァ-ヶ]', n) and not re.search(r'[一-龥ぁ-ん]', n):
        return n.replace(' ', '・')
    return n.replace(' ', '') if re.search(r'[ぁ-んァ-ヶ一-龥]', n) else n


def entry(s):
    """1人分（「内田義晃（22）」「西村界人　NISHIMURA KAITO（東京城北支部）」「岡本徹（30）城西三和」「中井一欽/城南川崎支部」「島本雄二　日本/Champion　YujiShimamoto」）→ 名前, ローマ字, 所属"""
    s = re.sub(r'⟨[^⟩]*⟩', '', NFK(s)).strip()
    s = re.split(r'/\s*(?:Champion|[1-8](?:st|nd|rd|th)\b|Best |Tameshi)', s)[0]
    s = re.sub(r'[\[【(]?\s*=?\s*\d+枚\s*[\])】]?', lambda m: ')' if m[0].endswith(')') and not m[0].startswith('(') else '', s)
    m = re.match(r'^([^()/]+?)\s*\(\s*\d*\s*\)\s*([^\s()/]+)$', s)   # 「岡本徹(30)城西三和」
    if m:
        s = f'{m[1]} ({m[2]})'
    s = re.sub(r'(?<=[ァ-ヶー一-龥])\s*/\s*[A-Z][A-Za-z .]+(?=\(|$|\))', '', s)
    s = re.sub(r'\(\s*\d*\s*(?:歳)?\)?(?=\s|$|\(|[^\d)])', lambda m: ' ' if re.fullmatch(r'\(\s*\d*\s*歳?\)', m[0]) else m[0], s).strip()
    team = ''
    m = re.search(r'\(([^()]*(?:\([^()]*\)[^()]*)*)\)?\s*$', s)
    if m and m.start():
        team, s = m[1], s[:m.start()]
        s = re.sub(r'\([^)]*\)', ' ', s)
    else:
        s = re.sub(r'\([^)]*\)', ' ', s)
    s = s.strip()
    en = ''
    if re.search(r'[ぁ-んァ-ヶ一-龥]', s):
        m = re.search(r'\s+([A-Z][A-Za-z\'.\- ]{3,})$', s)
        if m:
            en, s = re.sub(r'\s+', ' ', m[1]).strip().title(), s[:m.start()].strip()
        if not team and '/' in s:
            s, team = s.split('/', 1)
        if not team:
            m = re.match(r'^(\S+(?:\s\S+)?)\s+(\S*(?:支部|道場|会館|本部|流|塾|MAC|会|直轄\S*|' + '|'.join(COUNTRY) + r'))$', s)
            if m:
                s, team = m[1], m[2]
    team = team.strip(' =')
    team = re.sub(r'^(?:I\.K\.O\.)?日本/', '', team).strip()
    return jname(re.sub(r'[・\s]*[()].*$', '', s)), en, team


def gym(team, org):
    """所属：国名だけのものは入れない。支部は「極真会館東京城西支部」「新極真会福岡支部」のように団体の名前を付ける（「福岡支部」だけだとほかの団体のジムと混ざるため）"""
    t = re.sub(r'\s+', '', team or '')
    t = re.sub(r'^I[,.]K[,.]O[,.]', 'I.K.O.', t)
    if not t or t in COUNTRY or re.fullmatch(r'(?:I\.K\.O\.)?(?:日本|JAPAN)|[A-Z]{3,}|[ァ-ヶー・]+|[A-Za-z]+.*・・.*|.*手刀.*|(?:ヨーロッパ|アジア|アメリカ|オセアニア)/.*|team|\w*prize', t):
        return ''
    m = re.fullmatch(r'I\.K\.O\.([A-Z]+|[ァ-ヶー]+)', t)
    if m:
        return '極真会館（' + {'RUSSIA': 'ロシア', 'FRANCE': 'フランス', 'BULGARIA': 'ブルガリア', 'BRAZIL': 'ブラジル', 'USA': 'アメリカ', 'AMERICA': 'アメリカ', 'SPAIN': 'スペイン', 'POLAND': 'ポーランド', 'UKRAINE': 'ウクライナ', 'CANADA': 'カナダ'}.get(m[1], m[1]) + '）'
    if re.fullmatch(r'[^極真]*支部(?:道場)?|総本部.*|本部直轄.*', t):
        return ('極真会館' if org == 'k' else '新極真会') + t
    t = t.replace('新会ロシア', 'ロシア')
    if org == 's' and re.fullmatch(r'[一-龥ぁ-んァ-ヶー]{2,8}', t.replace('極真', '', 1)) and not re.search(r'道場|会$|館|塾|流|高校|部$|MAC|センター|チーム', t):   # 「城南川崎」「高知」のように支部の名前だけのもの
        return f"新極真会（{t.replace('極真', '', 1)}）"
    return t


DIVWORD = re.compile(r'^[◆■●【\[(]?\s*(?:■\s*)?((?:男子|女子|軽|中|重|無差別|-|\+|\d)[^/]{0,40}?|型(?:の部|競技)?[・]?(?:男子|女子)?|(?:男子|女子)(?:入賞)?(?:結果|者)|フルコンタクトの部|ライトコンタクトの部)\s*[】\])]?$')


def division(s):
    """区分の見出しならその名前、違えば None。"""
    t = re.sub(r'\s+', ' ', NFK(s).replace('－', '-').replace('−', '-').replace('＋', '+')).strip()
    t = re.sub(r"\s*\((?:Men|Women)[^)]*\)", lambda m: ''.join(re.findall(r'[-+]\s*\d+\s*kg', m[0])[:1]) and '(' + re.findall(r'[-+]\s*\d+\s*kg', m[0])[0] + ')', t)
    t = re.sub(r'([-+]\s*\d+\s*kg)(級?)\s*\(\s*\1\s*\)', r'\1\2', t)
    t = re.split(r'/\s*(?:WOMEN|MEN|Women|Men|KATA)', t)[0].strip()
    t = re.sub(r'\s*(?:入賞結果|入賞者|の部門)$', '', t)
    m = DIVWORD.match(t)
    if not m or re.search(r'歳|yr|大会|日\(|優勝|トーナメント|勝ち上がり|戦|\d{4}年|年\d|^\d+月|準々|⟨|開催|選手', t):
        return None
    if not re.search(r'級|男子|女子|型|の部|無差別|kg|量', m[1]):
        return None
    t = re.sub(r'\s+', '', m[1]).replace('以下', '')
    t = re.sub(r'(?:Light|Middle|Heavy|SuperHeavy|Feather)Weight', '', t).replace('65g超', '65kg超')
    return re.sub(r'(?:結果|者)$', '', re.sub(r'^型(?:の部|競技)', '型', t))


def full_div(sect, div):
    """男女の見出しと階級を合わせて「男子オープン」「男子軽量級(-70kg)」「女子オープン」にする"""
    d = re.sub(r'の部$', '', div or '')
    sx = '女子' if '女子' in (sect or '') + d else '男子'
    d = re.sub(r'男子|女子', '', d).strip('・ ')
    d = re.sub(r'\((?=[^)]*$)([^)]*)$', r'(\1)', d)
    d = d.replace('(', '（').replace(')', '）')
    if d.startswith('型'):
        return '型' + sx
    if d in ('', '無差別', '無差別級', 'フルコンタクト'):
        return sx + ('オープン')
    return sx + d


def results(ls, sect='', carry=True):
    """大会1つ分の行 → [(区分, 順位, 名前, ローマ字, 所属)]"""
    sect0 = sect
    out, div, aw, best, skip = [], '', None, None, False
    cont = ''
    for raw in ls:
        s = NFK(raw).strip()
        if re.match(r'(?i)^(?:\d(?:st|nd|rd|th)|3th)\b|^(?:fighting|best|technique|shiwari|tameshi)|^(?:men|women) |^(?:決勝|大会記録|準決勝|勝ち上がり|◎|※)', s):
            if re.match(r'^(?:決勝|大会記録|準決勝)', s):
                break
            continue
        d = division(raw)
        if d is not None:
            aw = best = None
            if re.fullmatch(r'男子|女子', d):
                sect, cont = d, '型' if cont == '型' else ''
                div = cont
            elif d == '型':
                cont = div = '型'
            elif d in ('フルコンタクトの部', 'ライトコンタクトの部'):
                cont, div = '' if d[0] == 'フ' else 'ライトコンタクト', ''
                div = cont
            else:
                if re.search('男子|女子', d):
                    sect = re.search('男子|女子', d)[0]
                cont = cont if cont != '型' else ''
                div = cont + d
            continue
        if re.search(r'大会', s) and not PLACE.match(s) and len(s) < 60:
            skip = bool(re.search(r'ワールド(?:ユース|シニア|チーム|エリート)|高校生|青少年|型競技', s)) and not re.search(r'全日本ウ[ェエ]イト|世界女子空手道選手権大会/', s)
            if not re.search('/|・|&', s):
                sect, div, cont = '女子' if re.search('女子', s) else '' if sect == sect0 == '' or re.search('全日本空手道', s) else sect, '', ''
            continue
        if skip:
            continue
        if re.match(r'^ベスト\s*(?:8|16)$', s):
            best = NFK(s).replace(' ', '')
            aw = None
            continue
        # 1行に何人もいる行（「優勝/A 準優勝/B 3位/C」）を分ける
        ps = [m for m in PLACE.finditer(s) if m.start() == 0 or s[m.start() - 1] in ' \u3000']
        if ps and ps[0].start() == 0:
            best = None
            for i, m in enumerate(ps):
                body = s[m.end():ps[i + 1].start() if i + 1 < len(ps) else len(s)]
                p = re.sub(r'\s', '', m[1])
                p = re.sub(r'[一二三四五六七八]', lambda x: KAN[x[0]], p)
                p = '1' if p == '優勝' else '2' if p == '準優勝' else re.sub(r'^第?([1-8])位$', r'\1', p)
                p = re.sub(r'試.*割.*賞', '試割り賞', p)
                p = p if p in '123' else p + '位' if p.isdigit() else p
                aw = p if '賞' in p else None
                if p == '1' and not div and not sect and any(o[1] == '1' for o in out):
                    sect = '女子'   # 男子・女子の見出しが無く、男子の賞のあとに女子の優勝から始まるページ（新極真会の第46回全日本・第11回世界）
                for one in (re.split(r'(?<=\))\s*/\s*', body) if re.search(r'\)\s*/\s*\S', body) and not re.search(r'/\s*(?:\d(?:st|nd|rd|th)|Best|Champion)', body) else
                            re.split(r'\s/\s|/(?=[一-龥]{2,5}(?:/|$))', body) if aw and (body.count('/') != 1 or ' / ' in body) else [body]):
                    n, en, t = entry(one)
                    if n and len(n) <= 30 and 'prize' not in n and not re.match(r'\d|[（(・:]', n):
                        out.append((full_div(sect, div), p, n, en, t))
            continue
        if aw or best:
            n, en, t = entry(raw)
            if n and 2 <= len(n) <= 25 and not re.match(r'\d', s) and (best or '(' in s) and not re.search(r'大会|トーナメント|トーナ|株式|協賛|写真|\d{4}', s):
                out.append((full_div(sect, div), aw or best, n, en, t))
                continue
            if not n or not best:
                aw = None
    return out


def kname(title):
    """大会名（「第○回全日本空手道選手権大会」の形にそろえる）"""
    t = NFK(title)
    t = re.sub(r'\s*-\s*極真会館$', '', t)
    t = re.sub(r'\s*\((?=\d{4}年).*$', '', t)
    t = re.sub(r'(?<=大会)・女子の部$|/ワールド.*型競技', '', re.sub(r'空手道選手権大会$', '', t) + '空手道選手権大会' if '/ワールド' in t else t)
    t = re.sub(r'オープントーナメント|^20\d\d\s+(?=第)|結果$|[・ ]*入賞者$|^\d+月\d+日\(.\)', '', t)
    t = re.sub(r'\s+', '', t).replace('ウェイト', 'ウエイト').strip('・ ')
    return re.sub(r'(ウエイト制|体重別|全日本|全世界)大会$', r'\1空手道選手権大会', t)


VENUE = {'千葉幕張メッセ': '幕張メッセ', '代々木第一体育館': '国立代々木競技場第一体育館', '代々木第二体育館': '国立代々木競技場第二体育館', '(エディオンアリーナ大阪)大阪府立体育会館': '大阪府立体育会館（エディオンアリーナ大阪）',
         '武蔵野の森総合スポーツプラザ': '武蔵野の森 総合スポーツプラザ', 'リトアニア・ビリニュス': 'リトアニア・ビリニュス', '国立代々木競技場第一体育館': '国立代々木競技場第一体育館', '両国・国技館': '両国国技館'}


def venue(v):
    v = re.sub(r'[ \u3000]+', '', NFK(v)).replace('武蔵野の森総合', '武蔵野の森 総合')
    v = VENUE.get(v, v)
    return v.replace('(', '（').replace(')', '）').replace('･', '・')


def kpage(ls, title='', url=''):
    """極真会館の入賞者の記事1つ → (日付, 大会名, 会場, 入賞者)"""
    t = title or ls[1]
    nm = kname(t)
    if not re.search(r'選手権|体重別|ウエイト制', nm):
        return None
    body = [x for x in ls if x]
    i = max([k for k, x in enumerate(body) if kname(x) == nm][:6] or [0])
    body = body[i + 1:]
    j = next((k for k, x in enumerate(body) if re.search(r'協賛|^一覧へ|^前の記事|^次の記事|^関連', x)), len(body))
    body = body[:j]
    cand = [t] + body[:25]
    date = next((dates(x) for x in cand if dates(x)), '')
    if not date:   # 「8月23日（土）24日（日）に開催された」のように年の無い記事は、記事の日付の年を使う
        y = next((m[1] for x in body[:5] + ls[:40] for m in [re.match(r'^(20\d\d)\.\d+\.\d+$', x)] if m), '')
        for x in body[:12]:
            m = re.search(r'(\d{1,2})月\d{1,2}日', NFK(x))
            if y and m:
                date = dates(f'{y}年' + NFK(x)[m.start():])
                break
        else:
            m = next((m for x in body[:5] + ls[:40] for m in [re.match(r'^(20\d\d)\.(\d+)\.(\d+)$', x)] if m), None)
            date = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}' if m else ''
    v = ''
    for x in cand:
        m = re.search(r'(?:日|\))\s*[=/]\s*(?:日本・|米国|千葉・)?\s*([^\s)]+(?:\([^)]*\))?[^)]*)', NFK(x))
        if m and re.search(r'\d月', NFK(x)):
            v = re.split(r'\s+出場', m[1])[0].strip()
            v = re.sub(r'^.*国', '', v) if '米国' in v else v
            break
    if not v:
        m = next((m for x in body[:6] for m in [re.search(r'(?:に、?|\)|、)([^、()]{3,20}(?:館|アリーナ|プラザ|メッセ)(?:\([^()]*\))?)で(?:開催|行われ)', NFK(x))] if m), None)
        v = m[1].lstrip('に') if m else ''
    return date, nm, venue(v), results(body, '女子' if '女子' in nm and '・' not in nm else '')


def spage(ls, kind):
    """新極真会の公式記録のページ（1ページに全部の回が載っている）→ [(日付, 大会名, 会場, 入賞者)]"""
    starts = [i for i, x in enumerate(ls) if re.match(r'^第\d+回(?:全日本大会|世界大会|ウエイト制大会|全日本女子大会|国際女子大会|カラテワールドカップ/|カラテワールドカップ／|全世界ウエイト制大会)', NFK(x)) and len(x) < 90]
    out = []
    for a, b in zip(starts, starts[1:] + [len(ls)]):
        x = ls[a:b]
        n = int(re.match(r'^第(\d+)回', NFK(x[0]))[1])
        di = next((i for i, y in enumerate(x[:9]) if dates(y)), None)
        if di is None and kind == '全世界空手道選手権大会' and n == 13:   # 公式記録に日付と会場が書かれていない回（日付は公式の大会2日目の記事）
            x = x[:1] + ['2023年10月15日', '場所：東京体育館'] + x[1:]
            di = 1
        if di is None or '国際女子' in x[0]:
            continue
        date = dates(x[di])
        ve = next((y for y in x[di + 1:di + 5] if re.match(r'^場所', y)), '')
        ve = re.sub(r'^場所\s*[:：]\s*', '', ve) or (x[di + 1] if re.search(r'館|アリーナ|競技場|六本木', x[di + 1]) and len(x[di + 1]) < 30 else '')
        nm = {'全世界ウエイト制': f'第{n}回全世界ウエイト制空手道選手権大会' if n >= 6 else f'第{n}回カラテワールドカップ（全世界ウエイト制）'}.get(kind) or (f'第{n}回全日本女子空手道選手権大会' if kind == '全日本女子' else f'第{n}回{kind}')
        date = SDATE.get(date, date)
        out.append((date, nm, venue(ve), results(x[di + 1:], '女子' if kind == '全日本女子' else ''), n))
    return out


# 1994年の分裂より後の大会だけを新極真会に入れる（前の大会は極真会館の方に入れる）
SDATE = {'2005-10-05': '2005-10-09'}   # 公式記録の「2005年10月4・5日」は火・水曜日で、日本語版 Wikipedia「新極真会」の2005年の項は10月8日・9日（土・日）。書き間違いとみて直す
SFIRST = {'全日本空手道選手権大会': 28, '全世界空手道選手権大会': 6, '全世界ウエイト制': 1, '全日本ウエイト制空手道選手権大会': 12, '全日本女子': 1}
KSKIP = re.compile(r'親善|極真祭|セミコン|型競技大会|型大会|型交流|スケジュール|東日本|西日本|トーナメント決定|エリート|レポート|リスト')


def read(p, cols):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp, delimiter='\t'))


def write(p, cols, rows):
    with open(p, 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, cols, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)


def add(org, found):
    """見つけた大会のうち、まだ無いものを書き足す。同じ日の大会（男子と女子のページが別のもの）は1つにまとめる"""
    d = os.path.join(ROOT, 'data', 'kyokushin' if org == 'k' else 'shinkyokushin')
    os.makedirs(d, exist_ok=True)
    pr = 'kyokushin' if org == 'k' else 'shinkyokushin'
    ev, pd = read(os.path.join(d, 'events.tsv'), ECOLS), read(os.path.join(d, 'podium.tsv'), COLS)
    have = {e['date'] for e in ev}
    new = {}
    for date, nm, ve, rs, url in found:
        if not date or not rs or date in have:
            continue
        if date in new:
            e = new[date]
            if nm not in e['name']:
                e['name'] = e['name'] + '・' + nm if '女子' in nm else nm + '・' + e['name']
        else:
            e = new[date] = {'sb_id': date.replace('-', ''), 'date': date, 'name': nm, 'venue': ve, 'url': url, 'rows': []}
        for r in rs:
            e['rows'].append((r, url))
    for date in sorted(new):
        e = new[date]
        ev.append(e)
        seen = set()
        for (dv, pl, n, en, t), url in e['rows']:
            if (dv, pl, n) in seen:
                continue
            seen.add((dv, pl, n))
            pd.append({'promotion': pr, 'date': date, 'event_name_ja': e['name'], 'division': dv, 'place': pl, 'name_ja': n if re.search(r'[ぁ-んァ-ヶ一-龥]', n) else '',
                       'name_en': en if re.search(r'[ぁ-んァ-ヶ一-龥]', n) else n, 'team': gym(t, org), 'source_url': url, 'venue': e['venue'], 'entrants': ''})
        print(pr, date, e['name'], e['venue'], len(e['rows']))
    if new:
        write(os.path.join(d, 'events.tsv'), ECOLS, sorted(ev, key=lambda x: x['date']))
        write(os.path.join(d, 'podium.tsv'), COLS, sorted(pd, key=lambda x: x['date']))
    return len(new)


def get(u):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception as e:
            print('ERR', u, e)
            time.sleep(5 * (i + 1))
    return ''


def klist(h):
    """公式記録の一覧のページ → [(題名, URL)]"""
    out = []
    for m in re.finditer(r'(?s)<a\b[^>]*?href=["\']?(https://www\.kyokushinkaikan\.org/blog/[^"\' >]+/\d+/)[^>]*>(.*?)</a>', h):
        x = [y for y in lines(m[2]) if re.search(r'大会', y)]
        if x:
            out.append((x[0], m[1]))
    return list(dict.fromkeys(out))


def ktitle_ok(t):
    return bool(re.search(r'全日本|全世界|世界', t) and re.search(r'大会', t) and not KSKIP.search(t))


def main():
    if len(sys.argv) > 3 and sys.argv[1] == 'local':
        found = []
        for f in sys.argv[3:]:
            ls = open(f, encoding='utf-8').read().split('\n')
            url = ls[0]
            if sys.argv[2] == 'k':
                r = kpage(ls, re.sub(r' - 極真会館$', '', ls[1]), url)
                if not r or not r[3]:
                    print('!!! 読めない', url, ls[1])
                    continue
                found.append(r + (url,))
            else:
                kind = SPAGES[re.search(r'/records/(\d+)/', url)[1]]
                found += [(r[0], r[1], r[2], r[3], url) for r in spage(ls, kind) if r[4] >= SFIRST[kind]]
        add(sys.argv[2], found)
        return
    bad = 0
    h = get(KLIST)
    lst = klist(h)
    lst += [x for x in klist(get(KTOUR)) if '入賞者' in x[0] and x not in lst]
    if not lst:
        print('!!! 極真会館の公式記録の一覧が読めない')
        bad = 1
    done = {r['source_url'] for r in read(os.path.join(ROOT, 'data', 'kyokushin', 'podium.tsv'), COLS)}
    found = []
    for t, u in lst:
        if u in done or not ktitle_ok(t):
            continue
        ls = [u] + lines(get(u))
        time.sleep(2)
        r = kpage(ls, t, u)
        if r and r[0] >= '2026-11' and r[3]:   # 2026年11月までの大会は2026-12-17に一度に入れた
            found.append(r + (u,))
    n = add('k', found)
    found, seen = [], 0
    for k, kind in SPAGES.items():
        u = SREC % k
        r = spage([u] + lines(get(u)), kind)
        seen += len(r)
        found += [(x[0], x[1], x[2], x[3], u) for x in r if x[0] >= '2026-12']
        time.sleep(2)
    if not seen:
        print('!!! 新極真会の公式記録のページが読めない')
        bad = 1
    n += add('s', found)
    print('新しい大会', n)
    sys.exit(bad)


if __name__ == '__main__':
    main()
