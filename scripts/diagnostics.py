"""仅用于报告。独立于 §8.2 门禁，不用图谱冒充外部金标。"""
from model import *

def calculate(g,diff,params,classes):
 ids={short(i) for i in g.subjects(T,R.Recipe)}
 ingredients=set(g.subjects(T,R.Ingredient))
 compounds=set(g.subjects(T,R.CompoundIngredient))
 usage=dict(g.subject_objects(R.refersToIngredient))
 def is_known(x):
  return any((x,T,c) in g for c in [R.AnimalIngredient,R.AnimalFleshIngredient,R.OtherAnimalIngredient,R.EggOrDairyIngredient,R.PlantIngredient,R.FungiIngredient,R.MineralOrWaterIngredient])
 def complete(x):
  members=set(g.objects(x,R.hasComponent))
  return bool(g.value(x,R.componentListComplete)) and bool(members) and all(is_known(v) for v in members)
 def rate(n,d):return dict(n=n,d=d,rate=f'{n/d:.2%}' if d else 'N/A')
 def known(items):return rate(sum(is_known(x) for x in items),len(items))
 m={'来源确定率 · 全部食材节点':known(ingredients),
    '扣除复合料的来源确定率':known(ingredients-compounds),
    '直接投料食材去重后来源确定率':known(set(usage.values())),
    '按投料事件计的来源确定率':known(list(usage.values())),
    '扣除复合料的投料事件来源确定率':known([x for x in usage.values() if x not in compounds]),
    '复合料完整解析率':rate(sum(complete(x) for x in compounds),len(compounds))}
 qty={short(u):str(g.value(g.value(u,R.hasQuantity),R.quantityKind)) for u in usage}
 m['Exact 或 Range 可计算率']=rate(sum(q in ('Exact','Range') for q in qty.values()),len(qty))
 with (DATA/'target_coverage.csv').open(encoding='utf-8-sig') as fp:
  coverage={(r['id'],r['target']):r['status'] for r in csv.DictReader(fp)}
 def equip(i):
  plans=list(g.objects(R[i],R.hasEquipmentPlan))
  tools=set()
  for p in plans:
   eq=set(g.objects(p,R.requiresEquipment));tools.update(eq)
   heat={t for t in eq if (t,T,R.HeatCookware) in g}
   if (p,R.compatible,L(True)) in g and (p,R.planComplete,L(True)) in g and heat=={R[params['cq3']]} and all(t in heat or (t,T,R.PrepTool) in g for t in eq):return 'qualified'
  if R.Pot in tools:return 'Pot'
  if not any((x,T,R.HeatCookware) in g for x in tools):return 'unspecified'
  return 'other'
 screening={}
 for k in ('cq1a','cq1b','cq3'):
  col=2 if k=='cq3' else 1
  y,n,u=[{row[0] for row in diff[k]['actual'] if row[col]==v} for v in 'YNU']
  m[k.upper()+' 可判定率']=rate(len(y|n),len(ids))
  if k=='cq3':
   gaps={i for i in ids if equip(i) in ('Pot','unspecified') or (equip(i)!='qualified' and g.value(R[i],R.plansComplete)!=L(True))}
  else:
   gaps={i for i in ids if g.value(R[i],R.ingredientListComplete)!=L(True) or any(coverage.get((i,t),'unknown')=='unknown' for t in params[k]) or (i not in classes['VeganRecipe'] and i not in classes['NonVeganRecipe'])}
  screening[k]=dict(Y=sorted(y),N=sorted(n),U=sorted(u),evidence_gaps=sorted(gaps),released_with_gaps=sorted(y&gaps))
 equipment={kind:sorted(i for i in screening['cq3']['U'] if equip(i)==kind) for kind in ['Pot','unspecified','other']}
 return dict(rates=m,screening=screening,equipment=equipment,quantities=qty,unresolved=sorted(short(x) for x in ingredients if not is_known(x)),compound_incomplete=sorted(short(x) for x in compounds if not complete(x)),formal={k:dict(status='PENDING',numerator=None,denominator=None,rate='N/A') for k in ('ingredient_mapping','dependency','unknown_cq1a','unknown_cq1b','unknown_cq3')})

