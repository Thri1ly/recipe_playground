from queries import *
import markdown,html
import diagnostics,ai_section

def metrics(diff):
 def rate(a,b):return round(a/b,4) if b else 'N/A'
 groups={'试建':set(),'其余':set()}
 for r,_ in rows():groups['试建' if r['pilot'] else '其余'].add(r['id'])
 if not pilot:groups['全量']=set.union(*groups.values())
 result=[]
 for label,ids in groups.items():
  if not ids:continue
  for k in ['cq1a','cq1b','cq2','cq3']+params['cq6']:
   def pick(key):
    d=diff[k if k in diff else 'cq6'][key]
    if k in ['cq1a','cq1b','cq3']:
     pos=2 if k=='cq3' else 1
     return [{a[0] for a in d if a[pos]==v}&ids for v in ['Y','U']]
    return {a[0] for a in d if k=='cq2' or a[1]==k}&ids,set()
   a,u=pick('actual');e,w=pick('expected');tp=len(a&e);fp=len(a-e);fn=len(e-a)
   result.append([label,k,len(ids),tp,fp,fn,rate(tp,tp+fp),rate(tp,tp+fn),rate(2*tp,2*tp+fp+fn),len(u) if k in ('cq1a','cq1b','cq3') else '—',rate(len(ids-u),len(ids)) if k in ('cq1a','cq1b','cq3') else '—',len(w&a) if k in ('cq1a','cq1b','cq3') else '—'])
 return result

