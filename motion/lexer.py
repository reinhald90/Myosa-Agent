"""Lexer Motion Script: mengubah teks sumber menjadi token.

Gaya sintaks: gabungan Python (indentasi bebas, `for x in ..`), Rust (`let mut`,
`->` tipe balik), TypeScript (`const`, template string `${}`), dan C++ (`//`,
`/* */`, `{}` sebagai blok).
"""

from __future__ import annotations

from dataclasses import dataclass

from .errors import LexError

KEYWORDS = {
    "let", "mut", "const", "fn", "return", "if", "else", "elif", "while",
    "for", "in", "loop", "break", "continue", "true", "false", "null",
    "and", "or", "not", "import", "as", "from", "struct", "new", "type",
    "try", "catch", "throw", "spawn", "wait", "range",
    # v1.1
    "match", "case", "default", "enum", "paralel", "seri", "semua",
}

# operator diurutkan dari yang terpanjang agar pencocokan benar
OPERATORS = [
    "**", "==", "!=", "<=", ">=", "&&", "||", "->", "=>", "::", "+=", "-=",
    "*=", "/=", "%=", "..", "|>", "=>>", "..=", "++", "--",
    "+", "-", "*", "/", "%", "<", ">", "=", "!", "(", ")", "[", "]", "{",
    "}", ",", ":", ";", ".", "|", "&", "@", "?", "^", "~",
]

ID_START_EXTRA = "_"


@dataclass
class Token:
    type: str
    value: object
    line: int
    col: int
    end_line: int = 0
    end_col: int = 0

    def __repr__(self) -> str:  # pragma: no cover - bantu debug
        return f"Token({self.type},{self.value!r},{self.line}:{self.col})"


