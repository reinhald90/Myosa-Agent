"""Tes Motion Script — jalankan: python3 -m pytest tests -q  (atau python3 tests/test_motion.py)"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from motion.errors import MotionError, ParseError, RuntimeMotionError, TypeErrorMotion
from motion.interpreter import run_source
from motion.render import render_at
from motion.scene import Element, Scene


def run(src: str):
    return run_source(src, "<uji>")


# ---------------------------------------------------------------------------
# lexer & parser
# ---------------------------------------------------------------------------
def test_lexer_number_and_string():
    env = run_source('tulis(12 + 0.5)\ntulis("a" + "b")')
    assert env.output == ["12.5", "ab"]


def test_template_string():
    env = run_source('let nama = "dunia"\ntulis(`halo ${nama}!`)')
    assert env.output == ["halo dunia!"]


def test_comments_ignored():
    env = run_source("// komentar\ntulis(1) # lain\n/* blok\n   multi */\ntulis(2)")
    assert env.output == ["1", "2"]


def test_indent_style_block():
    env = run_source("let x = 0\nif true {\n  x = 5\n}\ntulis(x)")
    assert env.output == ["5"]


def test_parse_error_has_location():
    try:
        run_source("let x = ")
        raise AssertionError("seharusnya gagal")
    except ParseError as exc:
        assert exc.line == 1
        assert "SyntaxError" in exc.pretty()


# ---------------------------------------------------------------------------
# tipe & aritmetika
# ---------------------------------------------------------------------------
def test_arithmetic_precedence():
    env = run_source("tulis(2 + 3 * 4)\ntulis((2 + 3) * 4)\ntulis(2 ** 3 ** 2)")
    assert env.output == ["14", "20", "512"]


def test_division_by_zero_is_error():
    try:
        run_source("tulis(1 / 0)")
        raise AssertionError("harus gagal")
    except RuntimeMotionError as exc:
        assert "nol" in exc.message


def test_string_concat_with_number():
    env = run_source('tulis("skor: " + 10)')
    assert env.output == ["skor: 10"]


def test_type_check_on_param():
    try:
        run_source("fn f(a: num) -> num { return a }\nf(\"teks\")")
        raise AssertionError("harus gagal")
    except TypeErrorMotion as exc:
        assert "num" in exc.message


def test_const_cannot_reassign():
    try:
        run_source("const a = 1\na = 2")
        raise AssertionError("harus gagal")
    except RuntimeMotionError as exc:
        assert "const" in exc.message


# ---------------------------------------------------------------------------
# kontrol alur
# ---------------------------------------------------------------------------
def test_while_break_continue():
    src = """
    let total = 0
    let i = 0
    while i < 10 {
      i += 1
      if i % 2 == 0 { continue }
      if i > 7 { break }
      total += i
    }
    tulis(total)
    """
    assert run(src).output == ["16"]


def test_for_over_range():
    env = run_source("let s = 0\nfor i in 0..5 { s += i }\ntulis(s)")
    assert env.output == ["10"]


def test_for_over_list_and_len():
    env = run_source('let d = [1, 2, 3]\nlet s = 0\nfor x in d { s += x }\ntulis(s, d.panjang)')
    assert env.output == ["6 3"]


def test_recursive_function():
    src = """
    fn fakt(n: num) -> num {
      if n <= 1 { return 1 }
      return n * fakt(n - 1)
    }
    tulis(fakt(6))
    """
    assert run(src).output == ["720"]


def test_default_and_named_args():
    src = """
    fn sapa(nama: teks = "dunia") -> teks { return "halo " + nama }
    tulis(sapa())
    tulis(sapa(nama = "myosa"))
    """
    assert run(src).output == ["halo dunia", "halo myosa"]


def test_try_catch():
    src = """
    try {
      throw "rusak"
    } catch (e) {
      tulis("tertangkap:", e)
    }
    """
    assert run(src).output == ["tertangkap: rusak"]


def test_infinite_loop_guard():
    try:
        run_source("loop { let x = 1 }", )
        raise AssertionError("harus gagal")
    except MotionError as exc:
        assert "terlalu" in exc.message or "langkah" in exc.message


# ---------------------------------------------------------------------------
# animasi
# ---------------------------------------------------------------------------
def test_scene_and_sequential_animation():
    src = """
    adegan(400, 300)
    let b = lingkaran(50, 150, 20, {isi: "#fff"})
    b.pindah(350, 150, 1.0, "linear")
    b.pindah(200, 150, 1.0, "linear")
    """
    sc = run(src).scene
    assert isinstance(sc, Scene)
    assert abs(sc.duration - 2.0) < 1e-6
    el = sc.elements[0]
    assert abs(float(el.value_at("cx", 0.5)) - 200) < 1e-6   # tengah animasi 1
    assert abs(float(el.value_at("cx", 2.0)) - 200) < 1e-6   # akhir animasi 2
    assert abs(float(el.value_at("cx", 1.0)) - 350) < 1e-6


def test_parallel_between_elements():
    src = """
    adegan(400, 300)
    let a = lingkaran(0, 0, 10)
    let b = kotak(0, 0, 10, 10)
    a.pindah(100, 0, 1.0)
    b.pindah(0, 100, 1.0)
    """
    sc = run(src).scene
    assert abs(sc.duration - 1.0) < 1e-6


def test_delay_per_element():
    src = """
    adegan(400, 300)
    let a = lingkaran(0, 0, 10)
    a.tunda(0.5)
    a.pindah(100, 0, 1.0)
    """
    sc = run(src).scene
    el = sc.elements[0]
    assert abs(float(el.value_at("cx", 0.5) or 0) - 0.0) < 1e-9
    assert abs(float(el.value_at("cx", 1.5)) - 100) < 1e-6
    assert abs(sc.duration - 1.5) < 1e-6


def test_easing_monotonic_endpoints():
    src = """
    adegan(400, 300)
    let a = lingkaran(0, 0, 10)
    a.animasi({r: 100}, 1.0, "easeOutBounce")
    """
    el = run(src).scene.elements[0]
    assert abs(float(el.value_at("r", 0.0)) - 10) < 1e-6
    assert abs(float(el.value_at("r", 1.0)) - 100) < 1e-6


def test_gradient_fill_renders():
    src = """
    adegan(200, 200)
    let b = kotak(0, 0, 200, 200, {isi: gradien_linear(["#000", "#fff"], 90)})
    """
    sc = run(src).scene
    svg = render_at(sc, 0.0)
    assert "linearGradient" in svg
    assert "url(#" in svg


def test_svg_has_dimensions_and_background():
    sc = run("adegan(320, 240, latar = \"#123456\")").scene
    svg = render_at(sc, 0.0)
    assert 'width="320"' in svg and 'height="240"' in svg
    assert "#123456" in svg


def test_text_reveal():
    src = """
    adegan(400, 200)
    let t = teks(200, 100, "abcdefghij")
    t.tulis_ulang(cps = 10)
    """
    sc = run(src).scene
    el = sc.elements[0]
    awal = render_at(sc, 0.0)
    akhir = render_at(sc, 1.2)
    assert "abcdefghij" not in awal      # belum terungkap di awal
    assert "abcdefghij" in akhir         # sudah penuh di akhir


def test_math_module():
    env = run_source("import math\ntulis(math.akar(16), math.bulat(2.6))")
    assert env.output == ["4 3"]


def test_color_module():
    env = run_source('import warna\ntulis(warna.terang("#000000", 1.0))')
    assert env.output[0].lower() in ("#ffffff", "rgb(255,255,255)")


def test_list_methods():
    src = """
    let d = [3, 1, 2]
    d.urut()
    tulis(d.gabung(","))
    tulis(d.jumlah())
    """
    assert run(src).output == ["1,2,3", "6"]


def test_string_methods():
    env = run_source('tulis("abc".besar(), "ABC".kecil(), "a,b".pisah(",").panjang)')
    assert env.output == ["ABC abc 2"]


def test_struct_new():
    src = """
    struct Titik { x: num, y: num }
    let t = new Titik(3, 4)
    tulis(t.x + t.y)
    """
    assert run(src).output == ["7"]


# ---------------------------------------------------------------------------
# v1.1 — match / pola / enum / pipe / timeline
# ---------------------------------------------------------------------------
def test_match_literal_and_or():
    src = """
    fn cek(n) {
      match n {
        1 -> "satu"
        2 | 3 -> "dua-tiga"
        _ -> "lain"
      }
    }
    tulis(cek(1), cek(3), cek(9))
    """
    assert run(src).output == ["satu dua-tiga lain"]


def test_match_range_and_type():
    src = """
    fn kelas(n) {
      match n {
        1..10 -> "kecil"
        11..50 -> "sedang"
        angka -> "besar"
        _ -> "bukan angka"
      }
    }
    tulis(kelas(5), kelas(30), kelas(999), kelas("x"))
    """
    assert run(src).output == ["kecil sedang besar bukan angka"]


def test_match_list_rest_and_object():
    src = """
    match [1, 2, 3] {
      [kepala, ..sisa] -> tulis(`kepala=${kepala} sisa=${sisa}`)
      _ -> tulis("kosong")
    }
    match {x: 2, y: 8} {
      {x: a, y: b} -> tulis(a + b)
      _ -> tulis(0)
    }
    """
    out = run(src).output
    assert out[0] == "kepala=1 sisa=[2, 3]"
    assert out[1] == "10"


def test_match_guard():
    src = """
    fn tanda(n) {
      match n {
        angka if n < 0 -> "negatif"
        angka if n == 0 -> "nol"
        _ -> "positif"
      }
    }
    tulis(tanda(-4), tanda(0), tanda(9))
    """
    assert run(src).output == ["negatif nol positif"]


def test_match_no_branch_raises():
    src = """
    match 7 {
      1 -> tulis("satu")
    }
    """
    try:
        run(src)
    except RuntimeMotionError as exc:
        assert "tidak ada pola" in str(exc)
    else:
        raise AssertionError("match tanpa cabang cocok seharusnya error")


def test_enum_plain_and_callable():
    src = """
    enum Warna { Merah, Hijau }
    enum Bentuk { Segi(n), Bulat(r) }
    tulis(Warna.Merah.variant)
    tulis(Warna.Merah == Warna.Merah)
    tulis(Warna.Merah == Warna.Hijau)
    let s = Bentuk.Segi(4)
    tulis(s.n)
    tulis(s.variant)
    """
    assert run(src).output == ["Merah", "true", "false", "4", "Segi"]


def test_enum_in_match():
    src = """
    enum Bentuk { Segi(n), Bulat(r), Kosong }
    fn luas(b) {
      match b {
        Bentuk.Segi(s) -> s * s
        Bentuk.Bulat(r) -> 3 * r * r
        Bentuk.Kosong -> 0
        _ -> -1
      }
    }
    tulis(luas(Bentuk.Segi(3)))
    tulis(luas(Bentuk.Bulat(2)))
    tulis(luas(Bentuk.Kosong))
    """
    assert run(src).output == ["9", "12", "0"]


def test_pipe_operator():
    src = """
    let ganda = fn(n) => n * 2
    tulis(21 |> ganda)
    tulis(5 |> (fn(n) => n + 1) |> (fn(n) => n * 10))
    tulis(3 |> (fn(a, b) => a - b)(10, _))
    """
    assert run(src).output == ["42", "60", "7"]


def test_parallel_and_serial_timeline():
    par = """
    adegan(400, 300)
    let a = lingkaran(50, 150, 20)
    let b = lingkaran(350, 150, 20)
    paralel {
      a.pindah(350, 150, 1.0)
      b.pindah(50, 150, 1.0)
    }
    tulis(total())
    """
    ser = """
    adegan(400, 300)
    let a = lingkaran(50, 150, 20)
    let b = lingkaran(350, 150, 20)
    seri {
      a.pindah(350, 150, 1.0)
      b.pindah(50, 150, 1.0)
    }
    tulis(total())
    """
    assert run(par).output == ["1"]
    assert run(ser).output == ["2"]


def test_return_outside_function_errors():
    try:
        run("return 1")
    except RuntimeMotionError as exc:
        assert "return" in str(exc)
    else:
        raise AssertionError("return di luar fungsi seharusnya error")


# ---------------------------------------------------------------------------
# runner manual
# ---------------------------------------------------------------------------
def main() -> int:
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    gagal = 0
    for name, fn in tests:
        try:
            fn()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001
            gagal += 1
            print(f"  GAGAL {name}: {type(exc).__name__}: {exc}")
    print(f"\n{len(tests) - gagal}/{len(tests)} tes lulus")
    return 1 if gagal else 0


if __name__ == "__main__":
    raise SystemExit(main())
