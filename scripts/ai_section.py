from common import *
def lead(p,tab):
 d=load(OUT/'three_way.json')
 now=d['current'];old=d['pre']
 def total(block,pair):
  return sum(r['pairs'][pair]['equal'] for r in block.values())
 den=sum(len(r['rows']) for r in now.values())
 p('**用户指定 AI 审校已完成对照，尚未完成人工冻结。** g 的协调者此前看过执行报告。按其披露，新上下文代理先标原文（A），再查系统和草案并输出格式对齐表（B）。以下按 B 表逐列核对，A 表中的角色分歧另列。')
 p(f"以三方键并集计，修订前系统与 g 的 B 表一致 {total(old,'system_vs_g')}/{den} 行，本轮一致 {total(now,'system_vs_g')}/{den} 行。不同任务行数不可解释为样本准确率。")
 if not pilot:
  tab('终审事项 原文定位 工程处理',[
   ['CQ5 草案缺两次投料','[R01](#E01) 第 28 行“加入 2ml 食用油”，[R02](#E02) 第 24、34 行均为 15 ml','R02 仅一次。系统与 g 均 7 条，旧草案 5 条，保留待裁决。'],
   ['CQ1b 基准选择','[R23](#E23) 第 52 行“将准备的葱、蒜、小米辣切碎后撒在粉上”，第 15–17、57、60 行允许省略','依既有正文规则，主做法从 U 改为 N。去葱蒜或未选仍为 U。三种场景均不放行，人工口径待裁决。'],
   ['时长与来源','[R12](#E12) 第 5、26–30 行；[R19](#E19) 第 13、14、27、29、36 行','R12 标称 15 分钟有冲突。R19 因三文鱼含肉，牛油来源建议单独待审。']])
 p('**复核提示**　g 正文表 3e 的试建未知格为 11，按逐格证据与 JSON 为 12。分母差异见第 3.2 节。')
 p('**结论边界**　g 的 AI 分母仅供工程分析。正式食材规范化覆盖率、直接依赖覆盖率和未知误判率均为 N/A。')
