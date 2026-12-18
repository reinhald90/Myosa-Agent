#!/usr/bin/env python3
"""Kirim file video ke Telegram lewat sendVideo (bukan sendDocument).

Kenapa ada: alat bawaan `telegram_kirim` mengirim berkas non-gambar dengan
sendDocument. MP4 tanpa audio yang dikirim sebagai dokumen ditampilkan
Telegram seperti GIF/animasi (autoplay, tanpa kontrol pemutar). Skrip ini
memakai sendVideo + menambahkan track audio senyap bila belum ada, sehingga
video tampil dengan kontrol pemutar biasa.

Pemakaian:
    ./.venv-browser/bin/python tools/tg_video.py file.mp4 ["caption"]
"""
import json
import os
import subprocess
import sys
import urllib.request

CFG = "/root/.myosa/telegram.json"
FFMPEG = ("/root/Myosa-Agent/.venv-browser/lib/python3.12/site-packages/"
          "imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2")
BND = "----myosaboundary"


def punya_audio(path):
    """True kalau file punya minimal satu stream audio."""
    try:
        out = subprocess.run(
            [FFMPEG, "-hide_banner", "-i", path],
            capture_output=True, text=True, timeout=60
        ).stderr
        return "Stream #0:1" in out and "Audio:" in out
    except Exception:
        return False


def tambah_audio_senyap(src, dst):
    """Buat salinan dengan track audio AAC senyap (video tidak di-reencode)."""
    cmd = [
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
        "-i", src, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-shortest", "-c:v", "copy", "-c:a", "aac", "-b:a", "32k",
        "-movflags", "+faststart", dst,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg gagal: " + (r.stderr or "")[:300])
    return dst


def kirim(path, caption=""):
    cfg = json.load(open(CFG))
    token = cfg["token"]
    chat_ids = cfg["chat_ids"]
    data = open(path, "rb").read()
    for cid in chat_ids:
        parts = []
        fields = {
            "chat_id": str(cid),
            "caption": caption[:1000],
            "supports_streaming": "true",
        }
        for k, v in fields.items():
            parts.append(
                f'--{BND}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
            )
        fname = os.path.basename(path)
        parts.append(
            f'--{BND}\r\nContent-Disposition: form-data; name="video"; '
            f'filename="{fname}"\r\nContent-Type: video/mp4\r\n\r\n'.encode()
            + data + b"\r\n"
        )
        parts.append(f"--{BND}--\r\n".encode())
        body = b"".join(parts)
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendVideo",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={BND}"},
        )
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                j = json.loads(r.read().decode())
        except Exception as e:
            detail = ""
            try:
                detail = e.read().decode()[:300]
            except Exception:
                pass
            return False, f"gagal ke chat {cid}: {getattr(e, 'code', e)} {detail}"
        if not j.get("ok"):
            return False, f"Telegram menolak: {j}"
        v = (j.get("result") or {}).get("video") or {}
        print(f"OK chat {cid} | message_id {(j.get('result') or {}).get('message_id')} "
              f"| mime {v.get('mime_type')} | durasi {v.get('duration')}s")
    return True, "selesai"


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    src = sys.argv[1]
    caption = sys.argv[2] if len(sys.argv) > 2 else ""
    if not os.path.isfile(src):
        print("ERROR: file tidak ada:", src)
        return 2
    kirim_path = src
    if not punya_audio(src):
        tmp = os.path.join(os.path.dirname(os.path.abspath(src)),
                           "kirim-" + os.path.basename(src))
        print("menambah audio senyap agar tampil sebagai video...")
        tambah_audio_senyap(src, tmp)
        kirim_path = tmp
    ok, msg = kirim(kirim_path, caption)
    print(("OK: " if ok else "GAGAL: ") + msg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
