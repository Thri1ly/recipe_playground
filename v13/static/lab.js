"use strict";
paths.lab='M9 3h6m-5 0v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3M8 14h8';
$('labLink').insertAdjacentHTML('afterbegin',icon('lab'));
function lineageNote(x){
 return `<div class="notice"><b>改良自 · ${esc(x.title)}（${esc(x.base)}）</b><p>${esc(x.state||'预览')} · ${esc(x.goal)} · 新增 ${esc(x.name)} ${esc(x.amount)}，插在底菜第 ${x.before} 步前。</p>
  <details><summary>底菜版本和原证据</summary>${esc(x.source)}<br>版本 ${esc(x.version)}
  <div class="evidence">${Object.entries(x.evidence).map(([n,t])=>esc('L'+n+'　'+t)).join('\n')}</div>
  搭配依据 · ${esc(x.why)}<br>${esc(x.url)}</details></div>`
}
let labIndex={}, indexVersion=0;
const labGroups=['可试搭配','条件受限','暂无依据'];
function openLab(){
 return rankBases($('base').value||'R09')
}
async function rankBases(previous){
 const req=++indexVersion;
 ++serial;
 $('base').disabled=true;
 $('baseCount').textContent='正在核对搭配依据…';
 $('labResults').replaceChildren();
 const {base,...criteria}=labQuery();
 try{
  const index=supportsBatch?await api('lab/availability',criteria):{};
  if(req!==indexVersion)return;
  labIndex=index;
  return filterBases(previous||base,true)
 }catch(e){
  if(req===indexVersion)$('baseCount').textContent='选配失败，请重新选配。'+e.message
 }
}
function filterBases(previous,preferAvailable=false){
 const term=$('baseTerm').value.trim(),select=$('base');
 const matches=rows.filter(r=>contains(r,term)).sort((a,b)=>Number(b.title===term)-Number(a.title===term)||a.title.localeCompare(b.title,'zh'));
 select.replaceChildren();
 const counts=[];
 for(const group of (supportsBatch?labGroups:['全部'])){
  const items=matches.filter(r=>!supportsBatch||labIndex[r.key]===group);
  if(!items.length)continue;
  const section=document.createElement('optgroup');
  section.label=group+' · '+items.length+' 道';counts.push(section.label);
  for(const r of items)section.append(new Option((r.derived?'改良稿 · ':r.private?'个人 · ':'')+r.title,r.key));
  select.append(section)
 }
 select.disabled=!select.options.length;
 $('baseCount').textContent=matches.length+' / '+rows.length+' 道 · '+(counts.join('　')||'无匹配，请更换关键词');
 if(select.disabled){++serial;$('labResults').replaceChildren();return}
 if(matches.some(r=>r.key===previous)&&(!preferAvailable||!supportsBatch||labIndex[previous]==='可试搭配'))select.value=previous;
 return labSearch()
}
$('baseTerm').oninput=()=>{if(!$('base').disabled||$('baseCount').textContent.includes(' / '))filterBases('')};
function labQuery(){
 return {base:$('base').value,goal:$('goal').value,tools_ready:$('labTools').checked,minutes:+$('labTime').value||null}
}
$('labQuery').onsubmit=e=>{e.preventDefault();rankBases()};
$('labTime').oninput=()=>{
 ++serial;++indexVersion;
 $('base').disabled=true;
 $('baseCount').textContent='时长条件已修改';
 $('labResults').textContent='请重新选配。'
};
$('labQuery').onchange=e=>{
 if(e.target.id==='baseTerm'||!$('labQuery').reportValidity())return;
 if(e.target.id==='base')labSearch();else rankBases()
};
async function labSearch(){
 const seq=++serial, q=labQuery(), area=$('labResults');
 area.textContent='正在核对主料、技法与厨房档案…';
 let r;
 try{r=await api('lab/options',q)}catch(e){if(seq===serial)area.textContent=e.message;return}
 if(seq!==serial)return;
 const dish=getRow(q.base);
 $('labKitchen').textContent=(r.profile?'使用自家声明':'仅按公开证据')+' · 忌口和过敏原 '+([...kitchen.avoid,...kitchen.allergens].join('、')||'未设置')+' · 条件启用后，证据不足将排除';
 area.innerHTML=`<div class="labLayout">
  <article class="baseCard"><div class="picture">${dish.photo?`<img class="cover" alt="" src="/static/photos/${dish.key}.webp">`:art(dish)}</div>
  <div class="entry"><div class="eyebrow">底菜手记</div><h2>${esc(r.title)}</h2>
  <div class="labFood">${esc(r.ingredients.map(x=>x.name).join('、'))}</div>
  <p class="muted">公开 ${r.public_conservative.status} / 自家 ${r.personal_override.status}</p>
  ${button('labBase','查看做法与核查')}</div></article>
  <div><h2>${esc(q.goal)} <small>· ${r.options.length} 组可试搭配</small></h2>
  <p class="muted">以首项非可选主料和步骤选配。用量、顺序为试作建议，保存后另建个人菜。</p>
  ${r.errors.length?`<p class="notice warn">${esc(r.errors.join('；'))}</p>`:''}
  <div class="pairGrid">${r.options.map((x,i)=>`<article class="pairCard">
    <div class="eyebrow">试作 0${i+1} · ${esc(x.flavor)}</div><h2>${esc(x.name)} <small>${esc(x.amount)}</small></h2>
    <p>${esc(x.why)}</p><div class="trialNote">${esc(x.action)}</div>
    <small>${esc(x.main)} L${x.main_line} × ${esc(x.method)} L${x.method_line}<br>整稿公开 ${x.public_conservative.status} / 自家 ${x.personal_override.status}</small>
    <a class="sourceLink" target="_blank" rel="noopener noreferrer" href="${esc(x.url)}">${esc(x.source)} ↗</a>
    <button class="primary" data-pair="${x.pair}">试用${esc(x.name)} ${icon('arrow')}</button></article>`).join('')}</div>
  ${r.rejected.map(x=>`<details class="notice"><summary>已排除 · ${esc(x.name)}　公开 ${x.public_conservative.status} / 自家 ${x.personal_override.status}</summary>${esc([...r.errors,...x.errors].join('；'))}</details>`).join('')}
  ${!r.errors.length&&!r.rejected.length&&!r.options.length?'<div class="empty">当前目标缺少适用的主料和技法证据。请查找「可试搭配」组，或换一个目标。</div>':''}
  </div></div>`;
 $('labBase').onclick=()=>detail(q.base);
 area.querySelectorAll('[data-pair]').forEach(b=>b.onclick=()=>editTrial(q,r,b.dataset.pair))
}

