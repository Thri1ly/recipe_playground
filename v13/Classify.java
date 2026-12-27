import java.util.*;
import org.semanticweb.HermiT.Reasoner;
import org.semanticweb.HermiT.Configuration;
import org.semanticweb.HermiT.model.AtomicDataRange;
import org.semanticweb.HermiT.model.AtomicNegationDataRange;
import org.semanticweb.HermiT.model.ConstantEnumeration;
import org.semanticweb.HermiT.monitor.TableauMonitorAdapter;
import org.semanticweb.HermiT.tableau.GroundDisjunction;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;

// Full consistency except for the explicitly certified conservative extension
// in corpus/revision/PROOF.md. Realization always uses the whole ABox.
class Classify {
    // Source-file mode compiles each entry point in isolation. Keep this small
    // search heuristic identical in both. Never add/assert a fact, prune a
    // branch, or choose a class on behalf of the reasoner. For A or x != true
    // try the literal branch first. HermiT still tests it and can backtrack.
    static Configuration searchOrder() {
        Configuration config = new Configuration();
        config.useDisjunctionLearning = true;
        config.monitor = new TableauMonitorAdapter() {
            public void groundDisjunctionDerived(GroundDisjunction g) {
                if (g.getNumberOfDisjuncts() != 2 ||
                    !(g.getDLPredicate(1) instanceof AtomicNegationDataRange)) return;
                AtomicDataRange data = ((AtomicNegationDataRange) g.getDLPredicate(1)).getNegatedDataRange();
                if (!(data instanceof ConstantEnumeration)) return;
                ConstantEnumeration literal = (ConstantEnumeration) data;
                if (literal.getNumberOfConstants() == 1 &&
                        Boolean.TRUE.equals(literal.getConstant(0).getDataValue()))
                    g.getGroundDisjunctionHeader().increaseNumberOfBacktrackings(0);
            }
        };
        return config;
    }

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
        return true;
    }

    static Set<OWLAxiom> project(OWLOntologyManager manager, OWLOntology full) {
        if (!full.getImportsDeclarations().isEmpty()) throw new IllegalArgumentException("imports");
        Set<OWLAxiom> schema = new HashSet<>();
        for (OWLEntity e : full.getSignature()) {
            if (e.getIRI().toString().startsWith("http://org.semanticweb.owlapi/error#"))
                throw new IllegalArgumentException("OWLAPI parser error entity");
            // Include restrictions nested in assertions, which bypass local() below.
            if ((e instanceof OWLObjectProperty || e instanceof OWLDataProperty) && e.isTopEntity()) return null;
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
        OWLOntology reduced = manager.createOntology(schema);
        if (!reduced.getClassesInSignature().equals(full.getClassesInSignature()))
            throw new IllegalStateException("Class signature changed");
        Reasoner classes = new Reasoner(reduced);
        boolean extension = args.length == 2 && args[1].equals("--guarded-extension");
        OWLOntology check = full;
        if (extension) {
            // Only permitted after the exact S + delta recognizer in extension_guard.py.
            Set<OWLAxiom> local = new HashSet<>(schema);
            for (OWLLogicalAxiom ax : full.getLogicalAxioms()) {
                for (OWLNamedIndividual i : ax.getIndividualsInSignature()) {
                    String id = i.getIRI().toString();
                    if (id.startsWith("http://example.org/ontology/recipe/personal#") ||
                        id.startsWith("http://example.org/ontology/recipe/pantry#")) {
                        local.add(ax);
                        break;
                    }
                }
            }
            check = manager.createOntology(local);
        }
        Reasoner all = new Reasoner(searchOrder(), check);
        try {
            if (!all.isConsistent()) throw new IllegalStateException("Inconsistent full ontology");
            classes.classifyClasses();
            if (!classes.getUnsatisfiableClasses().getEntitiesMinusBottom().isEmpty())
                throw new IllegalStateException("Unsatisfiable class");
            if (args.length == 1 || extension) {
                System.out.println(extension ? "CONSISTENT CLASSIFIED EXTENSION" : "CONSISTENT CLASSIFIED");
                return;
            }
            // OWLAPI directness is relative to named classes. Ask the full reasoner
            // for all instances, subtract only STRICT named subclasses, and leave
            // equivalents in the same node. Anonymous restrictions stay in the TBox.
            Map<OWLClass,Set<OWLNamedIndividual>> cache = new HashMap<>();
            for (int i = 1; i < args.length; i++) {
                OWLClass kind = manager.getOWLDataFactory().getOWLClass(IRI.create(args[i]));
                if (!full.containsClassInSignature(kind.getIRI()))
                    throw new IllegalStateException("Missing target");
                Set<OWLNamedIndividual> direct = new HashSet<>(cache.computeIfAbsent(kind,
                    c -> all.getInstances(c, false).getFlattened()));
                for (OWLClass sub : classes.getSubClasses(kind, false).getFlattened()) {
                    if (!sub.isOWLNothing())
                        direct.removeAll(cache.computeIfAbsent(sub, c -> all.getInstances(c, false).getFlattened()));
                }
                Set<String> ids = new TreeSet<>();
                for (OWLNamedIndividual inst : direct) ids.add(inst.getIRI().toString());
                System.out.println(args[i] + "\t" + String.join("\t", ids));
            }
            System.out.println("CONSISTENT CLASSIFIED REALIZED");
        } finally { all.dispose(); classes.dispose(); }
    }
}
