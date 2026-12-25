from model import *
start=time.monotonic()
vocab=[l.split('\t') for l in read('data/ingredients.tsv').splitlines()]
lex={z:(k,c) for k,z,c,en in vocab}
english={z:en for k,z,c,en in vocab}
orig=dict(P='PlantIngredient',W='MineralOrWaterIngredient',F='FungiIngredient',M='AnimalFleshIngredient',E='EggOrDairyIngredient',C='CompoundIngredient',U='Ingredient')
tools=dict(Wok='炒锅',Steamer='蒸锅',RiceCooker='电饭煲',Oven='烤箱',PotBoil='煮锅',Pot='锅型待定',Bowl='碗',Spoon='勺',Spatula='锅铲',Basin='盆',Plate='盘',Knife='刀',Lid='锅盖',Chopsticks='筷子',Tray='烤盘',Fridge='冰箱')
heat=['Wok','Steamer','RiceCooker','Oven','PotBoil']
methods=dict(切='Cut',洗='Wash',蒸='Steam',炒='Fry',煮='Boil',焖='Braise',烤='Bake',搅拌='Stir',腌='Marinate',熬='Simmer',浸泡='Soak',冷藏='Chill',打散='Beat',加热='Heat',翻拌='Mix',焯='Blanch')
units='g ml 个 颗 瓣 片 滴 汤匙 升 倍 份'.split()
profiles={l[:2]:l.split('|') for l in read('data/annotations.txt').splitlines() if l and not l.startswith('#')}
g=graph();evidence=[];records=[];auto=[];changes=[];pending=[];origins=defaultdict(set)
def put(x,**kw):
 for k,v in kw.items():g.add((x,R[k],v if isinstance(v,URIRef) else L(v)))
def make(x,c,z,en):
 y=R[x];individual(g,y,R[c],z,en);return y
def proof(key,n,v,rule='line',status='normalized',end=None):
 evidence.append(dict(field=key,source_path=r['source_path'],line_start=n,line_end=end or n,raw_text='\n'.join(ls[n-1:end or n]),normalized_value=v,evidence_status=status,rule_id=rule))
def ing(z,n):
 code,c=lex[z];k=code+('_'+id if c=='C' else '')
 y=make(k,orig[c],z,english[z]+' ('+k+')')
 g.add((y,T,R.Ingredient));origins[y].add(id+':'+str(n))
 put(y,originStatus={'C':'unresolvedComposition','U':'unknown'}.get(c,'lexical:'+c))
 if c=='C':
  put(y,componentListComplete=False,componentBasis=id+':'+str(n)+' 未见完整产品组成')
  if z=='花生酱':put(y,hasComponent=ing('花生',n))
 proof(k+'.origin',n,[z,c],'ingredients.tsv','unknown' if c in 'CU' else 'normalized')
 return y
def role(z):
 if z in '水 食用油 油 生粉 虫草花 莲子 红枣 枸杞'.split():return '主料' if z=='水' and id in ('R13','R15') else '辅料'
 return '主料' if z in '叶菜 花菜 南瓜 西红柿 香芹 西葫芦 鸡蛋 鸡肉 冬瓜 洋葱 猪肉 鸡翅 罗氏虾 黔式腊肠 娃娃菜 小米 大米 金针菇 银耳 三文鱼 面 蕨根粉 荞麦面 生菜 全脂牛奶'.split() else '调料'
def quantity(q,n):
 d=dict(rawQuantityText=ls[n-1])
 if q=='?':d.update(quantityKind='Unknown',missingReason=f'{id}:{n} 未列独立用量')
 elif q.startswith('~'):d.update(quantityKind='Qualitative',description=q[1:])
 elif q.startswith('='):
  a,b=q[1:].split(':');d.update(quantityKind='Conditional',condition=a,expression=ls[n-1])
  if b:d['hasUnit']=b
 else:
  lo,hi,unit=re.fullmatch(r'([\d.]+)(?:-([\d.]+))?(.+)',q).groups()
  d.update(hasUnit=unit)
  if hi:d.update(quantityKind='Range',lower=lo,upper=hi)
  else:d.update(quantityKind='Exact',amount=lo)
 return d
def steps():
 a=ls.index('## 操作');b=ls.index('## 附加内容')
 return [n for n,l in enumerate(ls,1) if a+1<n<=b and (re.match(r'^\d+\. ',l) and not l.endswith('：') or re.match(r'^   - ',l))]
