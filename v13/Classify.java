import java.util.*;
import org.semanticweb.HermiT.Reasoner;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;

// The complete ontology is always checked for consistency. Only named class
// classification may omit ground assertions. See reports/perf2/README.md.
class Classify {
    static boolean local(OWLLogicalAxiom ax) {
        if (!(ax instanceof OWLSubClassOfAxiom || ax instanceof OWLEquivalentClassesAxiom ||
              ax instanceof OWLDisjointClassesAxiom || ax instanceof OWLObjectPropertyDomainAxiom ||
              ax instanceof OWLObjectPropertyRangeAxiom || ax instanceof OWLDataPropertyDomainAxiom ||
              ax instanceof OWLDataPropertyRangeAxiom || ax instanceof OWLSubObjectPropertyOfAxiom ||
              ax instanceof OWLInverseObjectPropertiesAxiom || ax instanceof OWLSubPropertyChainOfAxiom ||
              ax instanceof OWLTransitiveObjectPropertyAxiom || ax instanceof OWLAsymmetricObjectPropertyAxiom ||
              ax instanceof OWLIrreflexiveObjectPropertyAxiom)) return false;
        if (!ax.getIndividualsInSignature().isEmpty() || !ax.getAnonymousIndividuals().isEmpty()) return false;
        for (OWLClassExpression e : ax.getNestedClassExpressions())
            if (e instanceof OWLObjectOneOf || e instanceof OWLObjectHasValue) return false;
        for (OWLEntity e : ax.getSignature()) {
            if ((e instanceof OWLObjectProperty || e instanceof OWLDataProperty) && e.isTopEntity()) return false;
            if (e instanceof OWLDatatype && !e.isBuiltIn()) return false;
        }
        return true;
    }

    static Set<OWLAxiom> project(OWLOntologyManager manager, OWLOntology full) {
        if (!full.getImportsDeclarations().isEmpty()) throw new IllegalArgumentException("imports");
        Set<OWLAxiom> schema = new HashSet<>();
        for (OWLEntity e : full.getSignature()) {
            if (e.getIRI().toString().startsWith("http://org.semanticweb.owlapi/error#"))
                throw new IllegalArgumentException("OWLAPI parser error entity");
            if (e instanceof OWLDatatype && !e.isBuiltIn()) return null;
            schema.add(manager.getOWLDataFactory().getOWLDeclarationAxiom(e));
        }
        for (OWLLogicalAxiom ax : full.getLogicalAxioms()) {
            if (ax instanceof OWLClassAssertionAxiom || ax instanceof OWLObjectPropertyAssertionAxiom ||
                ax instanceof OWLDataPropertyAssertionAxiom) continue;
            if (!local(ax)) return null;
            schema.add(ax);
        }
        return schema;
    }

    public static void main(String[] args) throws Exception {
        OWLOntologyManager manager = OWLManager.createOWLOntologyManager();
        OWLOntology full = manager.loadOntology(IRI.create(args[0]));
        Set<OWLAxiom> schema = project(manager, full);
        if (schema == null) {
            System.out.println("FALLBACK");
            return;
        }
        Reasoner all = new Reasoner(full);
        try {
            if (!all.isConsistent()) throw new IllegalStateException("Inconsistent full ontology");
        } finally { all.dispose(); }
        OWLOntology reduced = manager.createOntology(schema);
        if (!reduced.getClassesInSignature().equals(full.getClassesInSignature()))
            throw new IllegalStateException("Class signature changed");
        Reasoner classes = new Reasoner(reduced);
        try {
            classes.classifyClasses();
            if (!classes.getUnsatisfiableClasses().getEntitiesMinusBottom().isEmpty())
                throw new IllegalStateException("Unsatisfiable class");
            System.out.println("CONSISTENT CLASSIFIED");
        } finally { classes.dispose(); }
    }
}
