(function(){
'use strict';
const source='https://www.ekapepia.com/v3/price/livestock/cow/producer.do';
const regionSource='https://xn--e20bw05b.kr/dashboard/main';
const fmt=n=>new Intl.NumberFormat('ko-KR').format(n*1000)+'원';
const valid=r=>r&&r.region==='전국'&&/^20\d{2}-\d{2}-\d{2}$/.test(r.date)&&['male_6_7','female_6_7'].every(k=>Number.isFinite(r[k])&&r[k]>=500&&r[k]<=15000);
const safe=v=>String(v??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
const el=document.createElement('section');el.id='calfPrices';el.className='tc-calf-desktop';el.setAttribute('aria-label','한우 송아지 전국 평균가격');
el.innerHTML='<h2>한우 송아지 전국 평균가격</h2><p>공식 송아지 가격 불러오는 중…</p>';
const semen=document.querySelector('#semenSalesScope');
if(semen&&semen.parentNode)semen.insertAdjacentElement('beforebegin',el);
else{
 const market=document.querySelector('#marketScope');
 if(market&&market.parentNode)market.insertAdjacentElement('afterend',el);
 else(document.querySelector('main')||document.body).append(el);
}
let selectedSex='male',cachedData=null,forecastData=null;
function updateHistory(){
 const target=document.querySelector('#calfHistoryDesktop');
 if(!target||!cachedData)return;
 target.innerHTML=window.HanwooCalfChart?.render(cachedData,selectedSex,false,forecastData)||'<p>월별 송아지 가격표를 불러오지 못했습니다.</p>';
 el.querySelectorAll('[data-calf-sex]').forEach(btn=>btn.setAttribute('aria-pressed',String(btn.dataset.calfSex===selectedSex)));
}
el.addEventListener('click',event=>{
 const btn=event.target.closest('[data-calf-sex]');
 if(!btn)return;
 selectedSex=btn.dataset.calfSex==='female'?'female':'male';
 updateHistory();
});
function draw(data){
 const arr=(data?.records||[]).filter(valid).sort((a,b)=>a.date.localeCompare(b.date));const item=arr.at(-1);
 if(!item){el.innerHTML='<h2>한우 송아지 전국 평균가격</h2><p>공식 가격 확인 중입니다. <a href="'+source+'" target="_blank" rel="noopener noreferrer">공식 산지가격 페이지</a></p>';return}
 const month=(data.monthly_reference||[]).filter(x=>x.region==='전국'&&/^20\d{2}-\d{2}$/.test(x.month)&&Number.isFinite(x.male_6_7)&&Number.isFinite(x.female_6_7)).sort((a,b)=>a.month.localeCompare(b.month)).at(-1);
 const surveyNote=safe(item.date.slice(5).replace('-','.'))+' 가축시장 조사 · 전국 · 6~7개월령';
 const chartMale=month?window.HanwooCalfChart?.seriesValue(data,month.month,'male_6_7'):null;
 const chartFemale=month?window.HanwooCalfChart?.seriesValue(data,month.month,'female_6_7'):null;
 const gapNote=(Number.isFinite(chartMale)&&chartMale!==month.male_6_7)||(Number.isFinite(chartFemale)&&chartFemale!==month.female_6_7)
  ?'같은 달 그래프 값(재집계)은 수 '+fmt(chartMale)+' · 암 '+fmt(chartFemale)+'으로, 집계 방식이 달라 차이가 있습니다.'
  :'일별 조사 가격과 월평균은 서로 다른 집계기간입니다.';
 el.innerHTML='<div class="tc-calf-head"><div><div class="tc-calf-eyebrow">CALF PRICE · OFFICIAL MARKET SURVEY</div><h2>한우 송아지 전국 평균가격</h2><p>6~7개월령 · 가축시장 조사 · 수송아지/암송아지</p></div><div class="tc-calf-date">최근 조사일 '+safe(item.date.replaceAll('-','.'))+'</div></div>'+
 '<div class="tc-calf-cards"><article><span>수송아지 · 최근 조사일 가격</span><strong>'+fmt(item.male_6_7)+'</strong><small>'+surveyNote+'</small></article><article class="female"><span>암송아지 · 최근 조사일 가격</span><strong>'+fmt(item.female_6_7)+'</strong><small>'+surveyNote+'</small></article></div>'+
 '<div class="tc-calf-lower"><div class="tc-calf-plot"><strong>2024~2026년 송아지 가격 흐름 · 연도별 월간 비교</strong><div class="tc-calf-sex-picker" role="group" aria-label="송아지 가격 성별"><button type="button" data-calf-sex="male" aria-pressed="true">수송아지</button><button type="button" data-calf-sex="female" aria-pressed="false">암송아지</button></div><div id="calfHistoryDesktop"></div></div>'+
 '<aside><strong>공식 발표 월평균</strong><p>'+(month?safe(month.month.replace('-','년 ')+'월'):'확인 중')+'</p><div>수송아지 <b>'+(month?fmt(month.male_6_7):'—')+'</b></div><div>암송아지 <b>'+(month?fmt(month.female_6_7):'—')+'</b></div><small>'+gapNote+'</small></aside></div>'+
 '<div class="tc-calf-foot"><p>지역별은 전국 조사와 동일 기준의 검증된 집계가 아직 없어 임의 평균을 표시하지 않습니다.</p><div><a href="'+regionSource+'" target="_blank" rel="noopener noreferrer">지역 가축시장 확인</a><a href="'+source+'" target="_blank" rel="noopener noreferrer">공식 출처</a></div></div>';
 cachedData=data;updateHistory();
}
fetch('./calf_price_data.json?v='+Date.now(),{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('HTTP '+r.status);return r.json()}).then(draw).catch(()=>draw(null));
// 6-month outlook overlay; the chart simply redraws once it arrives (optional).
fetch('./forecast_data.json?v='+Date.now(),{cache:'no-store'}).then(r=>r.ok?r.json():null).then(f=>{if(f&&f.targets){forecastData=f;updateHistory();}}).catch(()=>{});
})();
