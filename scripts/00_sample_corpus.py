from common import *
start=time.monotonic()
repo=Path('data/raw/HowToCook')
url='https://github.com/Anduin2017/HowToCook.git'
def git(*args):return subprocess.check_output(['git','-C',repo,*args])
if not repo.exists():
 subprocess.run(['git','clone','--depth','1','--filter=blob:none','--no-checkout',url,repo],check=True)
 git('sparse-checkout','init','--no-cone')
 git('sparse-checkout','set','--no-cone','/dishes/*/*.md','/dishes/*/*/*.md','/LICENSE*')
lock=load(MF) if MF.exists() else None
commit=lock['commit_sha'] if lock else git('rev-parse','HEAD').decode().strip()
if subprocess.call(['git','-C',repo,'cat-file','-e',commit+'^{commit}']):git('fetch','--depth','1','origin',commit)
git('checkout','--detach',commit)
spec=[
('vegetable_dish',52,{20:'可选蚝油与区间',23:'焯水和炒制分次加水',24:'蒸锅及人数区间',33:'冷藏等待与番茄',43:'炒锅、猪油替代',52:'分两次投油、鸡蛋与并行备料'}),
('meat_dish',46,{2:'腌制与铺盘汇合',46:'炒锅、酱油和猪肉',52:'按人计算与烤箱',73:'鸡蛋多步骤',75:'虾、复合调味和黄油',110:'总时长与分步冲突'}),
('soup',21,{2:'水和谷物、煮制区间',7:'蛋与上界时长',13:'条件公式和可选油',19:'葱姜蒜共量',20:'菌菇与可选鸡蛋',21:'菌类、浸泡、两次冰糖'}),
('staple',58,{32:'水产和电饭煲',34:'煮锅与按人比例',35:'米种二选一',38:'按份复合调味',49:'比例、定性与可选',58:'花生酱、奶和复合底料'})]
records=[];seen=set();audit=[]
for k,(cat,pick,chosen) in enumerate(spec):
 paths=sorted((repo/'dishes'/cat).rglob('*.md'),key=lambda p:p.as_posix())
 for i,p in enumerate(paths):
  rel=p.relative_to(repo).as_posix();s=read(p);h=sha(s.strip().encode())
  reason='重复' if h in seen else '非食谱' if '## 操作' not in s or '## 计算' not in s else '候选'
  seen.add(h);audit.append((cat,i,rel,reason,i in chosen))
  if i not in chosen:continue
  assert reason=='候选'
  b=git('show',commit+':'+rel)
  assert s==b.decode().replace('\r\n','\n')
  t=SEL/rel;t.parent.mkdir(parents=True,exist_ok=True)
  if lock and t.exists():assert digest(t)==sha(b),rel
  def hits(pat):return [{'line':n,'text':l} for n,l in enumerate(s.splitlines(),1) if re.search(pat,l)] or 'unknown'
  record=dict(id=f'R{len(records)+1:02}',title=s.lstrip().splitlines()[0].strip('# ').removesuffix('的做法'),category=cat,source_path=rel,commit_sha=commit,sha256=sha(b),selection_reason=chosen[i],pilot=i==pick,screening=dict(difficulty=hits('★'),time=hits('分钟|小时')[:1] if hits('分钟|小时')!='unknown' else 'unknown',equipment=hits('锅|烤箱|电饭煲|刀|冰箱'),allergen=hits('虾|花生')))
  if lock:assert record==lock['records'][len(records)],rel
  records.append(record)
  if not t.exists():t.write_bytes(b)
  assert digest(t)==sha(b)
assert all(r['title'] for r in records)
assert len(records)==len(set(r['sha256'] for r in records))==len(set(r['id'] for r in records))==len(list(SEL.rglob('*.md')))==24
assert sum(r['pilot'] for r in records)==4
if not lock:save(MF,dict(repository=url,commit_sha=commit,selection='按相对路径序号定向覆盖，每层6篇，均足额。食用油来源及复合料限制快手纯素证据，另测隔离例。',replacements=[],records=records))
table('data/candidates.csv','category index path review selected',audit)
Path('data/LICENSE.HowToCook').write_bytes(git('show',commit+':LICENSE'))
stage('G0',start,n=len(records),candidates=len(audit),commit=commit,pilot=[r['id'] for r in records if r['pilot']])
print(read(OUT/'G0.json'))
