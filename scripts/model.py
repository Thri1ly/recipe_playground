from common import *
from rdflib import Graph,Namespace,BNode,URIRef,Literal as L,RDF,RDFS,OWL,XSD,SH
from rdflib.collection import Collection
from decimal import Decimal
from collections import defaultdict,Counter
IRI=URIRef('http://example.org/ontology/recipe')
R=Namespace(str(IRI)+'#')
T=RDF.type
def graph():
 g=Graph();g.bind('rec',R);return g
def node(g,**kw):
 b=BNode()
 for p,o in kw.items():g.add((b,T if p=='a' else OWL[p],o))
 return b
def seq(g,vs):
 b=BNode();Collection(g,b,list(vs));return b
def lab(g,x,z,e=None,d=None):
 for v,lang in [(z,'zh'),(e or re.sub('([a-z])([A-Z])',r'\1 \2',short(x)),'en')]:g.add((x,RDFS.label,L(v,lang=lang)))
 if d:g.add((x,RDFS.comment,L(d,lang='zh')))
def short(x):return str(x).split('#')[-1]
def individual(g,x,c,z,en):
 g.add((x,T,OWL.NamedIndividual));g.add((x,T,c));lab(g,x,z,en)
def close(g,x,p,vs):
 assert vs
 enum=node(g,a=OWL.Class,oneOf=seq(g,sorted(vs)))
 g.add((x,T,node(g,a=OWL.Restriction,onProperty=p,allValuesFrom=enum)))
def explicit(g,x,p):
 if p==R.hasComponent:return set(g.objects(x,p))
 uses=set(g.objects(x,R.hasIngredientUsage))
 if not uses:raise ValueError(f'{short(x)} hasIngredientUsage')
 vs=set()
 for u in uses:
  v=list(g.objects(u,R.refersToIngredient))
  if len(v)!=1:raise ValueError(f'{short(u)} refersToIngredient')
  vs.update(v)
 return vs
def closures(g,create=False):
 audit={}
 for c,p,flag,proof in [(R.Recipe,R.usesIngredient,R.ingredientListComplete,R.listBasis),(R.CompoundIngredient,R.hasComponent,R.componentListComplete,R.componentBasis)]:
  for x in g.subjects(T,c):
   vs=explicit(g,x,p)
   assert len(list(g.objects(x,flag)))==1 and str(g.value(x,proof) or '').strip(),x
   if g.value(x,flag)==L(True):
    assert vs and not list(g.objects(x,R.candidate)),x
    if c==R.CompoundIngredient:assert not any((y,T,R.CompoundIngredient) in g for y in vs)
    if create:close(g,x,p,vs)
   else:vs=set()
   enums=[list(g.items(h)) for t in g.objects(x,T) if (t,OWL.onProperty,p) in g for b in g.objects(t,OWL.allValuesFrom) for h in g.objects(b,OWL.oneOf)]
   if len(enums)!=int(bool(vs)) or vs and sorted(enums[0])!=sorted(vs):raise ValueError(f'{short(x)} enumeration {short(p)}')
   audit[short(x)]=sorted(map(short,vs))
 return audit
def spec(key):return [s.split() for s in read('docs/05_modeling_spec_and_naming.md').split(chr(96)*3+key+'\n')[1].split(chr(96)*3)[0].strip().splitlines()]
def ttl(g,p):
 g.serialize(p,format='turtle')
 return graph().parse(p)
CLASSES='QuickRecipe VeganRecipe VegetarianRecipe MeatRecipe QuickVeganRecipe NonVeganRecipe'.split()
