class Compiler:
    def __init__(self):
        self.tmp_id = 0
        self.lbl_id = 0
        self.ir_lines = []
        self.qbe_lines = []
        self.terminated = False
        self.loop_stack = []

    def fresh_tmp(self):
        self.tmp_id += 1
        return f"t{self.tmp_id}"

    def fresh_lbl(self, prefix="L"):
        self.lbl_id += 1
        return f"{prefix}_{self.lbl_id}"

    def emit_ir(self, line):
        self.ir_lines.append(line)

    def emit_qbe(self, line):
        self.qbe_lines.append(line)

    def start_block(self, lbl):
        self.emit_ir(f"@{lbl}:")
        self.emit_qbe(f"@{lbl}")
        self.terminated = False

    def emit_jmp(self, lbl):
        if not self.terminated:
            self.emit_ir(f"  jmp {lbl}")
            self.emit_qbe(f"    jmp @{lbl}")
            self.terminated = True

    def emit_ret(self, val_ir=None, val_qbe=None):
        if not self.terminated:
            if val_ir is None:
                self.emit_ir("  ret")
                self.emit_qbe("    ret")
            else:
                self.emit_ir(f"  ret {val_ir}")
                self.emit_qbe(f"    ret {val_qbe}")
            self.terminated = True

    def compile_program(self, ast):
        _, externs, _ = ast
        for ext in externs:
            if ext[0] == "FuncDef":
                self.compile_func(ext)
        return "\n".join(self.ir_lines) + ("\n" if self.ir_lines else ""), "\n".join(self.qbe_lines) + "\n"

    def compile_func(self, fn):
        _, ret_type, name, params, body, _ = fn
        ir_params = ", ".join(f"int {p}" for p in params)
        qbe_params = ", ".join(f"w %arg_{idx}" for idx, _ in enumerate(params))
        qbe_ret = "" if ret_type == "void" else "w "
        self.emit_ir(f"func {name}({ir_params}) -> {ret_type}:")
        self.emit_qbe(f"export function {qbe_ret}${name}({qbe_params}) {{")
        self.emit_qbe("@start")
        self.terminated = False
        env = {}
        for idx, p_name in enumerate(params):
            slot = f"%{p_name}_{self.fresh_tmp()}"
            env[p_name] = slot
            self.emit_qbe(f"    {slot} =l alloc4 4")
            self.emit_qbe(f"    storew %arg_{idx}, {slot}")
        self.compile_stmt(body, env)
        if ret_type == "void":
            self.emit_ret()
        else:
            self.emit_ret("0", "0")
        self.emit_qbe("}")

    def compile_stmt(self, stmt, env):
        if self.terminated:
            return
        kind = stmt[0]
        if kind == "Block":
            _, stmts, _ = stmt
            block_env = dict(env)
            for s in stmts:
                if self.terminated:
                    break
                self.compile_stmt(s, block_env)
        elif kind == "VarDecl":
            _, name, init, _ = stmt
            slot = f"%{name}_{self.fresh_tmp()}"
            env[name] = slot
            self.emit_qbe(f"    {slot} =l alloc4 4")
            if init is not None:
                val_ir, val_qbe = self.compile_expr(init, env)
                self.emit_ir(f"  {name} = {val_ir}")
                self.emit_qbe(f"    storew {val_qbe}, {slot}")
            else:
                self.emit_ir(f"  {name} = 0")
                self.emit_qbe(f"    storew 0, {slot}")
        elif kind == "EmptyStmt":
            return
        elif kind == "ExprStmt":
            _, expr, _ = stmt
            self.compile_expr(expr, env)
        elif kind == "Return":
            _, expr, _ = stmt
            if expr is None:
                self.emit_ret()
            else:
                val_ir, val_qbe = self.compile_expr(expr, env)
                self.emit_ret(val_ir, val_qbe)
        elif kind == "If":
            _, cond, then_b, else_b, _ = stmt
            l_then = self.fresh_lbl("then")
            l_else = self.fresh_lbl("else")
            l_end = self.fresh_lbl("ifend")
            target_false = l_else if else_b is not None else l_end
            c_ir, c_qbe = self.compile_expr(cond, env)
            self.emit_ir(f"  br {c_ir} ? {l_then} : {target_false}")
            self.emit_qbe(f"    jnz {c_qbe}, @{l_then}, @{target_false}")
            self.terminated = True

            self.start_block(l_then)
            self.compile_stmt(then_b, env)
            self.emit_jmp(l_end)

            if else_b is not None:
                self.start_block(l_else)
                self.compile_stmt(else_b, env)
                self.emit_jmp(l_end)

            self.start_block(l_end)
        elif kind == "While":
            _, cond, body, _ = stmt
            l_cond = self.fresh_lbl("while_cond")
            l_body = self.fresh_lbl("while_body")
            l_end = self.fresh_lbl("while_end")

            self.emit_jmp(l_cond)
            self.start_block(l_cond)
            c_ir, c_qbe = self.compile_expr(cond, env)
            self.emit_ir(f"  br {c_ir} ? {l_body} : {l_end}")
            self.emit_qbe(f"    jnz {c_qbe}, @{l_body}, @{l_end}")
            self.terminated = True

            self.start_block(l_body)
            self.loop_stack.append((l_cond, l_end))
            self.compile_stmt(body, env)
            self.loop_stack.pop()
            self.emit_jmp(l_cond)

            self.start_block(l_end)
        elif kind == "For":
            _, init, cond, step, body, _ = stmt
            l_cond = self.fresh_lbl("for_cond")
            l_body = self.fresh_lbl("for_body")
            l_step = self.fresh_lbl("for_step")
            l_end = self.fresh_lbl("for_end")

            for_env = dict(env)
            if init is not None:
                self.compile_stmt(init, for_env)

            self.emit_jmp(l_cond)
            self.start_block(l_cond)
            if cond is not None:
                c_ir, c_qbe = self.compile_expr(cond, for_env)
                self.emit_ir(f"  br {c_ir} ? {l_body} : {l_end}")
                self.emit_qbe(f"    jnz {c_qbe}, @{l_body}, @{l_end}")
                self.terminated = True
            else:
                self.emit_jmp(l_body)

            self.start_block(l_body)
            self.loop_stack.append((l_step, l_end))
            self.compile_stmt(body, for_env)
            self.loop_stack.pop()
            self.emit_jmp(l_step)

            self.start_block(l_step)
            if step is not None:
                self.compile_expr(step, for_env)
            self.emit_jmp(l_cond)

            self.start_block(l_end)
        elif kind == "Break":
            if not self.loop_stack:
                raise SyntaxError("break outside loop")
            _, l_break = self.loop_stack[-1]
            self.emit_jmp(l_break)
        elif kind == "Continue":
            if not self.loop_stack:
                raise SyntaxError("continue outside loop")
            l_cont, _ = self.loop_stack[-1]
            self.emit_jmp(l_cont)

    def compile_expr(self, expr, env):
        kind = expr[0]
        if kind == "IntLit":
            _, v, _ = expr
            return str(v), str(v)
        if kind == "Var":
            _, name, _ = expr
            slot = env[name]
            t_qbe = f"%{self.fresh_tmp()}"
            self.emit_qbe(f"    {t_qbe} =w loadw {slot}")
            return name, t_qbe
        if kind == "Assign":
            _, target, rhs, _ = expr
            if target[0] != "Var":
                raise SyntaxError("Target must be a variable")
            name = target[1]
            r_ir, r_qbe = self.compile_expr(rhs, env)
            self.emit_ir(f"  {name} = {r_ir}")
            self.emit_qbe(f"    storew {r_qbe}, {env[name]}")
            return r_ir, r_qbe
        if kind == "Call":
            _, fn_name, args, _ = expr
            arg_pairs = [self.compile_expr(a, env) for a in args]
            ir_args = ", ".join(a_ir for a_ir, _ in arg_pairs)
            qbe_args = ", ".join(f"w {a_qbe}" for _, a_qbe in arg_pairs)
            t_ir = self.fresh_tmp()
            t_qbe = f"%{self.fresh_tmp()}"
            self.emit_ir(f"  {t_ir} = call {fn_name}({ir_args})")
            self.emit_qbe(f"    {t_qbe} =w call ${fn_name}({qbe_args})")
            return t_ir, t_qbe
        if kind == "UnaryOp":
            _, op, sub, _ = expr
            s_ir, s_qbe = self.compile_expr(sub, env)
            t_ir = self.fresh_tmp()
            t_qbe = f"%{self.fresh_tmp()}"
            if op == "+":
                self.emit_ir(f"  {t_ir} = +{s_ir}")
                self.emit_qbe(f"    {t_qbe} =w add 0, {s_qbe}")
            elif op == "-":
                self.emit_ir(f"  {t_ir} = -{s_ir}")
                self.emit_qbe(f"    {t_qbe} =w sub 0, {s_qbe}")
            elif op == "!":
                self.emit_ir(f"  {t_ir} = !{s_ir}")
                self.emit_qbe(f"    {t_qbe} =w ceqw {s_qbe}, 0")
            return t_ir, t_qbe
        if kind == "BinOp":
            _, op, left, right, _ = expr
            if op == "&&":
                l_ir, l_qbe = self.compile_expr(left, env)
                res_slot = f"%sc_and_{self.fresh_tmp()}"
                l_rhs = self.fresh_lbl("and_rhs")
                l_false = self.fresh_lbl("and_false")
                l_end = self.fresh_lbl("and_end")
                t_ir = self.fresh_tmp()
                t_qbe = f"%{self.fresh_tmp()}"

                self.emit_qbe(f"    {res_slot} =l alloc4 4")
                self.emit_qbe(f"    storew 0, {res_slot}")
                self.emit_ir(f"  br {l_ir} ? {l_rhs} : {l_false}")
                self.emit_qbe(f"    jnz {l_qbe}, @{l_rhs}, @{l_false}")
                self.terminated = True

                self.start_block(l_rhs)
                r_ir, r_qbe = self.compile_expr(right, env)
                r_nz = f"%{self.fresh_tmp()}"
                self.emit_qbe(f"    {r_nz} =w cnew {r_qbe}, 0")
                self.emit_qbe(f"    storew {r_nz}, {res_slot}")
                self.emit_jmp(l_end)

                self.start_block(l_false)
                self.emit_qbe(f"    storew 0, {res_slot}")
                self.emit_jmp(l_end)

                self.start_block(l_end)
                self.emit_ir(f"  {t_ir} = {l_ir} && {r_ir}")
                self.emit_qbe(f"    {t_qbe} =w loadw {res_slot}")
                return t_ir, t_qbe

            if op == "||":
                l_ir, l_qbe = self.compile_expr(left, env)
                res_slot = f"%sc_or_{self.fresh_tmp()}"
                l_true = self.fresh_lbl("or_true")
                l_rhs = self.fresh_lbl("or_rhs")
                l_end = self.fresh_lbl("or_end")
                t_ir = self.fresh_tmp()
                t_qbe = f"%{self.fresh_tmp()}"

                self.emit_qbe(f"    {res_slot} =l alloc4 4")
                self.emit_qbe(f"    storew 1, {res_slot}")
                self.emit_ir(f"  br {l_ir} ? {l_true} : {l_rhs}")
                self.emit_qbe(f"    jnz {l_qbe}, @{l_true}, @{l_rhs}")
                self.terminated = True

                self.start_block(l_true)
                self.emit_qbe(f"    storew 1, {res_slot}")
                self.emit_jmp(l_end)

                self.start_block(l_rhs)
                r_ir, r_qbe = self.compile_expr(right, env)
                r_nz = f"%{self.fresh_tmp()}"
                self.emit_qbe(f"    {r_nz} =w cnew {r_qbe}, 0")
                self.emit_qbe(f"    storew {r_nz}, {res_slot}")
                self.emit_jmp(l_end)

                self.start_block(l_end)
                self.emit_ir(f"  {t_ir} = {l_ir} || {r_ir}")
                self.emit_qbe(f"    {t_qbe} =w loadw {res_slot}")
                return t_ir, t_qbe

            l_ir, l_qbe = self.compile_expr(left, env)
            r_ir, r_qbe = self.compile_expr(right, env)
            t_ir = self.fresh_tmp()
            t_qbe = f"%{self.fresh_tmp()}"
            self.emit_ir(f"  {t_ir} = {l_ir} {op} {r_ir}")
            qbe_op = {
                "+": "add", "-": "sub", "*": "mul", "/": "div", "%": "rem",
                "==": "ceqw", "!=": "cnew", "<": "csltw", "<=": "cslew",
                ">": "csgtw", ">=": "csgew",
            }
            if op in qbe_op:
                self.emit_qbe(f"    {t_qbe} =w {qbe_op[op]} {l_qbe}, {r_qbe}")
            return t_ir, t_qbe
        raise NotImplementedError(f"Unsupported expr: {kind}")
