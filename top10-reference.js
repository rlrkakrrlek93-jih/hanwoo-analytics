/* Shared by PC and mobile: one quiet line under the steer averages showing the official yearbook top 10%.
   Year and figures always come from the newest record in yearbook_top10_data.json. */
(function(){
 const f=(v,d)=>Number(v).toLocaleString('ko-KR',{minimumFractionDigits:d,maximumFractionDigits:d});
 const css='.top10-ref{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 14px;margin:0;padding:9px 14px;border:1px dashed #d9ddd3;border-radius:12px;font-size:12px;line-height:1.55;color:#76847a}'+
 '.top10-ref b{color:#4d6156;font-weight:750}.top10-ref span{white-space:nowrap}.top10-ref strong{color:#3b5145;font-weight:750;font-variant-numeric:tabular-nums}'+
 '.top10-ref small{flex-basis:100%;font-size:10.5px;color:#8b968e}.top10-ref a{color:inherit}'+
 'body[data-sex="female"] .farmer-overview .top10-ref{display:none}'+
 '.app-main .top10-ref{margin:10px 0 14px;font-size:11.5px;gap:3px 11px;padding:10px 12px}';
 const style=document.createElement('style');style.textContent=css;document.head.appendChild(style);
 function html(data){
  const r=(data?.records||[]).slice().sort((a,b)=>a.year-b.year).at(-1),t=r?.top10;
  if(!t||!['weight','rea','marbling','fat','price'].every(k=>Number.isFinite(t[k])))return '';
  const url=/^https:\/\/www\.ekape\.or\.kr\//.test(r.source_url||'')?r.source_url:'';
  const src=Number(r.year)+' 등급판정 통계연보'+(r.page?' '+Number(r.page)+'쪽':'');
  return '<div class="top10-ref" role="note"><b>참고 · '+Number(r.year)+'년 거세우 상위 10%</b>'+
   [['도체중',f(t.weight,1)+'kg'],['등심단면적',f(t.rea,1)+'㎠'],['근내지방도',f(t.marbling,1)],['등지방두께',f(t.fat,1)+'mm'],['경락단가',f(t.price,0)+'원/kg']]
    .map(([n,v])=>'<span>'+n+' <strong>'+v+'</strong></span>').join('')+
   '<small>경락가격 상위 10%의 연간 평균 · '+(url?'<a href="'+url+'" target="_blank" rel="noopener">'+src+'</a>':src)+'</small></div>';
 }
 window.hanwooTop10Html=html;
 const slot=document.getElementById('top10Ref');
 if(slot)fetch('yearbook_top10_data.json',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(d=>{const h=html(d);if(h){slot.innerHTML=h;slot.hidden=false}}).catch(()=>{});
})();
