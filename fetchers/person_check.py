"""同じ選手ページにまとまっている試合のうち、同じ名前の別の人がまざっていそうなものを出す（調べもの用。自動では直さない）。

使い方: python3 build.py のあと  python3 fetchers/person_check.py  → 画面に候補を出す
出すもの（2026-12-11・82回目）：
  same_day  … 同じ日に、会場の違う2つ以上の大会に出ていて、大会ごとの所属が1つも重ならない
  kid_adult … キッズ・ジュニアの試合より4年以上前に、大人の試合がある
  master_kid… 柔術のマスター（30歳以上）の試合と、6年以内のキッズ・ジュニアの試合がある
  weight    … 1年以内の2試合で体重（階級の kg）が22kg以上違い、所属も違う
  belt      … 柔術の帯が前の試合より後の試合で下がっている（所属が違えば別の人。82回目に54人を分けた）
候補を見て、本当に別の人と分かったものだけ data/split_person.tsv（name, gym, note）で分ける。
所属が同じで、キッズから大人まで続いている選手・柔術で階級を変えただけの選手は分けない。
"""
import collections, json, os, re, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KID = re.compile(r'キッズ|ジュニア|Jr\.?|小学|中学|KIDS|ジュブナイル|ピーウィー|ティーン|マイティーマイト|ユース|U-?1[0-7]')
KIDEV = re.compile(r'キッズ|ジュニア修斗|ジュニア(?:キック|柔術|選手権|大会)|こども|子ども|子供|(?<!青)少年|幼年|小学|中学|ちびっ子|ジュブナイル|KIDS|Kids|Jr\. ?BORDER|幼年部')   # 大会名だけで分かるキッズの大会（「Jr.」「甲子園」は選手名や高校生の大会にも出るので見ない）
BELT = {'白帯': 0, '青帯': 1, '紫帯': 2, '茶帯': 3, '黒帯': 4}
gk = lambda x: re.sub(r'[\s.．・･\-‐]', '', unicodedata.normalize('NFKC', x or '')).lower()


def kg(w):
    if re.search(r'チーム|～|total|オープン|OPEN|無差別|計量なし', w):
        return None
    m = re.search(r'(\d{2,3}(?:\.\d+)?)\s*(?:kg|Kg|KG|ｋｇ)', w)
    x = float(m.group(1)) if m else None
    return x if x and 20 <= x <= 200 else None


def main():
    E = {e[0]: e for e in json.load(open(os.path.join(ROOT, '_site', 'data', 'events.json'), encoding='utf-8'))}
    B = json.load(open(os.path.join(ROOT, '_site', 'data', 'bouts.json'), encoding='utf-8'))
    KIDMIX = {k for k, bs in B.items() for b in bs if KID.search(re.sub(r'ジュニア\S{0,8}級', '', str(b[9]))) or 'JUNIOR' in str(b[9]).upper()}   # キッズ・ジュニアの試合がある大会
    app = collections.defaultdict(list)   # 選手 → (日付, 大会, 名前, 階級, 所属)
    for k, bs in B.items():
        e = E.get(k)
        if not e or k.startswith(('j', 'm')):
            continue
        for b in bs:
            for fid, nm, gi in ((b[1], b[2], 16), (b[3], b[4], 17)):
                if fid:
                    app[fid].append((e[1], k, nm, str(b[9]), b[gi] if len(b) > gi else ''))
    for fid, L in sorted(app.items()):
        L.sort()
        byday = collections.defaultdict(lambda: collections.defaultdict(set))
        for d, k, nm, w, g in L:
            byday[d][k].add(gk(g))
        for d, evs in byday.items():
            if len(evs) > 1 and len({E[k][4] for k in evs}) > 1:
                gs = [g - {''} for g in evs.values()]
                if all(gs) and not set.intersection(*gs):
                    print('same_day', fid, L[0][2], d, ' / '.join(f'{k}（{E[k][4][:12]}）' for k in evs))
        # 階級だけでなく大会名（「キッズ修斗」「Jr.キック」など）と軽い階級（40kg 以下）でもキッズ・ジュニアと見る。
        # 大会名にジュニアと無いキッズの大会を「大人」と数えて、同じ人を候補に出していた（リーダー 12-25 07:50 ②。作業1 12-25）
        iskid = lambda x: bool(KID.search(re.sub(r'ジュニア\S{0,8}級', '', x[3])) or re.search(r'JUNIOR|Junior', x[3]) or KIDEV.search(re.sub(r'ジュニア\S{0,8}級', '', E[x[1]][3])) or (kg(x[3]) or 99) <= 36)
        # キッズの試合がある大会で階級が空の試合は、子どもか大人か分からないので大人に数えない
        unk = lambda x: x[1] in KIDMIX and not re.search(r'\d|級|帯|アダルト|マスター|一般|プロ', x[3])
        ks = [x for x in L if iskid(x)]
        ad = [x for x in L if not iskid(x) and not unk(x)]
        if ks and ad and int(ks[-1][0][:4]) - int(ad[0][0][:4]) >= 4:
            print('kid_adult', fid, L[0][2], f'キッズ {ks[-1][0]} {ks[-1][1]} {ks[-1][4]}', '/', f'大人 {ad[0][0]} {ad[0][1]} {ad[0][4]}')
        ms = [x for x in L if 'マスター' in x[3]]   # 柔術のマスター（30歳以上）と、6年以内のキッズ・ジュニアの試合
        hit_m = next(((m, kk) for m in ms for kk in ks if abs(int(m[0][:4]) - int(kk[0][:4])) <= 6), None)
        if hit_m:
            print('master_kid', fid, L[0][2], f'マスター {hit_m[0][0]} {hit_m[0][1]} {hit_m[0][4]}', '/', f'キッズ {hit_m[1][0]} {hit_m[1][1]} {hit_m[1][4]}')
        W = [(d, kg(w), k, g) for d, k, nm, w, g in L if kg(w)]
        hit = None
        for i in range(len(W)):
            for j in range(i + 1, len(W)):
                if int(W[j][0][:4]) - int(W[i][0][:4]) > 1:
                    break
                if abs(W[i][1] - W[j][1]) >= 22 and gk(W[i][3]) != gk(W[j][3]):
                    hit = (W[i], W[j])
                    break
            if hit:
                break
        if hit:
            print('weight', fid, L[0][2], f'{hit[0][0]} {hit[0][1]}kg {hit[0][2]} {hit[0][3]}', '/', f'{hit[1][0]} {hit[1][1]}kg {hit[1][2]} {hit[1][3]}')
        mx = None   # 柔術の帯が、前の試合より後の試合で下がっている（帯は下がらない）。所属が違えば別の人の見込みが高い
        for d, k, nm, w, g in L:
            m = re.search(r'(白帯|青帯|紫帯|茶帯|黒帯)', w)
            if not m or KID.search(w) or re.search(r'帯ルール|茶黒ルール|帯\s*[/／]|ヒール無し|サブオンリー', w):
                continue   # トライフォースチャレンジなどの「青帯ルール」「ヒール無し 白帯/青帯」は試合の組の決まりで、選手の帯ではない（作業8 2026-12-30）
            r = BELT[m.group(1)]
            if mx and r < mx[0]:
                print('belt', fid, nm, f'{mx[1]} {mx[2]} {mx[3]}', '/', f'後 {d} {k} {m.group(1)} {g}', '（所属が同じ）' if gk(g) == gk(mx[3]) else '')
                break
            if not mx or r > mx[0]:
                mx = (r, d, k, g)


if __name__ == '__main__':
    main()