def show(p,tab,join):
 d=load(OUT/'three_way.json');metrics=load(OUT/'ai_metrics.json');ev=load(OUT/'ai_evidence.json');audit=ev['audit']
 p('## 3.1 · 三方逐键对照','两次系统输出分别取自 P3 前归档和本轮查询。按固定参数、列序、事件 ID 与步骤 ID 比较，重复键单独检查。表中为每组在三方键并集内的逐列相同行数。CQ1 分为 a、b 两组参数。')
 counts=[]
 for k,x in d['current'].items():
  def hits(block,pair):return str(block[k]['pairs'][pair]['equal'])+'/'+str(len(block[k]['rows']))
  counts.append([k,','.join(x['key']),hits(d['pre'],'system_vs_g'),hits(d['current'],'system_vs_g'),hits(d['current'],'system_vs_draft'),hits(d['current'],'draft_vs_g')])
 tab('查询 主键 旧系统/g 本轮/g 本轮/草案 草案/g',counts)
 changed=[]
 for k,x in d['current'].items():
  for row in x['rows']:
   pre=next((r['system'] for r in d['pre'][k]['rows'] if r['key']==row['key']),None)
   def value(v):return '缺行' if v is None else ' · '.join(t for t in v[len(x['key']):] if t)
   vs=list(map(value,[pre,row['system'],row['draft'],row['g']]))
   if len(set(vs))>1:changed.append([k,'/'.join(row['key']),*vs])
 if changed:tab('问题 键 旧系统 本轮 草案 g对齐表',changed)
 else:p('试建三方无逐列差异。')
 p('### 审校身份、完整性和粒度','g 披露身份为 AI，strict_human_blind 为 false，版本 1.1。复核元数据中 9 个文件的字节数和摘要、A 阶段双摘要、两套参数、24 篇标题、路径、类别、试建标志和 SHA-256。逐条按行号取非空行并以斜线连接，'+str(audit['quotes_verified'])+' 条 evidence.csv 引文一致。该检查能验证当前文件，无法证明阅读顺序。独立记录 raw_text 中有 '+str(len(audit['phase_A_nonliteral']))+' 条含拼接、注释或规范化，未视为逐字引文。','空表包与 g 的 blank_audit.json 摘要一致。元数据 SHA-256 为 '+audit['meta_sha256']+'。三方逐键明细见 three_way.json，证据、版本及行号见 ai_evidence.json。')
 p('**角色差异**　g 的 A 阶段将本范围 '+str(len(d['phase_A_B_oil']))+' 条食用油记为 seasoning，B 阶段统一为辅料并改用完整原文行。事件、数量和单位一致。不能将 B 表相同解释为独立标注的每一列完全一致。')
 if not pilot:
  p('**R23 双场景**　材料注明可选，操作段直接指示切碎撒上，按 docs/01 的“正文明确实际加入的可选项纳入”规则处理，保留可选标记和三项 Unknown 用量。未决项与明确不加的变体分别测试，酱料配方不明使两者仍为 U，正文加蒜则为 N。三种情况下 CQ1a 都是 U。旧系统和旧草案均为 U，尚未改动草案。','**R12 时间**　两段串行 13+2 分已占满标称时间，另需烧水与切装。保留冲突，CQ2 和快手类均不命中。','**R19 食材与整菜**　g 建议牛油仅归动物上位类。当前为未核完整的有盐复合制品，原文无产品配方。直接并列声明 AnimalIngredient 会因其属于 AtomicIngredient 而与 CompoundIngredient 互斥。未推断乳脂或牛脂，待核产品后可为直接脂肪成分单独建证据。第 27、36 行的三文鱼已独立支持整菜含肉及两项筛查 N。')
 p('## 3.2 · 采用 AI 分母的复算','以 A 阶段 raw_ingredients、explicit_necessary_dependencies、各篇三态和目标格为独立输入。旧系统来自 reports/iterations/pre_p3/baseline.zip。g 自报针对旧系统。表中每格为分子/分母与百分比，十进制四舍五入到百分数小数点后两位。零分母写 N/A。')
 def fmt(x):return f"{x['n']}/{x['d']} · {x['pct']}" if x else '未单报'
 for scope,item in metrics.items():
  p('### '+dict(full_24='全量 24 篇',pilot_4='试建 4 篇',remaining_20='其余 20 篇')[scope])
  rr=[]
  for key,title in [('strict','食材 · 严格按标记'),('expanded','食材 · 计入味素与米的口径'),('all_mapped','所有原词→投料'),('accounted','原词→投料或候选'),('direct','直接边覆盖'),('reachable','传递可达覆盖'),('precision','直接边精确率'),('cq1a','CQ1a U→Y'),('cq1b','CQ1b U→Y'),('cq3','CQ3 U→Y'),('combined','筛查合计 U→Y'),('targets','目标未知→核实排除')]:
   def v(stage):return item[stage].get(key) or item[stage]['screening'][key]
   rr.append([title,fmt(item['self_report'].get(key)),fmt(v('pre')),fmt(v('current'))])
  tab('指标 g自报 旧系统复算 本轮复算',rr)
 bad=[scope+'/'+k for scope,s in metrics.items() for k,m in s['self_report'].items() if not m['rounding_match'] or not m['pre_counts_equal']]
 bad.extend(scope+'/'+k for scope,s in metrics.items() for k,m in s['raw_rates'].items() if not m['rounding_match'] or not m['denominator_match'])
 p('以上 g 自报列按 adjudication.json 明确分数及 README 全集覆盖项记录。分数或百分比复算不符项为 '+join(bad)+'。未单报表示没有明确分数。原词全集的两项比率还按 JSON 中提供的比率字段另行核验，详见 raw_rates。候选只证明系统有所记录，不能视为实际投料。')
 p('**审校材料内部差异**　g 的 adjudication.md 表 3e 与 adjudication.json 对试建及其余 20 篇的未知格分配不同。按 A 阶段的逐目标状态重新计数，总数不变，分组采用可逐格复算的 JSON 数值。两种分组的分子都为零，百分比不能揭示此差异。')
 tab('范围 g正文 g结构化 A逐格复算 未知格分布',[[group,str(t['n'])+'/'+str(t['d']),fmt(v['self_report']['targets']),fmt(v['pre']['screening']['targets']),join([i+'×'+str(n) for i,n in t['phase_A_by_recipe'].items()])] for group,v in metrics.items() for t in [v['markdown_targets']]])
 scope=metrics['pilot_4' if pilot else 'full_24']
 pre=scope['pre'];cur=scope['current']
 p('### 分母与未匹配原因','优先匹配同一食谱、证据行和规范词。粒度差异使用显式别名表、同谱唯一同料或总量对多次事件，每个 g 条目至多计一次。匹配证明食材映射，不保证角色和数量一致。')
 if not pilot:
  p('g 的 139 条原词有 10 条 optional_or_pending 为真，严格按标记为 129 条。把 R16 第 35 行实际使用的味素和 R21 确定投米、仅品种未定的大米另外计入，得到 131 条。这是可复现自报数的一种解释，未得到 g 逐条分母确认。旧版缺 R23 第 15–17 行三项实际投入，仅在候选中；本轮已按第 52 行纳入。R10 鸡蛋总量对两次投入，R19 水用材料行对操作行。','按原词全集匹配后，其余系统候选附注列于 ai_metrics.json，包括另拍生粉、增香油、额外牛油、米种及姜。该项不纳入独立分母。')
  tab('食谱 g行 原词 本轮映射 方法',[[e['id'],e['line'],e['hint'],join(e['mapped']) or '—',e['method']] for e in cur['events'] if e['method']!='原文行与规范词' or e['flag'] or e['id']=='R23'])
 p('依赖以有向步骤对精确匹配；传递可达另由查询图 precedes 验证。阶段 A 参照不因本轮修订而删边。')
 def edge(xs):return join([x+'→'+y for x,y in xs])
 tab('阶段 仅g直接边 仅系统直接边 g边不可达',[[n,edge(m['missing_edges']),edge(m['extra_edges']),edge(m['unreachable'])] for n,m in [('旧系统',pre),('本轮',cur)]])
 p('R08 第 40 行准备的洋葱和调味料由第 43 行使用，第 42 行盛起的肉在第 44 行回锅。两条产物依赖原先仅间接可达，本轮补为直接边。')
 if not pilot:
  p('R23 尝味决定是否加盐糖，不能证明不尝味就无法搅拌，因此保留调汁→搅拌及尝味→条件调味的边，未加尝味→搅拌。R01 烧水→可选蚝油与 R23 两条条件边仅在对应分支有意义。R04 成品感言、R05 出锅标准、R20 Enjoy、R22 吃、R23 完成语不作为制作动作，移除相应末步及连接。g 将 R04 完成句计为一步，故本轮对此多一条未覆盖边。','三项筛查按 g 判 U 的食谱与问题组合为分母，目标检查按 g 判 unknown 的目标格计。实际目标差异由 '+str(len(pre['cell_differences']))+' 格变为 '+str(len(cur['cell_differences']))+' 格。R15 可选油、R19 未核配方和可选料、R21 未定米种导致系统保留更多未知，未从空白推定排除。')
  tab('食谱 目标 g 旧系统 本轮',[[i,t,v,old,w] for (i,t,v,old),(_,_,_,w) in zip(pre['target_cells'],cur['target_cells']) if v!=old or v!=w])
 p('三项诊断的事件、候选、依赖、可达性、未知编号和目标格详见 ai_metrics.json。review/g/ 下的 review_meta.json、independent_review.json、evidence.csv、expected_g.json、expected_pilot_g.json、adjudication.json、blank_audit.json 为只读输入，gold_patch_suggestion.json 只供复核，未执行补丁。')
