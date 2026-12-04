#!/usr/bin/env python3
"""Solver de Babel : OCR par bandes horizontales avec Tesseract, puis extraction du flag.

Usage :
    python3 solve.py dist/<team_id>/challenge.png
    python3 solve.py challenge.png --lang eng+fra --scale 3 --jobs 8

Principe :
1. découpe l'image en bandes horizontales pleine largeur qui se recouvrent : une ligne de
   texte n'est jamais coupée (des tuiles carrées coupent la phrase du flag, ~700 px de large) ;
2. OCR de chaque bande (agrandie, car le texte fait 13 à 17 px). Par défaut `eng` seul : la
   phrase du flag est en anglais, dans une police latine ; les autres écritures ne sont que du
   bruit, et charger les modèles CJK/arabe rend Tesseract des dizaines de fois plus lent ;
3. cherche « flag for this challenge is pyr-ctf{...} » et extrait la valeur, en tolérant les
   erreurs d'OCR courantes (espaces, parenthèses pour accolades, etc.).

Le flag complet a la forme `pyr-ctf{Pyr3n33s_H4yst4ck_Hunt3r-<12 hex>}`. Le script
signale les candidats et leur ligne d'origine : à vérifier à l'œil avant de soumettre
(`--crop` enregistre la bande où le candidat a été lu).

Dépendances : Tesseract (binaire) avec les paquets de langue voulus, pytesseract, Pillow.
"""
import argparse
import difflib
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

# Un thread par process Tesseract : le parallélisme vient de --jobs, pas d'OpenMP.
os.environ.setdefault("OMP_THREAD_LIMIT", "1")

from PIL import Image  # noqa: E402

Image.MAX_IMAGE_PIXELS = None  # l'image fait 8000 x 8000

INNER = "Pyr3n33s_H4yst4ck_Hunt3r"
HEX_FIX = str.maketrans({"O": "0", "o": "0", "l": "1", "I": "1", "i": "1", "|": "1",
                         "B": "8", "S": "5", "Z": "2", "G": "6"})

# « pyr-ctf{...} » avec les variantes d'OCR : tirets, accolades ou parenthèses lues à la place.
FLAG_RE = re.compile(
    r"p\s*y\s*r\s*[-~_ ]?\s*c\s*t\s*f\s*[\{\(\[]\s*([^\}\)\]]{1,80}?)\s*[\}\)\]]",
    re.IGNORECASE,
)
# Phrase d'introduction du flag (tolérant aux espaces).
INTRO_RE = re.compile(r"flag\s*for\s*this\s*challenge\s*is", re.IGNORECASE)


def bands(width, height, size, overlap):
    step = size - overlap
    for y in range(0, height, step):
        yield 0, y, width, min(y + size, height)
        if y + size >= height:
            break


def ocr_band(job):
    path, box, lang, psm, scale = job
    import pytesseract  # importé dans le worker

    img = Image.open(path).crop(box).convert("L")
    if scale != 1:
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
    text = pytesseract.image_to_string(img, lang=lang, config=f"--psm {psm}")
    return box, text


def clean_candidate(inner: str) -> str:
    """Corrige le suffixe hexadécimal (seule partie que l'OCR confond souvent) et le préfixe."""
    if "-" in inner:
        prefix, _, suffix = inner.rpartition("-")
    else:
        prefix, suffix = inner, ""
    # Un « _ » est souvent lu comme une espace : on les rétablit avant de comparer.
    prefix = re.sub(r"\s+", "_", prefix.strip())
    close = difflib.get_close_matches(prefix, [INNER], n=1, cutoff=0.6)
    if close:
        prefix = close[0]
    suffix = suffix.translate(HEX_FIX).lower()
    suffix = re.sub(r"[^0-9a-f]", "", suffix)
    return f"pyr-ctf{{{prefix}-{suffix}}}" if suffix else f"pyr-ctf{{{prefix}}}"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("image")
    p.add_argument("--lang", default="eng",
                   help="paquets Tesseract (défaut eng ; eng+fra+... possible mais bien plus lent)")
    p.add_argument("--band", type=int, default=200, help="hauteur des bandes en px")
    p.add_argument("--overlap", type=int, default=50, help="recouvrement vertical (> une ligne, 20 px)")
    p.add_argument("--scale", type=float, default=3.0, help="agrandissement des bandes")
    p.add_argument("--psm", type=int, default=6, help="mode de segmentation Tesseract")
    p.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    p.add_argument("--out", default="ocr_output.txt", help="fichier de sortie du texte OCR")
    p.add_argument("--crop", action="store_true", help="enregistre la bande de chaque candidat")
    p.add_argument("--stop", action="store_true", help="s'arrête au premier candidat complet")
    a = p.parse_args()

    with Image.open(a.image) as im:
        W, H = im.size
    boxes = list(bands(W, H, a.band, a.overlap))
    print(f"{len(boxes)} bandes ({a.band}px, recouvrement {a.overlap}px, scale {a.scale}, "
          f"lang {a.lang}, {a.jobs} jobs)", flush=True)

    jobs = [(a.image, b, a.lang, a.psm, a.scale) for b in boxes]
    candidates = {}
    t0 = time.time()
    with open(a.out, "w", encoding="utf-8") as out, ProcessPoolExecutor(a.jobs) as ex:
        futures = [ex.submit(ocr_band, j) for j in jobs]
        for done, fut in enumerate(as_completed(futures), 1):
            box, text = fut.result()
            out.write(f"=== bande {box} ===\n{text}\n")
            out.flush()
            for line in text.splitlines():
                if not (INTRO_RE.search(line) or FLAG_RE.search(line)):
                    continue
                for m in FLAG_RE.finditer(line):
                    flag = clean_candidate(m.group(1))
                    if flag not in candidates:
                        candidates[flag] = (line.strip(), box)
                        print(f"\n[+] {flag}\n    bande y={box[1]}-{box[3]} : {line.strip()}", flush=True)
                        if a.crop:
                            name = f"candidate_y{box[1]}.png"
                            with Image.open(a.image) as im:
                                im.crop(box).save(name)
                            print(f"    crop : {name}", flush=True)
            print(f"\r{done}/{len(boxes)} bandes, {time.time() - t0:.0f} s", end="", file=sys.stderr, flush=True)
            if a.stop and any(re.search(r"-[0-9a-f]{12}\}$", f) for f in candidates):
                for f in futures:
                    f.cancel()
                break
    print(file=sys.stderr)

    print(f"texte OCR complet : {a.out}")
    if not candidates:
        print("aucun flag trouvé : essayer --scale 4, ou --lang eng+fra")
        return
    print("candidats :")
    for flag, (line, box) in candidates.items():
        print(f"  {flag}\n      ligne OCR (y={box[1]}-{box[3]}) : {line}")
    print("À vérifier à la main (l'OCR peut encore se tromper dans le suffixe).")


if __name__ == "__main__":
    main()
