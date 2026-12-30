"""日本のジム所属なのに、名前がローマ字のまま（data/en_links.tsv で日本語名につながっていない）柔術の入賞者を、入賞の多い順に一覧にする。

（作業10 2026-12-24。ローマ字の名前のつなぎ係が毎回の始めに使う）

日本のジムかどうか：
  ・data/ibjjf_gs/japan_teams.tsv の所属（ibjjf_gs.team_tier が A か B）
  ・所属名に日本語の文字がある
  ・data/gym_aliases.tsv で日本語の名前にそろえている英字の所属
  ・data/en_links.tsv で、ほかの選手がその所属のまま日本語名につながっている
入賞は en_links.py と同じく podium.tsv・data/auto の入賞・matchlog・IBJJF の日本の大会の公式の全入賞者（同じ入賞が二重に数えられることがある）。
名前が日本人らしいか（jp_name 列）：姓・名ともヘボン式などのローマ字の音で書けるか（海外の選手を下に回すため。確かめではない）。

使い方: python3 fetchers/romaji_left.py   （先に python3 fetchers/en_links.py で en_links.tsv を作り直しておく）
  → data/team/work/romaji_left.tsv（count, name_en, team, promotions, belts, first, last, jp_name）と、標準出力に数
"""
import collections, csv, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'fetchers'))
import ibjjfjp
from ibjjf_gs import load_teams, team_tier

DATA = os.path.join(HERE, 'data')
JP = re.compile(r'[ぁ-んァ-ヶ一-龥々]')
SYL = re.compile(r'^(?:(?:ky|gy|sh|sy|ch|ty|cy|ny|hy|by|py|my|ry|j|jy|zy|ts|[kgsztdnhbpmyrwf])?[aiueo]|n|m(?=[bpm])|[kstpgdbc](?=[kstpgdbc]))+$')
BELT = re.compile(r'\b(white|grey|gray|yellow|orange|green|blue|purple|brown|black)\b', re.I)


def tsv(p):
    p = os.path.join(DATA, p)
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t')) if os.path.exists(p) else []


def name_key(s):
    import unicodedata
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return ' '.join(sorted(re.findall(r'[a-z]+', s)))


def jpname(n):
    t = re.findall(r'[a-z]+', n.lower())
    return len(t) == 2 and all(SYL.match(x.replace('ou', 'o').replace('oo', 'o')) for x in t)


def main():
    linked = {(r['promotion'], re.sub(r'\s+', ' ', r['name_en']).strip(), r['team']) for r in tsv('en_links.tsv')}
    linked_teams = {r['team'].strip().lower() for r in tsv('en_links.tsv') if r['team']}
    # build.py の enja() と同じく、団体・姓と名の順番・所属の空白や記号の違いを見ずに引く（「Now Or  Never」と「Now Or Never」など。作業10 2026-12-30）
    _lk = lambda n, t: (' '.join(sorted(re.findall(r'[a-z]+', unicodedata.normalize('NFKD', n or '').encode('ascii', 'ignore').decode().lower()))), re.sub(r'[\W_]', '', (t or '').lower()))
    linked2 = {_lk(r['name_en'], r['team']) for r in tsv('en_links.tsv') if r.get('name_ja')}
    alias_en = {r['name'].strip().lower() for r in tsv('gym_aliases.tsv') if r.get('to') and JP.search(r['to']) and not JP.search(r['name'])}
    teams = load_teams()
    tier_cache = {}

    def japan(t):
        tl = t.strip().lower()
        if tl not in tier_cache:
            tier_cache[tl] = bool(t and (team_tier(t, teams) or JP.search(t) or tl in alias_en or tl in linked_teams))
        return tier_cache[tl]

    rows = []
    for r in tsv('podium.tsv') + tsv('auto/jbjjf/podium.tsv') + tsv('auto/bullterrier/podium.tsv') + tsv('auto/ibjjf_gs/podium.tsv') + tsv('auto/paraestra_news/podium.tsv') + tsv('auto/btbrasil_local/podium.tsv') + tsv('auto/levelg/podium.tsv') + tsv('auto/adcc_japan/podium.tsv'):
        ja, en = (r.get('name_ja') or '').strip(), ibjjfjp.clean(r.get('name_en'))
        if ja and not JP.search(ja):
            ja, en = '', ja
        if ja or not en:
            continue
        rows.append((r.get('promotion') or 'jbjjf', re.sub(r'\s+', ' ', en).strip(), (r.get('team') or '').strip(), r.get('date') or '', r.get('division') or ''))
    # matchlog（BJJ MATCH LOG から取り込んだ入賞）と IBJJF の日本の大会の公式の全入賞者も（en_links.py と同じ。作業10 2026-12-24）
    def fedp(f):
        f = (f or '').upper()
        return next((k.lower() for k in ('ASJJF', 'SJJJF', 'IBJJF', 'JBJJF') if k in f), 'jbjjf')
    T = {r['tid']: r for r in tsv('matchlog/tournaments.tsv')}
    for r in tsv('matchlog/podium.tsv'):
        n = ibjjfjp.clean(re.sub(r'^#+\s*', '', r.get('name') or ''))
        if n and not JP.search(n):
            t = T.get(r['tid'], {})
            rows.append((fedp(t.get('federation')), re.sub(r'\s+', ' ', n).strip(), (r.get('team') or '').strip(), t.get('date') or '', r.get('division') or ''))
    for r in tsv('auto/ibjjf_japan/podium.tsv'):
        n = ibjjfjp.clean(r.get('name_en'))
        if n:
            rows.append(('ibjjf', re.sub(r'\s+', ' ', n).strip(), (r.get('team') or '').strip(), r.get('year') or '', r.get('division') or ''))
    agg = collections.defaultdict(lambda: {'n': 0, 'p': collections.Counter(), 'b': set(), 'd': []})
    total = collections.Counter()
    for p, en, t, d, div in rows:
        if (p, en, t) in linked or _lk(en, t) in linked2:
            continue
        total['ローマ字のまま'] += 1
        if not japan(t):
            continue
        a = agg[name_key(en), t]
        a['n'] += 1; a['p'][p] += 1; a['en'] = en
        a['b'] |= {x.lower() for x in BELT.findall(div)}
        if d:
            a['d'].append(d)
    out = sorted(agg.items(), key=lambda kv: (-jpname(kv[1]['en']), -kv[1]['n'], kv[0]))
    os.makedirs(os.path.join(DATA, 'team', 'work'), exist_ok=True)
    with open(os.path.join(DATA, 'team', 'work', 'romaji_left.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['count', 'name_en', 'team', 'promotions', 'belts', 'first', 'last', 'jp_name'])
        for (nk, t), a in out:
            w.writerow([a['n'], a['en'], t, ' '.join(f'{k}:{v}' for k, v in a['p'].most_common()), ' '.join(sorted(a['b'])),
                        min(a['d'] or ['']), max(a['d'] or ['']), 'y' if jpname(a['en']) else ''])
    jpn = [a for _, a in out if jpname(a['en'])]
    print('ローマ字のままの入賞（全部・海外の選手も）', total['ローマ字のまま'])
    print('日本のジムのローマ字の人', len(out), '人', sum(a['n'] for _, a in out), '件')
    print('  そのうち日本人らしい名前', len(jpn), '人', sum(a['n'] for a in jpn), '件')


if __name__ == '__main__':
    main()
