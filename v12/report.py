"""One Markdown source for the repository and dependency-free group handout."""
import markdown
import phase_b_report
from phase_a_report import section
from score import ROOT,LOCK,read
from pathlib import Path
import csv
V=ROOT/'v12'
O=V/'out'
def load(name):return read(O/(name+'.json'))
def pct(a,b):return f'{100*a/b:.1f}%' if b else 'N/A'
def tri(c):return '/'.join(str(c[k]) for k in 'YNU')+('/'+str(c['N/A_NO_HEAT']) if 'N/A_NO_HEAT' in c else '')
def span(ns):
    a,b=[f'{float(x):.2f}'.rstrip('0').rstrip('.') for x in ns]
    return a if a==b else a+'–'+b

def main():
    summary=load('summary');s=summary['all'];old=summary['old'];d=load('extended');checks=load('checks')
    versions=load('execution')
    ai=load('ai')
    a_state='指定 AI 审校 g 的阶段 A 已封存并计分，B 已审旧版，15 项意见已处理，修订版待 g 终审。' if ai['scores'] else '本副本无封存 A，独立分数待审。'
    tests={k:len((O/(k+'.txt')).read_text('utf8').splitlines()) for k in ('legacy','new')}
    assert tests['legacy']==65 and tests['new'] and all(not x['exit'] for x in versions['steps'])
    groups={'old':'原 24','dev':'开发 20','hold':'留出 10','new':'新增 30','all':'合计 54'}
    sample=read(LOCK/'sample.json')
    titles={r['id']:r['title'] for r in sample['records']}
    md=[]
    def paragraph(text):md.append(text+'\n')
    def table(header,rows):
        def line(vs):return '| '+' | '.join(str(v).replace('|','／').replace('\n',' ') for v in vs)+' |'
        md.append(line(header));md.append(line(['---']*len(header)))
        md.extend(line(r) for r in rows);md.append('')
    paragraph('# 食谱本体 v1.2 · 54 篇实测')
    paragraph('2026-12-26　·　HowToCook　·　24 篇永久回归 + 30 篇新增')
    paragraph(f"**工程检查通过**　旧测试 {tests['legacy']} 项、新测试 {tests['new']} 项通过。{a_state}原 v1.1 §8.2 仍为 **PARTIAL**，无真人冻结金标。")
    paragraph(f"新增正向成分证据后，54 篇中 CQ1a 可判定 **{s['cq1a']['decidedExt']:.1%}**，CQ1b **{s['cq1b']['decidedExt']:.1%}**。"
              f"总时明确 ≤20 分钟且可证纯素 {s['cq6'].get('QuickVeganRecipe',0)} 篇。{s['nutrition']['complete']} 篇能折算所有建模投料。筛查只描述配方文本，不能据此保证产品、成品或个人食用安全。")
    if ai['scores']:
        paragraph('**阶段 A 对照**　新增 30 篇的原始预测与 g 参照相比，投料事件 F1 为 {:.2%}，联合字段为 {:.2%}。留出 10 篇联合字段为 {:.2%}。最弱项为器具，整体 F1 52.48%，留出 45.45%。四个候选见第三节。85% 可判定与两篇严格快手纯素目标均未达，同菜异法及五篇投料复算目标已达。'.format(ai['scores']['all30']['event']['F1'],ai['scores']['all30']['joint']['F1'],ai['scores']['hold']['joint']['F1']))
    paragraph('## 一　品类证据改变了哪些结论')
    paragraph('a 检查纯素并排除花生和虾，b 加排葱、姜、蒜。冲突优先，符合必须有 OWL 纯素分类及逐项排除证据。表内依次为符合／冲突／未知。可判定率为前两项占比，目标 85%，净值为百分点。')
    table(['样本','问','Base','Extended','可判定率','净值','目标'],[
        [title,k[-1],tri(m['base']),tri(m['extended']),f"{m['decidedBase']:.1%} → {m['decidedExt']:.1%}",f"{m['netPP']:+.1f}",'达标' if m['decidedExt']>=.85 else '未达']
        for group,title in groups.items() for k in ['cq1a','cq1b'] for m in [summary[group][k]]])
    trans=load('transitions')
    causes={r['node']:r for r in load('compounds')}
    def proof(r):
        hits=set(r['extended'][3].split(','))-set(r['base'][3].split(','))
        return ' '.join(sorted({e for node,refs in r['source'] if causes[node]['term'] in hits for e in refs}))
    table(['原文','问','变化','新增或变更后的冲突项','外证'],[
        [r['id']+' '+titles[r['id']],r['cq'][-1],r['base'][1]+' → '+r['extended'][1],r['extended'][3],
         proof(r)] for r in trans if r['base']!=r['extended']])
    paragraph('K03 只对通常的蚝油认定有牡蛎汁，牡蛎不等于虾。K04、K05 以通常腊肠所属肉灌制品为据，未细分畜种。这是品类层正向判读，仿制品或非该品类应退回 Base。本轮从 Base 到 Extended 无未知转符合。该项是内部防误放检查，缺少逐谱独立风险金标，无法估计误放率。')
    table(['样本','复合节点','已知至少一项 Base → Extended','完整解析','可模拟节点'],[
        [title,m['compounds'],f"{m['knownBase']} → {m['knownExt']}（{pct(m['knownBase'],m['compounds'])} → {pct(m['knownExt'],m['compounds'])}）",f"{m['complete']}（{pct(m['complete'],m['compounds'])}）",m['scenarios']] for group,title in groups.items() for m in [summary[group]]])
    scenarios=load('scenarios')
    paragraph(f"分母按食谱内复合节点去重，已知包括明确原料来源类。外证不添加否定判断，不闭合整张配方。单独模拟 {len(scenarios)} 个节点×问次，其中改变状态 {sum(a['status']!=a['base'] for a in scenarios)} 次。譬如 R22 若选择 B01 牛肉末款则冲突，原文只写老干妈，品牌不能锁定单品。")
    paragraph('### 原 28 个节点的适用性')
    table(['节点','名称','已知及增量','来源','仅情景','仍缺'],[
        [r['node'],r['term'],'、'.join(r['base']+r['added']) or '未知',' '.join(r['source']) or ('原文' if r['base'] else '—'),r['scenario'] or '—',r['gap']]
        for r in sorted(load('compounds'),key=lambda x:x['id']) if r['id']<='R24'])
    paragraph('## 二　明示设备与热加工能力')
    paragraph('CQ3a 沿用完整兼容方案中热设备仅有炒锅的口径。CQ3b 单独考察热工序。每项工作先选最有利的替代通路，再取整谱最严格结果。N 表示列明的配置未提供所需路径，U 包含可行但装载、配件或档位待查。表中 Y/N/U 后如有第四项，为无热工序 N/A_NO_HEAT 数。新增 5 篇、共 20 个配置组合从 Y 移出，热适配的有效分母为每配置 49 篇。')
    heat=load('thermal')
    table(['配置','设备条件','原 24 Y/N/U','新增 30','合计'],[
        ['CQ3a','原文明示']+[tri(summary[g]['cq3a']) for g in ['old','new','all']]]+[
        [cfg,' '.join(c['refs'])+' · '+c['source']+' · '+','.join(c['modes'])]+[tri(summary[g]['cq3b'][cfg]) for g in ['old','new','all']] for cfg,c in heat['configs'].items()])
    paragraph('四种配置分别只给一个并行工位。32 cm 炒锅场景未配盖，容量未知，5 L 带盖锅直径 22 cm，可增配半展开蒸篮但配合待核。31 L 单腔热风蒸烤微波炉含金属烤盘，热风上限 230℃，金属盘不用于微波。供电和单眼电磁炉是场景输入。仅烧水用标称半容作为保守筛选线，非厂商安全额定。只判热加工，附属器具和真实烹调效果不在范围内。')
    table(['例','配置','状态','判据'],[r for r in d['cq3b'] if tuple(r[:2]) in {
        ('R30','oven'),('R32','oven'),('R46','oven'),('R51','oven'),('R37','oven'),('R03','steamKit'),('R04','pot'),('R09','wok'),('R14','pot'),('R41','steamKit'),('R42','pot'),('R45','oven'),('R20','pot'),('R01','pot')}])
    paragraph('## 三　抽样、抽取与查询回归')
    paragraph(f"锁定上游 {sample['commit']}。遍历 dishes 下 {sample['scanned']} 个 Markdown（含模板），按标题、类别、导语目的选样。记录时间为北京时间，清单 {sample['selected'][11:19]}，规则及开发预测 {read(LOCK/'rules.json')['frozen'][11:26]}，首次留出 {read(LOCK/'first.json')['ran'][11:26]}。Git 顺序 c9740e4 → dd6af52 → 5d632d1。样本、规则和预测分别留存摘要。")
    paragraph('同菜不跨组。作者接触标题和候选导语，词表可含留出菜相关词，不能声称完全盲审。自动版以章节、词典和数量模式抽取，容易合并分次或误识别中间料。执行 AI 按原文逐篇记录后处理修正，独立计分永远读取校正前预测。')
    corr=load('corrections')
    table(['分组','投料 预测 → 校正','器具','步骤'],[
        [groups[g]]+[str(sum(len(x[f]) for x in raw.values()))+' → '+str(sum(len(corr[i]['after'][f]) for i in raw)) for f in ['events','equipment','steps']] for g in ['dev','hold'] for raw in [read(LOCK/(g+'.json'))]])
    section(ai,paragraph,table,titles)
    paragraph('### 同版 Base 与 Extended 的回归差异')
    table(['样本','CQ1a','CQ1b','CQ2','CQ3a','CQ4','CQ5','CQ6'],[
        [title]+[f"{v['base']}→{v['extended']} (Δ{sum(len(v[f]) for f in ['changed','missing','extra'])})" for v in summary[k]['delta'].values()] for k,title in groups.items()])
    paragraph('表列查询行数，Δ 为按键新增、删除或改列数之和。Base 对原 24 发布 actual 每列完全一致。CQ2 限明确整体 ≤20 分钟且 ≤2 星，CQ4 固定 R06_S08，故新增无该目标。CQ5 为 I01 食用油直接投料，CQ6 只取 HermiT 分类。')
    paragraph('CQ2 命中 '+ '、'.join(r[0] for r in d['cq2'])+'。同菜查询得到 '+'、'.join(' '.join(r) for r in d['dishes'])+'。')
    table(['范围','快手','纯素','蛋奶素含纯素','含肉','快手纯素'],[[t]+[summary[g]['cq6'].get(c,0) for c in ['QuickRecipe','VeganRecipe','VegetarianRecipe','MeatRecipe','QuickVeganRecipe']] for g,t in groups.items()])
    paragraph('两篇快手纯素目标未达到。R25–R28 虽有 10–20 分钟单值，仍有酱料、油种或炒菜料缺口。R29 需另制酱、放凉和煮面，总时口径有疑。R03 是 15–20 分钟区间，R33 只写几分钟，R37 写预计，未放宽旧门槛。检索覆盖标题和导语，未对全库逐篇建立纯素证明，也未按结果换样。')
    paragraph('## 四　CQ7 原料批次估计')
    paragraph(f"以投料为分母，全量折算 {s['mapped']}/{s['events']}（{pct(s['mapped'],s['events'])}）。全部可算 {s['nutrition']['complete']} 篇，仅部分可算 {s['nutrition']['partial']} 篇，没有数值 {s['nutrition']['none']} 篇。按 FDC SR Legacy 每 100 克 × 入料克重 ÷ 100，分上下界求和，表内仅展示全部可算的批次。")
    table(['批次','事件','千卡','蛋白质 g','脂肪 g','碳水 g'],[[i+' '+titles[i],f'{n}/{total}']+[span(v[j:j+2]) for j in range(0,8,2)] for i,status,n,total,*v in d['cq7'] if status=='complete'])
    nutr=load('contributions')
    paragraph('### 五个批次的贡献明细')
    paragraph('原文行号见投料编号 U 后的数字。食品编号对应 N01，四项值取两位小数，批次汇总用未舍入值。')
    table(['投料','食品编号','克重','换算依据','千卡','蛋白质 g','脂肪 g','碳水 g'],
          [[a['usage']+' '+a['ingredient'],a['fdc'],span(a['massG']),a['via']]+[span(v) for v in a['values'].values()]
           for m in nutr.values() if m['status']=='complete' for a in m['contributions']])
    paragraph('以 R48 为例，3 枚鸡蛋按 171287 的 88379 与 88376 两种规格合计 114–189 g，另加全脂牛奶 10 g、无盐黄油代理 5 g 和盐 1 g。能量为 143 × (1.14–1.89) + 61 × 0.1 + 717 × 0.05，即 204.97–312.22 千卡。R04 原文单果约 100 g 优先。R17 金针菇 400–500 g 贡献 148–185 千卡，味精和水未折算，不能称为全汤总值。')
    paragraph('所有计算都是近似值。计件区间代表食品份量示例，非置信界限。蒜瓣、蛋和水只用相应食品的份量记录。R45 两处 1 g/ml 限原文，其他勺量、未知密度和人数公式不强转。按生可食部或购入制品代理，整批含工艺水，不扣弃料、损耗或残留，不给熟成总值或人均。已知小计为 0 可能只覆盖盐和水，缺项从未补零。')
    zero=[i for i,r in nutr.items() if r['water_salt_only_partial']]
    paragraph('**仅算水盐的局部小计**　'+'、'.join(zero)+' 的已知项为 0 千卡，缺项未知，禁止当作整菜能量。R35 修订后无数值。R03、R30、R34、R41 水用于蒸制或尽量弃去。R03、R04 去瓤籽、去皮蒂后的净重不详。')
    paragraph('**规格与原文疑点**　蛋黄 17 g 仅为大号规格，奇异果 69 g 对应直径约 2 英寸，蒜瓣 3 g 仅一项参考值。点值不包含大小波动。R52 L30 写重奶油 6 克，L39 要求搅打至软峰，是否漏写数字待核。未按常见做法改量，数值可能低估。')
    phase_b_report.section(paragraph,table)
    paragraph('## 六　验证与复算')
    phase_b_report.rerun(paragraph,table)
    table(['离线图','三元组','ROBOT DL 退出','HermiT 退出','不可满足类','SHACL 违规'],[[k,c['triples'],c['robotExit'],c['reasonerExit'],len(c['unsat']),c.get('violations','仅模式')] for k in ['extension-flat','base','full'] for c in [checks[k]]])
    paragraph(f"Python {checks['python']}，{checks['java']}，ROBOT 1.9.11，HermiT {versions['hermit']}，"+'、'.join(f'{k} {v}' for k,v in checks['dependencies'].items())+'。本次通过 python -B v12/rebuild.py 端到端执行以下步骤，依赖与参数见 v12/README.md，工程成功为 0。')
    table(['执行命令','退出','隔离副本'],[[x['command'],x['exit'],'是' if x['isolated'] else '否'] for x in versions['steps'] if 'report.py' not in x['command']])
    paragraph('三次结构检查均使用 java -Xmx3g -jar robot.jar validate-profile --profile DL --input 图文件 --output 检查文件。HermiT 由 Owlready2 sync_reasoner 调用并回写分类，缺少的逆向和传递关系由查询视图补齐。每一次完整图验证均加载旧形状和新扩展形状。')
    paragraph('首次开发中发现 Turtle 整数形式的小数往返差异，已规范字面量。合图最初有 90 项共享食材依据重复，已核对目标和状态后复用旧记录。另因区间属性与 Python 字符串方法重名中止一次开发推理，改用按键访问后重新构建。旧测试负例写出的日志已恢复，后续仅用临时副本。B 合并时 6.0 与 6 的字符串比较曾使重建退出 1，改用十进制比较后重跑。离线快照核验 260 文件。')
    paragraph('复查入口为 v12/out/ 下的 checks.json、execution.json、base.json、extended.json、summary.json、transitions.json、compounds.json、scenarios.json、thermal.json、contributions.json 及 corrections.json。旧 PLAN §8.2 的人工冻结与待裁决事项保留。首次独立审校只交 review/blank_v1.2/，封存后另交 v12/sources.tsv 及 sr.json。')
    paragraph('## 附录　逐篇状态')
    a={r['id']+r['cq']:r for r in trans}
    table(['编号','原文','a','b','炒锅','营养已算/事件'],[
        [i,titles[i]]+[z['base'][1]+'→'+z['extended'][1] for q in ['cq1a','cq1b'] for z in [a[i+q]]]+[next(r[2] for r in d['cq3'] if r[0]==i),n+'/'+total] for i,_,n,total,*_ in d['cq7']])
    paragraph('## 附录　外证索引')
    paragraph('查验日期 2026-12-26。USDA 数据为 CC0 1.0，其他来源仅列事实与原链接，未假定开放授权。外链只用于人工核查，显示本报告无需联网。')
    with (V/'sources.tsv').open(encoding='utf8') as f:
        table(['来源','条目','依据及适用范围'],[[f"[{r['id']}]({r['url']})",r['document']+' '+r['entry'],r['basis']+'。'+r['scope']] for r in csv.DictReader(f,delimiter='\t')])
    content='\n'.join(md)
    (V/'report.md').write_text(content,'utf8',newline='\n')
    body=markdown.markdown(content,extensions=['tables'])
    body=body.replace('<table>','<div><table>').replace('</table>','</table></div>')
    page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>食谱本体 v1.2 实测</title>
<style>body{color:#163331;background:#f2f6f3;margin:0;font:16px/1.8 system-ui,sans-serif}main{max-width:960px;margin:auto;background:white;padding:4vw;overflow-wrap:anywhere}h1{line-height:1.25;letter-spacing:-.03em}h2{border-top:2px solid #237667;margin-top:2em;padding-top:.8em;color:#16634e}h3{font-size:1.1em}div{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.55}th,td{text-align:left;padding:.6em;border-bottom:1px solid #d7e5df;min-width:4em}th{background:#1d5248;color:white}tr:nth-child(even){background:#f4f8f5}a,strong{color:#006e58}main>p:first-of-type{color:#516863}main>p:nth-of-type(2){background:#e4f3ec;padding:1em;border-left:4px solid #008465}@media print{main{padding:0}table{font-size:10px}tr{break-inside:avoid}}</style><main>"""+body+'</main></html>'
    assert len(page.encode())<512000 and '<script' not in page and 'src=' not in page
    (V/'report.html').write_text(page,'utf8',newline='\n')
if __name__=='__main__':main()
