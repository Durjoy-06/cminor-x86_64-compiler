
import sys

KEYWORDS = {"int", "void", "if", "else", "while", "for", "break", "continue", "return"}
C23_RESERVED = {
    "alignas", "alignof", "_Alignas", "_Alignof", "_Atomic", "atomic_bool",
    "atomic_char", "atomic_int", "bool", "_BitInt", "_Bool", "case", "char",
    "_Complex", "const", "constexpr", "default", "do", "double", "enum",
    "extern", "false", "_Float16", "_Float32", "_Float64", "_Float128",
    "float", "_Generic", "goto", "_Imaginary", "inline", "long", "nullptr",
    "nullptr_t", "register", "restrict", "short", "signed", "sizeof", "static",
    "static_assert", "_Static_assert", "struct", "switch", "thread_local",
    "_Thread_local", "true", "typeof", "typeof_unqual", "typedef", "union",
    "unsigned", "volatile", "wchar_t"
}

TWO_CHAR_OPS = {
    "==": "EQ", "!=": "NE", "<=": "LE", ">=": "GE",
    "&&": "AND", "||": "OR",
}
ONE_CHAR_OPS = {
    "+": "PLUS", "-": "MINUS", "*": "STAR", "/": "SLASH", "%": "PERCENT",
    "<": "LT", ">": "GT", "!": "BANG", "=": "ASSIGN",
    "(": "LPAREN", ")": "RPAREN", "{": "LBRACE", "}": "RBRACE",
    ";": "SEMI", ",": "COMMA",
}
UNSUPPORTED_MULTI_OPS = [
    "++", "--", "+=", "-=", "*=", "/=", "%=",
    "<<=", ">>=", "<<", ">>", "&&=", "||=",
    "->", "...", "##",
]
UNSUPPORTED_SINGLE_CHARS = {
    "&": "UNSUPPORTED_FEATURE: bitwise/address operator '&' is not in compulsory C Minor",
    "|": "UNSUPPORTED_FEATURE: bitwise/inclusive-OR operator '|' is not in compulsory C Minor",
    "^": "UNSUPPORTED_FEATURE: bitwise XOR operator '^' is not in compulsory C Minor",
    "~": "UNSUPPORTED_FEATURE: bitwise NOT operator '~' is not in compulsory C Minor",
    "?": "UNSUPPORTED_FEATURE: conditional operator '?' is not in compulsory C Minor",
    ":": "UNSUPPORTED_FEATURE: colon ':' is not in compulsory C Minor",
    ".": "UNSUPPORTED_FEATURE: member/dot operator '.' is not in compulsory C Minor",
}

MAX_INT32 = 2147483647

class LexError(SyntaxError):
    def __init__(self, code, msg, path="<input>", line=1, col=1):
        self.code = code
        self.path = path
        self.line = line
        self.col = col
        super().__init__(f"{code} [{path}:{line}:{col}]: {msg}")

