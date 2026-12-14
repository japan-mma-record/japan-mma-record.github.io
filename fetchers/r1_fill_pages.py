"""時間は入っているが R が空の試合に、大会の出典ページの見出しのルールが「4分1R」のような1ラウンドだけの試合なら R に 1 を入れる
訂正の行（data/fixes.tsv の形）を作る（調べもの用の手動の道具。作業B・2026-12-14 4回目。見出しの読み方は dec_fill_pages.py と同じ）。

使い方（python3 build.py のあと）: python3 fetchers/r1_fill_pages.py > /tmp/x.tsv   # 中身を見てから data/fixes.tsv に足す
決まり：見出しが1つの「N分1R」だけで「延長」が無い試合、決まり手・結果の文に「延長」「再延長」「2R」などが無い試合だけ。
柔術・UWF 系（R の無い1本勝負）は、出典ページに「N分1R」の見出しが無いので出ない。
"""
import re, html, csv, sys, json, subprocess, collections, os, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
BRS = ['origin/probe-web', 'origin/probe-web-b', 'origin/probe-web2', 'origin/probe-web3', 'origin/probe-web-d']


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
have_fix = {(r['event_id'], r['match_no'], r['field']) for r in csv.DictReader(open('data/fixes.tsv', encoding='utf-8'), delimiter='\t')}
E = json.load(open('_site/data/events.json')); BB = json.load(open('_site/data/bouts.json'))
S = json.load(open('data/site.json')); bjj = set(S['bjj_promotions'])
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
for e in E:
    if e[2] in bjj: continue
    todo=[b for b in BB.get(e[0],[]) if b[8] and not b[7] and b[5] in (1,2,'d')]
    us=[u for u in e[5] if u in pm]
    if not todo or not us: continue
    for u in us:
        try: R=rules(page(u))
        except Exception: continue
        if not R: continue
        left=[]
        for b in todo:
            x=R.get(frozenset((nm(b[2]),nm(b[4]))))
            if not x or x[0] is None: left.append(b); stat['nomatch']+=1; continue
            (mi,rd),hd,bt=x
            rd=unicodedata.normalize('NFKC',rd); bt=unicodedata.normalize('NFKC',bt or '')
            if rd!='1' or '延長' in hd or re.search(r'延長|[2-9]\s*R',bt+' '+(b[6] or '')+' '+(b[9] or '')): stat['skip']+=1; continue
            mi=int(unicodedata.normalize('NFKC',mi)); t=b[8]
            mm=re.match(r'^(\d+):(\d\d)$',t)
            if not mm or int(mm[1])*60+int(mm[2])>mi*60: stat['tlong']+=1; continue
            key='name:'+b[2]+' '+b[4]
            if sum(1 for y in BB[e[0]] if y[2]+' '+y[4]==b[2]+' '+b[4])!=1: stat['dup']+=1; continue
            h=re.sub(r'\s+',' ',hd)[:60]
            if (e[0],key,'round') in have_fix: continue
            out.append([e[0],key,'round','1',f'{u}（「{h}」。1ラウンドだけの試合）']); stat['ok']+=1
        todo=left
        if not todo: break
for o in out: print('\t'.join(o))
print(dict(stat), file=sys.stderr)
