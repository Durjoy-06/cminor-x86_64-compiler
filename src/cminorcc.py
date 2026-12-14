import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from lexer import tokenize, LexError
from parser import Parser, ParseError
from sema import Analyzer, SemanticError, LimitError
from codegen import Compiler

COMPILER_VERSION = "1.0.0"
MAX_INPUT_BYTES = 65536
MAX_TOKENS = 8000
MAX_LINE_LENGTH = 4096

class CommandMisuseError(Exception):
    pass

class BackendFailureError(Exception):
    def __init__(self, msg, path="<input>"):
        self.path = path
        super().__init__(f"BACKEND_ERROR [{path}]: {msg}")

def get_qbe_version():
    qbe_bin = shutil.which("qbe")
    if not qbe_bin:
        return None
    for flag in ("-h", "--help", "-v"):
        try:
            out = subprocess.run([qbe_bin, flag], capture_output=True, text=True, timeout=5)
            txt = (out.stdout or out.stderr or "").strip()
            if txt and "invalid option" not in txt.lower():
                return txt.splitlines()[0]
        except Exception:
            pass
    return "qbe (installed)"

def print_capabilities():
    qbe_ver = get_qbe_version()
    gcc_bin = shutil.which("gcc")
    print(f"cminorcc version: {COMPILER_VERSION}")
    print("language: C Minor (SRS v1.0 compulsory subset; not ISO C23)")
    print("target: Linux x86-64; System V AMD64 ABI; ELF")
    print("selected_backend: qbe")
    print(f"qbe_backend: {'available (' + qbe_ver + ')' if qbe_ver else 'not installed in current environment'}")
    print(f"assembler_linker: {'gcc (' + gcc_bin + ')' if gcc_bin else 'not found'}")
    print("preprocessing: disabled (# and %: directives and line-splicing rejected; no cpp/gcc -E)")
    print("excluded_from_baseline: char, bool, unsigned, float/double, pointers, arrays, structs, globals, hex/oct/bin/float literals, ++/--/compound-assign/bitwise/shifts/?:/comma-op, do-while/switch/goto")
    print(f"limits: max_input_bytes={MAX_INPUT_BYTES} (min 32768), max_tokens={MAX_TOKENS} (min 4000), max_line_length={MAX_LINE_LENGTH} (min 2048), max_block_nesting={Analyzer.MAX_BLOCK_NESTING} (min 16), max_expr_nesting={Analyzer.MAX_EXPR_NESTING} (min 16), max_functions={Analyzer.MAX_FUNCTIONS} (min 32), max_params={Analyzer.MAX_PARAMS}, max_locals_per_block={Analyzer.MAX_LOCALS_PER_BLOCK} (min 64)")
    print("optional_extensions: none enabled in baseline")

def atomic_write_text(dest_path, content):
    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent and not os.path.isdir(parent):
        raise OSError(f"Destination directory does not exist: {parent}")
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_cminor_", dir=parent or ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(tmp_path, dest_path)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise

