"""海外の記録サイト（英語の MMA 戦績データベース）から、日本の団体の全大会・全試合と、出た選手全員の戦績・生年月日を集める。
（サイトにこの記録サイトの名前は出さない。出典表示は「海外の記録サイト」）

GitHub Actions で動かし、1回あたり約5時間で区切って続きは次の回に回す（取ったものは data/sherdog/ に保存してあるので繰り返さない）。
  events.tsv   … url, date, name, org, location
  fights.tsv   … event_url, match_no, f1_url, f1_name, f2_url, f2_name, winner(1/2/draw/nc/''), method, round, time
  fighters.tsv … url, name, nickname, birth, nationality, record（その選手の全試合：date|result|opp_url|opp_name|event_url|method|round|time を ¦ でつなぐ）
  orgs.tsv     … url, name, done
集め方：日本で開かれた大会の団体を「日本の団体」とし、その団体の大会一覧ページから全大会を取る。
大会に出た選手のページを全部取り、その選手が出た日本の団体の大会も取る（つながりで広げる）。
"""
import collections
import csv
import datetime
import html as H
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data', 'sherdog')
BASE = 'https://www.sherdog.com'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
BUDGET = float(os.environ.get('SD_BUDGET_H', '5')) * 3600
T0 = time.time()
SEED_FIGHTERS = ['/fighter/Kazushi-Sakuraba-84', '/fighter/Shinya-Aoki-10774', '/fighter/Takanori-Gomi-1415', '/fighter/Kiyoshi-Tamura-262',
                 '/fighter/Rumina-Sato-238', '/fighter/Kyoji-Horiguchi-62545', '/fighter/Tatsuya-Kawajiri-1326', '/fighter/Yuki-Kondo-26',
                 '/fighter/Masakazu-Imanari-3220', '/fighter/Mikuru-Asakura-221795', '/fighter/Kai-Asakura-117331', '/fighter/Ayaka-Hamasaki-41823']
SEED_ORGS = []   # 日本で開かれた大会から自動で見つける
# このサイトが続けて載せている海外の団体（日本で大会を開いていないので、上の「日本の団体」には入らない）。大会一覧の1ページ目から、
# 終わったばかりの大会だけを読む（昔の大会は読まない）。値は、載せる大会の住所の形（アカデミー・若手の大会は載せない）。
# 2026年11月までは Wikipedia から手で入れていて、そこで止まっていた（119回目）。このサイトの団体との対応は data/site.json の sherdog_org_promotions。
FOLLOW_ORGS = {
    '/organizations/Legacy-Fighting-Alliance-LFA-11339': r'/events/(?:LFA|Legacy-Fighting-Alliance)-.*\d',
    '/organizations/Cage-Warriors-186': r'/events/CW-\d',
    '/organizations/Konfrontacja-Sztuk-Walki-668': r'/events/KSW-\d',
    '/organizations/Absolute-Championship-Akhmat-8185': r'/events/ACA-\d',
    '/organizations/Oktagon-MMA-5383': r'/events/Oktagon-(?:MMA-Oktagon-)?\d+-(?!Challenge)',   # 「Cage Game」「Challenge」は載せない
}
FOLLOW_FROM = '2026-11-01'   # これより前の大会は手で入れてある


def get(path):
    url = path if path.startswith('http') else BASE + path
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'en'})
            return urllib.request.urlopen(req, timeout=40).read().decode('utf-8', 'replace')
        except Exception as e:
            if '404' in str(e):
                return ''
            time.sleep(5 + i * 10)
    return ''


def txt(s):
    s = re.sub(r'<br\s*/?>', ' ', s or '')
    s = re.sub(r'<[^>]+>', '', s)
    return re.sub(r'\s+', ' ', H.unescape(s)).strip()


def load(name, cols):
    p = os.path.join(D, name)
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as fp:
        return [r for r in csv.DictReader(fp, delimiter='\t')]


