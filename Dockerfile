FROM python:3.12-slim

WORKDIR /app
COPY server/ /app/
# Situs docs disajikan server di /panduan/ (dicari di ../docs-site dari /app).
COPY docs-site/ /docs-site/
RUN pip install --no-cache-dir -r requirements.txt

# Jalan sebagai non-root (uid/gid tetap 10001). /data dimiliki user ini agar
# volume baru bisa ditulis; volume lama milik root perlu chown sekali (lihat README).
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid 10001 --create-home app \
    && mkdir -p /data && chown 10001:10001 /data

ENV DB_PATH=/data/app.db
# Bawaan aman: pendaftaran tertutup (akun pertama tetap boleh dibuat
# lewat logika server) dan webhook ke loopback ditolak.
ENV ALLOW_REGISTRATION=0
ENV ALLOW_LOCAL_WEBHOOKS=0
EXPOSE 8791

# python:3.12-slim tidak punya curl/wget; pakai python (sama dengan docker-compose.yml).
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python3", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8791/healthz', timeout=3)"]

USER 10001

CMD ["sh", "-c", "mkdir -p /data && exec python3 main.py"]
