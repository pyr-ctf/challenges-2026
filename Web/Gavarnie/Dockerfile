FROM python:3.12-slim

WORKDIR /home/appuser/app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN adduser --disabled-password --gecos '' appuser

COPY server.py map.py ./
COPY static ./static
COPY pages ./pages

USER appuser

# Pas de flag dans l'image : une seule instance pour toutes les équipes, elle lit le flag de
# chaque équipe dans dist/ (monté en lecture seule, voir docker-compose.yml et le README).
EXPOSE 8080
CMD ["python", "-u", "server.py"]
