FROM python:3.12-slim

WORKDIR /home/appuser/app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN adduser --disabled-password --gecos '' appuser

COPY bot.py maze.py ./

USER appuser

# Pas de flag dans l'image : un seul bot pour toutes les équipes, il lit le flag de chaque
# équipe dans dist/ (monté en lecture seule, voir docker-compose.yml et le README).
CMD ["python", "-u", "bot.py"]
