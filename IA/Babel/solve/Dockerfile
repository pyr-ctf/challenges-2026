# Solver Babel : Tesseract + les 10 paquets de langue du challenge.
# Usage :
#   docker build -t pyrctf/babel-solve solve/
#   docker run --rm -v "$PWD":/data pyrctf/babel-solve /data/challenge.png --out /data/ocr_output.txt
FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      tesseract-ocr tesseract-ocr-eng tesseract-ocr-fra tesseract-ocr-spa tesseract-ocr-deu \
      tesseract-ocr-rus tesseract-ocr-ell tesseract-ocr-ara tesseract-ocr-chi-sim \
      tesseract-ocr-jpn tesseract-ocr-kor \
 && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir pillow pytesseract

COPY solve.py /app/solve.py
WORKDIR /data
ENTRYPOINT ["python3", "/app/solve.py"]