def render(summary,diff):
 def get(name):return load(OUT/name)
 def cell(x):return str(x).replace('|','&#124;').replace('\n',' ').strip() or '—'
 def tab(head,rr):
  if isinstance(head,str):head=head.split()
  def row(vs):return '| '+' | '.join(map(cell,vs))+' |'
  lines.extend(['',row(head),row(['---']*len(head)),*map(row,rr),''])
 def p(*texts):
  for s in texts:lines.extend([s,''])
 def join(vals):return '、'.join(sorted(vals)) or '∅'
 def tag(x):return '['+x+'](#E'+x[-2:]+')'
 def num(x):return len(list(g.subject_objects(R[x])))
 def one(x,k):return str(g.value(R[x],R[k]) or '')
 name='四篇试建' if pilot else '24 篇执行报告'
 state=summary['result'];env=get('environment.json')
 lines=[];p('# 食谱本体 v1.1 · '+name+' · '+state)
 if not diff or not summary['pytest']:
  p('检查未全部执行，结论见下。','~~~',json.dumps(summary,ensure_ascii=False,indent=2),'~~~')
  return finish(lines)
 g=graph().parse(ONT/'recipe_full.ttl');records=load(DATA/'extracted_recipes.json')
 src={r['id']:(r,ls) for r,ls in rows()};ids=list(src)
 build=get('G5_build.json');reasons=get('full.reasoning.json');test=summary['pytest'];classes=reasons['classes']
 def yes(k):return [a[0] for a in diff[k]['actual'] if a[2 if k=='cq3' else 1]=='Y']
 def unknown(k):return [a[0] for a in diff[k]['actual'] if a[2 if k=='cq3' else 1]=='U']
 def changes(k):return sum(len(diff[k][q]) for q in ['duplicates','gold_duplicates','missing','extra','changed'])
 reviewed=summary['checks']['独立人工审校']=='PASS'
 p('**'+('独立审校已记录。' if reviewed else '待独立人工逐项复核、裁决并冻结。')+'** 本报告的查询比较依据为'+('已冻结答案。' if reviewed else '构图前依据原文编写的草案。相符只说明实现与这份草案一致。')+'评估退出码 '+str(summary['exit'])+'。',f"语料为 HowToCook 的 {len(ids)} 篇食谱，共 {build['usages']} 条投料、{build['steps']} 个步骤、{num('directlyPrecedes')} 条直接依赖。快手 {len(classes['QuickRecipe'])} 篇，纯素 {len(classes['VeganRecipe'])} 篇，广义蛋奶素 {len(classes['VegetarianRecipe'])} 篇，含肉 {len(classes['MeatRecipe'])} 篇，快手纯素 {len(classes['QuickVeganRecipe'])} 篇。",f"pytest 通过 {test['PASSED']}，失败 {test['FAILED']}，跳过 {test['SKIPPED']}，错误 {test['ERROR']}。共 {sum(changes(k) for k in diff)} 项与旧草案的查询差异（按漏报、多报、值变更和重复键计）。运行时间 {summary['seconds']} 秒。")
 ai_section.lead(p,tab)
 tab('检查 结果',summary['checks'].items())
 diagnostics.section(g,diff,params,classes,summary,p,tab,join)
 p('纯素允许植物、真菌、矿物与水。广义蛋奶素另允许蛋奶，包含纯素。含肉涵盖畜禽、水产组织与明确提取物。其他动物来源不自动归入含肉，也不允许作素食。未能证明纯素不等于证实含动物。**筛查只反映本语料中的配料证据，无法保证实际成品安全。**',
 '本地项目根目录为 '+str(ROOT)+'。章节可按编号检索，证据号可跳到文末原文。')
 if diff['cq5']['extra']:p('**需优先复核 CQ5。** 两条食用油投料在原文有依据，预标草案未列入。两条均未写回草案，见第 6 节。')
 p('## 1 · 输入与复核范围','提交 `'+env['commit']+'`。Git 原始字节按 SHA-256 校验，候选表见 data/candidates.csv。四层按相对路径排序后定向选择，各六篇，无替换。'+('试建仅取每层一篇。' if pilot else '试建 4 篇包含在 24 篇内，其余 20 篇也参与过预标，均非独立盲测。'))
 tab('编号 菜谱 分层 试建 选择理由 投料 步骤',[[tag(z['id']),z['title'],r['category'],'是' if r['pilot'] else '否',r['selection_reason'],len(z['usage']),len(z['steps'])] for z in records for r in [src[z['id']][0]]])
 p('## 2 · 推理与数据检查','核心、扩展导入闭包和合并图均保留 Turtle，先转 N-Triples 验证同构，再交给隔离的 Owlready2 World。扩展通过 XML Catalog 本地映射，另将核心展开并去除导入头后离线推理。真实查询仅使用合并图。')
 info=[]
 for k in ['core','extension','full']:
  dl=get(k+'-dl.txt.json');h=get(k+'.reasoning.json')
  info.append([k,summary['checks']['DL '+k],dl['exit'],dl['seconds'],h['isomorphic'],h['consistent'],len(h['unsatisfiable']),h['added'],h['seconds']])
 tab('图 ROBOT-DL 退出 DL秒 同构 一致 不可满足类 新增三元组 推理秒',info)
 sh=get('shacl.json');spec=get('G3.json')
 p(f"核心 {spec['classes']} 个类、{spec['properties']} 个属性。合并图 {build['triples']} 条三元组。推理前 SHACL 违规 {sh['violations']} 项，耗时 {sh['seconds']:.2f} 秒。核心生成 {spec['elapsed']} 秒，实例构建 {build['elapsed']} 秒，pytest {get('pytest.json')['seconds']} 秒。类可满足性排除 owl:Nothing。")
 p('基线无目标类别断言。HermiT 调用 sync_reasoner(infer_property_values=True)，类型读取直接结果及其推得的上位类型。辅助 NonVeganRecipe 为 '+join(classes['NonVeganRecipe'])+'。仅关系可通过路径补齐。对应 full.hermit.log、full.added.ttl、relations.json 和 path.added.ttl。')
 tab('关系 应有 显式 接口新增 查询层补齐 残缺 多余',[[k,v['expected'],v['original'],v['owlready_added'],len(v['path_added']),len(v['missing_after']),len(v['extra'])] for k,v in get('relations.json').items()])
 counts=Counter(str(x) for x in g.objects(None,R.quantityKind))
 p('### 2.1 · 不确定性与抽取差异', '用量表达为 '+ '，'.join(k+' '+str(v) for k,v in sorted(counts.items()))+'。未硬换算容器或合并不同计量。')
 tab('字段 数量',[(k,num(k)) for k in ['totalTimeMinutes','estimatedTimeMinutes','timeRange','timeUnknown','difficultyUnknown','servingUnknown','candidate']]+[('来源未知的食材节点',len(list(g.subjects(R.originStatus,L('unknown'))))),('组成未核全',len(list(g.subjects(R.componentListComplete,L(False))))),('未闭合食谱',len(list(g.subjects(R.ingredientListComplete,L(False))))),('对象×目标未知',len(list(g.subjects(R.status,L('unknown')))))])
 p('时间缺口包含区间和估计，不能与其相加。自动快照只按计算段常见格式捕获单一数量，步骤按操作段解析。校正由执行代理对照原文标注，尚无人工校正快照。下表前后值均可从 automatic.json、corrections.json 和 evidence.json 重建。自动阶段未推成分和依赖，后两列列出校正新增。')
 tab('食谱 自动量 校正量 自动单位 校正单位 成分 依赖',[[tag(v['id']),len(v['auto']['quantities']),len(v['curated']['usage']),join(set(x[-1] for x in v['auto']['quantities'])),join({x['quantity'].get('hasUnit','未列') for x in v['curated']['usage']}),join(v['components']),len(v['curated']['edges'].split())] for v in load(DATA/'corrections.json')])
 p('## 3 · 六组查询实测','Y 为符合，N 为确认不符合，U 为无法确定。集合以去重 ID 表示，数值按十进制规范化。原始行保存在 cq*.rows.json，CQ1 和 CQ3 通过 queries.py 对明细按对象或方案归组，比较结果见 cq_diff.json。')
 tab('查询 比对状态 实际 预期 漏报 多报 变更 重键 草案重键',[[k,v['status'],*v['count'],*[len(v[x]) for x in ['missing','extra','changed','duplicates','gold_duplicates']]] for k,v in diff.items()])
 for k in diff:
  if changes(k):p('差异 '+k+' '+json.dumps({x:v for x,v in diff[k].items() if x not in ('actual','expected')},ensure_ascii=False))
 for k in ['cq1a','cq1b']:
  p('### '+k.upper()+' · 纯素与排除项','目标 '+('花生、虾' if k.endswith('a') else '花生、虾、葱（含洋葱）、姜、蒜')+'。虾包括淡海水虾、虾仁、虾皮及直接提取物，贝类与海鲜泛称不推为虾。冲突优先，符合须有 OWL 纯素证据并逐项目标已核实排除。','符合 '+join(yes(k))+'。未知 '+join(unknown(k))+'。')
  tab('食谱 判定 理由 命中项 证据',[[a,b,c,d,tag(e)] for a,b,c,d,e in diff[k]['actual']])
 p('### 逐目标证据','下表只核配料目标，未加入纯素条件。＋为存在，−为已核实排除，？为未知。证据节点、未决候选及缺口见 target_coverage.csv，配方未披露时不从空白反推排除。')
 with (DATA/'target_coverage.csv').open(encoding='utf-8-sig') as fp:
  statuses={(r['id'],r['target']):dict(present='＋',verifiedAbsent='−',unknown='？')[r['status']] for r in csv.DictReader(fp)}
 tab('编号 花生 虾 葱 姜 蒜',[[tag(i),*[statuses[i,k] for k in params['cq1b']]] for i in ids])
 p('### CQ2 · 总时间 ≤20 分钟且星级 ≤2','只接受原文无矛盾的单一完成时间。含约、预计的值、区间或仅局部计时均排除。小时转分钟乘 60，未按步骤时长猜总量。')
 tab('食谱 分钟 星级 来源',diff['cq2']['actual'])
 tab('食谱 估计分钟 范围或缺口 行号',[[tag(i),one(i,'estimatedTimeMinutes'),one(i,'timeUnknown'),one(i,'timeSource')] for i in ids if one(i,'timeUnknown')])
 p('### CQ3 · 仅炒锅','合格方案的热设备集合须严格等于 {Wok}，刀、碗等辅助工具不计。含糊的锅不推为炒锅，方案不完整且没有合格项时未知。符合 '+join(yes('cq3'))+'。未知 '+join(unknown('cq3'))+'。')
 tab('食谱 方案 判定 主热设备 原文工具及行号',[[*v,z['equipment']] for v,z in zip(diff['cq3']['actual'],records)])
 p('### CQ4 · 必要前置','查询 '+params['cq4'][1]+'，仅依据有证据的依赖。')
 rel=diff['cq4']['actual']
 for k,label in [('direct','直接'),('indirect','仅间接'),('','全部')]:p(label+'前置 '+join([r[1] for r in rel if not k or r[2]==k])+'。')
 tab('食谱 步骤 关系 前置动作',[[*v,one(v[1],'stepText')] for v in rel])
 p('### CQ5 · 食用油 I01','先沿 usedInRecipe 反查，再限制投料自身引用 I01。泛称油、猪油和酱料成分不计。')
 tab('食谱 事件 角色 类型 数值 下界 上界 单位 原文',diff['cq5']['actual'])
 p('### CQ6 · OWL 自动分类','交集已断言核对。明确快手的配方含蛋、存在未决配料或来源缺口，故快手纯素为空。未达到两篇覆盖目标，另用合成阳性样例验证。')
 tab('类别 篇数 全部编号',[[k,len(classes[k]),join(classes[k])] for k in params['cq6']])
 ai_section.show(p,tab,join)
 p('## 4 · 与旧草案的分层指标','按食谱比较正集。P 为精确率，R 为召回率，F1 取 2TP/(2TP+FP+FN)，分母为零记 N/A。三态可判定率为 (总数−未知)/总数，末列为草案未知且实际符合。其余查询只比返回集，不将 OWL 未推得当成负例。')
 stats=metrics(diff);save(OUT/'metrics.json',stats)
 tab('分组 任务 总数 TP FP FN P R F1 未知 可判定率 草案U实测Y数',stats)
 p('## 5 · 隔离回归与迭代','合成图命名空间 urn:fixture:recipe#，由 tests/fixtures/build.py 每次新建，未加入语料。测试名中 Q、V、T、M、X 对应快手、纯素、蛋奶素、含肉、快手纯素，末位是排除花生判定。下表为真实 pytest 记录，构建类读取当前数据，其余为隔离样例和状态逻辑测试。')
 tests=[]
 for l in read(OUT/'pytest.stdout').splitlines():
  if l.startswith('tests/') and '::' in l:
   a=l.split('::')[-1].split();tests.append(['构建' if a[0] in ['test_annotations','test_baseline','test_queries','test_source_coverage','test_diagnostics','test_ai_reference_integrity','test_source_specific_boundaries'] else '隔离',a[0],a[1]])
 tab('范围 用例 状态',tests)
 p('隔离用例将同一次 15 ml 投油分别记在材料和步骤中，按事件标识只返回一次。增加第二次同量投入后返回两次。该检查验证图上的事件计数，原文事件边界由逐行复核确定。贯穿样例用 18 分钟、2 星和菌菇加盐。酱料未披露时判断未知，仅有快手；有鸡肉提取物时确认不符且含肉；完整植物配方即使含花生也属于纯素，但排花生筛查不符；完整并排除花生时符合。三种已知时间边界、估算与缺失、炒锅共用与替代、并行汇合、长环、强制含蛋为纯素导致不一致及去掉断言后恢复均在上表分组检查。','非法传递属性非自反声明触发 ROBOT 退出 '+str(get('invalid-dl.txt.json')['exit'])+'，目标违规为 '+'`'+read(OUT/'invalid-dl.txt').splitlines()[-1]+'`'+ '。模拟缺少 ROBOT 的 SKIP 是用例内部预期，实际环境已安装。')
 if not pilot:
  ps=load('reports/pilot/summary.json')
  p('试建状态 '+ps['result']+'，用时 '+str(ps['seconds'])+' 秒，pytest '+str(ps['pytest'])+'。试建以 R18_S06 追溯，食用油在四篇中独立取值。详见 reports/pilot/。')
  tab('范围 构建篇数 用量 步骤 快手 纯素 蛋奶素 含肉 快手纯素',[[label,b['records'],b['usages'],b['steps'],*[len(h['classes'][k]) for k in params['cq6']]] for label,b,h in [('试建',load('reports/pilot/G5_build.json'),load('reports/pilot/full.reasoning.json')),('全量',build,reasons)]])
 p('Windows 下先解析 robot.cmd 绝对路径；区间上限使用 RDFLib 方括号访问以避开同名字符串方法；Owlready2 用二进制流离线加载，避免 Windows 驱动器路径解析错误。各项已复测。最初将不同谱的未知来源食用油拆成不同标识，核查后将共用词项 I01 固定，仍保持来源未知。详见 docs/06_iteration_log.md。')
 p('## 6 · 待审校事项')
 if not pilot and diff['cq5']['extra']:
  table(OUT/'adjudication_queue.csv','question event path line quote finding reviewer decision date',[[ 'CQ5',a[1],src[a[0]][0]['source_path'],a[1].split('_U')[1],a[-1],'草案未列入，待独立核实','','',''] for a in sorted(diff['cq5']['extra'])]+[['CQ1b','R23',src['R23'][0]['source_path'],52,src['R23'][1][51],'正文采用为 N，可选未决为 U，待独立裁决','','',''],['来源','R19',src['R19'][0]['source_path'],13,src['R19'][1][12],'上位动物来源建议与复合配方粒度待审','','','']])
  p('**CQ5 有两条实际事件未列入草案。** R01 第 28 行明示加入 2 ml 食用油。R02 第 24 行列 15 ml 食用油，第 34 行复述同一事件。建议独立审校时核对草案漏标，勿将 R02 重计。保留原草案、实际输出及 reports/adjudication_queue.csv，尚未裁决。')
 p('独立审校者只接收 review/blank.zip，依据 RULES.md、index.csv、source/ 和 parameters*.json 独立填写空表，完成后才可查看草案、输出或本报告。后续核对材料包括 tests/gold/review.json、tests/gold/evidence.csv、tests/gold/checklist.csv、reports/cq_diff.json 和 reports/adjudication_queue.csv。用户指定 AI 复核单独存放在 review/g/，不会改写原草案。保留历史，裁决后以新版本登记摘要，再按同一提交重建。重点核对食用油来源、白糖植物口径、腊肠成分、可选项、时间冲突、设备泛称及分步总量。下列核对依据按食谱列出，证据明细见附录。')
 tab('食谱 未决 原文与处理',[[tag(z['id']),z['candidates'],z['review']] for z in records])
 p('## 7 · 环境与重建','运行开始 '+env['created']+'。',env['os']+'，Python '+env['python'].split()[0]+'，'+env['robot']+'，HermiT '+env['hermit']+'，'+env['java'].splitlines()[0]+'。','依赖 '+ '，'.join(k+' '+v for k,v in sorted(env['dependencies'].items()))+'。','使用项目隔离环境及下载并校验的本地 ROBOT。下列 PowerShell 在项目根目录运行。每次评估按 0、1、2 表示 PASS、FAIL、PARTIAL，查看 summary.json 和 pytest.stdout。')
 p('~~~powershell\n'+read('rebuild.ps1').strip()+'\n~~~')
 p('版本和摘要见当前报告目录的 environment.json、G3.json、G5_build.json 及共用的 reports/G0.json。诊断和基线差异见 diagnostics.json。原文与字段由 data/corpus_manifest.json、data/evidence.json、data/review_queue.csv 定位。六份查询与逐列比较分别位于 tests/queries/ 和 cq_diff.json。试建的数据和本体位于 reports/pilot/data 及 reports/pilot/ontology。')
 p('## 8 · 原文索引与投料核查','附录仅摘录建模相关原文，保留锁定行号。每个编号链接均指向本报告内部。计量按原文保留，约数只作定性记录。')
 for z in records:
  id=z['id'];r,ls=src[id]
  p('<a id="E'+id[1:]+'"></a>','### E'+id[1:]+' · '+id+' '+r['title'],'`'+r['source_path']+'`','SHA-256 `'+r['sha256']+'`')
  tab('事件 食材 角色 类型 规范量 单位 步骤',[[u['id'],u['ingredient'],u['role'],v['quantityKind'],v.get('amount') or (v['lower']+'–'+v['upper'] if 'lower' in v else v.get('description') or v.get('condition') or '未给'),v.get('hasUnit',''),u['steps']] for u in z['usage'] for v in [u['quantity']]])
  p('直接边（前步>后步） `'+z['edges']+'`')
  p('~~~text\n'+'\n'.join(f'{n:02}  {l}' for n,l in enumerate(ls,1) if l.strip() and not l.startswith(('!','如果您','预估卡路里','>','[爱料理','[腐国人')))+'\n~~~')
 finish(lines)
