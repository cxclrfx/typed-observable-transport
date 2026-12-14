# Typed Semantic Transport of Mixed Observable Annotations in Quantum Circuit Transpilation

**cxclrfx — Independent Researcher**  
Publication version 1.1, 14 December 2026

This repository contains a vendor-neutral, reproducible study of semantic correctness for mixed observable annotations in quantum-circuit transpilation.

A single annotation may contain two semantically different target domains:

- relative references to classical measurement records;
- signed Pauli targets attached to physical qubits.

These targets cannot be transported by one untyped rule. Record references respond to measurement reindexing. Pauli targets respond to directed Clifford conjugation, induced signs, and qubit permutations. The paper formulates a typed transport contract and extends ordinary circuit equivalence to the joint semantics of the circuit–annotation pair.

## Publication

- [Paper, PDF](paper/typed-semantic-transport.pdf)
- [Paper, editable DOCX](paper/typed-semantic-transport.docx)
- [Citation metadata](CITATION.cff)
- [Standalone figures and equation renders](figures/)

The manuscript is self-contained: it includes the complete executable certificate and the exact machine-readable result in its appendices.

## Main result

The independent certificate uses only the Python standard library and imports no code from a quantum software platform.

| Verification family | Cases | Passed | Failed | Diagnostic observation |
|---|---:|---:|---:|---|
| Single-qubit Clifford round trip | 288 | 288 | 0 | Unchanged transport is wrong in 240/288 cases |
| Clifford composition law | 3,456 | 3,456 | 0 | Complete pairwise coverage of 24 Clifford elements |
| SWAP permutation round trip | 54 | 54 | 0 | Unchanged transport is wrong in 36/54 cases |
| Mixed record shift | 324 | 324 | 0 | Untyped reconstruction destroys target kind in 324/324 cases |
| Typed dependency support | 23 | 23 | 0 | Record and Pauli support remain separated |
| Composite inverse | 3,456 | 3,456 | 0 | Record shift, Clifford transport, and SWAP are jointly inverted |
| **Total** | **7,601** | **7,601** | **0** | **PASS** |

The anti-pattern counts establish that the corresponding shortcuts are mathematically unsound over the enumerated domain. They do not estimate defect prevalence in real repositories.

## Typed transport model

![Two target domains and the typed transport contract](figures/typed-domains.png)

The contract separates three coordinate systems:

1. **Measurement time:** a relative record reference changes under record reindexing.
2. **Quantum basis:** a signed Pauli axis changes under directed Clifford conjugation.
3. **Physical layout:** a Pauli qubit index changes under wire permutations.

Compilation is correct only when the pass preserves the joint semantics of the output pair `(circuit, annotations)`.

## Dual semantic oracle

![Circuit and annotation equivalence oracles](figures/dual-oracle.png)

Circuit equivalence alone is insufficient. A production check must establish both:

- equivalence of the transformed quantum circuit;
- equivalence of the transported annotations relative to the transformations actually performed.

## Reproduce the certificate

Requirements: Python 3.10 or later. No external packages are required.

```bash
python certificate/typed_observable_transport_verification.py \
  --output reproduced_result.json
```

Expected summary:

```json
{"failed": 0, "passed": 7601, "status": "PASS", "total_cases": 7601}
```

Compare the reproduced output with the archived result:

```bash
python -m json.tool reproduced_result.json > reproduced.normalized.json
python -m json.tool certificate/typed_observable_transport_result.json > archived.normalized.json
diff -u archived.normalized.json reproduced.normalized.json
```

The command should produce no difference.

## Repository structure

```text
.
├── README.md
├── CITATION.cff
├── LICENSE
├── SHA256SUMS.txt
├── paper/
│   ├── typed-semantic-transport.pdf
│   └── typed-semantic-transport.docx
├── certificate/
│   ├── typed_observable_transport_verification.py
│   └── typed_observable_transport_result.json
└── figures/
    ├── typed-domains.png
    ├── dual-oracle.png
    ├── eq01.png
    ├── eq02.png
    ├── eq03.png
    ├── eq04.png
    ├── eq05.png
    ├── eq06.png
    ├── eq07.png
    └── eq08.png
```

## Scope

The verified finite domain covers:

- all 24 single-qubit Clifford elements;
- signed single-qubit Pauli targets on the X, Y, and Z axes;
- record shifts;
- qubit permutations;
- typed dependency support;
- composition and inverse transport.

The formal contract extends naturally to Pauli strings and multi-qubit Clifford maps, but those extensions are not included in the reported count of 7,601 checks. Approximate compilation, non-Clifford transport, noisy channels, and hardware calibration records are outside the present certificate.

## Integrity

SHA-256 digests for the publication artifacts, certificate, result, and figures are recorded in [SHA256SUMS.txt](SHA256SUMS.txt).

## License

This repository is distributed under the [Research Evaluation License](LICENSE). It permits reading, citation, and execution of the unmodified verification code solely to reproduce or evaluate the reported results. Commercial use, redistribution, modification, incorporation into another work, and other uses require prior written permission from the copyright holder.

## Citation

Use the repository citation generated from [CITATION.cff](CITATION.cff). Until an archival DOI is assigned, cite version 1.1 and the repository URL.

