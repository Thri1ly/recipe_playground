"""只读锁定原文和本文件中先行判读的标签。严禁导入构图、推理或抽取模块。"""
from common import *
assert not pilot
if (GOLD/'review.json').exists():raise SystemExit('已有审校记录，请通过版本化修订保留原件')
params=dict(cq1a=['peanut','shrimp'],cq1b=['peanut','shrimp','onion','ginger','garlic'],cq2=[20,2],cq3='Wok',cq4=['R06','R06_S08'],cq5='I01',cq6='QuickRecipe VeganRecipe VegetarianRecipe MeatRecipe QuickVeganRecipe'.split())
save(GOLD/'parameters.json',params)
save(GOLD/'parameters_pilot.json',dict(params,cq4=['R18','R18_S06']))
# 编号 | 纯素筛查冲突 | 额外冲突 | 主热设备 | 逐篇原文判读 | 支撑行
notes="""01 ? - ? 可选蚝油未决，食用油来源未明 3,5,13,20,25,27,28
02 ? 蒜 ? 食用油不明，蒜片明确 3,5,22,24,31,35
03 + - Steamer 南瓜和蒸锅用水，时间区间 3,5,20,21,29
04 + - ? 番茄白糖，燃气或开水处理，非确定总时 5,7,23,24,29,34
05 猪油 蒜 Wok 依正文猪油，明确炒锅 3,7,23,24,32,33
06 鸡蛋 - ? 鸡蛋，两次投油，分支汇合 5,7,25,34,35,36,37,38
07 鸡肉 姜 Steamer 腌鸡和蒸锅 3,5,24,27,31,39
08 猪肉 洋葱,蒜 Wok 原锅复用，预计耗时 3,5,22,23,24,28,41,43
09 鸡翅 - Oven 按人计量，烤箱，备注另选 3,5,16,20,37,40
10 猪肉,鸡蛋 - ? 猪肉鸡蛋，未指明锅型 3,5,20,21,29,30,31
11 罗氏虾,黄油 蒜 ? 必投虾且加黄油 5,7,30,31,40,41,55,57
12 ? - ? 腊肠配方不明，13加2分钟未含烧水与切配 5,7,20,26,27,28,30
13 + - ? 小米和水，普通锅形制未明 3,5,16,17,25,31
14 鸡蛋 - ? 明示芝麻油，蛋糖水，烧水工具未知 3,5,12,20,21,22,23,28
15 ? - ? 可选油未决，按体积计 3,5,13,17,18,29,31
16 鸡蛋 姜,蒜,葱 ? 蛋和葱姜蒜，热锅油另计 3,5,21,25,32,35
17 ? - ? 味精来源未知，鸡蛋可选 3,5,12,18,20,26,32
18 + - ? 菌类莲子水果冰糖水，枸杞实加 5,7,23,24,25,26,27,31,32,34,36
19 三文鱼 - RiceCooker 三文鱼必选，电饭煲 5,7,27,36,39
20 + - PotBoil 大米与水，厚底煮锅 4,6,14,18,19,24
21 ? - RiceCooker 两种米及量水公式未选定 3,5,12,21,22,29
22 ? - ? 复合酱料无配方 3,5,23,24,28,33
23 ? - ? 复合调料且葱蒜等可选 3,5,15,16,17,26,34,52,57
24 全脂牛奶,花生酱 - ? 牛奶和花生酱明确，小锅形制未知 3,5,13,30,31,42,50"""
quick={1:(10,2,3),2:(15,2,3),6:(15,2,5),23:(10,2,3)}
cats=[[1,2,6,23],[3,4,13,18,20],[3,4,13,14,18,20],[5,7,8,9,10,11,19],[]]
D={k:[] for k in params};ev=[]
for (r,ls),note in zip(rows(),notes.splitlines(),strict=True):
 n,a,b,h,why,L=note.split();i=int(n);id='R'+n;assert id==r['id']
 for key in ['cq1a','cq1b']:
  hit=sorted(set(x for x in (a+(','+b if key=='cq1b' else '')).split(',') if x not in ['?','+','-']))
  st='N' if hit else 'Y' if a=='+' else 'U'
  D[key].append([id,st,dict(N='冲突',Y='证据完整',U='证据不足')[st],','.join(hit),'E'+n])
 if i in quick:
  t,d,l=quick[i];D['cq2'].append([id,str(t),str(d),id+':'+str(l)])
 D['cq3'].append([id,id+'_P1','Y' if h=='Wok' else 'U' if h=='?' else 'N','' if h=='?' else h])
 for c,I in zip(params['cq6'],cats):
  if i in I:D['cq6'].append([id,c])
 for k in map(int,L.split(',')):ev.append(['E'+n,id,r['source_path'],k,ls[k-1],why])
for i,line,v,lo,hi in [(6,34,'','5','10'),(6,36,'','5','10'),(7,31,'10','',''),(8,28,'15','',''),(11,41,'80','','')]:
 r,l=list(rows())[i-1];id=r['id']
 D['cq5'].append([id,id+'_U'+str(line),'辅料','Range' if lo else 'Exact',v,lo,hi,'ml',l[line-1]])
def paths(id,direct,indirect):return [[id,id+f'_S{x:02}',k] for k,I in [('direct',direct),('indirect',indirect)] for x in I]
D['cq4']=paths('R06',[5,7],[1,2,3,4,6])
P={k:[v for v in vs if v[0] in ['R06','R08','R18','R24']] for k,vs in D.items()}
P['cq4']=paths('R18',[5],[1,2,3,4])
save(GOLD/'expected.json',D);save(GOLD/'expected_pilot.json',P)
table(GOLD/'evidence.csv','evidence id path line quote basis',ev)
check=[]
for scope,d in [('pilot',P),('full',D)]:
 for r,ls in rows():
  id=r['id']
  if scope=='pilot' and not r['pilot']:continue
  for k,vs in d.items():
   if k=='cq4' and id!=('R18' if scope=='pilot' else 'R06'):continue
   check.append([scope,id,k,'E'+id[1:],json.dumps([x for x in vs if x[0]==id],ensure_ascii=False),'','','',''])
table(GOLD/'checklist.csv','scope id question evidence draft decision correction reviewer date',check)
save(GOLD/'review.json',dict(version='1.1',state='draft',date=time.strftime('%Y-%m-%d'),reviewer=None,frozen=None,commit=load(MF)['commit_sha'],draft_sha256={p.name:digest(p) for p in GOLD.iterdir() if p.is_file()},empty_reason='快手与可证纯素没有交集。无返回项逐篇查 evidence.csv，时间须单值无冲突，油仅按明确食用油，分类无正证不计入。试建仅四篇。',history=[]))
