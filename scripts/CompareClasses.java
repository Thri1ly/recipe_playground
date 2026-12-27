import java.util.*;
import org.semanticweb.HermiT.Reasoner;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;

class CompareClasses {
    public static void main(String[] args) throws Exception {
        OWLOntologyManager manager = OWLManager.createOWLOntologyManager();
        OWLOntology full = manager.loadOntology(IRI.create(args[0]));
        OWLOntology projected = manager.createOntology(Objects.requireNonNull(Classify.project(manager, full)));
        if (!full.getClassesInSignature().equals(projected.getClassesInSignature()))
            throw new AssertionError("signature");
        Reasoner a = new Reasoner(full), b = new Reasoner(projected);
        try {
            if (!a.isConsistent() || !b.isConsistent()) throw new AssertionError("inconsistent");
            a.classifyClasses();
            b.classifyClasses();
            int supers = 0, equivalents = 0;
            for (OWLClass c : full.getClassesInSignature()) {
                Set<OWLClass> above = a.getSuperClasses(c, false).getFlattened();
                Set<OWLClass> same = a.getEquivalentClasses(c).getEntities();
                if (!above.equals(b.getSuperClasses(c, false).getFlattened()) ||
                    !same.equals(b.getEquivalentClasses(c).getEntities()))
                    throw new AssertionError("hierarchy " + c);
                supers += above.size();
                equivalents += same.size();
            }
            System.out.printf("{\"fullLogical\":%d,\"projectedLogical\":%d,\"classes\":%d," +
                "\"superClasses\":%d,\"equivalencesIncludingSelf\":%d,\"equal\":true}%n",
                full.getLogicalAxiomCount(), projected.getLogicalAxiomCount(),
                full.getClassesInSignature().size(), supers, equivalents);
        } finally { a.dispose(); b.dispose(); }
    }
}
