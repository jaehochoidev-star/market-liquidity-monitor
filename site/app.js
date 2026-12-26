'use strict';
const COLORS={deposit:'#94e3b2',credit:'#ffcf86',cma:'#d7b4fb',kospi:'#a5c8ff',kosdaq:'#fa9ba7',ratio:'#ffcf86'};
const LABELS={ok:'정상 응답',stale:'지연',error:'수집 실패',no_new:'새 값 없음',unconfigured:'설정 대기'};
const NAMES={deposit:'투자자예탁금',credit:'신용융자 잔고',cma:'CMA 잔고',kospi:'코스피',kosdaq:'코스닥'};
const f=(n,d=1)=>Number(n).toLocaleString('ko-KR',{minimumFractionDigits:d,maximumFractionDigits:d});
const dayMs=86400000;
const entries=m=>Object.entries(m||{}).sort((a,b)=>a[0].localeCompare(b[0]));
const change=(series,n)=>series.length>n?(series.at(-1)[1]/series.at(-n-1)[1]-1)*100:null;
const points=(m,start,end)=>entries(m).filter(([d])=>d>=start&&d<=end);
function common(maps){
  if (!maps.length)return [];
  return Object.keys(maps[0]||{}).filter(d=>maps.every(m=>Object.hasOwn(m,d))).sort();
}
function normalize(maps,dates){
  if(!dates.length)return maps.map(()=>[]);
  return maps.map(m=>dates.map(d=>[d,100*m[d]/m[dates[0]]]));
}
function ratio(credit,deposit){return Object.fromEntries(common([credit,deposit]).map(d=>[d,100*credit[d]/deposit[d]]));}
function percentile(a,x){return a.length?100*a.filter(v=>v<=x).length/a.length:null;}
const el=(tag,text='',cls='')=>{let n=document.createElement(tag);if(text)n.textContent=text;if(cls)n.className=cls;return n;};
const svgEl=(tag,attrs={})=>{const n=document.createElementNS('http://www.w3.org/2000/svg',tag);Object.entries(attrs).forEach(([k,v])=>n.setAttribute(k,v));return n;};
function chart(target,title,lines,unit){
  const node=document.getElementById(target);node.replaceChildren(el('h3',title));
  const valid=lines.filter(l=>l.data.length);
  if(!valid.length){node.append(el('div','실제 관측값을 기다리고 있습니다.','empty'));return;}
  const legend=el('div','','legend');valid.forEach(l=>{const x=el('span');const i=el('i');i.style.background=l.color;x.append(i,document.createTextNode(l.name));legend.append(x)});node.append(legend);
  const all=valid.flatMap(l=>l.data), dates=all.map(p=>Date.parse(p[0])), vals=all.map(p=>p[1]);
  const start=Math.min(...dates),end=Math.max(...dates), min=Math.min(...vals),max=Math.max(...vals);
  const pad=max===min?Math.max(Math.abs(max)*.03,1):(max-min)*.10;
  const lo=Math.max(0,min-pad),hi=max+pad,W=900,H=240,left=70,right=12,top=12,bottom=35;
  const x=d=>left+(Date.parse(d)-start)/(end-start||dayMs)*(W-left-right);
  const y=v=>top+(hi-v)/(hi-lo||1)*(H-top-bottom);
  const svg=svgEl('svg',{viewBox:'0 0 '+W+' '+H,role:'img','aria-label':title+' '+unit});
  for(let j=0;j<=4;j++){let v=lo+(hi-lo)*j/4,yy=y(v);svg.append(svgEl('line',{x1:left,x2:W-right,y1:yy,y2:yy,stroke:'#34494a','stroke-width':1}));
    const t=svgEl('text',{x:left-7,y:yy+4,'text-anchor':'end',fill:'#a2b8b4','font-size':12});t.textContent=f(v,1);svg.append(t);}
  [0,.25,.5,.75,1].forEach(t=>{const d=new Date(start+(end-start)*t).toISOString().slice(0,10),p=svgEl('text',{x:left+(W-left-right)*t,y:H-10,fill:'#a2b8b4','font-size':12,'text-anchor':t===0?'start':t===1?'end':'middle'});p.textContent=d;svg.append(p);});
  valid.forEach(l=>{let prev=null,path='';
    l.data.forEach(([d,v])=>{path+=(prev===null||Date.parse(d)-Date.parse(prev)>14*dayMs?'M':'L')+x(d).toFixed(2)+' '+y(v).toFixed(2)+' ';prev=d;});
    svg.append(svgEl('path',{d:path,fill:'none',stroke:l.color,'stroke-width':'2.5','stroke-linecap':'round','stroke-linejoin':'round'}));
    const [d,v]=l.data.at(-1);const dot=svgEl('circle',{cx:x(d),cy:y(v),r:4,fill:l.color});const label=svgEl('title');label.textContent=l.name+' '+d+' '+f(v)+' '+unit;dot.append(label);svg.append(dot);
  });node.append(svg);
}
function makeCard(name,s){
  const xs=entries(s.observations),last=xs.at(-1),box=el('article','','card');
  box.append(el('h3',NAMES[name]),el('div',last?f(s.unit==='KRW'?last[1]/1e12:last[1],s.unit==='KRW'?2:2)+(s.unit==='KRW'?'조':''):'—','value'),
    el('small',last?'기준 '+last[0]:'미수집'),el('small',LABELS[s.status]||'상태 미확인'));
  const delta=el('div','','delta');
  [5,20].forEach(n=>{let v=change(xs,n);delta.append(el('span',n+'일 '+(v===null?'—':(v>=0?'+':'')+f(v,2)+'%'),v===null?'muted':v>=0?'positive':'negative'));});
  box.append(delta);return box;
}
function render(data,days){
  const ss=data.series,maps=Object.fromEntries(Object.keys(NAMES).map(k=>[k,ss[k].observations||{}]));
  const all=Object.values(maps).flatMap(m=>Object.keys(m)).sort(),end=all.at(-1)||new Date().toISOString().slice(0,10);
  const start=days?new Date(Date.parse(end)-days*dayMs).toISOString().slice(0,10):all[0]||end;
  document.getElementById('update').textContent=data.updated_at?'최근 수집 시도 '+data.updated_at.slice(0,19).replace('T',' ')+' KST':'최근 수집 시도 없음';
  document.getElementById('notice').textContent=all.length?'지표마다 공개일이 다를 수 있습니다. 기준일과 갱신 상태를 확인하세요.':'실제 데이터 아직 없음 · 공공데이터 인증키 등록 및 최초 수집 대기 중입니다.';
  document.getElementById('cards').replaceChildren(...Object.keys(NAMES).map(k=>makeCard(k,ss[k])));
  document.getElementById('period').textContent=all.length?start+' ~ '+end+' · 빈 날짜를 0이나 전일 값으로 채우지 않습니다.':'실자료가 수집되면 조회 기간 선택이 적용됩니다.';
  chart('amountChart','시장 자금 잔고 (조원)', ['deposit','credit','cma'].map(k=>({name:NAMES[k],color:COLORS[k],data:points(maps[k],start,end).map(([d,v])=>[d,v/1e12])})),'조원');
  const idxKeys=['deposit','kospi','kosdaq'],ds=common(idxKeys.map(k=>maps[k])).filter(d=>d>=start&&d<=end);
  const normalized=normalize(idxKeys.map(k=>maps[k]),ds);
  chart('indexChart','예탁금과 코스피·코스닥 비교 (동일 시작일 = 100)',idxKeys.map((k,i)=>({name:NAMES[k],color:COLORS[k],data:normalized[i]})),'지수(시작 100)');
  const rm=ratio(maps.credit,maps.deposit),rr=entries(rm),last=rr.at(-1),risk=document.getElementById('riskStats');risk.replaceChildren();
  function stat(title,value){const p=el('div');p.append(el('small',title),el('b',value));risk.append(p)}
  stat('최신 공통 기준일',last?last[0]:'—');stat('신용융자/예탁금',last?f(last[1],2)+'%':'—');
  stat('최근 3년 이내 관측값 백분위',last&&rr.length>=60?f(percentile(rr.filter(([d])=>d>=new Date(Date.parse(last[0])-1096*dayMs).toISOString().slice(0,10)).map(x=>x[1]),last[1]),1)+'%':'—');
  chart('riskChart','신용융자 / 예탁금 (%)',[{name:'레버리지 비율',color:COLORS.ratio,data:points(rm,start,end)}],'%');
  const tbody=document.getElementById('status');tbody.replaceChildren();
  Object.keys(NAMES).forEach(k=>{const s=ss[k],row=el('tr'),latest=entries(s.observations).at(-1);[NAMES[k],latest?.[0]||'—',String(Object.keys(s.observations).length), (LABELS[s.status]||'미확인')+' · '+s.detail,s.last_success?.slice(0,19).replace('T',' ')||'—'].forEach(v=>row.append(el('td',v)));tbody.append(row);});
}
if(typeof module!=='undefined')module.exports={entries,change,common,normalize,ratio,percentile};
if(typeof document!=='undefined'){
 let model=null,days=365;
 document.getElementById('ranges').addEventListener('click',e=>{const b=e.target.closest('button[data-days]');if(!b)return;days=Number(b.dataset.days);document.querySelectorAll('#ranges button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));if(model)render(model,days);});
 fetch('./data/history.json',{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error('HTTP');return r.json()}).then(d=>{if(d.schema_version!==1)throw Error('schema');model=d;render(model,days)}).catch(()=>{document.getElementById('notice').textContent='데이터를 불러오지 못했습니다. 갱신 상태를 확인해 주세요.';});
}
