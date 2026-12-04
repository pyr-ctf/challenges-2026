#!/usr/bin/env python3
"""Hides the 6 flag parts in the image. Runs INSIDE the team image build only
(team/Dockerfile: `RUN --mount=type=bind,...,target=/ctx python3 /ctx/plant.py`), as root,
on top of an Exegol base image (nwodtuhs/exegol:free by default).

The flag is read from team/flag.txt (pyr-ctf{exequoi-<12 hex>}), cut into 6 parts of 2 hex.
/ctx is a bind mount of the build context: flag.txt never ends up in a layer, and no flag part
appears in `docker history` (no ARG/ENV carries them). Fails the build if a hiding place is
missing from the base image.
"""
import base64
import glob
import shutil
import os
import re
import struct
import subprocess
import sys
import zlib

# Flag 6 wallpaper geometry, from _local/base/make_wallpaper_assets.py's output.
HEX_X, GLYPH_TOP, CELL_W, CELL_X0 = 512, 458, 24, 2
GLYPH_ADV = [14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 13, 14, 14, 7]


def fail(msg):
    sys.exit("plant.py: " + msg)


with open("/ctx/flag.txt", encoding="utf-8") as f:
    _m = re.search(r"([0-9a-f]{12})\}\s*$", f.read())
if not _m:
    fail("team/flag.txt doit contenir pyr-ctf{exequoi-<12 caractères hex>}")
P = {"p%d" % (i + 1): _m.group(1)[2 * i:2 * i + 2] for i in range(6)}


# --- PNG, filter-0 only (the assets are written that way on purpose) ---

def read_png(path):
    with open(path, "rb") as f:
        data = f.read()
    pos, idat, ihdr = 8, b"", None
    while pos < len(data):
        n, tag = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if tag == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", body)
        elif tag == b"IDAT":
            idat += body
        pos += 12 + n
    w, h, depth, ctype, _, _, interlace = ihdr
    ch = {0: 1, 6: 4}[ctype]
    assert depth == 8 and interlace == 0, path
    raw, stride = zlib.decompress(idat), w * ch + 1
    assert all(raw[y * stride] == 0 for y in range(h)), path + ": filtre PNG != 0"
    pix = bytearray(b"".join(raw[y * stride + 1:(y + 1) * stride] for y in range(h)))
    return w, h, ch, pix


def write_png(path, w, h, pix):
    rows = b"".join(b"\0" + bytes(pix[y * w * 4:(y + 1) * w * 4]) for y in range(h))

    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b""))


def render_wallpaper(part, out):
    """team/wallpaper_base.png already says "Flag 6 : "; blend the 2 hex glyphs after it."""
    w, h, _, pix = read_png("/ctx/wallpaper_base.png")
    gw, gh, _, glyphs = read_png("/ctx/glyphs.png")
    x = HEX_X
    for c in part:
        i = "0123456789abcdef".index(c)
        for gy in range(gh):
            for gx in range(CELL_W):
                a = glyphs[gy * gw + i * CELL_W + gx]
                if not a:
                    continue
                px, py = x - CELL_X0 + gx, GLYPH_TOP + gy
                o = (py * w + px) * 4
                for k in range(3):  # white text, alpha = glyph coverage
                    pix[o + k] = (pix[o + k] * (255 - a) + 255 * a) // 255
        x += GLYPH_ADV[i]
    write_png(out, w, h, pix)



def flag1_workspace():
    # Same as the historical build: every new zsh writes the part into the workspace.
    with open("/root/.zshrc", "a", encoding="utf-8") as f:
        f.write('\n[ -d /workspace ] && echo "%s" > /workspace/flag1.txt\n' % P["p1"])


def flag2_history():
    line = "nmap -p 80 fbi.org -l F_LAG2=%s\n" % P["p2"]
    targets = ["/opt/.exegol_history", "/root/.zsh_history", "/root/.bash_history"]
    if not os.path.isfile("/root/.zsh_history"):
        fail("/root/.zsh_history absent de l'image de base")
    for path in targets:
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8", errors="surrogateescape") as f:
            lines = f.readlines()
        nmap = [i for i, l in enumerate(lines) if l.startswith("nmap ")]
        # Third line of the nmap block, like the historical sed "3i" on history.d/nmap.
        at = nmap[1] + 1 if len(nmap) > 1 else (nmap[0] + 1 if nmap else len(lines))
        lines.insert(at, line)
        with open(path, "w", encoding="utf-8", errors="surrogateescape") as f:
            f.writelines(lines)


def flag3_creds():
    exh = "/root/.local/bin/exegol-history"
    if not os.path.exists(exh):
        exh = shutil.which("exegol-history") or fail("exegol-history introuvable")
    subprocess.run([exh, "add", "creds", "-d", "PYRCTF.lan", "-u", "flag3", "-p", P["p3"]],
                   check=True, stdin=subprocess.DEVNULL, env=dict(os.environ, HOME="/root"))
    # The DB is SQLite (~/.exegol_history/*.db): make sure the entry really landed.
    for db in glob.glob("/root/.exegol_history/**/*.db", recursive=True):
        with open(db, "rb") as f:
            if b"PYRCTF.lan" in f.read():
                return
    fail("l'entrée flag3 n'apparaît dans aucune base exegol-history")


def flag4_tools_list():
    path = "/.exegol/installed_tools.csv"
    if not os.path.isfile(path):
        fail(path + " absent de l'image de base")
    with open(path, encoding="utf-8") as f:
        rows = [r for r in f.read().splitlines() if r.strip()]
    # Exegol-images added a Version column in 2026 (Tool,Version,Link,Description).
    version = "," if rows[0].split(",")[1:2] == ["Version"] else ""
    # The part itself, base64-encoded, in the entry's description (no remote page).
    b64 = base64.b64encode(P["p4"].encode()).decode()
    rows.append("flag4,%shttps://www.pyr-ctf.fr,flag4 is one of the image flags that might be "
                "usefull for you in order to solve this challenge: %s" % (version, b64))
    # Same order as Exegol's post_build (header, then `sort -f`).
    header, body = rows[0], sorted(rows[1:], key=str.lower)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join([header] + body) + "\n")


def flag5_alias():
    b64 = base64.b64encode(P["p5"].encode()).decode()
    with open("/opt/.exegol_aliases", "a", encoding="utf-8") as f:
        f.write("alias fl5='echo \"%s\" | base64 -d'\n" % b64)


def flag6_wallpaper():
    dest = "/usr/share/backgrounds/exegol/default.png"
    if not os.path.isdir(os.path.dirname(dest)):
        fail("pas de fond d'écran dans l'image de base (construite sans package_desktop ?)")
    render_wallpaper(P["p6"], dest)


for step in (flag1_workspace, flag2_history, flag3_creds, flag4_tools_list, flag5_alias,
             flag6_wallpaper):
    step()
print("plant.py: 6 parties cachées")
