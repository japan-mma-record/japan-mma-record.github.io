"""柔術の大会のある日（土・日・祝日）の夜だけ取り込みを動かすための判定（GitHub Actions 用、Claude は使わない）。

GitHub の決まった時刻の起動は何時間も遅れることがあるので、日本時間の「今から8時間前」の日付で見る
（土曜 22:00 の起動が日曜の朝にずれても、日曜 22:00 の起動が月曜の朝にずれても、ちゃんと動く）。
結果は GITHUB_OUTPUT に run=true / run=false で書く。
"""
import datetime, os

JST = datetime.timezone(datetime.timedelta(hours=9))


def is_bjj_day(d):
    if d.weekday() >= 5:
        return True
    try:
        import jpholiday
        return bool(jpholiday.is_holiday(d))
    except Exception:
        return False


if __name__ == '__main__':
    d = (datetime.datetime.now(JST) - datetime.timedelta(hours=8)).date()
    run = is_bjj_day(d)
    print(f'{d}（{"月火水木金土日"[d.weekday()]}）: ' + ('土日・祝日なので取り込む' if run else '平日なので取り込まない'))
    out = os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out, 'a') as f:
            f.write(f'run={"true" if run else "false"}\n')