for r,ls in rows():
 id=r['id'];num=id[1:];x=make(id,'Recipe',r['title'],'Recipe '+id)
 _,tm,serv,eq,us,edges,cand,note=profiles[num]
 extracted_steps=steps()
 ss=extracted_steps.copy()
 # 仅过滤操作段尾部独立的品尝、完成语或验收描述，保留全部原文和自动版行号。
 if re.match(r'^\d+\.\s*(?:Enjoy\b|吃$|完成啦|出锅标准：|一盘.+就好了)',ls[ss[-1]-1]):
  proof(id+'.nonAction',ss.pop(),'收尾描述','non-action')
 st={i:R[id+f'_S{i:02}'] for i in range(1,len(ss)+1)}
 calc=ls.index('## 计算');op=ls.index('## 操作')
 raw=[]
 for n,l in enumerate(ls,1):
  if calc+1<n<=op:
   match=re.match(r'[-*] ([一-鿿]+)\s*(\d+(?:\.\d+)?)\s*(g|ml|克|个|片|瓣|滴)',l)
   if match:raw.append([n,*match.groups()])
  if l and (n>op+1 or '可选' in l) and re.search('油|调|盐|酱|锅|刀|水|可选|替代|可加|或|蜂蜜|加|碗|蒜|糖',l):
   pending.append([id,n,l,'对照基准与清单；未明事项待审',note])
 auto.append(dict(id=id,quantities=raw,steps=extracted_steps,components=[],edges=[]))
 tn,t=tm.split(',');tn=int(tn);dn=next(i for i,l in enumerate(ls,1) if '★' in l)
 d=dict(sourceId='E'+num,difficultyLevel=ls[dn-1].count('★'),timeSource=f'{id}:{tn}',ingredientListComplete=cand=='-',listBasis=note)
 if t.isdigit():d['totalTimeMinutes']=Decimal(t)
 else:
  d['timeUnknown']='原文近似' if t.startswith('~') else '非单值或冲突：'+t
  if t.startswith('~'):d['estimatedTimeMinutes']=Decimal(t[1:])
  elif t.startswith('区间'):d['timeRange']=t
 if serv=='-':d['servingUnknown']='无确定人数'
 else:
  a,b=serv.split('@')
  if '-' in a:d.update(servingMin=int(a.split('-')[0]),servingMax=int(a.split('-')[1]),servingUnknown='仅有区间')
  else:d['servingSize']=int(a)
 for k,v in d.items():
  pos=dn if k.startswith('difficulty') else (int(b) if serv!='-' else calc+1) if k.startswith('serving') else tn if 'time' in k.lower() else 1
  proof(id+'.'+k,pos,v if not isinstance(v,Decimal) else str(v),'scope-1.1','estimated' if k.startswith('estimated') else 'unknown' if 'Unknown' in k else 'normalized',len(ls) if pos==1 else None)
 put(x,**d)
 if cand!='-':
  for item in cand.split():
   n,z=item.split(':');put(x,candidate=item);proof(id+'.candidate',int(n),z,'option','unresolved')
 for i,n in enumerate(ss,1):
  y=make(short(st[i]),'CookingStep',r['title']+f'步骤{i}',f'{id} step {i}')
  put(x,hasStep=y);put(y,stepIndex=i,stepText=ls[n-1],stepEvidence=f'{id}:{n}')
  meth=[]
  for z,k in methods.items():
   if z in ls[n-1] and not (z=='炒' and '炒锅' in ls[n-1] and '炒' not in ls[n-1].replace('炒锅','')):
    put(y,usesMethod=make('Method'+k,'CookingMethod',z,k));meth.append(k)
  proof(short(y),n,dict(index=i,methods=meth),'action')
 for edge in edges.split():
  i,j=map(int,edge.split('>'))
  msg=f'{id}:{ss[i-1]}→{ss[j-1]} 前步产物、器具或加热状态为后步前提'
  put(st[i],directlyPrecedes=st[j],edgeEvidence=str(st[j])+'|'+msg)
  proof(id+'.edge',ss[i-1],edge,'dependency',end=ss[j-1])
 plan=make(id+'_P1','EquipmentPlan',r['title']+'基准方案',id+' equipment plan')
 complete=any(e.split(':')[0] in heat for e in eq.split()) and 'Pot:' not in eq
 put(x,hasEquipmentPlan=plan,plansComplete=complete);put(plan,compatible=True,planComplete=complete)
 for entry in eq.split():
  k,n=entry.split(':')
  y=make(k,'HeatCookware' if k in heat else 'Equipment' if k=='Pot' else 'PrepTool',tools[k],k)
  g.add((y,T,R.Equipment));put(plan,requiresEquipment=y);proof(id+'.equipment',int(n),k,'equipment')
 for n,l in enumerate(ls,1):
  if '燃气' in l or '火源' in l:put(plan,prerequisite=f'{id}:{n} '+('燃气' if '燃气' in l else '火源'))
 proof(id+'.planComplete',op+1,complete,'equipment','normalized' if complete else 'unknown',ss[-1])
 counts=Counter();uses=[]
 for item in us.split():
  s,inds=item.rstrip('!').split('@')
  n,s=re.match(r'(\d+)(.+)',s).groups();n=int(n)
  z=next(z for z in sorted(lex,key=len,reverse=True) if s.startswith(z));q=s[len(z):]
  uid=id+'_U'+str(n)+('' if not counts[n] else chr(96+counts[n]));counts[n]+=1
  u=make(uid,'IngredientUsage',z+'投料'+uid,'Usage '+uid)
  v=make(uid+'_Q','QuantitySpecification',z+'用量'+uid,'Quantity '+uid)
  put(x,hasIngredientUsage=u)
  put(u,hasQuantity=v,refersToIngredient=ing(z,n),role=role(z),usageEvidence=f'{id}:{n}',isOptional=item.endswith('!'))
  if inds!='-':
   for j in inds.split(','):put(u,usedAt=st[int(j)])
  val=quantity(q,n)
  last=n
  if val.get('condition')=='米种':
   last=n+1;val['rawQuantityText']=val['expression']=' / '.join(ls[n-1:last])
  for k,a in val.items():
   if k=='hasUnit':a=make('Unit'+str(units.index(a)),'Unit',a,'gram millilitre piece head clove slice drop tablespoon litre multiple part'.split()[units.index(a)])
   if k in ['amount','lower','upper']:a=Decimal(a)
   put(v,**{k:a})
  info=dict(id=uid,ingredient=z,role=role(z),quantity=val,steps=inds,optional=item.endswith('!'))
  uses.append(info);proof(uid,n,info,'line-event','unknown' if q=='?' else 'normalized',end=last)
 proof(id+'.title',next(i for i,l in enumerate(ls,1) if l.startswith('# ')),r['title'],'heading')
 records.append(dict(id=id,title=r['title'],source_path=r['source_path'],usage=uses,steps=ss,edges=edges,equipment=eq,candidates=cand,review=note))
 changes.append(dict(id=id,auto=auto[-1],curated=records[-1],components=['花生酱→花生'] if '花生酱' in us else [],basis=note))
