"""Amateur QUINTET（アマチュアの5人制グラップリング団体戦）の公式結果を自動で取り込む（作業F 10回目 2026-12-16）。

JBJJF のサイトの【公式結果】Amateur QUINTET … の記事から「公式記録」の Google スプレッドシート（公開された表）を読む。
  1枚目「エントリーリスト」：部門の見出しのあとに No., Team name, Member.1〜5 の表
  2枚目「トーナメント表・公式結果」：勝ち上がったチームの名前が右の列へ進み、最後に「Champion」の下に優勝チーム
書く場所：data/auto/amaqui/teams.tsv（data/teams.tsv と同じ形。全チームとメンバーと成績）・podium.tsv（優勝・準優勝のメンバー）・seen.tsv（読んだ記事）。
前から data/teams.tsv に入っている記事（出典の住所が同じもの）は読まない。優勝が1チームに決まらない部門は入れない。
使い方: python3 fetchers/amaqui.py [--dry] [記事の住所…]
"""
import csv
import html as H
import io
import json
import os
import re
import sys
import unicodedata
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'auto', 'amaqui')
API = 'https://www.jbjjf.com/wp-json/wp/v2/posts?search=QUINTET&per_page=100&_fields=id,date,link,title,content'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
TEAMS = ['date', 'event_name_ja', 'team', 'members', 'result', 'source_url']
POD = ['promotion', 'date', 'event_name_ja', 'division', 'place', 'name_ja', 'name_en', 'team', 'source_url', 'venue', 'entrants']


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=90).read().decode('utf-8', 'replace')


def clean(s):
    s = re.sub(r'\s+', ' ', (s or '').split('\n')[0]).strip()
    return re.sub(r'(?<=[ぁ-んァ-ヶ一-龥々])\s+(?=[ぁ-んァ-ヶ一-龥々])', '', s)


def division(head, total):
    """「Master（マスター） Male Light Weight Expert（…）」→「マスター ライト級 エキスパート 合計370kg以下」"""
    h = head.lower()
    fem = bool(re.search(r'\bfemale\b|女子', h))
    age = 'マスター' if 'master' in h else ''
    wt = 'ライト級' if 'light' in h else 'レギュラー級' if 'regular' in h else 'ミドル級' if 'middle' in h else 'ヘビー級' if 'heavy' in h else ''
    lv = next((j for e, j in (('expert', 'エキスパート'), ('beginner', 'ビギナー'), ('advance', 'アドバンス'), ('ultimate', 'アルティメット')) if e in h), '')
    gi = '道着' if 'do-gi' in h else ''
    sex = '女子' if fem else ('' if age else '男子')
    return ' '.join(x for x in (gi, age, sex + wt if not age else (sex + wt if fem else wt), lv, f'合計{total}kg以下' if total else '') if x)


def entries(rows):
    """エントリーリスト → [(見出し, 合計kg, {チーム: [メンバー]})]"""
    out, ctx, cur = [], [], None
    for r in rows:
        c0 = (r[0] if r else '').strip()
        if re.match(r'No\.?$', c0):
            head = ' '.join(ctx[-3:])
            m = re.search(r'Total\s*(\d+)\s*kg', head, re.I)
            cur = {}
            out.append((head, m[1] if m else '', cur))
            ctx = []
        elif cur is not None and re.match(r'\d+$', c0) and len(r) > 2:
            cur[clean(r[1])] = [clean(x) for x in r[2:7] if clean(x)]
        elif c0:
            ctx.append(unicodedata.normalize('NFKC', c0))
    return out


def brackets(rows, names):
    """トーナメント表 → 部門ごとに {チーム: いちばん右まで進んだ列の順}。部門の境目は「Total … kg」と「N team」のある行"""
    out, cur = [], None
    for r in rows:
        line = ' '.join(r)
        if re.search(r'Total\s*\d+\s*kg', line, re.I) and re.search(r'\d+\s*team', line, re.I):
            cur = {}
            out.append(cur)
            continue
        if cur is None:
            continue
        for j, x in enumerate(r):
            t = clean(x)
            if t in names:
                cur[t] = max(cur.get(t, -1), j)
    return out


