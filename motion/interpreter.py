"""Interpreter Motion Script: mengeksekusi AST dan membangun adegan."""

from __future__ import annotations

import math
import os

from . import ast_nodes as A
from .errors import MotionError, RuntimeMotionError, TypeErrorMotion
from .lexer import tokenize
from .objects import ELEMENT_ALIAS, get_member
from .parser import parse
from .patterns import EnumType, EnumValue, exhaustive_warning, match_pattern
from .scene import Element, Scene, parse_color
from .stdlib import Env, Stdlib
from .values import (
    BoundMethod, MotionFunction, fmt, is_number, truthy, type_name,
)


class ReturnSignal(Exception):
    def __init__(self, value):
        self.value = value


_MISSING = object()


def _alias_kw(name: str) -> str:
    return name


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass


class MotionThrow(Exception):
    def __init__(self, value):
        self.value = value


class Scope:
    __slots__ = ("vars", "consts", "parent")

    def __init__(self, parent: "Scope | None" = None):
        self.vars: dict[str, object] = {}
        self.consts: set[str] = set()
        self.parent = parent

    def define(self, name, value, const=False):
        self.vars[name] = value
        if const:
            self.consts.add(name)

    def has(self, name) -> bool:
        s: Scope | None = self
        while s is not None:
            if name in s.vars:
                return True
            s = s.parent
        return False

    def get(self, name):
        s: Scope | None = self
        while s is not None:
            if name in s.vars:
                return s.vars[name]
            s = s.parent
        raise KeyError(name)

    def set(self, name, value):
        s: Scope | None = self
        while s is not None:
            if name in s.vars:
                if name in s.consts:
                    raise RuntimeMotionError(f"'{name}' adalah const dan tidak bisa diubah")
                s.vars[name] = value
                return
            s = s.parent
        raise KeyError(name)


