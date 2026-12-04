#!/usr/bin/env python3
# Side channel: hcm checks the argument one character at a time and stops at the first
# mismatch, so the heap allocated by the GHC runtime (+RTS -s) grows with the length of the
# correct prefix. Extend the prefix with whichever character allocates the most, until hcm
# prints OK. Usage: ./solve.py [path/to/hcm]

import re, string, subprocess, sys

HCM = sys.argv[1] if len(sys.argv) > 1 else "./hcm"
ALPHA = string.ascii_letters + string.digits + "-_"
MAX_LEN = 47


def run(s):
    p = subprocess.run([HCM, s, "+RTS", "-s", "-RTS"], capture_output=True, text=True)
    alloc = int(re.search(r'([\d,]+) bytes allocated in the heap',
                          p.stderr).group(1).replace(',', ''))
    return p.stdout.strip() == "OK", alloc


known = ""
while len(known) < MAX_LEN:
    results = {}
    for c in ALPHA:
        ok, alloc = run(known + c)
        if ok:
            print("FLAG = pyr-ctf{%s}" % (known + c))
            sys.exit(0)
        results[c] = alloc
    best = max(results.values())
    winners = [c for c, v in results.items() if v == best]
    known += winners[0]
    print(len(known), repr(known), winners)

sys.exit("no password found")
