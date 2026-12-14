# C Minor Compiler (x86-64 via QBE & GCC)

A compiler for the **C Minor** programming language targeting **Linux x86-64**, implemented in Python and lowering through Student IR, **QBE SSA** (`amd64_sysv`), and **GCC**.

## Pipeline

`C Minor (.cm)` -> `Lexer & Parser` -> `Semantic Analyzer (sema.py)` -> `Student IR & QBE IL (.ssa)` -> `QBE (.s)` -> `GCC (.o / executable)`

## Verification

Run `./run_tests.sh` from `~/cminor` to execute positive (`t1`–`t7`) and negative semantic (`err_*`) test cases.

## Toolchain & Environment

* **OS / Environment:** Ubuntu / WSL2 on x86-64
* **Compiler Driver & Stages:** Python 3 (`src/cminorcc.py`, `src/lexer.py`, `src/parser.py`, `src/sema.py`, `src/codegen.py`)
* **Backend & Toolchain:** `qbe` (`-t amd64_sysv`) and `gcc` (`-c`, `-no-pie`)

## Project Structure

```text
~/cminor/
├── README.md
├── run_tests.sh
├── docs/
│   ├── TECHNICAL_REPORT.md
│   ├── TECHNICAL_REPORT.html
│   ├── TECHNICAL_REPORT.pdf
│   ├── DEVELOPER_REPORT.md
│   ├── REPRODUCIBILITY_LOG.md
│   ├── TRACEABILITY_LEDGER.md
│   └── USER_GUIDE.md
├── evidence/
│   ├── err_undeclared.txt
│   └── t7/
│       ├── ast.txt
│       ├── exit_status.txt
│       ├── ir.txt
│       ├── symbols.txt
│       ├── t7
│       ├── t7.o
│       ├── t7.s
│       ├── t7.ssa
│       └── tokens.txt
├── src/
│   ├── cminorcc.py
│   ├── lexer.py
│   ├── parser.py
│   ├── sema.py
│   └── codegen.py
├── tests/
│   ├── err_*.cm / err_*.exp
│   ├── t1.cm ... t7.cm
│   ├── t1.exp ... t7.exp
│   └── extra/
│       ├── pos_01.cm ... pos_25.cm
│       └── err_extra_01.cm ... err_extra_25.cm
└── m1_smoke/
    └── suite/
```

## Build & Run Commands

### 1. Run Core Regression Suite

```bash
cd ~/cminor && ./run_tests.sh
```

### 2. Semantic Check Only (`--check`)

```bash
PYTHONPATH="$HOME/cminor/src" python3 "$HOME/cminor/src/cminorcc.py" --check "$HOME/cminor/tests/err_undeclared.cm"
echo "exit=$?"
```

### 3. Compile, Lower, Assemble, Link, and Execute

```bash
mkdir -p "$HOME/cminor/m1_smoke/suite"
PYTHONPATH="$HOME/cminor/src" python3 "$HOME/cminor/src/cminorcc.py" \
  "$HOME/cminor/tests/t5.cm" -o "$HOME/cminor/m1_smoke/suite/t5.ssa"
qbe -t amd64_sysv -o "$HOME/cminor/m1_smoke/suite/t5.s" "$HOME/cminor/m1_smoke/suite/t5.ssa"
gcc -c "$HOME/cminor/m1_smoke/suite/t5.s" -o "$HOME/cminor/m1_smoke/suite/t5.o"
gcc -no-pie "$HOME/cminor/m1_smoke/suite/t5.o" -o "$HOME/cminor/m1_smoke/suite/t5"
"$HOME/cminor/m1_smoke/suite/t5"
echo "exit=$?"
```

## Verification Summary

| Suite / Artifacts | Details | Status / Result |
| --- | --- | --- |
| Core Regression (`./run_tests.sh`) | Positive (`t1`–`t7`) and negative semantic (`err_*`) tests | 11 passed, 0 failed |
| Extended Tests (`tests/extra/`) | Additional positive (`pos_01`–`pos_25`) and negative (`err_extra_01`–`err_extra_25`) cases | 50 tests included |
| Execution Evidence (`evidence/`) | `t7/` pipeline outputs (`tokens.txt`, `ast.txt`, `symbols.txt`, `ir.txt`, `t7.ssa`, `t7.s`, `t7.o`, `t7`, `exit_status.txt`) and `err_undeclared.txt` | Captured |
| Project Documentation (`docs/`) | `TECHNICAL_REPORT.{md,html,pdf}`, `USER_GUIDE.md`, `DEVELOPER_REPORT.md`, `REPRODUCIBILITY_LOG.md`, `TRACEABILITY_LEDGER.md` | Included |
