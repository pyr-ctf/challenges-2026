#!/usr/bin/env python3
"""Solve for "L'encantada": read the trailing whitespace of every line, bits, base64, flag.

Usage: ./solve.py <encantada.txt>
"""
import base64
import sys


def main() -> None:
    bits = []
    with open(sys.argv[1], encoding="utf-8") as f:
        for line in f.read().splitlines():
            tail = line[len(line.rstrip(" \t")):]
            bits += ["1" if c == "\t" else "0" for c in tail]
    raw = bytes(int("".join(bits[i:i + 8]), 2) for i in range(0, len(bits) - len(bits) % 8, 8))
    print(base64.b64decode(raw).decode())


if __name__ == "__main__":
    main()
