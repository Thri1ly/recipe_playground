"use strict";

// The existing notebook dialog owns focus and Escape. Only the panel scrolls.
const prepBus=typeof BroadcastChannel==='function'?new BroadcastChannel('notebook-prep'):null;
function prepChanged(){prepBus?.postMessage('refresh')}
const prepDuration=seconds=>seconds?Number((seconds/60).toFixed(2))+' 分钟':'时长未知';
const prepTitles=items=>[...new Set(items.map(x=>x.title))].join('、');
let attentionRequest=0,attentionRunning=false,attentionTimer;
function showAttention(){
 ++attentionRequest;
 clearTimeout(attentionTimer);
 attentionTimer=setTimeout(refreshAttention,180)
}
async function refreshAttention(){
 if(attentionRunning||location.hash!=='#week')return;
 const id=attentionRequest,box=$('attention');
 if(!weekData?.kitchen_revision)return;
 attentionRunning=true;
 try{
  const data=await api('prep/attention');
  if(id!==attentionRequest)return;
  box.innerHTML=`<div class="prepFlex"><b>${icon('clock')} 今明两天要留意</b><small>仅提醒，按餐现做</small></div>`+
   (data.slots.map(s=>{
    const notes=[
     s.time_alert?'时间不足':'',
     s.issues.length?'阻断 '+prepTitles(s.issues):'',
     s.excluded.length?'失效 '+prepTitles(s.excluded):'',
     ...s.waits.map(w=>w.title+' 等待'+(w.conditional?'约需核对 ':' ')+prepDuration(w.seconds)),
     s.questions.length+s.holds.length?'待核 '+prepTitles([...s.questions,...s.holds]):'',
     ...[...new Set(s.reminders.map(r=>r.title+' · '+r.message))]
    ].filter(Boolean);
    return `<button data-attention="${esc(s.slot)}"><b>${s.slot.startsWith(data.today)?'今天':'明天'} ${esc(s.slot.slice(5).replace('/',' '))}</b><span>${esc(notes.join(' · '))}</span>${icon('next')}</button>`
   }).join('')||'<p>暂无需要提前关注的事项</p>')
 }catch(e){if(id===attentionRequest)box.textContent='今明两天提醒暂不可用，请刷新重试。'}
 finally{attentionRunning=false;if(id!==attentionRequest)showAttention()}
}
$('attention').onclick=async e=>{
 const slot=e.target.closest('[data-attention]')?.dataset.attention;
 if(!slot||weekBusy)return;
 if(dirty)return notify('请先保存周设置');
 const start=monday(slot.split('/')[0]);
 if(weekData.start!==start)await loadWeek(start);
 if(weekData.start===start)openPrep(slot)
};