def main(argv=None):
    ap = argparse.ArgumentParser(prog="cminorcc", add_help=True)
    ap.add_argument("input", nargs="?")
    ap.add_argument("-o", "--output", default=None)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--dump-tokens", action="store_true")
    ap.add_argument("--dump-ast", action="store_true")
    ap.add_argument("--dump-symbols", action="store_true")
    ap.add_argument("--dump-ir", action="store_true")
    ap.add_argument("--emit-backend-ir", action="store_true")
    ap.add_argument("--capabilities", action="store_true")
    ap.add_argument("--version", action="store_true")
    ap.add_argument("--backend", default="qbe")

    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 2

    try:
        if args.version:
            print(f"cminorcc {COMPILER_VERSION}")
            return 0
        if args.capabilities:
            print_capabilities()
            return 0

        if not args.input:
            raise CommandMisuseError("Missing required input source file (.cm or .c)")

        if args.backend != "qbe":
            raise CommandMisuseError(f"Unsupported backend '{args.backend}'; only 'qbe' is supported")

        mode_flags = [
            args.check,
            args.dump_tokens,
            args.dump_ast,
            args.dump_symbols,
            args.dump_ir,
            args.emit_backend_ir,
        ]
        if sum(1 for m in mode_flags if m) > 1:
            raise CommandMisuseError("Options --check, --dump-*, and --emit-backend-ir are mutually exclusive")

        in_path = args.input
        ext = os.path.splitext(in_path)[1].lower()
        if ext not in (".cm", ".c"):
            raise CommandMisuseError(f"Input file '{in_path}' must have .cm or .c extension")

        if not os.path.isfile(in_path):
            raise IOError(f"IO_ERROR [{in_path}]: Input file not found")

        try:
            with open(in_path, "rb") as fb:
                raw_bytes = fb.read()
            if len(raw_bytes) > MAX_INPUT_BYTES:
                raise LimitError(f"Input size {len(raw_bytes)} bytes exceeds limit ({MAX_INPUT_BYTES})", in_path, 1, 1)
            src = raw_bytes.decode("utf-8")
        except (UnicodeDecodeError, OSError) as e:
            raise IOError(f"IO_ERROR [{in_path}]: {e}")

        for idx, line_str in enumerate(src.splitlines(), start=1):
            if len(line_str) > MAX_LINE_LENGTH:
                raise LimitError(f"Line {idx} length {len(line_str)} exceeds limit ({MAX_LINE_LENGTH})", in_path, idx, 1)

        tokens = tokenize(src, in_path)
        if len(tokens) > MAX_TOKENS:
            raise LimitError(f"Token count {len(tokens)} exceeds limit ({MAX_TOKENS})", in_path, 1, 1)

        if args.dump_tokens:
            for t in tokens:
                print(f"{t[2]}:{t[3]}:{t[4]}\t{t[0]}\t{t[1]!r}")
            return 0

        ast = Parser(tokens, in_path).parse_program()
        if args.dump_ast:
            print(ast)
            return 0

        analyzer = Analyzer(in_path)
        analyzer.analyze_program(ast)

        if args.dump_symbols:
            print(analyzer.format_symbols())
            return 0

        if args.check:
            return 0

        ir_out, qbe_out = Compiler().compile_program(ast)

        if args.dump_ir:
            print(ir_out, end="")
            return 0

        if args.emit_backend_ir:
            if args.output:
                atomic_write_text(args.output, qbe_out)
            else:
                print(qbe_out, end="")
            return 0

        out_s = args.output if args.output else (os.path.splitext(in_path)[0] + ".s")
        qbe_bin = shutil.which("qbe")
        if not qbe_bin:
            raise BackendFailureError("'qbe' executable not found in PATH", in_path)

        with tempfile.TemporaryDirectory(prefix="cminor_qbe_") as tmpdir:
            ssa_path = os.path.join(tmpdir, "prog.ssa")
            s_tmp_path = os.path.join(tmpdir, "prog.s")
            with open(ssa_path, "w", encoding="utf-8") as f_ssa:
                f_ssa.write(qbe_out)
            proc = subprocess.run(
                [qbe_bin, "-t", "amd64_sysv", "-o", s_tmp_path, ssa_path],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if proc.returncode != 0 or not os.path.isfile(s_tmp_path):
                err_msg = (proc.stderr or proc.stdout or "qbe failed").strip()
                raise BackendFailureError(f"qbe -t amd64_sysv exited with {proc.returncode}: {err_msg}", in_path)
            with open(s_tmp_path, "r", encoding="utf-8") as f_s:
                asm_content = f_s.read()
            atomic_write_text(out_s, asm_content)

        return 0

    except CommandMisuseError as e:
        print(f"COMMAND_ERROR: {e}", file=sys.stderr)
        return 2
    except LimitError as e:
        print(f"LIMIT_ERROR [{e.path}:{e.line}:{e.col}]: {e}", file=sys.stderr)
        return 1
    except (LexError, ParseError, SemanticError) as e:
        print(f"{e}", file=sys.stderr)
        return 1
    except BackendFailureError as e:
        print(f"{e}", file=sys.stderr)
        return 1
    except IOError as e:
        print(f"{e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"INTERNAL_ERROR: {e}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