def results(entry_rows, bracket_rows):
    """→ [(区分, チーム, メンバー, 成績)]。表の部門の数が合わない・優勝が1つに決まらない部門は入れない"""
    en = entries(entry_rows)
    names = {t for _, _, d in en for t in d}
    br = brackets(bracket_rows, names)
    if len(en) != len(br):
        return []
    out = []
    for (head, total, teams), pos in zip(en, br):
        div = division(head, total)
        cols = sorted(set(pos.values()), reverse=True)
        if not cols or set(pos) - set(teams):
            continue
        by = {c: [t for t in pos if pos[t] == c] for c in cols}
        if len(by[cols[0]]) != 1 or len(cols) < 2 or len(by[cols[1]]) != 1:
            continue
        lab = ['優勝', '準優勝', '準決勝敗退', '準々決勝敗退']
        for k, c in enumerate(cols):
            for t in by[c]:
                res = lab[k] if k < 2 else ('1回戦敗退' if k == len(cols) - 1 and k > 2 else lab[k] if k < 4 else f'{len(cols) - k}回戦敗退')
                out.append((div, t, teams[t], res))
    return out


def article(p):
    """記事 → (日付, 大会名, 会場, 表の住所)"""
    t = H.unescape(p['title']['rendered'])
    body = p['content']['rendered']
    tx = H.unescape(re.sub(r'<[^>]+>', '\n', body))
    m = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日(?:（[^）]*）)?\s*([^\n]*)', tx)
    u = re.search(r'https://docs\.google\.com/spreadsheets/d/e/[\w-]+/pubhtml', body)
    name = re.sub(r'^【公式結果】\s*', '', t).strip()
    return ('%s-%02d-%02d' % (m[1], int(m[2]), int(m[3])) if m else '', name, m[4].strip() if m else '', u[0] if u else '')


def read(path):
    return list(csv.DictReader(open(path, encoding='utf-8'), delimiter='\t')) if os.path.exists(path) else []


def write(path, cols, rows):
    os.makedirs(OUT, exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n', quoting=csv.QUOTE_NONE, quotechar=None)
        w.writerow(cols)
        for r in rows:
            w.writerow([r.get(c, '') for c in cols])


def main():
    dry = '--dry' in sys.argv
    want = [a for a in sys.argv[1:] if a.startswith('http')]
    old = {r['source_url'] for r in read(os.path.join(ROOT, 'data', 'teams.tsv'))}
    seen = read(os.path.join(OUT, 'seen.tsv'))
    skip = old | {r['url'] for r in seen if r['teams'] != '0'}
    # 2019年までの記事は手で入れてある（data/teams.tsv と data/podium.tsv）
    posts = [p for p in json.loads(get(API)) if '公式結果' in p['title']['rendered'] and 'Amateur QUINTET' in p['title']['rendered'] and p['date'] >= '2026']
    teams, pod = read(os.path.join(OUT, 'teams.tsv')), read(os.path.join(OUT, 'podium.tsv'))
    n = 0
    for p in posts:
        if (want and p['link'] not in want) or (not want and p['link'] in skip):
            continue
        date, name, venue, sheet = article(p)
        if not date or not sheet:
            print('表が無い', p['link'])
            continue
        tabs = re.findall(r'items\.push\(\{name: "([^"]*)".*?gid: "(\d+)"', get(sheet))
        e = next((g for t, g in tabs if 'エントリー' in t), None)
        b = next((g for t, g in tabs if 'トーナメント' in t or '結果' in t), None)
        rows = {}
        for g in (e, b):
            if g is not None:
                rows[g] = list(csv.reader(io.StringIO(get(sheet.replace('/pubhtml', f'/pub?gid={g}&single=true&output=csv')))))
        res = results(rows[e], rows[b]) if e is not None and b is not None else []
        print(date, name, venue, 'チーム', len(res))
        for div, t, mem, r in res:
            if dry:
                print('  ', div, t, mem, r)
            teams = [x for x in teams if not (x['source_url'] == p['link'] and x['team'].startswith(t) and x['result'] == f'{div} {r}')]
            teams.append(dict(zip(TEAMS, [date, name, t + (f'（{"、".join(mem)}）' if mem else ''), '', f'{div} {r}', p['link']])))
            if r in ('優勝', '準優勝'):
                for m in mem:
                    ja = re.search('[ぁ-んァ-ヶ一-龥]', m)
                    row = dict(zip(POD, ['quintet', date, name, '団体戦 ' + div, '1' if r == '優勝' else '2', m if ja else '', '' if ja else m, '', p['link'], venue, '']))
                    if row not in pod:
                        pod.append(row)
        seen = [s for s in seen if s['url'] != p['link']] + [{'url': p['link'], 'date': date, 'name': name, 'teams': str(len(res))}]
        n += 1
    if dry or not n:
        print('新しい記事', n)
        return
    write(os.path.join(OUT, 'teams.tsv'), TEAMS, teams)
    write(os.path.join(OUT, 'podium.tsv'), POD, pod)
    write(os.path.join(OUT, 'seen.tsv'), ['url', 'date', 'name', 'teams'], seen)


if __name__ == '__main__':
    main()
