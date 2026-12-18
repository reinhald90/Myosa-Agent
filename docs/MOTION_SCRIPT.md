# Motion Script v1.1 — Panduan Bahasa

Bahasa animasi yang menggabungkan sintaks Python, Rust, TypeScript, dan C/C++.
Satu file `.motion` bisa langsung dirender ke SVG, PNG, GIF, atau MP4.

```bash
python3 -m motion run   skrip.motion      # jalankan, tampilkan ringkasan
python3 -m motion check skrip.motion      # periksa sintaks
python3 -m motion anim  skrip.motion -o a.svg   # SVG beranimasi
python3 -m motion gif   skrip.motion -o a.gif
python3 -m motion mp4   skrip.motion -o a.mp4
python3 -m motion live  skrip.motion      # pratinjau di browser
```

---

## 1. Dasar

```motion
adegan(720, 480, latar = "#0b1020")

let bola = lingkaran(120, 240, 34, {isi: "#38bdf8"})
const WAKTU = 1.2
let mut hitung = 0

bola.pindah(360, 240, WAKTU, "easeInOut")
```

- `let` — variabel, `let mut` — variabel yang boleh diubah, `const` — konstanta.
- Komentar: `//`, `#`, atau `/* ... */`.
- Tipe opsional gaya Rust: `fn tambah(a: angka, b: angka) -> angka { ... }`.
- Blok pakai `{ }`; badan indentasi gaya Python juga diterima.

---

## 2. Match & pola (baru di v1.1)

`match` memilih cabang pertama yang polanya cocok.

```motion
match nilai {
  0 -> "nol"
  1 | 2 | 3 -> "kecil"
  4..10 -> "sedang"
  angka -> `angka lain: ${nilai}`
  _ -> "tak dikenal"
}
```

**Jenis pola:**

| Pola | Contoh | Cocok dengan |
|---|---|---|
| wildcard | `_` | apa saja |
| binding | `x`, `angka` | apa saja, nama diikat |
| literal | `1`, `"halo"`, `true`, `null` | nilai sama |
| rentang | `1..5` | angka dalam rentang (inklusif) |
| tipe | `angka`, `teks`, `daftar`, `objek`, `kosong`, `logika`, `fungsi`, `enum` | nilai bertipe itu |
| atau | `1 \| 2 \| "dua"` | salah satu |
| daftar | `[a, b]`, `[kepala, ..sisa]`, `[awal, ..tengah, akhir]` | daftar/teks |
| objek | `{x, y}`, `{x: a, y: b}`, `{x, ..sisa}` | objek dengan kunci itu |
| enum | `Warna.Merah`, `Bentuk.Segi(n)` | varian enum (dengan isi) |

**Guard** — syarat tambahan pada cabang:

```motion
fn tanda(n) {
  match n {
    angka if n < 0 -> "negatif"
    angka if n == 0 -> "nol"
    _ -> "positif"
  }
}
```

**Nilai balik.** `case x -> ekspresi` mengembalikan nilai bila `match` dipakai
di dalam fungsi. Pada level atas, hasilnya hanya dievaluasi (efek samping tetap jalan).

```motion
fn luas(b) {
  match b {
    Bentuk.Segi(s) -> s * s
    Bentuk.Bulat(r) -> 3.14 * r * r
  }
}
```

Bila tidak ada cabang yang cocok dan tidak ada `_`, runtime melempar error
dengan menyebut nilai yang gagal dicocokkan.

---

## 3. Enum (baru di v1.1)

```motion
enum Warna { Merah, Hijau, Biru }
enum Bentuk { Segi(n), Bulat(r), Kosong }

tulis(Warna.Merah.variant)      // "Merah"
tulis(Warna.Merah == Warna.Merah)  // true
tulis(Warna.Merah == Warna.Hijau)  // false

let s = Bentuk.Segi(4)
tulis(s.n)        // 4
tulis(s.variant)  // "Segi"
tulis(s.fields)   // ["n"]
```

- Varian tanpa field adalah nilai langsung (`Warna.Merah`).
- Varian ber-field dipanggil seperti fungsi (`Bentuk.Segi(4)`), bisa juga
  dengan nama: `Bentuk.Segi(n = 4)`.
