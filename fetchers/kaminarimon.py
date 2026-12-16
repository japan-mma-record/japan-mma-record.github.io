"""RISE のアマチュア大会「KAMINARIMON」（2009〜2019年。2020年からは RISE Nova）の公式サイトの試合結果を読む（作業A 126回目。一度だけ）。

読む所：https://kaminarimon.jimdofree.com/試合結果/<年>年-試合結果/<月>月<日>日-<場所>大会/（サイトマップ sitemap.xml に全部の大会のページがある。2009年2月〜2023年12月）
  2020年からの大会は RISE 公式の RISE Nova のページ（fetchers/rise_nova.py）と同じものなので、ここでは読まない。
書く所：data/mh_kaminarimon/events.tsv・bouts.tsv（団体 kaminarimon）。読み方は rise_nova.py の parse() を使い、その前に昔の書き方をそろえる：
  ・2009年の1行の形「○ 岡部真大（KFGジム） 【判定3-0】 上山智之（STRUGGLE） ×」
  ・「≪試合結果≫2009.4.26(sun) ゴールドジムサウス東京アネックス」の日付、【 】の無い結果「P 4-2」、番号の無い「▼Cクラス -55kg」、名前の後ろの「※宮下が初防衛に成功」
RISE ZERO（プロ）の試合は RISE の公式の結果から入っているので、ここでは入れない。

使い方: python3 fetchers/kaminarimon.py ページのフォルダ（out/番号.html） 住所の一覧のファイル
"""
import os
import re
import sys
import unicodedata
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rise_nova as N
import seiiki as S

OUT = os.path.join(S.ROOT, 'data', 'mh_kaminarimon')
F = r'([^()【】]+?\([^()]*(?:\([^()]*\)[^()]*)?\))'
ONE = re.compile(r'^([○×△●])\s*' + F + r'\s*※?\s*【([^】]*)】\s*※?\s*' + F + r'\s*※?\s*([○×△●])$')
RES = re.compile(r'^(?:延長)?\s*(?:P|判定|引き分け|\d\s*R?\s*T?KO|T?KO|反則)[\s\d:\-−–(),、分秒R]*$')
PRO = re.compile('RISING ROOKIES|メインイベント.*RISE|RISE ZERO|RISE公式戦|3分3(?:R|ラウンド)')   # 同じ日の RISE ZERO・BOUT のプロの試合


def prep(ls):
    out, no, head = [], 0, False
    for x in ls:
        y = unicodedata.normalize('NFKC', x.replace('◯', '○').replace('〇', '○').replace('✕', '×').replace('㎏', 'kg')).strip()
        m = re.match(r'^(?:≪試合結果≫)?\s*(\d{4})[.年](\d+)[.月](\d+)日?\s*(?:\(\w+\))?\s*(.*)$', y)
        if m and not head and '|' not in y:
            head = True
            out.append('%s年%s月%s日 %s' % (m[1], m[2], m[3], m[4]))
            continue
        if re.match('^RISE Nova TOP', y):
            break
        if y.startswith('▼'):
            m = re.match(r'^▼\s*(.*?)第\s*(\d+)(\.\d)?\s*試合\s*/?\s*(.*)$', y)
            no = int(m[2]) if m else no + 1
            t = (m[1] + ' ' + m[4]).strip() if m else y[1:]
            out.append('▼第%d%s試合 %s' % (no, m[3] or '' if m else '', re.sub(r'(?<=[^\s])-(?=\d+(?:\.\d)?kg)', ' -', t.replace('−', '-').replace('–', '-'))))
            continue
        if re.match('^[≪◆☆《]|^-{5,}|^【(?:各 ?賞|.*賞)】', y):
            out.append('【1部】')   # ここから次の試合までは結果ではない（rise_nova.parse は、ここで試合を閉じて次の ▼ まで読み飛ばす）
            continue
        m = ONE.match(y)
        if m:
            out += [m[1] + m[2], '【' + m[3] + '】', m[5] + m[4]]
            continue
        y = re.sub(r'\[([^\]]*\d-\d[^\]]*)\]', r'【\1】', y)
        if RES.match(y) and re.search(r'\d|KO|反則', y):
            y = '【' + y + '】'
        if y.startswith('【'):
            y = re.sub(r'\((?:\d+-\d+[,、 ]*)+\)|※.*(?=】)', '', y)
        elif re.match('^[○×△●]', y):
            y = re.sub(r'\s*※.*$', '', y)
            y = re.sub(r'/(?:王者|挑戦者)\)', ')', y)
        out.append(re.sub(r'\((?:富山県|石川県|[ぁ-ん]+)/', '(', re.sub(r'\[[ぁ-ん]+\]', '', y)))   # 「M-34[まさし]」「(富山県/BRAVES柔術)」
    # 試合の番号が大きい方から並んでいるページ（KIC の2大会）は、番号の順に並べ直す
    at = [i for i, x in enumerate(out) if re.match(r'^▼第[\d.]+試合', x)]
    ns = [int(re.match(r'^▼第(\d+)', out[i])[1]) for i in at]
    if len(ns) > 2 and sum(a > b for a, b in zip(ns, ns[1:])) >= len(ns) / 2:
        seg = [out[i:j] for i, j in zip(at, at[1:] + [len(out)])][::-1]
        out = out[:at[0]] + [x for n, g in enumerate(seg, 1) for x in [re.sub(r'^▼第\d+', '▼第%d' % n, g[0])] + g[1:]]
    return out


