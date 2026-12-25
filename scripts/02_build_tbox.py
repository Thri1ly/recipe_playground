from model import *
start=time.monotonic()
g=graph();g.add((IRI,T,OWL.Ontology))
groups=defaultdict(list)
def disjoint(cs):
 for i,c in enumerate(cs):
  for y in cs[i+1:]:g.add((c,OWL.disjointWith,y))
for k,z,parent,group,d in spec('classes'):
 x=R[k];g.add((x,T,OWL.Class));lab(g,x,z,d=d)
 if parent!='-':g.add((x,RDFS.subClassOf,R[parent]))
 if group!='-':groups[group].append(x)
for cs in groups.values():disjoint(cs)
def prop(g,k,z,a,b,d):
 p=R[k];data=b[0].islower()
 g.add((p,T,OWL.DatatypeProperty if data else OWL.ObjectProperty));lab(g,p,z,d=d)
 g.add((p,RDFS.domain,R[a]));g.add((p,RDFS.range,XSD[b] if data else R[b]))
for k,z,a,b,m,inv,d in spec('properties'):
 prop(g,k,z,a,b,d)
 if inv!='-':g.add((R[k],OWL.inverseOf,R[inv]))
g.add((R.usesIngredient,OWL.propertyChainAxiom,seq(g,[R.hasIngredientUsage,R.refersToIngredient])))
g.add((R.directlyPrecedes,RDFS.subPropertyOf,R.precedes))
for p,t in [(R.directlyPrecedes,OWL.IrreflexiveProperty),(R.directlyPrecedes,OWL.AsymmetricProperty),(R.precedes,OWL.TransitiveProperty)]:g.add((p,T,t))
def restr(p,**kw):return node(g,a=OWL.Restriction,onProperty=p,**kw)
def some(p,c):return restr(p,someValuesFrom=c)
def allof(p,c):return restr(p,allValuesFrom=c)
def yes(p):return restr(p,hasValue=L(True))
def union(*a):return node(g,a=OWL.Class,unionOf=seq(g,a))
def both(*a):return node(g,a=OWL.Class,intersectionOf=seq(g,a))
def eq(x,e):g.add((x,OWL.equivalentClass,e))
for c,p,v in [(R.Recipe,R.hasStep,R.CookingStep),(R.Recipe,R.hasIngredientUsage,R.IngredientUsage)]:
 g.add((c,RDFS.subClassOf,some(p,v)))
for c,p,v in [(R.IngredientUsage,R.refersToIngredient,R.Ingredient),(R.IngredientUsage,R.hasQuantity,R.QuantitySpecification),(R.IngredientUsage,R.usageOfRecipe,R.Recipe),(R.CookingStep,R.stepOfRecipe,R.Recipe)]:
 g.add((c,RDFS.subClassOf,restr(p,onClass=v,qualifiedCardinality=L(1,datatype=XSD.nonNegativeInteger))))
eq(R.VeganBase,union(R.PlantIngredient,R.FungiIngredient,R.MineralOrWaterIngredient))
eq(R.VegetarianBase,union(R.VeganBase,R.EggOrDairyIngredient))
eq(R.CompleteCompound,both(R.CompoundIngredient,yes(R.componentListComplete),some(R.hasComponent,R.Ingredient)))
eq(R.ListedRecipe,both(R.Recipe,yes(R.ingredientListComplete),some(R.usesIngredient,R.Ingredient)))
for key in ['Vegan','Vegetarian']:
 b=R[key+'Base'];a=R[key+'Allowed']
 eq(a,union(b,both(R.CompleteCompound,allof(R.hasComponent,b))))
 eq(R[key+'Recipe'],both(R.ListedRecipe,allof(R.usesIngredient,a)))
for x,y,c in [(R.ContainsAnimal,R.NonVeganRecipe,R.AnimalIngredient),(R.ContainsFlesh,R.MeatRecipe,R.AnimalFleshIngredient)]:
 eq(x,union(c,some(R.hasComponent,c)));eq(y,both(R.Recipe,some(R.usesIngredient,x)))
facets=[]
for k,n in [('minExclusive',0),('maxInclusive',20)]:
 f=BNode();g.add((f,URIRef(str(XSD)+k),L(Decimal(n))));facets.append(f)