def save(name, cols, rows):
    os.makedirs(D, exist_ok=True)
    with open(os.path.join(D, name), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(cols)
        for r in rows:
            w.writerow([r.get(c, '') for c in cols])


EV_COLS = ['url', 'date', 'name', 'org', 'location']
FI_COLS = ['event_url', 'match_no', 'f1_url', 'f1_name', 'f2_url', 'f2_name', 'winner', 'method', 'round', 'time']
FR_COLS = ['url', 'name', 'nickname', 'birth', 'nationality', 'record']
OR_COLS = ['url', 'name', 'done']
RES = {'win': 'w', 'loss': 'l', 'draw': 'd', 'nc': 'n', 'no contest': 'n'}


def parse_event(h):
    name = txt((re.search(r'<h1><span itemprop="name">(.*?)</span></h1>', h, re.S) or [None, ''])[1])
    org = (re.search(r'<div class="organization"[^>]*>\s*<a itemprop="url" href=\'([^\']+)\'', h) or [None, ''])[1]
    orgn = txt((re.search(r'<div class="organization".*?<span itemprop="name">(.*?)</span>', h, re.S) or [None, ''])[1])
    date = (re.search(r'itemprop="startDate" content="(\d{4}-\d{2}-\d{2})', h) or [None, ''])[1]
    loc = txt((re.search(r'<span itemprop="location">(.*?)</span>', h, re.S) or [None, ''])[1])
    fights = []
    # メインの試合
    m = re.search(r'<div class="fight_card">(.*?)<table class="fight_card_resume">(.*?)</table>', h, re.S)
    if m:
        left = re.search(r'left_side.*?<h3>\s*<a href="(/fighter/[^"]+)"><span itemprop="name">(.*?)</span>.*?final_result (\w+)', m[1], re.S)
        right = re.search(r'right_side.*?<h3>\s*<a href="(/fighter/[^"]+)"><span itemprop="name">(.*?)</span>.*?final_result (\w+)', m[1], re.S)
        cells = [txt(c) for c in re.findall(r'<td>(.*?)</td>', m[2], re.S)]
        info = {c.split(' ', 1)[0].lower(): (c.split(' ', 1)[1] if ' ' in c else '') for c in cells}
        if left and right:
            fights.append([info.get('match', ''), left[1], txt(left[2]), right[1], txt(right[2]), left[3], right[3], info.get('method', ''), info.get('round', ''), info.get('time', '')])
    # その他の試合
    for row in re.findall(r'<tr itemprop="subEvent".*?</tr>', h, re.S):
        tds = re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)
        fs = re.findall(r'href="(/fighter/[^"]+)"><span itemprop="name">(.*?)</span></a>.*?final_result (\w+)', row, re.S)
        if len(fs) != 2 or len(tds) < 6:
            continue
        no = txt(re.sub(r'<meta[^>]*>', '', tds[0]))
        meth = txt(re.split(r'<br', tds[-3])[0])
        fights.append([no, fs[0][0], txt(fs[0][1]), fs[1][0], txt(fs[1][1]), fs[0][2], fs[1][2], meth, txt(tds[-2]), txt(tds[-1])])
    out = []
    for no, u1, n1, u2, n2, r1, r2, meth, rd, tm in fights:
        r1, r2 = r1.lower(), r2.lower()
        w = '1' if r1 == 'win' else '2' if r2 == 'win' else 'draw' if r1 == 'draw' else 'nc' if r1 in ('nc', 'no') or 'no contest' in meth.lower() else ''
        # 決まり手が「Draw (Time Limit)」「No Contest …」なのに印が win になっているページがある（2026-12-02 に見つけた）。決まり手を優先する
        if re.match(r'\s*draw', meth, re.I):
            w = 'draw'
        elif re.match(r'\s*no contest', meth, re.I):
            w = 'nc'
        out.append({'match_no': no, 'f1_url': u1, 'f1_name': n1, 'f2_url': u2, 'f2_name': n2, 'winner': w, 'method': meth, 'round': rd, 'time': tm})
    return {'name': name, 'org': org, 'orgname': orgn, 'date': date, 'location': loc}, out


