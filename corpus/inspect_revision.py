"""Produce a per-article audit using the real graph, and retain baseline observations."""
from . import HERE
from .collect import export
from v13.catalog import Catalog
from v13.store import Kitchen,Snapshot
from v13.library import Library,Request
from v14.planner import category
import csv
from v13.food import families, GENERAL, PRODUCTS
from v13.risk import RELATED

def inspect():
    c=Catalog()
    lib=Library(c,Snapshot())
    for q in ['花生过敏','对花生过敏','想吃鱼但花生过敏','不吃花生、牛奶','肉','禽肉','鱼','鱼汤']:
        x=lib.recommend(Request(text=q),Kitchen())
        print(q, x['intent'],len(x['results']))
    out=[]
    for k,row in lib.rows.items():
        title=row['title']
        d=lib.detail(k,Kitchen())
        for term,test in [('凉粉','花生'),('手抓饼','牛奶'),('豆豉鲮鱼油麦菜','鱼'),('排骨苦瓜汤','贝类'),('螺蛳粉','贝类')]:
            if title==term:
                risk=lib.detail(k,Kitchen(allergens=[test]))['public_conservative']
                print(title,test,risk['status'],risk['hits'])
        groups=sorted({g for i in row['ingredients'] if not i['optional'] for g in i['groups']})
        out.append(dict(编号=k,菜名=title,原类=d['source'].get('category','旧集'),排餐=category(row),
                        主料标签='、'.join(groups),原料='、'.join(i['name'] for i in row['ingredients']),
                        首步=d['steps'][0]['text'],设备='、'.join(n for p in d['plans'] for n in p['names']),
                        来源=d['source'].get('url') or d['source']['source_path']))
    export('revision/articles.csv',out)
    titles={row['菜名']:row for row in out if row['编号'] in c.versions}
    def read(name):
        with (HERE/name).open(encoding='utf-8-sig') as stream:
            return list(csv.DictReader(stream))
    pending,protein=[],{}
    for b,a in zip(read('bindings.csv'),read('anchors.csv'),strict=True):
        name=b['原词']
        assert b['食谱']==a['编号'] and name==a['原词'] and b['证据行']==a['摘要行']
        title=titles[b['菜名']]
        tags=set(families(name)) | families(b['规范名'])
        for i in lib.rows[b['食谱']]['ingredients']:
            if str(i['line'])==b['证据行']:
                tags.update(i['groups'])
        risk={k for k,v in RELATED.items() if name in v or b['规范名'] in v}
        if name in GENERAL:
            note='可认肉类，物种待核'
        elif name in PRODUCTS:
            note='制品，未闭合配方'
        elif '歧义' in b['对齐']:
            note='歧义隔离，不合并'
        else:
            note='沿用来源词和局部实体'
        if '待核' in b['对齐']:
            pending.append(dict(**b,标签='、'.join(sorted(tags)),风险补充='、'.join(sorted(risk)),
                                边界=note,定位=a['上游行或序号'],来源=title['来源']))
        if title['原类'] in ('meat_dish','aquatic') and b['可选或替代']=='False':
            row=protein.setdefault(b['菜名'],dict(菜名=b['菜名'],原类=title['原类'],排餐=title['排餐'],
                                                  投料证据=[],物种待核=[],来源=title['来源']))
            if tags & {'肉','鱼','虾','贝类','禽肉'}:
                row['投料证据'].append(f"{name} L{a['上游行或序号']} → {'/'.join(sorted(tags))}")
                if name in GENERAL:
                    row['物种待核'].append(name)
    assert len(pending)==160 and len(protein)==32 and all(r['投料证据'] for r in protein.values())
    for row in protein.values():
        for field in ['投料证据','物种待核']:
            row[field]='、'.join(row[field])
    export('revision/pending.csv',pending)
    export('revision/protein.csv',list(protein.values()))

if __name__=='__main__':
    inspect()
