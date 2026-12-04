#!/usr/bin/env python3
"""One-off: generate the flag-6 wallpaper assets used by team/plant.py (team/).

Needs Pillow and Liberation Sans (fonts-liberation); team/plant.py itself only uses the stdlib.
Run from this directory, then commit the two outputs:

    python3 make_wallpaper_assets.py
      -> ../../team/wallpaper_base.png  960x540 RGBA, the PYR-CTF wallpaper with its old
         "Flag 6 : <16 hex>" erased and "Flag 6 : " redrawn (only the 2 hex chars vary)
      -> ../../team/glyphs.png          grayscale coverage atlas of 0-9a-f, one CELL_W cell
                                        each; advances are printed for team/plant.py's GLYPH_ADV

Both PNGs are written with filter type 0 on every row so team/plant.py can decode them with a
plain zlib.decompress (it refuses anything else).
"""
import os
import struct
import zlib

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "team")
FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
SIZE = 26                    # matches the original text (Arial-like, ~321 px for 16 hex)
TEXT_X, BASELINE = 418, 484  # "Flag 6 : xx" centred on x=480, same line as the original
ERASE = (300, 455, 660, 500)  # box around the original "Flag 6 : <16 hex>"
CELL_W, CELL_H, CELL_BASE = 24, 32, 26
PREFIX = "Flag 6 : "


def write_png(path, width, height, color_type, channels, raw):
    rows = b"".join(b"\0" + raw[y * width * channels:(y + 1) * width * channels]
                    for y in range(height))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(rows, 9)))
        f.write(chunk(b"IEND", b""))


def main():
    font = ImageFont.truetype(FONT, SIZE)
    wall = Image.open(os.path.join(HERE, "wallpaper_flag6.png")).convert("RGBA")
    clean = Image.open(os.path.join(HERE, "sources_up2date/assets/desktop/wallpapers/default.png"))
    clean = clean.convert("RGBA").resize(wall.size, Image.LANCZOS)
    wall.paste(clean.crop(ERASE), ERASE[:2])
    ImageDraw.Draw(wall).text((TEXT_X, BASELINE), PREFIX, font=font, fill=(255, 255, 255, 255),
                              anchor="ls")
    write_png(os.path.join(OUT, "wallpaper_base.png"), wall.width, wall.height, 6, 4, wall.tobytes())

    hexdigits = "0123456789abcdef"
    atlas = Image.new("L", (CELL_W * len(hexdigits), CELL_H), 0)
    draw = ImageDraw.Draw(atlas)
    for i, c in enumerate(hexdigits):
        draw.text((i * CELL_W + 2, CELL_BASE), c, font=font, fill=255, anchor="ls")
    write_png(os.path.join(OUT, "glyphs.png"), atlas.width, atlas.height, 0, 1, atlas.tobytes())

    print("TEXT_X + prefix advance:", TEXT_X + round(font.getlength(PREFIX)))
    print("GLYPH_ADV =", [round(font.getlength(c)) for c in hexdigits])
    print("glyph top offset (BASELINE - CELL_BASE):", BASELINE - CELL_BASE)


if __name__ == "__main__":
    main()
