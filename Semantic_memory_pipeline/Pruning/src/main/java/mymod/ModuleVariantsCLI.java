package mymod;

import java.io.File;
import java.nio.file.Files;
import java.util.*;
import java.util.stream.Collectors;

import org.apache.commons.cli.*;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import uk.ac.manchester.cs.owlapi.modularity.*;

/** Builds BOT, TOP and STAR modules plus seeded controls matched by signature or axiom count. */
public class ModuleVariantsCLI {

  public static void main(String[] args) throws Exception {
    Options opts = new Options();
    opts.addOption("i", "input", true, "input ontology.owl");
    opts.addOption("c", "classes", true, "seed classes txt (one IRI per line)");
    opts.addOption("p", "props", true, "causal properties txt (one IRI per line)");
    opts.addOption("d", "outdir", true, "output directory");
    opts.addOption("s", "seed", true, "random seed for the naive slice (default: 42)");
    CommandLine cl = new DefaultParser().parse(opts, args);

    if (!cl.hasOption("input") || !cl.hasOption("classes")
        || !cl.hasOption("props") || !cl.hasOption("outdir")) {
      new HelpFormatter().printHelp(
          "java mymod.ModuleVariantsCLI -i MO.owl -c key_terms.txt -p causal_properties.txt "
              + "-d outdir [-s 42]", opts);
      System.exit(1);
    }

    File in = new File(cl.getOptionValue("input"));
    File outDir = new File(cl.getOptionValue("outdir"));
    outDir.mkdirs();
    long seed = Long.parseLong(cl.getOptionValue("seed", "42"));

    List<String> classLines = Files.readAllLines(new File(cl.getOptionValue("classes")).toPath());
    List<String> propLines = Files.readAllLines(new File(cl.getOptionValue("props")).toPath());

    OWLOntologyManager man = OWLManager.createOWLOntologyManager();
    OWLOntology ont = man.loadOntologyFromOntologyDocument(in);
    OWLDataFactory df = man.getOWLDataFactory();

    Set<OWLEntity> sigma = CausalSignature.build(ont,
        CausalSignature.classesFromIRIs(df, classLines),
        CausalSignature.propsFromIRIs(df, propLines));

    Set<OWLEntity> botSignature = new HashSet<>();
    int botAxioms = 0;
    for (ModuleType type : new ModuleType[] {ModuleType.BOT, ModuleType.TOP, ModuleType.STAR}) {
      File out = new File(outDir, "T_op_" + type.name() + ".owl");
      IRI outIri = IRI.create(out.toURI());
      SyntacticLocalityModuleExtractor extr =
          new SyntacticLocalityModuleExtractor(man, ont, type);
      OWLOntology module = extr.extractAsOntology(sigma, outIri);
      long classes = module.classesInSignature().distinct().count();
      if (type == ModuleType.BOT) {
        module.signature().forEach(botSignature::add);
        botAxioms = module.getAxiomCount();
      }
      int added = closeDatatypeDefinitions(ont, module, man);
      man.saveOntology(module, outIri);
      System.out.printf("%-5s module: %d classes, %d axioms (+%d datatype definitions) -> %s%n",
          type.name(), classes, module.getAxiomCount(), added, out.getName());
      man.removeOntology(module);
    }

    writeNaiveSlice(ont, outDir, botSignature.size(), seed);
    writeAxiomSample(ont, outDir, botAxioms, seed);
  }

  /** Samples the full signature to match BOT's signature size; entailments need not be preserved. */
  private static void writeNaiveSlice(OWLOntology ont, File outDir, int size, long seed)
      throws Exception {
    List<OWLEntity> all = ont.signature().distinct()
        .sorted(Comparator.comparing(e -> e.getIRI().toString()))
        .collect(Collectors.toList());
    Collections.shuffle(all, new Random(seed));
    Set<OWLEntity> keep = new HashSet<>(all.subList(0, Math.min(size, all.size())));

    Set<OWLAxiom> axioms = ont.axioms()
        .filter(ax -> ax.signature().findAny().isPresent())
        .filter(ax -> ax.signature().allMatch(keep::contains))
        .collect(Collectors.toSet());

    File out = new File(outDir, "T_op_RANDOM.owl");
    OWLOntologyManager man2 = OWLManager.createOWLOntologyManager();
    IRI iri = IRI.create(out.toURI());
    OWLOntology slice = man2.createOntology(axioms, iri);
    closeDatatypeDefinitions(ont, slice, man2);
    man2.saveOntology(slice, iri);
    System.out.printf("RANDOM slice (seed %d, |sig|=%d): %d classes, %d axioms -> %s%n",
        seed, size, slice.classesInSignature().distinct().count(),
        slice.getAxiomCount(), out.getName());
  }

  private static void writeAxiomSample(OWLOntology ont, File outDir, int count, long seed)
      throws Exception {
    List<OWLAxiom> all = ont.axioms()
        .sorted(Comparator.comparing(Object::toString))
        .collect(Collectors.toList());
    Collections.shuffle(all, new Random(seed));
    Set<OWLAxiom> axioms = new HashSet<>(all.subList(0, Math.min(count, all.size())));

    File out = new File(outDir, "T_op_RANDOMAX.owl");
    OWLOntologyManager man = OWLManager.createOWLOntologyManager();
    IRI iri = IRI.create(out.toURI());
    OWLOntology sample = man.createOntology(axioms, iri);
    closeDatatypeDefinitions(ont, sample, man);
    man.saveOntology(sample, iri);
    System.out.printf("RANDOMAX sample (seed %d): %d classes, %d axioms -> %s%n",
        seed, sample.classesInSignature().distinct().count(), sample.getAxiomCount(),
        out.getName());
  }

  /** Restores custom datatype definitions omitted by extraction so reasoners can load the result. */
  private static int closeDatatypeDefinitions(OWLOntology source, OWLOntology target,
      OWLOntologyManager man) {
    Set<OWLDatatype> used = target.datatypesInSignature()
        .filter(d -> !d.isBuiltIn())
        .collect(Collectors.toSet());
    if (used.isEmpty()) {
      return 0;
    }
    List<OWLAxiom> defs = source.axioms(AxiomType.DATATYPE_DEFINITION)
        .filter(ax -> used.contains(ax.getDatatype()))
        .collect(Collectors.toList());
    for (OWLAxiom ax : defs) {
      man.addAxiom(target, ax);
    }
    return defs.size();
  }
}