function editTrial(q,r,id,prior){
 const x=r.options.find(x=>x.pair===id);
 sheet('改良草案 · '+r.title,`<div class="notice">${esc(x.name)} · ${esc(x.action)}。新增行标注实验建议或用户编辑，底菜内容保留。份数、营养、总时长与设备适配重新待核。</div>
 <form id="trialForm">
 <label>改良菜名<input required maxlength="64" id="trialTitle" value="${esc(prior?.title||x.title)}"></label>
 <label>新增辅料<select id="trialPair">${r.options.map(c=>`<option value="${c.pair}">${esc(c.name)}</option>`).join('')}</select></label>
 <label>用量<input id="trialAmount" required maxlength="16" value="${esc(prior?.amount||x.amount)}"></label>
 <small>正数加 g、克、ml、毫升、片、块、个，或填少许、适量。</small>
 <label>下锅时机<select id="trialBefore">${r.steps.map((s,i)=>`<option value="${i+1}">第 ${i+1} 步前 · ${esc(s.text.slice(0,36))}</option>`).join('')}</select></label>
 <label>新增步骤<select id="preparation"><option value="按建议">${esc(x.action)}</option><option>切片加入</option><option>切块加入</option><option>拌匀加入</option></select></label>
 <div id="trialText" class="evidence"></div><div class="actions"><button class="primary" id="trialCheck">校验并预览</button></div>
 </form><div id="status"></div>`);
 $('trialPair').value=id;
 $('trialPair').onchange=e=>editTrial(q,r,e.target.value);
 $('trialBefore').value=prior?.before||x.before;
 $('preparation').value=prior?.preparation||'按建议';
 const body=()=>({...q,context:r.context,pair:id,title:$('trialTitle').value.trim(),amount:$('trialAmount').value.trim(),
                 before:+$('trialBefore').value,preparation:$('preparation').value});
 const form=$('trialForm');
 let counter=0;
 async function redraw(){
  const n=++counter;
  try{
   const d=await api('lab/draft',body());
   if(form.isConnected&&n===counter){$('trialText').textContent=d.draft.source.text;$('error').textContent=''}
  }catch(e){if(form.isConnected&&n===counter){$('trialText').textContent='';$('error').textContent='请检查用量和菜名。'+e.message}}
 }
 form.onchange=()=>{if(form.isConnected)redraw()};redraw();
 form.onsubmit=async e=>{
  e.preventDefault();++counter;const data=body();
  const preview=await validate('lab/preview',data);
  if(!preview)return;
  sheet('确认另存 · '+data.title,lineageNote(preview.lineage)+
   `<p>SHACL、OWL 2 DL、HermiT 均通过 · ${preview.checks.triples} 条三元组</p>
   <div class="evidence">${esc(preview.draft.source.text)}</div>`+
   (preview.pending.length?`<label><input id="trialAccept" type="checkbox"> 已核对新增实体 ${esc(preview.pending.join('、'))}</label>`:'')+
   '<div class="actions">'+button('trialBack','修改草案')+button('trialSave','确认另存','primary')+'</div><div id="status"></div>');
  $('trialBack').onclick=()=>editTrial(q,r,id,data);
  $('trialSave').onclick=async()=>{
   if($('trialAccept')&&!$('trialAccept').checked)throw Error('请先核对新增实体');
   const result=await validate('lab/confirm',{...data,token:preview.token,confirmed:true,accept_new:!!$('trialAccept')});
   if(result){$('sheet').close();await refresh();await detail(result.saved)}
  }
 }
}
