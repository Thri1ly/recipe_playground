"""Deterministic projection of reviewed facts. Never infer a closed ingredient list."""
from v12.score import read, write
import re
from decimal import Decimal
from collections import Counter
from rdflib import Graph, URIRef, RDF, OWL, RDFS
import pantry

from v13.catalog import Catalog, R, T, digest, form_for_title
from v13.build import ALIASES, RecipeGraph, props, instance, put, quantity, unresolved
from v13.food import families, legacy_families, PRODUCTS
from . import C, FILES, HERE
from .collect import export

CLASSES = {s:T.Fish for s in '鲫鱼 昂刺鱼 海鱼 欧洲海鲈 白肉鱼片 鳜鱼 剑骨鱼 鲤鱼 鲈鱼 鳊鱼 沙光鱼'.split()}
CLASSES.update(牛肉末=T.Beef, 海虾=T.Shrimp, 蛏子=T.Shellfish, 螺蛳肉=T.Shellfish,
               瑶柱=T.Shellfish, 鸭子=T.Poultry, 带皮五花肉=T.Pork)
NOTES = {'昂刺鱼豆腐汤':'鱼可换沙光鱼。','奶白鱼汤':'原文鱼种写作 sea carp，亦可换欧洲海鲈。',
         '豆豉鲮鱼油麦菜':'约两人量。','香干芹菜炒肉':'约两人量。','清蒸鳜鱼':'约两人量。',
         '鳊鱼炖豆腐':'约两三人量。','炒茄子':'菜籽油可换花生油。'}
FORMS = {s:T.DryNoodles for s in '酱拌荞麦面 陕西油泼面 炸酱面'.split()}
FORMS.update(老友猪肉粉=T.SoupNoodles, 螺蛳粉=T.SoupNoodles, 冬瓜茶=T.Drink,
             皮蛋豆腐=T.ColdDish, 雷椒皮蛋=T.ColdDish, 凉粉=T.ColdDish)
RANGES = {'话梅煮毛豆':'35–45分钟','冬瓜茶':'4–5小时'}
MIXES = set('风味调料 鸡粉 鲮鱼罐头 袋装螺蛳粉 汤料包 调味包 配料包 猪油渣 老干妈 饺子 蒜蓉酱 蒸肉粉 鸡汤 香油 豆瓣酱 生抽 豉油 辣椒油 火腿肠 桂林辣椒酱 午餐肉 油酥 热干面 腊肠'.split())
NAMES = dict(姜末='姜', 蒜末='蒜', 蒜蓉='蒜', 蒜头='蒜', 葱花='葱', 西蓝花='西兰花')
METHODS = '焯 拌 煎 炸 煮 蒸 烤 炖 焖 炒 熬 腌 烙 勾芡 收汁 切'.split()


def form(name):
    return FORMS.get(name) or form_for_title(name) or (T.StirFry if '炒' in name and name!='炒年糕' else None)


def ingredient(base,g,k,name, *, product=False, facet=None):
    normal = NAMES.get(name,ALIASES[R.Ingredient].get(name,name))
    entry = pantry.lookup(name) or pantry.lookup(normal)
    normal = entry['简中名'] if entry else normal
    candidates = base.entity_index.get((R.Ingredient,normal),())
    ambiguous = pantry.norm(name) in pantry.ambiguous() or pantry.norm(normal) in pantry.ambiguous()
    target = None if ambiguous else (URIRef(entry['IRI']) if entry else candidates[0] if len(candidates)==1 else None)
    compound = (product or name in MIXES or name in PRODUCTS or (entry and entry['按制品核配方']=='是') or
                any((i,RDF.type,R.CompoundIngredient) in base.base for i in candidates))
    if target and not compound:
        if facet or name in CLASSES:
            g.add((target,RDF.type,facet or CLASSES[name]))
        return target,'复用',normal
    item = instance(g,C['i'+digest(k+name)[:24]],R.Ingredient,name)
    unresolved(g, item, URIRef(str(item)+'a'), target=target, basis='原料及加工成分未核全',
               compound='依制品而异，配方未核' if compound else None,
               category=None if ambiguous else facet or CLASSES.get(name) or base.terms.get(normal))
    return item,('配方隔离对齐' if target else '歧义待核' if ambiguous else '待核'),name


