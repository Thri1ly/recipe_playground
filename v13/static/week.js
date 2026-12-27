"use strict";
paths.calendar='M4 5h16v16H4ZM4 10h16M8 3v4m8-4v4M8 14h2m4 0h2M8 17h2';
paths.lock='M6 10h12v10H6Zm2 0V7a4 4 0 0 1 8 0v3M12 14v2';
paths.basket='M3 10h18l-2 10H5L3 10Zm3 0 5-7m7 7-5-7M9 13v4m6-4v4';
$('weekLink').insertAdjacentHTML('afterbegin',icon('calendar'));
const mealBoxes=[...$('meals').querySelectorAll('input')];
const modeMenus=mealBoxes.map(b=>{
 b.closest('label').insertAdjacentHTML('afterend','<select aria-label="'+b.value+'模式"><option value="balanced">三菜一汤</option><option value="single">单菜</option></select>');
 const menu=b.closest('label').nextElementSibling;
 b.onchange=()=>menu.disabled=!b.checked;
 return menu
});
$('weekKitchen').insertAdjacentHTML('beforebegin','<button id="copySettings" type="button">沿用上周设置</button>');
function setControls(settings){
 $('people').value=settings.people;
 $('limit').value=settings.minutes??'';
 $('requireTools').checked=settings.tools_ready;
 mealBoxes.forEach((b,i)=>{
  b.checked=settings.meals.includes(b.value);
  modeMenus[i].disabled=!b.checked;
  modeMenus[i].value=settings.modes?.[b.value]||'balanced'
 })
}
$('copySettings').onclick=async()=>{
 if(weekBusy||!weekData)return;
 setWeekBusy(true);
 try{
  const previous=await api('weeks/'+monday(weekData.start,-7));
  if(!previous.saved)return notify('上周尚未保存设置');
  setControls(previous.settings);$('settings').oninput();notify('已填入上周设置，保存后生效')
 }finally{setWeekBusy(false)}
};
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
 const target=!weekData&&new URLSearchParams(location.search).get('prep');
 if(target&&/^\d{4}-\d\d-\d\d\/(早|午|晚)餐$/.test(target))start=monday(target.split('/')[0]);
 if(weekBusy)return;
 if(dirty&&weekData&&start!==weekData.start&&!confirm('切换周次将放弃未保存的设置，继续吗？')){
  $('monday').value=weekData.start;return
 }
 setWeekBusy(true);
 try{showWeek(await api('weeks/'+start))}
 catch(e){$('monday').value=weekData?.start||'';fail(e)}
 finally{setWeekBusy(false)}
 if(target&&weekData?.slots.some(s=>s.id===target))openPrep(target)
}
async function changeWeek(action,extra={}){
 if(weekBusy||!weekData)return;
 if(dirty&&!extra.settings)throw Error('请先保存设置或重新安排');
 setWeekBusy(true);
 try{
  const next=await api('weeks/'+weekData.start,{action,revision:weekData.revision,...extra});
  if($('sheet').open)$('sheet').close();
  showWeek(next);
  prepChanged();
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
 if(weekData.soup_pool)settings.modes=Object.fromEntries(mealBoxes.map((b,i)=>[b.value,modeMenus[i].value]));
 if(!settings.meals.length)return notify('请至少选择一个餐次');
 const generate=e.submitter?.id==='generate';
 const dropped=weekData.slots.filter(s=>!settings.meals.includes(s.meal)&&s.dishes.length);
 if(dropped.some(s=>s.locked))return notify('取消该餐次前，请先解锁其中的锁餐');
 if(dropped.length&&!confirm(`取消餐次会移除 ${dropped.length} 餐共 ${dropped.reduce((n,s)=>n+s.dishes.length,0)} 道菜，继续吗？`))return;
 changeWeek(generate?'generate':'apply',{settings,...(dropped.length&&!legacyWeek?{confirm_drop:true}:{})})
};
function showList(on){
 $('week').classList.toggle('shopping',on);
 $('showDays').classList.toggle('on',!on);
 $('showList').classList.toggle('on',on)
}
$('showDays').onclick=()=>showList(false);
$('showList').onclick=()=>showList(true);

// A running pre-upgrade server may still serve these static files from disk.
let legacyWeek=false;
function showWeek(w){
 legacyWeek=!w.slots[0].dishes;
 if(legacyWeek)for(const s of w.slots)s.dishes=s.key?[{key:s.key,title:s.title,reason:s.reason,errors:s.errors,valid:s.valid}]:[];
 weekData=w;kitchen=w.kitchen;kitchenRevision=w.kitchen_revision;dirty=false;
 $('apply').textContent='保存设置';
 $('monday').value=w.start;
 setControls(w.settings);
 modeMenus.forEach(m=>m.hidden=!w.soup_pool);
 $('copySettings').hidden=!w.soup_pool;
 $('generate').textContent=w.saved&&w.slots.some(s=>s.dishes.length)?'保锁重排':'安排一周';
 const valid=w.slots.filter(s=>s.valid).length, locked=w.slots.filter(s=>s.locked).length;
 const dishes=w.slots.flatMap(s=>s.dishes), count=dishes.filter(d=>d.valid).length;
 const conflicts=dishes.length-count;
 $('weekCount').textContent=`${w.start} 至 ${w.slots.at(-1).date.slice(5)} · 有效 ${valid}/${w.slots.length} 餐 · 计入 ${count} 道 · 锁定 ${locked}${w.saved?'　已保存':''}`;
 $('weekKitchen').textContent=`${kitchen.enabled?'自家声明已启用':'仅用公开证据，库存及厨具停用'} · 忌口 ${kitchen.avoid.join('、')||'未设'} · 过敏原 ${kitchen.allergens.join('、')||'未设'}`;
 const breakdown=Object.entries(w.excluded).map(([period,x])=>`<p class="${!x.available?'warn':''}"><b>${period==='weekday'?'工作日':'周末'}可选 ${x.available} 道</b>　${x.reasons.map(r=>esc(r.name+' '+r.count+' 道，'+r.hint)).join('。')}</p>`).join('');
 $('planInfo').innerHTML=planSummary(w,conflicts,breakdown);
 $('days').innerHTML='<div class="dayJump" aria-label="跳到指定日期">'+[...'一二三四五六日'].map((d,i)=>'<button data-day="'+i+'">周'+d+'</button>').join('')+'</div>'+Object.entries(w.days).map(([date,day],i)=>`
  <article class="day"><div class="dateTag"><b>周${'一二三四五六日'[i]}</b>${date.slice(5).replace('-',' / ')}</div>
  <div class="meals">${w.slots.filter(s=>s.date===date).map(slotCard).join('')}</div>
  <div class="nutrition">${overview(day,'全天已知小计')}</div></article>`).join('');
 renderList(w,valid,count);
 showAttention()
}

function spanRange(values){
 if(!values)return '未知';
 return [...new Set(values.map(v=>{
  const [a,b=1]=String(v).split('/');
  return Number((a/b).toFixed(2))
 }))].join('–')
}
function known(n){
 return (n.subtotal?'约 '+spanRange(n.subtotal.kcal)+' 千卡':'能量未知')+' · 投料 '+n.covered+'/'+n.total
}
function nutrients(n){
 const v=n.subtotal;
 const missing=Object.entries(n.missing||{}).map(([k,num])=>esc(k)+' '+num+' 项').join('，');
 return (v?'<p>蛋白质 '+spanRange(v.proteinG)+' g · 脂肪 '+spanRange(v.fatG)+' g · 碳水 '+spanRange(v.carbG)+' g</p>':'')+
  (missing?'<p>未计入 · '+missing+'</p>':'')
}
function overview(data,label){
 const n=data.nutrition, f=data.structure;
 if(!n||!f)return '';
 const tags=Object.entries(f.groups).map(([k,num])=>'<span>'+esc(k)+' '+num+'</span>').join('');
 return `<details class="totals"><summary>${label} · 已核 ${n.known_dishes}/${n.valid_dishes} 道 · ${known(n)}</summary>
  ${nutrients(n)}<div class="foodGroups">${tags}</div>
  <p>${esc(f.staple)} · 另核 ${esc(f.missing.filter(x=>x!=='主食').join('、')||'实际份量')}</p>
  <p>按主料统计道次，含汤。整桌仅计份数可靠的已核投料，未计烹调损耗，不能判断个人摄入。</p>
  ${f.reasons.filter(t=>t.includes(' · ')).map(t=>'<p>'+esc(t)+'</p>').join('')}
  </details>`
}
function dishEvidence(d,opt){
 const f=opt?.features, n=d.nutrition, batch=d.batch_nutrition;
 if(!n||!batch||!f)return '';
 const sources=batch.sources.map(x=>`<p>L${x.line} ${esc(x.name)} · ${x.missing?esc(x.missing):
  esc((x.proxy||x.food)+' · '+x.via+' · 约 '+spanRange(x.massG)+' g')+' · <a target="_blank" rel="noopener noreferrer" href="https://fdc.nal.usda.gov/food-details/'+esc(x.fdc)+'/nutrients">FDC '+esc(x.fdc)+' ↗</a>'}</p>`).join('');
 return `<p>${esc(f.mains.map(m=>m.name+' '+m.amount+' L'+m.line).join('、'))}</p>
  ${f.soup?'<p>汤液 L'+f.liquids.map(x=>x.line).join('、')+' · 加热 L'+f.heat_lines.join('、')+'</p>':''}
  ${f.flags.length?'<p class="warn">'+esc(f.flags.join('、'))+'</p>':''}
  <p>${esc(d.scale_basis)}</p><b>整桌计入 · ${known(n)}</b>${nutrients(n)}
  <details><summary>原谱参考 · ${known(batch)}</summary>
  <p>单菜原量，未乘系数，不另行累计。USDA 可食部估算，代理食品、规格与实际配方可有差异。</p>
  ${nutrients(batch)}${sources}</details>`
}
function planSummary(w,conflicts,breakdown){
 const p=w.soup_pool, completed=w.slots.filter(s=>s.complete).length;
 const warning=conflicts?`<div class="notice warn">${conflicts} 道菜待处理，已从采购与营养中排除。锁餐请先解锁。</div>`:'';
 if(!p)return warning+breakdown;
 return warning+`<div class="balanceHead"><div><b>已配齐 ${completed}/${w.slots.length} 餐</b>
  · 汤池 ${p.total} 种 · 工作日 ${p.weekday} / 周末 ${p.weekend}
  ${Object.keys(w.repeated_soups).length?' · 复用 '+esc(Object.keys(w.repeated_soups).join('、')):''}</div>
  <details ${!w.excluded.weekday.available?'open':''}><summary>搭配依据与排除项</summary>
  <p>保留手选和锁定菜，补齐部分锁餐。三菜含蛋白来源和蔬菜主菜，第三道优先补足食物组，汤一起评估。蔬菜位可含肉，不能据此判断素食或过敏风险。</p>
  <p>优先轮换主料，兼顾库存与共用，避免叠加重盐、油炸。自动选菜避开相邻餐同菜，同汤至少隔两天。第 ${w.roll} 轮。</p>
  <p>参考<a target="_blank" rel="noopener noreferrer" href="${esc(w.guide)}">平衡膳食八准则 ↗</a>，菜数和评分是应用规则。按每道菜核查工作日时间，硬限制缺证据留空，排除项可重叠。</p>
  ${breakdown}</details></div>
  <p class="guidance">${esc(w.structure.staple)} · 另核 ${esc(w.structure.missing.filter(x=>x!=='主食').join('、')||'实际份量')}。合餐至少一份原谱，份数未知单列待核。已知小计不代表摄入。</p>
  ${overview(w,'全周已知小计')}`
}
function slotCard(s){
 const {dishes,locked}=s;
 const act=(name,text,cls='')=>`<button class="${cls}" data-do="${name}">${text}</button>`;
 const noChoice=!weekData.excluded[s.period].available;
 function dishCard(d){
  const opt=weekData.options[d.key],r=getRow(d.key), f=opt?.features;
  const picture=r?dishImage(r,'mini'):'';
  const headline=opt?act('detail',`<span class="mini">${picture}</span>${esc(d.title)}`,'recipeTitle'):esc(d.title);
  const recheck=!legacyWeek&&d.errors.length&&opt&&!opt[s.period].length;
  const animal=f?.animal?.length&&f.vegetable?' · 含'+esc(f.animal.join('、')):'';
  const amount=d.scale_basis?.includes('偏大')?' · 份量偏大':d.valid&&!opt?.servings?' · 原谱待核':'';
  return `<div class="dish" data-key="${esc(d.key)}">
   <div class="dishName">${headline}</div>
   ${locked?'':`<div class="mealActions">${recheck?act('recheck','选用新版'):''}
    ${noChoice?'':act('swap','换一道')}
    <button class="removeDish" data-do="remove" aria-label="从${s.meal}移除${esc(d.title)}" title="只从本餐移除，保留食谱">移除</button>
   </div>`}
   ${d.errors.length?'<p class="warn">'+esc(d.errors.join('、'))+' · 未计入</p>':''}
   <details class="dishFacts"><summary><b>${esc(d.role||opt?.kind||'原安排')}</b>${animal}${amount} · 依据</summary>
   ${opt?'<p>'+esc(opt.kind)+' · 公开 '+opt.public+' / 自家 '+opt.personal+' · '+(opt.minutes?opt.minutes+' 分钟':'总时长未知')+'</p>':''}
   <p>${esc(d.reason)}</p>${opt?.evidence.map(t=>'<p>'+esc(t)+'</p>').join('')||''}
   ${dishEvidence(d,opt)}</details></div>`
 }
 const canFill=s.mode==='balanced'&&dishes.length>0&&s.open_roles?.length;
 return `<div class="meal ${locked?'fixed':''} ${s.errors.length?'conflict':''}" data-slot="${s.id}">
  <div class="mealTop"><b>${s.meal}</b> ${s.mode==='single'?'单菜':'三菜一汤'} · ${dishes.length} 道
  ${s.valid||locked?act(locked?'unlock':'lock',icon('lock')+(locked?'解锁':'锁餐'),'lock'):''}</div>
  ${weekData.kitchen_revision?`<div class="mealTools"><button class="mealShop" data-do="shopping" aria-label="${s.date} ${s.meal} 本餐采购清单">${icon('basket')}本餐采购清单</button>
  <button class="mealPrep" data-do="prep" aria-label="${s.date} ${s.meal} 开始备菜" ${s.dishes.length?'':'disabled'}>${icon('pot')}开始备菜</button></div>`:''}
  ${dishes.map(dishCard).join('')||'<div class="dishName">尚未安排</div>'}
  ${noChoice?'<p class="warn">无合规菜，请核对上方排除项</p>':''}
  ${(s.notes||[]).map(t=>'<p class="warn">'+esc(t)+'</p>').join('')}
  ${dishes.length?overview(s,'本餐'):''}
  <div class="mealActions">
   ${!noChoice&&canFill?act('fill','补齐本餐'):''}
   ${!locked&&!noChoice?(dishes.length?'':act('swap','自动选'))+act('pick',dishes.length?'＋ 加菜':'手动选菜','addDish'):''}
   ${s.mode&&!locked&&dishes.length?act('clear_meal','清空整餐','clearMeal'):''}
  </div></div>`
}


$('days').onclick=e=>{
 const day=e.target.closest('[data-day]');
 if(day){
  $('days').querySelectorAll('.day')[Number(day.dataset.day)].scrollIntoView({block:'start'});
  return
 }
 const btn=e.target.closest('[data-do]');if(!btn)return;
 const slot=btn.closest('[data-slot]').dataset.slot, s=weekData.slots.find(x=>x.id===slot);
 const action=btn.dataset.do, key=btn.closest('[data-key]')?.dataset.key;
 if(action==='detail')return detail(key);
 if(dirty)return notify('请先保存设置或重新安排');
 if(action==='shopping')return mealShopping(s);
 if(action==='prep')return openPrep(slot);
 if(action==='clear_meal'){
  if(confirm('清空 '+s.date+' '+s.meal+' 的 '+s.dishes.length+' 道菜？采购与营养将同步更新。'))return changeWeek(action,{slot,confirm_drop:true});
  return
 }
 if(action==='pick')return picker(s);
 if(legacyWeek)return changeWeek(action==='remove'?'clear':action,{slot});
 changeWeek(action,{slot,key})
};
function picker(s){
 const all=Object.values(weekData.options).filter(x=>!x[s.period].length);
 const existing=new Set(s.dishes.map(d=>d.key)),chosen=new Set();
 const kinds=['全部',...new Set(all.map(x=>x.kind))];
 sheet(s.date+' · '+s.meal,`<div class="picker">
  <div class="pickFilters"><label>菜名、食材或编号<input id="filterChoice" type="search" placeholder="例如，豆腐"></label>
  <label>类别<select id="choiceKind">${kinds.map(k=>'<option>'+esc(k)+'</option>').join('')}</select></label></div>
  <div id="pickInfo" role="status"></div><div id="choices"></div>
  <div id="basket" ${supportsBatch?'':'hidden'}><div id="selectedDishes"></div>
  <div class="heading">${button('cancelPick','取消')}${button('addBatch','加入本餐','primary')}</div></div></div>`);
 function update(){
  $('addBatch').disabled=!chosen.size;
  $('addBatch').textContent='加入本餐 · 已选 '+chosen.size+' 道';
  $('selectedDishes').innerHTML=[...chosen].map(k=>`<button data-drop="${esc(k)}" aria-label="取消选择${esc(weekData.options[k].title)}">${esc(weekData.options[k].title)} ×</button>`).join('');
 }
 function filter(){
  const text=$('filterChoice').value.trim(), kind=$('choiceKind').value;
  const occupied=new Set([...existing,...chosen].map(k=>weekData.options[k]?.family).filter(Boolean));
  const blocked=x=>existing.has(x.key)||(!chosen.has(x.key)&&occupied.has(x.family));
  const found=all.filter(x=>(kind==='全部'||kind===x.kind)&&
   (x.title.includes(text)||x.key.includes(text)||getRow(x.key)&&contains(getRow(x.key),text)));
  found.sort((a,b)=>Number(b.title===text)-Number(a.title===text));
  $('pickInfo').textContent=found.length+' 道符合 · 本餐已有 '+existing.size+' 道'+(supportsBatch?' · 可跨类别多选':'');
  $('choices').innerHTML=found.map(x=>`<div class="row">
   <div><b>${esc(x.title)}</b> · ${esc(x.kind)}<br><small>${esc(x.basis)} · 公开 ${x.public} / 自家 ${x.personal}</small></div>
   <button data-pick="${esc(x.key)}" ${blocked(x)?'disabled':''} aria-pressed="${chosen.has(x.key)}">${blocked(x)?'同菜已选':chosen.has(x.key)?'✓ 已选':'选用'}</button></div>`).join('')||'<p>没有符合的菜，请换关键词或类别。</p>';
  $('choices').scrollTop=0;update()
 }
 $('filterChoice').oninput=filter;$('choiceKind').onchange=filter;
 $('choices').onclick=e=>{
  const btn=e.target.closest('[data-pick]');if(!btn||btn.disabled)return;
  const key=btn.dataset.pick;
  if(!supportsBatch)return changeWeek(legacyWeek?'pick':'add',{slot:s.id,key});
  if(chosen.has(key))chosen.delete(key);else chosen.add(key);
  const offset=$('choices').scrollTop;
  filter();$('choices').scrollTop=offset;
  $('choices').querySelector('[data-pick="'+key+'"]').focus({preventScroll:true})
 };
 $('selectedDishes').onclick=e=>{if(chosen.delete(e.target.dataset.drop))filter()};
 $('cancelPick').onclick=()=>$('sheet').close();
 $('addBatch').onclick=async()=>{
  if(!chosen.size||weekBusy)return;
  const panel=$('basket').parentElement;
  panel.inert=true;
  try{await changeWeek('batch',{slot:s.id,keys:[...chosen]})}
  finally{panel.inert=false}
 };
 filter()
}

function purchaseRow(row){
 const refs=row.sources||[row.source];
 const amount=row.sources?row.amount+' '+row.unit:row.source.raw;
 const recorded=row.recorded?(row.stock?'已有待核':'已记录 · 库存停用')+(row.recorded!==row.name?'（'+row.recorded+'）':''):'';
 return `<div class="purchaseRow">
  <label><input type="checkbox" value="${row.id}">
   <span>${esc(row.name)} ${recorded?'<small>'+esc(recorded)+'</small>':''}</span>
   <strong>${esc(amount)}</strong>
   ${row.reason?'<small>'+esc(row.reason)+'</small>':''}
   ${row.warning?'<small class="warn">'+esc(row.warning)+'</small>':''}
  </label>
  <details><summary>来源 · ${esc(refs.map(r=>r.title).join('、'))}</summary>
  ${refs.map(r=>'<p>'+esc(refText(r,row.unit))+'</p>').join('')}</details>
 </div>`
}

async function mealShopping(s,resume){
 const w=weekData, path='weeks/'+w.start+'/shopping';
 const request={slot:s.id,revision:w.revision};
 sheet(s.date+' · '+s.meal+'采购清单','<div id="mealShopping">正在核对本餐投料…</div>');
 const panel=$('mealShopping'),dialog=$('sheet');
 const current=()=>dialog.open&&panel.isConnected&&w===weekData&&location.hash==='#week';
 async function problem(e){
  if(!current())return;
  if(e.message.includes('已变化')){
   dialog.close();
   await refresh();
   notify('档案、食谱或周计划已变化，未加入。请重新打开清单核对')
  }else fail(e)
 }
 let list;
 try{list=await api(path+'?'+new URLSearchParams(request))}
 catch(e){return problem(e)}
 if(!current())return;
 const dishes=s.dishes.filter(d=>d.valid);
 const excluded=s.dishes.filter(d=>!d.valid).map(d=>`<p class="warn">未计入 · ${esc(d.title)} · ${esc(d.errors.join('、'))}</p>`).join('');
 const total=list.items.length+list.pending.length;
 const empty=!s.dishes.length?'本餐尚未安排，请先选菜。':!dishes.length?'没有有效菜谱，请先处理失效菜。':'有效菜谱暂无投料。';
 panel.innerHTML=`<div class="purchaseScroll">
  <div class="purchaseMenu">${w.settings.people} 人 · 计入 ${dishes.length} 道${s.locked?' · 已锁餐':''}
  <p>${esc(dishes.map(d=>d.title).join('、'))}</p>${excluded}
  ${s.dishes.length?button('toPrep',resume?'返回备菜':'开始备菜'):''}</div>
  ${total?`<p class="muted">勾选已备好的食材，只记名称，不扣用量。已有仍需核对数量。${w.kitchen.enabled?'':'库存已停用，仍可记录，暂不参与推荐。'}</p>
  ${list.items.length?'<h3>可合计 · '+list.items.length+'</h3>'+list.items.map(purchaseRow).join(''):''}
  ${list.pending.length?'<h3>原谱待核 · '+list.pending.length+'</h3>'+list.pending.map(purchaseRow).join(''):''}`:'<p>'+empty+'</p>'}
 </div>
 ${total?`<div class="purchaseBar">${button('cancelShopping','取消')}
 <span id="checkedCount" role="status"></span>${button('addStock','加入我的厨房','primary')}</div>`:''}`;
 if($('toPrep'))$('toPrep').onclick=()=>{
  if(panel.querySelector('input:checked')&&!confirm('切换会放弃尚未加入厨房的勾选，继续吗？'))return;
  openPrep(s.id,resume)
 };
 if(!total)return;
 const checked=()=>[...panel.querySelectorAll('input:checked')].map(i=>i.value);
 function update(){
  const count=checked().length;
  $('checkedCount').textContent='已选 '+count+' 项';
  $('addStock').disabled=!count
 }
 panel.onchange=update;update();
 $('cancelShopping').onclick=()=>dialog.close();
 $('addStock').onclick=async()=>{
  if(!current()||weekBusy||busy||dirty||!checked().length)return;
  setWeekBusy(true);busy=true;panel.inert=true;
  $('addStock').textContent='正在加入…';
  let message;
  try{
   const result=await api(path,{...request,ids:checked()});
   message=`厨房新增 ${result.added.length} 种，已有或重复 ${result.skipped} 项。${w.kitchen.enabled?'请核对实际余量。':'库存仍停用，已记录。'}`;
   showWeek(await api('weeks/'+w.start));
   prepChanged();
   if(location.hash!=='#week')await route();
   if(resume&&location.hash==='#week')await openPrep(s.id,resume,message);
   else {dialog.close();notify(message)}
  }catch(e){
   if(!message)return problem(e);
   dialog.close();notify(message+' 刷新失败，请重新加载页面。')
  }
  finally{
   setWeekBusy(false);busy=false;panel.inert=false;
   if(panel.isConnected)$('addStock').textContent='加入我的厨房'
  }
 }
}
window.addEventListener('hashchange',()=>{
 if(!busy&&$('mealShopping')&&$('sheet').open)$('sheet').close()
});

function pendingList(w){
 const folds=new Map();
 for(const [name,variants] of Object.entries(w.pending_groups||{})){
  folds.set(name,Object.values(variants).map(ids=>ids.map(i=>w.pending[i])))
 }
 if(!folds.size)w.pending.forEach((x,i)=>folds.set(x.name+' '+(i+1),[[x]]));
 return `<h3 id="pendingTitle">逐项待核 · ${folds.size} 组 / ${w.pending.length} 条</h3>
 <p>按规范名折叠，保留每份原量，不计入合计。</p>`+[...folds].map(([name,variants])=>{
  const lines=variants.flat(),separate=variants.length>1||lines.some(x=>x.separate);
  return `<details class="pendingGroup"><summary>${esc(name)}${lines.some(x=>x.stock)?' · 已有待核':lines.some(x=>x.recorded)?' · 已记录（停用）':''}<strong>${lines.length} 条</strong>
   <small>${separate?'同名配方分列 · ':''}${esc([...new Set(lines.map(x=>x.reason))].join(' / '))}</small></summary>
   ${variants.map((group,i)=>(separate?'<b>配方 '+(i+1)+' · '+esc(group[0].name)+'</b>':'')+
    group.map(x=>'<p class="occurrence">'+esc(x.name+' · '+refText(x.source)+' · '+x.reason)+'</p>').join('')).join('')}</details>`
 }).join('')
}

const stockText=x=>(x.stock?' · 已有待核':x.recorded?' · 已记录（停用）':'')+(x.separate?' · 同名配方未确认，分列':'');
const originalAmount=s=>{
 const raw=s.original||s.raw;
 return s.unit&&!raw.includes(s.unit)&&!/[a-zA-Z\u4e00-\u9fff]/.test(raw)?raw+' '+s.unit:raw
};
const refText=(s,unit)=>`${s.date} ${s.meal} · ${s.title} ${s.key} ${s.derived?'改良稿 ':s.key.startsWith('C')?'摘要 ':''}L${s.line} · ${originalAmount(s)} · ${s.basis}${unit?' → '+s.amount+' '+unit:''}`;
function renderList(w,valid,count){
 $('showList').textContent='采购单 · 合计 '+w.items.length+' / 待核 '+w.pending.length;
 $('list').innerHTML=`<div class="heading"><h2>采购单</h2><button id="export" ${count?'':'disabled'}>导出清单 ↓</button></div>
 <p>计入 ${count} 道菜 · ${w.settings.people} 人份计划　库存仅核名称，未扣量</p><p>合餐分摊人数，至少一份原谱。汤有配菜时按半量需求。单菜按人数折算。</p><p>公开食谱 ${w.coverage.reliable}/${w.coverage.total} 有确定份数。份数未知或为区间，按原方单列待核。</p>
 <div class="groceries">
 <h3>可合计 · ${w.items.length}</h3>
 ${w.items.map(x=>`<details><summary>${esc(x.name+stockText(x))}<strong>${x.amount} ${x.unit}</strong></summary>${x.sources.map(s=>'<p>'+esc(refText(s,x.unit))+'</p>').join('')}</details>`).join('')||'<p>暂无可精确折算的投料</p>'}
 ${pendingList(w)}</div>`;
 $('export').onclick=async()=>{
  if(dirty)return notify('请先保存设置或重新安排');
  const current=await api('weeks/'+w.start);
  if(current.revision!==w.revision){showWeek(current);return notify('本周已变化，请核对后再导出')}
  const lines=[`三餐小记 · ${w.start} · ${w.settings.people} 人 · 有效 ${valid}/${w.slots.length} 餐 · 计入 ${count} 道菜`,
     '库存只核名称，未扣量。空位与冲突未计入。',
    '合餐按非汤菜数分摊人数，汤有配菜时按半量需求，至少一份原谱。单菜按人数折算。份数未知按原谱 × 1 待核。',
    ...w.slots.flatMap(s=>s.dishes.filter(d=>d.valid&&d.scale_basis).map(d=>s.id+' '+d.title+' '+d.key+' · '+d.scale_basis)),
    '', '可合计' ];
  for(const x of w.items)lines.push(`□ ${x.name}  ${x.amount} ${x.unit}${stockText(x)}`,...x.sources.map(s=>'  '+refText(s,x.unit)));
  lines.push('','逐项待核 · 原方用量，未计入合计');
  for(const x of w.pending)lines.push(`□ ${x.name} ${x.reason}${stockText(x)}`,'  '+refText(x.source)+(x.separate?' · 配方标识 '+x.ingredient:''));
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob(['\ufeff'+lines.join('\r\n')],{type:'text/plain;charset=utf-8'}));
  a.download='采购单-'+w.start+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
 }
}
