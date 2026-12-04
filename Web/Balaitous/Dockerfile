FROM python:3.12-slim

RUN pip install --no-cache-dir "flask==3.1.*" "gunicorn==23.*" \
 && useradd --system --no-create-home --uid 10001 bureau

WORKDIR /app
COPY app.py ./
COPY templates templates
COPY static static

RUN printf '[admin]\nusername = admin\npassword = xK9#mW2vL!pQ7rBn\n' > /app/config.ini \
 && chmod 444 /app/config.ini

RUN mkdir -p /app/uploads /app/data && chown bureau:bureau /app/uploads /app/data

ARG FLAG=pyr-ctf{pr3m13r_d3_cord33-000000000000}
RUN echo "$FLAG" > /app/flag.txt && chmod 444 /app/flag.txt

USER bureau
EXPOSE 5000
CMD ["gunicorn", "-w", "1", "--threads", "8", "-b", "0.0.0.0:5000", "app:create_app()"]
