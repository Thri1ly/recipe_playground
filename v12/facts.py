"""v1.2 direct evidence layer. Legacy assertions are loaded unchanged."""
import sys,re,hashlib
from curate import V,OUT,ROOT,lines,sample,curate
from score import write
sys.path.insert(0,str(ROOT/'scripts'))
from model import R,T,Namespace,L,RDFS,URIRef,Decimal,individual,closures,graph,short,OWL

X=Namespace('http://example.org/ontology/recipe/v12#')
def put(g,x,p,v):
    if isinstance(v,Decimal) and v.as_tuple().exponent>=0:
        v=v.quantize(Decimal('0.0'))
    g.add((x,p,v if isinstance(v,URIRef) else L(v)))
def label(g,x):return str(next(v for v in g.objects(x,RDFS.label) if v.language=='zh'))
def key(s):return hashlib.sha256(s.encode()).hexdigest()[:14]
def make(g,x,c,z):
    if (x,T,c) not in g:individual(g,x,c,z,short(x))
    return x
def props(g,x,**kw):
    for k,v in kw.items():put(g,x,R[k],v)
lex={z:(code,c) for code,z,c,en in (l.split('\t') for l in (ROOT/'data/ingredients.tsv').read_text('utf8').splitlines())}
for code,names in dict(
    C='肉香味 速冻汤圆 芝麻酱 香草精 白醋 老抽 豆腐 葱油酱汁 面包片 吐司 果酱 加糖炼乳 炒菜料 果蜜 冷冻花卷 五香粉 蛋挞液 蛋挞皮 陈醋 干面条',
    P='白芷 燕麦 香叶 菠菜叶 糯米 燕麦片 芝麻油 小葱 大白菜 香葱 八角 干辣椒 芝麻 奇异果 面粉 草莓 柠檬 干辣椒面 熟白芝麻 黄瓜 玉米 桂圆 花生油 花椒 苹果 菜心 胡萝卜 土豆',
    E='蛋黄 重奶油 牛奶 淡奶油',M='虾 虾皮',U='草寇').items():
    for z in names.split():lex[z]=('New'+key(z),code)
origin=dict(P='PlantIngredient',W='MineralOrWaterIngredient',F='FungiIngredient',M='AnimalFleshIngredient',E='EggOrDairyIngredient',C='CompoundIngredient',U='Ingredient')
targets=dict(peanut=['花生','花生酱','花生油'],shrimp=['虾','虾皮','罗氏虾'],onion=['葱','小葱','香葱','洋葱'],ginger=['姜'],garlic=['蒜'])
def ingredient(g,z,i,n):
    code,c=lex[z]
    y=R[code+('_'+i if c=='C' else '')]
    if (y,T,R.Ingredient) in g:return y
    make(g,y,R[origin[c]],z)
    put(g,y,T,R.Ingredient)
    props(g,y,originStatus={'C':'unresolvedComposition','U':'unknown'}.get(c,'lexical:'+c))
    if c=='C':props(g,y,componentListComplete=False,componentBasis=f'{i}:{n} 配方未核全')
    for t,items in targets.items():
        status='present' if z in items else 'unknown' if c in 'CU' else 'verifiedAbsent'
        a=make(g,R[short(y)+'_'+t],R.Assessment,z+'筛查'+t)
        props(g,y,hasAssessment=a)
        props(g,a,target=t,status=status,basis=f'{i}:{n} 身份词表 {z} {c}，产品未核全不排除')
    return y

def quantity(g,v,q,u,l):
    props(g,v,rawQuantityText=l)
    if not q:props(g,v,quantityKind='Unknown',missingReason='未列独立用量')
    elif q.startswith('='):props(g,v,quantityKind='Conditional',condition=q[1:],expression=l)
    elif q.startswith('~') or not u:
        props(g,v,quantityKind='Qualitative',description=q+u)
        return
    elif '-' in q:
        a,b=q.split('-');props(g,v,quantityKind='Range',lower=Decimal(a),upper=Decimal(b))
    else:props(g,v,quantityKind='Exact',amount=Decimal(q))
    if u:props(g,v,hasUnit=make(g,R['UnitX'+key(u)],R.Unit,u))

