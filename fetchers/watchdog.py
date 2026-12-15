"""決まった時刻に動かなかった自動の取り込みを、代わりに動かす見張り番（.github/workflows/watchdog.yml。123回目・2026-12-16）。

GitHub の定時起動は、9〜14時間遅れるだけでなく、その回ごと無くなることがある（1日8回のはずの sherdog.yml は、2026年12月14日に3回、
15日に2回しか動いていない）。週に1回の取り込みだと、1回抜けると1週間ぶんの結果が遅れる。そこで、

  1. .github/workflows/*.yml の cron を読み、「いちばん新しい、動いているはずだった時刻」から GRACE 時間たっても
     1回も動いていない（手動・ほかの起動も含む）ものを、手動の起動（workflow_dispatch）と同じやり方で動かす。
  2. その時刻のあとの1回だけが失敗していたら、もう1回だけ動かす（2回続けて失敗したら、相手のサイトの形が変わったとみて動かさない。
     health.yml が赤い×で知らせる）。

毎日・数時間ごとのものは「最後に動いてから DAILY 時間たったら」とする。週に1回の予定と毎日の予定の両方があるものは、週の予定だけを見る。
1回に動かすのは MAX 本まで（残りは次の見張りで）。SNS の投稿（xpost）は時刻が大事なので動かさない。
手で試すとき：python3 fetchers/watchdog.py --dry（gh コマンドが要る。何も動かさずに一覧だけ出す）
"""
import datetime as D
import glob, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get('GITHUB_REPOSITORY') or 'japan-mma-record/japan-mma-record.github.io'
GRACE = 18    # 予定の時刻からこの時間は、遅れているだけとみて待つ
DAILY = 30    # 毎日・数時間ごとのものは、最後に動いてからこの時間
MAX = 8
SKIP = {'watchdog.yml', 'xpost.yml'}


def field(s, lo, hi):
    out = set()
    for part in s.split(','):
        m = re.fullmatch(r'(\*|\d+(?:-\d+)?)(?:/(\d+))?', part)
        a, step = m[1], int(m[2] or 1)
        if a == '*':
            r = range(lo, hi + 1)
        elif '-' in a:
            x, y = map(int, a.split('-'))
            r = range(x, y + 1)
        else:
            r = range(int(a), (hi if m[2] else int(a)) + 1)
        out |= {v for v in r if (v - r[0]) % step == 0}
    return out


def last_due(cron, now):
    """cron（UTC）の、now 以前のいちばん新しい時刻。400日前までに無ければ None"""
    mi, h, dom, mon, dow = cron.split()
    M, Hs, Ds, Ms = field(mi, 0, 59), field(h, 0, 23), field(dom, 1, 31), field(mon, 1, 12)
    Ws = {w % 7 for w in field(dow, 0, 7)}
    for back in range(400):
        d = (now - D.timedelta(days=back)).date()
        if d.month not in Ms:
            continue
        a, b = d.day in Ds, (d.isoweekday() % 7) in Ws
        if not ((a or b) if dom != '*' and dow != '*' else (a and b)):
            continue
        ts = [D.datetime(d.year, d.month, d.day, x, y, tzinfo=D.timezone.utc) for x in Hs for y in M]
        ts = [t for t in ts if t <= now]
        if ts:
            return max(ts)
    return None


def is_daily(c):
    return c.split()[2:] == ['*', '*', '*']


def judge(crons, runs, now, added=None):
    """動かすべきなら理由の文、そうでなければ None。runs は [(始まった時刻, 状態 success/failure/cancelled/…/None)]（新しい順でなくてよい）。
    added はそのファイルを作った（知られている）時刻。それより前の予定は数えない"""
    runs = sorted((t, c) for t, c in runs if c not in ('cancelled', 'skipped'))
    if any(c is None for _, c in runs):
        return None   # いま動いている・順番待ち
    rare = [c for c in crons if not is_daily(c)]
    if rare:
        dues = [d for d in (last_due(c, now - D.timedelta(hours=GRACE)) for c in rare) if d]
        if not dues:
            return None
        due = max(dues)
    else:
        due = now - D.timedelta(hours=DAILY)
    if added and due < added:
        return None
    after = [(t, c) for t, c in runs if t >= due]
    if not after:
        return f'{due:%Y-%m-%d %H:%M}（UTC）から動いていない'
    if len(after) == 1 and after[0][1] in ('failure', 'timed_out', 'startup_failure'):
        return f'{after[0][0]:%Y-%m-%d %H:%M}（UTC）の回が失敗していたので、もう1回だけ'
    return None


def gh(*a):
    r = subprocess.run(['gh', 'api', *a], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[:200])
    return json.loads(r.stdout) if r.stdout.strip() else {}


def ts(s):
    return D.datetime.fromisoformat(s.replace('Z', '+00:00'))


def main(dry):
    now = D.datetime.now(D.timezone.utc)
    todo, errs = [], 0
    for p in sorted(glob.glob(os.path.join(ROOT, '.github', 'workflows', '*.yml'))):
        name, text = os.path.basename(p), open(p, encoding='utf-8').read()
        crons = re.findall(r"^\s*- cron:\s*'([^']+)'", text, re.M)
        if not crons or name in SKIP or 'workflow_dispatch' not in text:
            continue
        try:
            info = gh(f'repos/{REPO}/actions/workflows/{name}')
            # 記録を直して送ったとき（push）の update.yml は、新しい結果を取り込まないので数えない
            evs = ('&event=schedule', '&event=workflow_dispatch') if name == 'update.yml' else ('',)
            rs = [r for e in evs for r in gh(f'repos/{REPO}/actions/workflows/{name}/runs?per_page=30{e}').get('workflow_runs', [])]
        except RuntimeError as ex:
            print(f'  {name}：調べられなかった（{ex}）')
            errs += 1
            continue
        if info.get('state') not in (None, 'active'):
            print(f'  {name}：止められている（{info.get("state")}）')
            continue
        why = judge(crons, [(ts(r['created_at']), r['conclusion']) for r in rs], now, ts(info['created_at']) if info.get('created_at') else None)
        if why:
            todo.append((name, why))
    for i, (name, why) in enumerate(todo):
        if i >= MAX:
            print(f'  {name}：{why}（次の見張りで動かす）')
            continue
        print(f'  {name}：{why} → ' + ('動かすところ' if dry else '動かす'))
        if not dry:
            try:
                gh('-X', 'POST', f'repos/{REPO}/actions/workflows/{name}/dispatches', '-f', 'ref=main')
            except RuntimeError as ex:
                print('    動かせなかった：', ex)
                errs += 1
    print(f'動いていなかったもの {len(todo)}')
    return errs


if __name__ == '__main__':
    sys.exit(1 if main('--dry' in sys.argv) > 5 else 0)
