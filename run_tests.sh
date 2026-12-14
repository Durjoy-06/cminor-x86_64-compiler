#!/usr/bin/env bash
set -u

ROOT="$HOME/cminor"
SRC="$ROOT/src"
TESTS="$ROOT/tests"
OUT="$ROOT/m1_smoke/suite"
mkdir -p "$OUT"

pass=0
fail=0

for cm in "$TESTS"/*.cm; do
    [[ -e "$cm" ]] || continue
    base="$(basename "$cm" .cm)"
    if [[ "$base" == err_* ]]; then
        set +e
        PYTHONPATH="$SRC" python3 "$SRC/cminorcc.py" --check "$cm" >/dev/null 2>&1
        rc=$?
        set -e
        if [[ $rc -eq 1 ]]; then
            echo "[PASS] $base (expected error exit=1)"
            pass=$((pass + 1))
        else
            echo "[FAIL] $base (expected exit=1, got exit=$rc)"
            fail=$((fail + 1))
        fi
    else
        ssa="$OUT/$base.ssa"
        asm="$OUT/$base.s"
        obj="$OUT/$base.o"
        bin="$OUT/$base"

        if PYTHONPATH="$SRC" python3 "$SRC/cminorcc.py" --emit-backend-ir "$cm" -o "$ssa" && \
           qbe -t amd64_sysv -o "$asm" "$ssa" && \
           gcc -c "$asm" -o "$obj" && \
           gcc -no-pie "$obj" -o "$bin"; then
            set +e
            "$bin"
            exit_code=$?
            set -e
            exp_file="$TESTS/$base.exp"
            if [[ -f "$exp_file" ]]; then
                expected="$(tr -d '[:space:]' < "$exp_file")"
                if [[ "$exit_code" == "$expected" ]]; then
                    echo "[PASS] $base -> exit=$exit_code (expected $expected)"
                    pass=$((pass + 1))
                else
                    echo "[FAIL] $base -> got exit=$exit_code, expected $expected"
                    fail=$((fail + 1))
                fi
            else
                echo "[PASS] $base -> exit=$exit_code"
                pass=$((pass + 1))
            fi
        else
            echo "[FAIL] $base (build error)"
            fail=$((fail + 1))
        fi
    fi
done

echo "Summary: $pass passed, $fail failed"
[[ $fail -eq 0 ]]
