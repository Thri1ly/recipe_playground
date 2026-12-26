"""Compare sound blocking strategies on the same public snapshot. No private data."""
import os
from time import perf_counter
from pathlib import Path
from tempfile import TemporaryDirectory
from rdflib import Graph
from v13.catalog import Catalog,ROOT,T
from v13 import checks

c=Catalog()
g=c.base+c.staging_overlay(Graph())+Graph().parse(ROOT/'v13/personal.ttl')
with TemporaryDirectory() as tmp:
    path=Path(tmp)/'full.nt'
    g.serialize(path,format='nt')
    assert checks.exact_roundtrip(path,g)
    h=Path(checks.owlready2.__file__).parent/'hermit'
    cp=os.pathsep.join(map(str,(h,h/'HermiT.jar')))
    original=(ROOT/'v13/Classify.java').read_text()
    src=Path(tmp)/'Classify.java'
    prior=None
    for choice in ['ANCESTOR','OPTIMAL']:
        src.write_text(original.replace('Reasoner all = new Reasoner(check);',
            'org.semanticweb.HermiT.Configuration cfg = new org.semanticweb.HermiT.Configuration(); '
            'cfg.blockingStrategyType=org.semanticweb.HermiT.Configuration.BlockingStrategyType.'+choice+
            '; Reasoner all = new Reasoner(cfg,check);'),encoding='utf8')
        start=perf_counter()
        result=checks.run('-cp',cp,str(src),path.as_uri(),*map(str,[T.FishRecipe,T.SoupRecipe,T.FishSoupRecipe]))
        print(choice, len(g), perf_counter()-start,result[-40:])
        assert result==prior or prior is None
        prior=result
