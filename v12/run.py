"""Rebuild graphs, reason, validate and query without modifying legacy reports."""
import subprocess,shutil,time,sys,platform,importlib.metadata as metadata
from facts import *
from score import read,write,sha,score
from knowledge import delta,sources,scenario
from equipment import equipment
from nutrition import profiles
from engine import infer,validate,view,isomorphic
from queries import query,params,compare,val,cols
from model import CLASSES
from pathlib import Path
from rdflib import SH

def save_graph(g,path):
    g.bind('x',X);g.bind('rec',R)
    path.write_text(g.serialize(format='turtle').rstrip()+'\n','utf8',newline='\n')
    actual=graph().parse(path)
    assert isomorphic(g,actual)
    return actual

def extension():
    import xml.etree.ElementTree as xml
    ext=graph().parse(V/'extension.ttl')
    paths={e.attrib['name']:V/e.attrib['uri'] for e in xml.parse(V/'catalog-v001.xml').getroot()}
    for _ in range(2):
        for p in list(ext.objects(None,OWL.imports)):
            if (p,T,OWL.Ontology) not in ext:
                ext+=graph().parse(paths[str(p)])
    assert all((p,T,OWL.Ontology) in ext for p in ext.objects(None,OWL.imports))
    ext.remove((None,OWL.imports,None))
    for x in list(ext.subjects(T,OWL.Ontology)):
        if str(x)!=str(R)[:-1]:ext.remove((x,None,None))
    return ext

def check(g,name,log,check_data=True):
    path=OUT/(name+'.ttl')
    g=save_graph(g,path)
    t=time.monotonic()
    robot=shutil.which('robot')
    jar=Path(robot).with_name('robot.jar')
    assert sha(jar)=='53cd275c8e4c0dad1fc2c1c34174876795cd7d6b6926e1444adcbb0cb3c7ab26'
    dest=OUT/(name+'-dl.txt')
    args=['java','-Xmx3g','-jar',str(jar),'validate-profile','--profile','DL','--input',str(path),'--output',str(dest)]
    res=subprocess.run(args,capture_output=True)
    info=log[name]=dict(robotExit=res.returncode,robotJar=sha(jar),stderrBytes=len(res.stderr))
    write(OUT/'checks.json',log)
    assert not res.returncode and 'in profile' in dest.read_text() and 'not in profile' not in dest.read_text().lower(),res.stderr[:500]
    if check_data:
        audit(g)
        assert not any(list(g.subjects(T,R[c])) for c in CLASSES)
        assert all(str(k) in sources for k in g.objects(None,X.citation))
        shapes=graph().parse('ontology/recipe_shapes.shacl.ttl')+graph().parse(V/'shapes.ttl')
        ok,sg,report=validate(g,shacl_graph=shapes,inference='none')
        info.update(conforms=ok,violations=len(list(sg.subjects(T,SH.ValidationResult))))
        (OUT/(name+'-shacl.txt')).write_text(report,'utf8',newline='\n')
        assert ok,report[:1400]
    print(name,'DL + validation OK',len(g),flush=True)
    h=infer(g)
    info.update(triples=len(g),consistent=True,unsat=[],reasonerExit=0,added=len(h-g),seconds=round(time.monotonic()-t,2),
                classes={c:sorted(short(x) for x in h.subjects(T,R[c])) for c in CLASSES})
    write(OUT/'checks.json',log)
    print(name,'HermiT OK',flush=True)
    if check_data:
        q,audit_rel=view(g,h)
        write(OUT/(name+'-relations.json'),audit_rel)
        return q

def run_queries(g):
    result={k:query(g,k,p) for k,p in params.items()}
    for rq in sorted((V/'queries').glob('*.rq')):
        result[rq.stem]=sorted([[val(x) for x in row] for row in g.query(rq.read_text('utf8'))])
    # Positive declarations about a whole dish are independent of direct events.
    for i,z in result['declared']:
        assert (R[i],T,R.NonVeganRecipe) in g
        for k in ['cq1a','cq1b']:
            row,=[r for r in result[k] if r[0]==i]
            row[1:4]=['N','冲突',','.join(sorted(set(filter(None,row[3].split(',')))|{z}))]
    assert len(result['cq7'])==54 and len(result['cq3b'])==216
    return result

def main():
    log={'python':platform.python_version(),'dependencies':{n:metadata.version(n) for n in ['pyshacl','rdflib','owlready2','pytest']},
         'java':subprocess.run(['java','-version'],capture_output=True).stderr.decode().splitlines()[0]}
    ext=extension()
    check(ext,'extension-flat',log,False)
    core=graph().parse('ontology/recipe_core.ttl')
    ext_only=graph().parse(V/'extension.ttl')+graph().parse('ontology/recipe_nutrition_psv.ttl')
    ext_only.remove((None,OWL.imports,None))
    for x in list(ext_only.subjects(T,OWL.Ontology)):ext_only.remove((x,None,None))
    assert isomorphic(core+ext_only,ext)
    raw=facts()
    layer,rows=delta(raw)
    save_graph(layer,OUT/'knowledge.ttl')
    base=raw+ext_only+equipment()+profiles(raw)
    b=check(base,'base',log)
    before=run_queries(b)
    write(OUT/'base.json',before)
    full=check(base+layer,'full',log)
    save_graph(full,OUT/'inferred.ttl')
    after=run_queries(full)
    write(OUT/'extended.json',after)
    write(OUT/'scenarios.json',scenario(before,rows))
    write(OUT/'ai.json',score())
    print('queries',[(k,len(a)) for k,a in after.items()])
if __name__=='__main__':main()
