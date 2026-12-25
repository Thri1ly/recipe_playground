"""从锁定原文和参数白名单生成盲审包，不加载任何判读、图或输出。"""
from pathlib import Path
import csv,hashlib,json,shutil,zipfile
root=Path(__file__).resolve().parents[1]
out=root/'review/blank'
out.mkdir(parents=True,exist_ok=False)
def load(p):return json.loads((root/p).read_text('utf8'))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def sheet(file,fields,items=()):
 with (out/file).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);names=fields.split();w.writerow(names)
  for x in items:w.writerow([*x,*['']*(len(names)-len(x))])
manifest=load('data/corpus_manifest.json')
index=[]
for r in manifest['records']:
 k=r['id'];src=root/'data/selected_recipes'/r['source_path']
 assert digest(src)==r['sha256'] and r['commit_sha']==manifest['commit_sha']
 p=out/'source'/(k+'.md');p.parent.mkdir(exist_ok=True)
 shutil.copyfile(src,p);assert digest(p)==r['sha256']
 index.append([k,'source/'+p.name,r['source_path'],r['sha256'],r['commit_sha'],'是' if r['pilot'] else '否'])
assert len(set(row[3] for row in index))==24
sheet('index.csv','编号 副本 仓库路径 SHA256 提交 试建',index)
for suffix in ('','_pilot'):
 file='parameters'+suffix+'.json'
 d=load('tests/gold/'+file)
 assert set(d)==set('cq1a cq1b cq2 cq3 cq4 cq5 cq6'.split())
 (out/file).write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8')
sheet('recipes.csv','编号 清单完整 总时分钟 时间类别 时长依据 难度 人数 人数下限 人数上限 备选设备已核全 CQ1a CQ1b CQ2 CQ3 快手 纯素 蛋奶素 含肉 快手纯素 判定依据及行号 映射总数 必要直接边总数 原文核完 审校者 日期',[[a[0]] for a in index])
sheet('ingredients.csv','编号 原文行 原词 事件序号 规范食材ID 规范名 直接投料或成分 父对象 必选或可选 基准取舍 角色 来源上位 来源细类 组成完整 数量类型 原量 值 下限 上限 单位 条件或缺量理由 对应步骤 CQ5是否命中 映射纳入分母 证据与理由 审校者')
sheet('edges.csv','编号 直接前步 直接后步 证据行 必要性理由 纳入直接边分母 审校者')
sheet('targets.csv','编号 目标 三态 命中项 证据行 排除依据或缺口 审校者',[[r[0],k] for r in index for k in load('tests/gold/parameters.json')['cq1b']])
sheet('steps.csv','编号 步骤ID 原文行 操作摘要 审校者')
sheet('plans.csv','编号 方案ID 与基准相容 方案完整 主热设备 辅助设备 是否泛称锅 主热设备未指明 未分类工具 依据行 审校者')
sheet('cq4.csv','范围 编号 关键步骤 直接前置 全部前置 仅间接前置 行号或空集理由 审校者',[[name,*load('tests/gold/parameters'+suffix+'.json')['cq4']] for name,suffix in [('全量',''),('试建','_pilot')]])
sheet('review.csv','审校者 身份类型 日期 规则版本 语料提交 复核范围 独立性声明 争议及裁决 版本与摘要')
shutil.copyfile(root/'scripts/blank_rules.md',out/'RULES.md')
files=sorted(p for p in out.rglob('*') if p.is_file())
(out/'SHA256SUMS.txt').write_text(''.join(digest(p)+'  '+p.relative_to(out).as_posix()+'\n' for p in files),'utf8')
with zipfile.ZipFile(out.with_suffix('.zip'),'x',zipfile.ZIP_DEFLATED) as archive:
 for p in sorted(out.rglob('*')):
  if p.is_file():archive.write(p,p.relative_to(out).as_posix())