heat={'蒸箱','电蒸锅','微波炉','电饭锅','平底锅','空气炸锅','烤箱','电锅','面包机','酱汁锅'}
unknown={'锅','铁锅'}
def facts():
    g=graph()
    data=curate()
    for i,d in data.items():
        ls=lines[i];r=d['after'];tn,time=d['minutes'];dn,stars=d['stars']
        title=next(row['title'] for row in sample if row['id']==i)
        x=make(g,R[i],R.Recipe,title)
        complete=not d['basis'].startswith('?')
        props(g,x,sourceId='E'+i[1:],timeSource=f'{i}:{tn}',difficultyLevel=stars,ingredientListComplete=complete,listBasis=d['basis'])
        if not complete:props(g,x,candidate=d['basis'][1:])
        if time:props(g,x,totalTimeMinutes=Decimal(time))
        else:props(g,x,timeUnknown='非无冲突单一总时长，见导语及台账')
        if d['estimate']:props(g,x,estimatedTimeMinutes=Decimal(d['estimate']))
        for n,z in d['declared']:
            assert z in ls[n]
            put(g,x,X.declaresIngredient,ingredient(g,z,i,n))
            put(g,x,X.declarationEvidence,f'{i}:{n}:{z}')
        if d['peoplePerBatch']:props(g,x,servingSize=d['peoplePerBatch'][1])
        else:props(g,x,servingUnknown='人数未定')
        st={}
        for j,(n,) in enumerate(r['steps'],1):
            y=make(g,R[f'{i}_S{j:02}'],R.CookingStep,title+str(j));st[n]=y
            props(g,x,hasStep=y);props(g,y,stepIndex=j,stepText=ls[n],stepEvidence=f'{i}:{n}')
            for word,m in [('切','Cut'),('煮','Boil'),('蒸','Steam'),('烤','Bake'),('炒','Fry'),('搅拌','Stir')]:
                if word in re.sub('烤箱|烤盘|蒸架|蒸箱|蒸锅|炒锅','',ls[n]):
                    props(g,y,usesMethod=make(g,R['Method'+m],R.CookingMethod,word))
        for a,b in d['edges']:
            props(g,st[a],directlyPrecedes=st[b],edgeEvidence=f'{st[b]}|{i}:{a}→{b} 产物或器具状态')
        plan=make(g,R[i+'_P1'],R.EquipmentPlan,title+'基准方案')
        names={z for n,z in r['equipment']}
        ok=bool(names&heat) and not names&unknown and i not in ('R42','R51')
        props(g,x,hasEquipmentPlan=plan,plansComplete=ok)
        props(g,plan,compatible=True,planComplete=ok)
        for n,z in r['equipment']:
            assert z in ls[n],(i,n,z)
            c=R.HeatCookware if z in heat else R.Equipment if z in unknown else R.PrepTool
            y=make(g,R['Tool'+key(z)],c,z)
            put(g,y,T,R.Equipment);props(g,plan,requiresEquipment=y)
            put(g,plan,X.toolEvidence,f'{i}:{n}:{z}')
        for n,b,z,q,unit in r['events']:
            assert z in ls[n] or z=='小米辣' and '小米椒' in ls[n],(i,n,z)
            uid=f'{i}_U{n}'+(chr(95+b) if b>1 else '')
            u=make(g,R[uid],R.IngredientUsage,z+uid)
            v=make(g,R[uid+'_Q'],R.QuantitySpecification,z+'用量'+uid)
            props(g,x,hasIngredientUsage=u)
            role='辅料' if z in ('水','食用油','油','面粉') else '主料' if z in title or z in '鸡蛋 牛奶 虾 蛋黄 大白菜 糯米 面包片'.split() else '调料'
            props(g,u,refersToIngredient=ingredient(g,z,i,n),hasQuantity=v,role=role,usageEvidence=f'{i}:{n}',isOptional='可选' in ls[n])
            quantity(g,v,q,unit,ls[n])
    closures(g,True)
    legacy=graph().parse('ontology/recipe_full.ttl')
    # One assessment per shared ingredient and target. Preserve the legacy
    # justification and keep new line anchors on the actual usages.
    for a in set(legacy.subjects(T,R.Assessment)) & set(g.subjects(T,R.Assessment)):
        for p in (R.target,R.status):
            assert legacy.value(a,p)==g.value(a,p)
        g.remove((a,R.basis,None))
    g+=legacy
    for row in sample:
        i=row['id'];x=R[i]
        props(g,x,realizesDish=make(g,R['Dish'+key(row['dish'])],R.Dish,row['dish']))
        for k in ['sha256','source_path','group']:put(g,x,X[k],row[k])
    audit(g)
    return g

def audit(g):
    closures(g)
    assert set(g.subjects(T,R.Recipe))==set(map(lambda i:R[i],lines))
    for row in sample:
        i=row['id'];x=R[i];ls=lines[i]
        for k in ['sha256','source_path','group']:assert list(g.objects(x,X[k]))==[L(row[k])]
        for p,e in [(R.hasIngredientUsage,R.usageEvidence),(R.hasStep,R.stepEvidence)]:
            for child in g.objects(x,p):
                who,n=str(g.value(child,e)).split(':')
                assert who==i and ls[int(n)]
                if e==R.stepEvidence:assert str(g.value(child,R.stepText))==ls[int(n)]
                else:
                    raw=str(g.value(g.value(child,R.hasQuantity),R.rawQuantityText))
                    assert raw.split(' / ')[0]==ls[int(n)] or raw==ls[int(n)],(child,raw)
if __name__=='__main__':print(len(facts()))
