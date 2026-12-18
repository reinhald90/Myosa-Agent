# Login manual lewat browser remote (noVNC)

Panduan singkat: login ke situs yang butuh akun (Google, GitHub, dll.) **tanpa
pernah menyerahkan sandimu** ke Myosa. Sandi, captcha, dan 2FA kamu ketik sendiri
di dalam browser yang berjalan di VPS, lalu Myosa memakai hasil sesinya.

## Cara pakai

**1. Di laptopmu**, buka terminal dan buat terowongan SSH:

```bash
ssh -L 6080:127.0.0.1:6080 root@167.71.223.167
```

Biarkan terminal itu terbuka.

**2. Di terminal lain (di VPS),** jalankan Chromium tampil:

```bash
cd /root/Myosa-Agent
.venv-browser/bin/python myosa-login https://accounts.google.com/signin
```

**3. Di browser laptopmu**, buka:

```
http://127.0.0.1:6080/vnc.html
```

Kamu akan melihat layar VPS. Klik, lalu login seperti biasa. Ketik sandi dan
kode 2FA langsung di sana.

**4. Setelah selesai**, tutup jendela Chromium, atau tekan `Ctrl+C` di terminal
langkah 2. Sesi (cookie) tersimpan otomatis.

**5. Myosa bisa memakai sesinya:**

```bash
.venv-browser/bin/python browser.py --profile default open https://mail.google.com
```

## Keamanan

| Aspek | Kondisi |
|---|---|
| noVNC terikat | `127.0.0.1:6080` |
| VNC terikat | `127.0.0.1:5900` + `[::]:5900` |
| Perlindungan sebenarnya | **ufw**: policy INPUT `DROP` untuk IPv4 & IPv6, tanpa aturan izin 5900/6080 |
| Akses | hanya lewat terowongan SSH milikmu |
| Sandi kamu | diketik di dalam Chromium, **tidak pernah** dibaca Myosa |
| Penyimpanan sesi | `/root/.myosa/browser/default` |
| Password VNC | tidak dipakai (`-nopw`) |

> **Penting:** opsi `-no6` pada x11vnc 0.9.16 **tidak** menutup listener IPv6
> (`[::]:5900` tetap muncul di `ss`). Yang benar-benar menahan akses dari internet
> adalah firewall ufw dengan policy `DROP`. **Jangan** menambah aturan ufw untuk
> port 5900/6080, dan jangan menonaktifkan ufw, selama VNC tanpa sandi aktif.
>
> Sudah diuji dari server lain: port 5900 dan 6080 **tidak terjangkau** dari luar.

## Membatalkan

```bash
systemctl disable --now novnc x11vnc xvfb
```

## Kalau terowongan gagal

- `bind: Address already in use` → port 6080 di laptopmu sudah dipakai. Pakai
  port lain: `ssh -L 6081:127.0.0.1:6080 ...` lalu buka `http://127.0.0.1:6081/vnc.html`.
- Layar hitam → pastikan Chromium sedang jalan (langkah 2).
- `Connection refused` → cek `systemctl status novnc x11vnc xvfb` di VPS.

## Layanan terkait

| Service | Fungsi | Port |
|---|---|---|
| `xvfb.service` | layar virtual 1440x900 | — |
| `x11vnc.service` | berbagi layar itu | `127.0.0.1:5900` |
| `novnc.service` | web VNC | `127.0.0.1:6080` |