eq(R.QuickRecipe,both(R.Recipe,some(R.totalTimeMinutes,node(g,a=RDFS.Datatype,onDatatype=XSD.decimal,withRestrictions=seq(g,facets)))))
eq(R.QuickVeganRecipe,both(R.QuickRecipe,R.VeganRecipe))
g.add((R.VeganRecipe,RDFS.subClassOf,R.VegetarianRecipe));g.add((R.MeatRecipe,RDFS.subClassOf,R.NonVeganRecipe))
disjoint([R.MeatRecipe,R.VegetarianRecipe]);disjoint([R.VeganRecipe,R.NonVeganRecipe])
ttl(g,ONT/'recipe_core.ttl')
ext=graph();e=URIRef(str(IRI)+'/nutrition')
ext.add((e,T,OWL.Ontology));ext.add((e,OWL.imports,IRI));ext.add((R.NutritionalProfile,T,OWL.Class))
lab(ext,R.NutritionalProfile,'营养档案',d='用于记录营养信息的独立扩展示例')
prop(ext,'calories','热量','NutritionalProfile','decimal','以千卡表示的能量')
ttl(ext,ONT/'recipe_nutrition_psv.ttl')
save(ONT/'catalog-v001.xml',f'<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog"><uri name="{IRI}" uri="recipe_core.ttl"/></catalog>')
s=graph()
def shape(c):
 x=R[c+'Shape'];s.add((x,T,SH.NodeShape));s.add((x,SH.targetClass,R[c]));return x
def add(o,p,v):s.add((o,SH[p],v if isinstance(v,(BNode,URIRef,L)) else L(v)))
def field(x,p,m='*',b='',**kw):
 f=BNode();add(x,'property',f);add(f,'path',p)
 if m in '1+':add(f,'minCount',1)
 if m in '1?':add(f,'maxCount',1)
 if b:
  if b[0].islower():add(f,'datatype',XSD[b])
  else:add(f,'class',R[b]);add(f,'nodeKind',SH.IRI)
  if b=='string':add(f,'pattern',r'\S')
  if b in ['integer','decimal']:add(f,'minExclusive',0)
 for k,v in kw.items():add(f,k,v)
 return f
for k,z,a,b,m,inv,d in spec('properties'):
 if m=='~':continue
 f=field(shape(a),R[k],m,b)
 if k=='difficultyLevel':add(f,'maxInclusive',5)
 if k in ['lower','servingMin']:add(f,'lessThanOrEquals',R['upper'] if k=='lower' else R.servingMax)
 if k=='status':add(f,'in',seq(s,map(L,['present','verifiedAbsent','unknown'])))
for c,p in [('CookingStep',R.hasStep),('IngredientUsage',R.hasIngredientUsage)]:
 b=BNode();add(b,'inversePath',p);field(shape(c),b,'1','Recipe')
# 单值、完整区间、无人数三种互斥模式。旧记录可为区间附无单值理由。
serving=[]
for present in [{'servingSize'},{'servingMin','servingMax'},{'servingUnknown'}]:
 x=BNode();serving.append(x)
 for name in ['servingSize','servingMin','servingMax','servingUnknown']:
  if name in present:field(x,R[name],'1')
  elif name!='servingUnknown' or 'servingMin' not in present:field(x,R[name],maxCount=0)
add(shape('Recipe'),'xone',seq(s,serving))
for v,r in [('totalTimeMinutes','timeUnknown'),('difficultyLevel','difficultyUnknown')]:
 bs=[BNode(),BNode()]
 for x,k in zip(bs,[v,r]):field(x,R[k],'1')
 add(shape('Recipe'),'xone',seq(s,bs))
opts={'Exact':'amount hasUnit','Range':'lower upper hasUnit','Qualitative':'description','Conditional':'condition expression','Unknown':'missingReason'}
bs=[]
for k,vs in opts.items():
 x=BNode();bs.append(x);field(x,R.quantityKind,hasValue=k)
 if k!='Unknown':field(x,R.rawQuantityText,'1')
 for p in set(' '.join(opts.values()).split()):
  if p in vs.split():field(x,R[p],'1')
  elif not(k=='Conditional' and p=='hasUnit'):field(x,R[p],maxCount=0)
add(shape('QuantitySpecification'),'xone',seq(s,bs))
def check(c,msg,pattern):
 b=BNode();add(shape(c),'sparql',b);add(b,'message',msg)
 add(b,'select',f'PREFIX rec: <{R}> SELECT $this WHERE {{ {pattern} }}')
check('CookingStep','cycle','$this rec:directlyPrecedes+ $this .')
check('CookingStep','crossRecipe','?r rec:hasStep $this . $this rec:directlyPrecedes ?s . FILTER NOT EXISTS { ?r rec:hasStep ?s }')
check('CookingStep','duplicateIndex','?r rec:hasStep $this, ?s . $this rec:stepIndex ?i . ?s rec:stepIndex ?i FILTER(?s != $this)')
check('CookingStep','missingEdgeProof','$this rec:directlyPrecedes ?s . FILTER NOT EXISTS { $this rec:edgeEvidence ?a FILTER(STRSTARTS(?a,CONCAT(STR(?s),"|"))) }')
check('Ingredient','conflictingEvidence','$this rec:hasAssessment ?a,?b . ?a rec:target ?t . ?b rec:target ?t FILTER(?a != ?b)')
ttl(s,ONT/'recipe_shapes.shacl.ttl')
stage('G3',start,classes=len(spec('classes')),properties=len(spec('properties')),core=len(g),shapes=len(s),spec=digest('docs/05_modeling_spec_and_naming.md'))

