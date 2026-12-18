"""Kesalahan (error) Motion Script dengan lokasi dan potongan kode sumber."""

from __future__ import annotations


class MotionError(Exception):
    """Kesalahan dasar Motion Script."""

    kind = "Error"

    def __init__(self, message: str, line: int | None = None, col: int | None = None):
        self.message = message
        self.line = line
        self.col = col
        self.filename = "<script>"
        self.source = ""
        super().__init__(message)

    def with_source(self, filename: str, source: str) -> "MotionError":
        self.filename = filename
        self.source = source
        return self

    def pretty(self) -> str:
        head = f"{self.kind}: {self.message}"
        if self.line is not None:
            where = f"{self.filename}:{self.line}"
            if self.col is not None:
                where += f":{self.col}"
            head = f"{where}: {head}"
        out = [head]
        if self.source and self.line is not None:
            lines = self.source.splitlines()
            if 1 <= self.line <= len(lines):
                src_line = lines[self.line - 1]
                out.append("")
                out.append(f"  {self.line:>4} | {src_line}")
                if self.col is not None and self.col >= 1:
                    pad = " " * (len(str(self.line)) + 3)
                    caret = " " * (min(self.col - 1, len(src_line))) + "^"
                    out.append(f"  {pad} | {caret}")
        return "\n".join(out)


class LexError(MotionError):
    kind = "SyntaxError"


class ParseError(MotionError):
    kind = "SyntaxError"


class RuntimeMotionError(MotionError):
    kind = "RuntimeError"


class TypeErrorMotion(MotionError):
    kind = "TypeError"


class RenderError(MotionError):
    kind = "RenderError"
