package mymod;

import org.apache.commons.cli.*;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.util.DLExpressivityChecker;

import java.io.BufferedWriter;
import java.io.File;
import java.io.FileWriter;
import java.util.*;
import java.util.stream.Collectors;

/** Reports counts and DL expressivity over the ontology's imports closure. */
public class OntologyProfileCLI {

  public static void main(String[] args) throws Exception {
    Options opts = new Options();
    opts.addOption("i", "input", true, "input ontology (repeatable)");
    opts.addOption("o", "output", true, "output txt (default: stdout only)");
    CommandLine cl = new DefaultParser().parse(opts, args);

    String[] inputs = cl.getOptionValues("input");
    if (inputs == null || inputs.length == 0) {
      new HelpFormatter().printHelp(
          "java mymod.OntologyProfileCLI -i ont1.owl [-i ont2.owl] [-o profile.txt]", opts);
      System.exit(1);
    }

    List<String> lines = new ArrayList<>();
    lines.add(String.format("%-16s %10s %10s %10s %10s  %s",
        "ontology", "axioms", "logical", "classes", "objprops", "DL expressivity"));

    for (String path : inputs) {
      OWLOntologyManager man = OWLManager.createOWLOntologyManager();
      OWLOntology ont = man.loadOntologyFromOntologyDocument(new File(path));

      Set<OWLOntology> closure = ont.importsClosure().collect(Collectors.toSet());
      // Derive standard DL notation; getDescriptionLogicName() joins enum names.
      DLExpressivityChecker checker = new DLExpressivityChecker(closure);
      Set<String> constructs = new TreeSet<>();
      for (Object c : checker.getConstructs()) {
        constructs.add(((Enum<?>) c).name());
      }
      String dl = standardName(constructs);
      String raw = String.join(",", constructs);

      long axioms = closure.stream().mapToLong(OWLOntology::getAxiomCount).sum();
      long logical = closure.stream().mapToLong(OWLOntology::getLogicalAxiomCount).sum();
      long classes = closure.stream()
          .flatMap(OWLOntology::classesInSignature).distinct().count();
      long objProps = closure.stream()
          .flatMap(OWLOntology::objectPropertiesInSignature).distinct().count();

      lines.add(String.format("%-16s %10d %10d %10d %10d  %s",
          new File(path).getName(), axioms, logical, classes, objProps, dl));
      lines.add(String.format("%-16s %s", "", "constructs: " + raw));
    }

    for (String l : lines) {
      System.out.println(l);
    }

    String out = cl.getOptionValue("output");
    if (out != null) {
      try (BufferedWriter w = new BufferedWriter(new FileWriter(out))) {
        for (String l : lines) {
          w.write(l);
          w.newLine();
        }
      }
      System.out.println("Saved to " + out);
    }
  }

  /** ROLE_COMPLEX includes transitivity and therefore implies the S and R prefixes. */
  private static String standardName(Set<String> c) {
    StringBuilder sb = new StringBuilder();
    if (c.contains("ROLE_COMPLEX")) {
      sb.append("SR");
    } else if (c.contains("ROLE_TRANSITIVE")) {
      sb.append(c.contains("ROLE_HIERARCHY") ? "SH" : "S");
    } else {
      sb.append(c.contains("CONCEPT_COMPLEX_NEGATION") ? "ALC" : "AL");
      if (c.contains("ROLE_HIERARCHY")) {
        sb.append("H");
      }
    }
    if (c.contains("NOMINALS")) {
      sb.append("O");
    }
    if (c.contains("ROLE_INVERSE")) {
      sb.append("I");
    }
    if (c.contains("Q")) {
      sb.append("Q");
    } else if (c.contains("N")) {
      sb.append("N");
    } else if (c.contains("F")) {
      sb.append("F");
    }
    if (c.contains("D")) {
      sb.append("(D)");
    }
    return sb.toString();
  }
}