def parse(ls, url):
    e, rows = N.parse(prep(ls), url)
    if not e:
        return None, []
    e['sb_id'] = e['date'].replace('-', '')
    pl = e['name'].replace('RISE Nova ', '')
    ven = next((v for k, v in (('さいたま', '埼玉・さいたまスーパーアリーナ コミュニティアリーナ'), ('新宿FACE', '東京・新宿FACE'), ('ディファ有明', '東京・ディファ有明'), ('大森ゴールドジム', '東京・ゴールドジムサウス東京アネックス'), ('ゴールドジムサウス', '東京・ゴールドジムサウス東京アネックス'),
                               ('全日本大会', '東京・ゴールドジムサウス東京アネックス'), ('コンカリーニョ', '北海道・札幌市西区 コンカリーニョ'), ('北区体育館', '北海道・札幌市北区体育館'), ('PHOENIX', '宮崎・PHOENIX GYM'), ('いしかわ', '石川・いしかわ総合スポーツセンター')) if k in pl), '')
    area = {'東京': '東京大会', '埼玉': 'さいたまスーパーアリーナ大会', '北海': '北海道大会', '宮崎': '宮崎大会', '石川': '石川大会'}.get(ven[:2], '')
    nm = '全日本' if '全日本' in pl else 'Cクラストーナメント' if 'クラストーナメント' in pl else ''
    e['name'] = 'KAMINARIMON ' + ('全日本大会' if nm == '全日本' else nm + '＆' + area if nm else area)
    e['venue'] = ven
    if '新宿FACE' in ven or 'ディファ' in ven:
        e['name'] = 'KAMINARIMON ' + ven.split('・')[1] + '大会'
    for r in rows:
        for k in ('gym1', 'gym2'):
            r[k] = re.sub(r'\).*$', '', re.sub(r'/(?=[^/]*(?:級|位|王者|優勝|RISE|20\d\d年)).*$', '', r[k])).strip()
    return e, [r for r in rows if not PRO.search(r['title'])]


# 公式のページの印（○×）と点の大小が合わない試合。どちらが正しいか分からないので、勝者を空にする
NG = {('20100606', '3'), ('20090628', '21'), ('20090614', '3'), ('20090222', '17'), ('20170604', '15'), ('20160228', '2'), ('20150809', '9'), ('20121028', '7')}


def main():
    ev, bt = [], []
    for i, u in enumerate((x.strip() for x in open(sys.argv[2], encoding='utf-8')), 1):
        p = urllib.parse.unquote(u)
        if '月' not in p or not re.search('/(?:20(?:09|1\\d)年|kic)-', p):
            continue
        pg = open(os.path.join(sys.argv[1], 'out', f'{i}.html'), encoding='utf-8', errors='replace').read()
        ls = S.lines(pg) if hasattr(S, 'lines') else None
        e, rows = parse(ls, u)
        d = re.search(r'/(?:(\d+)年-試合結果/)?(?:(\d\d)年)?(\d+)月(\d+)日', p)
        if d:   # 住所の日付と違うページ（2017年8月6日のページの見出しが「6月4日」、2015年4月5日のページが「2月15日」）は、住所の日付にする
            q = '%s-%02d-%02d' % (d[1] or '20' + d[2], int(d[3]), int(d[4]))
            if q != e['date']:
                print('見出しの日付', e['date'], '→', q, p[-40:])
                e['date'], e['sb_id'] = q, q.replace('-', '')
        if any(x['sb_id'] == e['sb_id'] for x in ev):
            e['sb_id'] += 'b'
        n = sum(x.startswith('▼') for x in ls)
        print(e['sb_id'], e['name'], e['venue'], len(rows), '/', n)
        ev.append(e)
        bt += [dict(r, sb_id=e['sb_id'], winner='', method='ポイント判定') if (e['sb_id'], r['match_no']) in NG else dict(r, sb_id=e['sb_id']) for r in rows]
    os.makedirs(OUT, exist_ok=True)
    for fn, h, rs in (('events.tsv', 'sb_id date name venue url'.split(), ev), ('bouts.tsv', 'sb_id match_no label title fighter1 gym1 fighter2 gym2 winner method round time video rule'.split(), bt)):
        with open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='') as f:
            f.write('\t'.join(h) + '\n' + ''.join('\t'.join(str(r.get(k, '') or '') for k in h) + '\n' for r in rs))
    print(len(ev), '大会', len(bt), '試合')


if __name__ == '__main__':
    main()
