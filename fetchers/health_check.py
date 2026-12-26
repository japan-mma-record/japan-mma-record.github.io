"""自動の取り込みが止まっていないかを週に1回確かめる（.github/workflows/health.yml。120回目・2026-12-15）。

年明けから人の目が届かなくなるので、「緑のまま何も入らなくなっている」状態を見つけるために作った。データは変えない。見るもの：
  1. 決まった時刻に動くはずの Actions が、決まった間（毎日のもの 4日・毎週のもの 16日・毎月のもの 40日）に1回も成功していない、または止められている
  2. 団体ごとに、いちばん新しい大会が古すぎる（これまで2年の大会の間のいちばん長いものの1.5倍＋21日より長くあいている。少なくとも90日。
     1年より長く新しい大会が無い団体は、活動をやめたとみて知らせない）
どちらかがあると、この回が赤い×（失敗）になり、GitHub から持ち主にメールが届く。直し方は HANDOVER.md の「止まったときの直し方」。
手で試すとき：python3 fetchers/health_check.py（gh コマンドが要る。--local を付けると 2 だけ見る）
"""
import collections, csv, datetime, glob, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get('GITHUB_REPOSITORY') or 'japan-mma-record/japan-mma-record.github.io'
# 自動で読んでいる団体（data/<フォルダ>/events.tsv）。data/auto/ の下は団体の欄で分ける
DIRS = {'rise': 'RISE', 'knockout': 'KNOCK OUT', 'njkf': 'NJKF', 'deepkick': 'DEEP☆KICK', 'bigbang': 'Bigbang', 'hoostcup': 'HOOST CUP',
        'nkb': 'NKB', 'jka': 'ジャパンキック', 'k1wgp': 'K-1', 'krush': 'Krush', 'shootboxing': 'シュートボクシング', 'breakingdown': 'BreakingDown', 'one': 'ONE', 'bom': 'BOM', 'mh_innovation': 'INNOVATION'}


def limit_days(crons):
    """cron の書き方から、最後の成功からあいてよい日数。年に1回のものは None（見ない）"""
    best = None
    for c in crons:
        mi, h, dom, mon, dow = c.split()
        d = None if mon != '*' else 40 if dom != '*' else 16 if dow != '*' else 4
        if d and (best is None or d < best):
            best = d
    return best


def workflows(wfdir):
    for p in sorted(glob.glob(os.path.join(wfdir, '*.yml'))):
        crons = re.findall(r"^\s*- cron:\s*'([^']+)'", open(p, encoding='utf-8').read(), re.M)
        if crons and os.path.basename(p) != 'health.yml':
            yield os.path.basename(p), crons


def stale(dates, today):
    """大会の日付の一覧 → (最後の大会の日, あいた日数, あいてよい日数) か None（古すぎない・判断できない）"""
    ds = sorted({datetime.date.fromisoformat(d) for d in dates if re.fullmatch(r'\d{4}-\d\d-\d\d', d or '')})
    ds = [d for d in ds if d <= today]
    if len(ds) < 4:
        return None
    age = (today - ds[-1]).days
    near = [d for d in ds if (ds[-1] - d).days <= 730]
    gap = max([(b - a).days for a, b in zip(near, near[1:])] or [0])
    lim = max(90, int(gap * 1.5) + 21)
    return (ds[-1].isoformat(), age, lim) if lim < age <= 365 else None


def all_dates(data):
    out = collections.defaultdict(list)
    rows = lambda p: csv.DictReader(open(p, encoding='utf-8'), delimiter='\t', quoting=3)
    for d, name in DIRS.items():
        p = os.path.join(data, d, 'events.tsv')
        if os.path.exists(p):
            out[name] += [r.get('date') for r in rows(p)]
    auto = collections.defaultdict(list)
    for p in [os.path.join(data, 'auto', 'events.tsv')] + glob.glob(os.path.join(data, 'auto', '*', 'events.tsv')):
        if os.path.exists(p):
            for r in rows(p):
                auto[r.get('promotion')].append(r.get('date'))
    for r in rows(os.path.join(data, 'core', 'events.tsv')):   # 手で入れた分も、間の長さを知るために数える
        if r.get('promotion') in auto:
            auto[r['promotion']].append(r.get('date'))
    auto.pop('sjjjf', None)
    auto.pop('bjj_local', None)   # パラエストラの記事のいろいろな地方大会の寄せ集めで、間の長さでは分からない（作業5 2026-12-26）   # 年に数回、日がまとまっているので、間の長さでは分からない（2024〜2026年で試すと、ここだけ間違って知らせた）
    out.update(auto)
    return out


def main(argv):
    today = datetime.datetime.now(datetime.timezone.utc).date()
    bad = []
    if '--local' not in argv:
        gh = lambda u: json.loads(subprocess.run(['gh', 'api', f'repos/{REPO}/{u}'], capture_output=True, text=True, check=True).stdout)
        for f, crons in workflows(os.path.join(ROOT, '.github', 'workflows')):
            lim = limit_days(crons)
            if not lim:
                continue
            try:
                w = gh(f'actions/workflows/{f}')
                ok = gh(f'actions/workflows/{f}/runs?status=success&per_page=1')['workflow_runs']
            except Exception as e:
                print(f'::warning::{f}: GitHub に聞けなかった（{e}）')
                continue
            if w.get('state') == 'disabled_manually':
                # 人が意図して止めたもの（キックのアマチュアなど。ユーザーの指示 2026-12-19）は知らせない（作業1 から・作業5 2026-12-26）
                print(f'止めてある（手で止めたので見ない）: {f}')
                continue
            if w.get('state') != 'active':
                bad.append(f'「{w.get("name")}」（{f}）が止められている（{w.get("state")}）。Actions の画面で開いて「Enable workflow」を押す')
                continue
            last = (ok[0]['created_at'] if ok else w['created_at'])[:10]
            age = (today - datetime.date.fromisoformat(last)).days
            if age > lim:
                bad.append(f'「{w.get("name")}」（{f}）が {age}日間 一度も成功していない（最後の成功 {last if ok else "なし"}）')
            else:
                print(f'正常: {f} 最後の成功 {last if ok else "まだ（できたばかり）"}')
    for name, dates in sorted(all_dates(os.path.join(ROOT, 'data')).items(), key=lambda x: str(x[0])):
        s = stale(dates, today)
        if s:
            bad.append(f'{name} の新しい大会が {s[1]}日間 入っていない（最後の大会 {s[0]}。ふだんなら {s[2]}日以内に次がある）。公式サイトに新しい大会の結果が出ていれば、ページの形が変わって読めなくなっている')
    for b in bad:
        print('::error::' + b)
    print('!!! 上の項目を確かめてください（直し方は HANDOVER.md の「止まったときの直し方」）' if bad else '全部正常')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
