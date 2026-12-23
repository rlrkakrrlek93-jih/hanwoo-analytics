/* Shared by PC and mobile: official yearbook top 10% (steers) shown inside the matching average cards.
   Year and figures always come from the newest record in yearbook_top10_data.json. */
(function(){
 const f=(v,d)=>Number(v).toLocaleString('ko-KR',{minimumFractionDigits:d,maximumFractionDigits:d});
 const FMT={weight:v=>f(v,1)+' kg',price:v=>f(v,0)+' 원',marbling:v=>'No. '+f(v,1),rea:v=>f(v,1)+' ㎠',fat:v=>f(v,1)+' mm'};
 const css='.has-top10{position:relative}'+
 '.top10-in{position:absolute;right:16px;top:50%;transform:translateY(-50%);text-align:right;line-height:1.4;padding-left:12px;border-left:1px solid #e3e7df;white-space:nowrap}'+
 '.top10-in small,.farmer-mini .top10-in small{display:block;font-size:10.5px;font-weight:600;color:#8b968e;letter-spacing:0}'+
 '.top10-in b{display:block;margin-top:3px;font-size:15px;font-weight:750;color:#5d7266;letter-spacing:-.2px;font-variant-numeric:tabular-nums}'+
 '.farmer-mini .top10-in b{font-size:14px;margin-top:2px}'+
 'body[data-sex="female"] .farmer-overview .top10-in,body[data-sex="female"] .top10-note{display:none}'+
 '.top10-note{font-size:11px;color:#8b968e}.top10-note a{color:inherit}'+
 '@media(max-width:1100px) and (min-width:851px){.farmer-overview .top10-in{position:static;transform:none;text-align:left;border-left:0;padding:0;margin-top:6px}.farmer-overview .top10-in small,.farmer-overview .top10-in b{display:inline;margin:0 5px 0 0;font-size:11px}}'+
 '.app-main .stat-card .top10-in{top:18px;right:14px;transform:none;border-left:0;padding-left:0}.app-main .stat-card .top10-in b{font-size:13px;margin-top:1px}'+
 '.app-main .top10-in small{font-size:10px}.app-main .top10-note{display:block;margin:9px 3px 2px;font-size:10.5px;line-height:1.5}'+
 '.app-main .quality-mini{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:10px}'+
 '.app-main .quality-mini .top10-in{position:static;transform:none;text-align:left;border-left:0;border-top:1px solid #e3e7df;padding:6px 0 0}.app-main .quality-mini .top10-in small{color:#8b968e}.app-main .quality-mini .top10-in b{font-size:12.5px;margin-top:1px}';
 const style=document.createElement('style');style.textContent=css;document.head.appendChild(style);
 const latest=data=>(data?.records||[]).slice().sort((a,b)=>a.year-b.year).at(-1);
 function chip(data,key){
  const r=latest(data),v=r?.top10?.[key];
  if(!Number.isFinite(v))return '';
  return '<div class="top10-in"><small>'+String(Number(r.year)).slice(2)+'년 상위 10%</small><b>'+FMT[key](v)+'</b></div>';
 }
 function note(data){
  const r=latest(data);if(!r?.top10)return '';
  const url=/^https:\/\/www\.ekape\.or\.kr\//.test(r.source_url||'')?r.source_url:'',src='통계연보'+(r.page?' '+Number(r.page)+'쪽':'');
  return '<span class="top10-note">상위 10% = '+Number(r.year)+'년 경락가격 상위 10%에 든 소들의 평균 성적 (항목별 상위 10%가 아님) · '+(url?'<a href="'+url+'" target="_blank" rel="noopener">'+src+'</a>':src)+'</span>';
 }
 window.hanwooTop10={chip,note};
 const cards={weight:'quickWeight',price:'quickPrice',marbling:'quickMarbling',rea:'quickArea',fat:'quickFat'};
 if(document.getElementById('quickWeight'))fetch('yearbook_top10_data.json',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(d=>{
  if(!latest(d))return;
  for(const [key,id] of Object.entries(cards)){
   const box=document.getElementById(id)?.closest('.farmer-tile,.farmer-mini'),h=chip(d,key);
   if(box&&h){box.classList.add('has-top10');box.insertAdjacentHTML('beforeend',h)}
  }
  document.getElementById('farmerSubtitle')?.insertAdjacentHTML('afterend',note(d));
 }).catch(()=>{});
})();
