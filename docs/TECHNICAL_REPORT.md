COMPILER ENGINEERING & VERIFICATION
C Minor Compiler Technical Report
Architecture, Language Features, Project Layout, Build Commands, and Regression Verification on Linux x86-64

1. Executive Summary
This report documents the design, implementation, and verification of a compiler for the C Minor programming language targeting Linux x86-64. The compiler translates C Minor source files (.cm) into native executable binaries through a structured pipeline consisting of lexical analysis, parsing, semantic checking, intermediate representation (Student IR and QBE SSA), and native code generation and linking via QBE and GCC.
The automated regression suite (run_tests.sh) validates both positive execution tests (t1 - t7) and negative semantic error tests (err_*), achieving 11 passed, 0 failed (100% pass rate), alongside extended and mutation verification.

2. Compiler Architecture & Pipeline
The toolchain is orchestrated by src/cminorcc.py and follows a six-stage lowering pipeline:
C Minor Source (.cm) -> Lexer & Parser -> Semantic Analyzer (sema.py) -> Student IR & QBE IL (.ssa) -> QBE (amd64_sysv .s) -> GCC (.o / Executable)

[TABLE_ARCH]

3. Implemented Language Features
3.1 Functions, Recursion, and Calling Convention
Supports int and void function return types and requires int main(void) as the program entry point.
Supports direct and recursive function calls as well as multi-argument calls lowered according to the System V AMD64 ABI (%edi, %esi, etc.).

3.2 Scoping and Variable Declarations
Supports block-scoped local variable declarations with optional initializers.
Rejects duplicate declarations within the same lexical scope and catches references to undeclared variables.

3.3 Control Flow and Loop Constructs
Supports if / else conditional branching, while loops, and for loops, including nested loops.
Supports break and continue statements lowered to loop exit and loop continuation/step labels respectively.

3.4 Expressions and Short-Circuit Evaluation
Supports arithmetic operators (+, -, *, /, %), relational/equality comparisons (==, !=, <, <=, >, >=), unary operators (-, !), and variable assignment.
Implements short-circuit evaluation for logical && and || in codegen.py so the right-hand operand is skipped when the result is already determined by the left operand (preventing unintended evaluation or division by zero).

3.5 Semantic Validation & Error Exit Status
Returns a non-zero exit status (1) when --check or compilation encounters invalid semantics, including undeclared identifiers, duplicate parameters, returning values from void functions, or using break / continue outside a loop.

4. Project Directory Tree
~/cminor/
├── README.md
├── run_tests.sh
├── docs/
│   ├── TECHNICAL_REPORT.md
│   └── TECHNICAL_REPORT.pdf
├── evidence/
│   ├── err_undeclared.txt
│   └── t7/
├── src/
│   ├── cminorcc.py
│   ├── lexer.py
│   ├── parser.py
│   ├── sema.py
│   └── codegen.py
├── tests/
│   ├── err_break_outside.cm
│   ├── err_dup_param.cm
│   ├── err_undeclared.cm
│   ├── err_void_ret.cm
│   ├── t1.cm ... t7.cm
│   └── t1.exp ... t7.exp
└── m1_smoke/
    └── suite/
        └── t1.ssa, t1.s, t1.o, t1 ... (generated artifacts for t1..t7)

5. Exact Build & Test Commands
5.1 Run the Full Regression Suite
chmod +x ~/cminor/run_tests.sh
~/cminor/run_tests.sh

5.2 Semantic Check Only (--check)
PYTHONPATH="$HOME/cminor/src" python3 "$HOME/cminor/src/cminorcc.py" --check "$HOME/cminor/tests/err_undeclared.cm"
echo "exit=$?"

5.3 Compile, Lower, Assemble, Link, and Run a Single Program (t5.cm)
mkdir -p "$HOME/cminor/m1_smoke/suite"
PYTHONPATH="$HOME/cminor/src" python3 "$HOME/cminor/src/cminorcc.py" "$HOME/cminor/tests/t5.cm" -o "$HOME/cminor/m1_smoke/suite/t5.ssa"
qbe -t amd64_sysv -o "$HOME/cminor/m1_smoke/suite/t5.s" "$HOME/cminor/m1_smoke/suite/t5.ssa"
gcc -c "$HOME/cminor/m1_smoke/suite/t5.s" -o "$HOME/cminor/m1_smoke/suite/t5.o"
gcc -no-pie "$HOME/cminor/m1_smoke/suite/t5.o" -o "$HOME/cminor/m1_smoke/suite/t5"
"$HOME/cminor/m1_smoke/suite/t5"
echo "exit=$?"

5.4 Inspect Generated QBE IL (.ssa) and Assembly (.s)
cat "$HOME/cminor/m1_smoke/suite/t5.ssa"
cat "$HOME/cminor/m1_smoke/suite/t5.s"

6. Test Suite & Verification Results
Regression tests live in ~/cminor/tests and are executed via ~/cminor/run_tests.sh, writing build and runtime artifacts under ~/cminor/m1_smoke/suite. Negative tests (err_*.cm) are checked with cminorcc.py --check for exit code 1, while positive tests (t1.cm - t7.cm) are compiled via cminorcc.py -> qbe -> gcc and compared against .exp exit codes.

[TABLE_TESTS]

Summary: 11 passed, 0 failed (100% pass rate).

7. Conclusion
The C Minor compiler successfully lowers valid C Minor programs to native Linux x86-64 binaries via QBE SSA and GCC while catching invalid constructs during semantic analysis. All 11 automated tests in run_tests.sh pass consistently.
