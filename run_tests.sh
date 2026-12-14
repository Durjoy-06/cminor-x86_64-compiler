#!/usr/bin/env bash
set -euo pipefail

export PYTHONPATH="src"
pass=0
fail=0

for cm in tests/t*.cm tests/extra/pos_*.cm; do
    [ -e "$cm" ] || continue
    name="$(basename "${cm%.cm}")"
    exp_file="${cm%.cm}.exp"
    expected="$(tr -d '[:space:]' < "$exp_file")"

    ssa="/tmp/${name}_$$.ssa"
    s="/tmp/${name}_$$.s"
    o="/tmp/${name}_$$.o"
    bin="/tmp/${name}_$$"

    python3 src/cminorcc.py --emit-backend-ir "$cm" -o "$ssa"
    qbe -t amd64_sysv -o "$s" "$ssa"
    gcc -c "$s" -o "$o"
    gcc -no-pie "$o" -o "$bin"

    set +e
    "$bin"
    actual=$?
    set -e

    rm -f "$ssa" "$s" "$o" "$bin"

    if [ "$actual" -eq "$expected" ]; then
        echo "[PASS] $name -> exit=$actual (expected $expected)"
        pass=$((pass + 1))
    else
        echo "[FAIL] $name -> exit=$actual (expected $expected)"
        fail=$((fail + 1))
    fi
done

for cm in tests/err_*.cm tests/extra/err_extra_*.cm; do
    [ -e "$cm" ] || continue
    name="$(basename "${cm%.cm}")"

    set +e
    python3 src/cminorcc.py --check "$cm" >/dev/null 2>&1
    actual=$?
    set -e

    if [ "$actual" -eq 1 ]; then
        echo "[PASS] $name (expected error exit=1)"
        pass=$((pass + 1))
    else
        echo "[FAIL] $name (got exit=$actual, expected 1)"
        fail=$((fail + 1))
    fi
done

echo "Summary: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