function prepTiming(v){
 const {arrival,serve,burners,active_minutes}=v.settings,t=v.time;
 const lower=seconds=>seconds?'≥ '+prepDuration(seconds):'待核';
 return `<section class="prepTiming">
  <div class="prepFlex"><b>${arrival||'到家未设'} → ${serve||'开饭未设'}</b><span>单人 · ${burners===2?'双':'单'}灶</span></div>
  <div class="prepStats"><div>到家至开饭<b>${lower(t.elapsed_lower_seconds)}</b>${t.window_minutes==null?'未设时间窗':'窗口 '+t.window_minutes+' 分钟'}</div>
  <div>亲自动手<b>${lower(t.hands_lower_seconds)}</b>${active_minutes?'可用 '+active_minutes+' 分钟':'未设可用时长'}</div></div>
  ${t.conflict?'<strong class="prepAlert">总时间窗不足，请提早开始、推迟开饭或换菜。</strong>':''}
  ${t.active_conflict?'<strong class="prepAlert">动手时间不足，请增加可用时间或减少菜品。</strong>':''}
  <small>${t.unknown.length?'有 '+t.unknown.length+' 步时长不明。':''}只计已知下限，含待核与阻断步骤，不保证准点。</small>
  ${v.pan_conflicts.length?`<strong class="prepAlert">${esc(v.pan_conflicts.join('、'))}有多道菜已占锅，先核对进度或重新确认第二口锅。</strong>`:''}
  <details id="prepConfig"><summary>调整时间与灶数</summary>
   <form id="prepForm"><div>
    <label>到家 / 开始<input type="time" name="arrival" value="${arrival||''}"></label>
    <label>同日开饭<input type="time" name="serve" value="${serve||''}"></label>
    <label>动手分钟<input type="number" inputmode="numeric" name="active_minutes" min="1" max="1440" placeholder="可留空" value="${active_minutes||''}"></label>
    <label>可用灶眼<select name="burners"><option value="2">双灶（默认）</option><option value="1" ${burners===1?'selected':''}>单灶</option></select></label>
   </div>
   ${v.shared_pans.length?'<small>带盖与普通锅默认共用一口。只有另备可用的同型锅和所需锅盖时才勾选。换菜或变更厨具后请重新确认。</small>':''}
   ${v.shared_pans.map(name=>`<label class="extraPan"><input type="checkbox" name="extra_pans" value="${esc(name)}" ${v.settings.extra_pans.includes(name)?'checked':''}>本餐可用两口${esc(name)}</label>`).join('')}
   <button class="primary">保存本餐设置</button></form>
  </details></section>`
}
function prepRefs(v,ids=[]){
 return ids.map(id=>v.sources[id]).filter(Boolean).map(r=>`<a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(r.authority)} ↗</a>`).join(' ')
}
function prepWarnings(v){
 const items=(list,label,cls='')=>list.map(x=>`<div class="prepCard ${cls}"><b>${label} · ${esc(x.title)} ${x.line?'L'+x.line:''} ${x.steps?.map(n=>'L'+n).join(' ')||''}</b>
  <p>${esc(x.message)}</p>${prepRefs(v,x.sources)}</div>`).join('');
 const waits=v.waits.map(w=>`<div class="prepCard ${w.conflict?'risk':''}"><b>${esc(w.title)} L${w.line} · ${w.conditional?'条件等待':'等待'} ${prepDuration(w.seconds)}${w.blocked?' · 阻断':w.pending?' · 待核':''}</b>
  ${w.conflict?'<strong>超出时间窗</strong>':''}
  <details><summary>原步骤</summary>${esc(w.text)}</details></div>`).join('');
 const questions=v.questions.map(q=>{
  const step=v.order.find(s=>s.id===q.step);
  return `<div class="prepCard ${q.answer?'':'ask'}" id="ask-${q.id}" tabindex="-1">
   <b>${q.answer?'已答':q.kind+'待核'} · ${esc(q.title)} L${q.line} · ${esc(q.name)}</b>
   ${step?`<p>原步骤 · ${esc(step.original_text||step.text)}</p>`:''}<p>${esc(q.prompt)}</p>
   <div class="prepChoices">${q.options.map((o,i)=>`<button data-answer="${q.id}" data-index="${i}" aria-pressed="${o===q.answer}">${esc(o)}</button>`).join('')}
   ${q.answer?`<button data-answer="${q.id}">撤回回答</button>`:''}</div>${prepRefs(v,q.sources)}
  </div>`
 }).join('');
 return (v.issues.length?'<div id="prepBlock" role="alert" tabindex="-1">'+items(v.issues,'安全阻断','risk')+'</div>':'')+
  items(v.holds.filter(x=>!v.blocked.includes(x.key)),'原谱待核','risk')+waits+
  items(v.replace,'调整建议')+questions+items(v.overrides,'禁用原动作','risk')+items(v.reminders,'食安提醒')
}
function portion(u){
 return `${esc(u.amount?u.amount+' '+u.unit:(u.raw||u.original||'用量待核')+'（原量待核）')}${u.optional?' · 可选':''}${u.separate?' · 配方待核':''}`
}
function prepPantry(v){
 const uses=v.dishes.flatMap(d=>d.uses);
 const list=(stock)=>[...new Set(uses.filter(u=>!!u.stock===stock&&!u.optional).map(u=>u.name))];
 const missing=list(false),have=list(true);
 return `<section class="prepCard" tabindex="-1" id="pantryCard">
  <b>${icon('basket')} ${v.kitchen_enabled?'缺料核对':'库存停用，请逐项核对'}</b>
  ${missing.length?`<p>${v.kitchen_enabled?'未记库存':'待清点'} · ${esc(missing.join('、'))}</p>`:''}
  ${have.length?`<p>已有待核余量和配方 · ${esc(have.join('、'))}</p>`:''}
  <small>未记录不代表缺货。可选项另列，勾任务不会修改厨房。</small>
  <details><summary>逐菜用量与限制依据</summary>${v.dishes.map(d=>{
   const c=v.checks[d.key];
   return `<b>${esc(d.title)} · ${esc(d.scale)}</b><p>公开 ${esc(c.public)} / 自家 ${esc(c.personal)} ${esc(c.evidence.join('、'))}</p>
    ${d.uses.map(u=>`<p>${esc(u.name)} L${u.line} · ${portion(u)}${esc(stockText(u))}</p>`).join('')}`
  }).join('')}</details></section>`
}
function prepTask(id,done,label){
 return id?`<label class="prepTick"><input type="checkbox" id="task-${id}" data-task="${id}" ${done?'checked':''}><span>${esc(label)}</span></label>`:`<b>${esc(label)}</b>`
}
function prepBatches(v){
 return `<p>${esc(v.cleaning)} ${prepRefs(v,['who','clean'])}</p><small>通用洗切建议 · 按原步骤取用，分装后不重复洗切。</small>`+
 v.preparation.map(g=>`<div class="prepCard ${g.id?'':'inactive'}">
  ${g.merge_opportunity?`<strong>${g.executable_merge?'可合并 · 分菜装好':'仅有合并机会 · 暂不可合并'}</strong>`:''}
  ${prepTask(g.id,g.done,g.label)}
  ${g.parts.map((a,i)=>`<p>${g.completed.includes(g.portions[i])?'已备 · ':''}${esc(a.source.title)} · ${portion(a.source)}<br><small>投料 L${a.source.line} → 步骤 L${a.line} · ${esc(a.source.scale_basis)}</small></p>`).join('')}
  ${g.excluded.map(e=>{
   const a=v.cuts.find(c=>c.step===e.step&&g.label.startsWith(c.name+' · '+c.cut+' · '));
   return `<p class="prepAlert">${esc(e.title)} ${e.status}，暂不处理${a?' · 原谱投料 L'+a.source.line+' / 步骤 L'+a.line:''}</p>`
  }).join('')}
 </div>`).join('')
}

