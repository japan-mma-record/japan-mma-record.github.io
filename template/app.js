(function(){
const $ = s => document.querySelector(s);
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = n => n.toLocaleString('ja-JP');
const D = {}; let ready = false; let byFighter = null; let query = '';
const MARKS = {1989:'修斗 旗揚げ',1993:'パンクラス 旗揚げ',1997:'PRIDE.1',2001:'DEEP 旗揚げ',2015:'RIZIN 旗揚げ'};

function pl(p){ return (D.meta && D.meta.plabel[p]) || p; }
function pkey(p){ return 'p-' + p.replace(/_/g,'-'); }
function dshort(d){ return d ? d.slice(5).replace('-','.') : ''; }
function dlong(d){ if(!d) return ''; if(!/^\d{4}-\d{2}-\d{2}$/.test(d)) return /^\d{4}$/.test(d) ? `${d}年（日付不明）` : d; const [y,m,dd]=d.split('-'); const w='日月火水木金土'[new Date(+y,+m-1,+dd).getDay()]; return `${y}年${+m}月${+dd}日（${w}）`; }
function fname(id, fallback){ const f = id && D.fighters[id]; return f ? (f[0] || f[1]) : (fallback || ''); }
// 名前から選手ページへのリンク（同じ名前の選手が一人だけならその選手、見つからない・何人もいるときはその名前で検索）
let NIDX=null;
function noLink(nm){ return (D.meta&&D.meta.nolink||[]).includes(String(nm||'').trim()); }   // 選手ページを作らない選手（名前は文字だけで出す）
function nameLink(nm, cls){ nm=String(nm||''); if(!nm.trim()) return ''; cls=cls||'u'; if(noLink(nm)) return esc(nm);
  if(!NIDX){ NIDX=new Map(); for(const [id,f] of Object.entries(D.fighters)){ for(const n of [f[0],f[1]]){ if(!n) continue; const k=norm(n); if(!k) continue; const a=NIDX.get(k)||[]; if(!a.includes(id)) a.push(id); NIDX.set(k,a); } } }
  const ids=NIDX.get(norm(nm))||[], fs=ids.filter(i=>/^f/.test(i)), pick=fs.length===1?fs[0]:'';
  return pick?`<a class="${cls}" href="#f-${esc(pick)}">${esc(nm)}</a>`:`<a class="${cls}" href="?q=${encodeURIComponent(nm)}">${esc(nm)}</a>`; }
// 公式の結果がローマ字だけの入賞者・選手も、日本語の名前が分かっていれば「池田海南江（Kanae Ikeda）」と出す（作業D 2026-12-16 21回目）
const JACH=/[ぁ-んァ-ヶ一-龥]/;
function jaName(id,n){ const f=id&&D.fighters[id]; return f&&JACH.test(f[0]||'')&&!noLink(f[0])&&n&&!JACH.test(n)?f[0]:''; }
function bname(id,n){ const j=jaName(id,n); return j?`${j}（${n}）`:n; }
function flink(id, name){ if(noLink(name)) return `<span class="nb">${esc(name)}</span>`; return id && D.fighters[id] ? `<a class="u nb" href="#f-${esc(id)}">${esc(name)}</a>` : (String(name||'').trim()?`<a class="u nb" href="?q=${encodeURIComponent(name)}">${esc(name)}</a>`:''); }
// 試合の記録は分けて読む（data/b/<年>.json・data/fb/<xx>.json）。トップや一覧は data/mb.json の要点だけで出す
const MBROW = x => x ? [0,'',x[0],'',x[1],x[2],x[3],'','','',x[5],'','',x[4]] : null;
function mainBout(k){ const bs = D.bouts[k]; if(bs) return bs.length ? bs[bs.length-1] : null; const m=(D.mb||{})[k]; return m ? MBROW(m[3]) : null; }
const YLOAD = {}, FBLOAD = {};
function needYear(y){ y = String(y||'x').slice(0,4)||'x'; if(YLOAD[y]) return YLOAD[y].done ? null : YLOAD[y].p;
  const o = YLOAD[y] = {done:false}; o.p = fetch('data/b/'+y+'.json').then(r=>r.ok?r.json():{}).then(j=>{ Object.assign(D.bouts, j); o.done=true; }).catch(()=>{ o.done=true; }); return o.p; }
function fbKey(id){ let h=0; for(const c of id) h=(Math.imul(h,31)+c.charCodeAt(0))>>>0; return (h%256).toString(16).padStart(2,'0'); }
function needFighter(id){ const k=fbKey(id); if(FBLOAD[k]) return FBLOAD[k].done ? null : FBLOAD[k].p;
  const o = FBLOAD[k] = {done:false, d:{}}; o.p = fetch('data/fb/'+k+'.json').then(r=>r.ok?r.json():{}).then(j=>{ o.d=j; o.done=true; }).catch(()=>{ o.done=true; }); return o.p; }
function waitThen(p){ const h=location.hash; p.then(()=>{ if(location.hash===h) route(); }); return `<main class="wrap"><p class="loading">記録を読み込んでいます…</p></main>`; }
function winnerLine(b){
  if(!b) return '';
  const u = b[10]===1 ? note(b) : '';
  if(b[5]===1 || b[5]===2){ const w = b[5]===1 ? [b[1],b[2]] : [b[3],b[4]], l = b[5]===1 ? [b[3],b[4]] : [b[1],b[2]];
    return `<span class="win">WIN</span><strong>${esc(w[1])}</strong><span class="def">　def.　</span>${esc(l[1])}${u}`; }
  const t = b[5]==='d' ? '引き分け' : b[5]==='nc' ? '無効試合' : '勝敗不明';
  return `${esc(b[2])}<span class="def">　vs　</span>${esc(b[4])}<span class="def">　${t}</span>${u}`;
}
function loadPodium(k){ if(!(D.meta.pd||[]).includes(k)) return;
  fetch('pd/'+encodeURIComponent(k)+'.json').then(r=>r.ok?r.json():null).then(ps=>{ const b=document.getElementById('pdbox'); if(!ps||!b) return;
    const PL={'1':'優勝','2':'準優勝','3':'3位'};
    b.innerHTML=`<h2 class="sec">入賞者</h2><div class="tbl"><table><thead><tr><th>階級</th><th>順位</th><th>選手</th><th>所属</th></tr></thead><tbody>${ps.map(p=>`<tr><td>${esc(p[0])}</td><td>${PL[p[1]]||esc(p[1])}</td><td>${flink(p[5],bname(p[5],p[2]))}</td><td>${esc(p[3])}</td></tr>`).join('')}</tbody></table></div>`; }); }
function teamTbl(k){ const ts=(D.meta.teams||{})[k]; if(!ts||!ts.length) return '';
  return `<h2 class="sec">出場チーム</h2><div class="tbl"><table><thead><tr><th>チーム</th><th>メンバー</th><th>成績</th></tr></thead><tbody>${ts.map(t=>`<tr><td>${esc(t[0])}</td><td>${esc(t[1])}</td><td>${esc(t[2])}</td></tr>`).join('')}</tbody></table></div>`; }
function mainCard(e){ if((D.meta.bjj||[]).includes(e[2])||((D.meta.teams||{})[e[0]]||[]).length) return '';
  const mm=(D.mb||{})[e[0]]; if(!mm||!mm[0]) return '';
  const m=MBROW(mm[0]), se=MBROW(mm[1]), t=MBROW(mm[2]);
  const one=b=>{ let A=b[2],B=b[4]; if(b[5]===2)[A,B]=[B,A]; return `${esc(A)} ${b[5]===1||b[5]===2?'def.':'vs'} ${esc(B)}${b[13]?`（${esc(b[13])}）`:''}`; };
  return `<span class="mc">メイン：${one(m)}${se?`<br>セミ：${one(se)}`:''}${t?`<br>${one(t)}`:''}</span>`; }
function vshort(v){ return (v||'').replace(/\s*[（(][^（）()]*[）)]\s*$/,'').replace(/^(?:東京都|北海道|(?:京都|大阪)府|.{2,3}県)\s*[・･]?\s*/,'').trim(); }
function evn(e){ const n=e[3]||'', v=vshort(e[4]); if(!v||(D.meta.world||[]).includes(e[2])||(D.meta.grappling||[]).includes(e[2])) return n;
  if(n.includes(v)||/[（(][^（）()]*[）)]$/.test(n)&&v.slice(0,2)&&n.includes(v.slice(0,2))) return n; return `${n}（${v}）`; }
function jpn(e){ if((D.meta.bjj||[]).includes(e[2])||!(e[7]&&e[7].length)) return ''; const a=e[7]; return `<span class="jp">（${a.slice(0,6).map(esc).join('、')}${a.length>6?`ほか${a.length-6}人`:''}）</span>`; }
function ttag(b){ return b[13] ? `<span class="ttl">${esc(b[13])}</span>${b[14]?`<span class="tnote">${esc(b[14])}</span>`:''}` : ''; }
function note(b){ return b[10]===1 ? '<span class="unc">未確定</span>' : b[10] ? `<span class="bnote">${esc(b[10])}</span>` : ''; }   // 試合の注記（data/fixes.tsv の public_note）
function rtag(b,e){ const ama=e&&(D.meta.amateur||[]).includes(e[2]); return ((b[11]||ama) && !(e&&[...(D.meta.standup||[]),...(D.meta.grappling||[])].includes(e[2])) ? `<span class="unc">${esc(b[11]||'アマチュア')}・戦績に数えない</span>` : '') + (b[12] ? ` <a class="vid" href="${esc(b[12])}" target="_blank" rel="noopener">▶ 公式動画</a>` : ''); }
function rt(b){ const r = b[7] ? (/R$/i.test(b[7]) ? b[7] : b[7]+'R') : ''; return [r, b[8]].filter(Boolean).join(' '); }

function fighterList(id){ const o=FBLOAD[fbKey(id)]; const L=(o&&o.d[id])||[]; const en=EVIDX();
  return L.map(([eid,i,side,b])=>{ const e=en[eid]; return e&&b?[e,b,side]:null; }).filter(Boolean); }
let EVI=null; function EVIDX(){ if(!EVI){ EVI={}; for(const e of D.events) EVI[e[0]]=e; } return EVI; }
function buildIndex(){
  if(byFighter) return;
  byFighter = {};
  for(const e of D.events){ const bs = D.bouts[e[0]] || []; bs.forEach((b,i)=>{
    if(b[1]) (byFighter[b[1]] = byFighter[b[1]] || []).push([e,b,1]);
    if(b[3]) (byFighter[b[3]] = byFighter[b[3]] || []).push([e,b,2]);
    (b[18]||[]).forEach(t=>{ if(t && t!==b[1]) (byFighter[t] = byFighter[t] || []).push([e,b,1]); });   // タッグの試合は組んだ選手それぞれにも
    (b[19]||[]).forEach(t=>{ if(t && t!==b[3]) (byFighter[t] = byFighter[t] || []).push([e,b,2]); });
  }); }
}

/* 競技の切り替え（管理者の指示 2026-12-17：団体が増えてトップと団体のページが見にくい）。トップと団体のページで、選んだ競技のものだけを出す */
const GEN=[['mma','MMA'],['bjj','柔術'],['kick','キック'],['box','ボクシング'],['karate','空手'],['ama','アマチュア']];
const GKEY='jfr-genre'; let gNow='mma'; try { const g=localStorage.getItem(GKEY); if(GEN.some(x=>x[0]===g)) gNow=g; } catch(e) {}
// トップに出す8団体。ここに無い団体は「全〇団体」から
const GTOP={ mma:['rizin','shooto','deep','pancrase','deep_jewels','grachan','ufc','one'], kick:['k1','krush','rise','knockout','shoot_boxing','njkf','new_japan_kickboxing','nkb'],
  bjj:['jbjjf','ibjjf','asjjf','sjjjf','jjfj','adcc','quintet','paraestra'], box:['boxing_world','boxing_opbf','boxing_japan','boxing_shinjinou'], karate:['kyokushin','shinkyokushin','kyokushinkan','daidojuku','seidokaikan','towa_cup'],
  ama:['shooto_ama','deep_ama','jmmaf','shinkarate','k1_ama','rise_ama','shoot_boxing_ama','next_level_kick'] };
let GMAP=null;
function genre(k){ if(!GMAP){ GMAP=new Map(); const put=(a,g)=>(a||[]).forEach(x=>GMAP.set(x,g)); put(D.meta.standup,'kick'); put(D.meta.grappling,'bjj'); put(D.meta.bjj,'bjj'); put(D.meta.amateur,'ama'); put(['boxing_world','boxing_japan','boxing_opbf','boxing_shinjinou'],'box'); put(KARATE,'karate'); } return GMAP.get(k)||'mma'; }
function gname(g){ return GEN.find(x=>x[0]===g)[1]; }
function gchips(){ return `<div class="gch" role="group" aria-label="競技の切り替え">${GEN.map(([k,n])=>`<button type="button" data-g="${k}" aria-pressed="${k===gNow}">${n}</button>`).join('')}</div>`; }
/* ---------- 画面 ---------- */
function topGantt(){ const y0=1989, y1=new Date().getFullYear(), span1=y1+1, by=Object.fromEntries(promoStats().map(p=>[p.k,p]));
  return GTOP[gNow].filter(k=>by[k]).map(k=>by[k]).sort((a,b)=>a.a-b.a||b.n-a.n).map(p=>{ const on = p.b>=y1-1; const L=(Math.max(p.a,y0)-y0)/(span1-y0)*100, W=(p.b+1-Math.max(p.a,y0))/(span1-y0)*100;
    return `<a class="g row" href="#${pkey(p.k)}"><span class="n">${esc(pls(p.k))}</span><span class="t"><span class="${on?'on':''}" style="left:${L.toFixed(2)}%;width:${W.toFixed(2)}%"></span></span><span class="c">${p.a}–${on?'':p.b}　${fmt(p.n)}大会</span></a>`; }).join(''); }
function pls(k){ return pl(k).replace(/（.*）$/,''); }   // 団体名の後ろの説明の（ ）を外した短い名前
function topGenre(){
  const today = new Date().toISOString().slice(0,10);
  const latest = D.events.filter(e => e[1] <= today && genre(e[2])===gNow).slice(-8).reverse();
  const all = promoStats().filter(p=>genre(p.k)===gNow), by = Object.fromEntries(all.map(p=>[p.k,p]));
  return `<section class="sec"><div class="sh"><h2>最新の結果</h2><a class="aside lnk" href="#events">すべての大会 →</a></div>
      ${latest.map(e=>{ const bj=(D.meta.bjj||[]).includes(e[2]); const b=bj?null:mainBout(e[0]); return `<a class="res row" href="#e-${esc(e[0])}"><span class="dt">${esc(e[1].replace(/-/g,'.'))}</span><span class="ev"><small>${esc(pl(e[2]))}</small><b>${esc(evn(e))}</b></span><span class="mb">${bj?'':winnerLine(b)}</span><span class="mt">${esc(b?[b[6],rt(b)].filter(Boolean).join(' '):'')}</span></a>`; }).join('')}
    </section>
    <section class="sec"><div class="sh"><h2>${gname(gNow)}の団体</h2><a class="aside lnk" href="#promotions">全${all.length}団体 →</a></div>
      <div class="pt">${GTOP[gNow].filter(k=>by[k]).map(k=>`<a href="#${pkey(k)}"><b>${esc(pls(k))}</b><span>${fmt(by[k].n)}大会</span></a>`).join('')}</div></section>
    ${onThisDay()}`;
}
function vTop(){
  const today = new Date().toISOString().slice(0,10);
  const past = D.events.filter(e => e[1] <= today);
  const nb = D.events.reduce((s,e)=>s+e[6],0);
  const yrs = {}; D.events.forEach(e=>{ const y=+e[1].slice(0,4); yrs[y]=(yrs[y]||0)+1; });
  const y0 = 1989, y1 = new Date().getFullYear(); const max = Math.max(...Object.values(yrs));
  let bars='', lbl='';
  for(let y=y0;y<=y1;y++){ const c=yrs[y]||0, h=Math.round(c/max*100), mk=MARKS[y];
    bars += `<div class="c${mk?' mk':''}"><div class="b" style="height:${h}%"></div>${mk?`<span class="lab" style="bottom:calc(${h}% + 10px)">${esc(mk)}</span>`:''}<span class="tip">${y}年 ${c}大会</span></div>`;
    lbl += `<span style="visibility:${(y%5===0||y===y0||y===y1)?'visible':'hidden'}">${y}</span>`; }
  const span1 = y1+1;
  const ticks = [1989,1995,2000,2005,2010,2015,2020,y1].map(y=>{ const L=((y===y1?y+1:y)-y0)/(span1-y0)*100; const tx = y===y0?'0':y===y1?'-100%':'-50%';
    return `<span style="left:${L.toFixed(2)}%;transform:translateX(${tx})">${y}</span>`; }).join('');
  const up = D.upcoming.filter(u=>u.d>=today);
  const nf = up.find(u=>u.m);
  const upc = up.filter(u=>u!==nf&&u.g!=='bjj').slice(0,4);
  return `
  <section class="hero"><p class="bgnum" aria-hidden="true">1989—${y1}</p><div class="wrap">
    <p class="eyebrow">EVERY FIGHT SINCE 1989</p>
    <h1>日本の格闘技、<br><em>全試合。</em></h1>
    <p class="lead">総合格闘技・柔術・グラップリング・キックボクシング。修斗の旗揚げから今週末の大会まで、勝敗・決まり手・時間を、公式記録と当時の報道で確かめ、出典つきで一試合ずつ残しています。</p>
    <form class="bigsearch" id="bform" role="search"><label for="bq" style="position:absolute;left:-9999px">選手名・大会名で検索</label>
      <input id="bq" type="search" placeholder="選手名・大会名で検索　例：桜庭和志、PRIDE.1" autocomplete="off"><button type="submit">検索</button></form>
    <div class="stats">
      <div><p class="v">${fmt(D.events.length)}</p><p class="l">興行</p></div>
      <div><p class="v">${fmt(nb)}</p><p class="l">試合</p></div>
      <div><p class="v">${fmt(Object.keys(D.fighters).length)}</p><p class="l">選手</p></div>
    </div></div></section>
  ${nf ? `<section class="band"><div class="wrap">
    <div class="nf-head"><p class="nf-tag"><span class="live"></span>NEXT FIGHT</p><p style="color:var(--fg2);font-size:14px">${esc(dlong(nf.d))}　${esc(nf.n)}　${esc(nf.v)}${(nf.tv||[]).length?'　配信・放送：'+nf.tv.map(t=>`<a class="u" href="${esc(t.u)}" target="_blank" rel="noopener">${esc(t.n)}</a>`).join('・'):''}</p></div>
    ${nf.m.l?`<p class="nf-title">${esc(nf.m.l)}</p>`:''}
    <div class="vs"><div class="s"><p class="nm">${nameLink(nf.m.f1,"nb")}</p><p class="gy">${esc(nf.m.g1)}</p></div><p class="x">VS</p><div class="s"><p class="nm">${nameLink(nf.m.f2,"nb")}</p><p class="gy">${esc(nf.m.g2)}</p></div></div>
    ${upc.length?`<div class="cards">${upc.map(u=>`<a href="#upcoming"><p class="d">${esc(dshort(u.d))}</p><p class="n">${esc(u.n)}</p><p class="m">${u.m?esc(u.m.f1+' vs '+u.m.f2):esc(u.v)}</p></a>`).join('')}</div>`:''}
  </div></section>`:''}
  <main class="wrap">
    ${gchips()}
    <div id="gtop">${topGenre()}</div>
    <section class="sec"><div class="sh"><h2>${y1-y0+1}年の歩み</h2><span class="aside" style="font-weight:500">年ごとの大会数</span></div>
      <div class="chart"><div class="in"><div class="bars">${bars}</div><div class="yrs">${lbl}</div></div></div></section>
    <section class="sec"><div class="sh"><h2>団体の系譜</h2><a class="aside lnk" href="#promotions">すべての団体 →</a></div>
      <div class="gantt"><div class="in"><div id="ggantt">${topGantt()}</div><div class="axis"><span style="width:128px"></span><span class="t">${ticks}</span><span style="width:170px"></span></div></div></div></section>
  </main>`;
}
/* 何年前の今日の大会（MMA・キック・柔術などジャンルを問わず全部。日付は見ている人のパソコン・スマホの日付） */
function onThisDay(){
  const now = new Date(), y = now.getFullYear(), md = String(now.getMonth()+1).padStart(2,'0')+'-'+String(now.getDate()).padStart(2,'0');
  const list = D.events.filter(e => /^\d{4}-\d{2}-\d{2}$/.test(e[1]) && e[1].slice(5)===md && +e[1].slice(0,4) < y)   // ジャンルを問わず全部まとめて出す（ユーザーの指示 2026-12-26）
    .sort((a,b) => b[1].localeCompare(a[1]) || (b[6]-a[6]));
  if(!list.length) return '';
  const row = e => { const b = (D.meta.bjj||[]).includes(e[2]) ? null : mainBout(e[0]); const ago = y - +e[1].slice(0,4);
    return `<a class="res row" href="#e-${esc(e[0])}"><span class="dt">${ago}年前<br><small style="font-size:12px;color:var(--fg3)">${esc(e[1].slice(0,4))}年</small></span><span class="ev"><small>${esc(pl(e[2]))}</small><b>${esc(evn(e))}</b></span><span class="mb">${winnerLine(b)}</span><span class="mt">${esc(b?[b[6],rt(b)].filter(Boolean).join(' '):'')}</span></a>`; };
  const N = 8, first = list.slice(0,N), rest = list.slice(N);
  return `<section class="sec"><div class="sh"><h2>あの日の大会　<span style="font-size:.7em;font-weight:500">${now.getMonth()+1}月${now.getDate()}日</span></h2><span class="aside" style="font-weight:500">${list.length}大会</span></div>
    ${first.map(row).join('')}
    ${rest.length ? `<details><summary class="lnk" style="cursor:pointer;padding:12px 0">ほかの${rest.length}大会を見る</summary>${rest.map(row).join('')}</details>` : ''}
  </section>`;
}
function promoStats(){
  const today=new Date().toISOString().slice(0,10);
  const m = {}; D.events.forEach(e=>{ const p=m[e[2]]||(m[e[2]]={k:e[2],n:0,b:0,a:9999,z:0,last:''}); p.n++; p.b+=0; const y=+e[1].slice(0,4); p.a=Math.min(p.a,y); p.z=Math.max(p.z,y); p.bo=(p.bo||0)+e[6]; if(e[1]<=today && e[1]>p.last) p.last=e[1]; });
  // 今後の予定に大会がある団体は、まだ大会を開いていなくても活動中とみなす
  (D.upcoming||[]).forEach(u=>{ const k=Object.keys(m).find(k=>pl(k)===u.p); if(k) m[k].next=u.d; });
  return Object.values(m).map(p=>({k:p.k,n:p.n,a:p.a,b:p.z,bo:p.bo,last:p.last,next:p.next}));
}
/* 柔術の大会：トーナメント（カテゴリー・階級）ごとにまとめて見せる */
const BELTS=['白','灰','黄','オレンジ','緑','青','紫','茶','黒'];
const WTS=['ルースター','ライトフェザー','フェザー','ライト','ミドル','ミディアムヘビー','ヘビー','スーパーヘビー','ウルトラヘビー','オープンクラス ライト','オープンクラス ヘビー','オープンクラス','オープン','無差別','アブソルート'];
function bjjSplit(s){ s=(s||'').trim(); const ws=[...WTS,...Object.keys(WALIAS)].sort((a,b)=>b.length-a.length); const m=s.match(new RegExp('^(.*?)((?:'+ws.join('|')+')(?:級)?)$')); return m?[m[1].trim(),m[2]]:[s,'']; }
function bjjKey(cat,w){ return (cat+' '+w).trim(); }
// 英語・ポルトガル語の区分名（IBJJF・ASJJF など）を JBJJF と同じ日本語の書き方に直す。どの団体の大会も同じ並び順・同じ帯の絞り込みにするため
const EBELT=[['白',/\b(white|branca)\b/i],['灰',/\b(gr[ae]y|cinza)\b/i],['黄',/\b(yellow|amarela)\b/i],['オレンジ',/\b(orange|laranja)\b/i],['緑',/\b(green|verde)\b/i],['青',/\b(blue|azul)\b/i],['紫',/\b(purple|roxa)\b/i],['茶',/\b(brown|marrom)\b/i],['黒',/\b(black|preta)\b/i]];
const EWT=[['オープンクラス ライト',/\b(?:open|absolut[eo])\b(?:\s*(?:class|weight))?\s*light\b/i],['オープンクラス ヘビー',/\b(?:open|absolut[eo])\b(?:\s*(?:class|weight))?\s*heavy\b/i],['ライトフェザー級',/light[\s-]*feather|pluma|super[\s-]*feather/i],['ミディアムヘビー級',/medium[\s-]*heavy|meio[\s-]*pesado/i],['スーパーヘビー級',/super[\s-]*heavy|super[\s-]*pesado/i],['ウルトラヘビー級',/ultra[\s-]*heavy|pesad[ií]ssimo/i],['オープンクラス',/open|absolut/i],['ルースター級',/rooster|\bgalo\b/i],['フェザー級',/feather|\bpena\b/i],['ライト級',/\blight\b|\bleve\b/i],['ミドル級',/middle|m[eé]dio/i],['ヘビー級',/heavy|pesado/i]];
const MAGE={30:1,35:2,36:2,40:3,41:3,45:4,46:4,50:5,51:5,55:6,56:6,60:7,61:7};
function divJa(raw){ const [c,w,kg]=divNorm(raw); return (c+(w?' '+w:'')+(kg?'（'+kg+'）':'')).trim()||String(raw||''); }
function divNorm(raw){ let s=String(raw||'').trim(); if(!s) return ['','',''];
  if(/[ぁ-んァ-ヶ一-龥]/.test(s)) { const kg=(s.match(/[（(]([^）)]*(?:kg|lb)[^）)]*)[）)]/i)||[])[1]||''; const [c,w]=bjjSplit(s.replace(/（[^）]*）|\([^)]*\)/g,'').trim()); return [c,w,kg]; }
  const kg=(s.match(/\(([^)]*(?:kg|lb)[^)]*)\)/i)||[])[1]||''; s=s.replace(/\([^)]*\)/g,' ');
  const fem=/\b(female|feminino|women)\b/i.test(s);
  const belt=(EBELT.find(([,r])=>r.test(s))||[''])[0];
  const wt=(EWT.find(([,r])=>r.test(s))||[''])[0];
  let age='';
  let m;
  if((m=s.match(/\bmaster\s*(\d+)/i))) age='マスター'+(MAGE[+m[1]]||+m[1]);
  else if(/\bmaster\b/i.test(s)) age='マスター';
  else if((m=s.match(/\bsenior\s*(\d+)/i))) age='シニア'+m[1];
  else if((m=s.match(/\bjuvenil(?:e)?\s*(\d)?/i))) age='ジュブナイル'+(m[1]||'');
  else if(/\b(adult|adulto)\b/i.test(s)) age='アダルト';
  else if((m=s.match(/\bteen\s*(\d)?/i))) age='ティーン'+(m[1]||'');
  else if((m=s.match(/\bjunior\s*(\d)?/i))) age='ジュニア'+(m[1]||'');
  else if((m=s.match(/\bpee[\s-]*wee\s*(\d)?/i))) age='ピーウィー'+(m[1]||'');
  else if((m=s.match(/\b(infant|kids?|mirim|infantil)\s*(\d)?/i))) age='キッズ'+(m[2]||'');
  if(!belt&&!wt&&!age) return [s.trim(),'',kg];
  return [(fem?'女子':'')+age+(belt?belt+'帯':''), wt, kg]; }