class Interpreter:
    def __init__(self, filename: str = "<script>", source: str = "", max_steps: int = 20_000_000):
        self.filename = filename
        self.source = source
        self.env = Env()
        self.env.base_dir = os.path.dirname(os.path.abspath(filename)) if filename not in ("<script>",) else os.getcwd()
        self.std = Stdlib(self.env)
        self.global_scope = Scope()
        self.scope = self.global_scope
        self.max_steps = max_steps
        self.steps = 0
        self.fn_depth = 0
        self._install_builtins()

    # ------------------------------------------------------------------
    def _install_builtins(self):
        self.global_scope.vars.update(self.std.funcs)
        self.global_scope.define("PI", math.pi, const=True)
        self.global_scope.define("TAU", math.tau, const=True)
        self.global_scope.define("E", math.e, const=True)
        self.global_scope.define("INF", float("inf"), const=True)
        # konstanta cahaya/umum
        self.global_scope.define("__dir__", self.env.base_dir, const=True)

    # ------------------------------------------------------------------
    def run(self, program: A.Program):
        self.exec_block(program.body, self.global_scope)
        if self.env.scene is not None:
            self.env.scene.join()
        return self.env

    def wrap(self, err: MotionError) -> MotionError:
        if not err.source:
            err.with_source(self.filename, self.source)
        return err

    def err(self, cls, msg, node=None):
        line = getattr(node, "line", None)
        col = getattr(node, "col", None)
        e = cls(msg, line, col)
        e.with_source(self.filename, self.source)
        return e

    # -- pernyataan -----------------------------------------------------
    def exec_block(self, body: list[A.Node], scope: Scope | None = None):
        old = self.scope
        if scope is not None:
            self.scope = scope
        hasil = None
        try:
            for stmt in body:
                hasil = self.exec_stmt(stmt)
        finally:
            self.scope = old
        return hasil

    def exec_stmt(self, node: A.Node):
        self.steps += 1
        if self.steps > self.max_steps:
            raise self.err(RuntimeMotionError,
                           "skrip berhenti: terlalu banyak langkah (kemungkinan loop tak berujung)", node)
        m = getattr(self, "s_" + type(node).__name__, None)
        if m is None:
            raise self.err(RuntimeMotionError, f"perintah {type(node).__name__} belum didukung", node)
        return m(node)

    def s_Program(self, node: A.Program):
        self.exec_block(node.body)

    def s_LetStmt(self, node: A.LetStmt):
        value = self.eval(node.expr)
        if node.type_hint:
            self.check_type(node.type_hint, value, node)
        self.scope.define(node.name, value, const=node.const)

    def check_type(self, wanted: str, value, node):
        simple = {
            "num": lambda v: is_number(v), "number": lambda v: is_number(v),
            "angka": lambda v: is_number(v),
            "teks": lambda v: isinstance(v, str), "str": lambda v: isinstance(v, str),
            "string": lambda v: isinstance(v, str),
            "bool": lambda v: isinstance(v, bool),
            "daftar": lambda v: isinstance(v, list), "list": lambda v: isinstance(v, list),
            "objek": lambda v: isinstance(v, dict) or isinstance(v, Element),
            "any": lambda v: True,
            "adegan": lambda v: isinstance(v, Scene),
            "elemen": lambda v: isinstance(v, Element),
        }
        base = wanted.replace("[]", "")
        if wanted.endswith("[]"):
            if value is not None and not isinstance(value, list):
                raise self.err(TypeErrorMotion,
                               f"tipe salah: '{wanted}' diharapkan, tetapi nilai {fmt(value)} adalah {type_name(value)}",
                               node)
            return
        if base in simple:
            if not simple[base](value):
                raise self.err(TypeErrorMotion,
                               f"tipe salah: '{wanted}' diharapkan, tetapi nilai {fmt(value)} adalah {type_name(value)}",
                               node)
            return
        if base in ("vec", "Vector"):
            if not isinstance(value, (list, Element, dict)):
                raise self.err(TypeErrorMotion, f"tipe salah: '{wanted}' diharapkan", node)

    def s_AssignStmt(self, node: A.AssignStmt):
        value = self.eval(node.expr)
        if node.op != "=":
            current = self.eval(node.target)
            op = node.op[0]
            value = self.binop(op, current, value, node)
        self.assign_target(node.target, value)

    def assign_target(self, target: A.Node, value):
        if isinstance(target, A.Ident):
            try:
                self.scope.set(target.name, value)
            except KeyError:
                raise self.err(RuntimeMotionError,
                               f"variabel '{target.name}' belum dideklarasikan", target) from None
            return
        if isinstance(target, A.Member):
            obj = self.eval(target.obj)
            self.set_member(obj, target.name, value, target)
            return
        if isinstance(target, A.Index):
            obj = self.eval(target.obj)
            idx = self.eval(target.index)
            if isinstance(obj, list):
                i = int(idx)
                if i < 0:
                    i += len(obj)
                if i < 0 or i >= len(obj):
                    raise self.err(RuntimeMotionError,
                                   f"indeks {int(idx)} di luar daftar (panjang {len(obj)})", target)
                obj[i] = value
                return
            if isinstance(obj, dict):
                obj[str(idx)] = value
                return
            raise self.err(TypeErrorMotion, "tidak bisa menetapkan indeks pada nilai ini", target)
        raise self.err(RuntimeMotionError, "target penugasan tidak valid", target)

    def set_member(self, obj, name: str, value, node):
        if isinstance(obj, Element):
            key = ELEMENT_ALIAS.get(name, name)
            from .objects import ELEMENT_PROPS
            if key not in ELEMENT_PROPS and key not in obj.attrs:
                raise self.err(RuntimeMotionError,
                               f"elemen {obj.kind} tidak punya properti '{name}'", node)
            obj.attrs[key] = parse_color(value) if key in ("fill", "stroke") else value
            return
        if isinstance(obj, Scene):
            if name in ("latar", "bg"):
                obj.bg = parse_color(value)
                return
            if name in ("lebar", "width"):
                obj.width = float(value)
                return
            if name in ("tinggi", "height"):
                obj.height = float(value)
                return
            raise self.err(RuntimeMotionError, f"adegan tidak punya properti '{name}'", node)
        if isinstance(obj, dict):
            obj[name] = value
            return
        from .values import Instance
        if isinstance(obj, Instance):
            obj.fields[name] = value
            return
        raise self.err(RuntimeMotionError, f"tidak bisa mengatur properti '{name}' pada {type_name(obj)}", node)

    def s_ExprStmt(self, node: A.ExprStmt):
        self.eval(node.expr)

    def s_Block(self, node: A.Block):
        self.exec_block(node.body, Scope(self.scope))

    def s_IfStmt(self, node: A.IfStmt):
        if truthy(self.eval(node.cond)):
            self.exec_block(node.then.body, Scope(self.scope))
            return
        for cond, block in node.elifs:
            if truthy(self.eval(cond)):
                self.exec_block(block.body, Scope(self.scope))
                return
        if node.other is not None:
            self.exec_block(node.other.body, Scope(self.scope))

    def s_WhileStmt(self, node: A.WhileStmt):
        guard = 0
        while truthy(self.eval(node.cond)):
            guard += 1
            if guard > self.max_steps:
                raise self.err(RuntimeMotionError,
                               "while berjalan terlalu lama (cek kondisi loop)", node)
            try:
                self.exec_block(node.body.body, Scope(self.scope))
            except BreakSignal:
                break
            except ContinueSignal:
                continue

    def s_ForStmt(self, node: A.ForStmt):
        iterable = self.eval(node.iterable)
        if isinstance(iterable, Scene):
            iterable = iterable.elements
        if isinstance(iterable, dict):
            iterable = list(iterable.keys())
        if isinstance(iterable, str):
            iterable = list(iterable)
        if isinstance(iterable, RangeValue):
            items = list(iterable.iter_values())
        elif isinstance(iterable, list):
            items = iterable
        elif is_number(iterable):
            items = list(range(int(iterable)))
        else:
            raise self.err(TypeErrorMotion,
                           f"for butuh daftar/rentang, bukan {type_name(iterable)}", node)
        for item in items:
            self.steps += 1
            if self.steps > self.max_steps:
                raise self.err(RuntimeMotionError, "loop terlalu panjang", node)
            inner = Scope(self.scope)
            inner.define(node.var, item)
            try:
                self.exec_block(node.body.body, inner)
            except BreakSignal:
                break
            except ContinueSignal:
                continue

    def s_LoopStmt(self, node: A.LoopStmt):
        guard = 0
        while True:
            guard += 1
            if guard > self.max_steps:
                raise self.err(RuntimeMotionError, "loop terlalu panjang (butuh break?)", node)
            try:
                self.exec_block(node.body.body, Scope(self.scope))
            except BreakSignal:
                break
            except ContinueSignal:
                continue

    def s_BreakStmt(self, node):
        raise BreakSignal()

    def s_ContinueStmt(self, node):
        raise ContinueSignal()

    def s_FnDecl(self, node: A.FnDecl):
        fn = MotionFunction(node, self.scope, node.name)
        self.scope.define(node.name, fn, const=True)

    def s_ReturnStmt(self, node: A.ReturnStmt):
        value = self.eval(node.expr) if node.expr is not None else None
        if self.fn_depth <= 0:
            raise self.err(RuntimeMotionError,
                           "'return' hanya boleh dipakai di dalam fungsi", node)
        raise ReturnSignal(value)

    def s_ImportStmt(self, node: A.ImportStmt):
        from .modules import load_module
        mod = load_module(node.module, self)
        name = node.alias or node.module.split(".")[-1]
        self.scope.define(name, mod)

    def s_StructDecl(self, node: A.StructDecl):
        self.scope.define("__struct_" + node.name, node, const=True)

    # -- v1.1: enum & match ---------------------------------------------
    def s_EnumDecl(self, node: A.EnumDecl):
        variants: dict[str, tuple[list[str], object]] = {}
        for v in node.variants:
            if v.name in variants:
                raise self.err(RuntimeMotionError,
                               f"varian '{v.name}' ganda di enum {node.name}", node)
            nilai = self.eval(v.value) if v.value is not None else float(len(variants))
            variants[v.name] = (list(v.fields), nilai)
        self.scope.define(node.name, EnumType(node.name, variants), const=True)

    def s_MatchStmt(self, node: A.MatchStmt):
        subject = self.eval(node.subject)
        for arm in node.arms:
            binds: dict = {}
            if not match_pattern(arm.pattern, subject, binds):
                continue
            inner = Scope(self.scope)
            for name, value in binds.items():
                inner.define(name, value)
            if arm.guard is not None:
                old = self.scope
                self.scope = inner
                try:
                    lolos = truthy(self.eval(arm.guard))
                finally:
                    self.scope = old
                if not lolos:
                    continue
            if arm.expr_value is not None:
                # `case x -> nilai` menghasilkan nilai: kembalikan bila dipakai sebagai ekspresi
                return self.eval_in(arm.expr_value, inner)
            self.exec_block(arm.body.body, inner)
            return None
        raise self.err(RuntimeMotionError,
                       f"tidak ada pola yang cocok untuk nilai {fmt(subject)} "
                       f"({exhaustive_warning(node.arms) or 'periksa cabang match'})", node)

    # -- v1.1: timeline paralel / seri ----------------------------------
    def s_ParallelStmt(self, node: A.ParallelStmt):
        """Semua elemen di blok mulai dari waktu yang sama (paralel antar elemen).

        Di dalam blok, jam global adegan dipaku; urutan animasi per elemen tetap
        berjalan berurutan lewat rantai waktu elemen itu sendiri.
        """
        scene = self.env.scene
        if scene is None:
            self.exec_block(node.body.body, Scope(self.scope))
            return None
        jam = scene.time
        # elemen yang sudah ada mulai dari jam ini
        for el in scene.elements:
            el.meta["chain"] = jam
        inner = Scope(self.scope)
        old = self.scope
        self.scope = inner
        try:
            for stmt in node.body.body:
                scene.time = jam          # jam dipaku agar tidak bergeser
                self.exec_stmt(stmt)
        finally:
            self.scope = old
            scene.time = jam
            scene.extend(jam)
        return None

    def s_SerialStmt(self, node: A.SerialStmt):
        """Blok berurutan: setelah tiap pernyataan, jam maju sampai animasinya selesai."""
        scene = self.env.scene
        if scene is None:
            self.exec_block(node.body.body, Scope(self.scope))
            return None
        inner = Scope(self.scope)
        old = self.scope
        self.scope = inner
        try:
            for stmt in node.body.body:
                self.exec_stmt(stmt)
                selesai = scene.time
                for el in scene.elements:
                    selesai = max(selesai, el.end_time())
                scene.time = selesai
                scene.extend(selesai)
        finally:
            self.scope = old
        return None


    def s_TryStmt(self, node: A.TryStmt):
        try:
            self.exec_block(node.body.body, Scope(self.scope))
        except MotionThrow as exc:
            inner = Scope(self.scope)
            if node.err_name:
                inner.define(node.err_name, exc.value)
            self.exec_block(node.handler.body, inner)
        except MotionError as exc:
            inner = Scope(self.scope)
            if node.err_name:
                inner.define(node.err_name, exc.pretty())
            self.exec_block(node.handler.body, inner)

    def s_ThrowStmt(self, node: A.ThrowStmt):
        raise MotionThrow(self.eval(node.expr))

    def s_WaitStmt(self, node: A.WaitStmt):
        value = self.eval(node.expr)
        # `tunggu 0.5` berarti majukan waktu adegan
        if is_number(value) and self.env.scene is not None:
            self.env.scene.advance(float(value))
        return value

    # -- ekspresi -------------------------------------------------------
    def eval(self, node: A.Node):
        m = getattr(self, "e_" + type(node).__name__, None)
        if m is None:
            raise self.err(RuntimeMotionError, f"ekspresi {type(node).__name__} belum didukung", node)
        return m(node)

    def e_Literal(self, node: A.Literal):
        return node.value

    def e_Ident(self, node: A.Ident):
        try:
            return self.scope.get(node.name)
        except KeyError:
            pass
        if node.name in ("true", "True"):
            return True
        if node.name in ("false", "False"):
            return False
        if node.name in ("null", "nil", "None"):
            return None
        raise self.err(RuntimeMotionError,
                       f"nama '{node.name}' tidak dikenal (belum dideklarasikan)", node)

    def e_ArrayLit(self, node: A.ArrayLit):
        return [self.eval(x) for x in node.items]

    def e_ObjectLit(self, node: A.ObjectLit):
        return {k: self.eval(v) for k, v in zip(node.keys, node.values)}

    def e_TemplateLit(self, node: A.TemplateLit):
        out = []
        for part in node.parts:
            out.append(part if isinstance(part, str) else fmt(self.eval(part)))
        return "".join(out)

    def e_Unary(self, node: A.Unary):
        v = self.eval(node.operand)
        if node.op == "-":
            if not is_number(v):
                raise self.err(TypeErrorMotion, f"negasi '-' butuh angka, bukan {type_name(v)}", node)
            return -v
        if node.op == "!":
            return not truthy(v)
        if node.op == "~":
            if not is_number(v):
                raise self.err(TypeErrorMotion, "'~' butuh angka", node)
            return float(~int(v))
        return v

    def e_Binary(self, node: A.Binary):
        if node.op == "|>":
            return self.eval_pipe(node)
        # short-circuit tidak berlaku untuk operator aritmetika biasa
        left = self.eval(node.left)
        right = self.eval(node.right)
        return self.binop(node.op, left, right, node)

    def eval_pipe(self, node: A.Binary):
        """`nilai |> fungsi(a)` menyisipkan nilai sebagai argumen pertama.

        `nilai |> fungsi(_)` menaruh nilai tepat di posisi `_`.
        """
        value = self.eval(node.left)
        right = node.right
        if isinstance(right, A.Call):
            callee = self.eval(right.callee)
            kwargs = {k: self.eval(v) for k, v in getattr(right, "kwargs", {}).items()}
            args: list = []
            disisipkan = False
            for arg in right.args:
                if isinstance(arg, A.Ident) and arg.name == "_":
                    args.append(value)
                    disisipkan = True
                else:
                    args.append(self.eval(arg))
            if not disisipkan:
                args.insert(0, value)
            return self.call(callee, args, node, kwargs)
        fn = self.eval(right)
        return self.call(fn, [value], node)

    def binop(self, op: str, a, b, node=None):
        try:
            if op in ("+",):
                if isinstance(a, str) or isinstance(b, str):
                    return fmt(a) + fmt(b)
                if isinstance(a, list) and isinstance(b, list):
                    return a + b
                if isinstance(a, list):
                    return a + [b]
                self._need_numbers(op, a, b, node)
                return a + b
            if op in ("-", "*", "/", "%", "**"):
                self._need_numbers(op, a, b, node)
                if op == "-":
                    return a - b
                if op == "*":
                    if isinstance(a, str) and is_number(b):
                        return a * int(b)
                    if isinstance(a, list) and is_number(b):
                        return a * int(b)
                    return a * b
                if op == "/":
                    if b == 0:
                        raise self.err(RuntimeMotionError, "pembagian dengan nol", node)
                    return a / b
                if op == "%":
                    if b == 0:
                        raise self.err(RuntimeMotionError, "modulo dengan nol", node)
                    return math.fmod(a, b) if isinstance(a, float) or isinstance(b, float) else a % b
                if op == "**":
                    try:
                        return float(a) ** float(b)
                    except OverflowError:
                        return float("inf")
            if op == "==":
                return self.equal(a, b)
            if op == "!=":
                return not self.equal(a, b)
            if op == "<":
                return self.compare(a, b, node) < 0
            if op == ">":
                return self.compare(a, b, node) > 0
            if op == "<=":
                return self.compare(a, b, node) <= 0
            if op == ">=":
                return self.compare(a, b, node) >= 0
            if op in ("|", "&", "^"):
                self._need_numbers(op, a, b, node)
                ia, ib = int(a), int(b)
                return float(ia | ib) if op == "|" else (float(ia & ib) if op == "&" else float(ia ^ ib))
        except MotionError:
            raise
        except ZeroDivisionError:
            raise self.err(RuntimeMotionError, "pembagian dengan nol", node) from None
        except TypeError as exc:
            raise self.err(TypeErrorMotion, f"operasi '{op}' gagal: {exc}", node) from None
        raise self.err(RuntimeMotionError, f"operator '{op}' tidak dikenal", node)

    def _need_numbers(self, op, a, b, node):
        if not is_number(a) or not is_number(b):
            raise self.err(TypeErrorMotion,
                           f"operator '{op}' butuh angka, tetapi mendapat {type_name(a)} dan {type_name(b)}"
                           + self._hint(op, a, b), node)

    def _hint(self, op, a, b):
        if isinstance(a, str) or isinstance(b, str):
            return " (untuk menyambung teks gunakan + dengan teks, atau tulis(...))"
        return ""

    def equal(self, a, b):
        if is_number(a) and is_number(b):
            return float(a) == float(b)
        if type(a) is not type(b) and not (is_number(a) and is_number(b)):
            if a is None or b is None:
                return a is b
            if isinstance(a, bool) or isinstance(b, bool):
                return a is b
            return False
        return a == b

    def compare(self, a, b, node=None):
        if is_number(a) and is_number(b):
            return (float(a) > float(b)) - (float(a) < float(b))
        if isinstance(a, str) and isinstance(b, str):
            return (a > b) - (a < b)
        raise self.err(TypeErrorMotion,
                       f"tidak bisa membandingkan {type_name(a)} dengan {type_name(b)}", node)

    def e_Logical(self, node: A.Logical):
        left = self.eval(node.left)
        if node.op == "and":
            return self.eval(node.right) if truthy(left) else left
        if node.op == "or":
            return left if truthy(left) else self.eval(node.right)
        # ??
        if left is None:
            return self.eval(node.right)
        return left

    def e_Ternary(self, node: A.Ternary):
        return self.eval(node.then) if truthy(self.eval(node.cond)) else self.eval(node.other)

    def e_Member(self, node: A.Member):
        obj = self.eval(node.obj)
        if isinstance(obj, EnumType):
            try:
                return obj.get(node.name)
            except MotionError as exc:
                raise self.err(type(exc), exc.message, node) from None
        try:
            return get_member(obj, node.name)
        except MotionError as exc:
            raise self.err(type(exc), exc.message, node) from None

    def e_Index(self, node: A.Index):
        obj = self.eval(node.obj)
        idx = self.eval(node.index)
        if isinstance(obj, list):
            if not is_number(idx):
                raise self.err(TypeErrorMotion, "indeks daftar harus angka", node)
            i = int(idx)
            if i < 0:
                i += len(obj)
            if i < 0 or i >= len(obj):
                raise self.err(RuntimeMotionError,
                               f"indeks {int(idx)} di luar daftar (panjang {len(obj)})", node)
            return obj[i]
        if isinstance(obj, str):
            i = int(idx) if is_number(idx) else 0
            if i < 0:
                i += len(obj)
            if 0 <= i < len(obj):
                return obj[i]
            raise self.err(RuntimeMotionError, f"indeks {i} di luar teks", node)
        if isinstance(obj, dict):
            key = str(idx)
            if key in obj:
                return obj[key]
            raise self.err(RuntimeMotionError, f"kunci '{key}' tidak ada di objek", node)
        if isinstance(obj, Scene):
            if is_number(idx):
                i = int(idx)
                if 0 <= i < len(obj.elements):
                    return obj.elements[i]
                raise self.err(RuntimeMotionError, "indeks elemen di luar adegan", node)
        raise self.err(TypeErrorMotion, f"tidak bisa mengindeks {type_name(obj)}", node)

    def e_RangeExpr(self, node: A.RangeExpr):
        start = self.eval(node.start)
        end = self.eval(node.end)
        self._need_numbers("..", start, end, node)
        return RangeValue(start, end)

    def e_Lambda(self, node: A.Lambda):
        return MotionFunction(node, self.scope, "lambda")

    def e_NewExpr(self, node: A.NewExpr):
        struct = None
        try:
            struct = self.scope.get("__struct_" + node.type_name)
        except KeyError:
            raise self.err(RuntimeMotionError, f"struct '{node.type_name}' belum dideklarasikan", node) from None
        from .values import Instance
        inst = Instance(node.type_name)
        for key in [f[0] for f in struct.fields]:
            inst.fields[key] = None
        args = [self.eval(a) for a in node.args]
        field_names = [f[0] for f in struct.fields]
        if len(args) == 1 and isinstance(args[0], dict):
            for k, v in args[0].items():
                inst.fields[k] = v
        else:
            for name, val in zip(field_names, args):
                inst.fields[name] = val
        return inst

    def e_Call(self, node: A.Call):
        callee = self.eval(node.callee)
        args = [self.eval(a) for a in node.args]
        kwargs = {k: self.eval(v) for k, v in getattr(node, "kwargs", {}).items()}
        return self.call(callee, args, node, kwargs)

    def call(self, callee, args, node=None, kwargs=None):
        kwargs = kwargs or {}
        if isinstance(callee, BoundMethod):
            try:
                return callee(*args, **kwargs)
            except MotionError:
                raise
            except (TypeError, KeyError, ValueError, IndexError, AttributeError) as exc:
                raise self.err(RuntimeMotionError,
                               f"panggilan {callee.name}() gagal: {exc}", node) from None
        if isinstance(callee, MotionFunction):
            return self.call_user_fn(callee, args, node, kwargs)
        if callable(callee):
            try:
                return callee(*args, **kwargs)
            except MotionError:
                raise
            except TypeError as exc:
                name = getattr(callee, "__name__", "fungsi")
                msg = str(exc)
                if kwargs and "unexpected keyword" in msg:
                    try:
                        return callee(*args, **{_alias_kw(k): v for k, v in kwargs.items()})
                    except TypeError:
                        pass
                raise self.err(TypeErrorMotion,
                               f"argumen {name}() tidak cocok: {exc}", node) from None
            except (ValueError, KeyError, ZeroDivisionError, OverflowError) as exc:
                raise self.err(RuntimeMotionError,
                               f"fungsi gagal dijalankan: {exc}", node) from None
        raise self.err(TypeErrorMotion,
                       f"nilai bertipe {type_name(callee)} tidak bisa dipanggil sebagai fungsi", node)

    def call_user_fn(self, fn: MotionFunction, args, node=None, kwargs=None):
        kwargs = dict(kwargs or {})
        decl = fn.decl
        scope = Scope(fn.closure)
        # lambda menyimpan params sebagai list[str]; fn biasa menyimpan tuple 3-elemen
        raw_params = decl.params
        params = [(p, None, None) if isinstance(p, str) else p for p in raw_params]
        names = [p[0] for p in params]
        for k in kwargs:
            if k not in names:
                raise self.err(RuntimeMotionError,
                               f"fungsi '{fn.name}' tidak punya parameter '{k}' "
                               f"(parameter: {', '.join(names) or 'kosong'})", node)
        if len(args) > len(params):
            raise self.err(RuntimeMotionError,
                           f"fungsi '{fn.name}' dipanggil dengan terlalu banyak argumen "
                           f"({len(args)} diberikan, fungsi butuh {len(params)})", node)
        filled: list[object] = list(args)
        for pname, ptype, default in params[len(args):]:
            if pname in kwargs:
                filled.append(kwargs.pop(pname))
            elif default is not None:
                filled.append(_MISSING)
            else:
                raise self.err(RuntimeMotionError,
                               f"fungsi '{fn.name}' butuh argumen '{pname}'", node)
        for i, (pname, ptype, default) in enumerate(params):
            value = filled[i]
            if value is _MISSING:
                value = self.eval_in(default, scope)
            if ptype:
                self.check_type(ptype, value, node or decl)
            scope.define(pname, value)
        self.fn_depth += 1
        try:
            if isinstance(decl.body, A.Block):
                return self.exec_block(decl.body.body, scope)
            return self.eval_in(decl.body, scope)
        except ReturnSignal as sig:
            return sig.value
        except BreakSignal:
            raise self.err(RuntimeMotionError, "break di luar loop", node)
        except ContinueSignal:
            raise self.err(RuntimeMotionError, "continue di luar loop", node)
        finally:
            self.fn_depth -= 1
        return None

    def eval_in(self, node, scope: Scope):
        old = self.scope
        self.scope = scope
        try:
            return self.eval(node)
        finally:
            self.scope = old

    # ------------------------------------------------------------------
    def run_source(self):
        program = parse(self.source, self.filename)
        return self.run(program)


class RangeValue:
    """Rentang angka `0..10` (end eksklusif, seperti Rust)."""

    __slots__ = ("start", "end")

    def __init__(self, start, end):
        self.start = float(start)
        self.end = float(end)

    def iter_values(self):
        i = self.start
        if self.start <= self.end:
            while i < self.end - 1e-9:
                yield i
                i += 1
        else:
            while i > self.end + 1e-9:
                yield i
                i -= 1

    def __repr__(self):
        return f"<rentang {fmt(self.start)}..{fmt(self.end)}>"


def run_file(path: str, max_steps: int = 20_000_000) -> Env:
    with open(path, "r", encoding="utf-8") as fh:
        source = fh.read()
    interp = Interpreter(path, source, max_steps=max_steps)
    try:
        return interp.run_source()
    except MotionError as exc:
        raise interp.wrap(exc) from None


def run_source(source: str, filename: str = "<script>", max_steps: int = 20_000_000) -> Env:
    interp = Interpreter(filename, source, max_steps=max_steps)
    try:
        return interp.run_source()
    except MotionError as exc:
        raise interp.wrap(exc) from None
