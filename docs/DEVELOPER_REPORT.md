# C Minor Compiler - Developer Report

## 1. Architecture
- `src/lexer.py`: Tokenizes C Minor source, enforces ASCII/character rules, rejects preprocessor directives and line splicing, tracks line/column positions.
- `src/parser.py`: Recursive-descent parser building a typed AST with operator precedence and statement/expression nodes.
- `src/sema.py`: Enforces `int main(void)` signature, lexical scoping, variable/function declarations, break/continue loop context, return rules, and resource limits.
- `src/codegen.py`: Emits student IR and QBE SSA (`export function ...`) including `alloc4`/`loadw`/`storew` slots, control-flow labels, loop targets, and short-circuit `&&`/`||`.
- `src/cminorcc.py`: CLI driver, atomic file writer (`tempfile.mkstemp` + `os.replace`) so failed compiles never clobber existing `.s` outputs, and subprocess invocation of `qbe -t amd64_sysv`.

## 2. Verification Summary
- Core smoke suite (`run_tests.sh`): 11/11 passed (`t1`-`t7` plus negative tests).
- Extended suite (`tests/extra`): 50/50 passed (25 positive execution tests + 25 negative semantic tests).
- Mutation/fuzz check: 100 mutated inputs executed with 5s timeout; 0 crashes, 0 timeouts.
- End-to-end stage trace saved under `evidence/t7/`.