def section(g,diff,params,classes,summary,p,tab,join):
 diag=calculate(g,diff,params,classes)
 old=Path('reports/iterations/20261225_baseline')/('pilot' if pilot else '')
 before=load(old/'summary.json')
 d0=load(old/'cq_diff.json')
 delta={k:sorted([list(row) for row in set(map(tuple,diff[k]['actual']))^set(map(tuple,d0[k]['actual']))]) for k in diff}
 diag['baseline_delta']=delta
 save(OUT/'diagnostics.json',diag)
 p('### 两种审校口径与基线变化')
 tab('口径 状态 依据',[['PLAN §8.2',summary['result'],'沿用独立真人裁决及冻结条件'],['用户指定的 AI 审校','AI_REFERENCE_COMPARED','g 已完成两阶段 AI 审校，非真人盲审。原始标注、格式对齐表与修订前后系统分列']])
 p('以 2026-12-25 首次交付为基线。原始代码、图和报告保存在 reports/iterations/20261225_baseline/original.zip。DRAFT_MATCH 表示与草案一致，PENDING 表示仍待裁决。')
 tab('项目 原值 本轮',[['pytest 通过',before['pytest']['PASSED'],summary['pytest']['PASSED']],['CQ 比对',before['checks']['CQ 比对'],summary['checks']['CQ 比对']],['总状态',before['result'],summary['result']],['相对基线的实际行对称差','—',sum(map(len,delta.values()))]])
 p('新增测试覆盖人数上下界成对、正值、顺序、单值互斥、备选设备未核全、只知动物上位来源及草案状态。未核全的非炒锅方案不能排除替代方案。仅知动物来源足以排除纯素，不能据此推得含肉或蛋奶素。')
 p('### 四项工程诊断','下列比率描述图中证据的充分程度，均不参与验收门禁。来源按不同 IRI 计，分子为已知植物、真菌、水矿物或动物上位及细类的食材。主分母含直接成分和分谱复合料，同名不同产品分计。另列不含复合料、仅直接投料、按事件加权三种观察方式，便于核算。')
 tab('指标 分子 分母 比率',[[k,x['n'],x['d'],x['rate']] for k,x in diag['rates'].items()])
 p('复合料须清单非空且闭合、直接成分来源均明确，分母为全部复合料节点。可计算用量按通过约束的 Exact 与 Range 事件数除以所有已选投料次数，不跨单位相加。可判定率按 Y 或 N 的食谱数除以本轮全部食谱数，确定冲突即使另有缺口仍可判为 N。')
 p('CQ3 未知拆分为泛称锅 Pot '+str(len(diag['equipment']['Pot']))+' 篇（'+join(diag['equipment']['Pot'])+'），未指明主热设备 '+str(len(diag['equipment']['unspecified']))+' 篇（'+join(diag['equipment']['unspecified'])+'），其他 '+str(len(diag['equipment']['other']))+' 篇。未指明包括只写辅助器具或火源的记录。')
 p('### 证据未知却放行的内部核对','CQ1 查投料未核全、目标状态缺失或未知、纯素与含动物均无证明。CQ3 查无可证合格方案且锅型、主热设备或备选未核全。将这些记录与实际 Y 求交，仅报计数。该检查与查询共享证据，无法据此估计独立误判率。')
 tab('筛查 Y N U 有证据缺口 缺口仍放行 放行编号',[[k,*[len(a[v]) for v in ('Y','N','U','evidence_gaps','released_with_gaps')],join(a['released_with_gaps'])] for k,a in diag['screening'].items()])
 p('### 待独立冻结的正式指标','以下指标没有独立冻结分母，暂记 N/A。草案、程序校正、AI 对照和图中已有记录均不能代替独立金标。')
 tab('指标 分子 独立冻结分母 当前结果',[['食材规范化覆盖率','定位和规范名均匹配的事件','应映射的全部直接投料事件','N/A'],['依赖覆盖率','匹配的必要直接边','按谱去重的必要直接边全集','N/A'],['未知误判率（CQ1a、1b、3 分列）','金标 U 被判 Y 的篇数','每个问题各自的金标 U 篇数','N/A、N/A、N/A']])
