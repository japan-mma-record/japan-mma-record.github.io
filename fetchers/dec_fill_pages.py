"""判定の試合で R・時間が空のものに、大会の出典ページ（probe-web ブランチに保存したもの）の見出しのルール（「5分2R」など）から、
最終ラウンドと終了時間を入れる訂正の行（data/fixes.tsv の形）を作る（調べもの用の手動の道具。79回目）。

使い方（リポジトリのいちばん上で）:
  git fetch origin probe-web
  python3 fetchers/dec_fill_pages.py > /tmp/new_fixes.tsv     # 中身を見てから data/fixes.tsv の終わりに足す

決まり：
- 結果ページで「第N試合 … 5分2R」のような見出しの下に「○選手（所属）」「×選手（所属）」の2行がある試合だけ。2人の組で見出しを探す（同じ選手がトーナメントで違うルールの試合をしていても取り違えない）。
- 見出しに「延長」がある試合、決まり手に「延長・負傷・テクニカル・途中・ポイント・ドクター」などがある試合、「1R3分2R2分」のようにラウンドで時間が違うルールは入れない（最終ラウンドの長さが決まらないため）。
- すでに data/fixes.tsv に同じ試合・同じ欄の訂正があるものは出さない。ラウンドが入っていて見出しのラウンド数と違う試合も出さない。
- ページは probe-web ブランチの履歴（probe/index.txt の各コミット）から探す。無い大会のページは probe/urls.txt に書いて取ってから。
"""
import re, html, csv, sys, json, subprocess, collections, os, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
BRS = ['origin/probe-web', 'origin/probe-web-b', 'origin/probe-web2', 'origin/probe-web3', 'origin/probe-web-d']   # 作業B 4回目：全部の枝を読む


def probemap():
    out = ''.join(subprocess.run(['git', 'log', '--format=C %H', '-p', br, '--', 'probe/index.txt'], capture_output=True).stdout.decode('utf-8', 'ignore') for br in BRS)
    m, c = {}, None
    for l in out.split('\n'):
        if l.startswith('C '):
            c = l[2:].strip(); continue
        mm = re.match(r'^\+(\d+) (\d+) \d+ (\S+)', l)
        if mm and mm.group(2) == '200' and mm.group(3) not in m:
            m[mm.group(3)] = (c, mm.group(1))
    return m


pm = probemap()
ev = {r['event_id']: r for r in csv.DictReader(open('data/core/events.tsv', encoding='utf-8'), delimiter='\t')}
have_fix = {(r['event_id'], r['match_no'], r['field']) for r in csv.DictReader(open('data/fixes.tsv', encoding='utf-8'), delimiter='\t')}
fx = {(e, m) for e, m, f in have_fix if f == 'time'}
B = collections.defaultdict(list)
for r in csv.DictReader(open('data/core/bouts.tsv', encoding='utf-8'), delimiter='\t'):
    B[r['event_id']].append(r)
cand = []
for eid, bl in B.items():
    if eid in ev and any(r['method'].startswith('判定') and not r['time'] for r in bl):
        us = [u for u in ev[eid]['sources'].split() if u in pm]
        if us:
            cand.append((eid, us))


def nm(s): return re.sub(r'[\s・=＝]','',s)
def page(u):
    c,n=pm[u]
    return subprocess.run(['git','show',f'{c}:probe/out/{n}.html'],capture_output=True).stdout.decode('utf-8','ignore')
def rules(x):
    x=html.unescape(re.sub(r'[ \t\u3000]+',' ',re.sub(r'<br ?/?>|</p>|</div>|</li>|</h\d>|</tr>|</td>','\n',re.sub(r'<script.*?</script>|<style.*?</style>','',x,flags=re.S|re.I))))
    x=re.sub('<[^>]+>','',x)
    lines=[l.strip() for l in x.split('\n') if l.strip()]
    RP=r'(?<![\d.．])(\d+)\s*分\s*[×xX]?\s*(\d)\s*R'
    blocks=[];cur=None;head=None;names=[];txt=[]
    def flush():
        if cur and len(names)==2: blocks.append((frozenset(names),cur,head,' '.join(txt)))
    for l in lines:
        if re.match(r'^[○〇●×◯]',l):
            m=re.match(r'^[○〇●×◯]\s*(.+?)\s*[（(]',l) or re.match(r'^[○〇●×◯]\s*([^\s（(]+(?: [^\s（(]+)?)\s*$',l)
            if m: names.append(nm(m.group(1)))
            txt.append(re.sub(r'^[○〇●×◯]\s*[^（(]*[（(][^）)]*[）)]','',l))
            continue
        r=re.findall(RP,l)
        hd=re.match(r'^\W{0,3}(第\d+試合|メインイベント|セミファイナル|オープニング|プレリミ)',l)
        if not hd and len(l)>90:
            txt.append(l); continue
        if hd or '試合' in l or 'ファイト' in l or 'FIGHT' in l.upper() or r:
            flush(); names=[]; txt=[]
            if r: cur=r[0] if len(set(r))==1 and not re.search(r'\dR\s*\d+分|[1-9]R目',l) else None
            else: cur=None
            head=l
        else:
            txt.append(l)
    flush()
    rule={}
    for k,c,h,t in blocks:
        if k in rule and rule[k][0]!=c: rule[k]=(None,None,None)
        else: rule[k]=(c,h,t)
    return rule
out=[];stat=collections.Counter()
for eid,us in cand:
    todo=[r for r in B[eid] if r['method'].startswith('判定') and not r['time'] and (eid,r['match_no']) not in fx]
    if not todo: continue
    for u in us:
        try: R=rules(page(u))
        except Exception as e: continue
        if not R: continue
        left=[]
        for r in todo:
            x=R.get(frozenset((nm(r['fighter1']),nm(r['fighter2']))))
            if not x or x[0] is None: left.append(r); stat['nomatch']+=1; continue
            (mi,rd),hd,bt=x
            mi,rd=unicodedata.normalize('NFKC',mi),unicodedata.normalize('NFKC',rd)
            # 結果の文に「反則・負傷・それまで…」や最終ラウンドでないラウンド（「4R 反則により…」）があるものは入れない
            bt=unicodedata.normalize('NFKC',bt or '')
            if re.search(r'負傷|反則|それまで|テクニカル|ドクター|延長|中断|途中|偶発|無効|ノーコンテスト',bt) or any(g!=rd for g in re.findall(r'(?<![0-9])([1-9])\s*R',bt)):
                stat['note']+=1; continue
            if '延長' in hd or re.search('ポイント|負傷|テクニカル|途中|中断|延長|ドクター|偶発',r['method']+r.get('note','')): stat['ext']+=1; continue
            if r['round'] and r['round']!=rd: stat['rdiff']+=1; continue
            mns=[b['match_no'] for b in B[eid]]
            if r['match_no'] and mns.count(r['match_no'])==1: key=r['match_no']
            else:
                key='name:'+r['fighter1']+' '+r['fighter2']
                if sum(1 for b in B[eid] if key[5:] in b['fighter1']+' '+b['fighter2'])!=1: stat['dupkey']+=1; continue
            h=re.sub(r'\s+',' ',hd)[:60]
            src=f'{u}（「{h}」。判定で最終ラウンドまで）'
            if not r['round']: out.append([eid,key,'round',rd,src])
            out.append([eid,key,'time',f'{int(mi)}:00',src]); stat['ok']+=1
        todo=left
        if not todo: break
for o in out:
    if (o[0], o[1], o[2]) not in have_fix:
        print('\t'.join(o))
print(dict(stat), file=sys.stderr)
