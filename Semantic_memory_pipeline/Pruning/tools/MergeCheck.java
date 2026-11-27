import java.io.File;
import java.nio.file.Files;
import java.util.*;
import java.util.stream.Collectors;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.model.parameters.Imports;
import org.semanticweb.owlapi.io.FileDocumentSource;
import uk.ac.manchester.cs.owlapi.modularity.*;
import mymod.CausalSignature;

/**
 * Checks the merged ontology against its sources.
 *
 * 1. Compares the logical axioms of MO.owl, annotations removed, with those of
 *    the union of SOMA, OCRA and a given copy of DUL.
 * 2. Extracts the BOT module of that union for the signature built from
 *    config/key_terms.txt and config/causal_properties.txt, and compares its
 *    logical axioms with those of T_op.owl.
 *
 * Usage, from Semantic_memory_pipeline/Pruning:
 *
 *   java -cp "<jar>;tools" MergeCheck <Pruning dir> <DUL to compare> <label> <DUL 3.34 file>
 *
 * SOMA is loaded with its DUL import resolved to <DUL 3.34 file> and OCRA with
 * its import resolved to ontologies/DUL.owl, so that the parser types their
 * properties; only the axioms each source states itself enter the union.
 */
public class MergeCheck {
  static OWLOntology loadNoImports(OWLOntologyManager m, String path) throws Exception {
    OWLOntologyLoaderConfiguration c = new OWLOntologyLoaderConfiguration()
        .setMissingImportHandlingStrategy(MissingImportHandlingStrategy.SILENT)
        .addIgnoredImport(IRI.create("http://www.ease-crc.org/ont/DUL.owl"))
        .addIgnoredImport(IRI.create("http://www.ontologydesignpatterns.org/ont/dul/DUL.owl"));
    return m.loadOntologyFromOntologyDocument(new FileDocumentSource(new File(path)), c);
  }
  static OWLOntology loadWithDul(String path, String importIri, String dulDoc) throws Exception {
    OWLOntologyManager mm = OWLManager.createOWLOntologyManager();
    mm.getIRIMappers().add(new org.semanticweb.owlapi.util.SimpleIRIMapper(IRI.create(importIri), IRI.create(new File(dulDoc))));
    return mm.loadOntologyFromOntologyDocument(new File(path));
  }
  static Set<OWLAxiom> logical(OWLOntology o) {
    return o.logicalAxioms(Imports.EXCLUDED).map(a -> (OWLAxiom) a.getAxiomWithoutAnnotations()).collect(Collectors.toSet());
  }
  static String sf(OWLAxiom a) { return a.toString().replaceAll("<http[^>]*[#/]([^>#/]*)>", "$1"); }
  static void diff(String label, Set<OWLAxiom> a, Set<OWLAxiom> b, int show) {
    Set<OWLAxiom> onlyA = new HashSet<>(a); onlyA.removeAll(b);
    Set<OWLAxiom> onlyB = new HashSet<>(b); onlyB.removeAll(a);
    System.out.println("== " + label + ": |A|=" + a.size() + " |B|=" + b.size() + "  only in A=" + onlyA.size() + "  only in B=" + onlyB.size());
    onlyA.stream().map(MergeCheck::sf).sorted().limit(show).forEach(s -> System.out.println("   only in A: " + s));
    onlyB.stream().map(MergeCheck::sf).sorted().limit(show).forEach(s -> System.out.println("   only in B: " + s));
  }
  public static void main(String[] args) throws Exception {
    if (args.length != 4) {
      System.err.println("Usage: MergeCheck <Pruning dir> <DUL to compare> <label> <DUL 3.34 file>");
      System.exit(2);
    }
    File base = new File(args[0]);
    String dulPath = args[1], tag = args[2];
    OWLOntologyManager m = OWLManager.createOWLOntologyManager();
    OWLOntology mo = loadNoImports(m, new File(base, "ontologies/MO.owl").getPath());
    OWLOntology soma = loadWithDul(new File(base, "ontologies/SOMA.owl.rdf").getPath(), "http://www.ease-crc.org/ont/DUL.owl", args[3]);
    OWLOntology ocra = loadWithDul(new File(base, "ontologies/ocra.owl.xml").getPath(), "http://www.ontologydesignpatterns.org/ont/dul/DUL.owl", new File(base, "ontologies/DUL.owl").getPath());
    OWLOntology dul = loadNoImports(m, dulPath);
    OWLOntology top = loadNoImports(m, new File(base, "ontologies/T_op.owl").getPath());
    Set<OWLAxiom> union = new HashSet<>();
    union.addAll(logical(soma)); union.addAll(logical(ocra)); union.addAll(logical(dul));
    diff("MO.owl (A) vs SOMA + " + tag + " + OCRA (B), logical axioms without annotations", logical(mo), union, 40);
    OWLOntologyManager m2 = OWLManager.createOWLOntologyManager();
    OWLOntology u = m2.createOntology(IRI.create("urn:union"));
    for (OWLOntology o : List.of(soma, ocra, dul)) m2.addAxioms(u, o.axioms());
    List<String> cls = new ArrayList<>(Files.readAllLines(new File(base, "config/key_terms.txt").toPath()));
    List<String> prs = new ArrayList<>(Files.readAllLines(new File(base, "config/causal_properties.txt").toPath()));
    cls.removeIf(String::isBlank); prs.removeIf(String::isBlank);
    OWLDataFactory df = m2.getOWLDataFactory();
    Set<OWLEntity> sigU = CausalSignature.build(u, CausalSignature.classesFromIRIs(df, cls), CausalSignature.propsFromIRIs(df, prs));
    Set<OWLEntity> sigMO = CausalSignature.build(mo, CausalSignature.classesFromIRIs(df, cls), CausalSignature.propsFromIRIs(df, prs));
    System.out.println("== Signature: |MO|=" + sigMO.size() + " |union|=" + sigU.size() + " equal=" + sigMO.equals(sigU));
    SyntacticLocalityModuleExtractor ex = new SyntacticLocalityModuleExtractor(m2, u, ModuleType.BOT);
    Set<OWLAxiom> modU = ex.extract(sigU).stream().filter(OWLAxiom::isLogicalAxiom)
        .map(a -> (OWLAxiom) a.getAxiomWithoutAnnotations()).collect(Collectors.toSet());
    diff("T_op.owl (A) vs BOT module of the union (B), logical axioms", logical(top), modU, 40);
  }
}
