import java.util.*;
import org.semanticweb.HermiT.Reasoner;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;

// Direct instances of the classes requested by checks.reason(realize=True).
// Use the complete DL-validated ontology for consistency, classification AND queries.
class Realize {
    public static void main(String[] args) throws Exception {
        OWLOntologyManager manager = OWLManager.createOWLOntologyManager();
        OWLOntology full = manager.loadOntology(IRI.create(args[0]));
        if (!full.getImportsDeclarations().isEmpty()) throw new IllegalArgumentException("imports");
        for (OWLEntity e : full.getSignature())
            if (e.getIRI().toString().startsWith("http://org.semanticweb.owlapi/error#"))
                throw new IllegalArgumentException("OWLAPI parse error");
        Reasoner all = new Reasoner(full);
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