def tokenize(src, path="<input>"):
    tokens = []
    i = 0
    n = len(src)
    line = 1
    col = 1
    at_line_start = True

    while i < n:
        ch = src[i]

        if ch == "\r":
            if i + 1 < n and src[i + 1] == "\n":
                i += 2
            else:
                i += 1
            line += 1
            col = 1
            at_line_start = True
            continue

        if ch == "\n":
            i += 1
            line += 1
            col = 1
            at_line_start = True
            continue

        if ch in (" ", "\t", "\v", "\f"):
            i += 1
            col += 1
            continue

        if ch == "\\" and i + 1 < n and (src[i + 1] == "\n" or src[i + 1] == "\r"):
            raise LexError("UNSUPPORTED_LINE_SPLICING", "Backslash line splicing is not supported", path, line, col)

        if at_line_start and (ch == "#" or (ch == "%" and i + 1 < n and src[i + 1] == ":")):
            raise LexError(
                "UNSUPPORTED_PREPROCESSING_DIRECTIVE",
                f"Preprocessing directive '{ch if ch == '#' else '%:'}' is not supported",
                path, line, col
            )

        if ch == "/" and i + 1 < n and src[i + 1] == "/":
            i += 2
            col += 2
            while i < n and src[i] not in ("\n", "\r"):
                i += 1
                col += 1
            continue

        if ch == "/" and i + 1 < n and src[i + 1] == "*":
            start_line, start_col = line, col
            i += 2
            col += 2
            closed = False
            while i < n:
                if src[i] == "*" and i + 1 < n and src[i + 1] == "/":
                    i += 2
                    col += 2
                    closed = True
                    break
                if src[i] == "\r":
                    if i + 1 < n and src[i + 1] == "\n":
                        i += 2
                    else:
                        i += 1
                    line += 1
                    col = 1
                elif src[i] == "\n":
                    i += 1
                    line += 1
                    col = 1
                else:
                    i += 1
                    col += 1
            if not closed:
                raise LexError("SYNTAX_ERROR", "Unterminated block comment", path, start_line, start_col)
            continue

        if ch == "#" or (ch == "%" and i + 1 < n and src[i + 1] == ":"):
            raise LexError(
                "UNSUPPORTED_PREPROCESSING_DIRECTIVE",
                f"Disallowed directive/preprocessor token '{ch if ch == '#' else '%:'}'",
                path, line, col
            )

        if ord(ch) >= 128:
            raise LexError("UNSUPPORTED_FEATURE", f"Unsupported non-ASCII character U+{ord(ch):04X}", path, line, col)

        if ch == '"':
            raise LexError("UNSUPPORTED_FEATURE", "String literals are not supported in C Minor", path, line, col)
        if ch == "'":
            raise LexError("UNSUPPORTED_FEATURE", "Character literals are not supported in C Minor", path, line, col)

        if ch.isalpha() or ch == "_":
            start_col = col
            j = i + 1
            while j < n and (src[j].isalnum() or src[j] == "_"):
                j += 1
            word = src[i:j]
            if word in KEYWORDS:
                kind = word.upper()
            elif word in C23_RESERVED:
                raise LexError("UNSUPPORTED_FEATURE", f"C23 reserved keyword '{word}' cannot be used as identifier", path, line, start_col)
            else:
                kind = "IDENT"
            tokens.append((kind, word, path, line, start_col))
            col += (j - i)
            i = j
            at_line_start = False
            continue

        if ch.isdigit():
            start_col = col
            j = i + 1
            while j < n and src[j].isdigit():
                j += 1
            k = j
            if k < n and src[k] == ".":
                raise LexError("UNSUPPORTED_FEATURE", "Floating-point literals are not supported in C Minor", path, line, start_col)
            if k < n and (src[k].isalpha() or src[k] == "_"):
                while k < n and (src[k].isalnum() or src[k] == "_"):
                    k += 1
                bad_lit = src[i:k]
                raise LexError("UNSUPPORTED_FEATURE", f"Unsupported or malformed integer literal '{bad_lit}'", path, line, start_col)

            lit = src[i:j]
            if len(lit) > 1 and lit[0] == "0":
                raise LexError("UNSUPPORTED_FEATURE", f"Leading-zero integer literal '{lit}' is not allowed", path, line, start_col)
            val = int(lit, 10)
            if val > MAX_INT32:
                raise LexError("UNSUPPORTED_FEATURE", f"Integer literal '{lit}' exceeds 32-bit signed max ({MAX_INT32})", path, line, start_col)

            tokens.append(("INT_LIT", lit, path, line, start_col))
            col += (j - i)
            i = j
            at_line_start = False
            continue

        matched_unsup = None
        for op in sorted(UNSUPPORTED_MULTI_OPS, key=len, reverse=True):
            if src.startswith(op, i):
                matched_unsup = op
                break
        if matched_unsup is not None:
            raise LexError("UNSUPPORTED_FEATURE", f"Unsupported operator '{matched_unsup}'", path, line, col)

        if i + 1 < n and src[i:i+2] in TWO_CHAR_OPS:
            op = src[i:i+2]
            tokens.append((TWO_CHAR_OPS[op], op, path, line, col))
            i += 2
            col += 2
            at_line_start = False
            continue

        if ch in ONE_CHAR_OPS:
            tokens.append((ONE_CHAR_OPS[ch], ch, path, line, col))
            i += 1
            col += 1
            at_line_start = False
            continue

        if ch in UNSUPPORTED_SINGLE_CHARS:
            raise LexError("UNSUPPORTED_FEATURE", UNSUPPORTED_SINGLE_CHARS[ch], path, line, col)

        raise LexError("LEXICAL_ERROR", f"Unexpected character {ch!r}", path, line, col)

    return tokens

if __name__ == "__main__":
    p = sys.argv[1]
    data = open(p, encoding="utf-8").read()
    for tok in tokenize(data, p):
        print(tok)