const AGES=['トドラー','キンダーガーテン','キッズ','マイティーマイト','ピーウィー','ユース','プレティーン','ジュニアティーン','ジュニア','ティーン','ジュベニウ','ジュブナイル','アダルト','マスター','シニア'];
const WALIAS={'ガロ':'ルースター','プルーマ':'ライトフェザー','ペナ':'フェザー','レーヴィ':'ライト','レービ':'ライト','メジオ':'ミドル','メイオペサード':'ミディアムヘビー','ペサード':'ヘビー','スーペルペサード':'スーパーヘビー','ペサディシモ':'ウルトラヘビー','アブソルート':'オープンクラス','無差別':'オープンクラス','オープン':'オープンクラス'};
function bjjOrd(cat,w){ const bi=BELTS.findIndex(x=>cat.includes(x+'帯')||cat.includes(x+'/')); let w2=w.replace(/級$/,''); for(const [a,b] of Object.entries(WALIAS)) if(w2.startsWith(a)&&!WTS.some(x=>w2.startsWith(x)&&x.length>a.length)) { w2=b; break; }
  const wi=WTS.findIndex(x=>w2.startsWith(x)); const ai=AGES.findIndex(x=>cat.includes(x)); const an=+((cat.match(/(?:マスター|シニア|ジュブナイル|ジュベニウ|ティーン|ジュニア|ピーウィー|キッズ)(\d)/)||[])[1]||0);
  // 並び順：男子の全区分のあとに女子 → 年代の若い順 → 白帯から黒帯 → 階級の軽い順（年代が書かれていない昔の大会はアダルトとして並べる）
  return [/女子|女性|ウィメン/.test(cat)?1:0, ai<0?AGES.indexOf('アダルト'):ai, an, bi<0?99:bi, wi<0?99:wi, cat]; }
