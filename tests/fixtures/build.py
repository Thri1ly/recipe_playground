from engine import *
F=Namespace('urn:fixture:recipe#')
def add(g,x,**kw):
 for k,v in kw.items():g.add((x,T if k=='a' else R[k],v if isinstance(v,URIRef) else L(v)))
def fixture_graph(kind='mushroom'):
 g=graph().parse(ONT/'recipe_core.ttl')
 add(g,F.r,a=R.Recipe,sourceId='FX',ingredientListComplete=kind!='pending',listBasis='核对配方',timeSource='明示',totalTimeMinutes=Decimal(18),difficultyLevel=2,servingSize=1,hasEquipmentPlan=F.plan,plansComplete=True)
 if kind=='pending':add(g,F.r,candidate='未选料理')
 add(g,F.plan,a=R.EquipmentPlan,planComplete=True,compatible=True,requiresEquipment=F.Wok)
 add(g,F.Wok,a=R.HeatCookware)
 for i,x in enumerate([F.A,F.B,F.C,F.D],1):
  add(g,F.r,hasStep=x);add(g,x,a=R.CookingStep,stepIndex=i,stepText='动作',stepEvidence='行号'+str(i))
 for a,b in [(F.A,F.B),(F.B,F.C),(F.D,F.C)]:edge(g,a,b)
 def ingredient(x,c,name,status='verifiedAbsent'):
  a=F[short(x)+'Check']
  lab(g,x,name);add(g,x,a=c,originStatus='test',hasAssessment=a)
  add(g,x,a=R.Ingredient)
  add(g,a,a=R.Assessment,target='peanut',status=status,basis='测试配方')
  if c==R.CompoundIngredient:add(g,x,componentListComplete=kind in ('whole','peanut'),componentBasis='测试组成')
 def usage(i,x):
  u=F['u'+str(i)];q=F['q'+str(i)]
  add(g,F.r,hasIngredientUsage=u)
  add(g,u,a=R.IngredientUsage,refersToIngredient=x,hasQuantity=q,isOptional=False,role='主料',usageEvidence='行'+str(i))
  add(g,q,a=R.QuantitySpecification,rawQuantityText='适量' if i==2 else str(i)+'克',quantityKind='Qualitative' if i==2 else 'Exact')
  if i==2:add(g,q,description='适量')
  else:add(g,q,amount=Decimal(i),hasUnit=F.g)
 add(g,F.g,a=R.Unit);lab(g,F.g,'克')
 ingredient(F.base,R.PlantIngredient if kind=='egg' else R.FungiIngredient,'菜' if kind=='egg' else '香菇','unknown' if kind=='unverified' else 'verifiedAbsent')
 ingredient(F.salt,R.EggOrDairyIngredient if kind=='egg' else R.MineralOrWaterIngredient,'蛋' if kind=='egg' else '盐')
 usage(1,F.base);usage(2,F.salt)
 if kind=='twice':usage(3,F.base)
 if kind in ['whole','peanut','chicken','nested','nestedMeat','unknown','partialPeanut']:
  usage(3,F.sauce);ingredient(F.sauce,R.CompoundIngredient,'酱','verifiedAbsent' if kind=='whole' else 'present' if kind in ('peanut','partialPeanut') else 'unknown')
  if kind in ['nested','nestedMeat']:
   ingredient(F.inside,R.CompoundIngredient,'内酱','unknown');add(g,F.sauce,hasComponent=F.inside)
  if kind in ['chicken','nestedMeat']:
   ingredient(F.chicken,R.AnimalFleshIngredient,'鸡肉提取物');add(g,F.sauce,hasComponent=F.chicken)
  if kind in ['whole','peanut','partialPeanut']:
   ingredient(F.seed,R.PlantIngredient,'豆' if kind=='whole' else '花生','verifiedAbsent' if kind=='whole' else 'present')
   add(g,F.sauce,hasComponent=F.seed)
 closures(g,True)
 return g
def edge(g,a,b):
 add(g,a,directlyPrecedes=b,edgeEvidence=str(b)+'|前步原料')

