# -*- coding: utf-8 -*-
"""Optimalkan gambar Pinterest: batasi dimensi & kompresi agar PDF ringan."""
import json
import os

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "assets")
DST = os.path.join(HERE, "assets_opt")
MAX_SIDE = 1400
QUALITY = 82

os.makedirs(DST, exist_ok=True)
manifest = json.load(open(os.path.join(HERE, "gambar_manifest.json"), encoding="utf-8"))
out = []
for item in manifest:
    src = os.path.join(HERE, item["file"])
    im = Image.open(src).convert("RGB")
    im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    name = os.path.basename(item["file"])
    dst = os.path.join(DST, name)
    im.save(dst, "JPEG", quality=QUALITY, optimize=True, progressive=True)
    rec = dict(item)
    rec["file"] = os.path.relpath(dst, HERE)
    rec["w"], rec["h"] = im.size
    out.append(rec)
    print("%-34s %4dx%-4d -> %6.1f KB" % (name, im.width, im.height, os.path.getsize(dst) / 1024))

json.dump(out, open(os.path.join(HERE, "gambar_manifest_opt.json"), "w"), ensure_ascii=False, indent=2)
print("total:", round(sum(os.path.getsize(os.path.join(HERE, r["file"])) for r in out) / 1e6, 2), "MB")
