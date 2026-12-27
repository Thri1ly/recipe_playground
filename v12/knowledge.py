"""Independent positive provenance layer and hypothetical SKU analysis."""
from facts import *
from score import read
import csv
with (V/'sources.tsv').open(encoding='utf8') as stream:
    sources={r['id']:r for r in csv.DictReader(stream,delimiter='\t')}
common={
    '酱油':('K01','大豆系 小麦系'),'生抽':('K01 K02','大豆系 小麦系'),'老抽':('K01 K02','大豆系 小麦系'),
    '蚝油':('K03','牡蛎汁'),'黔式腊肠':('K04 K05','畜禽肉类'),'番茄酱':('K06','番茄原料'),
    '加糖炼乳':('K11','乳原料'),'荞麦面':('K09','荞麦'),'油泼辣子':('K10','辣椒')}
conditional={'料酒':('K07','盐'),'蕨根粉':('K08','蕨根粉原料 食用淀粉 食用油'),'老干妈':('B01','牛肉末'),
             '蚝油':('B02','牡蛎汁 小麦粉'),'辣椒油':('B03','大豆油 干辣椒'),'火锅底料':('B04','蘑菇粉'),
             '青芥末':('B05','辣根 山葵'),'花椒油':('B06','花椒')}
gaps={'有盐牛油':'乳脂与动物油名称歧义，未绑定产品','香醋':'K01不确定具体底物','陈醋':'K01不确定具体底物','醋':'K01不确定具体底物','白醋':'K01不确定具体底物','面':'不明面种或配方','花生酱':'沿用原文花生，余料未知'}
animal={'牡蛎汁','畜禽肉类','牛肉末'}
def delta(g):
    h=graph()
    report=[]
    for y in sorted(g.subjects(T,R.CompoundIngredient)):
        i=short(y).split('_')[-1];z=label(g,y)
        base=[label(g,c) for c in g.objects(y,R.hasComponent)]
        refs,added=common.get(z,('',''))
        trial,what=conditional.get(z,('',''))
        for sid in (refs+' '+trial).split():assert sid in sources
        for child in added.split():
            a=make(h,X['Source'+key(child)],R.EggOrDairyIngredient if child=='乳原料' else R.AnimalFleshIngredient if child in animal else R.PlantIngredient,child)
            props(h,y,hasComponent=a)
            props(h,a,originStatus='品类原料来源')
            for target in targets:
                obj=make(h,X[key(child)+target],R.Assessment,child+target)
                props(h,a,hasAssessment=obj)
                props(h,obj,target=target,status='unknown',basis='仅正向原料来源，不核排除')
        for sid in refs.split():put(h,y,X.citation,sid)
        report.append(dict(id=i,node=short(y),term=z,lines=sorted(str(g.value(u,R.usageEvidence)) for u in g.subjects(R.refersToIngredient,y)),
                           base=base,added=added.split(),source=refs.split(),scenario=trial,if_selected=what.split(),
                           complete=False,gap=gaps.get(z,'未锁定商品和完整配方' if refs or trial else '无可绑定条目')))
    assert len([r for r in report if r['id']<='R24'])==28
    assert not any(h.triples((None,R.componentListComplete,None)))
    write(OUT/'compounds.json',report)
    return h,report
def scenario(base,rows):
    result=[]
    for row in rows:
        if not row['scenario']:continue
        for k in ['cq1a','cq1b']:
            old=next(r[1] for r in base[k] if r[0]==row['id'])
            hit=bool(animal.intersection(row['if_selected']))
            result.append(dict(id=row['id'],cq=k,node=row['node'],assume=row['scenario'],base=old,
                               status='N' if hit else old,positiveAnimal=hit))
    return result
