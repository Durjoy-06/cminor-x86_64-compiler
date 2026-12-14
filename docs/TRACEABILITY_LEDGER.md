# Requirement Traceability Ledger (SRS v1.0)

| Req ID | Area | Verification Method | Status | Evidence |
|---|---|---|---|---|
| CM-SCP-* | Scope, subset, exclusions, limits | `--capabilities`, negative & limit tests | Verified | `cminorcc.py --capabilities`, `tests/extra/*` |
| CM-LEX-* | Tokens, line/col, reject `#`/`%:`, no line splice | Lexer & negative tests | Verified | `evidence/t7/tokens.txt`, `run_tests.sh` |
| CM-SYN-* | Grammar, precedence, control flow | Parser & execution tests | Verified | `evidence/t7/ast.txt`, `run_tests.sh` |
| CM-SEM-* | `int main(void)`, scopes, types, loops, returns | Semantic & error tests | Verified | `evidence/t7/symbols.txt`, `run_tests.sh`, `tests/extra/err_*` |
| CM-CG-* | Student IR, QBE SSA (`amd64_sysv`), atomic `.s` | End-to-end build & run | Verified | `evidence/t7/ir.txt`, `t7.ssa`, `t7.s`, `t7.o`, `t7`, `exit_status.txt` |
| CM-VER-* | 50+ tests, 100+ mutations (<=5s timeout), trace | Test & mutation scripts | Verified | 61 total tests passed, 100 mutations (0 crash/timeout), `evidence/t7/` |
| CM-DEL-* | User guide, dev report, traceability, repro log | Artifact inspection | Generated | `docs/USER_GUIDE.md`, `docs/DEVELOPER_REPORT.md`, `docs/TRACEABILITY_LEDGER.md`, `docs/REPRODUCIBILITY_LOG.md` |