def finish(lines):
 text='\n'.join(lines);save(OUT/'evaluation_report.md',text)
 content=markdown.markdown(text,extensions=['tables','fenced_code'])
 def fold(m):
  n=m[0].count('<tr>')-1
  return '<details open><summary>表格 · '+str(n)+' 行</summary><div>'+m[0]+'</div></details>'
 content=re.sub(r'<table>.*?</table>',fold,content,flags=re.S)
 css="""body{margin:0 auto;padding:32px 5vw 7em;max-width:1120px;font:16px/1.7 system-ui,'Microsoft YaHei',sans-serif;color:#203446;background:#fafbf9}h1{font-size:1.9rem;border-top:7px solid #14665b;padding-top:1em}h2{margin-top:2em;border-bottom:1px solid #afc9c1;padding-bottom:.4em}h3{margin-top:1.7em}strong,h2,a{color:#096558}details{margin:1em 0}summary{cursor:pointer;color:#526571;font-size:.86em}div{overflow:auto}table{font-size:.9rem;background:white;border-collapse:collapse;width:100%}th,td{padding:7px 10px;border-bottom:1px solid #dfe8e5;text-align:left;vertical-align:top}th{background:#1b514c;color:white;white-space:nowrap}tr:nth-child(even){background:#f0f6f2}pre,code{white-space:pre-wrap;overflow-wrap:anywhere}pre{padding:1.2em;background:#eaf1ed;font-size:.86em}p,td{overflow-wrap:anywhere}a[id]{scroll-margin-top:2em}@media print{div{overflow:visible}body{font-size:10pt;padding:0}tr{break-inside:avoid}}"""
 save(OUT/'evaluation_report.html','<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+html.escape(lines[0])+'</title><style>'+css+'</style><body>'+content+'</body></html>')
if __name__=='__main__':render(load(OUT/'summary.json'),load(OUT/'cq_diff.json'))
