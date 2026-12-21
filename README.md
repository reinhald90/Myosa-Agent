<div align="center">

# Myosa Agent

**Asisten AI untuk terminal yang benar-benar mengeksekusi, bukan sekadar menyarankan.**

Agen CLI serbaguna: developer, engineer, sysadmin, analis keamanan, analis data,
dan asisten riset — semuanya bekerja langsung di mesin Linux kamu.

[![Rilis](https://img.shields.io/github/v/release/reinhald90/Myosa-Agent?label=versi&style=flat-square)](https://github.com/reinhald90/Myosa-Agent/releases/latest)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](#persyaratan)
[![Lisensi](https://img.shields.io/badge/lisensi-MIT-7C6CF0?style=flat-square)](#lisensi)

</div>

---

## Ringkasan

Myosa Agent adalah agen AI berbasis terminal (Python + Rich) yang memakai model
OpenAI-compatible. Ia membaca berkas, menjalankan perintah, menelusuri web,
mengelola VPS, dan bekerja dalam tim sub-agen — dengan kontrol izin berlapis.

## Fitur utama

| Bidang | Kemampuan |
|---|---|
| **Berkas & kode** | Baca/tulis/edit, pencarian rekursif, diff, pencadangan otomatis `.bak` |
| **Perintah & sistem** | Shell non-interaktif, status layanan, port, log, disk, proses teratas |
| **Server remote** | Eksekusi lewat SSH ke host terdaftar, transfer berkas |
| **Web** | Pencarian, pembacaan halaman, diagnostik situs, DNS, sertifikat TLS |
| **Keamanan (defensif)** | Audit, hardening review, analisis log, shield dengan fail2ban |
| **Tim sub-agen** | Hingga 6 peran paralel (arsitek, peneliti, 2 pembangun, penguji, keamanan) |
| **Gambar** | Melukis ilustrasi/logo/poster lewat SVG, render ke PNG |
| **Lanjutan** | Plugin lokal, catatan persisten, undo, mode otonom |

## Tanpa batas langkah

Sejak **v7.1.0**, agen tidak lagi berhenti karena kehabisan langkah:

- `MAX_STEPS = 0` berarti **tanpa batas** (dibaca dari `~/.myosa/config.json`).
- Mode `/deep` tidak lagi memasang batas 25/30/45 langkah.
- Sub-agen paralel dan mode otonom ikut tanpa batas langkah.

Kendali manual tersedia lewat perintah `/batas`:

| Perintah | Efek |
|---|---|
| `/batas` | menampilkan status batas |
| `/batas 0` | tanpa batas (unlimited) |
| `/batas 60` | maksimal 60 langkah |
| `/batas -5` | dijepit menjadi 0 |

Nilai `/batas` tersimpan ke konfigurasi dan bertahan setelah program dijalankan ulang.

## Pemasangan

```bash
git clone https://github.com/reinhald90/Myosa-Agent.git
cd Myosa-Agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 myosa.py
```

Isi kunci API saat pertama dijalankan (`/key`), lalu pilih model dengan `/model`.

## Perintah penting

| Perintah | Fungsi |
|---|---|
| `/help` | daftar perintah |
| `/model`, `/models` | pilih dan lihat model |
| `/key` | atur kunci API penyedia |
| `/deep` | kedalaman berpikir: normal, dalam, ekstrem |
| `/batas` | atur batas langkah |
| `/izin` | tingkat izin L0–L3 |
| `/otonom` | mode otonom sampai tugas selesai |
| `/tim` | jalankan tim sub-agen |
| `/shield`, `/audit` | perlindungan dan audit server |
| `/version` | versi terpasang |

## Tingkat izin

| Level | Arti |
|---|---|
| **L0** | baca-saja |
| **L1** | normal — menulis berkas dengan konfirmasi |
| **L2** | kerja otomatis dalam batas aman |
| **L3** | penuh, termasuk operasi infrastruktur |

Aturan keras (tidak bisa dibuka lewat izin): menghapus root/home, memformat disk,
mematikan server/SSH/firewall, menghapus akun, menghapus log.

## Persyaratan

- Python **3.10+**
- Linux (diuji di Debian/Ubuntu)
- Kunci API penyedia model OpenAI-compatible
- Opsional: `ssh`, `git`, `fail2ban`, `ufw` untuk fitur infrastruktur

## Struktur

```
myosa.py          # agen inti: loop, tool, perintah, UI terminal
plugins/          # plugin lokal (~/.myosa/plugins)
~/.myosa/         # konfigurasi, sesi, catatan, catatan undo
```

## Lisensi

Dirilis di bawah **MIT License**.

---

<div align="center">

**Dibuat dan dipelihara oleh [Azure Tech](https://github.com/reinhald90) · [@reinhald90](https://github.com/reinhald90)**

</div>
