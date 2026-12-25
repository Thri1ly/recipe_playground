"""Thermal capabilities only. Alternatives separated by /, simultaneous jobs by +."""
from facts import *
from score import read
configs={
 'wok':dict(refs=['D01'],source='假设一眼适配电磁炉',modes=['炒','煮','煎','热油'],attachments=[],litres=None,diameter=32,slots=1),
 'pot':dict(refs=['D02'],source='假设一眼适配电磁炉',modes=['煮','焖'],attachments=['排汽孔','盖'],litres=5,diameter=22,slots=1),
 'steamKit':dict(refs=['D02','D03'],source='假设一眼适配电磁炉',modes=['煮','焖','蒸'],attachments=['排汽孔','盖','蒸篮'],litres=5,diameter=22,slots=1),
 'oven':dict(refs=['D04','D05'],source='假设有匹配市电',modes=['热风烤','蒸','微波'],attachments=['烤盘'],litres=31,slots=1,maxC=230)}
# Expert coding, each clause is tied to a supporting line. mL requirement only when bounded.
needs="""01 25煮 29焖
02 31煮 35炒 38焖
03 30蒸
04 29明火/煮
05 32炒
06 35炒
07 39蒸
08 41炒
09 37热风烤200
10 31蒸
11 56煎 59焖
12 26煮
13 25煮 27焖
14 28煮:500
15 32煮
16 33炒 34煮
17 26煮
18 32煮 33焖
19 22饭煲
20 25煮 27密盖焖
21 31饭煲
22 28煮
23 35煮
24 41煮
25 38冷
26 38煮
27 39煮 43热油
28 39蒸 41炒
29 39炒 48煮
30 42热水 47蒸
31 37微波
32 29热水 42蒸
33 31冷
34 29煮 41煎
35 28煮 28焖
36 32微波
37 37冷
38 34冷
39 29饭煲
40 28煎
41 27蒸:盘28
42 46焖+热油
43 24热风烤200
44 57热油
45 45热风烤220
46 26热风烤200 28上下火190/热风烤190
47 25煮 26焖
48 29炒
49 30煮
50 36冷
51 25开水 26微波
52 36煮
53 24热油
54 22吐司机"""
def fit(config,clause):
    jobs,_,load=clause.partition(':')
    if jobs=='冷':return 'N/A_NO_HEAT','无热加工，另核非热用具'
    if jobs in ('热水','开水'):
        return ('Y','已备所需水温和水量') if jobs in config.get('readyInputs',[]) else ('U','投料水温、水量与供给待核，微波功率不能证明备水条件')
    if not config.get('source'):return 'U','热源待核'
    if len(jobs.split('+'))>config['slots']:return 'N','并行工位不足'
    for job in jobs.split('+'):
        mode,t=re.fullmatch(r'(\D+)(\d*)',job).groups()
        if mode not in config['modes']:
            if mode=='密盖焖' and '煮' in config['modes']:
                return 'U',('D02 有排汽孔，保汽与小火效果未证' if '排汽孔' in config['attachments'] else '盖合或温控未证')
            return 'N','本配置未提供'+mode+'通路'
        if t:
            if not config.get('maxC') or '烤盘' not in config['attachments']:return 'U','烤盘或温区待核'
            if int(t)>config['maxC']:return 'N','温度超限'
        if mode=='焖' and '盖' not in config['attachments']:return 'U','盖待核'
        if mode=='蒸' and '蒸篮' in config['attachments']:
            if load.startswith('盘') and config['diameter']<int(load[1:]):return 'N','盘大于锅径，无法内置'
            return 'U','需核蒸篮、锅盖和盘配合'
    if load.isdecimal() and '煮' in jobs:
        if config['litres'] is None:return 'U','有效容量未核'
        if int(load)>config['litres']*1000:return 'N','超过标称容量'
        if int(load)<=config['litres']*500:return 'Y','仅烧水，低于或等于标称半容的筛选阈值'
    return 'U','有相应模式，装载、档位或配件适配未证'

def equipment():
    h=graph();table=[]
    curated=read(OUT/'corrections.json')
    for name,c in configs.items():
        x=make(h,X[name],X.Configuration,name)
        for ref in c['refs']:put(h,x,X.citation,ref)
        for m in c['modes']:put(h,x,X.mode,m)
        for a in c['attachments']:put(h,x,X.accessory,a)
        for k in ['litres','slots','source','maxC','diameter']:
            if c.get(k)!=None:put(h,x,X[k],c[k])
    for entry in needs.splitlines():
        num,*tasks=entry.split();i='R'+num
        for name,c in configs.items():
            checks=[];states=[]
            for task in tasks:
                n,job=re.fullmatch(r'(\d+)(.*)',task).groups()
                options=[fit(c,v) for v in job.split('/')]
                if job=='冷':
                    assert len(tasks)==1
                    tools='、'.join(f'{z}(L{l})' for l,z in curated[i]['after']['equipment'])
                    options=[(s,why+' '+tools) for s,why in options]
                if '上下火' in job and '/' in job:
                    assert '也可以没有' in lines[i][13]
                    options=[(s,why+'，L13 上下火非必需') for s,why in options]
                states.append(max(s for s,_ in options))
                checks.append([n,lines[i][int(n)],job,options])
            status=min(states)  # N < U < Y, all tasks required
            record=dict(id=i,config=name,status=status,checks=checks)
            table.append(record)
            x=make(h,X[i+name],X.Fit,i+name)
            for p,v in [(X.recipe,R[i]),(X.config,X[name]),(X.result,status),(X.requirement,entry),
                        (X.reason,' / '.join(t+':'+','.join(s+' '+why for s,why in check[3]) for t,check in zip(tasks,checks)))]:
                put(h,x,p,v)
    assert len(table)==54*len(configs)
    write(OUT/'thermal.json',dict(configs=configs,rows=table))
    return h
