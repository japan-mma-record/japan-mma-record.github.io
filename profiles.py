"""選手名鑑（FIGHT BASE = data/penlab、Mニュース = data/mnews）の選手を、このサイトの選手と結びつける。

結びつけ方（推測しない）：
  名鑑の選手の試合（日付＋対戦相手）と、このサイトの選手の試合を突き合わせ、
  ・同じ試合が2つ以上ある、または
  ・同じ試合が1つあり、名前（日本語または英字）も同じ
  で、ほかに同じだけ当てはまる選手がいないときだけ同じ人とする。
出すもの：プロフィール（英語表記・国籍・生年月日・出身・身長・所属）と、このサイトにない試合。
"""
import collections
import csv
import datetime
import os
import re
import unicodedata

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')


def _read(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp, delimiter='\t'))


def key(s):
    s = unicodedata.normalize('NFKC', s or '').lower()
    return re.sub(r'[\s・･=＝.．,\'’"“”\-‐]', '', s)


def jdate(s):
    m = re.match(r'(\d{4})年(\d{1,2})月(\d{1,2})日', s or '')
    if m:
        return f'{int(m[1]):04d}-{int(m[2]):02d}-{int(m[3]):02d}'
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', s or '')
    return m[0] if m else ''


def near(d):
    try:
        x = datetime.date.fromisoformat(d)
    except ValueError:
        return [d]
    return [d, (x - datetime.timedelta(days=1)).isoformat(), (x + datetime.timedelta(days=1)).isoformat()]


def birth(s):
    return re.sub(r'[（(]\s*\d+\s*歳\s*[）)]', '', s or '').strip()


PEN_RES = {'○': 'win', '●': 'loss', '△': 'draw'}
PEN_SEC = {'総合格闘技の全戦績': '', 'キックボクシングの戦績': 'キック', 'アマチュアの戦績': 'アマチュア', 'グラップリングの戦績': 'グラップリング', 'ボクシングの戦績': 'ボクシング'}


def sources():
    """[(src, sid, prof, bouts)]  bouts = [(date, result, opponent, event, method, rt, kind)]"""
    out = []
    pb = collections.defaultdict(list)
    for r in _read(os.path.join(DATA, 'penlab', 'bouts.tsv')):
        d = jdate(r['date'])
        if d:
            pb[r['id']].append((d, PEN_RES.get(r['result'], ''), r['opponent'], r['event'], r['method'], r['round_time'], PEN_SEC.get(r['section'], r['section'])))
    psns = {r['id']: r for r in _read(os.path.join(DATA, 'penlab', 'sns.tsv'))}   # 本人の SNS（ページのリンクから）
    msns = {r['id']: r for r in _read(os.path.join(DATA, 'mnews', 'sns.tsv'))}
    for r in _read(os.path.join(DATA, 'penlab', 'fighters.tsv')):
        p = {'ja': r['name_ja'], 'en': r['name_en'], 'nat': r['nationality'], 'birth': birth(r['birth']), 'h': r['height'], 'gym': r['gym'] if r['gym'] not in ('フリー', '') else r['gym'], 'u': r['url']}
        p.update({'x': (psns.get(r['id']) or {}).get('x', ''), 'ig': (psns.get(r['id']) or {}).get('instagram', '')})
        out.append(('penlab', r['id'], p, pb.get(r['id'], [])))
    mb = collections.defaultdict(list)
    for r in _read(os.path.join(DATA, 'mnews', 'bouts.tsv')):
        d = jdate(r['date'])
        if d:
            mb[r['slug']].append((d, r['result'] if r['result'] in ('win', 'loss', 'draw', 'nc') else '', r['opponent'], r['event'], r['method'], '', ''))
    for r in _read(os.path.join(DATA, 'mnews', 'fighters.tsv')):
        p = {'ja': r['name_ja'], 'en': r['name_en'], 'birth': birth(r['birth']), 'bp': r['birthplace'], 'h': r['height'], 'u': r['url']}
        p.update({'x': (msns.get(r['slug']) or {}).get('x', ''), 'ig': (msns.get(r['slug']) or {}).get('instagram', '')})
        out.append(('mnews', r['slug'], p, mb.get(r['slug'], [])))
    return out


def match(ev, bouts, fout, alias=lambda x: x):
    """このサイトの選手番号 → {'p': プロフィール, 'b': 名鑑の試合} を返す"""
    idx = collections.defaultdict(set)          # (日付, 相手の名前) → 選手番号
    names = collections.defaultdict(set)        # 選手番号 → 名前（試合ごとの表記も）
    for e in ev:
        for b in bouts.get(e['event_id'], []):
            for k, o in (('1', '2'), ('2', '1')):
                fid = b.get(f'fighter{k}_id')
                if not fid or fid not in fout:
                    continue
                names[fid].add(key(b.get(f'fighter{k}')))
                for d in near(e['date']):
                    idx[(d, key(alias(b.get(f'fighter{o}') or '')))].add(fid)
                    idx[(d, key(b.get(f'fighter{o}') or ''))].add(fid)
    for fid, v in fout.items():
        names[fid].add(key(v[0]))
        if len(v) > 1 and v[1]:
            names[fid].add(key(v[1]))
    res = {}
    for src, sid, p, bl in sources():
        cnt = collections.Counter()
        for d, _r, opp, *_ in bl:
            for fid in {f for f in idx.get((d, key(alias(opp))), set()) | idx.get((d, key(opp)), set())}:
                cnt[fid] += 1
        if not cnt:
            continue
        top = cnt.most_common(2)
        fid, c = top[0]
        if fid.startswith('n'):
            # キックの試合が名前だけの選手に付いていて数で負けるとき（ステファン・レコ など）、名前が同じ選手番号の付いた選手があればその選手
            nm0 = {key(p.get('ja')), key(p.get('en'))} - {''}
            fc = [(f, c2) for f, c2 in cnt.most_common() if not f.startswith('n') and nm0 & names[f]]
            if len(fc) != 1:
                continue
            fid, c = fc[0]
            top = [fc[0]]
        if len(top) > 1 and top[1][1] == c:
            continue
        nm = {key(p.get('ja')), key(p.get('en'))} - {''}
        same_name = bool(nm & names[fid])
        if not (c >= 2 or same_name):
            continue
        r = res.setdefault(fid, {'p': {}, 'b': [], 'src': []})
        if re.search(r'[ぁ-んァ-ヶ一-龥]', p.get('en') or ''):
            p = dict(p, en='')
        for k2, v2 in p.items():
            if v2 and not r['p'].get(k2):
                r['p'][k2] = v2
        r['src'].append(p.get('u'))
        r['b'].extend((src,) + tuple(x) for x in bl)
    return res


def extras(r, have_dates):
    """このサイトにない試合（このサイトで同じ日に試合があるものは除く。2つの名鑑で同じ日があれば先の名鑑だけ）"""
    have = set(have_dates)
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for x in r['b']:
        by[x[1]][x[0]].append(x)
    out = []
    for d, srcs in by.items():
        if d in have:
            continue
        s0 = 'penlab' if 'penlab' in srcs else next(iter(srcs))
        done = set()
        for _s, d2, res, opp, evn, meth, rt, kind in srcs[s0]:
            if key(opp) in done:
                continue
            done.add(key(opp))
            out.append([d2, res, opp, meth, evn, rt, kind])
    return sorted(out, reverse=True)
