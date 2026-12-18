"""Parser Motion Script (recursive descent, precedence climbing)."""

from __future__ import annotations

from . import ast_nodes as A
from .errors import ParseError
from .lexer import Token

# Prioritas operator biner: angka kecil = ikat lebih lemah
BINARY_PREC = {
    "or": 1, "||": 1,
    "and": 2, "&&": 2,
    "??": 3,
    "==": 4, "!=": 4, "<": 4, "<=": 4, ">": 4, ">=": 4,
    "|": 5,
    "^": 6,
    "&": 7,
    "..": 8,
    "<<": 9, ">>": 9,
    "+": 10, "-": 10,
    "*": 11, "/": 11, "%": 11,
    "**": 13,
    "|>": 0.5,
}

ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "%="}

# nama tipe yang bisa dipakai sebagai pola (v1.1)
TYPENAME_TOKENS = {
    "angka": "angka", "number": "angka", "num": "angka",
    "teks": "teks", "text": "teks", "string": "teks", "str": "teks",
    "daftar": "daftar", "list": "daftar", "array": "daftar",
    "objek": "objek", "object": "objek", "dict": "objek", "map": "objek",
    "kosong": "kosong", "null": "kosong", "nil": "kosong",
    "logika": "logika", "bool": "logika", "boolean": "logika",
    "fungsi": "fungsi", "function": "fungsi", "fn": "fungsi",
    "enum": "enum",
}


