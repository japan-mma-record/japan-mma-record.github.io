"""ローマ字のままの柔術の選手ページと、日本語の名前のページで、同じ大会には出ていないが同じ人らしいものを出す（作業4 2026-12-21）。

bjj_romaji_pages.py は「同じ大会・同じ区分」の組だけを見る。こちらは、公式の読みが同じ日本語の名前のページがサイトに1つだけで、
同じジムがあり、帯・年齢・男女・階級の流れが続き、同じ大会に両方の名前で出ていない組を出す（_site を読むだけ。要 pykakasi）。
さらに、2年以内に帯・年齢・階級が続く入賞・試合があり（bjjsame.close）、ローマ字側の半分以上が日本語側と同じジムのものだけを「OK」にする。
使い方：build のあとに python3 fetchers/bjj_romaji_flow.py。出た行を目で見る。--add を付けると OK の行を data/bjj_same_page.tsv に足す。
"""
import contextlib,io,datetime
with contextlib.redirect_stdout(io.StringIO()):
    from bjj_romaji_pages import *
import bjjsame
SKIP={'カーロス木村','河邊順子','堀美里'}   # 同じローマ字の人が2人以上いて決められない（作業4 2026-12-21）
KJ=collections.defaultdict(set)   # 読み → 日本語の名前のページ
for i in F:
    if JP.search(F[i][0]):
        for k in R[nz(F[i][0])]: KJ[k].add(i)
BO={'白':0,'青':1,'紫':2,'茶':3,'黒':4}
def near(a,b):
    """大人で、2年以内に同じ帯か1つ上・下の帯で出ているか（bjjsame.close はキッズの色帯の分、白と青の間を離れていると見るので、ここで足す）"""
    for x in a:
        for y in b:
            p,q=C.BELT.search(x[2]),C.BELT.search(y[2])
            if p and q and p[1] in BO and q[1] in BO and not re.search('キッズ|ティーン|ピーウィー|ジュニア|ユース|ミリン|マイティ|グラップ',x[2]+y[2]) and abs(C.day(x[0])-C.day(y[0]))<=730 and abs(BO[p[1]]-BO[q[1]])<=1: return True
    return False
def rows(i): return [(i,)+(r[0],r[1],r[2],1,'',r[3]) for r in rec[i]]
out=[];why=collections.Counter()
for i,v in rec.items():
    n=F.get(i,[''])[0]
    if not n or JP.search(n) or n in old: continue
    kn=key(n)
    if len(kn)<2 or kn not in KJ: continue
    js=[j for j in KJ[kn] if rec.get(j)]
    gi={EL.canon(r[3]) for r in v}-NG
    hit=[j for j in js if gi&({EL.canon(r[3]) for r in rec[j]}-NG)]
    w='候補が2人以上' if len(js)>1 else 'ジムが重ならない' if not hit else '試合をしている' if (i,js[0]) in vs else '' if C.fits(rows(i),rows(js[0])) else '流れが合わない・同じ大会'
    if not w:
        gj={EL.canon(r[3]) for r in rec[js[0]]}
        if 2*sum(EL.canon(r[3]) in gj for r in v)<len(v): w='ほかのジムのほうが多い'
        elif not any(f([(r[0],r[1],r[2]) for r in v],[(r[0],r[1],r[2]) for r in rec[js[0]]]) for f in (bjjsame.close,near)): w='2年以内に続かない'
    why[w or 'つなげる候補']+=1
    out.append((w,n,[F[j][0] for j in js],len(v),[len(rec[j]) for j in js],sorted(v)[-1],[sorted(rec[j])[-1] for j in js],i,js))
print(dict(why))
for r in sorted(out,key=lambda r:(r[0],-r[3])): print(r[0] or 'OK',r[1],','.join(r[2]),r[3],r[4],*r[5],*[' '.join(x) for x in r[6][:3]],sep='|')
if '--add' in sys.argv:
    NM=collections.Counter(F[i][0] for i in rec if i in F)
    pg=lambda i,g: F[i][0]+('@'+g if NM[F[i][0]]>1 else '')
    with open('data/bjj_same_page.tsv','a') as f:
        for w,n,_,_,_,_,_,i,js in out:
            if w or F[js[0]][0] in SKIP: continue
            gi={EL.canon(r[3]) for r in rec[js[0]]}-NG
            c=collections.Counter(r[3] for r in rec[i] if EL.canon(r[3]) in gi); d=collections.Counter(r[3] for r in rec[js[0]] if EL.canon(r[3]) in {EL.canon(x) for x in c})
            f.write('\t'.join([pg(i,c.most_common(1)[0][0]),pg(js[0],d.most_common(1)[0][0]),'同じ人（公式の読みが同じ日本語の名前の選手がサイトに1人だけで、ジムが同じ、2年以内に帯・年齢・階級が続き、同じ大会に別々に出ていない）作業4 '+datetime.date.today().isoformat()])+'\n')