function prepHeat(v){
 const ref=id=>{
  const s=v.order.find(x=>x.id===id);
  return s?esc(s.title)+' L'+s.line:'待核'
 };
 return `<p>${esc(v.assumptions)}</p>
 <p class="prepLoads">全餐已知占用（含已做） · 灶合计 ${prepDuration(v.time.stove_load_seconds)}
 ${Object.entries(v.time.physical_load_seconds).map(([k,t])=>` · ${esc(k)} ${prepDuration(t)}`).join('')}</p>
 <details><summary>各菜厨具与共用冲突 · ${v.resources.length} 项</summary>
 ${v.dishes.map(d=>`<p>${esc(d.title)} · ${esc(d.plans.map(p=>p.names.join('、')+(p.complete?'':'（未核全）')).join(' 或 ')||'未标明')}</p>`).join('')}
 ${v.resources.map(r=>`<p>${esc(r.resource)} · ${ref(r.first)} → ${ref(r.next)}<br>${esc(r.note)}</p>`).join('')}</details>
 ${v.opportunities.map(o=>`<div class="prepCard ${o.preview_only?'inactive':''}">
 <b>${o.preview_only?'只供预览，尚不可穿插':'等待时可穿插'} · ${ref(o.host)} → ${ref(o.task)}</b>
 <p>${esc(o.note)}</p>${o.evidence.map(([n,t])=>`<small>原谱 L${n} · ${esc(t)}</small>`).join('')}</div>`).join('')}`
}
function prepSteps(v,phase){
 const steps=v.order.filter(s=>phase===4||s.phase===phase);
 return (steps.length?'':`<p>原谱没有单列这一阶段的步骤。</p>`)+steps.map(s=>{
  const override=v.overrides.some(x=>x.step===s.id);
  const substitution=/新?鲜湿?黑?木耳/.test(s.text);
  const timing=s.durations.map(d=>d.raw+(['时点','间隔'].includes(d.kind)?'（'+d.kind+'）':d.conditional?'（条件）':d.off_heat?'（关火后）':'')).join('、');
  return `<div class="prepCard ${s.task?'':'inactive'} ${override?'risk':''}">
   ${prepTask(s.task,s.done,'#'+s.seq+'　'+s.title+' · L'+s.line)}
   <small>${esc(v.phases[s.phase])} · ${esc(timing||'时长未知')} ${s.burner?' · 灶 '+s.burner:''} ${esc(s.devices.join('、'))}</small>
   ${Object.entries(s.assigned).filter(([k,n])=>k!==n).map(([,n])=>`<small>使用 ${esc(n)}</small>`).join('')}
   ${(s.pan_notes||[]).map(note=>`<small>${esc(note)}</small>`).join('')}
   ${substitution?'<p class="prepAlert">本计划不采用鲜木耳替代。仅按核实的干制品状态处理。</p>':''}
   ${!s.task||override?`<p class="prepAlert">${esc(s.instruction)}</p><details><summary>原步骤 · 仅供核对</summary>${esc(s.original_text||s.text)}</details>`:
   s.original_text?`<p><b>必做部分</b> · ${esc(s.text)}</p><small>${esc(s.instruction)}</small><details><summary>原步骤 · 仅供核对</summary>${esc(s.original_text)}</details>`:
   `<p>原步骤 · ${esc(s.text)}</p>${s.prep.length?'<small>已分装的部分勿重复处理</small>':''}`}
  </div>`
 }).join('')
}
function prepNotes(v){
 const profiles=[...new Map(v.dishes.flatMap(d=>d.uses.filter(u=>!u.optional).map(u=>v.knowledge[d.key].profiles[u.binding])).filter(Boolean).map(a=>[a.name,a])).values()];
 const cards=[...new Map(Object.values(v.knowledge).flatMap(k=>k.cards).map(c=>[c.name,c])).values()];
 return `<details id="prepTips"><summary>食材技巧 · ${cards.length} 条原作者经验</summary>
  <small>仅作口味和操作参考，优先遵守食安提醒。</small>
  ${cards.map(c=>`<p><b>${esc(c.name)}</b> · ${esc(c.tip)}<br><a target="_blank" rel="noopener noreferrer" href="${esc(c.url)}">${esc(c.title)} L${esc(c.line)} ↗</a></p>`).join('')}
 </details><details><summary>通用处理建议 · 按食材查阅</summary>
 ${profiles.map(a=>`<p><b>${esc(a.name)}</b> · ${esc(a.group)} · ${esc(a.risk)}<br>${esc(a.condition)} → ${esc(a.target)}<br>${prepRefs(v,a.sources)}</p>`).join('')}
 </details><details><summary>食安来源及适用范围</summary>
 ${Object.values(v.sources).map(r=>`<p>${prepRefs(v,[r.id])} · ${esc(r.scope)}<br>${esc(r.summary)}</p>`).join('')}</details>`
}
function prepRender(v,phase,message){
 const tasks=[...v.order.filter(s=>s.task),...v.preparation.filter(g=>g.id)];
 const done=tasks.filter(t=>t.done).length;
 const disabled=v.blocked.length+v.pending.length+v.excluded.length;
 const warnings=[v.blocked.length?'阻断 '+v.blocked.length+' 道':'',v.pending.length?'待核 '+v.pending.length+' 道':'',
  v.excluded.length?'失效 '+v.excluded.length+' 道':'',v.time.conflict||v.time.active_conflict?'时间不足':'',v.pan_conflicts.length?'核对占锅':''].filter(Boolean);
 const required=v.dishes.flatMap(d=>d.uses).filter(u=>!u.optional);
 const missing=new Set(required.filter(u=>!u.stock).map(u=>u.name)).size;
 const stock=new Set(required.filter(u=>u.stock).map(u=>u.name)).size;
 const phases=['提醒','洗切','下锅','上桌','总序'];
 return `<div class="prepBar">
  <div class="prepFlex"><b role="status">${tasks.length?'完成 '+done+' / '+tasks.length:'暂无可执行任务'}</b>
   <button id="prepEdit">调整 / 换菜</button><button id="prepShop">${icon('basket')}采购</button></div>
  <progress aria-label="可执行任务进度" value="${done}" max="${tasks.length||1}"></progress>
  <div class="prepTabs">${phases.map((p,i)=>`<button data-phase="${i}" aria-pressed="${phase===i}">${p}</button>`).join('')}</div>
  ${warnings.length?`<button class="prepAlert" data-phase="0">${warnings.join(' · ')} ${icon('next')}</button>`:''}
 </div>
 <div id="prepScroll" tabindex="-1">
 <div id="prepStatus" role="alert">${esc(message)}</div>
 ${phase===0?`<div class="prepRecipes">${v.dishes.map(d=>`<button data-origin="${esc(d.key)}">${esc(d.title)} ↗</button>`).join('')}</div>
 ${v.excluded.map(d=>`<p class="prepAlert">未计入 · ${esc(d.title)} · ${esc(d.errors.join('、'))}</p>`).join('')}
 ${required.length?`<button id="stockJump">${v.kitchen_enabled?'未记库存 '+missing+' · 已有待核 '+stock:'库存停用'}　核对缺料 ↓</button>`:''}
 ${v.dishes.length?prepTiming(v)+prepWarnings(v)+prepPantry(v)+prepNotes(v):'本餐暂无有效菜，请回周计划调整。'}`:''}
 ${phase===1?prepBatches(v):phase===2?prepHeat(v):phase===3?'<p>按总序号完成各菜收尾。生熟分盘，不推算保温时间。</p>':''}
 <h3>${phase===4?'全餐步骤总序':v.phases[phase]+' · 原谱步骤'}</h3>
 <small>单人按 # 总序依次动手。L 为原文、摘要或改良稿行号。${disabled?'未放行部分不计进度。':''}</small>
 ${prepSteps(v,phase)}
 <button data-phase="${(phase+1)%5}">${phase===4?'回到提醒':'下一页 · '+phases[phase+1]} ${icon('next')}</button>
 </div>`
}

