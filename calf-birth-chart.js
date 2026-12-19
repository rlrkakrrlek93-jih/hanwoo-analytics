/* Shared PC + mobile: nationwide Hanwoo calf births per month (official, 소 이력제 출생신고).
   Data: calf_birth_data.json (calf_birth_sync.py). Unpublished months stay empty; nothing is estimated. */
(function(){
'use strict';
const COLORS={'2024':'#2563eb','2025':'#e27b29','2026':'#0d9475'},EXTRA=['#8b5cf6','#64748b'];
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const nf=n=>Number(n).toLocaleString('ko-KR');
const css=".cb-wrap{color:#243449}.cb-wrap *{box-sizing:border-box}.cb-cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:14px 0}.cb-card{padding:14px;background:#f6f9fc;border-radius:12px}.cb-card small{display:block;font-size:12px;color:#687c91;margin-bottom:6px}.cb-card strong{font-size:22px;letter-spacing:-.5px}.cb-card em{display:block;font-style:normal;font-size:12px;color:#6b7f91;margin-top:5px}.cb-card .up{color:#c2410c}.cb-card .down{color:#1d4ed8}.cb-tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0 10px;font-size:13px}.cb-tools button{font:inherit;font-size:13px;font-weight:700;padding:6px 12px;border:1px solid #d6e1eb;border-radius:9px;background:#f8fafc;color:#3b5168;cursor:pointer}.cb-tools button[aria-pressed=true]{background:#28466a;border-color:#28466a;color:#fff}.cb-tools .cb-sep{width:1px;height:20px;background:#dbe4ec;margin:0 4px}.cb-tools .cb-year{display:inline-flex;align-items:center;gap:6px}.cb-tools .cb-year i{width:9px;height:9px;border-radius:50%;display:inline-block}.cb-scroll{overflow-x:auto}.cb-scroll svg{display:block;width:100%;min-width:560px;height:auto}.cb-note{padding:11px 14px;background:#f4f7fa;border-left:3px solid #8da8c2;border-radius:4px;line-height:1.8;font-size:12px;color:#526579;margin-top:12px}.cb-table{overflow-x:auto;margin-top:12px;border:1px solid #e2eaf2;border-radius:12px}.cb-table table{width:100%;border-collapse:collapse;font-size:12px}.cb-table th,.cb-table td{padding:8px 12px;text-align:right;border-bottom:1px solid #e7eef4;white-space:nowrap;font-variant-numeric:tabular-nums}.cb-table th:first-child,.cb-table td:first-child{text-align:left}.cb-table thead th{background:#eef4fa}.cb-table tfoot td{font-weight:800;background:#f7fafd}.cb-table .cb-miss{color:#a4afbd}.cb-src{font-size:12px;color:#708196;line-height:1.8;margin-top:10px}.cb-src a{color:#176b9c}.cb-empty{padding:16px 0;color:#9b3c31;font-size:13px}.cb-compact .cb-cards{grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}.cb-compact .cb-card{padding:10px 8px}.cb-compact .cb-card small,.cb-compact .cb-card em{font-size:10.5px}.cb-compact .cb-card strong{font-size:16px!important}.cb-compact .cb-tools button{padding:5px 9px;font-size:12px}@media(max-width:680px){.cb-wrap:not(.cb-compact) .cb-cards{grid-template-columns:1fr}.cb-card strong{font-size:20px}.cb-scroll svg{min-width:0}}";
let styled=false;
function style(){if(styled)return;styled=true;const s=document.createElement('style');s.textContent=css;document.head.append(s);}
const state={sex:'total',years:null,labels:true};
const SEX={total:'전체',female:'암',male:'수'};
function valid(d){
 const r=Array.isArray(d?.records)?d.records:[];
 return r.filter(x=>/^20\d{2}-(0[1-9]|1[0-2])$/.test(x.month||'')&&Number.isInteger(x.total)&&Number.isInteger(x.female)&&Number.isInteger(x.male)&&x.female+x.male===x.total)
  .sort((a,b)=>a.month.localeCompare(b.month));
}
const color=(y,years)=>COLORS[y]||EXTRA[Math.max(0,years.indexOf(y)-3)%EXTRA.length];
function chart(rows,years,compact){
 const key=state.sex,W=compact?360:960,H=compact?230:330,L=compact?34:70,R=compact?10:24,T=compact?16:22,B=compact?30:40;
 const x=m=>L+(m-1)*(W-L-R)/11;
 const shown=rows.filter(r=>state.years.has(r.month.slice(0,4)));
 const vals=shown.map(r=>r[key]);
 if(!vals.length)return '<svg viewBox="0 0 '+W+' '+H+'"><text x="'+W/2+'" y="'+H/2+'" text-anchor="middle" fill="#61758a" font-size="14">비교할 연도를 선택하세요.</text></svg>';
 const lo=Math.min(...vals),hi=Math.max(...vals),step=hi-lo>60000?20000:10000;
 const min=Math.max(0,Math.floor(lo/step)*step),max=Math.ceil(hi/step)*step+(hi%step>step*.8?step:0),y=v=>H-B-(v-min)/(max-min)*(H-T-B);
 const fs=compact?9:12;let g='';
 for(let k=0,v=min;v<=max;k++,v+=step){const yy=y(v);
  g+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+yy.toFixed(1)+'" y2="'+yy.toFixed(1)+'" stroke="#e3eaf1"'+(k?' stroke-dasharray="4 5"':'')+'/>'+
     '<text x="'+(L-6)+'" y="'+(yy+4).toFixed(1)+'" text-anchor="end" font-size="'+fs+'" fill="#667d91">'+(v/1000).toLocaleString('ko-KR',{maximumFractionDigits:0})+'천</text>';}
 for(let m=1;m<=12;m++)if(!compact||[1,3,5,7,9,12].includes(m))g+='<text x="'+x(m).toFixed(1)+'" y="'+(H-B+(compact?18:24))+'" text-anchor="middle" font-size="'+fs+'" fill="#52687d">'+m+'월</text>';
 const labels=[];
 for(const yr of years){
  if(!state.years.has(yr))continue;
  const c=color(yr,years);let d='',prev=0,dots='';
  for(let m=1;m<=12;m++){
   const r=rows.find(v=>v.month===yr+'-'+String(m).padStart(2,'0'));if(!r)continue;
   const v=r[key];d+=(d&&m===prev+1?' L':' M')+x(m).toFixed(1)+' '+y(v).toFixed(1);prev=m;
   dots+='<circle cx="'+x(m).toFixed(1)+'" cy="'+y(v).toFixed(1)+'" r="'+(compact?3:3.8)+'" fill="#fff" stroke="'+c+'" stroke-width="2.1" data-calf-birth-point data-year="'+yr+'" data-month="'+m+'"><title>'+esc(yr+'년 '+m+'월 한우 송아지 출생 ('+SEX[key]+') '+nf(v)+'두')+'</title></circle>';
   labels.push({m,v,yr,c,py:y(v)});
  }
  if(d)g+='<path d="'+d.trim()+'" fill="none" stroke="'+c+'" stroke-width="'+(compact?2.2:3)+'" stroke-linecap="round" stroke-linejoin="round" data-year="'+yr+'"/>'+dots;
 }
 if(state.labels&&!compact){
  for(let m=1;m<=12;m++){
   const at=labels.filter(l=>l.m===m).sort((a,b)=>a.py-b.py);let last=-1e9;
   for(const l of at){const ly=Math.max(l.py-10,last+15);last=ly;
    g+='<text x="'+x(m).toFixed(1)+'" y="'+ly.toFixed(1)+'" text-anchor="middle" font-size="10.5" font-weight="750" fill="'+l.c+'" stroke="#fff" stroke-width="3.2" paint-order="stroke" data-calf-birth-label>'+(l.v/1000).toLocaleString('ko-KR',{minimumFractionDigits:1,maximumFractionDigits:1})+'</text>';}
  }
 }
 return '<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="1~12월 기준 연도별 한우 송아지 출생두수 비교">'+g+'</svg>';
}
function table(rows,years){
 const head='<tr><th>월</th>'+years.map(y=>'<th>'+y+'년</th>').join('')+'</tr>';
 let body='';
 for(let m=1;m<=12;m++){
  body+='<tr><td>'+m+'월</td>'+years.map(y=>{const r=rows.find(v=>v.month===y+'-'+String(m).padStart(2,'0'));
   return r?'<td title="암 '+nf(r.female)+' · 수 '+nf(r.male)+'">'+nf(r[state.sex])+'</td>':'<td class="cb-miss">미발표</td>';}).join('')+'</tr>';
 }
 const foot='<tr><td>합계</td>'+years.map(y=>{const s=rows.filter(r=>r.month.startsWith(y+'-'));
  return '<td>'+(s.length?nf(s.reduce((a,r)=>a+r[state.sex],0))+(s.length<12?' <small>('+s.length+'개월)</small>':''):'—')+'</td>';}).join('')+'</tr>';
 return '<div class="cb-table"><table><thead>'+head+'</thead><tbody>'+body+'</tbody><tfoot>'+foot+'</tfoot></table></div>';
}
function render(data,compact=false){
 const rows=valid(data);
 if(!rows.length)return '<div class="cb-empty">송아지 출생두수 공식 자료를 불러오지 못했습니다. 추정값은 표시하지 않습니다.</div>';
 const years=[...new Set(rows.map(r=>r.month.slice(0,4)))].sort();
 if(!state.years)state.years=new Set(years);
 const last=rows.at(-1),lm=Number(last.month.slice(5)),ly=last.month.slice(0,4);
 const yoyRow=rows.find(r=>r.month===(Number(ly)-1)+last.month.slice(4));
 const k=state.sex,yoy=yoyRow?(last[k]-yoyRow[k])/yoyRow[k]*100:null;
 const ytd=rows.filter(r=>r.month.startsWith(ly+'-')).reduce((a,r)=>a+r[k],0);
 const ytdPrev=rows.filter(r=>r.month.startsWith((Number(ly)-1)+'-')&&Number(r.month.slice(5))<=lm).reduce((a,r)=>a+r[k],0);
 const ytdChg=ytdPrev?(ytd-ytdPrev)/ytdPrev*100:null;
 const pct=v=>v==null?'비교 자료 없음':'<span class="'+(v>=0?'up':'down')+'">'+(v>=0?'+':'')+v.toFixed(1)+'%</span>';
 const sexLabel=k==='total'?'':' ('+SEX[k]+')';
 const cards='<div class="cb-cards">'+
  '<div class="cb-card"><small>'+ly+'년 '+lm+'월 출생'+sexLabel+'</small><strong>'+nf(last[k])+'두</strong><em>암 '+nf(last.female)+' · 수 '+nf(last.male)+'</em></div>'+
  '<div class="cb-card"><small>전년 같은 달 대비</small><strong>'+pct(yoy)+'</strong><em>'+(yoyRow?(Number(ly)-1)+'년 '+lm+'월 '+nf(yoyRow[k])+'두':'')+'</em></div>'+
  '<div class="cb-card"><small>'+ly+'년 1~'+lm+'월 누적'+sexLabel+'</small><strong>'+nf(ytd)+'두</strong><em>전년 같은 기간 대비 '+pct(ytdChg)+'</em></div></div>';
 const tools='<div class="cb-tools" role="group" aria-label="송아지 출생두수 보기 선택">'+
  Object.entries(SEX).map(([v,l])=>'<button type="button" data-calf-birth-sex="'+v+'" aria-pressed="'+(k===v)+'">'+l+'</button>').join('')+
  '<span class="cb-sep"></span>'+years.map(y=>'<button type="button" class="cb-year" data-calf-birth-year="'+y+'" aria-pressed="'+state.years.has(y)+'"><i style="background:'+color(y,years)+'"></i>'+y+'</button>').join('')+
  (compact?'':'<span class="cb-sep"></span><button type="button" data-calf-birth-labels aria-pressed="'+state.labels+'">숫자 표시</button>')+'</div>';
 const note='<div class="cb-note">소 이력제 출생신고를 모은 공식 통계입니다(단위: 두, 그래프 숫자는 천 두). '+(lm<12?ly+'년은 '+lm+'월까지 발표되었고, ':'')+'출생신고는 보통 1~2달 늦게 공표되며 늦게 들어온 신고로 지난달 숫자가 조금 바뀔 수 있어 매일 전체 월을 다시 확인합니다. 송아지는 봄(3~5월)에 가장 많이 태어나는 계절성이 있어 같은 달끼리 비교하는 것이 정확합니다.</div>';
 const src='<div class="cb-src">출처: 축산물품질평가원 축산유통 통계누리 · <a href="'+esc(data.source||'https://mtrace.go.kr/statHtml/statHtml.do?conn_path=I2&orgId=323&tblId=DT_323901_A200000001')+'" target="_blank" rel="noopener noreferrer">소의 품종별 성별 출생두수 공식 원표</a> · 갱신 '+esc(data.last_success_kst||'미확인')+'</div>';
 return '<div class="cb-wrap'+(compact?' cb-compact':'')+'" data-calf-birth>'+cards+tools+'<div class="cb-scroll">'+chart(rows,years,compact)+'</div>'+(compact?'':note)+table(rows,years)+(compact?note:'')+src+'</div>';
}
// Renders into host and keeps the toggles working (PC and mobile).
function mount(host,data,compact=false){
 style();
 const paint=()=>{host.innerHTML=render(data,compact)};
 paint();
 if(host.dataset.calfBirthBound)return;host.dataset.calfBirthBound='1';
 host.addEventListener('click',ev=>{
  const b=ev.target.closest('button');if(!b||!host.contains(b))return;
  if(b.dataset.calfBirthSex){state.sex=b.dataset.calfBirthSex;}
  else if(b.dataset.calfBirthYear){const y=b.dataset.calfBirthYear;if(state.years.has(y)){if(state.years.size>1)state.years.delete(y)}else state.years.add(y);}
  else if(b.hasAttribute('data-calf-birth-labels')){state.labels=!state.labels;}
  else return;
  ev.stopPropagation();paint();
 });
}
window.HanwooCalfBirthChart=Object.freeze({render,mount,valid});
// PC page: own section right after the semen sales section (or market section).
if(!document.querySelector('.app-shell,#semenContent')){
 const start=()=>{
  style();
  const sec=document.createElement('section');sec.id='calfBirthScope';
  sec.innerHTML='<div class="cb-pane"><h2>한우 송아지 출생두수 · 연도별 월간 비교</h2><p class="cb-sub">2024년부터 1~12월을 같은 위치에 놓고 전국 한우 송아지 출생두수를 비교합니다. 번식 흐름이 실제 송아지 생산으로 이어졌는지 보는 지표입니다.</p><div class="cb-host">공식 자료 확인 중…</div></div>';
  const s=document.createElement('style');s.textContent="#calfBirthScope{max-width:1440px;margin:24px auto;padding:0 32px}#calfBirthScope .cb-pane{padding:24px;border:1px solid #e2e9f0;background:#fff;border-radius:18px;box-shadow:0 7px 25px #0d2e4a06}#calfBirthScope h2{font-size:22px;letter-spacing:-.5px;margin:0 0 8px;color:#243449}#calfBirthScope .cb-sub{font-size:13px;line-height:1.75;color:#5c7185;margin:0}@media(max-width:680px){#calfBirthScope{padding:0 14px}#calfBirthScope .cb-pane{padding:16px}#calfBirthScope h2{font-size:19px}}";document.head.append(s);
  const after=document.querySelector('#semenSalesScope')||document.querySelector('#marketScope');
  if(after&&after.parentNode)after.parentNode.insertBefore(sec,after.nextSibling);
  else{const admin=document.querySelector('#hanwooAdminDetails');if(admin&&admin.parentNode)admin.parentNode.insertBefore(sec,admin);else (document.querySelector('main')||document.body).append(sec);}
  const host=sec.querySelector('.cb-host');
  fetch('calf_birth_data.json?check='+Date.now(),{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('HTTP '+r.status);return r.json()})
   .then(d=>mount(host,d,false)).catch(e=>{host.innerHTML='<div class="cb-empty">송아지 출생두수 공식 자료를 불러오지 못했습니다 ('+esc(e.message)+'). 추정값은 표시하지 않습니다.</div>'});
 };
 // semen_sales_chart.js mounts on its own; wait for it so the order stays semen → births.
 const go=()=>setTimeout(start,0);
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',go);else go();
}
})();
