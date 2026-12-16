"""フルフォース オンラインショップ（shop.fullforce-pro.com）の DVD のページ → yt_lists.py の入力（作業G 12回目 2026-12-16）。
使い方：textdump.yml で「https://shop.fullforce-pro.com/?pid=番号」を取り、1つのフォルダに出す →
  python3 fetchers/dvd_lists.py 出力 フォルダ 番号=大会id[,大会id] …
商品の番号の一覧は sitemap.xml にある（?mode=srh の検索は robots.txt で断っているので使わない）。"""
import re,sys,unicodedata,glob,os
N=lambda s: unicodedata.normalize('NFKC',s)
o=[]
for a in sys.argv[3:]:
    pid,e=a.split('=')
    f=glob.glob(os.path.join(sys.argv[2],'*pid_%s.txt'%pid))[0]; t=N(open(f).read())
    t=re.sub(r'.*?(?:商品説明 )','',t,count=1,flags=re.S).split('この商品を購入する')[0]
    o.append('=%s|https://shop.fullforce-pro.com/?pid=%s|'%(e,pid)); sec='';rn=''
    for l in t.split('\n'):
        l=l.strip().replace('決 勝','決勝').replace('帯帯','帯')
        if not re.search(r'vs',l):
            m=re.match(r'^[■◆●【]?\s*(.*(?:帯|級|クラス|アドバンス|エキスパート|ノービス).{0,14})$',l)
            r=re.match(r'^[●■]?((?:準々決勝|準決勝|決勝戦?|3位決定戦|\d回戦))$',l)
            if r: rn=r[1]; continue
            if m and len(l)<60: sec=m[1].rstrip('】'); rn=''
            continue
        if re.search('不戦|クローズアウト|同門|欠場|棄権(?:に|で)より',l): continue
        l=re.sub(r'\s*※.*$','',l)
        l=re.sub(r'^\d+[:.]\s*','',l).replace('準決 勝','準決勝').replace('一回戦','1回戦').replace('二回戦','2回戦').replace('三回戦','3回戦')
        m=re.match(r'^(\S*?(?:級|クラス))\s*(準々決勝|準決勝|決勝戦?|\d回戦|3位決定戦)\s*(.+vs.+)$',l)
        if m and '帯' in m[1]: sec=m[1]; l=m[2]+' '+m[3]
        m=re.match(r'^((?:第?\d試合\s*)?(?:準々決勝|準決勝|決勝戦?|3位決定戦|[1-6]回戦|予選\S*))(?:第?\d*試合)?\s*(.*)$',l)
        if m: rn=m[1]; l=m[2]
        q=re.match(r'^(.+?)\s*vs\.?\s*(.+)$',l)
        if not q: continue
        x=[re.sub(r'\s*\(.*?\)\s*$','',z).strip() for z in q.groups()]; x=[re.sub(r'\s','',z) if re.search('[一-鿿]',z) else z for z in x]
        o.append('\t'.join([sec+'§'+rn,x[0],'',x[1],'']))
open(sys.argv[1],'w').write('\n'.join(o)+'\n'); print(len(o))
