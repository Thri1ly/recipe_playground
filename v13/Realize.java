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

// Direct instances of the classes requested by checks.reason(realize=True).
// Use the complete DL-validated ontology for consistency, classification AND queries.
class Realize {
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

    public static void main(String[] args) throws Exception {
        OWLOntologyManager manager = OWLManager.createOWLOntologyManager();
        OWLOntology full = manager.loadOntology(IRI.create(args[0]));
        if (!full.getImportsDeclarations().isEmpty()) throw new IllegalArgumentException("imports");
        for (OWLEntity e : full.getSignature())
            if (e.getIRI().toString().startsWith("http://org.semanticweb.owlapi/error#"))
                throw new IllegalArgumentException("OWLAPI parse error");
        Reasoner all = new Reasoner(searchOrder(), full);
        try {
            if (!all.isConsistent()) throw new IllegalStateException("Inconsistent full ontology");
            all.classifyClasses();
            if (!all.getUnsatisfiableClasses().getEntitiesMinusBottom().isEmpty())
                throw new IllegalStateException("Unsatisfiable class");
            for (int i = 1; i < args.length; i++) {
                OWLClass kind = manager.getOWLDataFactory().getOWLClass(IRI.create(args[i]));
                if (!full.containsClassInSignature(kind.getIRI()))
                    throw new IllegalStateException("Missing target");
                Set<String> ids = new TreeSet<>();
                for (OWLNamedIndividual inst : all.getInstances(kind, true).getFlattened())
                    ids.add(inst.getIRI().toString());
                System.out.println(args[i] + "\t" + String.join("\t", ids));
            }
            System.out.println("CONSISTENT CLASSIFIED REALIZED");
        } finally { all.dispose(); }
    }
}