class Parser:
    def __init__(self, tokens: list[Token], source: str = "", filename: str = "<script>"):
        # buang NEWLINE di awal & rapatkan berulang
        cleaned: list[Token] = []
        for t in tokens:
            if t.type == "NEWLINE":
                if not cleaned or cleaned[-1].type in ("NEWLINE", "{"):
                    continue
                if cleaned[-1].type in (";",):
                    continue
            if t.type == ";":
                if not cleaned or cleaned[-1].type in ("NEWLINE", "{"):
                    continue
                cleaned.append(Token("NEWLINE", "\n", t.line, t.col))
                continue
            cleaned.append(t)
        self.tokens = cleaned
        self.pos = 0
        self.src = source
        self.filename = filename

    # -- utilitas -------------------------------------------------------
    @property
    def cur(self) -> Token:
        return self.tokens[self.pos]

    def next(self) -> Token:
        t = self.tokens[self.pos]
        if t.type != "EOF":
            self.pos += 1
        return t

    def check(self, type_: str, value=None) -> bool:
        t = self.cur
        if t.type != type_:
            return False
        return value is None or t.value == value

    def check_op(self, *ops: str) -> bool:
        return self.cur.type == "OP" and self.cur.value in ops

    def match(self, type_: str, value=None) -> Token | None:
        if self.check(type_, value):
            return self.next()
        return None

    def match_op(self, *ops: str) -> Token | None:
        if self.cur.type == "OP" and self.cur.value in ops:
            return self.next()
        return None

    def error(self, msg: str, tok: Token | None = None) -> ParseError:
        t = tok or self.cur
        err = ParseError(msg, t.line, t.col)
        return err.with_source(self.filename, self.src)

    def expect(self, type_: str, value=None, what: str | None = None) -> Token:
        if self.check(type_, value):
            return self.next()
        got = "akhir file" if self.cur.type == "EOF" else repr(self.cur.value)
        want = what or (value if value is not None else type_)
        raise self.error(f"diharapkan {want}, tetapi menemukan {got}")

    def expect_op(self, op: str) -> Token:
        if self.check_op(op):
            return self.next()
        got = "akhir file" if self.cur.type == "EOF" else repr(self.cur.value)
        raise self.error(f"diharapkan '{op}', tetapi menemukan {got}")

    def skip_newlines(self) -> None:
        while self.check("NEWLINE"):
            self.next()

    # -- program --------------------------------------------------------
    def parse(self) -> A.Program:
        body: list[A.Node] = []
        self.skip_newlines()
        while not self.check("EOF"):
            body.append(self.statement())
            self.skip_newlines()
        return A.Program(body)

    def statement(self) -> A.Node:
        t = self.cur
        tt = t.type
        if tt == "LET":
            return self.let_stmt()
        if tt == "CONST":
            return self.let_stmt(is_const=True)
        if tt == "FN":
            return self.fn_decl()
        if tt == "IF":
            return self.if_stmt()
        if tt == "WHILE":
            return self.while_stmt()
        if tt == "FOR":
            return self.for_stmt()
        if tt == "LOOP":
            return self.loop_stmt()
        if tt == "BREAK":
            self.next()
            return A.BreakStmt(t.line, t.col)
        if tt == "CONTINUE":
            self.next()
            return A.ContinueStmt(t.line, t.col)
        if tt == "RETURN":
            self.next()
            expr = None
            if not self.check("NEWLINE") and not self.check("EOF") and not self.check_op("}"):
                expr = self.expression()
            return A.ReturnStmt(expr, t.line, t.col)
        if tt == "IMPORT":
            return self.import_stmt()
        if tt == "STRUCT":
            return self.struct_decl()
        if tt == "TRY":
            return self.try_stmt()
        if tt == "THROW":
            self.next()
            e = self.expression()
            return A.ThrowStmt(e, t.line, t.col)
        if tt == "WAIT":
            self.next()
            e = self.expression()
            return A.WaitStmt(e, t.line, t.col)
        if tt == "SPAWN":
            self.next()
            e = self.expression()
            return A.WaitStmt(e, t.line, t.col)
        # -- v1.1 ------------------------------------------------------
        if tt == "MATCH":
            return self.match_stmt()
        if tt == "ENUM":
            return self.enum_decl()
        if tt == "PARALEL" or tt == "SERI":
            self.next()
            body = self.block()
            if tt == "PARALEL":
                return A.ParallelStmt(body, t.line, t.col)
            return A.SerialStmt(body, t.line, t.col)
        if tt == "SEMUA":
            self.next()
            body = self.block()
            return A.ParallelStmt(body, t.line, t.col)
        if tt == "OP" and t.value == "{":
            return self.block()
        return self.expr_or_assign()

    def let_stmt(self, is_const: bool = False) -> A.LetStmt:
        t = self.next()  # let / const
        mutable = False
        if self.match("MUT"):
            mutable = True
        name_tok = self.expect("IDENT", what="nama variabel")
        type_hint = None
        if self.match_op(":"):
            type_hint = self.type_name()
        if self.match_op("="):
            expr = self.expression()
        else:
            if type_hint is None:
                raise self.error(f"variabel '{name_tok.value}' butuh nilai awal (= ...)")
            expr = A.Literal(None, name_tok.line, name_tok.col)
        return A.LetStmt(name_tok.value, expr, mutable=mutable or is_const, const=is_const,
                         type_hint=type_hint, line=t.line, col=t.col)

    def type_name(self) -> str:
        tok = self.cur
        if tok.type not in ("IDENT", "NEW"):
            raise self.error("diharapkan nama tipe")
        self.next()
        name = str(tok.value)
        while self.check_op("[") :
            self.next()
            self.expect_op("]")
            name += "[]"
        return name

    def fn_decl(self) -> A.FnDecl:
        t = self.next()  # fn
        name_tok = self.expect("IDENT", what="nama fungsi")
        self.expect_op("(")
        params: list[tuple[str, str | None, A.Node | None]] = []
        while not self.check_op(")"):
            pname = self.expect("IDENT", what="nama parameter")
            ptype = None
            default = None
            if self.match_op(":"):
                ptype = self.type_name()
            if self.match_op("="):
                default = self.expression()
            params.append((pname.value, ptype, default))
            if not self.match_op(","):
                break
        self.expect_op(")")
        ret_type = None
        if self.match_op("->") and not self.check_op("{"):
            # `-> tipe` hanya bila diikuti nama tipe, bukan badan ekspresi
            if self.cur.type in ("IDENT", "NEW"):
                ret_type = self.type_name()
        if self.check_op("=>"):
            self.next()
            expr_start = self.cur
            expr = self.expression()
            body = A.Block([A.ReturnStmt(expr, expr_start.line, expr_start.col)],
                           expr_start.line, expr_start.col)
        else:
            body = self.block()
        return A.FnDecl(name_tok.value, params, body, ret_type, t.line, t.col)

    def if_stmt(self) -> A.IfStmt:
        t = self.next()
        cond = self.expression()
        then = self.block()
        elifs: list[tuple[A.Node, A.Block]] = []
        other = None
        while True:
            save = self.pos
            self.skip_newlines()
            if self.check("ELIF"):
                self.next()
                c = self.expression()
                b = self.block()
                elifs.append((c, b))
                continue
            if self.check("ELSE"):
                self.next()
                if self.check("IF"):  # else if
                    self.next()
                    c = self.expression()
                    b = self.block()
                    elifs.append((c, b))
                    continue
                other = self.block()
                break
            self.pos = save
            break
        return A.IfStmt(cond, then, elifs, other, t.line, t.col)

    def while_stmt(self) -> A.WhileStmt:
        t = self.next()
        cond = self.expression()
        body = self.block()
        return A.WhileStmt(cond, body, t.line, t.col)

    def for_stmt(self) -> A.ForStmt:
        t = self.next()
        var_tok = self.expect("IDENT", what="nama variabel loop")
        if self.check("IDENT") and self.cur.value == "in":
            self.next()
        else:
            self.expect("IN")
        iterable = self.expression()
        body = self.block()
        return A.ForStmt(var_tok.value, iterable, body, t.line, t.col)

    def loop_stmt(self) -> A.LoopStmt:
        t = self.next()
        body = self.block()
        return A.LoopStmt(body, t.line, t.col)

    def import_stmt(self) -> A.ImportStmt:
        t = self.next()
        parts: list[str] = []
        tok = self.expect("IDENT", what="nama modul")
        parts.append(tok.value)
        while self.match_op("."):
            parts.append(self.expect("IDENT", what="nama modul").value)
        alias = None
        if self.check("AS"):
            self.next()
            alias = self.expect("IDENT", what="nama alias").value
        return A.ImportStmt(".".join(parts), alias, t.line, t.col)

    def struct_decl(self) -> A.StructDecl:
        t = self.next()
        name = self.expect("IDENT", what="nama struct").value
        self.expect_op("{")
        fields: list[tuple[str, str | None]] = []
        self.skip_newlines()
        while not self.check_op("}"):
            fname = self.expect("IDENT", what="nama field").value
            ftype = None
            if self.match_op(":"):
                ftype = self.type_name()
            fields.append((fname, ftype))
            self.match_op(",")
            self.skip_newlines()
        self.expect_op("}")
        return A.StructDecl(name, fields, t.line, t.col)

    def try_stmt(self) -> A.TryStmt:
        t = self.next()
        body = self.block()
        self.skip_newlines()
        err_name = None
        if self.check("CATCH"):
            self.next()
            if self.check_op("("):
                self.next()
                if self.match("IDENT"):
                    err_name = self.tokens[self.pos - 1].value
                self.expect_op(")")
            elif self.match("IDENT"):
                err_name = self.tokens[self.pos - 1].value
        else:
            raise self.error("blok try harus diikuti catch")
        handler = self.block()
        return A.TryStmt(body, err_name, handler, t.line, t.col)

    # -- v1.1: match / pola / enum --------------------------------------
    def match_stmt(self) -> A.MatchStmt:
        t = self.next()  # match
        subject = self.expression()
        self.skip_newlines()
        if self.check_op(":"):
            self.next()
            self.skip_newlines()
        if not self.check_op("{"):
            raise self.error("blok match harus dibuka dengan '{'")
        self.next()
        arms: list[A.MatchArm] = []
        self.skip_newlines()
        while not self.check_op("}"):
            if self.check("EOF"):
                raise self.error("blok match '{' tidak ditutup")
            arms.append(self.match_arm())
            self.skip_newlines()
        self.expect_op("}")
        if not arms:
            raise self.error("match butuh minimal satu cabang")
        return A.MatchStmt(subject, arms, t.line, t.col)

    def match_arm(self) -> A.MatchArm:
        tok = self.cur
        if self.check("CASE"):
            self.next()
        elif self.check("DEFAULT"):
            self.next()
            pat = A.PatWild(tok.line, tok.col)
            body = self.block()
            return A.MatchArm(pat, None, body, tok.line, tok.col)
        pat = self.pattern()
        guard = None
        if self.check("IF"):
            self.next()
            guard = self.expression()
        expr_value = None
        if self.check_op("->") or self.check_op("=>"):
            self.next()
            if self.check_op("{"):
                body = self.block()
            else:
                expr_start = self.cur
                expr_value = self.expression()
                body = A.Block([], expr_start.line, expr_start.col)
        else:
            if self.match_op(":"):
                self.skip_newlines()
            body = self.block()
        return A.MatchArm(pat, guard, body, expr_value, tok.line, tok.col)

    def pattern(self) -> A.Node:
        first = self.pattern_single()
        if not self.check_op("|"):
            return first
        options = [first]
        while self.match_op("|"):
            options.append(self.pattern_single())
        return A.PatOr(options, first.line, first.col)

    def pattern_single(self) -> A.Node:
        t = self.cur
        # wildcard
        if t.type == "IDENT" and t.value == "_":
            self.next()
            return A.PatWild(t.line, t.col)
        # literal angka
        if t.type == "NUMBER":
            self.next()
            value = t.value
            if self.check_op(".."):
                self.next()
                end = self.expect("NUMBER", what="angka batas pola")
                return A.PatRange(A.Literal(value, t.line, t.col),
                                  A.Literal(end.value, end.line, end.col), t.line, t.col)
            return A.PatLiteral(value, t.line, t.col)
        # literal teks
        if t.type == "STRING":
            self.next()
            return A.PatLiteral(t.value, t.line, t.col)
        if t.type == "TRUE":
            self.next()
            return A.PatLiteral(True, t.line, t.col)
        if t.type == "FALSE":
            self.next()
            return A.PatLiteral(False, t.line, t.col)
        if t.type == "NULL":
            self.next()
            return A.PatLiteral(None, t.line, t.col)
        # unary minus untuk angka negatif
        if t.type == "OP" and t.value == "-":
            self.next()
            num = self.expect("NUMBER", what="angka setelah '-'")
            return A.PatLiteral(-num.value, t.line, t.col)
        # daftar
        if t.type == "OP" and t.value == "[":
            return self.pattern_list()
        # objek
        if t.type == "OP" and t.value == "{":
            return self.pattern_object()
        # nama: tipe, enum, atau binding
        if t.type == "IDENT":
            self.next()
            name = str(t.value)
            if self.check_op("."):
                self.next()
                variant = self.expect("IDENT", what="nama varian enum")
                pats: list[A.Node] = []
                if self.match_op("("):
                    while not self.check_op(")"):
                        pats.append(self.pattern())
                        if not self.match_op(","):
                            break
                        self.skip_newlines()
                    self.expect_op(")")
                return A.PatEnum(name, str(variant.value), pats, t.line, t.col)
            low = name.lower()
            if low in TYPENAME_TOKENS:
                return A.PatType(TYPENAME_TOKENS[low], t.line, t.col)
            if name in ("true", "false"):
                return A.PatLiteral(name == "true", t.line, t.col)
            return A.PatBind(name, t.line, t.col)
        raise self.error(f"pola tidak dikenali: {t.value!r}")

    def pattern_list(self) -> A.PatList:
        t = self.expect_op("[")
        items: list[A.Node] = []
        rest: A.Node | None = None
        rest_mid = False
        self.skip_newlines()
        while not self.check_op("]"):
            if self.check_op(".."):
                self.next()
                rest_mid = len(items) > 0
                if self.check_op("]") or self.check_op(","):
                    rest = A.PatWild(t.line, t.col)
                else:
                    rest = self.pattern_single()
            else:
                items.append(self.pattern())
            if not self.match_op(","):
                break
            self.skip_newlines()
        self.skip_newlines()
        self.expect_op("]")
        return A.PatList(items, rest, rest_mid, t.line, t.col)

    def pattern_object(self) -> A.PatObject:
        t = self.expect_op("{")
        keys: list[str] = []
        pats: list[A.Node] = []
        rest: str | None = None
        self.skip_newlines()
        while not self.check_op("}"):
            if self.check_op(".."):
                self.next()
                if self.match("IDENT"):
                    rest = str(self.tokens[self.pos - 1].value)
                else:
                    rest = "_"
                self.skip_newlines()
                break
            k = self.cur
            if k.type in ("IDENT", "STRING"):
                self.next()
                key = str(k.value)
            else:
                raise self.error("kunci pola objek harus nama atau teks")
            keys.append(key)
            if self.match_op(":"):
                pats.append(self.pattern())
            else:
                pats.append(A.PatBind(key, k.line, k.col))
            if not self.match_op(","):
                break
            self.skip_newlines()
        self.skip_newlines()
        self.expect_op("}")
        return A.PatObject(keys, pats, rest, t.line, t.col)

    def enum_decl(self) -> A.EnumDecl:
        t = self.next()  # enum
        name = self.expect("IDENT", what="nama enum").value
        self.skip_newlines()
        self.expect_op("{")
        variants: list[A.EnumVariant] = []
        self.skip_newlines()
        auto = 0
        while not self.check_op("}"):
            if self.check("EOF"):
                raise self.error("blok enum '{' tidak ditutup")
            vtok = self.expect("IDENT", what="nama varian")
            fields: list[str] = []
            value = None
            if self.match_op("("):
                while not self.check_op(")"):
                    f = self.expect("IDENT", what="nama field varian")
                    fields.append(str(f.value))
                    if not self.match_op(","):
                        break
                self.expect_op(")")
            if self.match_op("="):
                value = self.expression()
            else:
                value = A.Literal(float(auto), vtok.line, vtok.col)
            auto += 1
            variants.append(A.EnumVariant(str(vtok.value), fields, value, vtok.line, vtok.col))
            self.match_op(",")
            self.skip_newlines()
        self.expect_op("}")
        return A.EnumDecl(str(name), variants, t.line, t.col)

    def block(self) -> A.Block:
        t = self.cur
        self.skip_newlines()
        if self.check_op("{"):
            self.next()
            body: list[A.Node] = []
            self.skip_newlines()
            while not self.check_op("}"):
                if self.check("EOF"):
                    raise self.error("blok '{' tidak ditutup")
                body.append(self.statement())
                self.skip_newlines()
            self.expect_op("}")
            return A.Block(body, t.line, t.col)
        # gaya Python: badan indentasi
        if not self.check("NEWLINE"):
            raise self.error("diharapkan '{' atau baris baru untuk membuka blok")
        self.skip_newlines()
        if self.check("EOF"):
            raise self.error("blok kosong")
        body = [self.statement()]
        self.skip_newlines()
        return A.Block(body, t.line, t.col)

    # -- pernyataan ekspresi / penugasan --------------------------------
    def expr_or_assign(self) -> A.Node:
        start = self.cur
        expr = self.expression()
        if self.cur.type == "OP" and self.cur.value in ASSIGN_OPS:
            op = self.next().value
            if not isinstance(expr, (A.Ident, A.Member, A.Index)):
                raise self.error("target penugasan harus variabel, field, atau elemen array")
            value = self.expression()
            return A.AssignStmt(expr, op, value, start.line, start.col)
        return A.ExprStmt(expr, start.line, start.col)

    # -- ekspresi -------------------------------------------------------
    def expression(self) -> A.Node:
        return self.ternary()

    def ternary(self) -> A.Node:
        cond = self.binary(0)
        if self.cur.type == "OP" and self.cur.value == "?":
            t = self.next()
            then = self.ternary()
            self.expect_op(":")
            other = self.ternary()
            return A.Ternary(cond, then, other, t.line, t.col)
        return cond

    def binary(self, min_prec: int) -> A.Node:
        left = self.unary()
        while True:
            t = self.cur
            op = None
            if t.type == "OP" and t.value in BINARY_PREC:
                op = t.value
            elif t.type in ("AND", "OR"):
                op = t.value
            if op is None:
                return left
            prec = BINARY_PREC[op]
            if prec < min_prec:
                return left
            self.next()
            if op == "..":
                right = self.binary(prec + 1)
                if isinstance(left, A.Literal) and isinstance(right, A.Literal):
                    # simpan sebagai range agar kompatibel
                    left = A.RangeExpr(left, right, t.line, t.col)
                else:
                    left = A.RangeExpr(left, right, t.line, t.col)
                continue
            # ** bersifat right-assoc
            right = self.binary(prec if op == "**" else prec + 1)
            if op in ("and", "or", "&&", "||", "??"):
                left = A.Logical("and" if op in ("and", "&&") else
                                 ("or" if op in ("or", "||") else "??"), left, right, t.line, t.col)
            else:
                left = A.Binary(op, left, right, t.line, t.col)

    def unary(self) -> A.Node:
        t = self.cur
        if t.type == "OP" and t.value in ("-", "+", "!", "~"):
            self.next()
            operand = self.unary()
            if t.value == "+":
                return operand
            return A.Unary(t.value, operand, t.line, t.col)
        if t.type == "NOT":
            self.next()
            return A.Unary("!", self.unary(), t.line, t.col)
        return self.postfix()

    def postfix(self) -> A.Node:
        expr = self.primary()
        while True:
            t = self.cur
            if t.type == "OP" and t.value == "(":
                self.next()
                args: list[A.Node] = []
                kwargs: dict[str, A.Node] = {}
                while not self.check_op(")"):
                    # argumen bernama: nama = nilai
                    if (self.cur.type == "IDENT" and self.pos + 1 < len(self.tokens)
                            and self.tokens[self.pos + 1].type == "OP"
                            and self.tokens[self.pos + 1].value == "="):
                        kname = self.next().value
                        self.next()  # buang '='
                        kwargs[kname] = self.expression()
                    else:
                        if kwargs:
                            raise self.error("argumen bernama harus di akhir pemanggilan")
                        args.append(self.expression())
                    if not self.match_op(","):
                        break
                    self.skip_newlines()
                self.expect_op(")")
                expr = A.Call(expr, args, kwargs, t.line, t.col)
                continue
            if t.type == "OP" and t.value == "[":
                self.next()
                idx = self.expression()
                self.expect_op("]")
                expr = A.Index(expr, idx, t.line, t.col)
                continue
            if t.type == "OP" and t.value == ".":
                self.next()
                name = self.expect("IDENT", what="nama field/metode")
                expr = A.Member(expr, name.value, t.line, t.col)
                continue
            if t.type == "OP" and t.value in ("++", "--"):
                self.next()
                one = A.Literal(1.0, t.line, t.col)
                expr = A.AssignStmt(expr, "+=" if t.value == "++" else "-=", one, t.line, t.col)
                continue
            return expr

    def primary(self) -> A.Node:
        t = self.cur
        if t.type == "NUMBER":
            self.next()
            return A.Literal(t.value, t.line, t.col)
        if t.type == "STRING":
            self.next()
            return A.Literal(t.value, t.line, t.col)
        if t.type == "TEMPLATE":
            self.next()
            parts: list[object] = []
            for kind, payload in t.value:
                if kind == "text":
                    parts.append(payload)
                else:
                    src, line, col = payload
                    sub = Parser(_reclean(src), src, f"{self.filename}:{line}")
                    node = sub.expression()
                    parts.append(node)
            return A.TemplateLit(parts, t.line, t.col)
        if t.type == "TRUE":
            self.next()
            return A.Literal(True, t.line, t.col)
        if t.type == "FALSE":
            self.next()
            return A.Literal(False, t.line, t.col)
        if t.type == "NULL":
            self.next()
            return A.Literal(None, t.line, t.col)
        if t.type == "IDENT":
            self.next()
            return A.Ident(t.value, t.line, t.col)
        if t.type == "NEW":
            self.next()
            name = self.expect("IDENT", what="nama tipe").value
            args: list[A.Node] = []
            if self.match_op("("):
                while not self.check_op(")"):
                    args.append(self.expression())
                    if not self.match_op(","):
                        break
                self.expect_op(")")
            return A.NewExpr(name, args, t.line, t.col)
        if t.type == "RANGE":
            self.next()
            self.expect_op("(")
            start = self.expression()
            self.expect_op(",")
            end = self.expression()
            self.expect_op(")")
            return A.RangeExpr(start, end, t.line, t.col)
        if t.type == "FN":
            self.next()
            self.expect_op("(")
            params: list[str] = []
            while not self.check_op(")"):
                params.append(self.expect("IDENT", what="nama parameter").value)
                if not self.match_op(","):
                    break
            self.expect_op(")")
            if self.match_op("=>"):
                body = self.expression()
            else:
                body = self.block()
            return A.Lambda(params, body, t.line, t.col)
        if t.type == "OP" and t.value == "(":
            self.next()
            expr = self.expression()
            self.expect_op(")")
            return expr
        if t.type == "OP" and t.value == "[":
            self.next()
            items: list[A.Node] = []
            self.skip_newlines()
            while not self.check_op("]"):
                items.append(self.expression())
                if not self.match_op(","):
                    break
                self.skip_newlines()
            self.expect_op("]")
            return A.ArrayLit(items, t.line, t.col)
        if t.type == "OP" and t.value == "{":
            self.next()
            keys: list[str] = []
            values: list[A.Node] = []
            self.skip_newlines()
            while not self.check_op("}"):
                k = self.cur
                if k.type in ("IDENT", "STRING"):
                    self.next()
                    key = str(k.value)
                else:
                    raise self.error("kunci objek harus nama atau teks")
                if self.match_op(":"):
                    values.append(self.expression())
                else:
                    values.append(A.Ident(key, k.line, k.col))
                keys.append(key)
                if not self.match_op(","):
                    break
                self.skip_newlines()
            self.skip_newlines()
            self.expect_op("}")
            return A.ObjectLit(keys, values, t.line, t.col)
        if t.type == "EOF":
            raise self.error("ekspresi belum lengkap, file berakhir")
        raise self.error(f"token tak terduga: {t.value!r}")


def _reclean(src: str):
    from .lexer import tokenize
    return tokenize(src)


def parse(source: str, filename: str = "<script>") -> A.Program:
    from .lexer import tokenize
    tokens = tokenize(source)
    return Parser(tokens, source, filename).parse()
