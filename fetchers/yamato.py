"""九州の「大和〜YAMATO〜」（萬田道場）の公式サイト（manda-dojo.com）から、試合結果を自動で取り込む（作業A 125回目）。

読む所：「過去の大会記録」（manda-dojo.com/yamato-past-record/）に並ぶ大会の名前・日付と、「試合結果」のリンク先の記事。
書く所：data/mh_yamato/（「大和〜YAMATO〜N」。団体 yamato_fukuoka）。大会の番号は日付。
記事の形：「▼第3試合」「【大和KICK55kg級・3分3R】」「◯ 岡崎晃志(NEXT STEP GYM／大和KICK55kg級1位)」「2-1」「✕ 万谷稟月(優志塾平安道場)」。
  大和20（2020年）だけは「浩志(Weed GYM) ：3ラウンド判定勝ち」「VS」「MEGUMI(BEGINNING)」の形。大和19 は1試合ずつ別の記事なので手で入れた（2020-08-23）。
  勝ち負けは印（◯ 判定勝ち・◎ KO勝ち・✕ 負け・△ 引き分け）だけで決める。エキシビション・中止は入れない。

使い方: python3 fetchers/yamato.py [--all]   （ふだんは新しい3大会）
"""
import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tempest as T

TOP = 'https://manda-dojo.com/yamato-past-record/'
EXTRA = [('大和〜YAMATO〜35', '2026-11-22', 'https://manda-dojo.com/post-18912/'), ('大和〜YAMATO〜20', '2020-11-01', 'https://manda-dojo.com/post-2519/ https://manda-dojo.com/post-2448/')]   # 「過去の大会記録」にまだ載っていない大会（日付は https://manda-dojo.com/post-18955/）
VENUE = {'2020-11-01': '福岡・萬田道場田川本部',
         '2021-04-18': '福岡・萬田道場田川本部',
         '2021-11-07': '広島・マリーナホップ',
         '2023-11-26': '福岡・赤村健康増進センター',
         '2024-04-21': '福岡・岡垣サンリーアイ ウェーブアリーナ',
         '2024-07-15': '長崎・ボートレース大村 イベントホール',
         '2024-11-24': '福岡・岡垣サンリーアイ ウェーブアリーナ',
         '2025-04-20': '福岡・岡垣サンリーアイ ウェーブアリーナ',
         '2025-07-13': '長崎・ボートレース大村 イベントホール',
         '2025-11-16': '福岡・岡垣サンリーアイ ウェーブアリーナ',
         '2026-04-26': '福岡・岡垣サンリーアイ ウェーブアリーナ',
         '2026-07-19': '長崎・ボートレース大村 イベントホール',
         '2026-11-22': '福岡・遠賀体育センター'}   # 記事と「大会概要」（category/yamato-overview/yamato○-overview/）に書かれているものだけ（作業1 2026-12-22）


def text(page):
    b = re.sub(r'<script.*?</script>|<style.*?</style>|<!--.*?-->', '', page, flags=re.S)
    b = re.sub(r'<(br|/p|/div|/li|/h\d|/td|/tr)[^>]*>', '\n', b)
    return [x for x in (T.norm(y) for y in html.unescape(re.sub(r'<[^>]+>', '', b)).split('\n')) if x]


def index(page):
    """「過去の大会記録」→ [(大会名, 日付, 結果の記事)]"""
    out, nm, date = [], '', ''
    page = re.sub(r'<script.*?</script>|<style.*?</style>|<!--.*?-->', '', page, flags=re.S)
    i = max(page.find('entry-content'), 0)
    for m in re.finditer(r'<a\s[^>]*href="([^"]+)"[^>]*>([^<]*)</a>|([^<>]+)', page[i:]):
        t = T.norm(html.unescape(m[2] if m[1] else m[3]))
        if m[1]:
            if '試合結果' in t and nm and date:
                out.append((nm, date, m[1]))
                nm = date = ''
            continue
        if re.match(r'^(?:大和[〜~～]YAMATO[〜~～]\s*\d+|第\d+回大和アマチュア大会|大和 ?presents ?D\.F\.C)', t) and not date:
            nm = t
        d = re.search(r'(20\d\d)年(\d+)月(\d+)日', t)
        if d:
            date = '%s-%02d-%02d' % (d[1], int(d[2]), int(d[3]))
    return out