MON = {m: i for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'], 1)}


def sdate(s):
    m = re.search(r'([A-Za-z]{3})\w*\s*/?\s*(\d{1,2})\s*/?,?\s*(\d{4})', s or '')
    return f'{int(m[3]):04d}-{MON.get(m[1].lower(), 0):02d}-{int(m[2]):02d}' if m else ''


def parse_fighter(h):
    name = txt((re.search(r'<span class="fn">(.*?)</span>', h, re.S) or re.search(r'<h1 itemprop="name">(.*?)</h1>', h, re.S) or [None, ''])[1])
    name = re.sub(r'"[^"]*"', '', name).strip()
    nick = txt((re.search(r'<span class="nickname">(.*?)</span>', h, re.S) or [None, ''])[1]).strip('"')
    birth = sdate((re.search(r'itemprop="birthDate">([^<]*)<', h) or [None, ''])[1])
    nat = txt((re.search(r'itemprop="nationality">(.*?)</strong>', h, re.S) or [None, ''])[1])
    rec = []
    for sec in re.findall(r'<div class="module fight_history">(.*?)</table>', h, re.S):
        head = txt((re.search(r'<h2[^>]*>(.*?)</h2>', sec, re.S) or [None, ''])[1]).lower()
        if 'amateur' in head or 'upcoming' in head:
            continue
        for row in re.findall(r'<tr>(.*?)</tr>', sec, re.S):
            tds = re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)
            if len(tds) < 6:
                continue
            res = txt(tds[0]).lower()
            om = re.search(r'href="(/fighter/[^"]+)">(.*?)</a>', tds[1], re.S)
            em = re.search(r'href="(/events/[^"]+)"', tds[2])
            dm = re.search(r'<span class="sub_line">([^<]*)</span>', tds[2])
            meth = txt(re.split(r'<span class="sub_line">', tds[3])[0])
            rec.append('|'.join([sdate(dm[1]) if dm else '', res, om[1] if om else '', txt(om[2]) if om else txt(tds[1]), em[1] if em else '', meth, txt(tds[-2]), txt(tds[-1])]))
    return {'name': name, 'nickname': nick, 'birth': birth, 'nationality': nat, 'record': '¦'.join(rec)}, [r.split('|')[4] for r in rec if r.split('|')[4]]


def org_events(path, pages=60):
    urls = []
    for p in range(1, pages + 1):
        h = get(f'{path}/recent-events/{p}' if p > 1 else path)
        new = [u for u in dict.fromkeys(re.findall(r'href="(/events/[^"]+)"', h)) if u not in urls]
        if not new:
            break
        urls += new
        time.sleep(0.6)
    return urls


REFRESH_DAYS = 60    # 大会の日から何日のあいだ、結果の無い大会を読み直すか
ORG_REFRESH_DAYS = 7  # 団体の大会一覧（1ページ目）を何日ごとに見直すか


def stale_org(o, today):
    """一度見た団体でも、ORG_REFRESH_DAYS 日たったら大会一覧の1ページ目を見直す（新しく決まった大会を見つけるため）。"""
    d = o.get('done') or ''
    return bool(d) and d < (today - datetime.timedelta(days=ORG_REFRESH_DAYS)).isoformat()


def org_recent(h):
    """団体のページ（大会一覧の1ページ目）の [(大会の住所, 日付)]"""
    out = []
    for row in re.findall(r'<tr[^>]*itemtype="[^"]*/Event".*?</tr>', h or '', re.S):
        u = re.search(r'href="(/events/[^"]+)"', row)
        d = re.search(r'itemprop="startDate" content="(\d{4}-\d{2}-\d{2})', row)
        if u and d and (u[1], d[1]) not in out:
            out.append((u[1], d[1]))
    return out


def follow_new(o, h, ev, today):
    """FOLLOW_ORGS の団体のページから、新しく読む大会（終わっていて、まだ読んでいないもの）の住所"""
    lo = max(FOLLOW_FROM, (today - datetime.timedelta(days=REFRESH_DAYS + 30)).isoformat())
    return [u for u, d in org_recent(h) if lo <= d < today.isoformat() and u not in ev and re.match(FOLLOW_ORGS[o], u)]


