FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir flask gunicorn pyyaml

COPY quiz.py app.py questions.yml ./
COPY templates/ templates/
COPY images/ images/

ARG FLAG
RUN echo "$FLAG" > /app/flag.txt

EXPOSE 5000

CMD ["gunicorn", "--workers", "1", "--threads", "8", "--bind", "0.0.0.0:5000", "app:app"]
