"""一次性选样。需要只读上游，复算不需要。"""
import datetime, hashlib, json, subprocess, sys
from pathlib import Path

up=Path(sys.argv[1])
pack=Path('review/blank_v1.2')
commit='060a7433067336951686c23c9c9c0cf0bc87a32b'
old=json.loads(Path('data/corpus_manifest.json').read_bytes())
assert subprocess.check_output(['git','-C',up,'rev-parse','HEAD']).decode().strip()==old['commit_sha']==commit
names='''乾隆白菜 凉拌豆腐 白灼菜心 炒土豆和胡萝卜蒸菜 葱油拌面
鸡蛋羹 微波炉鸡蛋羹 蒸箱鸡蛋羹 蔗糖糖浆 牛奶燕麦
水煮玉米 太阳蛋 奇异果菠菜特调 柠檬水 桂圆红枣粥
燕麦鸡蛋饼 蒸花卷 白灼虾 空气炸锅面包片 油泼辣子
烤蛋挞 懒人蛋挞 溏心蛋 美式炒蛋 糖醋汁
凉拌黄瓜 速冻汤圆 草莓冰淇淋 油酥 吐司果酱'''.split()
files=sorted((up/'dishes').rglob('*.md'))
def dump(p,v):
    with p.open('x',encoding='utf8',newline='\n') as f: json.dump(v,f,ensure_ascii=False,indent=2)
def dish(title):
    for suffix in ['鸡蛋羹','蛋挞','蒸米饭']:
        if title.endswith(suffix): return suffix
    return title
rows=[]; lines={}
for i,name in enumerate(names,25):
    p,=[p for p in files if p.stem==name]
    path=p.relative_to(up).as_posix()
    b=subprocess.check_output(['git','-C',up,'show',commit+':'+path])
    idx=f'R{i}'
    rows.append(dict(id=idx,title=name,dish=dish(name),category=path.split('/')[1],group='dev' if i<=44 else 'hold',source_path=path,sha256=hashlib.sha256(b).hexdigest()))
    lines[idx]={j:s for j,s in enumerate(b.decode('utf-8-sig').splitlines(),1)}
    with (pack/'source'/f'{idx}.md').open('xb') as f:f.write(b)
legacy=[dict(id=r['id'],title=Path(r['source_path']).stem,dish=dish(Path(r['source_path']).stem),category=r['source_path'].split('/')[1],group='old',source_path=r['source_path'],sha256=r['sha256']) for r in old['records']]
allrows=legacy+rows
for key in ('sha256','source_path'):assert len(set(r[key] for r in allrows))==54
for r in allrows:assert len({x['group'] for x in allrows if x['dish']==r['dish']})==1
dump(pack/'manifest.json',dict(commit=commit,records=rows))
dump(pack/'lines.json',lines)
dump(pack/'annotations.json',{i:dict(events=[],equipment=[],steps=[]) for i in lines})
for src,dest in [('tests/gold/parameters.json','parameters.json'),('data/LICENSE.HowToCook','LICENSE.HowToCook')]:
    (pack/dest).write_bytes(Path(src).read_bytes())
dump(Path('v12/lock/sample.json'),dict(selected=datetime.datetime.now().astimezone().isoformat(),commit=commit,scanned=len(files),records=allrows))
