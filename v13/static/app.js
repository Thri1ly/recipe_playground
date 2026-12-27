"use strict";
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths={book:'M12 6Q6 2 2 5v15q4-3 10 0 6-3 10 0V5q-4-3-10 1v14',star:'M11 3q1 8 9 9-8 1-9 9-1-8-9-9 8-1 9-9ZM19 2v6m-3-3h6',pot:'M3 10h18l-2 10H5L3 10Zm-2 3h3m16 0h3M2 7h20M9 6V4h6v2',add:'M12 4v16M4 12h16',search:'M17 17l5 5M19 10.5a8.5 8.5 0 1 1-17 0 8.5 8.5 0 1 1 17 0',clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',arrow:'M5 12h14m-6-6 6 6-6 6',leaf:'M3 22q3-9 12-12M6 16C0 2 16 7 21 2q1 21-15 14Z',prev:'M15 6l-6 6 6 6',next:'M9 6l6 6-6 6'};
const icon=k=>'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="'+paths[k]+'"/></svg>';
for(const [id,name] of Object.entries({bookLink:'book',findLink:'star',kitchen:'pot',add:'add',mag:'search'}))$(id).insertAdjacentHTML('afterbegin',icon(name));
const sprig='<svg class="sprig" viewBox="0 0 120 150" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M9 145Q63 104 83 26M53 96Q18 78 22 52Q55 68 53 96ZM63 80Q94 44 111 54Q99 84 63 80ZM39 113Q77 88 94 100Q70 125 39 113ZM71 61Q45 46 50 20Q73 35 71 61ZM81 36Q77 12 95 4Q106 21 81 36ZM30 122Q7 114 5 90Q25 92 30 122Z"/><path d="M53 96 31 66M71 61 54 32M64 80 98 61M42 113 81 105"/></svg>';
let page=1, token, rows=[], kitchen={}, kitchenRevision, tab='全部', slide=0, busy=false, timer, serial=0;
const featured=[['R11','蒜香裹着芥末的辛鲜，趁热剥一只。'],['R46','酥皮层层绽开，留一点时间给下午茶。'],['R27','菜心焯得青翠，淋上酱汁就能上桌。']];
const splits=s=>s.split(/[,，、;；\n]/).map(x=>x.trim()).filter(Boolean);
const fmt=t=>t.minutes?t.minutes+' 分钟':t.estimate?'约 '+t.estimate+' 分钟':'耗时未知';
const meta=r=>'<div class="meta"><span>'+icon('clock')+fmt(r)+'</span><span>'+icon('leaf')+r.ingredients.length+' 项投料</span></div>';
const button=(id,text,cls='')=>'<button type="button" id="'+id+'" class="'+cls+'">'+text+'</button>';
const byKey=new Map();
const getRow=k=>byKey.get(k);
async function api(path,data,headers={}){
 const res=await fetch('/api/'+path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-Notebook':token,...headers},body:JSON.stringify(data)});
 const v=await res.json();
 if(!res.ok) throw Error(Array.isArray(v.detail)?v.detail.map(d=>d.msg).join(' / '):v.detail);
 return v;
}
function notify(s){ $('toast').textContent=s;$('toast').hidden=false;clearTimeout(timer);timer=setTimeout(()=>$('toast').hidden=true,4000) }
function fail(e){
 const msg=e instanceof SyntaxError?'JSON 格式有误，请检查引号与逗号。':e.message.replace(/^Value error, /,'');
 if($('sheet').open&&$('error')) {
  $('error').textContent=msg;requestAnimationFrame(()=>$('error').scrollIntoView({block:'nearest'}))
 }else notify(msg)
}
window.addEventListener('unhandledrejection',e=>{fail(e.reason);e.preventDefault()});
function sheet(title,html){
 $('caption').textContent=title;$('content').innerHTML=html+'<p id="error" role="alert"></p>';
 if(!$('sheet').open)$('sheet').showModal();$('sheet').scrollTop=0;
}
$('close').onclick=()=>{if(!busy)$('sheet').close()};
$('sheet').oncancel=e=>{if(busy)e.preventDefault()};
function hero(){
 const [key,desc]=featured[slide],r=getRow(key);
 $('hero').innerHTML='<div class="spread"><div class="feature"><div class="eyebrow">'+icon('star')+'今日翻牌</div><h2>'+esc(r.title)+'</h2>'+meta(r)+'<p>'+desc+'</p>'+button('view','查看做法 '+icon('arrow'),'primary')+sprig+'</div>'+dishImage(r,'hero')+'</div><div class="pager">'+button('prev',icon('prev'))+'0'+(slide+1)+' / 03'+button('next',icon('next'))+'</div>';
 $('view').onclick=()=>detail(key);
 for(const k of ['prev','next']){$(k).setAttribute('aria-label',k==='prev'?'上一道':'下一道');$(k).onclick=()=>{slide=(slide+(k==='prev'?2:1))%3;hero()}}
}
function dishImage(r,view){
 if(!r.photo)return art(r)+(r.supplement&&view!=='mini'?'<span class="aiNote" title="此菜暂无授权配图">插画占位</span>':'');
 const path='/static/photos/'+(r.ai_photo?'ai/':'')+encodeURIComponent(r.key)+'.webp';
 const label=view==='mini'?'AI':view==='detail'?'AI 生成示意 · 配料以原文为准':'AI 示意';
 const note=r.ai_photo?`<span class="aiNote" title="AI 生成示意，配料以食谱为准">${label}</span>`:'';
 return `<img class="${view==='detail'?'photo':'cover'}" data-dish="${esc(r.key)}" src="${path}" loading="${view==='card'?'lazy':'eager'}" alt="">${note}`;
}
document.addEventListener('error',event=>{
 const img=event.target;
 if(!img.matches?.('img[data-dish]'))return;
 const r=getRow(img.dataset.dish);
 img.parentElement.querySelector('.aiNote')?.remove();
 img.outerHTML=r?art(r):'';
},true);
function art(r){
 const soup=['粥','汤羹','饮品'].includes(r.form),colors=['#e2e7d6','#f4dec3','#ecd9c9','#e9e6ce'];
 const plate=inside=>'<svg viewBox="0 0 240 145" class="art" aria-label="食谱插画" preserveAspectRatio="xMidYMid slice"><rect width="240" height="145" fill="'+colors[r.title.length%4]+'"/><g stroke="#76573e" stroke-width="2.4" stroke-linejoin="round" fill="#fffaf1"><ellipse cx="120" cy="77" rx="68" ry="52"/><ellipse cx="120" cy="77" rx="57" ry="43" stroke-width="1"/>'+inside+'</g></svg>';
 if(!soup&&r.ingredients.some(i=>i.name==='鸡蛋'))return plate('<path d="M126 45Q165 38 161 67Q184 103 135 105Q112 124 92 99Q59 90 85 65Q79 30 126 45Z" fill="#fff"/><circle cx="118" cy="75" r="23" fill="#f8b32b"/><path d="M104 73Q105 64 116 62" stroke="white" fill="none" stroke-width="4"/>');
 if(!soup&&r.ingredients.some(i=>i.groups.includes('蔬菜')))return plate('<path fill="#a5b564" d="M129 85Q58 73 88 43Q117 18 129 85ZM132 85Q100 31 145 43Q177 59 132 85Z"/><path d="m102 64 36 36m-9-12 15-29"/><circle cx="105" cy="90" r="22" fill="#df7653"/><path d="m95 74 7 8 14-6-10 12-15 2 8-6Z" fill="#71944c"/><circle cx="143" cy="90" r="17" fill="#eeb55a"/>');
 if(!soup&&r.ingredients.some(i=>i.name==='大米'||i.name==='面粉'))return plate('<path d="M76 94Q78 67 96 62Q106 39 133 52Q162 51 166 93Q123 116 76 94Z"/><path d="m91 81 5-6m10-7 4 3m5 17 6-5m10-15 7 4m10 14 4-7m-33-19 4 1" stroke-linecap="round"/>');
 return '<svg viewBox="0 0 240 145" class="art" aria-label="食谱插画" preserveAspectRatio="xMidYMid slice"><rect width="240" height="145" fill="'+colors[r.title.length%4]+'"/><ellipse cx="120" cy="118" rx="66" ry="7" fill="#44332015"/><g stroke="#755138" stroke-width="2.4" stroke-linejoin="round" fill="#fff9eb"><path d="M57 68Q68 120 120 119Q174 118 183 68Z"/><ellipse cx="120" cy="68" rx="63" ry="21"/><ellipse cx="120" cy="71" rx="55" ry="15" fill="'+(soup?'#edb759':'#dd905e')+'"/><path fill="#87a85a" d="M119 66Q88 30 76 54Q60 72 119 66ZM111 67Q142 20 153 45Q169 67 111 67Z"/><path d="M97 39q-9-8 0-16m18 9q-8-7 1-18M78 88q29 25 77 10" fill="none"/><circle cx="99" cy="68" r="10" fill="#dc5b3b"/><path d="M120 63l60-37m-51 43 58-33" stroke-width="4"/></g></svg>';
}
function comparison(r){
 const box=(name,d)=>'<div><b>'+name+' · '+d.status+'</b><br>'+esc([...d.hits,...d.unknown,...d.notes].join('；'))+'</div>';
 return '<div class="notice">'+box('公开证据',r.public_conservative)+box('结合自家声明',r.personal_override)+'</div>';
}
function cards(data,find=false){
 const grid=$('grid');
 if(!data.length){
  grid.innerHTML='<div class="empty"><h2>还没有符合条件的食谱</h2><p class="muted">'+(find?'请核对已识别的条件和排除原因。保留必要的忌口与过敏限制。':'换个关键词，或录入自己的第一道菜。')+'</p>'+button('emptyAdd','＋ 录入食谱','primary')+' '+button('clear','清除条件')+'</div>';
  $('emptyAdd').onclick=()=>edit();$('clear').onclick=()=>find?reset():clearBook();return
 }
 grid.innerHTML=data.map(d=>{
  const r=getRow(d.key);
  let explanation='';
  if(find){
    explanation='<div class="reason">'+esc(d.reasons.join(' · ')||'符合当前筛选')+'<small>'+esc(d.missing===null?'未启用库存比对':d.missing.length?'缺 '+d.missing.join('、'):'已列食材齐全')+'</small><small>'+esc(d.tools===null?'未启用厨具比对':(d.tools.length?'缺 '+d.tools.join('、'):'已列厨具齐全')+(d.plan_complete?'':' · 方案未核全'))+'</small><small>公开 '+d.public_conservative.status+' / 自家 '+d.personal_override.status+' · '+(r.nutrition?.covered?'营养覆盖 '+r.nutrition.covered+'/'+r.nutrition.total:'营养未知')+'</small></div>'
  }
  return '<button class="card" data-key="'+r.key+'"><div class="picture">'+dishImage(r,'card')+(r.private||r.form?'<span class="badge">'+(r.derived?'改良稿':r.private?'我的食谱':esc(r.form))+'</span>':'')+'</div><div class="entry"><h3>'+esc(r.title)+'</h3><p>'+r.caption+'</p>'+meta(r)+explanation+'</div></button>'
 }).join('');
 grid.querySelectorAll('button').forEach(el=>el.onclick=()=>detail(el.dataset.key))
}
const tabs={'全部':()=>true,'新增食谱':r=>r.supplement,'我的食谱':r=>r.private,
 '鱼虾海鲜':r=>r.seafood, '蔬菜':r=>r.vegetable,
 '汤羹':r=>r.form==='汤羹', '主食':r=>r.kind==='主食',
 '30 分钟内':r=>r.minutes&&r.minutes<=30};
const bookRules={'鱼虾海鲜':'荤菜或汤中，前两项主要投料有鱼、虾、蟹、头足类或贝类。不计水、盐、常用油、虾皮、干贝和可选料。面皮包馅主食另列。',
 '蔬菜':'以蔬菜为主的菜，前两项主要投料有蔬菜。可能含蛋、动物油或复合调料。查蛋奶素请用智能推荐的「素菜」。',
 '30 分钟内':'仅计明确总时长，估时和未知时长不参与筛选。'};
function indexRecipe(r){
 const required=r.ingredients.filter(i=>!i.optional);
 const names=[...new Set((required.length?required:r.ingredients).map(i=>i.name).filter(n=>n!==r.title))];
 const subs=names.filter(n=>!['水','盐','食用油','油'].includes(n));
 r.caption=esc((subs.length?subs:names).join(' · '));
 r.groups=new Set(required.flatMap(i=>i.groups));
 r.terms=[r.key,r.title,...r.ingredients.flatMap(i=>[i.name,...i.groups,...i.aliases])].map(t=>t.toLowerCase());
 byKey.set(r.key,r);
}
const contains=(r,q)=>!q||r.terms.some(t=>t.includes(q));
$('tabs').innerHTML=Object.keys(tabs).map(k=>'<button>'+k+'</button>').join('');
for(const b of $('tabs').children)b.onclick=()=>{tab=b.textContent;browse(true)};
const jump=n=>{page=n;browse();$('bookTop').scrollIntoView({block:'start'})};
$('pageNumber').onchange=e=>jump(+e.target.value);
$('prevPage').onclick=()=>jump(page-1);
$('nextPage').onclick=()=>jump(page+1);
$('toTop').onclick=()=>window.scrollTo(0,0);
function browse(reset=false){
 if(reset)page=1;
 const q=$('search').value.trim();
 const group=({'禽':'禽肉','禽类':'禽肉','肉类':'肉','鱼类':'鱼'})[q]||q;
 const term=q.toLowerCase(), soup=['鱼汤','牛肉汤'].includes(q);
 const meat=['肉','鱼','虾','贝类','禽肉','鸡肉','鸭肉','猪肉','牛肉','羊肉'].includes(group);
 const filtered=rows.filter(r=>{
  if(!tabs[tab](r))return false;
  if(r.title===q)return true;
  if(meat)return r.groups.has(group);
  if(soup)return r.form==='汤羹'&&r.groups.has(q.slice(0,-1));
  return contains(r,term)||r.form.includes(q)||r.plans.some(p=>p.names.some(n=>n.includes(q)));
 });
 const size=12,pages=Math.ceil(filtered.length/size);
 page=Math.max(1,Math.min(page,pages));
 const start=(page-1)*size;
 $('count').textContent=filtered.length+' 篇'+(filtered.length!==rows.length?' / 全库 '+rows.length+' 篇':'');
 $('bookRule').textContent=bookRules[tab]||'';
 for(const b of $('tabs').children)b.classList.toggle('on',tab===b.textContent);
 const first=['R06','R27','R46','R18'];
 const rank=r=>q&&r.title===q?-2:r.private?-1:first.includes(r.key)?first.indexOf(r.key):4;
 cards(filtered.sort((a,b)=>rank(a)-rank(b)).slice(start,start+size));
 $('pageBar').hidden=!filtered.length;
 $('pageRange').textContent='第 '+(start+1)+'–'+Math.min(start+size,filtered.length)+' 篇，共 '+filtered.length+' 篇';
 const select=$('pageNumber');
 if(select.length!==pages)select.replaceChildren(...Array.from({length:pages},(_,i)=>new Option((i+1)+' / '+pages,i+1)));
 select.value=page;
 $('prevPage').disabled=page===1;$('nextPage').disabled=page>=pages;
}
function clearBook(){tab='全部';$('search').value='';browse(true)}
$('search').oninput=()=>browse(true);
$('directory').onclick=()=>{
 sheet('食材与调料查询','<label>名称、别名或分类<input id="term" type="search" maxlength="64" placeholder="例如，郫县豆瓣、oregano、高汤"></label><small>仅供查词，不代表已有库存。可调味是一种用途，配方和忌口成分需另核。</small><div id="lookup" aria-live="polite"></div>');
 const input=$('term'), out=$('lookup');
 let request=0;
 input.oninput=async()=>{
  const id=++request, d=await api('ingredients?q='+encodeURIComponent(input.value.trim()));
  if(id!==request)return;
  out.innerHTML=(d.review?'<p class="notice">需确认 · '+esc(d.review.说明)+' · '+esc(d.review.候选)+'</p>':'')+
   '<p>共 '+d.count+' 项'+(d.count>d.items.length?'，显示前 '+d.items.length+' 项，请细化检索':'')+'</p>'+
   d.items.map(r=>'<div class="row"><div><b>'+esc(r.简中名)+'</b> · '+esc(r.英文名)+'<br><small>'+esc(r.分类)+(r.可调味==='是'?' · 可调味':'')+(r.按制品核配方==='是'?' · 配方待核':'')+'<br>'+esc(r.别名.split('|').join('、'))+'</small></div><a target="_blank" rel="noreferrer" href="'+esc(r.来源网址)+'">'+esc(r.来源+' · '+r.记录定位)+'</a></div>').join('');
 };
 input.value=$('search').value.slice(0,64);input.focus();input.oninput();
};
async function recommend(){
 const seq=++serial;
 const q={text:$('wish').value.trim(),ingredient:$('food').value,form:$('form').value,minutes:+$('time').value||null,in_stock:$('stock').checked,tools_ready:$('ready').checked};
 const d=await api('recommend',q);if(seq!==serial)return;
 const i=d.intent, conditions=[...new Set([...i.require,...i.forms,...i.avoid.map(x=>'避开'+x),...(i.allergens||[]).map(x=>'过敏排除 '+x)])];
 conditions.push(...(i.styles||[]));
 if(i.minutes!==null)conditions.push(i.minutes+' 分钟内');
 $('profile').textContent='本地规则 · '+(kitchen.enabled?'使用厨房档案':'不使用库存与调料声明')+' · 忌口与过敏原 '+([...kitchen.avoid,...kitchen.allergens].join('、')||'未设置');
 $('criteria').innerHTML='<h2>'+d.results.length+' 道符合 <small>'+esc(conditions.join(' ＋ ')||'不限食材与形态')+'</small></h2>'+(i.unknown.length?'<p class="warn">暂未识别 '+esc(i.unknown.join('、'))+'，请换个说法或使用筛选。</p>':'')+'<p class="muted">'+esc(Object.entries(d.excluded).map(([k,v])=>k+' '+v+' 道').join(' · '))+'</p>';
 for(const [style,rule] of Object.entries(d.definitions||{})){
  const p=document.createElement('p');p.textContent=style+' · '+rule;$('criteria').append(p)
 }
 const unknown=d.excluded['忌口或过敏原未知']||0;
 if(unknown){
  const p=document.createElement('p');p.className='notice';
  p.textContent='按本次条件，有 '+unknown+' 道无法排除忌口或过敏原，已隐藏。'+
    (d.incomplete?'其中 '+d.incomplete+' 道投料清单未核全。':'')+
    '请在食谱库查看「厨房核查」，对照原方和包装标签。筛选结果不能保证成品安全。';
  $('criteria').append(p)
 }
 cards(d.results,true)
}
function reset(){$('query').reset();recommend()}
$('reset').onclick=reset;$('query').onsubmit=e=>{e.preventDefault();recommend()};
$('query').onchange=e=>{if(e.target.id!=='wish')recommend()};
for(const s of ['想吃鱼且要喝汤','想吃虾','想喝汤','素菜','荤菜','快手','快手素菜','30 分钟内']){
 const b=document.createElement('button');b.type='button';b.textContent=s;b.onclick=()=>{$('wish').value=s;recommend()};$('ideas').append(b)
}
for(const [id,items] of Object.entries({food:'鱼 虾 贝类 肉 禽肉 猪肉 牛肉 鸡蛋 蔬菜 水果 谷物'.split(' '),form:'汤羹 汤面 粥 米饭 蒸蛋羹 拌面 饮品 炒菜 凉拌 糕点'.split(' ')}))for(const v of items)$(id).add(new Option(v,v));
function route(){
 serial++;
 const routes=new Map([['book',browse],['find',recommend],['lab',openLab],['week',loadWeek]]);
 const hash=location.hash.slice(1), target=routes.has(hash)?hash:'book';
 for(const name of routes.keys()){
  $(name).hidden=name!==target;
  $(name+'Link').classList.toggle('on',name===target);
 }
 $('pageBar').hidden=true;
 $('grid').hidden=$('find').hidden&&$('book').hidden;
 return routes.get(target)();
}
async function refresh(){
 const d=await api('recipes');rows=d.rows;
 byKey.clear();
 rows.forEach(indexRecipe);
 kitchen=d.kitchen;kitchenRevision=d.kitchen_revision;hero();await route()
}
window.onhashchange=()=>{route();window.scrollTo(0,0)};
function kcal(n){
 if(!n||!n.covered)return '营养未知'+(n?' · 覆盖 0/'+n.total+' 项':'');
 const range=spanRange(n.subtotal.kcal);
 return '单菜原谱参考 · 已知投料约 '+range+' 千卡 · 覆盖 '+n.covered+'/'+n.total+' 项'+(n.covered<n.total?'，仅为已知小计':'')+'。采用 USDA 食品与份量代理，未计烹调损耗。'
}
async function detail(key){
 const d=await api('recipes/'+key);
 const origin=d.private?(d.source.url||'本地摘文')+' '+(d.source.fetched_at||''):d.supplement?d.source.author+' · '+d.source.locator+' · '+d.source.license:'HowToCook · '+d.key+' · '+d.source.source_path;
 sheet(d.title,(d.photo||d.supplement?'<div class="detailPicture">'+dishImage(d,'detail')+'</div>':'')+
 meta(d)+(d.supplement?'<p class="notice">来源做法摘要 · '+(d.source.servings==='-'?'人数未明':esc(d.source.servings)+' 人份')+' · <a target="_blank" rel="noopener noreferrer" href="'+esc(d.source.url)+'">查看原文 ↗</a><br>'+(d.source.code?esc(d.source.author)+' · '+esc(d.source.license)+'<br>'+esc(d.source.note||'')+' 按原方规格选料，复合配方及过敏原请核标签。':'可选和替代项见步骤。')+'计时以实际熟度为准，未注明时点的备料请查原文。</p>':'')+(d.lineage?lineageNote(d.lineage):'')+'<p class="muted">'+esc(kcal(d.nutrition))+'<br>时间依据 · '+esc(d.time_ref)+'</p>'+
 (d.private?'<div class="actions">'+(d.lineage?'':button('change','修改食谱'))+button('delete','删除','warn')+'</div>':'')+
 '<h3>食材与用量</h3><small>'+(d.complete?'清单已核对':'清单未核全')+(d.supplement?' · L 为摘要行号':d.lineage?' · L 为改良稿行号':' · L 为原文行号')+'</small>'+
 d.ingredients.map(i=>'<div class="row"><b>'+esc(i.name)+(i.optional?'（可选）':'')+'</b><span>'+esc(i.amount)+'　<small>L'+i.line+'</small></span></div>').join('')+
 '<h3>需要的厨具</h3>'+esc(d.plans.map(p=>p.names.join('、')+(p.complete?'':'（未核全）')).join(' 或 ')||'未知')+
 '<h3>厨房核查</h3>'+comparison(d)+'<small>仅核对已登记成分，不能证明成品安全。</small>'+
 (d.source.note&&!d.source.code?'<p>附注 · '+esc(d.source.note)+'</p>':'')+'<h3>'+(d.lineage?'改良稿步骤':'制作步骤')+'</h3><ol>'+d.steps.map(s=>'<li>'+esc(s.text)+' <small>L'+s.line+'</small></li>').join('')+
 '</ol><h3>'+(d.supplement?'来源与摘要':d.lineage?'改良稿记录':'来源与原文')+'</h3><small>'+esc(d.lineage?'实验室生成，非底菜原文':origin)+'</small><details><summary>'+(d.supplement?'核对摘要与定位':d.lineage?'逐行核对改良稿':'逐行核对原文')+'</summary><div class="evidence">'+esc(d.lines.map((l,n)=>(n+1)+'　'+l).join('\n'))+'</div></details>');
 if(d.private){
  if(!d.lineage)$('change').onclick=()=>edit(d);
  $('delete').onclick=()=>{
   sheet('删除个人食谱','<p>确认删除「'+esc(d.title)+'」？删除后无法恢复。</p>'+button('yes','确认删除','primary')+' '+button('no','取消'));
   $('no').onclick=()=>detail(key);
   $('yes').onclick=async()=>{await api('delete/'+key,{confirmed:true,revision:d.revision});$('sheet').close();await refresh();prepChanged();notify('已删除个人食谱')}
  }
 }
}
const fields={ingredients:'现有食材',equipment:'现有厨具',avoid:'忌口',allergens:'过敏原'};
$('kitchen').onclick=()=>{
 const expected=kitchenRevision;
 const decl=k=>Object.entries(kitchen[k]).map(([n,vs])=>n+'：'+vs.join('、')).join('\n');
 sheet('我的厨房','<p class="muted">档案只保存在本机。多项用逗号或顿号分隔。</p><label><input type="checkbox" id="enabled" '+(kitchen.enabled?'checked':'')+'> 使用库存、厨具和自家调料声明</label><small>关闭后仍按公开证据核查忌口与过敏原。证据不足的菜不推荐。</small>'+
 Object.entries(fields).map(([k,v])=>'<label>'+v+'<input id="k'+k+'" value="'+esc(kitchen[k].join('、'))+'"></label>').join('')+
 '<h3>自家调料声明</h3><small>按实际标签填写，每行一项，例如「酱油：小麦、大豆」。不含声明仅补充普通忌口的复合料证据，不能抵消已知风险或排除未知过敏原。</small>'+
 ['contains','absent'].map((k,i)=>'<label>'+(i?'已核对不含':'明确含有')+'<textarea rows="2" id="'+k+'">'+esc(decl(k))+'</textarea></label>').join('')+
 button('saveKitchen','保存厨房档案','primary'));
 $('saveKitchen').onclick=async()=>{
  const k={enabled:$('enabled').checked};
  for(const f of Object.keys(fields))k[f]=splits($('k'+f).value);
  for(const id of ['contains','absent']){
   const vals=new Map();
   for(const l of $(id).value.split('\n').filter(v=>v.trim())){
    const pair=l.split(/[:：]/);
    if(pair.length!==2||!pair[0].trim()||!splits(pair[1]).length)throw Error('调料声明请用「名称：成分」格式');
    const name=pair[0].trim();vals.set(name,[...(vals.get(name)||[]),...splits(pair[1])])
   }
   k[id]=Object.fromEntries(vals)
  }
  await api('kitchen',k,expected?{'X-Kitchen-Revision':expected}:{});
  $('sheet').close();await refresh();prepChanged();notify('厨房档案已保存')
 }
};
$('add').onclick=()=>edit();
function edit(existing=null,raw=null,structured=false){
 const source=raw??(existing?.draft?JSON.stringify(existing.draft,null,2):'');
 sheet(existing?'修改个人食谱':'录入食谱','<div class="tabs"><button id="plain">粘贴原文</button><button id="json">Skill JSON</button></div><p class="muted" id="tip"></p><textarea rows="12" id="raw" aria-label="食谱内容"></textarea><p class="muted">仅在本机处理。先做证据检查，再预览合图校验结果。</p>'+button('parse','检查并编辑','primary'));
 const buffers=['',''];let mode=raw!==null?structured:!!existing;buffers[+mode]=source;
 function select(json){
  mode=json;$('raw').value=buffers[+mode];$('raw').placeholder=json?'粘贴 recipe-ingest 生成的 JSON':'菜名：…\n食材：名称 用量、名称 用量\n厨具：…\n步骤：\n1. …\n2. …';
  $('tip').textContent=json?'使用宿主已提取的 JSON，原文和网址只作证据。':'本地规则解析，不调用模型。首行写菜名，食材用顿号分开，步骤每行一条。';
  $('plain').classList.toggle('on',!json);$('json').classList.toggle('on',json)
 }
 select(mode);$('raw').oninput=()=>buffers[+mode]=$('raw').value;
 $('plain').onclick=()=>select(false);$('json').onclick=()=>select(true);
 $('parse').onclick=async()=>{
  const value=$('raw').value;
  if(!value.trim())throw Error('请先粘贴食谱');
  const draft=mode?JSON.parse(value):await api('parse',{text:value});
  if(!draft?.source?.text||!draft?.ingredients?.length||!draft.steps?.length)throw Error('请检查 JSON 结构');
  correct(existing,draft)
 }
}
function correct(existing,draft){
 const orig=JSON.stringify(draft,null,2);
 const items=(kind,list)=>list.map((item,i)=>{
  const input=(field,label,value)=>'<input aria-label="'+label+(i+1)+'" placeholder="'+label+'" data-field="'+field+'" value="'+esc(value)+'">';
  return '<div class="correct" data-kind="'+kind+'" data-idx="'+i+'">'+input('line','行号',item.line)+
   (kind==='steps'?'<textarea data-field="text" aria-label="步骤'+(i+1)+'">'+esc(item.text)+'</textarea>':input('text','原词',item.text))+
   (kind==='ingredients'?input('amount','用量',item.amount)+(item.choice?input('choice','选用',item.choice):''):'')+'</div>'
 }).join('');
 sheet('核对录入内容','<p>左栏为原文行号。修订原词、用量和步骤时，请保持与原文一致。</p><details><summary>查看带行号的原文</summary><div class="evidence">'+esc(draft.source.text.split('\n').map((s,i)=>i+1+'　'+s).join('\n'))+'</div></details>'+
 '<h3>菜名</h3>'+items('title',[draft.title])+'<h3>食材与用量</h3>'+items('ingredients',draft.ingredients)+'<h3>厨具</h3>'+(items('equipment',draft.equipment||[])||'未提及')+'<h3>步骤</h3>'+items('steps',draft.steps)+
 '<details><summary>高级编辑 · JSON</summary><textarea rows="10" id="draft">'+esc(orig)+'</textarea></details><div class="actions">'+button('return','修改原文')+button('check','校验并预览','primary')+'</div><div id="status"></div>');
 $('draft').oninput=()=>{for(const el of document.querySelectorAll('.correct [data-field]'))el.disabled=true};
 for(const el of document.querySelectorAll('.correct [data-field]'))el.oninput=()=>{
  const {kind,idx}=el.parentElement.dataset,field=el.dataset.field;
  const target=kind==='title'?draft.title:draft[kind][idx];
  target[field]=field==='line'?Number(el.value):el.value||null;
  $('draft').value=JSON.stringify(draft,null,2)
 };
 $('return').onclick=()=>edit(existing,draft.source.text,false);
 $('check').onclick=async()=>{
  const data=JSON.parse($('draft').value);
  if($('draft').value!==orig)data.extractor='manual';
  const body={draft:data,replace:existing?.key??null,revision:existing?.revision??null};
  const res=await validate('preview',body);
  if(res)preview(existing,body,res)
 }
}
async function validate(path,body){
 if(busy)return;
 busy=true;
 const start=performance.now(),status=$('status'),saving=path.endsWith('confirm');
 const controls=[...$('sheet').querySelectorAll('button:not(:disabled),textarea:not(:disabled),input:not(:disabled),select:not(:disabled)')];
 controls.forEach(el=>el.disabled=true);
 status.innerHTML='<div class="notice"><b role="status">'+(saving?'正在复核并保存':'正在校验，尚未保存')+
  '</b> · <span id="elapsed"></span><p>'+(saving?'复核预览凭证和当前库版本。':'检查投料与步骤是否完整、关系是否合规、合入后有无逻辑冲突。首次或需要全库检查时可能超过一分钟。')+
  '请保持窗口打开。</p></div>';
 const elapsed=$('elapsed');
 const tick=()=>elapsed.textContent='已用 '+Math.floor((performance.now()-start)/1000)+' 秒';
 tick();const clock=setInterval(tick,500);
 $('error').textContent='';
 status.scrollIntoView({block:'nearest'});
 try{return await api(path,body)}catch(e){fail(e)}
 finally{clearInterval(clock);busy=false;status.replaceChildren();controls.forEach(el=>el.disabled=false)}
}
async function confirmDraft(body,preview,trial=false){
 const accept=$(trial?'trialAccept':'accept');
 if(accept&&!accept.checked)throw Error(trial?'请先核对新增实体':'请先确认新增实体');
 const result=await validate(trial?'lab/confirm':'confirm',{...body,token:preview.token,confirmed:true,accept_new:!!accept});
 if(!result)return;
 $('sheet').close();
 if(!trial){page=1;tab='我的食谱';$('search').value=''}
 await refresh();
 if(!trial){prepChanged();notify('已保存到个人库')}
 await detail(result.saved)
}
function preview(existing,body,p){
 const d=p.draft, lines=d.source.text.split('\n');
 sheet('入库预览 · '+d.title.text,'<div class="notice">SHACL、OWL 2 DL、HermiT 均通过 · '+p.checks.triples+' 条三元组</div><p>'+esc(d.source.url||'本地摘文')+' · '+esc(d.source.fetched_at||d.extractor)+' · '+esc(p.form||'形态未知')+'</p>'+
 '<h3>用料</h3>'+d.ingredients.map(i=>'<div class="row"><b>'+esc(i.choice||i.text)+(i.optional?'（可选）':'')+'</b><span>'+esc(i.amount||'用量未知')+' · L'+i.line+'</span></div>').join('')+
 '<h3>厨具</h3>'+esc(d.equipment.map(i=>i.text+' L'+i.line).join('、')||'未知')+'<h3>步骤</h3><ol>'+d.steps.map(s=>'<li>'+esc(s.text)+' · L'+s.line+'</li>').join('')+'</ol>'+
 '<details><summary>核对实体、别名与原文</summary>'+p.matches.map(m=>'<p>'+esc(m.raw+' → '+m.name+' · '+m.status+(m.group?' · '+m.group:''))+'<br><small>'+esc(m.iri+' · L'+m.line+' '+lines[m.line-1])+'</small></p>').join('')+'</details>'+
 p.matches.filter(m=>m.review).map(m=>'<p class="notice">'+esc(m.raw+' 未自动匹配 · '+m.review.说明+' · '+m.review.候选)+'</p>').join('')+
 (p.pending.length?'<label><input type="checkbox" id="accept"> 确认新增 '+esc(p.pending.join('、'))+'</label>':'')+
 '<div class="actions">'+button('back','返回修订')+button('save','确认保存','primary')+'</div><div id="status"></div>');
 $('back').onclick=()=>correct(existing,d);
 $('save').onclick=()=>confirmDraft(body,p)
}
window.addEventListener('DOMContentLoaded',async()=>{token=(await api('session')).token;await refresh()});
