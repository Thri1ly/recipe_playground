"""Sufficient conditions for conservative extensions of pinned public snapshots.
See corpus/revision/PROOF.md. A miss requests normal whole-ontology consistency.
"""
from rdflib import Graph, RDF, RDFS, OWL, Literal, URIRef
from functools import lru_cache
from rdflib.compare import to_canonical_graph
from rdflib.plugins.serializers.nt import _nt_row
import re
import pantry
from .catalog import P,R,T,digest

PIN = '5a5b5fe34f2bdba3d2ad1c4c6c4708617fa05afa0ba5446e25ed04547d9507f7'
STATIC_PINS = {
    58403: PIN,  # v1.0.0
    117525: '3c216f315afddf6f43e96558150c60e57bff0fc3a742b72d491efbb3c40d7ec1',
}
# Each individual has precisely one structural sort. Facets are optional and exclusive.
FACETS = {
    R.Recipe: {P.PersonalRecipe},
    R.Dish: {T.SoupDish,T.SoupNoodles,T.Congee,T.RiceDish,T.Custard,T.DryNoodles,
             T.Drink,T.StirFry,T.ColdDish,T.Pastry},
    R.Ingredient: {T.Fish,T.Shrimp,T.Shellfish,T.Pork,T.Beef,T.Poultry,T.Grain,T.Fruit,
                   T.Aromatic,T.Vegetable,R.CompoundIngredient},
    R.CookingStep: set(), R.IngredientUsage: set(), R.EquipmentPlan: set(),
    R.Assessment: set(), R.Unit: set(), R.Equipment: set(), R.QuantitySpecification: set(),
}
# Last flag permits a reference to a public individual with that asserted sort.
EDGES = {
    R.hasStep:(R.Recipe,R.CookingStep,False),
    R.hasIngredientUsage:(R.Recipe,R.IngredientUsage,False),
    R.realizesDish:(R.Recipe,R.Dish,False),
    R.hasEquipmentPlan:(R.Recipe,R.EquipmentPlan,False),
    R.hasQuantity:(R.IngredientUsage,R.QuantitySpecification,False),
    R.refersToIngredient:(R.IngredientUsage,R.Ingredient,True),
    R.hasUnit:(R.QuantitySpecification,R.Unit,True),
    R.requiresEquipment:(R.EquipmentPlan,R.Equipment,True),
    R.hasAssessment:(R.Ingredient,R.Assessment,False),
    P.alignedDish:(R.Dish,R.Dish,True),
    P.derivedFrom:(R.Recipe,R.Recipe,True),
    pantry.NS.alignedIngredient:(R.Ingredient,R.Ingredient,True),
}
FIELDS = {
    R.Recipe: 'sourceId ingredientListComplete listBasis plansComplete servingUnknown difficultyUnknown timeUnknown timeSource',
    R.EquipmentPlan: 'planComplete compatible prerequisite',
    R.Ingredient: 'originStatus componentListComplete componentBasis',
    R.Assessment: 'target status basis',
    R.QuantitySpecification: 'quantityKind amount lower upper description rawQuantityText missingReason',
    R.IngredientUsage: 'usageEvidence role isOptional',
    R.CookingStep: 'stepIndex stepText stepEvidence',
}
DATA = {R[k]: sort for sort, names in FIELDS.items() for k in names.split()}
for sort,names in [(R.Recipe,'sourceText sourceHash extractor titleLine sourceUrl fetchedAt personalForm formEvidence baseVersion derivation'),
                   (R.IngredientUsage,'originalTerm selectedTerm'),(R.EquipmentPlan,'equipmentEvidence fitStatus')]:
    DATA.update({P[k]:sort for k in names.split()})


D = pantry.NS


@lru_cache(maxsize=1)
def directory():
    rows = frozenset(pantry.graph())
    # No blank nodes in this reviewed directory snapshot.
    if digest("".join(sorted(map(_nt_row,rows)))) != 'f01a91cfa3fd9c40c8f1e4d3ba7364c25b8f52a9443b305046d841eb6317b590':
        return frozenset()
    return rows


