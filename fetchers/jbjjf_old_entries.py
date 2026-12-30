"""作業2 が保存サイトから読んだ JBJJF の 2011〜2015年のエントリーリスト（data/team/work/jbjjf_entry_readings.tsv：
event, division, name_ja, romaji, gym, source）に、大会の日付を付けて data/jbjjf_entries/entrants_old.tsv（date, name, gym, division, slug）にする。
fetchers/en_links.py が、ASJJF・SJJIF・IBJJF のローマ字の選手を日本語名につなぐときの「所属」と「帯・年齢の流れ」に使う（作業10 2026-12-30）。
日付は data/ の JBJJF の大会（events.tsv）の名前と、エントリーリストの URL の年で当てる。当たらない大会は飛ばして名前を出す。

使い方: python3 fetchers/jbjjf_old_entries.py
"""
import csv, glob, os, re, sys, unicodedata
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, 'data')

def key(s):
    s = unicodedata.normalize('NFKC', s)
    s = re.sub(r'[\s　]', '', s)
    s = s.replace('ブラジリアン', '').replace('トーナメント', '').replace('大会', '').replace('NO-GI', 'ノーギ').replace('＆シニア', '').replace('&シニア', '')
    s = s.replace('マスターズ', 'マスター').replace('選手権', '').replace('オープン', 'OP')
    s = re.sub(r'(東京|九州|関東|全日本)(OP)', r'\1柔術\2', s)
    s = re.sub(r'(北海道|東日本|西日本|中国|東北|九州|関東)$', r'\1柔術', s)
    return s.replace('柔術', '')

def main():
    ev = {}
    for p in glob.glob(os.path.join(DATA, '**', 'events.tsv'), recursive=True):
        for r in csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'):
            if r.get('promotion') == 'jbjjf' and r.get('date'):
                ev.setdefault((key(r['name']), r['date'][:4]), set()).add(r['date'])
    out, miss = [], set()
    src = os.path.join(DATA, 'team/work/jbjjf_entry_readings.tsv')
    for r in csv.DictReader(open(src, encoding='utf-8'), delimiter='\t'):
        m = re.search(r'/tournament/(\d{4})/([^/]+)/', r['source'])
        y = m.group(1) if m else ''
        ds = ev.get((key(r['event']), y)) or set()
        if len(ds) != 1:
            # 年をまたぐ大会（2012/tokyo_op2 が 2012-12-24 など）はスラッグの年の前後も見る
            ds = set().union(*[ev.get((key(r['event']), str(int(y) + d)), set()) for d in (1, -1)]) if y and not ds else ds
        if len(ds) != 1:
            miss.add((r['event'], y, len(ds)))
            continue
        out.append({'date': sorted(ds)[0], 'name': r['name_ja'].strip(), 'gym': r['gym'].strip(),
                    'division': r['division'].strip(), 'slug': (y + '/' + m.group(2)) if m else ''})
    for x in sorted(miss):
        print('日付が当たらない大会', *x, file=sys.stderr)
    with open(os.path.join(DATA, 'jbjjf_entries/entrants_old.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, ['date', 'name', 'gym', 'division', 'slug'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    print(len(out), '行')

if __name__ == '__main__':
    main()
