# C Minor Compiler (x86-64 via QBE & GCC)

## Pipeline
`C Minor (.cm)` -> `Lexer & Parser` -> `Semantic Analyzer (sema.py)` -> `Student IR & QBE IL (.ssa)` -> `QBE (.s)` -> `GCC (.o / executable)`

## Verification
Run `./run_tests.sh` from `~/cminor` to execute positive (`t1`–`t7`) and negative semantic (`err_*`) test cases.
