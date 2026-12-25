"""CQ7. Never add an absent vector. Numbers remain decimals through summation."""
from facts import *
from score import read
D=Decimal
db=read(V/'sr.json')
keys=['1008','1003','1004','1005']
metrics=['kcal','proteinG','fatG','carbG']
proxies={'糖':'白砂糖','白糖':'白砂糖','淡奶油':'重奶油','牛奶':'全脂牛奶'}
# Units per food only. Extremes are illustrative portion choices, not population bounds.
portions={('水','ml'):['93847'],('蒜','瓣'):['84480'],('鸡蛋','个'):['88379','88376'],
          ('蛋黄','个'):['90045'],('西红柿','个'):['86689','86685'],('奇异果','个'):['82567'],
          ('苹果','个'):['89195','89192']}
def calculate(uid,name,lo,hi,unit):
    if lo is None:return dict(missing='非独立数值、约数、公式或缺量')
    assert 0<lo<=hi
    food=proxies.get(name,name)
    if food not in db['names']:return dict(missing='无匹配食品条目')
    fid=str(db['names'][food]);ref=db['foods'][fid]
    if unit=='g':a=b=D(1);via='原文g'
    elif (uid,name,unit)==('R04_U23','西红柿','个'):
        assert '每个西红柿约 100g' in lines['R04'][23]
        a=b=D(100);via='R04:23 原文约100g/个'
    elif (name,unit) in portions:
        ids=portions[name,unit]
        ps=[ref['portions'][k] for k in ids]
        assert all(p['amount']=='1' for p in ps)
        a,b=[D(p['gram_weight']) for p in (ps[0],ps[-1])]
        via='N01 portion '+','.join(ids)
    elif (uid,name,unit) in [('R45_U33','牛奶','ml'),('R45_U34','淡奶油','ml')]:
        a=b=D(1);via='原文限定1g/ml '+('R45:41' if name=='牛奶' else 'R45:39')
    else:return dict(missing='无该食材及单位的换算依据')
    masses=[a*lo,b*hi]
    v={m:[w*D(ref['nutrients'][k])/100 for w in masses] for m,k in zip(metrics,keys)}
    return dict(fdc=fid,food=ref['food'],via=via,massG=masses,values=v,approx=True)

def display(d):
    if isinstance(d,Decimal):return format(d,'f')
    if isinstance(d,dict):return {k:display(v) for k,v in d.items()}
    if isinstance(d,list):return list(map(display,d))
    return d
def profiles(g):
    h=graph();stats={}
    for x in sorted(g.subjects(T,R.Recipe)):
        i=short(x);contrib=[];covered=[]
        for u in sorted(g.objects(x,R.hasIngredientUsage)):
            name=label(g,g.value(u,R.refersToIngredient));q=g.value(u,R.hasQuantity)
            unit=g.value(q,R.hasUnit);unit=label(g,unit) if unit else ''
            amt=g.value(q,R.amount)
            lo=amt or g.value(q,R['lower']);hi=amt or g.value(q,R['upper'])
            if str(g.value(q,R.quantityKind))=='Range':assert lo and hi
            row=dict(usage=short(u),ingredient=name,raw=str(g.value(q,R.rawQuantityText)),unit=unit,
                     kind=str(g.value(q,R.quantityKind)),quantity=[str(lo),str(hi)] if lo else None)
            result=calculate(short(u),name,D(str(lo)) if lo else None,D(str(hi)) if hi else None,unit)
            if name=='葱油酱汁':result=dict(missing='中间分装，不重复累计，酱料按制备批次')
            row.update(result);contrib.append(row)
            a=make(h,X[short(u)+'Contribution'],X.Contribution,short(u)+'营养贡献')
            put(h,a,X.usage,u)
            if 'missing' in row:put(h,a,X.omitted,row['missing']);continue
            covered.append(row)
            for k in ['fdc','via','approx']:put(h,a,X[k],row[k])
            put(h,a,X.citation,'N01')
            for m,interval in {'massG':row['massG'],**row['values']}.items():
                for side,v in zip(['Low','High'],interval):put(h,a,X[m+side],v)
        status='none' if not covered else 'complete' if len(covered)==len(contrib) else 'partial'
        a=make(h,X[i+'Batch'],X.Batch,i+'投料估计')
        put(h,a,X.recipe,x);put(h,a,X.result,status)
        put(h,a,X.covered,len(covered));put(h,a,X.total,len(contrib))
        subtotal=None
        if covered:
            subtotal={m:[sum(r['values'][m][s] for r in covered) for s in (0,1)] for m in metrics}
            for m,interval in subtotal.items():
                for side,v in zip(['Low','High'],interval):put(h,a,X[m+side],v)
        stats[i]=dict(status=status,covered=len(covered),total=len(contrib),ratio=len(covered)/len(contrib),
                      subtotal=subtotal,contributions=contrib)
    write(OUT/'contributions.json',display(stats))
    return h