for y,refs in origins.items():
 z=str(next(l for l in g.objects(y,RDFS.label) if l.language=='zh'))
 for t,names in dict(peanut=['花生','花生酱'],shrimp=['罗氏虾'],onion=['葱','洋葱'],ginger=['姜'],garlic=['蒜']).items():
  status='present' if z in names else 'unknown' if lex[z][1] in 'CU' else 'verifiedAbsent'
  if status=='present' and t in ('peanut','shrimp'):put(y,hasAllergen=make('Risk'+t,'Allergen',{'peanut':'花生','shrimp':'虾'}[t],t))
  a=make(short(y)+'_'+t,'Assessment',z+'筛查'+t,short(y)+' check '+t)
  put(y,hasAssessment=a);put(a,target=t,status=status,basis=','.join(sorted(refs))+' '+dict(present='专名命中',unknown='配方或来源未核全',verifiedAbsent='单一原料与目标异源，依01词表')[status])
screen=[]
for x in sorted(g.subjects(T,R.Recipe)):
 for t in ('peanut','shrimp','onion','ginger','garlic'):
  hits=[];gap=[];checked=[]
  for y in explicit(g,x,R.usesIngredient):
   for z in {y,*g.objects(y,R.hasComponent)}:
    matches=[a for a in g.objects(z,R.hasAssessment) if str(g.value(a,R.target))==t]
    assert len(matches)==1,(x,t,z)
    status=str(g.value(matches[0],R.status))
    checked.append(short(matches[0]))
    if status=='present':hits.append(short(z))
    if status=='unknown':gap.append(short(z))
  gap.extend(map(str,g.objects(x,R.candidate)))
  screen.append([short(x),t,'present' if hits else 'unknown' if gap else 'verifiedAbsent',','.join(sorted(hits)),','.join(sorted(gap)),','.join(sorted(checked)),str(g.value(x,R.sourceId))])
table(DATA/'target_coverage.csv','id target status hits gaps assessments evidence',screen)
save(DATA/'evidence.json',evidence);save(DATA/'extracted_recipes.json',records);save(DATA/'automatic.json',auto)
save(DATA/'corrections.json',changes);table(DATA/'review_queue.csv','id line text status context',pending)
save(OUT/'closure.json',closures(g,True))
assert set(g.subjects(T,R.Recipe))=={R[r['id']] for r,l in rows()}
assert not any(list(g.subjects(T,R[c])) for c in CLASSES)
assert not any('fixture' in str(v) for t in g for v in t if isinstance(v,URIRef))
a=ttl(g,ONT/'recipe_instances.ttl');f=ttl(graph().parse(ONT/'recipe_core.ttl')+a,ONT/'recipe_full.ttl')
closures(f)
stage('G5_build',start,records=len(records),triples=len(f),usages=len(list(g.subjects(T,R.IngredientUsage))),steps=len(list(g.subjects(T,R.CookingStep))),annotations=digest('data/annotations.txt'))
