#!/usr/bin/env python3
"""Solve for "Fresque": one pixel per 20x20 block, LSB of R, G, B in rows, MSB first.

Usage: ./solve.py <fresque.png>

Same thing with Pillow + zsteg:
  python3 -c "from PIL import Image; Image.open('fresque.png').resize((40, 40), Image.NEAREST).save('small.png')"
  zsteg small.png        # b1,rgb,lsb,xy
"""
import pathlib
import struct
import sys
import zlib

BLOCK = 20  # size of one "big pixel"
PNG_SIG = b"\x89PNG\r\n\x1a\n"


def read_png(path: pathlib.Path) -> tuple[int, int, list[bytearray]]:
    """8-bit RGB, non-interlaced PNG -> (width, height, rows of RGB bytes)."""
    data = path.read_bytes()
    if not data.startswith(PNG_SIG):
        raise SystemExit(f"{path}: not a PNG")
    pos, idat, ihdr = 8, b"", None
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", body)
        elif ctype == b"IDAT":
            idat += body
        elif ctype == b"IEND":
            break
    width, height, depth, color, _, _, interlace = ihdr
    if (depth, color, interlace) != (8, 2, 0):
        raise SystemExit(f"{path}: expected 8-bit RGB non-interlaced, got {ihdr}")
    raw = zlib.decompress(idat)
    stride, bpp = width * 3, 3
    rows, prev = [], bytearray(stride)
    for y in range(height):
        ftype = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if ftype == 1:
                line[x] = (line[x] + a) & 0xFF
            elif ftype == 2:
                line[x] = (line[x] + b) & 0xFF
            elif ftype == 3:
                line[x] = (line[x] + (a + b) // 2) & 0xFF
            elif ftype == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 0xFF
            elif ftype != 0:
                raise SystemExit(f"{path}: unknown filter type {ftype}")
        rows.append(line)
        prev = line
    return width, height, rows


def main() -> None:
    width, height, rows = read_png(pathlib.Path(sys.argv[1]))
    bits = []
    for y in range(BLOCK // 2, height, BLOCK):
        for x in range(BLOCK // 2, width, BLOCK):
            bits += [rows[y][3 * x + ch] & 1 for ch in range(3)]
    out = bytearray()
    for i in range(0, len(bits) - 7, 8):
        byte = int("".join(map(str, bits[i:i + 8])), 2)
        if byte == 0:
            break
        out.append(byte)
    print(out.decode())


if __name__ == "__main__":
    main()