def build(*, family=False):
    folder = HERE / "family" if family else HERE
    if family:
        from .family_build import classify, cooking_methods, measured, traits
    signals = families if family else legacy_families
    base = Catalog(extended=False)
    sources = read(folder/'sources.json')
    g = Graph(bind_namespaces='none')
    for prefix,ns in [('c',C),('r',R),('t',T),('pantry',pantry.NS),('owl',OWL),('rdfs',RDFS),('rdf',RDF)]:
        g.bind(prefix,ns)
    g.add((C.Publication,RDF.type,OWL.Class))
    for prop in 'author url license accessed locator sha256 version raw signal note'.split():
        g.add((C[prop],RDF.type,OWL.DatatypeProperty))
    if family:
        for prop in ("category", "cuisine", "code"):
            g.add((C[prop], RDF.type, OWL.DatatypeProperty))
    records, rows, bindings = {},[],[]
    old = {r['dish'] for r in base.records.values()}

    def entity(kind,name):
        candidates = base.entity_index.get((kind,name),())
        if len(candidates)==1:
            return candidates[0]
        return instance(g,C['e'+digest(str(kind)+name)[:20]],kind,name)

    if family:
        old.update(r["dish"] for r in read(HERE/"records.json").values())

    for row in (folder/'recipes.txt').read_text(encoding='utf8').splitlines():
        header,items,summary = row.split('|')
        title,serv,time = header.split()
        src = sources[title]
        k = 'C'+digest(src['source_path'])[:12]
        assert k not in records and title not in old
        old.add(title)
        if 'total' in src:
            assert src['total']==(None if time=='-' else 'PT'+time+'M')
        rec = instance(g,R[k],R.Recipe,title)
        recipe = RecipeGraph(g,k,rec,C[k])
        g.add((rec,RDF.type,C.Publication))
        dish = entity(R.Dish,title)
        kind = classify(src['category']) if family else form(title)
        if kind:
            g.add((dish,RDF.type,kind))
        props(g,rec,realizesDish=dish,sourceId=k,ingredientListComplete=False,plansComplete=False,
              listBasis='公开事实摘要，未核全制品及替代项',difficultyUnknown='未编录')
        src.setdefault('accessed', '2026-12-26')
        for prop in 'author url license accessed locator sha256 version'.split():
            put(g,rec,C[prop],src[prop])
        if family:
            for prop in ("category", "cuisine", "code"):
                put(g, rec, C[prop], src[prop])
        if title in NOTES:
            src['note']=NOTES[title]
        if src.get('note'):
            put(g,rec,C.note,src['note'])
        if serv=='-':
            props(g,rec,servingUnknown='无确定人数')
        elif '-' in serv:
            a,b = map(int,serv.split('-'))
            props(g,rec,servingMin=a,servingMax=b)
        else:
            props(g,rec,servingSize=int(serv))
        if time.isdigit():
            props(g,rec,totalTimeMinutes=Decimal(time),timeSource=src.get('time_basis','来源食谱卡 totalTime'))
        else:
            props(g,rec,timeUnknown='无明确总时长',timeSource=RANGES.get(title,'原文约数，不用于限时' if time!='-' else '无明确总时长或另需准备'))
            if title in RANGES:
                props(g,rec,timeRange=RANGES[title])
            if time.startswith('~'):
                props(g,rec,estimatedTimeMinutes=Decimal(time[1:]))
        plan = instance(g,C[k+'p'],R.EquipmentPlan,compatible=bool(src['tools']),
                        planComplete=False,prerequisite='按主方案操作整理，设备及规格仍需核对' if family else '文中提到的设备，含可能替代工具')
        props(g,rec,hasEquipmentPlan=plan)
        for tool in src['tools']:
            props(g,plan,requiresEquipment=entity(R.Equipment,tool))
        lines = [title+' · '+src['locator']]
        hits = 0
        options = {}
        for group, positions in src.get("optional_groups", {}).items():
            for position in positions:
                if position in options or not (1 <= position <= len(items.split())):
                    raise ValueError(f"可选组位置不符 {k}")
                options[position] = "可选" + group
        for i,token in enumerate(items.split(),1):
            opt = token.startswith('?')
            if i in options and not opt:
                raise ValueError(f"可选组误标必选 {k} {i}")
            role = options.get(i, '可选或替代' if opt else '主方案')
            token = token.lstrip('?')
            if family and ':' in token:
                # Package labels can include digits before the usage quantity.
                name, amount = token.split(':', 1)
            else:
                name,amount = re.fullmatch(r'([一-龥]+)(.*)',token).groups()
                amount = amount.lstrip(':')
            attrs = traits(name) if family else {}
            item,state,normal = ingredient(base,g,k,name,**attrs)
            hits += state in ('复用','配方隔离对齐')
            lines.append((role+' · ' if opt else '')+name+' '+(amount or '未列独立量'))
            fish_names = {'鲮鱼罐头':'鲮鱼', '油浸金枪鱼':'金枪鱼', '蒲烧鳗鱼':'鳗鱼', '鱼肉肠':'鱼肉'}
            if name in fish_names:
                # Fish content is explicit. Other product components remain open.
                # An atomic fish cannot also be the compound can in this ontology.
                fish,_,_=ingredient(base,g,k,fish_names[name])
                g.add((fish,RDF.type,T.Fish))
                props(g,item,hasComponent=fish)
                props(g,rec,usesIngredient=fish)
            if family:
                values,unit = measured(amount)
            else:
                values,unit = (dict(quantityKind='Qualitative',description=amount,rawQuantityText=amount),None) if amount.startswith('0-') else quantity(amount)
                m = re.fullmatch(r'(\d+(?:\.\d+)?)(只|头|把|袋|盒|朵|粒|瓶|棵|株|圈|段|枚|节|叶|扎|包|罐|汤匙|茶匙|杯|盎司|小块|小根|小碗)',amount)
                if m:
                    values,unit = dict(quantityKind='Exact',amount=Decimal(m[1]),rawQuantityText=amount),m[2]
            if unit:
                values['hasUnit'] = entity(R.Unit,ALIASES[R.Unit].get(unit,unit))
            u = recipe.usage(i,item,len(lines),opt,role,values)
            put(g,u,C.raw,name)
            for signal in sorted(signals(name)|signals(normal)):
                put(g,u,C.signal,signal)
            bindings.append(dict(食谱=k,菜名=title,证据行=len(lines),原词=name,用量=amount,单位=unit or '',
                                 类型=values['quantityKind'],可选或替代=opt,规范名=normal,对齐=state,实体=str(item)))
        steps = summary.rstrip('。').split('。')
        for j,text in enumerate(steps,1):
            assert len(text)>3 and 'http' not in text,(title,text)
            lines.append(text+'。')
            node = recipe.step(j,lines[-1],len(lines))
            actions = re.sub('蒸鱼豉油|蒸肉粉|蒸篦子|蒸锅|炒锅|饭锅|烧烤酱|芝麻酱|烤箱|炖锅|煎锅|炸酱','',text)
            methods = (cooking_methods(actions, src["tools"], METHODS) if family
                       else [m for m in METHODS if m in actions])
            for method in methods:
                props(g,node,usesMethod=entity(R.CookingMethod,method))
            parents = [j-1] if j>1 else []
            if title=='排骨苦瓜汤':
                parents = {1:[],2:[1],3:[1],4:[2,3]}[j]
            for idx in parents:
                props(g,C[f'{k}s{idx}'],directlyPrecedes=node,edgeEvidence=f'{node}|摘要顺序{idx}→{j}')
        records[k]=dict(**src,title=title,dish=title,id=k,group='corpus',lines=lines,servings=serv,
                        form=str(kind).split('#')[-1] if kind else '')
        rows.append(dict(编号=k,名称=title,归类=src.get('cuisine','中餐'),来源=src['author'],分类=src['category'],形态=records[k]['form'],
                         人数=serv,总分钟=time if time.isdigit() else '',约分钟=time[1:] if time.startswith('~') else '',
                         投料=i,对齐=hits,步骤=j,工具='、'.join(src['tools']),摘要=summary,附注=src.get('note',''),许可=src['license'],
                         访问=src['accessed'],版本=src['version'],定位=src['locator'],链接=src['url'],SHA256=src['sha256']))
    assert len(records)==len(sources)
    export(folder/'index.csv',rows)
    export(folder/'bindings.csv',bindings)
    write(folder/'records.json',records)
    (folder/'recipes.ttl').write_bytes(g.serialize(format='turtle',encoding='utf8').rstrip()+b'\n')
    write(folder/'lock.json',{p:digest((folder/p).read_bytes()) for p in FILES})
    print(len(records),len(g),Counter(r['对齐'] for r in bindings),Counter(r['类型'] for r in bindings))


if __name__=='__main__':
    build()
    build(family=True)