function cmpArr(a,b){ for(let i=0;i<a.length;i++){ if(a[i]<b[i]) return -1; if(a[i]>b[i]) return 1; } return 0; }
function bjjView(k){
  const box=document.getElementById('bjjbox'); if(!box) return;
  const bs=D.bouts[k]||[];
  const go=ps=>{
    const div=new Map(); const known=new Set();
    const get=(cat,w)=>{ const key=bjjKey(cat,w); if(!div.has(key)) div.set(key,{cat,w,pd:[],bo:[]}); return div.get(key); };
    bs.forEach(b=>{ const raw=(b[9]||'').split('・')[0]; const [cat,w,kg]=divNorm(raw); const d=get(cat,w); if(kg&&!d.kg) d.kg=kg; d.bo.push(b); });
    (ps||[]).forEach(p=>{ const [cat,w,kg]=divNorm(p[0]); const d=get(cat,w); if(kg&&!d.kg) d.kg=kg; d.pd.push(p); });
    const list=[...div.values()].sort((a,b)=>cmpArr(bjjOrd(a.cat,a.w),bjjOrd(b.cat,b.w)));
    const belts=[...new Set(list.map(d=>{const x=BELTS.find(x=>d.cat.includes(x+'帯')||d.cat.includes(x+'/'));return x||'その他';}))].sort((a,b)=>(BELTS.indexOf(a)<0?99:BELTS.indexOf(a))-(BELTS.indexOf(b)<0?99:BELTS.indexOf(b)));
    const PL={'1':'優勝','2':'準優勝','3':'3位'};
    const card=d=>{ const b=BELTS.find(x=>d.cat.includes(x+'帯')||d.cat.includes(x+'/'))||'その他';
      const top=d.pd.filter(p=>p[1]==='1').map(p=>jaName(p[5],p[2])||p[2]).join('・');
      const pod=d.pd.length?`<ol class="pod">${d.pd.map(p=>`<li><span class="pl p${esc(p[1])}">${PL[p[1]]||esc(p[1])}</span>${flink(p[5],bname(p[5],p[2]))}<span class="tm">${esc(p[3]||'')}</span></li>`).join('')}</ol>`:'';
      const mk=x=>{const m=(x[15]||'').match(/MAT(\d+)-(\d+)/);return m?[+m[1],+m[2]]:[99,x[0]||0];}; d.bo.sort((a,b)=>cmpArr(mk(a),mk(b)));
      const bo=d.bo.length?`<ul class="bres">${d.bo.map(x=>{ let A=[x[1],x[2]],B=[x[3],x[4]]; if(x[5]===2)[A,B]=[B,A]; const dec=(x[5]===1||x[5]===2);
        const ml=(x[15]||'').split('・'); return `<li>${ml[0]?`<span class="mn">${esc(ml[0])}</span>`:''}${dec?'<span class="rs w">WIN</span> ':''}${flink(A[0],bname(A[0],A[1]))} <span class="def">${dec?'def.':'vs'}</span> ${flink(B[0],bname(B[0],B[1]))}${x[6]?`<span class="bm">${esc(x[6])}</span>`:''}${ml[1]?`<span class="bm">${esc(ml[1])}</span>`:''}</li>`; }).join('')}</ul>`:'';
      const names=[...d.pd.map(p=>bname(p[5],p[2])+' '+(p[3]||'')),...d.bo.map(x=>bname(x[1],x[2])+' '+bname(x[3],x[4]))].join(' ');
      return `<details class="div" data-belt="${esc(b)}" data-q="${esc((d.cat+' '+d.w+' '+names).toLowerCase())}"><summary><span class="dn">${esc(d.cat)} <b>${esc(d.w)}</b>${d.kg?`<small>（${esc(d.kg)}）</small>`:''}</span><span class="dm">${top?'優勝 '+esc(top):''}${d.bo.length?`　${d.bo.length}試合`:''}</span></summary>${pod}${bo}</details>`; };
    box.innerHTML=`<h2 class="sec">トーナメント（${list.length}）</h2>
      <div class="bjjf"><input type="search" id="bjjq" placeholder="選手名・所属・階級で探す" aria-label="選手名・所属・階級で探す">
      <div class="chips" id="bjjb"><button type="button" data-b="" aria-pressed="true">すべての帯</button>${belts.map(b=>`<button type="button" data-b="${esc(b)}" aria-pressed="false">${esc(b)}${b==='その他'?'':'帯'}</button>`).join('')}</div>
      <button type="button" class="lnk" id="bjjall">すべて開く</button></div>
      <div id="bjjlist">${list.map(card).join('')}</div>`;
    let fb='';
    const apply=()=>{ const q=(document.getElementById('bjjq').value||'').trim().toLowerCase();
      document.querySelectorAll('#bjjlist details').forEach(el=>{ const ok=(!fb||el.dataset.belt===fb)&&(!q||el.dataset.q.includes(q)); el.hidden=!ok; if(q&&ok) el.open=true; }); };
    document.getElementById('bjjq').addEventListener('input',apply);
    document.getElementById('bjjb').addEventListener('click',ev=>{ const t=ev.target.closest('button'); if(!t) return; fb=t.dataset.b; document.querySelectorAll('#bjjb button').forEach(x=>x.setAttribute('aria-pressed',String(x===t))); apply(); });
    document.getElementById('bjjall').addEventListener('click',ev=>{ const els=[...document.querySelectorAll('#bjjlist details:not([hidden])')]; const open=!els.every(x=>x.open); els.forEach(x=>x.open=open); ev.target.textContent=open?'すべて閉じる':'すべて開く'; });
  };
  if((D.meta.pd||[]).includes(k)) fetch('pd/'+encodeURIComponent(k)+'.json').then(r=>r.ok?r.json():null).then(go).catch(()=>go(null)); else go(null);
}
/* 団体戦（QUINTETなど）：チームごとの対戦にまとめ、勝ち抜きの流れが見えるようにする */
const POS=['先鋒','次鋒','中堅','副将','大将','補欠'];
function qn(s){ return (s||'').replace(/[\s　・･“”"'’]/g,'').toLowerCase(); }
function teamView(k){
  const ts=(D.meta.teams||{})[k]; if(!ts||!ts.length) return '';
  const bs=D.bouts[k]||[];
  const teams=ts.map(t=>{ const raw=(t[1]||'').replace(/（[^）]*オーダー[^）]*）/g,''); const mem=[]; const re=new RegExp('('+POS.join('|')+')','g'); const parts=raw.split(re); for(let i=1;i<parts.length;i+=2){ const n=(parts[i+1]||'').replace(/^[・\s]+|[・\s]+$/g,''); if(n) mem.push([parts[i],n]); } return {name:t[0],res:t[2]||'',mem}; });
  const who=new Map(); teams.forEach((t,i)=>t.mem.forEach(m=>who.set(qn(m[1]),i)));
  const tOf=n=>{ const q=qn(n); if(who.has(q)) return who.get(q); for(const [key,i] of who){ if(key.length>2&&(q.includes(key)||key.includes(q))) return i; } return -1; };
  const indiv=[], groups=[];
  bs.forEach(b=>{ if(/個人戦|ワンマッチ|スーパーファイト/.test(b[9]||'')){ indiv.push(b); return; }
    let a=tOf(b[2]), c=tOf(b[4]); const g=groups[groups.length-1];
    if(g&&((a<0&&c<0)||((a<0||g.t.includes(a))&&(c<0||g.t.includes(c))))){ g.b.push(b); return; }
    if(a<0||c<0||a===c){ if(g){ g.b.push(b); return; } }
    groups.push({t:[a,c],b:[b]}); });
  const n=groups.length, stage=i=> n===3?(i<2?'1回戦':'決勝'): n===7?(i<4?'1回戦':i<6?'準決勝':'決勝'): n===1?'決勝':`第${i+1}試合`;
  const ord=['優勝','準優勝','3位','1回戦敗退'];
  const rank=t=>{const i=ord.findIndex(x=>t.res.startsWith(x)); return i<0?9:i;};
  const tcards=teams.slice().sort((a,b)=>rank(a)-rank(b)).map(t=>`<div class="tcard"><p class="tn"><b>${esc(t.name)}</b>${t.res?`<span class="tr r${rank(t)}">${esc(t.res)}</span>`:''}</p><ol>${t.mem.map(m=>`<li><span class="ps">${esc(m[0])}</span>${esc(m[1])}</li>`).join('')}</ol></div>`).join('');
  const side=(b,ti)=>{ const a=tOf(b[2]); return (a===ti||(a<0&&tOf(b[4])!==ti))?1:2; };
  const gtbl=(g,i)=>{ const [L,R]=g.t; const LN=teams[L]?teams[L].name:'', RN=teams[R]?teams[R].name:'';
    const last=g.b[g.b.length-1]; let win='';
    if(last&&(last[5]===1||last[5]===2)){ const ws=last[5]===1?tOf(last[2]):tOf(last[4]); if(ws>=0) win=teams[ws].name; }
    if(!win){ const st=stage(i); const adv=[L,R].filter(x=>teams[x]&&(st==='決勝'?/^優勝/.test(teams[x].res):!/敗退/.test(teams[x].res))); if(adv.length===1) win=teams[adv[0]].name; }
    const rows=g.b.map((b,j)=>{ const s1=side(b,L); const lf=s1===1?[b[1],b[2]]:[b[3],b[4]], rf=s1===1?[b[3],b[4]]:[b[1],b[2]]; const lw=(b[5]===1&&s1===1)||(b[5]===2&&s1===2), rw=(b[5]===1&&s1===2)||(b[5]===2&&s1===1);
      const mk=w=>w?'<span class="rs w">勝</span>':(b[5]==='d'?'<span class="rs o">分</span>':(b[5]===1||b[5]===2)?'<span class="rs l">負</span>':'');
      return `<tr><td class="num">${j+1}</td><td class="ql">${flink(lf[0],lf[1])} ${mk(lw)}</td><td class="qm">${esc(b[6]||'')}${b[8]?`<br><small>${esc(b[8])}</small>`:''}</td><td class="qr">${mk(rw)} ${flink(rf[0],rf[1])}</td></tr>`; }).join('');
    return `<div class="qmatch"><p class="qh"><span class="qs">${esc(stage(i))}</span><b>${esc(LN)}</b> <span class="def">vs</span> <b>${esc(RN)}</b>${win?`<span class="qw">${stage(i)==='決勝'?'優勝':'勝ち上がり'}：${esc(win)}</span>`:''}</p>
      <div class="tbl"><table><thead><tr><th class="num">#</th><th class="ql">${esc(LN)}</th><th class="qm">決まり手・時間</th><th class="qr">${esc(RN)}</th></tr></thead><tbody>${rows}</tbody></table></div></div>`; };
  const ind=indiv.length?`<h2 class="sec">個人戦・ワンマッチ</h2><div class="tbl"><table><thead><tr><th>勝者</th><th>相手</th><th>決まり手</th><th class="num">時間</th></tr></thead><tbody>${indiv.map(b=>{ let A=[b[1],b[2]],B=[b[3],b[4]]; if(b[5]===2)[A,B]=[B,A]; return `<tr><td>${flink(A[0],A[1])}${b[5]==='d'?' <span class="def">vs</span>':''}</td><td>${flink(B[0],B[1])}</td><td>${esc(b[6]||'')}</td><td class="num">${esc(b[8]||'')}</td></tr>`; }).join('')}</tbody></table></div>`:'';
  return `<h2 class="sec">出場チーム</h2><p class="sub" style="font-size:13px;margin:0 0 10px">5人ずつの勝ち抜き戦。引き分けは両者とも退場です（オーダーは初戦のもの）</p><div class="tgrid">${tcards}</div>
    <h2 class="sec">団体戦</h2>${groups.map(gtbl).join('')}${ind}`;
}
/* 階級別トーナメントの大会（アマチュア修斗など）：階級ごとにまとめる */
function tourView(k){
  const bs=D.bouts[k]||[]; const g=new Map();
  bs.forEach(b=>{ const w=((b[9]||'').split('・')[0]||'').trim()||'階級の記録なし'; if(!g.has(w)) g.set(w,[]); g.get(w).push(b); });
  // 階級の記録がない試合は、対戦でつながっている選手のまとまり（＝1つのトーナメント）ごとに分ける
  const un=g.get('階級の記録なし');
  if(un){ g.delete('階級の記録なし'); const par={}; const f=x=>{ while(par[x]!==x){ par[x]=par[par[x]]; x=par[x]; } return x; };
    un.forEach(b=>{ for(const n of [b[2],b[4]]) if(!(n in par)) par[n]=n; par[f(b[2])]=f(b[4]); });
    const comp=new Map(); un.forEach(b=>{ const r=f(b[2]); if(!comp.has(r)) comp.set(r,[]); comp.get(r).push(b); });
    let i=0; [...comp.values()].sort((a,b)=>b.length-a.length).forEach(bl=>{ i++; g.set(bl.length>1?`トーナメント${i}（階級の記録なし）`:`ワンマッチ${i}（階級の記録なし）`, bl); }); }
  const CL=['ミニマム','アトム','スーパーアトム','ストロー','フライ','バンタム','フェザー','ライト','ウェルター','ミドル','ライトヘビー','クルーザー','ヘビー','無差別'];
  const ord=w=>{ const t=w.replace(/^女子/,''); let i=-1,L=0; CL.forEach((x,j)=>{ if(t.startsWith(x)&&x.length>L){i=j;L=x.length;} }); return [/女子/.test(w)?1:0, i<0?(/階級の記録なし/.test(w)?999:98):i, /トーナメント(\d+)/.test(w)?+w.match(/トーナメント(\d+)/)[1]:/ワンマッチ/.test(w)?1000:0, w]; };
  const list=[...g.entries()].sort((a,b)=>cmpArr(ord(a[0]),ord(b[0])));
  const card=([w,bl])=>{ bl=bl.slice().sort((a,b)=>(a[0]||0)-(b[0]||0)); let champ=''; if(bl.length>1){ const W={},L={}; bl.forEach(x=>{ if(x[5]===1||x[5]===2){ const a=x[5]===1?x[2]:x[4], b=x[5]===1?x[4]:x[2]; W[a]=(W[a]||0)+1; L[b]=1; } });
      const c=Object.entries(W).filter(([n])=>!L[n]).sort((a,b)=>b[1]-a[1]); if(c.length===1||(c.length>1&&c[0][1]>c[1][1])) champ=c[0][0]; }
    const names=bl.map(x=>x[2]+' '+x[4]).join(' ');
    return `<details class="div" data-belt="" data-q="${esc((w+' '+names).toLowerCase())}"><summary><span class="dn"><b>${esc(w)}</b></span><span class="dm">${champ?'優勝 '+esc(champ)+'　':''}${bl.length}試合</span></summary><ul class="bres">${bl.map(x=>{ let A=[x[1],x[2]],B=[x[3],x[4]]; if(x[5]===2)[A,B]=[B,A]; const dec=(x[5]===1||x[5]===2);
      return `<li>${x[0]?`<span class="mn">第${x[0]}試合</span>`:''}${dec?'<span class="rs w">WIN</span> ':''}${flink(A[0],A[1])} <span class="def">${dec?'def.':'vs'}</span> ${flink(B[0],B[1])}${x[6]?`<span class="bm">${esc(x[6])}</span>`:''}${rt(x)?`<span class="bm">${esc(rt(x))}</span>`:''}${typeof x[10]==='string'?note(x):''}</li>`; }).join('')}</ul></details>`; };
  return `<h2 class="sec">階級別トーナメント（${list.length}）</h2><div class="bjjf"><input type="search" id="tq" placeholder="選手名・階級で探す" aria-label="選手名・階級で探す" oninput="const q=this.value.trim().toLowerCase();document.querySelectorAll('#tlist details').forEach(el=>{const ok=!q||el.dataset.q.includes(q);el.hidden=!ok;if(q&&ok)el.open=true;})"><button type="button" class="lnk" onclick="const els=[...document.querySelectorAll('#tlist details:not([hidden])')];const o=!els.every(x=>x.open);els.forEach(x=>x.open=o);this.textContent=o?'すべて閉じる':'すべて開く'">すべて開く</button></div><div id="tlist">${list.map(card).join('')}</div>`;
}
function vEvent(k){
  const e = D.events.find(x=>x[0]===k); if(!e) return notFound();
  { const p=needYear((e[1]||'x').slice(0,4)||'x'); if(p) return waitThen(p); }
  if((D.meta.amateur||[]).includes(e[2])&&/選手権|トーナメント|大会/.test(e[3])&&(D.bouts[k]||[]).length>=12) return `<main class="wrap"><p class="crumb"><a class="lnk" href="#top">トップ</a>　›　<a class="lnk" href="#${pkey(e[2])}">${esc(pl(e[2]))}</a>　›　${esc(e[1].slice(0,4))}年</p>
    <div class="ph"><div><a class="badge" href="#${pkey(e[2])}">${esc(pl(e[2]))}</a><h1>${esc(e[3])}</h1><p class="sub">${esc(dlong(e[1]))}${(D.meta.ld||{})[e[0]]?esc('（日本時間。現地時間 '+dlong((D.meta.ld||{})[e[0]])+'）'):''}${e[4]?'　'+esc(e[4]):''}</p></div></div>
    ${tourView(k)}<p class="src">出典：${[...new Set(e[5])].map(u=>/^https?:/.test(u)?`<a href="${esc(u)}" target="_blank" rel="noopener">${esc(u.replace(/^https?:\/\//,'').slice(0,70))}</a>`:esc(u)).join('　')}</p></main>`;
  if(((D.meta.teams||{})[k]||[]).length) return `<main class="wrap"><p class="crumb"><a class="lnk" href="#top">トップ</a>　›　<a class="lnk" href="#${pkey(e[2])}">${esc(pl(e[2]))}</a>　›　${esc(e[1].slice(0,4))}年</p>
    <div class="ph"><div><a class="badge" href="#${pkey(e[2])}">${esc(pl(e[2]))}</a><h1>${esc(e[3])}</h1><p class="sub">${esc(dlong(e[1]))}${(D.meta.ld||{})[e[0]]?esc('（日本時間。現地時間 '+dlong((D.meta.ld||{})[e[0]])+'）'):''}${e[4]?'　'+esc(e[4]):''}</p></div></div>
    ${teamView(k)}<p class="src">出典：${[...new Set(e[5])].map(u=>/^https?:/.test(u)?`<a href="${esc(u)}" target="_blank" rel="noopener">${esc(u.replace(/^https?:\/\//,'').slice(0,70))}</a>`:esc(u)).join('　')}</p></main>`;
  if((D.meta.bjj||[]).includes(e[2])) return `<main class="wrap"><p class="crumb"><a class="lnk" href="#top">トップ</a>　›　<a class="lnk" href="#${pkey(e[2])}">${esc(pl(e[2]))}</a>　›　${esc(e[1].slice(0,4))}年</p>
    <div class="ph"><div><a class="badge" href="#${pkey(e[2])}">${esc(pl(e[2]))}</a><h1>${esc(e[3])}</h1><p class="sub">${esc(dlong(e[1]))}${(D.meta.ld||{})[e[0]]?esc('（日本時間。現地時間 '+dlong((D.meta.ld||{})[e[0]])+'）'):''}${e[4]?'　'+esc(e[4]):''}</p></div></div>
    <div id="bjjbox"><p class="sub">読み込み中…</p></div><p class="src">出典：${[...new Set(e[5])].map(u=>/^https?:/.test(u)?`<a href="${esc(u)}" target="_blank" rel="noopener">${esc(u.replace(/^https?:\/\//,'').slice(0,70))}</a>`:esc(u)).join('　')}</p></main>`;
  const bs = D.bouts[k] || [];
  const su=[...(D.meta.standup||[]),...(D.meta.grappling||[])].includes(e[2]); const mb0 = bs.filter(b=>!b[11]); const mb = (su || !mb0.length) ? bs : mb0;   /* MMA の試合が1つもない大会（異種格闘技戦だけなど）は全試合で数える */
  const ko = mb.filter(b=>/^T?KO/.test(b[6])).length, sub = mb.filter(b=>/^一本|^Submission/.test(b[6])).length, dec = mb.filter(b=>/^判定|^レフェリー判定|^ポイント/.test(b[6])).length;
  const rows = bs.map(b=>{
    let A=[b[1],b[2]], B=[b[3],b[4]], r='<span class="rs o">—</span>';
    if(b[5]===2){ [A,B]=[B,A]; }
    if(b[5]===1||b[5]===2) r='<span class="rs w">WIN</span>'; else if(b[5]==='d') r='<span class="rs o">引分</span>'; else if(b[5]==='nc') r='<span class="rs o">無効</span>';
    const gA = b[5]===2 ? b[17] : b[16], gB = b[5]===2 ? b[16] : b[17]; const gy = x => x ? `<br><small style="color:var(--fg3);font-size:12px">${esc(x)}</small>` : '';
    return `<tr><td class="num">${b[0]||''}</td><td>${r}</td><td>${flink(A[0],A[1])}${gy(gA)}</td><td><span class="def">${(b[5]===1||b[5]===2)?'def.':'vs'}</span> ${flink(B[0],B[1])}${gy(gB)}${note(b)}</td><td>${esc(b[6])}${rtag(b,e)}</td><td class="num">${esc(rt(b))}</td><td>${ttag(b)}${esc(b[9])}</td></tr>`; }).join('');
  return `<main class="wrap"><p class="crumb"><a class="lnk" href="#top">トップ</a>　›　<a class="lnk" href="#${pkey(e[2])}">${esc(pl(e[2]))}</a>　›　${esc(e[1].slice(0,4))}年</p>
    <div class="ph"><div><a class="badge" href="#${pkey(e[2])}">${esc(pl(e[2]))}</a><h1>${esc(e[3])}</h1><p class="sub">${esc(dlong(e[1]))}${(D.meta.ld||{})[e[0]]?esc('（日本時間。現地時間 '+dlong((D.meta.ld||{})[e[0]])+'）'):''}${e[4]?'　'+esc(e[4]):''}</p></div>
    <div class="kpis"><div><p class="k">試合</p><p class="v">${mb.length}</p></div><div><p class="k">KO・TKO</p><p class="v r">${ko}</p></div><div><p class="k">一本</p><p class="v">${sub}</p></div><div><p class="k">判定</p><p class="v">${dec}</p></div></div></div>
    <div class="tbl"><table><thead><tr><th class="num">No.</th><th>結果</th><th>勝者</th><th>対戦相手</th><th>決まり手</th><th class="num">R・時間</th><th>階級・ルール</th></tr></thead><tbody>${rows}${((D.meta.cx||{})[k]||[]).map(c=>`<tr style="text-decoration:line-through;opacity:.6"><td class="num"></td><td><span class="rs o">中止</span></td><td>${nameLink(c[0])}</td><td><span class="def">vs</span> ${nameLink(c[1])}</td><td>${esc(c[3])}</td><td class="num"></td><td>${esc(c[2])}</td></tr>`).join('')}</tbody></table></div>
    ${teamTbl(k)}<div id="pdbox"></div><p class="src">出典：${e[5].length?e[5].map(u=>/^https?:/.test(u)?`<a href="${esc(u)}" target="_blank" rel="noopener">${esc((()=>{try{return decodeURIComponent(u)}catch(e){return u}})().replace(/^https?:\/\//,'').slice(0,70))}</a>`:esc(u)).join('　'):''}</p></main>`;
}
function kickRows(id,list){ const o=((D.meta.other||{})[id]||[]).filter(r=>/キック|ムエタイ|シュートボクシング|K-1/.test(r[7]));
  const s=(list||[]).filter(([e,b])=>/キック|ムエタイ|ボクシング/.test(b[11]||'')&&!/^ボクシング$/.test(b[11]||'')); return {o,s}; }
function kickBox(id,list){ const {o,s}=kickRows(id,list); if(!o.length&&!s.length) return ''; let w=0,l=0,d=0;
  o.forEach(r=>{ if(r[3]==='勝')w++; else if(r[3]==='敗')l++; else if(r[3]==='分')d++; });
  s.forEach(([e,b,side])=>{ if(b[5]===side)w++; else if(b[5]===1||b[5]===2)l++; else if(b[5]==='d')d++; });
  return `<div class="kbox"><p class="kh">キック戦績</p><div class="kpis"><div><p class="k">勝</p><p class="v r">${w}</p></div><div><p class="k">敗</p><p class="v">${l}</p></div><div><p class="k">分</p><p class="v">${d}</p></div></div></div>`; }
function kickTbl(id){ const o=((D.meta.other||{})[id]||[]); if(!o.length) return '';
  return `<h2 class="sec">キックの試合（このサイトの大会以外）</h2><div class="tbl"><table><thead><tr><th>結果</th><th>対戦相手</th><th>大会</th><th class="num">日付</th><th>決まり手</th></tr></thead><tbody>${o.map(r=>`<tr><td>${r[3]==='勝'?'<span class="rs w">勝</span>':r[3]==='敗'?'<span class="rs l">負</span>':`<span class="rs o">${esc(r[3])}</span>`}</td><td>${nameLink(r[2])}</td><td>${r[8]?`<a class="u" href="${esc(r[8])}" target="_blank" rel="noopener">${esc(r[1])}</a>`:esc(r[1])}</td><td class="num">${esc(r[0].replace(/-/g,'.'))}</td><td>${esc(r[4])}${r[5]?` ${esc(r[5])}R`:''}${r[6]?` ${esc(r[6])}`:''}</td></tr>`).join('')}</tbody></table></div><h2 class="sec">全試合</h2>`; }
/* 所属とリングネームの変遷（試合ごとの記録を古い順にたどり、変わったところで区切る） */
function fHist(list, nm){
  const asc = list.slice().sort((a,b)=>a[0][1].localeCompare(b[0][1]));
  const ym = d => d.slice(0,7).replace('-','.');
  const span = (a,z) => ym(a) + (ym(a)===ym(z) ? '' : '〜' + ym(z));
  const walk = (get, key) => { const h=[]; asc.forEach(([e,b,side])=>{ const v=get(b,side); if(!v) return; const L=h[h.length-1]; if(L&&key(L[0])===key(v)) L[2]=e[1]; else h.push([v,e[1],e[1]]); }); return h; };
  const g = walk((b,side)=>b[side===1?16:17]||'', x=>x);
  const jp = /[\u3040-\u30ff\u4e00-\u9fff]/.test(nm||''); const nk = x=>x.replace(/[\s・･=＝.．"“”'’]/g,'').normalize('NFKC').toLowerCase();
  const cnt = {}; list.forEach(([e,b,side])=>{ const k=nk((side===1?b[2]:b[4])||''); cnt[k]=(cnt[k]||0)+1; });
  const walk1 = (get, key) => { const h=[]; asc.forEach(([e,b,side])=>{ const v=get(b,side); if(!v) return; const L=h.find(r=>key(r[0])===key(v)); if(L) L[2]=e[1]; else h.push([v,e[1],e[1]]); }); return h; };
  const n = walk1((b,side)=>{ const v=(side===1?b[2]:b[4])||''; return (jp && !/[\u3040-\u30ff\u4e00-\u9fff]/.test(v)) || /[＆&]/.test(v) || (cnt[nk(v)]||0) < 2 ? '' : v; }, nk);
  const tbl = (t,h,c) => `<h2 class="sec">${t}</h2><div class="tbl"><table><thead><tr><th>${c}</th><th class="num">期間（試合の日付）</th></tr></thead><tbody>${h.slice().reverse().map(r=>`<tr><td>${esc(r[0])}</td><td class="num">${span(r[1],r[2])}</td></tr>`).join('')}</tbody></table></div>`;
  const nOK = new Set(n.map(r=>nk(r[0]))).size >= 2;
  const gu = [...new Set(g.slice().reverse().map(r=>r[0]))];
  return { gym: g.length ? g[g.length-1][0] : '', html: (nOK ? tbl('リングネームの変遷', n, '名前（試合での表記）') : '') + (gu.length ? `<h2 class="sec">所属</h2><div class="tbl"><table><tbody>${gu.map(x=>`<tr><td>${esc(x)}</td></tr>`).join('')}</tbody></table></div>` : '') };
}
function vFighter(id){
  const f = D.fighters[id]; if(!f) return notFound();
  { const p=needFighter(id); if(p) return waitThen(p); }
  const list = fighterList(id).slice().sort((a,b)=> b[0][1].localeCompare(a[0][1]) || b[1][0]-a[1][0]);
  let w=0,l=0,d=0,nc=0; const pr = new Set();
  const rows = list.map(([e,b,side])=>{ pr.add(e[2]);
    const opp = side===1 ? [b[3],b[4]] : [b[1],b[2]];
    let r='<span class="rs o">—</span>';
    const ama=(D.meta.amateur||[]).includes(e[2]); const cnt = !b[11] && !ama;
    if(b[5]===side){cnt&&w++; r='<span class="rs w">勝</span>';} else if(b[5]===1||b[5]===2){cnt&&l++; r='<span class="rs l">負</span>';} else if(b[5]==='d'){cnt&&d++; r='<span class="rs o">分</span>';} else if(b[5]==='nc'){cnt&&nc++; r='<span class="rs o">無効</span>';}
    return `<tr data-d="${esc(e[1])}"><td>${r}</td><td>${flink(opp[0],opp[1])}</td><td><a class="u" href="#e-${esc(e[0])}">${esc(evn(e))}</a></td><td class="num">${esc(e[1].replace(/-/g,'.'))}</td><td>${ttag(b)}${esc(b[6])}${rtag(b,e)}${note(b)}</td><td class="num">${esc(rt(b))}</td></tr>`; }).join('');
  const tl = list.filter(([e,b])=>b[13]).slice().reverse();
  const tbox = tl.length ? `<h2 class="sec">タイトル戦（${tl.length}）</h2><div class="tbl"><table><thead><tr><th>結果</th><th>試合</th><th>対戦相手</th><th>大会</th><th class="num">日付</th></tr></thead><tbody>${tl.map(([e,b,side])=>{ const opp = side===1?[b[3],b[4]]:[b[1],b[2]]; const r = b[5]===side?'<span class="rs w">勝</span>':(b[5]===1||b[5]===2)?'<span class="rs l">負</span>':'<span class="rs o">分</span>';
    return `<tr><td>${r}</td><td>${ttag(b)}</td><td>${flink(opp[0],opp[1])}</td><td><a class="u" href="#e-${esc(e[0])}">${esc(evn(e))}</a></td><td class="num">${esc(e[1].replace(/-/g,'.'))}</td></tr>`; }).join('')}</tbody></table></div><h2 class="sec">全試合</h2>` : '';
  const nm = f[0] || f[1];
  const nonly = /^n/.test(id) ? `<p class="sub" style="font-size:13px;color:var(--fg3)">※このページは、記録に選手番号がない試合を<b>同じ名前</b>でまとめたものです。同じ名前の別の選手の試合が混ざっていることがあります。</p>` : '';
  const span = list.length ? `${list[list.length-1][0][1].slice(0,4)}年〜${list[0][0][1].slice(0,4)}年` : '';
  const st = '';
  const H = fHist(list, nm), hx = H.html;
  return `<main class="wrap"><p class="crumb"><a class="lnk" href="#top">トップ</a>　›　<a class="lnk" href="#fighters">選手</a></p>
    <div class="ph"><div>${f[0]?`<p class="sub" style="margin:0;letter-spacing:.08em">${esc(f[1])}</p>`:''}<h1>${esc(nm)}</h1><p class="sub">${esc([...pr].map(pl).join('・'))}${H.gym?`　所属：${esc(H.gym)}`:''}</p></div>
    <div class="kboxes">${kickBox(id,list)}<div class="kbox"${(w+l+d+nc===0&&!list.some(([e,b])=>!b[11]&&!(D.meta.amateur||[]).includes(e[2])))?' hidden':''}><p class="kh" id="fkh">MMA戦績</p><div class="kpis" id="fk"><div><p class="k">勝</p><p class="v r">${w}</p></div><div><p class="k">敗</p><p class="v">${l}</p></div><div><p class="k">分</p><p class="v">${d}</p></div>${nc?`<div><p class="k">無効</p><p class="v">${nc}</p></div>`:''}</div></div></div></div>
    <p class="sub" id="fnote" style="font-size:13px;color:var(--fg3)"${list.length?'':' hidden'}>収録${list.length}試合（${esc(span)}）　${esc(st)}　※日本で開かれた大会・日本の団体の大会と、世界の主要団体（UFC・ONE・PFL・Bellatorなど）での試合の戦績です。そのほかの海外の大会での試合は含みません</p>
    ${nonly}<div id="fpr"></div>${hx}<div id="fpod"></div>${(hx||f[3])&&!tbox&&list.length?(f[3]?`<h2 class="sec">主な試合結果（${list.length}）</h2><p class="sub" style="font-size:13px;color:var(--fg3)">勝ち負けまで分かる試合だけを載せています。柔術の大会は、トーナメント表が残っていない大会が多いため、入賞していても試合の記録がないことがあります（入賞は上の「入賞歴」にすべて載せています）。</p>`:'<h2 class="sec">全試合</h2>'):''}${tbox}${kickTbl(id)}<div class="tbl"${list.length?'':' hidden'}><table><thead><tr><th>結果</th><th>対戦相手</th><th>大会</th><th class="num">日付</th><th>決まり手</th><th class="num">R・時間</th></tr></thead><tbody id="fb">${rows}</tbody></table></div><div id="fsame"></div></main>`;
}
// 表彰台（柔術などの入賞）を選手ページに出す
// 柔術などの入賞を選手ページに出す（入賞のまとめ・帯の変遷・年別・出場カテゴリ・同じ道場の選手・入賞歴）
const BELTJ=[['白','white'],['青','blue'],['紫','purple'],['茶','brown'],['黒','black']];
const WTJ=[['ルースター','rooster'],['ライトフェザー','light ?feather'],['フェザー','feather'],['ライト','light'],['ミドル','middle'],['ミディアムヘビー','medium ?heavy'],['スーパーヘビー','super ?heavy'],['ウルトラヘビー','ultra ?heavy'],['ヘビー','heavy'],['オープンクラス','open|absolute|オープン|無差別|アブソルート']];
function beltOf(d){ d=String(d||''); for(const [j,e] of BELTJ){ if(d.includes(j+'帯')||new RegExp('\\b'+e+'\\b','i').test(d)) return j; } return ''; }
function wtOf(d){ d=String(d||''); if(/オープンクラス|\bopen\b/i.test(d)) return 'オープンクラス'; for(const [j,e] of WTJ){ if(d.includes(j)&&!(j==='ライト'&&/ライトフェザー/.test(d))&&!(j==='ヘビー'&&/(ミディアム|スーパー|ウルトラ)ヘビー/.test(d))) return j+(j==='オープンクラス'?'':'級'); if(new RegExp('\\b('+e+')\\b','i').test(d)&&!(j==='feather'&&/light ?feather/i.test(d))) return j+(j==='オープンクラス'?'':'級'); } return ''; }
function loadPF(id){ const f=D.fighters[id]; if(!f||!f[3]) return;
  fetch('pf/'+encodeURIComponent(id)+'.json').then(r=>r.ok?r.json():null).then(J=>{ const b=document.getElementById('fpod'); if(!J||!b||location.hash!=='#f-'+id) return;
    const ps=Array.isArray(J)?J:(J.r||[]), same=Array.isArray(J)?[]:(J.s||[]);
    const PL={'1':'優勝','2':'準優勝','3':'3位'}; const en=Object.fromEntries(D.events.map(e=>[e[0],e]));
    const n1=ps.filter(x=>x[3]==='1').length, n2=ps.filter(x=>x[3]==='2').length, n3=ps.filter(x=>x[3]==='3').length;
    const evs=new Set(ps.map(x=>x[1])).size, ys=ps.map(x=>x[0].slice(0,4)).filter(Boolean).sort(), y0=ys[0], y1=ys[ys.length-1];
    const team=(ps.find(x=>x[4])||[])[4]||'', belt=(ps.map(x=>beltOf(x[2])).find(Boolean))||'';
    const orgs=[...new Set(ps.map(x=>en[x[1]]?pl(en[x[1]][2]):'').filter(Boolean))];
    const cnt=a=>{ const m=new Map(); a.filter(Boolean).forEach(x=>m.set(x,(m.get(x)||0)+1)); return [...m].sort((a,b)=>b[1]-a[1]); };
    const bc=cnt(ps.map(x=>beltOf(x[2]))), wc=cnt(ps.map(x=>wtOf(x[2]))), dc=cnt(ps.map(x=>{ const d=String(x[2]||''); return /マスター|master/i.test(d)?'マスター':/アダルト|adult/i.test(d)?'アダルト':/ジュベニ|juvenile|ティーン|teen/i.test(d)?'ジュブナイル・ティーン':/キッズ|kids|ジュニア|ピーウィー|pee|トドラー|キンダー|ユース|マイティー/i.test(d)?'キッズ':''; }));
    // 帯の変遷（出場した区分の帯から。その帯で最初に入賞した年）
    const bt=[]; ps.slice().reverse().forEach(x=>{ const bb=beltOf(x[2]); if(bb&&!bt.find(t=>t[0]===bb)) bt.push([bb,x[0].slice(0,4)]); }); bt.sort((a,b)=>BELTJ.findIndex(t=>t[0]===a[0])-BELTJ.findIndex(t=>t[0]===b[0]));
    const byY=new Map(); ps.forEach(x=>{ const y=x[0].slice(0,4); const o=byY.get(y)||[0,0,0]; if(x[3]>='1'&&x[3]<='3') o[+x[3]-1]++; byY.set(y,o); });
    const yl=[...byY].sort((a,b)=>a[0].localeCompare(b[0])), ymax=Math.max(1,...yl.map(([,o])=>o[0]+o[1]+o[2]));
    const last=ps[0]; const le=last&&en[last[1]];
    const nm=f[0]||f[1];
    const desc=`${esc(nm)}${team?`（${esc(team)}所属）`:''}は、${y0===y1?`${y0}年に`:`${y0}年から${y1}年にかけて`}${esc(orgs.join('・')||'柔術')}の大会${evs}大会で入賞した選手。通算は優勝${n1}回・準優勝${n2}回・3位${n3}回の入賞${ps.filter(x=>!/賞$/.test(x[3])).length}回${wc.length||bc.length?`。主な出場区分は${esc([bc[0]&&bc[0][0]+'帯',dc[0]&&dc[0][0],wc[0]&&wc[0][0]].filter(Boolean).join('・'))}`:''}${le?`。直近では${esc(last[0].replace(/-/g,'.'))}の「${esc(evn(le))}」で${PL[last[3]]||esc(last[3])}`:''}。`;
    const kp=(k,v)=>`<div><p class="k">${k}</p><p class="v">${v}</p></div>`;
    const bar=o=>{ const t=o[0]+o[1]+o[2]; return `<span style="display:inline-flex;height:10px;width:${Math.max(4,t/ymax*100)}%;min-width:4px;border-radius:2px;overflow:hidden">${o.map((c,i)=>c?`<span style="flex:${c};background:${['#d4a017','#9aa4ad','#b0703a'][i]}"></span>`:'').join('')}</span>`; };
    b.innerHTML=`<h2 class="sec">${ps.every(x=>en[x[1]]&&(D.meta.standup||[]).includes(en[x[1]][2]))?'':'柔術の'}入賞のまとめ</h2>
      <div class="kpis" style="margin-bottom:10px">${kp('優勝',n1)}${kp('準優勝',n2)}${kp('3位',n3)}${kp('大会',evs)}</div>
      <p class="sub" style="font-size:14px;line-height:1.8">${desc}${belt?`　現在の帯：<b>${esc(belt)}帯</b>`:''}</p>
      
      ${yl.length>1?`<h3 class="sec" style="font-size:15px">年別の入賞</h3><div class="tbl"><table><tbody>${yl.map(([y,o])=>`<tr><td class="num" style="width:4em">${y}</td><td>${bar(o)}</td><td class="num" style="width:9em">優勝${o[0]}・準${o[1]}・3位${o[2]}</td></tr>`).join('')}</tbody></table></div>`:''}
      ${bc.length||wc.length?`<h3 class="sec" style="font-size:15px">出場した区分</h3><p class="sub" style="font-size:14px">${bc.length?'帯：'+bc.map(([k,v])=>`${esc(k)}帯 ${v}`).join('・'):''}${wc.length?'　階級：'+wc.map(([k,v])=>`${esc(k)} ${v}`).join('・'):''}</p>`:''}
      <h2 class="sec">入賞歴（${ps.length}）</h2><div class="tbl"><table><thead><tr><th>順位</th><th>階級</th><th>大会</th><th class="num">日付</th><th>所属</th></tr></thead><tbody>${ps.map(x=>`<tr><td>${PL[x[3]]||esc(x[3])}</td><td>${esc(divJa(x[2]))}</td><td>${en[x[1]]?`<a class="u" href="#e-${esc(x[1])}">${esc(evn(en[x[1]]))}</a>`:''}</td><td class="num">${esc(x[0].replace(/-/g,'.'))}</td><td>${esc(x[4]||'')}</td></tr>`).join('')}</tbody></table></div>`;
    { const fs=document.getElementById('fsame'); if(fs) fs.innerHTML=`${same.length?`<h2 class="sec">同じ道場の選手${team?`（${esc(team)}）`:''}</h2><div class="pgrid">${same.filter(x=>D.fighters[x[0]]).map(x=>`<a href="#f-${esc(x[0])}"><b>${esc(x[1])}</b><span>優勝${x[2]}回・入賞${x[3]}回</span></a>`).join('')}</div>`:''}`; } }); }
// 生年月日から今日の年齢（見るたびに計算するので、誕生日が来れば自動で1つ増える）
function ageOf(b){ const m=String(b||'').match(/(\d{4})\D+(\d{1,2})\D+(\d{1,2})/); if(!m) return '';
  const t=new Date(), y=+m[1], mo=+m[2], d=+m[3]; let a=t.getFullYear()-y; if(t.getMonth()+1<mo||(t.getMonth()+1===mo&&t.getDate()<d)) a--;
  return a>=0&&a<120?`（${a}歳）`:''; }
// 選手名鑑（FIGHT BASE・Mニュース）のプロフィールと、このサイトにない試合
function loadPR(id){
  fetch('pr/'+encodeURIComponent(id)+'.json').then(r=>r.ok?r.json():null).then(J=>{
    const box=document.getElementById('fpr'); if(!J||!box||location.hash!=='#f-'+id) return;
    const p=J.p||{}; const it=[['英語表記',p.en],['国籍',p.nat],['生年月日',p.birth?p.birth+ageOf(p.birth):''],['出身',p.bp],['所属',p.gym],['X',p.x?{h:`<a href="https://x.com/${encodeURIComponent(p.x)}" target="_blank" rel="noopener">@${esc(p.x)}</a>`}:''],['Instagram',p.ig?{h:`<a href="https://www.instagram.com/${encodeURIComponent(p.ig)}/" target="_blank" rel="noopener">@${esc(p.ig)}</a>`}:'']].filter(x=>x[1]);
    if(it.length) box.innerHTML=`<h2 class="sec">プロフィール</h2><div class="tbl"><table><tbody>${it.map(([k,v])=>`<tr><th style="width:7em;text-align:left">${k}</th><td>${v&&v.h?v.h:esc(v)}</td></tr>`).join('')}</tbody></table></div>`;
    const tb=document.getElementById('fb'); if(!tb||!(J.x||[]).length) return;
    const rs={win:'<span class="rs w">勝</span>',loss:'<span class="rs l">負</span>',draw:'<span class="rs o">分</span>',nc:'<span class="rs o">無効</span>'};
    tb.insertAdjacentHTML('beforeend',J.x.map(x=>`<tr data-d="${esc(x[0])}"><td>${rs[x[1]]||'—'}</td><td>${nameLink(x[2],"u nb")}</td><td>${esc(x[4])}<span class="unc">${x[6]?esc(x[6])+'・':''}${x[7]==='w'?'Wikipedia の戦績表':'選手名鑑の記録'}</span></td><td class="num">${esc((x[0]||'').replace(/-/g,'.'))}</td><td>${esc(x[3])}</td><td class="num">${esc(x[5]||'')}</td></tr>`).join(''));
    const t=tb.closest('.tbl'); if(t) t.hidden=false;
    [...tb.querySelectorAll('tr')].sort((a,b)=>(b.dataset.d||'').localeCompare(a.dataset.d||'')).forEach(tr=>tb.appendChild(tr));
  }).catch(()=>{});
}
function enhanceFighter(id){
  fetch('w/'+encodeURIComponent(id)+'.json').then(r=>r.ok?r.json():null).then(w=>{
    if(!w || location.hash!=='#f-'+id) return;
    const k=document.getElementById('fk'), n=document.getElementById('fnote'), tb=document.getElementById('fb'); if(!k||!tb) return;
    const [W,L,Dr,NC]=w.rec;
    { const h=document.getElementById('fkh'); if(h) h.textContent='MMA戦績（海外を含む通算）'; } k.innerHTML=`<div><p class="k">勝</p><p class="v r">${W}</p></div><div><p class="k">敗</p><p class="v">${L}</p></div><div><p class="k">分</p><p class="v">${Dr}</p></div>${NC?`<div><p class="k">無効</p><p class="v">${NC}</p></div>`:''}`;
    n.innerHTML= w.t ? `通算戦績はWikipedia「<a class="u" href="${esc(w.u)}" target="_blank" rel="noopener">${esc(w.t)}</a>」の戦績表によります（海外の試合を含む全${W+L+Dr+NC}試合）。印のついた試合はWikipediaからの記録です。` : `通算戦績は、海外の大会を含むプロの全${W+L+Dr+NC}試合です。印のついた試合は、このサイトに大会がない試合です。`;
    const rs={win:'<span class="rs w">勝</span>',loss:'<span class="rs l">負</span>',draw:'<span class="rs o">分</span>',nc:'<span class="rs o">無効</span>'};
    let h='';
    w.x.forEach(x=>{ h+=`<tr data-d="${esc(x[0])}"><td>${rs[x[1]]||'—'}</td><td>${nameLink(x[2],"u nb")}</td><td>${esc(x[4])}<span class="unc">${w.t?'Wikipedia':'海外の大会'}</span></td><td class="num">${esc((x[0]||'').replace(/-/g,'.'))}</td><td>${esc(x[3])}</td><td class="num">${esc(x[5]||'')}</td></tr>`; });
    tb.insertAdjacentHTML('beforeend',h);
    [...tb.querySelectorAll('tr')].sort((a,b)=>(b.dataset.d||'').localeCompare(a.dataset.d||'')).forEach(tr=>tb.appendChild(tr));
  }).catch(()=>{});
}
let evYear = null;
function vEvents(){
  const years = [...new Set(D.events.map(e=>e[1].slice(0,4)))].sort();
  if(!evYear) evYear = years[years.length-1];
  const ev = D.events.filter(e=>e[1].startsWith(evYear)).slice().reverse();
  let cur='', out='';
  ev.forEach(e=>{ const m=+e[1].slice(5,7); if(m!==cur){ cur=m; out+=`<p class="mo">${m}月</p>`; }
    out += `<a class="row" href="#e-${esc(e[0])}"><span class="d">${esc(e[1].length===10?e[1].slice(5).replace('-','.'):'—')}</span><span class="p">${esc(pl(e[2]))}</span><span class="n">${esc(evn(e))}${jpn(e)}${mainCard(e)}</span><span class="c">${e[6]}試合</span></a>`; });
  return `<main class="wrap"><div class="sh"><h1>大会</h1><span class="aside" style="font-weight:500">${esc(evYear)}年　${ev.length}大会</span></div>
    <div class="chips" id="ychips">${years.map(y=>`<button type="button" data-y="${y}" aria-pressed="${y===evYear}">${y}</button>`).join('')}</div>
    <div class="list">${out}</div></main>`;
}
const KARATE=['kyokushin','shinkyokushin','kyokushinkan','daidojuku','seidokaikan','towa_cup','pro_karatedo_tatsujin','yuuseikai'];   // 正道会館・トーワ杯などの空手の大会もキックと分けて空手に（ユーザーの指示 2026-12-25「空手とボクシングを分けて」）
// 元：   // 空手の団体（作業K 2026-12-17。空道は空手に入れる：ユーザーの指示 2026-12-19）
let pQ='';
function pcard(p,tag){ return `<a href="#${pkey(p.k)}"><b>${esc(pl(p.k))}</b><span>${tag?`${gname(genre(p.k))}　`:''}${p.a}–${p.b}年　${fmt(p.n)}大会${p.bo?`・${fmt(p.bo)}試合`:''}${((D.meta.pdn||{})[p.k])?`・入賞${fmt(D.meta.pdn[p.k])}件`:''}</span></a>`; }
function pList(){
  const all = promoStats(), grid = (a,tag)=>`<div class="pgrid">${a.map(p=>pcard(p,tag)).join('')}</div>`;
  const q = norm(pQ.normalize('NFKC').trim());
  if(q){ const hit = all.filter(p=>norm(pl(p.k)).includes(q) || norm(p.k.replace(/_/g,'')).includes(q)).sort((a,b)=>b.n-a.n);   // しぼり込みは、どの競技の団体でも出す
    return `<p class="cap" aria-live="polite">「${esc(pQ.trim())}」の団体　${hit.length}件（すべての競技から）</p>${hit.length?grid(hit,true):'<p class="note">見つかりませんでした。別の書き方（英語・カタカナなど）でも試してください。</p>'}`; }
  const A = all.filter(p=>genre(p.k)===gNow);
  const sec = (t,a,note)=> a.length ? `<h2 class="sec">${t}</h2>${note?`<p class="cap">${note}</p>`:''}${grid(a)}` : '';
  const fold = (t,a,note)=> a.length ? `<details class="pf"><summary><b>${t}</b><span>${a.length}団体</span></summary>${note?`<p class="cap">${note}</p>`:''}${grid(a)}</details>` : '';
  if(gNow==='box'){ const BOX=['boxing_world','boxing_opbf','boxing_japan','boxing_shinjinou']; return sec('ボクシング', BOX.map(k=>A.find(p=>p&&p.k===k)).filter(Boolean).concat(A.filter(p=>!(p&&BOX.includes(p.k)))), '日本人選手の世界タイトルマッチ・東洋太平洋タイトルマッチ・日本タイトルマッチと全日本新人王戦です。MMAの戦績には数えません'); }
  if(gNow==='karate') return sec('空手', KARATE.map(k=>A.find(p=>p.k===k)).filter(Boolean).concat(A.filter(p=>!KARATE.includes(p.k))), '極真会館と新極真会の全日本選手権・世界選手権（オープン・ウエイト制・女子）、空道（北斗旗・大道塾）、正道会館（カラテワールドカップ・格闘技オリンピック）、トーワ杯カラテ・ジャパン・オープンなどの入賞者と試合です。空手の試合はMMAの戦績には数えません');
  const d=new Date(); d.setFullYear(d.getFullYear()-1); const cut=d.toISOString().slice(0,10);   // 最後の大会から1年空いたら過去の団体（管理者の指示 2026-12-16）
  const world = gNow==='mma' ? (D.meta.world||[]) : [], fed = gNow==='bjj' ? ['jbjjf','ibjjf'] : [];   // ブラジリアン柔術の連盟は別の見出しにする（管理者の指示 2026-12-15）
  const W = world.map(k=>A.find(p=>p.k===k)).filter(Boolean), J = fed.map(k=>A.find(p=>p.k===k)).filter(Boolean);
  const rest = A.filter(p=>!world.includes(p.k)&&!fed.includes(p.k)), isAct = p=>p.next || (p.last||'')>=cut, rank = p=>{ const i=GTOP[gNow].indexOf(p.k); return i<0?99:i; };
  const act = rest.filter(isAct).sort((a,b)=>rank(a)-rank(b)||b.n-a.n), past = rest.filter(p=>!isAct(p)).sort((a,b)=>(b.last||'').localeCompare(a.last||'')||b.n-a.n);
  const note = {mma:'',kick:'MMAの戦績には数えません',bjj:'MMAの戦績には数えません',ama:'総合格闘技と立ち技のアマチュア大会です'}[gNow];
  return sec('ブラジリアン柔術', J, '日本ブラジリアン柔術連盟（JBJJF）と国際ブラジリアン柔術連盟（IBJJF）の大会の入賞者とトーナメント表です。MMAの戦績には数えません')
    + sec(gNow==='bjj'?'柔術・グラップリング（活動中）':gNow==='mma'?'日本の団体（活動中）':'活動中の団体', act.slice(0,10), note)
    + fold('活動中のほかの団体', act.slice(10), 'この1年に大会を開いた団体と、今後の予定に大会がある団体')
    + fold('世界の主要団体', W, '日本人選手が出た試合と、日本で開かれた大会の試合です')
    + fold('過去の団体', past.filter(p=>p.n>3), '最後の大会から1年以上たっている団体。最後の大会が新しい順')
    + fold('過去の団体（1〜3大会だけ）', past.filter(p=>p.n<=3), '最後の大会から1年以上たっている団体。最後の大会が新しい順');
}
function vPromotions(){
  return `<main class="wrap"><div class="sh"><h1>団体</h1><span class="aside" style="font-weight:500">${promoStats().length}団体</span></div>
    <div class="fsearch"><input id="pq" type="search" value="${esc(pQ)}" placeholder="団体の名前でしぼり込む　例：DEEP" autocomplete="off" aria-label="団体の名前でしぼり込む"></div>
    ${gchips()}<div id="plist">${pList()}</div></main>`;
}
// 競技のボタン：ページの位置はそのままで、中身だけを入れ替える
document.addEventListener('click', ev=>{ const b=ev.target.closest&&ev.target.closest('.gch button'); if(!b) return;
  gNow=b.dataset.g; try { localStorage.setItem(GKEY,gNow); } catch(e) {}
  document.querySelectorAll('.gch button').forEach(x=>x.setAttribute('aria-pressed', x.dataset.g===gNow));
  if($('#gtop')){ $('#gtop').innerHTML=topGenre(); $('#ggantt').innerHTML=topGantt(); }
  if($('#plist')){ pQ=''; $('#pq').value=''; $('#plist').innerHTML=pList(); } });
document.addEventListener('input', ev=>{ if(ev.target.id==='pq'){ pQ=ev.target.value; $('#plist').innerHTML=pList(); } });
function vPromotion(key){
  const p = Object.keys(D.meta.plabel).find(k=>k.replace(/_/g,'-')===key||k===key); if(!p) return notFound();   // 「_」の書き方のリンク（#p-shoot_boxing）でも開く
  const ev = D.events.filter(e=>e[2]===p).slice().reverse();
  let cur='', out='';
  ev.forEach(e=>{ const y=e[1].slice(0,4); if(y!==cur){ cur=y; out+=`<p class="mo">${y}</p>`; }
    out += `<a class="row" href="#e-${esc(e[0])}"><span class="d">${esc(e[1].length===10?e[1].slice(5).replace('-','.'):'—')}</span><span class="n">${esc(evn(e))}${jpn(e)}${mainCard(e)}</span><span class="c">${e[6]}試合</span></a>`; });
  const nb = ev.reduce((s,e)=>s+e[6],0);
  return `<main class="wrap"><p class="crumb"><a class="lnk" href="#top">トップ</a>　›　<a class="lnk" href="#promotions">団体</a></p>
    <div class="ph"><div><h1>${esc(pl(p))}</h1><p class="sub">${esc(ev.length?ev[ev.length-1][1].slice(0,4)+'年〜'+ev[0][1].slice(0,4)+'年':'')}</p></div>
    <div class="kpis"><div><p class="k">大会</p><p class="v r">${fmt(ev.length)}</p></div><div><p class="k">試合</p><p class="v">${fmt(nb)}</p></div></div></div>
    <div class="list">${out}</div></main>`;
}
// 選手一覧には柔術家を入れない（ユーザーの指示 2026-12-09）：柔術・グラップリング以外の試合が1つもない選手は出さず、それ以外の試合の数で並べる（検索では見つかる）
const NOTBJJ = b => !/^(柔術|グラップリング)$/.test(b[11]||'');
let TOPF=null;
function topFighters(){ if(TOPF) return TOPF; return TOPF=(D.meta.topf||[]).filter(id=>D.fighters[id]); }
function nTop(){ let n=0; for(const id in D.fighters) if((D.fighters[id][5]||0)>0) n++; return n; }
function vFighters(){
  const ids = topFighters().slice(0,120);
  return `<main class="wrap"><div class="sh"><h1>選手</h1><span class="aside" style="font-weight:500">${fmt(nTop())}人</span></div>
    <form class="fsearch" id="fform" role="search"><label for="fq" style="position:absolute;left:-9999px">選手名で探す</label><input id="fq" type="search" placeholder="選手名で探す（日本語・英語）" autocomplete="off"></form>
    <div class="pgrid" id="flist">${fcards(ids)}</div></main>`;
}
function fcards(ids){ return ids.map(id=>{ const f=D.fighters[id]; return `<a href="#f-${esc(id)}"><b>${esc(f[0]||f[1])}</b><span>${f[0]?esc(f[1])+'　':''}${(D.fighters[id][4]||0)?(D.fighters[id][4])+'試合':''}${f[3]?`${(D.fighters[id][4]||0)?'・':''}入賞${f[3]}回`:''}</span></a>`; }).join('') || '<p class="note" style="background:var(--bg);margin:0;padding:16px">見つかりませんでした。</p>'; }
const norm = s => String(s||'').toLowerCase().replace(/[\s・･．.　\-]/g,'').replace(/[ぁ-ゖ]/g, c=>String.fromCharCode(c.charCodeAt(0)+0x60));
function searchFighters(q){ const n=norm(q); if(!n) return [];
  // ローマ字は「名字 名前」「名前 名字」のどちらの順でも見つかるように、空白で区切った語がすべて含まれていれば当たりにする
  const toks=String(q).trim().split(/[\s　]+/).map(norm).filter(Boolean);
  return Object.keys(D.fighters).filter(id=>{ const f=D.fighters[id]; const a=norm(f[0]), b=norm(f[1]);
    if(a.includes(n)||b.includes(n)) return true;
    return toks.length>1 && (toks.every(t=>a.includes(t)) || toks.every(t=>b.includes(t))); })
    .sort((a,b)=>(D.fighters[b][4]||0)-(D.fighters[a][4]||0)).slice(0,60); }
function vSearch(){
  const n = norm(query);
  const fs = searchFighters(query);
  const es = n ? D.events.filter(e=>norm(e[3]).includes(n)).slice(-60).reverse() : [];
  return `<main class="wrap"><div class="sh"><h1>「${esc(query)}」の検索結果</h1><span class="aside" style="font-weight:500">選手${fs.length}・大会${es.length}${fs.length>=60||es.length>=60?'（上位のみ）':''}</span></div>
    <h2 class="mo" style="margin-top:28px">選手</h2><div class="pgrid">${fs.length?fcards(fs):'<p class="note" style="background:var(--bg);margin:0;padding:16px">該当する選手はいません。</p>'}</div>
    <h2 class="mo" style="margin-top:36px">大会</h2><div class="list">${es.map(e=>`<a class="row" href="#e-${esc(e[0])}"><span class="d">${esc(e[1].replace(/-/g,'.').slice(2))}</span><span class="p">${esc(pl(e[2]))}</span><span class="n">${esc(evn(e))}</span><span class="c">${e[6]}試合</span></a>`).join('')||'<p class="note">該当する大会はありません。</p>'}</div></main>`;
}
function vUpcoming(){
  const today = new Date().toISOString().slice(0,10);
  const up = D.upcoming.filter(u=>u.d>=today);
  return `<main class="wrap"><div class="sh"><h1>今後の予定</h1><span class="aside" style="font-weight:500">${up.length}大会　毎日更新</span></div>
    ${up.map(u=>`<section class="ucard"><div class="h"><span class="d">${esc(u.d.replace(/-/g,'.'))}</span><b>${esc(u.n)}</b><small>${u.g==='bjj'?esc('柔術・'+(u.p||'')+'　'):''}${esc(u.v)}</small>${(u.tv||[]).length?`<small class="tv">配信・放送：${u.tv.map(t=>`<a class="u" href="${esc(t.u)}" target="_blank" rel="noopener">${esc(t.n)}</a>`).join('・')}</small>`:''}</div>
      ${u.g==='bjj'?'':u.c.length?`<ol>${u.c.map(c=>`<li${/^【中止】/.test(c[2]||'')?' style="text-decoration:line-through;opacity:.6"':''}><strong>${nameLink(c[0])}</strong><span>vs</span><strong>${nameLink(c[1])}</strong>${c[2]?`<span>${esc(c[2])}</span>`:''}</li>`).join('')}</ol>`:'<p class="note" style="padding:0 18px 14px;margin:12px 0 0">対戦カードは未発表です。</p>'}
      ${u.src&&u.src.length?`<p class="src" style="margin:0;padding:0 18px 14px">出典：${u.src.slice(0,3).map(s=>`<a href="${esc(s)}" target="_blank" rel="noopener">${esc(s.replace(/^https?:\/\//,'').slice(0,60))}</a>`).join('　')}</p>`:''}</section>`).join('')}</main>`;
}
let CH=null;
function vChamps(pk){
  if(!CH){ fetch('data/champs.json').then(r=>r.json()).then(j=>{ CH=j; route(); }); return `<main class="wrap"><p class="loading">読み込んでいます…</p></main>`; }
  const ps=[...new Set(CH.map(x=>x[0]))]; const order=[...(D.meta.first||[]),...(D.meta.world||[]),...(D.meta.standup||[])];
  ps.sort((a,b)=>{ const i=order.indexOf(a), j=order.indexOf(b); return (i<0?99:i)-(j<0?99:j)||pl(a).localeCompare(pl(b),'ja'); });
  const cur=pk||ps[0];
  const chips=`<div class="chips" id="cchips">${ps.map(p=>`<a class="lnk" href="#c-${esc(p)}" aria-current="${p===cur}">${esc(pl(p))}</a>`).join('')}</div>`;
  const divs=CH.filter(x=>x[0]===cur);
  const body=divs.map(([p,div,line])=>{ let n=0; return `<h2 class="sec">${esc(div)}</h2><div class="tbl"><table><thead><tr><th class="num">代</th><th>王者</th><th class="num">獲得日</th><th>相手</th><th>大会</th><th class="num">防衛</th></tr></thead><tbody>${line.map(c=>{ const ord=c[5]?'暫定':`${++n}`; const e=D.events.find(x=>x[0]===c[1]);
    return `<tr><td class="num">${ord}</td><td>${flink(c[2],c[3])}</td><td class="num">${esc(c[0].replace(/-/g,'.'))}</td><td>${esc(c[4])}${c[7]?`<small>（${esc(c[7])}）</small>`:''}</td><td>${e?`<a class="u" href="#e-${esc(e[0])}">${esc(e[3])}</a>`:''}</td><td class="num">${c[5]?'':c[6]}</td></tr>`; }).join('')}</tbody></table></div>`; }).join('');
  return `<main class="wrap"><div class="sh"><h1>歴代王者</h1></div><p class="sub" style="font-size:13px">このサイトに記録があるタイトルマッチ・王座決定戦の勝者を、古い順に並べたものです。記録が欠けている時期は、代や防衛回数が実際と違うことがあります。</p>${chips}${body||'<p class="sub">記録がありません。</p>'}</main>`;
}
function vAbout(){
  return `<main class="wrap"><div class="sh"><h1>このサイトについて</h1></div><div class="prose">
    <p>日本格闘技戦績録は、1989年の修斗から現在まで、日本で行われた総合格闘技（MMA）を中心に、キックボクシング・グラップリング・柔術の大会と試合の記録をまとめたデータベースです。無料で誰でも見ることができます。</p>
    <h2>記録の決め方</h2>
    <p>記録の元にしているのは、各団体の公式記録（パンクラス公式サイトの試合結果データベース、修斗の公式記録など）と、当時の報道（ゴング格闘技、BOUT REVIEW、eFight など）です。どの大会も、ページの下に出典を載せています。</p>
    <h2>日付</h2><p>日付はすべて日本時間です。海外で開かれた大会は、MMAなどの大会は現地の夜（19時ごろ）、柔術の大会は現地の朝（9時ごろ）に始まるものとして日本時間に直し、大会のページに現地時間の日付をカッコで書いています。開催地が分からない大会は、現地の日付のままです。</p>
    <p>推測では埋めません。勝敗がはっきり書かれた資料がない試合は「勝敗不明」のままにしています。資料の書き方があいまいな試合には「未確定」の印をつけています。</p>
    <p>日本の資料がまだ見つかっていない試合は、海外の記録サイトの記録を日本語に直して載せています。出典欄に「海外の記録サイト」とある大会がそれです。日本の資料で確かめられたものから、順に置き換えていきます。</p>
    <h2>選手名</h2>
    <p>選手名は、出典の公式記録や報道に書かれている表記を使っています。</p>
    <h2>収録範囲</h2>
    <p>MMAの試合だけを収録しています。グラップリングだけ、キックボクシングだけ、プロレスだけの試合は含めていません。</p>
    <h2>出典</h2>
    <p>各大会ページの下に、その大会の記録の出典を載せています。</p>
    <h2>間違いを見つけたら</h2>
    <p>記録の訂正は、出典（公式サイトや当時の記事など）を添えてお知らせください。確かめたうえで直します。</p>
    <h2>お問い合わせ</h2>
    <p>記録の訂正、ご意見、そのほかのお問い合わせは、下のメールアドレスまでお送りください。</p>
    <p><b style="user-select:all">japan.mma.record@gmail.com</b></p>
    <p style="color:var(--fg3);font-size:13px">データ更新日：${esc(D.meta.built)}</p></div></main>`;
}
function notFound(){ return `<main class="wrap"><div class="sh"><h1>ページが見つかりません</h1></div><p class="note" style="margin-top:20px">リンクが古いか、まだ収録していない記録です。<a class="u" href="#top" style="color:var(--red2)">トップに戻る</a></p></main>`; }

function ticker(){
  const today = new Date().toISOString().slice(0,10);
  const ev = D.events.filter(e=>e[1]<=today&&!(D.meta.bjj||[]).includes(e[2])).slice(-10).reverse();
  const items = ev.map(e=>{ const b=mainBout(e[0]); if(!b) return ''; const t = (b[5]===1||b[5]===2) ? `${b[5]===1?b[2]:b[4]} def. ${b[5]===1?b[4]:b[2]}` : `${b[2]} vs ${b[4]}`;
    return `<a href="#e-${esc(e[0])}"><i>${esc(dshort(e[1]))}</i>${esc(e[3])}　${esc(t)}${b[6]?'（'+esc(b[6])+'）':''}</a>`; }).join('');
  $('#ticker').innerHTML = `<div class="track">${items}${items}</div>`;
}

function route(){
  if(!ready){ $('#view').innerHTML = `<main class="wrap"><p class="loading">記録を読み込んでいます…</p></main>`; return; }
  const h = decodeURIComponent(location.hash.slice(1));
  let html, nav='';
  if(!h || h==='top') html = vTop();
  else if(h.startsWith('e-')) html = vEvent(h.slice(2));
  else if(h.startsWith('f-')) html = vFighter(h.slice(2));
  else if(h.startsWith('p-')) { html = vPromotion(h.slice(2)); nav='promotions'; }
  else if(h==='events'){ html = vEvents(); nav='events'; }
  else if(h==='fighters'){ html = vFighters(); nav='fighters'; }
  else if(h==='promotions'){ html = vPromotions(); nav='promotions'; }
  else if(h==='upcoming'){ html = vUpcoming(); nav='upcoming'; }
  else if(h==='about'){ html = vAbout(); nav='about'; }
  else if(h==='champions'||h.startsWith('c-')){ html = vChamps(h.startsWith('c-')?h.slice(2):''); nav='champions'; }
  else if(h==='search'){ html = query ? vSearch() : vFighters(); }
  else html = notFound();
  if(h.startsWith('e-')) nav='events'; if(h.startsWith('f-')) nav='fighters';
  $('#view').innerHTML = html;
  if(h.startsWith('f-')){ enhanceFighter(h.slice(2)); loadPF(h.slice(2)); loadPR(h.slice(2)); }
  if(h.startsWith('e-')){ const ek=h.slice(2), ee=D.events.find(x=>x[0]===ek); if(ee&&(D.meta.bjj||[]).includes(ee[2])) bjjView(ek); else loadPodium(ek); }
  document.querySelectorAll('[data-nav]').forEach(a=>{ if(a.dataset.nav===nav) a.setAttribute('aria-current','page'); else a.removeAttribute('aria-current'); });
  // 「戻る」「進む」のときは、前に見ていた位置に戻す（管理者の指示 2026-12-16）。リンクを押して開いたときはいちばん上から
  if(restoreY!==null){ if(!html.includes('class="loading"')){ const y=restoreY; restoreY=null; [0,150,500,1200].forEach(t=>setTimeout(()=>{ if(restoreY===null && Math.abs(window.scrollY-y)>2) window.scrollTo(0,y); },t)); } }
  else window.scrollTo(0,0);
}
let SCROLL={}, userNav=false, restoreY=null;
try { history.scrollRestoration='manual'; } catch(e) {}
window.addEventListener('scroll', ()=>{ if(restoreY===null) SCROLL[location.hash||'#'] = window.scrollY; }, {passive:true});
document.addEventListener('click', ev=>{ const a=ev.target.closest&&ev.target.closest('a[href^="#"]'); if(a){ userNav=true; setTimeout(()=>{ userNav=false; }, 800); } }, true);
function doSearch(q){ query = q.trim(); if(!query) return; userNav=true; if(location.hash==='#search') route(); else location.hash='search'; }
document.addEventListener('submit', ev=>{
  const f = ev.target; ev.preventDefault();
  if(f.id==='hform') doSearch($('#hq').value);
  if(f.id==='bform') doSearch($('#bq').value);
});
document.addEventListener('click', ev=>{
  const b = ev.target.closest('#ychips button'); if(b){ evYear = b.dataset.y; route(); }
});
let ft; document.addEventListener('input', ev=>{
  if(ev.target.id==='fq'){ clearTimeout(ft); const v=ev.target.value; ft=setTimeout(()=>{ $('#flist').innerHTML = v.trim()? fcards(searchFighters(v)) : fcards(topFighters().slice(0,120)); },180); }
});
window.addEventListener('hashchange', ()=>{ const k=location.hash||'#'; restoreY = (!userNav && SCROLL[k]!=null) ? SCROLL[k] : null; userNav=false; route(); });
route();
Promise.all(['events','mb','fighters','meta','upcoming'].map(n=>fetch('data/'+n+'.json').then(r=>{ if(!r.ok) throw new Error(n); return r.json(); })))
  .then(([events,mb,fighters,meta,upcoming])=>{ Object.assign(D,{events,mb,fighters,meta,upcoming,bouts:{}}); ready=true;
    $('#ftinfo').textContent = `${fmt(events.length)}興行・${fmt(events.reduce((s,e)=>s+e[6],0))}試合を収録　データ更新日 ${meta.built}　記録の出典は各大会ページに記載`;
    ticker();
    let q0 = ''; try { q0 = new URLSearchParams(location.search).get('q') || ''; } catch(e) {}
    if (q0) { query = q0.trim(); if (location.hash !== '#search') { location.hash = 'search'; return; } }
    route(); })
  .catch(()=>{ $('#view').innerHTML = `<main class="wrap"><p class="loading">記録を読み込めませんでした。ページを再読み込みしてください。</p></main>`; });
})();