def parse(L, ama=False):
    rows, cur, blocks = [], None, []
    for x in L:
        m = re.match(r'^[▼▽]\s*(.*)$', x)
        if m:
            h = m[1]
            n = re.match(r'^第\s*(\d+)\s*試合\s*(.*)$', h)
            cur = {'no': n[1] if n else '', 'h': n[2] if n else h, 'L': []}
            blocks.append(cur)
        elif cur is not None:
            if re.match(r'^[~〜～].*[~〜～]$|^(?:所在地|メニュー|関連記事|いいね)', x):
                if not x.startswith(('~', '〜', '～')):
                    break
                cur = cur if not cur['L'] else None
                continue
            cur['L'].append(x)
    for b in blocks:
        f, ttl, rest = [], '', []
        for x in b['L']:
            t = re.match(r'^【(.+)】?$', x)
            m = re.match(r'^([○◎×✕△])\s*([^()]{1,40}?)\s*\((.*?)\)?$', x.replace('✕', '×').replace('✖', '×'))
            if t and not f and not ttl:
                ttl = t[1].rstrip('】')
            elif m and len(f) < 2:
                f.append((m[1], T.name(m[2]), T.gym(m[3])))
            elif not x.startswith('※'):
                rest.append(x)
            elif '中止' in x:
                rest.append(x)
        if not f and 'VS' in b['L']:   # 大和20 の形
            i = b['L'].index('VS')
            for x in (b['L'][i - 1], b['L'][i + 1] if i + 1 < len(b['L']) else ''):
                m = re.match(r'^(?:○\s*)?([^():]{1,40}?)\s*\((.*?)\)\s*(?::?\s*(\S.*))?$', x)
                if m and not m[1].startswith('第'):
                    f.append(('○' if re.search('勝', m[3] or '') else '×', T.name(m[1]), T.gym(m[2])))
                    rest = [v for v in rest if v != x] + ([m[3].replace('ラウンド', 'R')] if m[3] else [])
            if re.search('Draw|引き分け', ' '.join(b['L'])) and len(f) == 2:
                f = [('△',) + f[0][1:], ('△',) + f[1][1:]]
            ttl = re.sub(r'】.*$', '', ttl)
        al = b['h'] + ttl + ' '.join(rest)
        if not b['no'] or re.search('エキシ|中止|不戦', al) or not f:
            continue
        if len(f) != 2:
            print('  読めない', b['no'], ttl, b['L'][:6])
            continue
        k = (f[0][0] + f[1][0]).replace('◎', '○')
        w = {'○×': '1', '×○': '2', '△△': 'draw'}.get(k)
        if not w:
            if k != '××':   # 大和20 のジュニアは勝者の印の無い試合が多い
                print('  印が合わない', b['no'], f)
            continue
        t = ' '.join(rest[:3])
        s = re.search(r'(?<![\d-])([0-3])\s*-\s*([0-3])(?![\d-])', t)
        ko = re.search(r'T?KO', t)
        r = re.search(r'(\d)\s*R', t)
        tm = re.search(r"(?:(\d)\s*(?:分|['’′]))?\s*(\d{1,2})\s*(?:秒|''|[\"”″])", t)
        me = rd = ti = ''
        if ko and w != 'draw':
            me, rd = ko[0], r[1] if r else ''
            ti = f'{tm[1] or 0}:{int(tm[2]):02d}' if tm else ''
        elif w == 'draw':
            me = f'判定{max(s[1], s[2])}-{min(s[1], s[2])}' if s and max(s[1], s[2]) < '2' else '引き分け'
        elif s and max(s[1], s[2]) >= '2':
            me = ('延長判定' if '延長' in t else '判定') + f'{max(s[1], s[2])}-{min(s[1], s[2])}'
        elif '判定' in t:
            me = '判定'
        rows.append({'match_no': str(len(rows) + 1), 'label': '第' + b['no'] + '試合', 'title': ttl, 'fighter1': f[0][1], 'gym1': f[0][2], 'fighter2': f[1][1], 'gym2': f[1][2], 'winner': w, 'method': me, 'round': rd, 'time': ti, 'video': '',
                     'rule': 'アマチュア（立ち技）' if ama or 'アマチュア' in ttl or 'ジュニア' in ttl or '90秒' in ttl else 'キック'})
    return rows


def main(get=lambda u: T.get(u).decode('utf-8', 'replace')):
    ix = index(get(TOP))
    if not ix:
        sys.exit('大会の一覧が読めない')
    ix = [e for e in ix if 'アマチュア' not in e[0] and 'D.F.C' not in e[0] and '/category/' not in e[2]]   # アマチュア大会と D.F.C は優勝者・自分の道場の選手だけ、20・19 は対戦カードの一覧へのリンク
    ix = sorted([e for e in EXTRA if e[1] not in {x[1] for x in ix}] + ix, key=lambda e: e[1], reverse=True)
    got = {'mh_yamato': []}
    for nm, d, u in ix if '--all' in sys.argv else ix[:3]:
        a = 'アマチュア' in nm
        rows = parse([x for v in u.split() for x in text(get(v))], a)
        if not rows:
            print('試合が読めない', nm, d, u)
            continue
        got['mh_yamato'].append(({'sb_id': d.replace('-', ''), 'date': d, 'name': re.sub('[~～]', '〜', nm), 'venue': VENUE.get(d, ''), 'url': u.split()[0]}, rows))
        time.sleep(1)
    for k, v in got.items():
        if v:
            T.OUT = os.path.join(T.ROOT, 'data', k)
            T.save(v)


if __name__ == '__main__':
    main()
