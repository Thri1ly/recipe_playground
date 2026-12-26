"use strict";
paths.calendar='M4 5h16v16H4ZM4 10h16M8 3v4m8-4v4M8 14h2m4 0h2M8 17h2';
paths.lock='M6 10h12v10H6Zm2 0V7a4 4 0 0 1 8 0v3M12 14v2';
$('weekLink').insertAdjacentHTML('afterbegin',icon('calendar'));
const mealBoxes=[...$('meals').querySelectorAll('input')];
let weekData, weekBusy=false, dirty=false;

function monday(value='',offset=0){
 const d=value?new Date(value+'T12:00:00'):new Date();
 d.setDate(d.getDate()-(d.getDay()+6)%7+offset);
 return [String(d.getFullYear()).padStart(4,'0'),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')
}
function setWeekBusy(flag){
 weekBusy=flag;
 $('week').inert=flag;
 $('week').setAttribute('aria-busy',String(flag))
}
async function loadWeek(start=weekData?.start||monday()){
 if(weekBusy)return;
 setWeekBusy(true);
 try{showWeek(await api('weeks/'+start))}
 catch(e){$('monday').value=weekData?.start||'';fail(e)}
 finally{setWeekBusy(false)}
}
async function changeWeek(action,extra={}){
 if(weekBusy||!weekData)return;
 if(dirty&&!extra.settings)throw Error('请先保存设置或重新安排');
 setWeekBusy(true);
 try{
  const next=await api('weeks/'+weekData.start,{action,revision:weekData.revision,...extra});
  if($('sheet').open)$('sheet').close();
  showWeek(next);
 }catch(e){
  if(e.message.includes('已变化')){
   $('sheet').close();
   showWeek(await api('weeks/'+weekData.start))
  }
  fail(e)
 }finally{setWeekBusy(false)}
}
$('earlier').onclick=()=>loadWeek(monday($('monday').value,-7));
$('later').onclick=()=>loadWeek(monday($('monday').value,7));
$('today').onclick=()=>loadWeek(monday());
$('monday').onchange=e=>loadWeek(monday(e.target.value));
$('settings').oninput=()=>{dirty=true;$('apply').textContent='保存更改'};
$('settings').onsubmit=e=>{
 e.preventDefault();
 const settings={people:+$('people').value,meals:mealBoxes.filter(b=>b.checked).map(b=>b.value),
                 minutes:+$('limit').value||null,tools_ready:$('requireTools').checked};
 if(!settings.meals.length)return notify('请至少选择一个餐次');
 const generate=e.submitter?.id==='generate';
 if(weekData?.settings.meals.some(meal=>!settings.meals.includes(meal)&&weekData.slots.some(s=>s.meal===meal&&s.key))
    &&!confirm('移除餐次将清除其中未锁定的安排，继续吗？'))return;
 changeWeek(generate?'generate':'apply',{settings})
};
function showList(on){
 $('week').classList.toggle('shopping',on);
 $('showDays').classList.toggle('on',!on);
 $('showList').classList.toggle('on',on)
}
$('showDays').onclick=()=>showList(false);
$('showList').onclick=()=>showList(true);

function showWeek(w){
 weekData=w;kitchen=w.kitchen;dirty=false;
 $('apply').textContent='保存设置';
 $('monday').value=w.start;
 $('people').value=w.settings.people;
 $('limit').value=w.settings.minutes??'';
 $('requireTools').checked=w.settings.tools_ready;
 mealBoxes.forEach(b=>b.checked=w.settings.meals.includes(b.value));
 $('generate').textContent=w.saved&&w.slots.some(s=>s.key)?'保锁重排':'安排一周';
 const valid=w.slots.filter(s=>s.valid).length, locked=w.slots.filter(s=>s.locked).length;
 const conflicts=w.slots.filter(s=>s.errors.length).length;
 $('weekCount').textContent=`${w.start} 至 ${w.slots.at(-1).date.slice(5)} · 有效 ${valid}/${w.slots.length} 餐 · 锁定 ${locked}${w.saved?'　已保存':''}`;
 $('weekKitchen').textContent=`${kitchen.enabled?'启用自家声明与库存':'仅用公开证据，库存及厨具停用'}　·　忌口 ${kitchen.avoid.join('、')||'未设'}　·　过敏原 ${kitchen.allergens.join('、')||'未设'}`;
 const breakdown=Object.entries(w.excluded).map(([period,x])=>`<p class="${!x.available?'warn':''}"><b>${period==='weekday'?'工作日':'周末'}可选 ${x.available} 道</b>　${x.reasons.map(r=>esc(r.name+' '+r.count+' 道，'+r.hint)).join('。')}</p>`).join('');
 $('planInfo').innerHTML=(conflicts?`<div class="notice warn">${conflicts} 餐待处理，已从采购与营养中排除。锁餐需先解锁，再选菜或清空。</div>`:'')+
  `<details ${!w.excluded.weekday.available?'open':''}><summary>每餐一道 · 工作日 ${w.excluded.weekday.available} 道可选，周末 ${w.excluded.weekend.available} 道</summary>
  ${breakdown}<p>每餐安排一道。启用的限制缺证据时留空，一道菜可能有多项排除原因。仅核对登记成分，不能证明成品安全。</p>
  <p>先保留锁餐，逐餐按分数选菜。荤、蔬、汤、主食优先，每种库存加 3 分、共用加 2 分（各限 3 种）。同菜不同做法按同一菜品扣分。平分按餐位、轮次和编号确定。当前第 ${w.roll} 轮。</p></details>`;
 $('days').innerHTML=Object.entries(w.days).map(([date,day],i)=>`
  <article class="day"><div class="dateTag"><b>周${'一二三四五六日'[i]}</b>${date.slice(5).replace('-',' / ')}</div>
  <div class="meals">${w.slots.filter(s=>s.date===date).map(slotCard).join('')}</div>
  <details class="nutrition"><summary>${day.kcal?'已知小计约 '+[...new Set(day.kcal)].join('–')+' 千卡':'热量未知'} · 投料覆盖 ${day.covered}/${day.total} · ${w.settings.people} 人合计</summary>
  仅含份数明确且有营养依据的投料，不代表整日摄入，未计烹调损耗。${[...day.batches,...day.gaps].map(t=>'<p>'+esc(t)+'</p>').join('')}</details></article>`).join('');
 renderList(w,valid)
}

function slotCard(s){
 const opt=weekData.options[s.key],locked=s.locked;
 const act=(name,text,cls='')=>`<button class="${cls}" data-do="${name}">${text}</button>`;
 const noChoice=!weekData.excluded[s.period].available;
 const r=getRow(s.key);
 const picture=r?(r.photo?`<img class="cover" src="/static/photos/${r.key}.webp" alt="">`:art(r)):'';
 const headline=opt?act('detail',`<span class="mini">${picture}</span>${esc(s.title)}`,'recipeTitle'):esc(s.title||'尚未安排');
 return `<div class="meal ${locked?'fixed':''} ${s.errors.length?'conflict':''}" data-slot="${s.id}">
  <div class="mealTop"><b>${s.meal}</b> ${opt?esc(opt.kind):''}
  ${s.key&&(s.valid||locked)?act(locked?'unlock':'lock',icon('lock')+(locked?'解锁':'锁餐'),'lock'):''}</div>
  <div class="dishName">${headline}</div>
  ${s.errors.length?'<p class="warn">'+esc(s.errors.join('、'))+' · 未计入</p>':''}
  ${s.key?`<details><summary>${opt?'公开 '+opt.public+' / 自家 '+opt.personal:'查看原安排'}</summary>
  ${opt?esc(opt.basis+' · '+(opt.minutes?opt.minutes+' 分钟':'总时长未知')):''}
  <p>选入时 · ${esc(s.reason)}</p>${opt?.evidence.map(t=>'<p>'+esc(t)+'</p>').join('')||''}
  ${!locked&&!noChoice?act('clear','清空餐位'):''}</details>`:noChoice?'<p class="warn">无合规菜，请核对上方排除项</p>':'<small>可手选或自动安排</small>'}
  ${!locked&&!noChoice?'<div class="mealActions">'+(s.key?act('swap','换一道'):act('swap','自动选'))+act('pick','手动选菜')+'</div>':''}
  ${s.key&&noChoice&&!locked?act('clear','清空'):''}</div>`
}

$('days').onclick=e=>{
 const btn=e.target.closest('[data-do]');if(!btn)return;
 const slot=btn.closest('[data-slot]').dataset.slot, s=weekData.slots.find(x=>x.id===slot);
 const action=btn.dataset.do;
 if(action==='detail')return detail(s.key);
 if(dirty)return notify('请先保存设置或重新安排');
 if(action==='pick')return picker(s);
 changeWeek(action,{slot})
};
function picker(s){
 const all=Object.values(weekData.options).filter(x=>!x[s.period].length);
 sheet(s.date+' · '+s.meal,`<label>手动选菜<input id="filterChoice" type="search" placeholder="按菜名或编号搜索"></label><div id="choices"></div>`);
 function filter(){
  const text=$('filterChoice').value.trim();
  $('choices').innerHTML=all.filter(x=>x.title.includes(text)||x.key.includes(text)).map(x=>`<div class="row">
   <div><b>${esc(x.title)}</b> · ${x.private?'个人食谱':esc(x.key)}<br><small>${esc(x.basis)} · 公开 ${x.public} / 自家 ${x.personal}</small></div>
   <button data-pick="${esc(x.key)}">选用</button></div>`).join('')||'未找到符合限制的菜';
 }
 $('filterChoice').oninput=filter;
 $('choices').onclick=e=>{
  if(e.target.dataset.pick)changeWeek('pick',{slot:s.id,key:e.target.dataset.pick})
 };
 filter()
}

const stockText=x=>(x.stock?' · 已有待核':'')+(x.separate?' · 同名配方未确认，分列':'');
const refText=(s,unit)=>`${s.date} ${s.meal} · ${s.title} ${s.key} ${s.derived?'改良稿 ':''}L${s.line} · ${s.raw} · ${s.basis}${unit?' → '+s.amount+' '+unit:''}`;
function renderList(w,valid){
 $('showList').textContent='采购单 · 合计 '+w.items.length+' / 待核 '+w.pending.length;
 $('list').innerHTML=`<div class="heading"><h2>采购单</h2><button id="export" ${valid?'':'disabled'}>导出清单 ↓</button></div>
 <p>${valid} 餐 · ${w.settings.people} 人份计划　库存仅核名称，未扣量</p><p>公开食谱 ${w.coverage.reliable}/${w.coverage.total} 有确定份数。份数未知或为区间，按原方单列待核。</p>
 <div class="groceries">
 <h3>可合计 · ${w.items.length}</h3>
 ${w.items.map(x=>`<details><summary>${esc(x.name+stockText(x))}<strong>${x.amount} ${x.unit}</strong></summary>${x.sources.map(s=>'<p>'+esc(refText(s,x.unit))+'</p>').join('')}</details>`).join('')||'<p>暂无可精确折算的投料</p>'}
 <h3>逐项待核 · ${w.pending.length}</h3><p>保留原方用量，未计入合计</p>
 ${w.pending.map(x=>`<details><summary>${esc(x.name+stockText(x))} · ${esc(x.reason)}<small>${esc(x.source.raw)}</small></summary>
 <p>${esc(refText(x.source))}</p></details>`).join('')}</div>`;
 $('export').onclick=async()=>{
  if(dirty)return notify('请先保存设置或重新安排');
  const current=await api('weeks/'+w.start);
  if(current.revision!==w.revision){showWeek(current);return notify('本周已变化，请核对后再导出')}
  const lines=[`三餐小记 · ${w.start} · ${w.settings.people} 人 · 有效 ${valid}/${w.slots.length} 餐`,
    '库存只核名称，未扣量。空位与冲突未计入。','', '可合计'];
  for(const x of w.items)lines.push(`□ ${x.name}  ${x.amount} ${x.unit}${stockText(x)}`,...x.sources.map(s=>'  '+refText(s,x.unit)));
  lines.push('','逐项待核 · 原方用量，未计入合计');
  for(const x of w.pending)lines.push(`□ ${x.name} ${x.reason}${stockText(x)}`,'  '+refText(x.source));
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob(['\ufeff'+lines.join('\r\n')],{type:'text/plain;charset=utf-8'}));
  a.download='采购单-'+w.start+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
 }
}
