# C Minor Compiler (cminorcc) - User Guide (SRS v1.0)

## 1. Overview
`cminorcc` compiles C Minor source files (`.cm` or `.c`) for Linux x86-64 (System V AMD64 ABI, ELF) via QBE SSA (`qbe -t amd64_sysv`) and GCC (`gcc`).

## 2. CLI Options and Exit Codes
- `cminorcc <file.cm|.c>`: Emits x86-64 assembly to `<file>.s` (or `-o <path>`).
- `--check`: Runs lexing, parsing, semantic analysis, and limit checks without codegen.
- `--dump-tokens`, `--dump-ast`, `--dump-symbols`, `--dump-ir`, `--emit-backend-ir`: Stage inspection outputs.
- `--capabilities`, `--version`, `--help`: Toolchain metadata and help.
- Exit codes: `0` = success, `1` = lex/parse/semantic/limit/backend/IO error, `2` = CLI misuse.

## 3. Language Subset & Limits
- Compulsory subset only: `int` and `void` types, `int main(void)` entry point, local variables, `if/else`, `while`, `for`, `break`, `continue`, `return`, arithmetic/relational/logical operators (`&&`, `||` short-circuit).
- Excluded baseline features: preprocessor directives (`#`, `%:`), line-splicing (`\` before newline), `char`/`bool`/`unsigned`/`float`/`double`, pointers/arrays/structs/globals, hex/octal/binary/float literals, `++`/`--`/compound assignment/bitwise/shifts/ternary/comma, `do-while`/`switch`/`goto`.
- Limits: input size <= 65536 bytes, tokens <= 8000, line length <= 4096 chars, block nesting <= 32, expression nesting <= 32, functions <= 64, locals per block <= 128.

## 4. Environment
- OS/Arch: Linux x86-64 (WSL2 / Ubuntu)
- Backend: `/usr/bin/qbe [OPTIONS] {file.ssa, -}`
- Assembler/Linker: `gcc (Ubuntu 15.2.0-16ubuntu1) 15.2.0`
