#!/usr/bin/env python3
"""Chambre Froide solver: python3 solve.py <pcap> <sync.py>"""
import ast
import base64
import pathlib
import re
import struct
import sys
import zlib

WRAPPER = re.compile(
    r"import zlib,\s*base64;\s*exec\(zlib\.decompress\(base64\.b64decode\(\s*[\"']([A-Za-z0-9+/=\s]+)[\"']\s*\)\)\)")


def extract_params(src):
    for _ in range(10):
        m = WRAPPER.search(src)
        if not m:
            break
        src = zlib.decompress(base64.b64decode(re.sub(r"\s", "", m.group(1)))).decode()
    km = re.search(r'KEY\s*=\s*(b"(?:[^"\\]|\\.)*"|b\'(?:[^\'\\]|\\.)*\')', src)
    om = re.search(r"ORDER\s*=\s*\[([^\]]*)\]", src)
    if not km or not om:
        raise ValueError("KEY/ORDER not found")
    key = ast.literal_eval(km.group(1))
    order = [int(x) for x in om.group(1).split(",") if x.strip()]
    return key, order


def decode(pcap_path, key, order):
    from scapy.layers.inet import TCP
    from scapy.utils import rdpcap
    from scapy.packet import Raw
    regs = {}
    for p in rdpcap(str(pcap_path)):
        if TCP not in p or Raw not in p or p[TCP].dport != 502:
            continue
        d = bytes(p[Raw])
        if len(d) < 13 + 8 or d[7] != 16:
            continue
        unit = d[6]
        addr, qty, bc = struct.unpack(">HHB", d[8:13])
        if addr == 0x0200 and bc == 2 * qty:
            regs[unit] = d[13:13 + bc]
    raw = b""
    for u in order:
        chunk = regs.get(u, b"\x00" * 16)
        raw += bytes(b ^ key[i % len(key)] for i, b in enumerate(chunk))
    end = raw.find(b"}")
    if end >= 0:
        raw = raw[:end + 1]
    return raw.decode("ascii", errors="replace")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: solve.py <pcap> <sync.py>")
    k, o = extract_params(pathlib.Path(sys.argv[2]).read_text())
    print(decode(sys.argv[1], k, o))
