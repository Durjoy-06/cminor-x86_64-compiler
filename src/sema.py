class SemanticError(Exception):
    def __init__(self, code, msg, path="<input>", line=1, col=1):
        self.code = code
        self.path = path
        self.line = line
        self.col = col
        super().__init__(f"{code} [{path}:{line}:{col}]: {msg}")

class LimitError(SemanticError):
    def __init__(self, msg, path="<input>", line=1, col=1):
        super().__init__("LIMIT_ERROR", msg, path, line, col)

class Analyzer:
    MAX_BLOCK_NESTING = 32
    MAX_EXPR_NESTING = 32
    MAX_FUNCTIONS = 64
    MAX_PARAMS = 6
    MAX_LOCALS_PER_BLOCK = 128

    def __init__(self, path="<input>"):
        self.path = path
        self.funcs = {}
        self.symbols = []

    def _span(self, node):
        if isinstance(node, tuple) and len(node) > 0 and isinstance(node[-1], tuple) and len(node[-1]) == 3:
            return node[-1]
        return (self.path, 1, 1)

    def _record_sym(self, name, kind, sym_type, scope_desc, span, extra=""):
        self.symbols.append({
            "name": name,
            "kind": kind,
            "type": sym_type,
            "scope": scope_desc,
            "loc": f"{span[0]}:{span[1]}:{span[2]}",
            "extra": extra,
        })

    def analyze_program(self, ast):
        _, externs, prog_span = ast
        func_defs = []

        for ext in externs:
            kind = ext[0]
            if kind == "FuncDecl":
                _, ret_type, name, params, span = ext
            elif kind == "FuncDef":
                _, ret_type, name, params, _, span = ext
            else:
                raise SemanticError("SYNTAX_ERROR", f"Unexpected external construct '{kind}'", *self._span(ext))

            if len(params) > self.MAX_PARAMS:
                raise LimitError(
                    f"Function '{name}' has {len(params)} parameters (max allowed is {self.MAX_PARAMS})",
                    *span
                )
            seen_params = set()
            for p in params:
                if p in seen_params:
                    raise SemanticError("NAME_ERROR", f"Duplicate parameter '{p}' in function '{name}'", *span)
                seen_params.add(p)

            if name in self.funcs:
                prev_ret, prev_argc, prev_span, prev_has_def = self.funcs[name]
                if prev_ret != ret_type or prev_argc != len(params):
                    raise SemanticError(
                        "TYPE_ERROR",
                        f"Incompatible declaration/definition for function '{name}' (previous at {prev_span[1]}:{prev_span[2]})",
                        *span
                    )
                if kind == "FuncDef":
                    if prev_has_def:
                        raise SemanticError("NAME_ERROR", f"Duplicate definition of function '{name}'", *span)
                    self.funcs[name] = (ret_type, len(params), span, True)
                    func_defs.append(ext)
            else:
                has_def = (kind == "FuncDef")
                self.funcs[name] = (ret_type, len(params), span, has_def)
                self._record_sym(
                    name,
                    "function",
                    f"{ret_type}({', '.join(['int']*len(params)) if params else 'void'})",
                    "file",
                    span,
                    "defined" if has_def else "prototype",
                )
                if has_def:
                    func_defs.append(ext)

        if len(func_defs) > self.MAX_FUNCTIONS:
            raise LimitError(f"Too many function definitions ({len(func_defs)} > {self.MAX_FUNCTIONS})", *prog_span)

        for fname, (fret, fargc, fspan, has_def) in self.funcs.items():
            if not has_def:
                raise SemanticError("NAME_ERROR", f"Declared function '{fname}' has no definition in translation unit", *fspan)

        if "main" not in self.funcs:
            raise SemanticError("NAME_ERROR", "Missing required 'main' function", *prog_span)
        main_ret, main_argc, main_span, _ = self.funcs["main"]
        if main_ret != "int" or main_argc != 0:
            raise SemanticError("TYPE_ERROR", "'main' must have signature 'int main(void)'", *main_span)

        for fn in func_defs:
            _, ret_type, name, params, body, fspan = fn
            scopes = [set(params)]
            for idx, p in enumerate(params):
                self._record_sym(p, "param", "int", f"func:{name}:arg{idx}", fspan, f"in {name}")

            if ret_type == "int":
                _, body_stmts, _ = body
                if not body_stmts or body_stmts[-1][0] != "Return" or body_stmts[-1][1] is None:
                    raise SemanticError(
                        "RETURN_ERROR",
                        f"Function '{name}' returning 'int' must have an explicit 'return <expr>;' as its last top-level block item",
                        *self._span(body_stmts[-1] if body_stmts else body)
                    )

            self.check_stmt(body, scopes, in_loop=False, ret_type=ret_type, block_depth=1, scope_prefix=f"func:{name}")

    def check_stmt(self, stmt, scopes, in_loop, ret_type, block_depth, scope_prefix):
        if block_depth > self.MAX_BLOCK_NESTING:
            raise LimitError(f"Block nesting exceeds limit ({self.MAX_BLOCK_NESTING})", *self._span(stmt))
        kind = stmt[0]
        if kind == "Block":
            _, stmts, span = stmt
            scopes.append(set())
            local_count = 0
            b_scope = f"{scope_prefix}:b{block_depth}_{span[1]}"
            for s in stmts:
                if s[0] == "VarDecl":
                    local_count += 1
                    if local_count > self.MAX_LOCALS_PER_BLOCK:
                        raise LimitError(
                            f"Too many local declarations in single block ({local_count} > {self.MAX_LOCALS_PER_BLOCK})",
                            *self._span(s)
                        )
                self.check_stmt(s, scopes, in_loop, ret_type, block_depth + 1, b_scope)
            scopes.pop()
        elif kind == "VarDecl":
            _, name, init, span = stmt
            if name in scopes[-1]:
                raise SemanticError("NAME_ERROR", f"Duplicate variable '{name}' in same scope", *span)
            if init is not None:
                val_type, _ = self.check_expr(init, scopes, depth=0)
                if val_type == "void":
                    raise SemanticError("TYPE_ERROR", "Cannot initialize variable with void expression", *span)
            scopes[-1].add(name)
            self._record_sym(name, "local", "int", scope_prefix, span)
        elif kind == "EmptyStmt":
            return
        elif kind == "ExprStmt":
            _, expr, _ = stmt
            self.check_expr(expr, scopes, depth=0)
        elif kind == "Return":
            _, expr, span = stmt
            if ret_type == "void":
                if expr is not None:
                    raise SemanticError("RETURN_ERROR", "Void function cannot return a value", *span)
            else:
                if expr is None:
                    raise SemanticError("RETURN_ERROR", "Non-void function must return a value", *span)
                val_type, _ = self.check_expr(expr, scopes, depth=0)
                if val_type == "void":
                    raise SemanticError("RETURN_ERROR", "Cannot return void expression from non-void function", *span)
        elif kind == "If":
            _, cond, then_b, else_b, span = stmt
            ctype, _ = self.check_expr(cond, scopes, depth=0)
            if ctype == "void":
                raise SemanticError("TYPE_ERROR", "Condition expression cannot have type 'void'", *span)
            self.check_stmt(then_b, scopes, in_loop, ret_type, block_depth + 1, f"{scope_prefix}:then")
            if else_b is not None:
                self.check_stmt(else_b, scopes, in_loop, ret_type, block_depth + 1, f"{scope_prefix}:else")
        elif kind == "While":
            _, cond, body, span = stmt
            ctype, _ = self.check_expr(cond, scopes, depth=0)
            if ctype == "void":
                raise SemanticError("TYPE_ERROR", "Loop condition cannot have type 'void'", *span)
            self.check_stmt(body, scopes, True, ret_type, block_depth + 1, f"{scope_prefix}:while")
        elif kind == "For":
            _, init, cond, step, body, span = stmt
            scopes.append(set())
            f_scope = f"{scope_prefix}:for_{span[1]}"
            if init is not None:
                self.check_stmt(init, scopes, in_loop, ret_type, block_depth + 1, f_scope)
            if cond is not None:
                ctype, _ = self.check_expr(cond, scopes, depth=0)
                if ctype == "void":
                    raise SemanticError("TYPE_ERROR", "Loop condition cannot have type 'void'", *span)
            if step is not None:
                self.check_expr(step, scopes, depth=0)
            self.check_stmt(body, scopes, True, ret_type, block_depth + 1, f_scope)
            scopes.pop()
        elif kind in ("Break", "Continue"):
            if not in_loop:
                raise SemanticError("CONTROL_FLOW_ERROR", f"'{kind.lower()}' statement outside loop", *self._span(stmt))

    def is_declared(self, name, scopes):
        return any(name in s for s in reversed(scopes))

    def check_expr(self, expr, scopes, depth):
        if depth > self.MAX_EXPR_NESTING:
            raise LimitError(f"Expression nesting exceeds limit ({self.MAX_EXPR_NESTING})", *self._span(expr))
        kind = expr[0]
        if kind == "IntLit":
            return ("int", False)
        if kind == "Var":
            _, name, span = expr
            if not self.is_declared(name, scopes):
                raise SemanticError("NAME_ERROR", f"Undeclared variable '{name}'", *span)
            return ("int", True)
        if kind == "Assign":
            _, target, rhs, span = expr
            if target[0] == "Call":
                raise SemanticError("TYPE_ERROR", "Cannot assign to a function call result", *span)
            t_type, t_lval = self.check_expr(target, scopes, depth + 1)
            r_type, _ = self.check_expr(rhs, scopes, depth + 1)
            if not t_lval or t_type != "int":
                raise SemanticError("TYPE_ERROR", "Left-hand side of '=' must be a modifiable int identifier", *span)
            if r_type == "void":
                raise SemanticError("TYPE_ERROR", "Cannot assign void expression", *span)
            return ("int", False)
        if kind == "Call":
            _, fn_name, args, span = expr
            if fn_name not in self.funcs:
                raise SemanticError("CALL_ERROR", f"Call to undeclared function '{fn_name}'", *span)
            fn_ret_type, expected_argc, _, _ = self.funcs[fn_name]
            if len(args) > self.MAX_PARAMS:
                raise LimitError(f"Call to '{fn_name}' exceeds {self.MAX_PARAMS} arguments", *span)
            if len(args) != expected_argc:
                raise SemanticError(
                    "CALL_ERROR",
                    f"Function '{fn_name}' expects {expected_argc} argument(s), got {len(args)}",
                    *span
                )
            for a in args:
                a_type, _ = self.check_expr(a, scopes, depth + 1)
                if a_type == "void":
                    raise SemanticError("CALL_ERROR", "Cannot pass void expression as argument", *span)
            return (fn_ret_type, False)
        if kind == "UnaryOp":
            _, _, sub, span = expr
            s_type, _ = self.check_expr(sub, scopes, depth + 1)
            if s_type == "void":
                raise SemanticError("TYPE_ERROR", "Unary operator cannot take void operand", *span)
            return ("int", False)
        if kind == "BinOp":
            _, _, left, right, span = expr
            l_type, _ = self.check_expr(left, scopes, depth + 1)
            r_type, _ = self.check_expr(right, scopes, depth + 1)
            if l_type == "void" or r_type == "void":
                raise SemanticError("TYPE_ERROR", "Binary operator cannot take void operand", *span)
            return ("int", False)
        raise SemanticError("SYNTAX_ERROR", f"Unsupported expression node '{kind}'", *self._span(expr))

    def format_symbols(self):
        lines = ["NAME\tKIND\tTYPE\tSCOPE\tLOC\tINFO"]
        for s in self.symbols:
            lines.append(f"{s['name']}\t{s['kind']}\t{s['type']}\t{s['scope']}\t{s['loc']}\t{s['extra']}")
        return "\n".join(lines)
