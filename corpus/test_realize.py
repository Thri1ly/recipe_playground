"""Parity of the three returned direct classes with stock HermiT -I."""
import os
from pathlib import Path

import owlready2
import pytest
from rdflib import Graph, RDF, OWL

from v13 import checks
from v13.catalog import R, T, P, ROOT, extension


def test_full_instance_queries(tmp_path):
    g = Graph().parse(ROOT/"ontology/recipe_core.ttl") + extension()
    for name in ("fish", "soup", "both", "noodles"):
        g.add((P[name], RDF.type, R.Recipe))
        g.add((P[name], R.realizesDish, P[name+"Dish"]))
        if name != "soup":
            g.add((P[name], R.hasIngredientUsage, P[name+"Line"]))
            g.add((P[name+"Line"], R.refersToIngredient, P.carp))
        if name in ("soup","both"):
            g.add((P[name+"Dish"], RDF.type, T.SoupDish))
    g.add((P.carp,RDF.type,T.Fish))
    g.add((P.noodlesDish,RDF.type,T.SoupNoodles))
    nt=tmp_path/"case.nt"
    g.serialize(nt, format="nt", encoding="utf-8")
    h=Path(owlready2.__file__).parent/"hermit"
    out=checks.run("-cp",os.pathsep.join(map(str,(h,h/"HermiT.jar"))),
                   "org.semanticweb.HermiT.cli.CommandLine","-k","-U","-c","-I",nt.as_uri())
    result=checks.reason(g,realize=True)
    assert result["DL"] and result["consistent"] and result["triples"] == len(g) and result["unsatisfiable"] == []
    for kind in ("FishRecipe","SoupRecipe","FishSoupRecipe"):
        assert result[kind] == sorted(s.split(">")[0].split("<")[1] for s in out.splitlines()
            if s.startswith("Type( <") and s.endswith(f"<{T[kind]}> )"))
    assert result["FishSoupRecipe"]==[str(P.both)]
    assert result["FishRecipe"]==[str(P.fish),str(P.noodles)]
    assert result["SoupRecipe"]==[str(P.soup)]
    # Disjoint ABox assertions must still be fatal. Do not use a schema projection.
    g.add((P.carp,RDF.type,T.Beef))
    with pytest.raises(ValueError,match="Inconsistent full ontology"):
        checks.reason(g,realize=True)
    g.remove((P.carp,RDF.type,T.Beef))
    g.add((T.Fish,OWL.equivalentClass,OWL.Nothing))
    g.remove((P.carp,RDF.type,T.Fish))
    with pytest.raises(ValueError,match="Unsatisfiable class"):
        checks.reason(g,realize=True)


def test_direct_equivalents_and_strict_subclass(monkeypatch):
    g=Graph().parse(ROOT/"ontology/recipe_core.ttl")+extension()
    g.parse(data=f"""
        @prefix t: <{T}> . @prefix p: <{P}> .
        @prefix r: <{R}> . @prefix owl: <http://www.w3.org/2002/07/owl#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        p:Alias a owl:Class ; owl:equivalentClass t:FishRecipe .
        p:Special a owl:Class ; rdfs:subClassOf t:FishRecipe ;
            owl:equivalentClass [ a owl:Class ; owl:intersectionOf ( t:FishRecipe
                [ a owl:Restriction ; owl:onProperty r:realizesDish ; owl:someValuesFrom t:RiceDish ] ) ] .
        p:plain a owl:NamedIndividual, p:Alias .
        p:rice a owl:NamedIndividual, p:Alias ; r:realizesDish p:riceDish .
        p:riceDish a owl:NamedIndividual, t:RiceDish .
    """,format="turtle")
    monkeypatch.setenv("RECIPE_INFERENCE_FAST","0")
    legacy=checks.reason(g,realize=True)
    monkeypatch.setenv("RECIPE_INFERENCE_FAST","1")
    assert legacy==checks.reason(g,realize=True)
    assert str(P.plain) in legacy["FishRecipe"] and str(P.rice) not in legacy["FishRecipe"]
