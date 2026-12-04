# Vignemale — one Flask instance per team (on-demand, ctfd_docker_plugin).
#
# The team's flag comes from the FLAG env the plugin passes at launch (app.load_flag()); the ARG
# below is only the fallback baked into /app/flag.txt for a bare `docker run`.
# One gunicorn worker: the user store lives in the process (see app.py).
FROM python:3.12-slim

RUN pip install --no-cache-dir "flask==3.1.*" "gunicorn==23.*" \
 && useradd --system --no-create-home --uid 10001 refuge

WORKDIR /app
COPY app.py tokens.py ./
COPY templates templates
COPY static static

ARG FLAG=pyr-ctf{s3cr3t_f41bl3_d0rt0ir_c0mplet-000000000000}
RUN echo "$FLAG" > /app/flag.txt && chmod 444 /app/flag.txt

USER refuge
EXPOSE 5000
CMD ["gunicorn", "-w", "1", "--threads", "8", "-b", "0.0.0.0:5000", "app:create_app()"]