class Lexer:
    def __init__(self, source: str):
        self.src = source
        self.n = len(source)
        self.i = 0
        self.line = 1
        self.col = 1
        self.tokens: list[Token] = []

    # -- utilitas -------------------------------------------------------
    def peek(self, k: int = 0) -> str:
        j = self.i + k
        return self.src[j] if j < self.n else ""

    def advance(self, k: int = 1) -> str:
        out = ""
        for _ in range(k):
            if self.i >= self.n:
                break
            ch = self.src[self.i]
            out += ch
            self.i += 1
            if ch == "\n":
                self.line += 1
                self.col = 1
            else:
                self.col += 1
        return out

    def add(self, type_: str, value, line: int, col: int) -> None:
        self.tokens.append(Token(type_, value, line, col, self.line, self.col))

    # -- tokenizer ------------------------------------------------------
    def tokenize(self) -> list[Token]:
        while self.i < self.n:
            ch = self.peek()
            if ch in " \t\r":
                self.advance()
                continue
            if ch == "\n":
                self.advance()
                self.add("NEWLINE", "\n", self.line - 1, self.col)
                continue
            if ch == "#" or (ch == "/" and self.peek(1) == "/"):
                self.skip_line_comment()
                continue
            if ch == "/" and self.peek(1) == "*":
                self.skip_block_comment()
                continue
            if ch.isdigit() or (ch == "." and self.peek(1).isdigit()):
                self.number()
                continue
            if ch in ('"', "'"):
                self.string()
                continue
            if ch == "`":
                self.template()
                continue
            if ch.isalpha() or ch == "_" or ord(ch) > 127:
                self.identifier()
                continue
            self.operator()
        self.add("EOF", None, self.line, self.col)
        return self.tokens

    def skip_line_comment(self) -> None:
        while self.i < self.n and self.peek() != "\n":
            self.advance()

    def skip_block_comment(self) -> None:
        line, col = self.line, self.col
        self.advance(2)
        while self.i < self.n:
            if self.peek() == "*" and self.peek(1) == "/":
                self.advance(2)
                return
            self.advance()
        raise LexError("komentar blok /* ... */ tidak ditutup", line, col)

    def number(self) -> None:
        line, col = self.line, self.col
        start = self.i
        if self.peek() == "0" and self.peek(1) in "xX":
            self.advance(2)
            while self.peek() and self.peek() in "0123456789abcdefABCDEF_":
                self.advance()
            text = self.src[start:self.i].replace("_", "")
            self.add("NUMBER", float(int(text, 16)), line, col)
            return
        is_float = False
        while self.peek().isdigit() or self.peek() == "_":
            self.advance()
        if self.peek() == "." and self.peek(1).isdigit():
            is_float = True
            self.advance()
            while self.peek().isdigit() or self.peek() == "_":
                self.advance()
        if self.peek() in "eE":
            save = self.i
            self.advance()
            if self.peek() in "+-":
                self.advance()
            if self.peek().isdigit():
                is_float = True
                while self.peek().isdigit():
                    self.advance()
            else:
                self.i = save
        if self.peek() in "eE" and not is_float:
            pass
        text = self.src[start:self.i].replace("_", "")
        if self.peek() in "yY":
            self.advance()
        try:
            val = float(text) if is_float else float(int(text))
        except ValueError:
            raise LexError(f"angka tidak valid: {text}", line, col) from None
        self.add("NUMBER", val, line, col)

    ESCAPES = {
        "n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\",
        '"': '"', "'": "'", "`": "`", "$": "$",
    }

    def string(self) -> None:
        line, col = self.line, self.col
        quote = self.advance()
        buf: list[str] = []
        while True:
            if self.i >= self.n:
                raise LexError("teks tidak ditutup", line, col)
            ch = self.peek()
            if ch == quote:
                self.advance()
                break
            if ch == "\\":
                self.advance()
                nxt = self.advance()
                if nxt == "u":
                    hexs = self.advance(4)
                    try:
                        buf.append(chr(int(hexs, 16)))
                    except ValueError:
                        raise LexError(f"escape \\u{hexs} tidak valid", self.line, self.col) from None
                else:
                    buf.append(self.ESCAPES.get(nxt, nxt))
                continue
            if ch == "\n":
                raise LexError("teks tidak ditutup (ada baris baru di dalam teks)", line, col)
            buf.append(self.advance())
        self.add("STRING", "".join(buf), line, col)

    def template(self) -> None:
        """Backtick template string: `halo ${nama}` -> token TEMPLATE berisi bagian-bagian."""
        line, col = self.line, self.col
        self.advance()  # buang `
        parts: list[tuple[str, object]] = []
        buf: list[str] = []
        while True:
            if self.i >= self.n:
                raise LexError("template string tidak ditutup", line, col)
            ch = self.peek()
            if ch == "`":
                self.advance()
                break
            if ch == "\\":
                self.advance()
                nxt = self.advance()
                buf.append(self.ESCAPES.get(nxt, nxt))
                continue
            if ch == "$" and self.peek(1) == "{":
                if buf:
                    parts.append(("text", "".join(buf)))
                    buf = []
                self.advance(2)
                depth = 1
                expr_src: list[str] = []
                eline, ecol = self.line, self.col
                while self.i < self.n and depth > 0:
                    c = self.peek()
                    if c == "{":
                        depth += 1
                    elif c == "}":
                        depth -= 1
                        if depth == 0:
                            self.advance()
                            break
                    expr_src.append(self.advance())
                parts.append(("expr", ("".join(expr_src), eline, ecol)))
                continue
            buf.append(self.advance())
        if buf:
            parts.append(("text", "".join(buf)))
        self.add("TEMPLATE", parts, line, col)

    def identifier(self) -> None:
        line, col = self.line, self.col
        start = self.i
        while True:
            ch = self.peek()
            if ch.isalnum() or ch == "_" or (ch and ord(ch) > 127):
                self.advance()
            else:
                break
        word = self.src[start:self.i]
        if word in KEYWORDS:
            self.add(word.upper(), word, line, col)
        else:
            self.add("IDENT", word, line, col)

    def operator(self) -> None:
        line, col = self.line, self.col
        for op in OPERATORS:
            if self.src.startswith(op, self.i):
                self.advance(len(op))
                self.add("OP", op, line, col)
                return
        bad = self.peek()
        raise LexError(f"karakter tidak dikenal: {bad!r}", line, col)


def tokenize(source: str) -> list[Token]:
    return Lexer(source).tokenize()
