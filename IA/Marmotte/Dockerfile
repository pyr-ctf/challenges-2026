FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir flask gunicorn

COPY engine.py app.py ./
COPY templates/ templates/
COPY static/ static/

ARG FLAG
RUN echo "$FLAG" > /app/flag.txt \
 # Fail the build now rather than at container start if the app can't load.
 && python -c "import app"

EXPOSE 5000

CMD ["gunicorn", "--workers", "2", "--threads", "4", "--bind", "0.0.0.0:5000", "app:app"]