def refresh_targets(ev, fights, orgs, today):
    """読み直す大会：日本で開かれた（または日本の団体の）大会で、大会の日が今日から REFRESH_DAYS 日前までのあいだにあり、
    試合が1つも無い、または勝者が空の試合があるもの（大会の前に読んで結果が無いまま残っていたもの。2026-12-09・66回目）。"""
    lo = (today - datetime.timedelta(days=REFRESH_DAYS)).isoformat()
    hi = today.isoformat()
    by = collections.defaultdict(list)
    for f in fights:
        by[f['event_url']].append(f)
    out = []
    for u, e in ev.items():
        d = e.get('date') or ''
        if not (lo <= d <= hi):
            continue
        if not ('Japan' in (e.get('location') or '') or (e.get('org') and (e['org'] in orgs or e['org'] in FOLLOW_ORGS))):
            continue
        fs = by.get(u, [])
        if not fs or any(not f.get('winner') for f in fs):
            out.append(u)
    return sorted(out, key=lambda u: ev[u].get('date') or '', reverse=True)


def main():
    today = datetime.date.today()
    ev = {r['url']: r for r in load('events.tsv', EV_COLS)}
    fights = load('fights.tsv', FI_COLS)
    fr = {r['url']: r for r in load('fighters.tsv', FR_COLS)}
    orgs = {r['url']: r for r in load('orgs.tsv', OR_COLS)}
    for o in SEED_ORGS:
        orgs.setdefault(o, {'url': o, 'name': '', 'done': ''})
    jp_slugs = {re.sub(r'^/organizations/|-\d+$', '', o) for o in orgs}
    ev_q = []
    fr_q = list(SEED_FIGHTERS)
    rp = os.path.join(D, 'refetch.txt')
    refetch = set(open(rp, encoding='utf-8').read().split()) if os.path.exists(rp) else set()
    fr_q += sorted(refetch)
    for f in fights:
        for u in (f['f1_url'], f['f2_url']):
            if u and u not in fr:
                fr_q.append(u)
    for x in fr.values():   # 前の回に読んだ選手の大会で、まだ読んでいないもの
        if x.get('nationality') == 'Japan' or x['url'] in SEED_FIGHTERS:
            for rr in (x.get('record') or '').split('¦'):
                p_ = rr.split('|')
                if len(p_) > 4 and p_[4] and p_[4] not in ev:
                    ev_q.append(p_[4])
    n = 0
    def out_of_time():
        return time.time() - T0 > BUDGET

    def flush():
        save('events.tsv', EV_COLS, sorted(ev.values(), key=lambda r: (r['date'], r['url'])))
        save('fights.tsv', FI_COLS, fights)
        save('fighters.tsv', FR_COLS, sorted(fr.values(), key=lambda r: r['url']))
        save('orgs.tsv', OR_COLS, sorted(orgs.values(), key=lambda r: r['url']))
        with open(rp, 'w', encoding='utf-8') as fp:
            fp.write(''.join(u + '\n' for u in sorted(refetch)))
        print(f'保存：大会 {len(ev)}・試合 {len(fights)}・選手 {len(fr)}・団体 {len(orgs)}（{int(time.time() - T0)}秒）', flush=True)

    for o in FOLLOW_ORGS:   # 続けて載せている海外の団体の、終わったばかりの大会（119回目）
        new = follow_new(o, get(o), ev, today)
        ev_q = new + ev_q
        print('海外の団体:', o, '新しい大会', len(new), flush=True)
        time.sleep(0.6)

    # 0. 結果が出たはずなのに試合が無い・勝者が空の最近の大会を読み直す。結果が新しく入ったら、その大会の選手のページも読み直す
    #    （選手ページの全試合から通算戦績を作るので、読み直さないと新しい試合が通算に入らない）
    for u in refresh_targets(ev, fights, orgs, today):
        if out_of_time():
            break
        h = get(u)
        meta, fl = parse_event(h) if h else ({}, [])
        if not fl:
            time.sleep(0.6)
            continue
        old = sorted((f['f1_url'], f['f2_url'], f['winner'], f['method'], f['round'], f['time']) for f in fights if f['event_url'] == u)
        for f in fl:
            f['event_url'] = u
        new = sorted((f['f1_url'], f['f2_url'], f['winner'], f['method'], f['round'], f['time']) for f in fl)
        if new != old:
            fights[:] = [f for f in fights if f['event_url'] != u] + fl
            if meta.get('date'):
                ev[u].update({k: meta[k] for k in ('date', 'name', 'location') if meta.get(k)})
            print('読み直した大会:', ev[u].get('date'), ev[u].get('name'), len(fl), '試合', flush=True)
            for f in fl:
                for x in (f['f1_url'], f['f2_url']):
                    refetch.add(x)   # 選手ページを読み直す（3. で読む。読み終わるまで refetch.txt に残す）
                    fr_q.append(x)
        time.sleep(0.6)

    while not out_of_time():
        # 1. まだ一覧を見ていない日本の団体（一度見た団体も ORG_REFRESH_DAYS 日ごとに1ページ目だけ見直す）
        o = next((x for x in orgs.values() if not x.get('done')), None) or next((x for x in orgs.values() if stale_org(x, today)), None)
        if o:
            for u in org_events(o['url'], 60 if not o.get('done') else 1):
                if u not in ev:
                    ev_q.append(u)
            o['done'] = today.isoformat()
            continue
        # 2. まだ読んでいない大会
        ev_q = [u for u in dict.fromkeys(ev_q) if u not in ev]
        if ev_q:
            u = ev_q.pop(0)
            h = get(u)
            meta, fl = parse_event(h) if h else ({}, [])
            ev[u] = {'url': u, 'date': meta.get('date', ''), 'name': meta.get('name', ''), 'org': meta.get('org', ''), 'location': meta.get('location', '')}
            if meta.get('org') and ('Japan' in meta.get('location', '')) and meta['org'] not in orgs:
                orgs[meta['org']] = {'url': meta['org'], 'name': meta.get('orgname', ''), 'done': ''}
                jp_slugs.add(re.sub(r'^/organizations/|-\d+$', '', meta['org']))
            jp = 'Japan' in meta.get('location', '')
            for f in fl:
                f['event_url'] = u
                fights.append(f)
                for x in (f['f1_url'], f['f2_url']):
                    if jp and x not in fr:   # 日本で開かれた大会に出た選手だけ広げる
                        fr_q.append(x)
            n += 1
            if n % 200 == 0:
                flush()
            time.sleep(0.6)
            continue
        # 3. まだ読んでいない選手
        fr_q = [u for u in dict.fromkeys(fr_q) if u not in fr or u in refetch]
        if fr_q:
            u = fr_q.pop(0)
            h = get(u)
            meta, evs = parse_fighter(h) if h else ({}, [])
            fr[u] = dict(meta, url=u) if meta else (fr.get(u) or {'url': u})   # 読み直しで取れなかったときは前のものを残す
            refetch.discard(u)
            jpn = (meta or {}).get('nationality') == 'Japan' or u in SEED_FIGHTERS
            for e in evs:   # 日本の選手の全大会と、ほかの選手が出た日本の団体らしい大会（大会のURLの頭が日本の団体の名前）
                if e not in ev and (jpn or any(re.sub(r'^/events/', '', e).startswith(s + '-') for s in jp_slugs if s)):
                    ev_q.append(e)
            n += 1
            if n % 200 == 0:
                flush()
            time.sleep(0.6)
            continue
        break
    flush()
    left = len([u for u in dict.fromkeys(ev_q) if u not in ev]) + len([u for u in dict.fromkeys(fr_q) if u not in fr or u in refetch]) + sum(1 for x in orgs.values() if not x.get('done'))
    print('残り', left)
    with open(os.path.join(D, 'status.txt'), 'w') as fp:
        fp.write(f'{time.strftime("%Y-%m-%d %H:%M")} 残り {left}\n')


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] in ('event', 'fighter'):
        h = open(sys.argv[2], encoding='utf-8', errors='replace').read()
        r = parse_event(h) if sys.argv[1] == 'event' else parse_fighter(h)
        print(r[0])
        for x in r[1][:20]:
            print(x)
    else:
        main()
