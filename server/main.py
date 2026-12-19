"""Entry point server produksi QRISTrack.

Env: HOST (0.0.0.0), PORT (8791), DB_PATH, ALLOW_REGISTRATION (0;
akun pertama selalu boleh dibuat walau 0), ALLOW_LOCAL_WEBHOOKS (0;
hanya untuk uji lokal), SESSION_TTL_DAYS (30), BACKUP_DIR
(<folder DB>/backups), BACKUP_INTERVAL_HOURS (24; 0 = mati),
BACKUP_KEEP (14), RETENTION_*_DAYS (lihat maintenance.py).
"""
from __future__ import annotations

import os
from http.server import ThreadingHTTPServer

import db
import webhooks
from http_app import Handler


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")  # noqa: S104 bind semua antarmuka disengaja (HOST dapat diatur)
    port = int(os.environ.get("PORT", "8791"))
    db.init()
    webhooks.start()
    where = (f"postgres, skema {db.DB_SCHEMA}" if db.BACKEND == "postgres"
             else db.DB_PATH)  # URL Postgres berisi kata sandi: jangan dicetak
    print(f"QRISTrack server jalan di http://{host}:{port} (db={where})")
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
