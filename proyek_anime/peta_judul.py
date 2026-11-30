# -*- coding: utf-8 -*-
"""Peta judul anime yang disebut di naskah -> berkas gambar Pinterest."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
M = json.load(open(os.path.join(HERE, "judul_manifest.json"), encoding="utf-8"))
BY_SLUG = {x["slug"]: x["file"] for x in M}

# slug hasil scrape (bagian depan nama file terpotong karena tr -cd)
JUDUL = [
    (4,  "Astro Boy / Tetsuwan Atom",         "strooyetsuwantomanime"),
    (5,  "Sazae-san",                         "azaesananime"),
    (6,  "Tetsujin 28-go",                    "tetsujin28"),
    (6,  "Cyborg 009",                        "yborg009anime"),
    (7,  "Mazinger Z",                         "azingeranime"),
    (7,  "Space Battleship Yamato",            "paceattleshipamatoanim"),
    (7,  "Mobile Suit Gundam",                 "obileuitundam1979anime"),
    (7,  "Gatchaman",                          "atchamananime"),
    (7,  "Candy Candy",                        "andyandyanime"),
    (8,  "Dallos (OVA)",                       "allos1983"),
    (8,  "Akira",                              "kira1988film"),
    (8,  "Nausicaa of the Valley of the Wind", "ausicaaalleyofind"),
    (9,  "My Neighbor Totoro",                 "yeighborotoro"),
    (9,  "Princess Mononoke",                  "rincessononoke"),
    (9,  "Spirited Away",                      "piritedway"),
    (10, "Sailor Moon",                        "ailoroon1992"),
    (10, "Neon Genesis Evangelion",            "eonenesisvangelion"),
    (11, "Fullmetal Alchemist",                "ullmetallchemist"),
    (11, "Death Note",                         "eathoteanime"),
]

# DESIGN TAMBAHAN: tokoh Severus Snape (diminta user, bukan judul anime)
SNAPE = [x["file"] for x in M if "snape" in x["slug"] or "nape" in x["slug"]]

for halaman, nama, slug in JUDUL:
    if slug not in BY_SLUG:
        print("PERINGATAN: gambar tidak ada untuk", nama, slug)


def file_for(slug):
    return BY_SLUG.get(slug)


def snap_files():
    return SNAPE
