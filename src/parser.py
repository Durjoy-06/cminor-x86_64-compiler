import sys
from lexer import tokenize, LexError

class ParseError(SyntaxError):
    def __init__(self, code, msg, path="<input>", line=1, col=1):
        self.code = code
        self.path = path
        self.line = line
        self.col = col
        super().__init__(f"{code} [{path}:{line}:{col}]: {msg}")

class Parser:
    def __init__(self, tokens, path="<input>"):
        self.tokens = tokens
        self.pos = 0
        self.path = path

    def peek(self, offset=0):
        idx = self.pos + offset
        if idx < len(self.tokens):
            return self.tokens[idx]
        if self.tokens:
            last = self.tokens[-1]
            return ("EOF", "", last[2], last[3], last[4])
        return ("EOF", "", self.path, 1, 1)

    def eat(self, kind=None):
        tok = self.peek()
        if kind and tok[0] != kind:
            raise ParseError(
                "SYNTAX_ERROR",
                f"Expected {kind}, got {tok[0]} ({tok[1]!r})",
                tok[2], tok[3], tok[4]
            )
        self.pos += 1
        return tok

    def parse_program(self):
        funcs = []
        while self.peek()[0] != "EOF":
            funcs.append(self.parse_func())
        if not funcs:
            raise ParseError("SYNTAX_ERROR", "Empty translation unit: expected at least one function", self.path, 1, 1)
        start_tok = self.tokens[0]
        span = (start_tok[2], start_tok[3], start_tok[4])
        return ("Program", funcs, span)

    def parse_func(self):
        ret_tok = self.peek()
        if ret_tok[0] not in ("INT", "VOID"):
            raise ParseError(
                "SYNTAX_ERROR",
                f"Expected return type 'int' or 'void', got {ret_tok[0]} ({ret_tok[1]!r})",
                ret_tok[2], ret_tok[3], ret_tok[4]
            )
        ret_type = self.eat()[1]
        name_tok = self.eat("IDENT")
        name = name_tok[1]
        self.eat("LPAREN")
        params = []
        if self.peek()[0] == "VOID":
            self.eat("VOID")
        elif self.peek()[0] != "RPAREN":
            while True:
                self.eat("INT")
                p_tok = self.eat("IDENT")
                params.append(p_tok[1])
                if self.peek()[0] != "COMMA":
                    break
                self.eat("COMMA")
        else:
            raise ParseError(
                "UNSUPPORTED_FEATURE",
                "Zero-parameter function declarations/definitions in C Minor must use '(void)'",
                ret_tok[2], ret_tok[3], ret_tok[4]
            )
        self.eat("RPAREN")
        span = (ret_tok[2], ret_tok[3], ret_tok[4])
        if self.peek()[0] == "SEMI":
            self.eat("SEMI")
            return ("FuncDecl", ret_type, name, params, span)
        body = self.parse_block()
        return ("FuncDef", ret_type, name, params, body, span)

    def parse_block(self):
        lb = self.eat("LBRACE")
        stmts = []
        while self.peek()[0] != "RBRACE":
            if self.peek()[0] == "EOF":
                raise ParseError("SYNTAX_ERROR", "Unterminated block '{', expected '}'", lb[2], lb[3], lb[4])
            stmts.append(self.parse_block_item())
        self.eat("RBRACE")
        return ("Block", stmts, (lb[2], lb[3], lb[4]))

    def parse_block_item(self):
        if self.peek()[0] == "INT":
            return self.parse_local_decl()
        if self.peek()[0] == "VOID":
            tok = self.peek()
            raise ParseError("TYPE_ERROR", "Local variable cannot have type 'void'", tok[2], tok[3], tok[4])
        return self.parse_stmt()

    def parse_local_decl(self):
        t_tok = self.eat("INT")
        name_tok = self.eat("IDENT")
        init = None
        if self.peek()[0] == "ASSIGN":
            self.eat("ASSIGN")
            init = self.parse_expr()
        self.eat("SEMI")
        return ("VarDecl", name_tok[1], init, (t_tok[2], t_tok[3], t_tok[4]))

    def parse_for_init(self):
        if self.peek()[0] == "SEMI":
            self.eat("SEMI")
            return None
        if self.peek()[0] == "INT":
            t_tok = self.eat("INT")
            name_tok = self.eat("IDENT")
            init = None
            if self.peek()[0] == "ASSIGN":
                self.eat("ASSIGN")
                init = self.parse_expr()
            self.eat("SEMI")
            return ("VarDecl", name_tok[1], init, (t_tok[2], t_tok[3], t_tok[4]))
        if self.peek()[0] == "VOID":
            tok = self.peek()
            raise ParseError("TYPE_ERROR", "for-initializer variable cannot have type 'void'", tok[2], tok[3], tok[4])
        start = self.peek()
        expr = self.parse_expr()
        self.eat("SEMI")
        return ("ExprStmt", expr, (start[2], start[3], start[4]))

    def parse_for(self):
        f_tok = self.eat("FOR")
        self.eat("LPAREN")
        init = self.parse_for_init()
        cond = None if self.peek()[0] == "SEMI" else self.parse_expr()
        self.eat("SEMI")
        step = None if self.peek()[0] == "RPAREN" else self.parse_expr()
        self.eat("RPAREN")
        body = self.parse_stmt()
        return ("For", init, cond, step, body, (f_tok[2], f_tok[3], f_tok[4]))

    def parse_stmt(self):
        tok = self.peek()
        kind = tok[0]
        if kind in ("INT", "VOID"):
            raise ParseError(
                "SYNTAX_ERROR",
                "Declaration is not allowed directly where a statement is expected; use a block '{ ... }'",
                tok[2], tok[3], tok[4]
            )
        if kind == "SEMI":
            self.eat("SEMI")
            return ("EmptyStmt", (tok[2], tok[3], tok[4]))
        if kind == "IF":
            self.eat("IF")
            self.eat("LPAREN")
            cond = self.parse_expr()
            self.eat("RPAREN")
            then_b = self.parse_stmt()
            else_b = self.parse_stmt() if self.peek()[0] == "ELSE" and self.eat("ELSE") else None
            return ("If", cond, then_b, else_b, (tok[2], tok[3], tok[4]))
        if kind == "WHILE":
            self.eat("WHILE")
            self.eat("LPAREN")
            cond = self.parse_expr()
            self.eat("RPAREN")
            body = self.parse_stmt()
            return ("While", cond, body, (tok[2], tok[3], tok[4]))
        if kind == "FOR":
            return self.parse_for()
        if kind == "BREAK":
            self.eat("BREAK")
            self.eat("SEMI")
            return ("Break", (tok[2], tok[3], tok[4]))
        if kind == "CONTINUE":
            self.eat("CONTINUE")
            self.eat("SEMI")
            return ("Continue", (tok[2], tok[3], tok[4]))
        if kind == "RETURN":
            self.eat("RETURN")
            expr = None if self.peek()[0] == "SEMI" else self.parse_expr()
            self.eat("SEMI")
            return ("Return", expr, (tok[2], tok[3], tok[4]))
        if kind == "LBRACE":
            return self.parse_block()
        expr = self.parse_expr()
        self.eat("SEMI")
        return ("ExprStmt", expr, (tok[2], tok[3], tok[4]))

    def parse_expr(self):
        return self.parse_assign()

    def parse_assign(self):
        expr = self.parse_or()
        if self.peek()[0] == "ASSIGN":
            eq_tok = self.eat("ASSIGN")
            val = self.parse_assign()
            span = expr[-1] if isinstance(expr[-1], tuple) else (eq_tok[2], eq_tok[3], eq_tok[4])
            return ("Assign", expr, val, span)
        return expr

    def parse_or(self):
        node = self.parse_and()
        while self.peek()[0] == "OR":
            op_tok = self.eat()
            op = op_tok[1]
            span = node[-1] if isinstance(node[-1], tuple) else (op_tok[2], op_tok[3], op_tok[4])
            node = ("BinOp", op, node, self.parse_and(), span)
        return node

    def parse_and(self):
        node = self.parse_eq()
        while self.peek()[0] == "AND":
            op_tok = self.eat()
            op = op_tok[1]
            span = node[-1] if isinstance(node[-1], tuple) else (op_tok[2], op_tok[3], op_tok[4])
            node = ("BinOp", op, node, self.parse_eq(), span)
        return node

    def parse_eq(self):
        node = self.parse_rel()
        while self.peek()[0] in ("EQ", "NE"):
            op_tok = self.eat()
            op = op_tok[1]
            span = node[-1] if isinstance(node[-1], tuple) else (op_tok[2], op_tok[3], op_tok[4])
            node = ("BinOp", op, node, self.parse_rel(), span)
        return node

    def parse_rel(self):
        node = self.parse_add()
        while self.peek()[0] in ("LT", "LE", "GT", "GE"):
            op_tok = self.eat()
            op = op_tok[1]
            span = node[-1] if isinstance(node[-1], tuple) else (op_tok[2], op_tok[3], op_tok[4])
            node = ("BinOp", op, node, self.parse_add(), span)
        return node

    def parse_add(self):
        node = self.parse_mul()
        while self.peek()[0] in ("PLUS", "MINUS"):
            op_tok = self.eat()
            op = op_tok[1]
            span = node[-1] if isinstance(node[-1], tuple) else (op_tok[2], op_tok[3], op_tok[4])
            node = ("BinOp", op, node, self.parse_mul(), span)
        return node

    def parse_mul(self):
        node = self.parse_unary()
        while self.peek()[0] in ("STAR", "SLASH", "PERCENT"):
            op_tok = self.eat()
            op = op_tok[1]
            span = node[-1] if isinstance(node[-1], tuple) else (op_tok[2], op_tok[3], op_tok[4])
            node = ("BinOp", op, node, self.parse_unary(), span)
        return node

    def parse_unary(self):
        tok = self.peek()
        if tok[0] in ("MINUS", "BANG", "PLUS"):
            self.eat()
            op = tok[1]
            return ("UnaryOp", op, self.parse_unary(), (tok[2], tok[3], tok[4]))
        return self.parse_primary()

    def parse_primary(self):
        tok = self.peek()
        if tok[0] == "INT_LIT":
            self.eat()
            return ("IntLit", int(tok[1]), (tok[2], tok[3], tok[4]))
        if tok[0] == "IDENT":
            self.eat()
            name = tok[1]
            if self.peek()[0] == "LPAREN":
                self.eat("LPAREN")
                args = []
                if self.peek()[0] != "RPAREN":
                    while True:
                        args.append(self.parse_expr())
                        if self.peek()[0] != "COMMA":
                            break
                        self.eat("COMMA")
                self.eat("RPAREN")
                return ("Call", name, args, (tok[2], tok[3], tok[4]))
            return ("Var", name, (tok[2], tok[3], tok[4]))
        if tok[0] == "LPAREN":
            self.eat("LPAREN")
            expr = self.parse_expr()
            self.eat("RPAREN")
            return expr
        raise ParseError(
            "SYNTAX_ERROR",
            f"Unexpected token {tok[0]} ({tok[1]!r})",
            tok[2], tok[3], tok[4]
        )

if __name__ == "__main__":
    p = sys.argv[1]
    src = open(p, encoding="utf-8").read()
    print(Parser(tokenize(src, p), p).parse_program())