def metadata(p,o):
    return p == RDFS.label or (p == RDF.type and o in {D.Entry,D.Group}) or (
        str(p).startswith(str(D)) and p not in {D.alignedIngredient})


def directory_delta(base, extra):
    # Existing objects may gain only inert labels, directory tags, and plain
    # group membership. New logical assertions are on fresh directory IDs.
    new = set()
    for t in extra:
        if t not in directory():
            return False
        s,p,o=t
        if metadata(p,o):
            continue
        if not isinstance(s,URIRef) or not s.startswith(str(D)):
            return False
        new.add(s)
        if p == RDF.type and o in {OWL.NamedIndividual,R.Ingredient,R.Assessment,*FACETS[R.Ingredient]}:
            continue
        if p in {R.originStatus,R.target,R.status,R.basis,R.componentBasis} and isinstance(o,Literal):
            continue
        if p==R.componentListComplete and isinstance(o,Literal) and o.toPython() is False:
            continue
        if p==R.hasAssessment and (o,RDF.type,R.Assessment) in extra:
            continue
        return False
    if new and any(s in new or p in new or o in new for s,p,o in base):
        return False
    for s in new:
        types={o for a,p,o in extra if s==a and p==RDF.type}-{D.Entry,OWL.NamedIndividual}
        if types!={R.Assessment} and not (R.Ingredient in types and len(types)<=2 and
                types-{R.Ingredient} <= FACETS[R.Ingredient]):
            return False
    return True


def partition(g,previous):
    fresh = {s for s in g.subjects(RDF.type,OWL.NamedIndividual)
             if isinstance(s,URIRef) and s.startswith(str(P))}
    if not fresh or any(not re.fullmatch(r"[A-Za-z0-9_]+", str(s)[len(str(P)):]) for s in fresh):
        return None,False
    private = {t for s in fresh for t in g.triples((s,None,None))}
    public = frozenset(g)-private
    if previous is None:
        static=public if len(public) in STATIC_PINS else g.static_seed()
        if len(static) not in STATIC_PINS:
            return None,False
        check=Graph()
        check+=static
        if digest(''.join(sorted(_nt_row(t) for t in to_canonical_graph(check))))!=STATIC_PINS[len(static)]:
            return None,False
    else:
        static=previous
    if not static<=public or not directory_delta(static,public-static):
        return None,False
    # A cold pass MUST check consistency on all public and private assertions.
    if not admissible(g,public,private,fresh):
        return None,False
    return static,previous is not None


def admissible(g,public,private,fresh):
    if any(s in fresh or p in fresh or o in fresh for s,p,o in public):
        return False
    roles={}
    for node in fresh:
        types=set(g.objects(node,RDF.type))-{OWL.NamedIndividual}
        sorts=types & FACETS.keys()
        if len(sorts)!=1:
            return False
        sort=roles[node]=next(iter(sorts))
        more=types-sorts
        if len(more)>1 or not more<=FACETS[sort]:
            return False
        if sort==R.Recipe:
            if not all(any(g.objects(node,p)) for p in (R.hasStep,R.hasIngredientUsage)):
                return False
        if sort==R.CookingStep and len(set(g.subjects(R.hasStep,node)))!=1:
            return False
        if sort==R.IngredientUsage:
            if len(set(g.subjects(R.hasIngredientUsage,node)))!=1:
                return False
            if any(len(set(g.objects(node,p)))!=1 for p in (R.hasQuantity,R.refersToIngredient)):
                return False
    for s,p,o in private:
        if p==RDF.type:
            continue
        if p in EDGES:
            src,dst,boundary=EDGES[p]
            if roles[s]!=src or not isinstance(o,URIRef):
                return False
            if roles.get(o)!=dst and not (boundary and (o,RDF.type,dst) in public):
                return False
        elif not isinstance(o,Literal):
            return False
        elif p==RDFS.label:
            continue
        elif DATA.get(p)!=roles[s]:
            return False
        elif p in (R.componentListComplete,R.ingredientListComplete) and o.toPython() is not False:
            return False
        elif p in (R.componentListComplete,R.componentBasis) and (s,RDF.type,R.CompoundIngredient) not in g:
            return False
    return True
