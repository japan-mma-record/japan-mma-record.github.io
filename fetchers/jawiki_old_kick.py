"""日本語版 Wikipedia のキックボクサー・ムエタイ選手・空手家の記事から、1999年までの試合が書かれていそうな行を集める（作業I の調べもの用・手動）。

GitHub Actions（.github/workflows/enwiki_kick.yml の手動実行で ja に 1 と入れる）で動かす。
戦績表の無い記事（本文に「1990年6月30日、○○に KO 勝ち」と書いてあるもの）は sb_wiki.py では拾えないので、記事の文字をそのまま見る。
結果はサイトにもリポジトリにも入れず、ログに tar.gz の base64 で出す（取り出し方は textdump.yml と同じ。old.tsv：page, line）。
"""
import base64
import io
import re
import tarfile
import time

from enwiki_kick import api, walk

ROOTS = ['Category:キックボクサー', 'Category:日本のキックボクサー', 'Category:ムエタイ選手', 'Category:シュートボクサー', 'Category:キックボクシングの大会',
         'Category:キックボクシング団体', 'Category:キックボクシング', 'Category:ムエタイ', 'Category:日本の男子空手家', 'Category:日本の空手家']
OLD = re.compile(r'19[5-9]\d年|昭和[3-6]\d年|平成(元|[1-9]|1[01])年|19[5-9]\d[-/.|]\d')
HIT = re.compile(r'KO|判定|勝利|敗|破|対戦|王座|○|×|●|引き分け|ドロー|試合')


def texts(pages):
    pages = sorted(pages)
    for i in range(0, len(pages), 50):
        time.sleep(2)   # 続けて読むと Wikipedia から 429（読みすぎ）で断られる
        j = api('ja', action='query', prop='revisions', rvprop='content', rvslots='main', titles='|'.join(pages[i:i + 50]))
        for p in (j.get('query') or {}).get('pages', []):
            r = p.get('revisions')
            if r:
                yield p['title'], r[0]['slots']['main']['content']


def main():
    pages = walk('ja', ROOTS, 3)
    out = []
    n = 0
    for t, s in texts(pages):
        n += 1
        for m in re.split(r'\n(?!\|[^-])', s):   # 表の1行ぶん（| で続く行）はつなげておく
            m = re.sub(r'<ref[^>]*/>|<ref.*?</ref>', '', m, flags=re.S).replace('\n', ' ').replace('\t', ' ')
            if OLD.search(m) and HIT.search(m):
                out.append(t + '\t' + m[:1500])
    print('記事', n, '行', len(out))
    d = '\n'.join(out).encode('utf-8')
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:gz') as tf:
        ti = tarfile.TarInfo('old.tsv')
        ti.size = len(d)
        tf.addfile(ti, io.BytesIO(d))
    s = base64.b64encode(buf.getvalue()).decode()
    print('BEGIN')
    for i in range(0, len(s), 4000):
        print(s[i:i + 4000])
    print('END')


if __name__ == '__main__':
    main()