- Properti: `variant`/`varian`, `enum`/`tipe`, `fields`, `data`, dan nama field-nya.
- Perbandingan `==` membandingkan nama enum, nama varian, dan isi field.

---

## 4. Operator pipe `|>` (baru di v1.1)

Nilai di kiri disisipkan sebagai argumen **pertama** fungsi di kanan.

```motion
let ganda = fn(n) => n * 2
tulis(21 |> ganda)                  // 42

tulis(5 |> (fn(n) => n + 1) |> (fn(n) => n * 10))   // 60
```

Pakai `_` untuk menaruh nilai di posisi lain:

```motion
tulis(3 |> (fn(a, b) => a - b)(10, _))   // 7  → 10 - 3
```

Pipe mengikat **paling lemah** (seperti F#). Artinya `a |> f + 1` dibaca sebagai
`a |> (f + 1)`, bukan `(a |> f) + 1`. Kalau ingin menambah hasilnya, pakai kurung:

```motion
tulis((5 |> ganda) + 1)   // 11
```

---

## 5. Timeline: `paralel` dan `seri` (baru di v1.1)

Secara bawaan animasi berbeda elemen **sudah** berjalan bersamaan, dan animasi
pada elemen yang sama berjalan berurutan. Dua blok ini membuat maksud itu eksplisit.

```motion
paralel {
  judul.tulis_ulang("fase: tengah")
  bola.pindah(360, 240, 1.2)
  kubus.putar(180, 1.2)
}
```

| Blok | Arti | Durasi total |
|---|---|---|
| `paralel { ... }` | semua pernyataan mulai dari detik yang sama | selama animasi terpanjang |
| `seri { ... }` | tiap pernyataan menunggu animasi sebelumnya selesai | jumlah semua durasi |

Contoh nyata (dua animasi 1 detik):

```motion
paralel { a.pindah(350, 150, 1.0)  b.pindah(50, 150, 1.0) }   // total 1.0
seri    { a.pindah(350, 150, 1.0)  b.pindah(50, 150, 1.0) }   // total 2.0
```

`semua { ... }` adalah alias `paralel`.

---

## 6. Fungsi

```motion
fn tambah(a: angka, b: angka = 0) -> angka {
  return a + b
}

fn kuadrat(x) => x * x          // badan ekspresi
let kali3 = fn(n) => n * 3      // lambda

tulis(tambah(2, 3))   // 5
```

Bila badan fungsi berupa blok tanpa `return`, nilai yang dikembalikan adalah
hasil pernyataan terakhir (berguna untuk `match`).

---

## 7. Bekerja dengan elemen

```motion
let b = lingkaran(100, 100, 40, {isi: "#38bdf8", cahaya: 16})

b.pindah(300, 200, 0.8, "easeOutBack")
b.pudar(0.2, 0.4)
b.besar(1.4, 0.3)
b.putar(90, 0.5)
b.muncul().hilang()
```

Bentuk dasar: `lingkaran`, `kotak`, `teks`, `garis`, `jalur`, `poligon`,
`bintang`, `hati`, `gambar`, `grup`.
Efek: `animasi`, `gerak`, `pindah`, `geser`, `pudar`, `muncul`, `hilang`,
`besar`, `putar`, `warna`, `pantul`, `denyut`, `getir`, `cahaya`, `tulis_ulang`.

Waktu adegan: `sekarang()` (detik berjalan), `total()` (durasi saat ini),
`tunggu(detik)` (majukan jam).

---

## 8. Contoh lengkap

Lihat folder `examples/`:

| File | Isi |
|---|---|
| `01_halo.motion` | dasar: teks & lingkaran |
| `02_parabola.motion` | lintasan parabola dengan `poligon` |
| `03_ledakan.motion` | partikel ledakan |
| `04_timeline.motion` | **enum + match + paralel + seri** (v1.1) |

```bash
python3 -m motion gif examples/04_timeline.motion -o out/04_timeline.gif
```

---

## 9. Uji

```bash
python3 tests/test_motion.py      # 39 tes
# atau: python3 -m pytest tests -q
```

Cakupan: lexer, parser, template string, fungsi rekursif, struct, try/catch,
animasi, ekspor SVG, serta fitur v1.1 (match, pola, enum, pipe, timeline).
