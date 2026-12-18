"""Definisi AST (pohon sintaks) Motion Script."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class Node:
    line: int = 0
    col: int = 0


# --------------------------------------------------------------------------
# Ekspresi
# --------------------------------------------------------------------------
@dataclass
class Literal(Node):
    value: Any
    line: int = 0
    col: int = 0


@dataclass
class Ident(Node):
    name: str
    line: int = 0
    col: int = 0


@dataclass
class ArrayLit(Node):
    items: list[Node]
    line: int = 0
    col: int = 0


@dataclass
class ObjectLit(Node):
    keys: list[str]
    values: list[Node]
    line: int = 0
    col: int = 0


@dataclass
class TemplateLit(Node):
    parts: list[Any]      # str atau Node
    line: int = 0
    col: int = 0


@dataclass
class Unary(Node):
    op: str
    operand: Node
    line: int = 0
    col: int = 0


@dataclass
class Binary(Node):
    op: str
    left: Node
    right: Node
    line: int = 0
    col: int = 0


@dataclass
class Logical(Node):
    op: str              # 'and' | 'or' | '??'
    left: Node
    right: Node
    line: int = 0
    col: int = 0


@dataclass
class Ternary(Node):
    cond: Node
    then: Node
    other: Node
    line: int = 0
    col: int = 0


@dataclass
class Member(Node):
    obj: Node
    name: str
    line: int = 0
    col: int = 0


@dataclass
class Index(Node):
    obj: Node
    index: Node
    line: int = 0
    col: int = 0


@dataclass
class Call(Node):
    callee: Node
    args: list[Node]
    kwargs: dict = field(default_factory=dict)
    line: int = 0
    col: int = 0


@dataclass
class Lambda(Node):
    params: list[str]
    body: Node
    line: int = 0
    col: int = 0


@dataclass
class RangeExpr(Node):
    start: Node
    end: Node
    line: int = 0
    col: int = 0


@dataclass
class NewExpr(Node):
    type_name: str
    args: list[Node]
    line: int = 0
    col: int = 0


# --------------------------------------------------------------------------
# Pernyataan
# --------------------------------------------------------------------------
@dataclass
class Program(Node):
    body: list[Node] = field(default_factory=list)


@dataclass
class LetStmt(Node):
    name: str
    expr: Node
    mutable: bool = True
    const: bool = False
    type_hint: str | None = None
    line: int = 0
    col: int = 0


@dataclass
class AssignStmt(Node):
    target: Node
    op: str              # '=' atau '+=' dll
    expr: Node
    line: int = 0
    col: int = 0


@dataclass
class ExprStmt(Node):
    expr: Node
    line: int = 0
    col: int = 0


@dataclass
class Block(Node):
    body: list[Node]
    line: int = 0
    col: int = 0


@dataclass
class IfStmt(Node):
    cond: Node
    then: Block
    elifs: list[tuple[Node, Block]] = field(default_factory=list)
    other: Block | None = None
    line: int = 0
    col: int = 0


@dataclass
class WhileStmt(Node):
    cond: Node
    body: Block
    line: int = 0
    col: int = 0


@dataclass
class ForStmt(Node):
    var: str
    iterable: Node
    body: Block
    line: int = 0
    col: int = 0


@dataclass
class LoopStmt(Node):
    body: Block
    line: int = 0
    col: int = 0


@dataclass
class BreakStmt(Node):
    line: int = 0
    col: int = 0


@dataclass
class ContinueStmt(Node):
    line: int = 0
    col: int = 0


@dataclass
class FnDecl(Node):
    name: str
    params: list[tuple[str, str | None, Node | None]]
    body: Block
    return_type: str | None = None
    line: int = 0
    col: int = 0


@dataclass
class ReturnStmt(Node):
    expr: Node | None
    line: int = 0
    col: int = 0


@dataclass
class ImportStmt(Node):
    module: str
    alias: str | None = None
    line: int = 0
    col: int = 0


@dataclass
class StructDecl(Node):
    name: str
    fields: list[tuple[str, str | None]]
    line: int = 0
    col: int = 0


@dataclass
class TryStmt(Node):
    body: Block
    err_name: str | None
    handler: Block
    line: int = 0
    col: int = 0


@dataclass
class ThrowStmt(Node):
    expr: Node
    line: int = 0
    col: int = 0


@dataclass
class WaitStmt(Node):
    expr: Node
    line: int = 0
    col: int = 0


# --------------------------------------------------------------------------
# v1.1 — pola (pattern matching)
# --------------------------------------------------------------------------
@dataclass
class PatWild(Node):
    """`_` cocok dengan apa saja."""
    line: int = 0
    col: int = 0


@dataclass
class PatBind(Node):
    """`x` mengikat nilai ke nama baru."""
    name: str = ""
    line: int = 0
    col: int = 0


@dataclass
class PatLiteral(Node):
    value: Any = None
    line: int = 0
    col: int = 0


@dataclass
class PatType(Node):
    """`angka`, `teks`, `daftar`, `objek`, `kosong`, `logika`, `fungsi`."""
    type_name: str = ""
    line: int = 0
    col: int = 0


@dataclass
class PatRange(Node):
    """`1..5` (inklusif di kedua sisi)."""
    start: Node = None
    end: Node = None
    line: int = 0
    col: int = 0


@dataclass
class PatEnum(Node):
    """`Warna.Merah` atau `Warna.Merah(r, g, b)`."""
    enum_name: str = ""
    variant: str = ""
    patterns: list[Node] = field(default_factory=list)
    line: int = 0
    col: int = 0


@dataclass
class PatList(Node):
    """`[a, b]`, `[kepala, ..sisa]`, atau `[awal, .._, akhir]`."""
    items: list[Node] = field(default_factory=list)
    rest: Node | None = None
    rest_mid: bool = False
    line: int = 0
    col: int = 0


@dataclass
class PatObject(Node):
    """`{x, y}`, `{x: a, y: b}`, `{..sisa}`."""
    keys: list[str] = field(default_factory=list)
    patterns: list[Node] = field(default_factory=list)
    rest: str | None = None
    line: int = 0
    col: int = 0


@dataclass
class PatOr(Node):
    """`1 | 2 | 3`."""
    options: list[Node] = field(default_factory=list)
    line: int = 0
    col: int = 0


@dataclass
class MatchArm(Node):
    pattern: Node = None
    guard: Node | None = None
    body: Block = None
    expr_value: Node | None = None
    line: int = 0
    col: int = 0


@dataclass
class MatchStmt(Node):
    subject: Node = None
    arms: list[MatchArm] = field(default_factory=list)
    line: int = 0
    col: int = 0


# --------------------------------------------------------------------------
# v1.1 — enum
# --------------------------------------------------------------------------
@dataclass
class EnumVariant(Node):
    name: str = ""
    fields: list[str] = field(default_factory=list)
    value: Node | None = None
    line: int = 0
    col: int = 0


@dataclass
class EnumDecl(Node):
    name: str = ""
    variants: list[EnumVariant] = field(default_factory=list)
    line: int = 0
    col: int = 0


# --------------------------------------------------------------------------
# v1.1 — timeline paralel / seri
# --------------------------------------------------------------------------
@dataclass
class ParallelStmt(Node):
    body: Block = None
    line: int = 0
    col: int = 0


@dataclass
class SerialStmt(Node):
    body: Block = None
    line: int = 0
    col: int = 0