let livePrep=null;
function prepActive(p){return livePrep===p&&$('sheet').open&&$('prepPanel')===p.panel&&location.hash==='#week'}
function prepPosition(){
 return {phase:livePrep.phase,top:$('prepScroll')?.scrollTop||0,
  focus:document.activeElement.id,open:[...$('prepPanel').querySelectorAll('details[open]')].map(d=>d.id).filter(Boolean)}
}
function drawPrep(p,resume={},message=''){
 p.phase=resume.phase||0;
 p.panel.innerHTML=prepRender(p.view,p.phase,message);
 for(const id of resume.open||[])if($(id))$(id).open=true;
 const target=resume.focus&&$(resume.focus)||p.panel.querySelector('.prepTabs [aria-pressed=true]');
 target.focus({preventScroll:true});
 $('prepScroll').scrollTop=resume.top||0;
 if(resume.anchor&&$(resume.anchor))$(resume.anchor).scrollIntoView({block:'nearest'})
}
async function openPrep(slot,resume,message=''){
 sheet(slot.replace('/',' · ')+'备菜','<div id="prepPanel">正在核对本餐…</div>');
 const p=livePrep={slot,panel:$('prepPanel'),phase:0};
 p.panel.onclick=e=>clickPrep(p,e);
 p.panel.onchange=e=>{
  const t=e.target;
  if(t.dataset.task){
   const checked=t.checked;
   t.checked=!checked;
   writePrep(p,{checks:{[t.dataset.task]:checked}},prepPosition())
  }
 };
 p.panel.onsubmit=e=>{
  e.preventDefault();
  const f=new FormData(e.target);
  writePrep(p,{settings:{arrival:f.get('arrival')||null,serve:f.get('serve')||null,
   active_minutes:+f.get('active_minutes')||null,burners:+f.get('burners'),extra_pans:f.getAll('extra_pans')}},{focus:'prepConfig'})
 };
 await reloadPrep(p,resume,message)
}
async function reloadPrep(p,resume,message=''){
 const request=p.request=Symbol();
 try{
  const view=await api('prep?'+new URLSearchParams({slot:p.slot}));
  if(!prepActive(p)||request!==p.request)return;
  if(view.week_revision!==weekData.revision){
   const w=await api('weeks/'+monday(p.slot.slice(0,10)));
   if(!prepActive(p)||request!==p.request)return;
   showWeek(w);
   if(w.revision!==view.week_revision)return reloadPrep(p,{},'餐单已更新，请重新核对。')
  }
  if(!message&&p.view?.revision===view.revision)return;
  if(p.view&&p.view.revision!==view.revision){
   message=message||'其他页面已更新，已重新核对进度。';resume={}
  }
  p.view=view;drawPrep(p,resume,message);
  if(p.refresh&&!busy){p.refresh=false;syncPrep()}
 }catch(e){
  if(!prepActive(p)||request!==p.request)return;
  p.view=null;
  p.panel.innerHTML=`<p role="alert">清单不可用 · ${esc(e.message)}</p><button id="prepEdit">回到周计划</button>`
 }
}
async function writePrep(p,delta,resume){
 if(busy||!prepActive(p))return;
 p.request=null;busy=true;p.panel.inert=true;
 try{
  const previous=p.view;
  p.view=await api('prep',{slot:p.slot,revision:previous.revision,...delta});
  if(p.view.blocked.some(k=>!previous.blocked.includes(k)))resume={anchor:'prepBlock',focus:'prepBlock'};
  prepChanged();if(!delta.checks)showAttention();
  if(prepActive(p))drawPrep(p,resume)
 }catch(e){
  if(prepActive(p))await reloadPrep(p,{},'未保存 · '+e.message+'。已重新读取清单。')
 }finally{
  busy=false;p.panel.inert=false;
  if(prepActive(p)){
   const target=resume.focus&&$(resume.focus)||p.panel.querySelector('.prepTabs [aria-pressed=true]');
   target?.focus({preventScroll:true})
  }
  if(p.refresh){p.refresh=false;syncPrep()}
 }
}
async function clickPrep(p,e){
 const b=e.target.closest('button');
 if(!b||busy||!prepActive(p))return;
 const {phase,origin,answer,index}=b.dataset;
 if(phase!==undefined)return drawPrep(p,{phase:+phase});
 if(answer){
  const q=p.view.questions.find(q=>q.id===answer);
  if(q.kind==='熟透'&&index!==undefined&&!confirm(q.prompt+'\n仅在实际核实后确认。未核实请取消。'))return;
  const anchor='ask-'+answer;
  return writePrep(p,{answers:{[answer]:index===undefined?null:q.options[+index]}},{...prepPosition(),focus:anchor,anchor})
 }
 if(b.id==='stockJump'){
  $('pantryCard').focus({preventScroll:true});
  return $('pantryCard').scrollIntoView({block:'start'})
 }
 if(origin){
  const resume=prepPosition();
  await detail(origin);
  if(!$('sheet').open||livePrep!==p)return;
  $('content').insertAdjacentHTML('afterbegin',button('returnPrep','← 返回备菜','primary'));
  $('returnPrep').onclick=()=>openPrep(p.slot,resume);
  $('returnPrep').focus()
 }
 if(b.id==='prepShop'){
  const s=weekData.slots.find(s=>s.id===p.slot);
  if(s)return mealShopping(s,prepPosition())
 }
 if(b.id==='prepEdit'){
  $('sheet').close();showList(false);
  const meal=document.querySelector('[data-slot="'+CSS.escape(p.slot)+'"]');
  if(meal){
   meal.scrollIntoView({block:'center'});
   meal.querySelector('button:not(:disabled)')?.focus({preventScroll:true})
  }else await loadWeek()
 }
}
function syncPrep(){
 const p=livePrep;
 if(p&&prepActive(p)){
  if(busy||!p.view)p.refresh=true;
  else if(p.view)reloadPrep(p)
 }
}
if(prepBus)prepBus.onmessage=()=>{syncPrep();if(location.hash==='#week')showAttention()};
window.addEventListener('focus',syncPrep);
window.addEventListener('pageshow',syncPrep);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)syncPrep()});
$('sheet').addEventListener('close',()=>{if(!$('sheet').open)livePrep=null});
window.addEventListener('hashchange',()=>{if($('prepPanel')&&$('sheet').open)$('sheet').close()});
