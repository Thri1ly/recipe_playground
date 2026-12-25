from model import *
import owlready2 as ow
import contextlib,tempfile,io,shutil
from rdflib.compare import isomorphic
from pyshacl import validate
def state(items):
 return 'FAIL' if 'FAIL' in items else 'PARTIAL' if any(x!='PASS' for x in items) else 'PASS'
def command(args,p):
 t=time.monotonic()
 res=subprocess.run(args,capture_output=True)
 save(str(p)+'.stderr',res.stderr.decode('utf8','replace'))
 save(str(p)+'.stdout',res.stdout.decode('utf8','replace'))
 info=dict(command=list(map(str,args)),exit=res.returncode,seconds=round(time.monotonic()-t,3))
 save(str(p)+'.json',info)
 return info
def robot(file,p,exe='robot'):
 if not shutil.which(exe) or not shutil.which('java'):return 'SKIP'
 r=command([shutil.which(exe),'validate-profile','--profile','DL','--input',file,'--output',p],p)
 return 'PASS' if not r['exit'] and p.exists() and 'in profile' in read(p) and 'not in profile' not in read(p).lower() else 'FAIL'
def raw_validate(g):
 return validate(g,shacl_graph=graph().parse(ONT/'recipe_shapes.shacl.ttl'),inference='none',advanced=False,inplace=False)
def infer(g,base=None):
 t=time.monotonic()
 with tempfile.TemporaryDirectory() as tmp:
  p=Path(str(base)+'.nt') if base else Path(tmp)/'in.nt'
  g.serialize(p,format='nt',encoding='utf-8')
  assert isomorphic(g,graph().parse(p)),p
  world=ow.World()
  try:
   with p.open("rb") as stream:world.get_ontology(str(IRI)).load(fileobj=stream,only_local=True,format="ntriples")
   b=world.as_rdflib_graph()
   before=set((x,k,y) for x,k,y in b if isinstance(x,URIRef) and isinstance(y,URIRef))
   with (open(str(base)+'.hermit.log','w',encoding='utf8') if base else io.StringIO()) as log,contextlib.redirect_stderr(log):
    ow.sync_reasoner(world,infer_property_values=True,debug=2 if base else 0)
   unsat=[c.iri for c in world.inconsistent_classes() if c!=ow.Nothing]
   assert not unsat,unsat
   result=graph()+g
   for x,k,y in b:
    if isinstance(x,URIRef) and isinstance(y,URIRef) and (x,k,y) not in before:result.add((x,k,y))
   for x in g.subjects(T,R.Recipe):
    for c in world[str(x)].INDIRECT_is_a:
     if getattr(c,'iri',None) and c.iri.startswith(str(R)):result.add((x,T,URIRef(c.iri)))
   if base:
    (result-g).serialize(str(base)+'.added.ttl',format='turtle')
    save(str(base)+'.reasoning.json',dict(consistent=True,unsatisfiable=unsat,isomorphic=True,seconds=round(time.monotonic()-t,3),exit=0,added=len(result-g),classes={k:sorted(short(x) for x in result.subjects(T,R[k])) for k in CLASSES}))
   return result
  finally:world.close()
def view(g,h):
 audit={};v=graph()+h
 uses={(x,z) for x,u in g.subject_objects(R.hasIngredientUsage) for z in g.objects(u,R.refersToIngredient)}
 paths={(x,z) for x in g.subjects(T,R.CookingStep) for z in g.transitive_objects(x,R.directlyPrecedes) if x!=z}
 for k,inv,reln in [('usesIngredient','usedInRecipe',uses),('precedes','dependsOn',paths),('directlyPrecedes','directlyDependsOn',set(g.subject_objects(R.directlyPrecedes))),('hasStep','stepOfRecipe',set(g.subject_objects(R.hasStep))),('hasIngredientUsage','usageOfRecipe',set(g.subject_objects(R.hasIngredientUsage))),('requiresEquipment','usedByPlan',set(g.subject_objects(R.requiresEquipment)))]:
  for p,expected in [(R[k],reln),(R[inv],{(b,a) for a,b in reln})]:
   got=set(h.subject_objects(p));assert not got-expected,(p,got-expected)
   for a,b in expected-got:v.add((a,p,b))
   audit[short(p)]=dict(expected=len(expected),original=len(set(g.subject_objects(p))),owlready_added=len(got-set(g.subject_objects(p))),path_added=sorted([short(a),short(b)] for a,b in expected-got),extra=[],missing_after=[])
   assert set(v.subject_objects(p))==expected
 return v,audit
def checks(status):
 import xml.etree.ElementTree as xml
 core=graph().parse(ONT/'recipe_core.ttl');ext=graph().parse(ONT/'recipe_nutrition_psv.ttl')
 mapping=xml.parse(ONT/'catalog-v001.xml').getroot()[0].attrib
 assert list(ext.objects(None,OWL.imports))==[IRI] and mapping==dict(name=str(IRI),uri='recipe_core.ttl')
 assert (IRI,T,OWL.Ontology) in core
 f=graph().parse(ONT/'recipe_full.ttl')
 assert isomorphic(f,core+graph().parse(ONT/'recipe_instances.ttl'))
 closures(f)
 for k,p in [('core','recipe_core'),('extension','recipe_nutrition_psv'),('full','recipe_full')]:
  status['DL '+k]=robot(ONT/(p+'.ttl'),OUT/(k+'-dl.txt'))
  print(k,status['DL '+k],flush=True)
 combined=ext+core
 combined.remove((None,OWL.imports,None))
 combined.remove((URIRef(str(IRI)+'/nutrition'),T,OWL.Ontology))
 save(OUT/'catalog.json',dict(mapping=mapping,core=len(core),extension=len(ext),local_closure=len(combined),flattened='仅移除导入和扩展本体头，展开核心供离线推理'))
 t=time.monotonic();ok,sg,msg=raw_validate(f);save(OUT/'shacl.txt',msg)
 save(OUT/'shacl.json',dict(conforms=ok,seconds=time.monotonic()-t,violations=len(list(sg.subjects(T,SH.ValidationResult)))))
 status['SHACL']='PASS' if ok else 'FAIL'
 print(msg[:500],flush=True)
 if 'FAIL' in status.values():raise ValueError('data/profile')
 if not shutil.which('java'):
  status['HermiT']='SKIP';return
 for name,g in [('core',core),('extension',combined),('full',f)]:
  h=infer(g,OUT/name);status['HermiT '+name]='PASS';print(name,'inferred',flush=True)
 v,audit=view(f,h);save(OUT/'relations.json',audit)
 (v-h).serialize(OUT/'path.added.ttl',format='turtle')
 ttl(v,ONT/'recipe_inferred.ttl')
 return v
if __name__=='__main__':checks({})


