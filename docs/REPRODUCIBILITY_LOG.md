# Reproducibility & Integrity Log

- Project root: `~/cminor`
- Toolchain:
  - QBE: `/usr/bin/qbe [OPTIONS] {file.ssa, -}`
  - GCC: `gcc (Ubuntu 15.2.0-16ubuntu1) 15.2.0`
- Key commands:
  - Syntax & capabilities: `python3 -m py_compile src/*.py && PYTHONPATH=src python3 src/cminorcc.py --capabilities`
  - Core test suite: `./run_tests.sh`
  - Evidence trace (`t7`): `evidence/t7/` (`exit_status.txt` -> `exit=18`)
- AI / Tooling Disclosure: AI assistance was used for code generation, debugging, test script authoring, and documentation drafting; all outputs were executed and verified locally in the target environment.
