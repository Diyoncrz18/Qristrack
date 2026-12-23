"""Uji lapisan db ganda (SQLite/Postgres). Jalankan: python test_db_compat.py
Bagian Postgres hanya jalan bila TEST_DATABASE_URL diisi."""
from __future__ import annotations

import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PASS = []


def check(name, cond, extra=""):
    PASS.append(cond)
    print(f"{'OK ' if cond else 'GAGAL'} {name} {extra}")
    assert cond, name


PG_URL = os.environ.get("TEST_DATABASE_URL", "")
os.environ.pop("DATABASE_URL", None)
if PG_URL:
    os.environ["DATABASE_URL"] = PG_URL
    os.environ["DB_SCHEMA"] = "test_compat"
import db  # noqa: E402  (BACKEND dibaca saat import)

check("translate: placeholder", db.translate_sql("SELECT * FROM t WHERE a=? AND b=?")
      == "SELECT * FROM t WHERE a=%s AND b=%s")
check("translate: persen di LIKE", db.translate_sql("SELECT 1 WHERE k LIKE 'qris_%' AND x=?")
      == "SELECT 1 WHERE k LIKE 'qris_%%' AND x=%s")
check("translate: tanda tanya di literal", db.translate_sql("SELECT '?', ?") == "SELECT '?', %s")
check("translate: kutip ganda di literal", db.translate_sql("SELECT 'it''s ?', ?")
      == "SELECT 'it''s ?', %s")

import subprocess as _sp  # noqa: E402
import tempfile as _tf  # noqa: E402
_here = os.path.dirname(os.path.abspath(__file__))


def _py(code, **env):
    e = {k: v for k, v in os.environ.items() if k not in ("DATABASE_URL", "DB_SCHEMA")}
    e.update(env)
    return _sp.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, '.'); " + code],
                   cwd=_here, capture_output=True, text=True, env=e)


for bad in ("public", "pg_catalog", "information_schema"):
    r = _py("import db", DB_SCHEMA=bad)
    check(f"DB_SCHEMA {bad} ditolak", r.returncode != 0 and "ValueError" in r.stderr, r.stderr[-200:])
check("DB_SCHEMA qris diterima", _py("import db", DB_SCHEMA="qris").returncode == 0)
r = _py("sys.modules['psycopg'] = None; import db", DATABASE_URL="postgresql://x@127.0.0.1:1/x")
check("tanpa psycopg: RuntimeError berbahasa Indonesia", r.returncode != 0
      and "RuntimeError" in r.stderr and "requirements.txt" in r.stderr, r.stderr[-200:])
with _tf.TemporaryDirectory() as _d:
    kode = ("import db, sqlite3; db.DB_PATH = sys.argv[1]; db.init(); c = db._local.conn\n"
            "try:\n    c.execute('SELECT 1'); print('TERBUKA')\n"
            "except sqlite3.ProgrammingError:\n    print('TERTUTUP')")
    e = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"}
    r = _sp.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, '.'); " + kode,
                 os.path.join(_d, "x.db")], cwd=_here, capture_output=True, text=True, env=e)
    check("sqlite: init menutup koneksi startup", "TERTUTUP" in r.stdout, r.stdout + r.stderr)

if not PG_URL:
    print("LEWATI (TEST_DATABASE_URL kosong)")
else:
    import psycopg
    with psycopg.connect(PG_URL, autocommit=True) as admin:
        admin.execute("CREATE SCHEMA IF NOT EXISTS test_compat")
    try:
        check("pg: BACKEND postgres", db.BACKEND == "postgres")
        import contextlib
        import io
        import tempfile
        import backup
        with tempfile.TemporaryDirectory() as bdir:
            os.environ["BACKUP_DIR"] = bdir
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                r1, r2 = backup.maybe_backup(), backup.maybe_backup()
            check("backup: maybe_backup None di mode postgres", r1 is None and r2 is None)
            check("backup: pesan dicetak tepat sekali", buf.getvalue().count(
                "backup file SQLite tidak dipakai di mode postgres; jalankan scripts\\backup-supabase.ps1") == 1,
                buf.getvalue())
            check("backup: tidak ada berkas dibuat", os.listdir(bdir) == [])
            r = _sp.run([sys.executable, "backup.py"], cwd=_here, capture_output=True, text=True,
                        env=dict(os.environ, DATABASE_URL=PG_URL, BACKUP_DIR=bdir))
            check("backup CLI: mode postgres keluar 1 dengan petunjuk, tanpa berkas",
                  r.returncode == 1 and "backup-supabase.ps1" in r.stdout and os.listdir(bdir) == [],
                  r.stdout + r.stderr)
            del os.environ["BACKUP_DIR"]
        check("pg: keepalive TCP di kunci koneksi pool", all(
            db._get_pool().kwargs.get(k) == v for k, v in (
                ("keepalives", 1), ("keepalives_idle", 30), ("keepalives_interval", 10), ("keepalives_count", 3))))
        c = db.conn()
        check("pg: NUL di parameter jadi U+FFFD", c.execute("SELECT ? AS a", ("a\x00b",)).fetchone()["a"] == "a\ufffdb")
        check("pg: bytea tidak diubah", bytes(c.execute("SELECT ?::bytea AS a", (b"a\x00b",)).fetchone()["a"]) == b"a\x00b")
        check("pg: parameter dan dict row", c.execute("SELECT ? AS a", (5,)).fetchone()["a"] == 5)
        check("pg: bool jadi int", c.execute("SELECT ? + 1 AS v", (True,)).fetchone()["v"] == 2)
        check("pg: SUM bulat jadi int", type(c.execute(
            "SELECT SUM(x) AS s FROM (VALUES (1::bigint),(2::bigint)) t(x)").fetchone()["s"]) is int)
        check("pg: AVG pecahan jadi float", c.execute(
            "SELECT AVG(x) AS a FROM (VALUES (1::bigint),(2::bigint)) t(x)").fetchone()["a"] == 1.5)
        c.execute("CREATE TEMP TABLE dup (id TEXT PRIMARY KEY)"); c.execute("INSERT INTO dup VALUES (?)", ("a",))
        try:
            c.execute("INSERT INTO dup VALUES (?)", ("a",)); ok = False
        except db.IntegrityError:
            c.rollback(); ok = True
        check("pg: IntegrityError tertangkap lewat db.IntegrityError", ok)
        c.execute("CREATE TABLE IF NOT EXISTS lepas (v BIGINT)"); c.commit()
        c.execute("INSERT INTO lepas VALUES (?)", (1,))
        sebelum = db._pool.get_stats()["pool_available"]
        db.release()
        check("pg: release mengosongkan thread-local", db._local.pg is None)
        check("pg: release mengembalikan koneksi ke pool",
              db._pool.get_stats()["pool_available"] == sebelum + 1)
        check("pg: release membatalkan transaksi yang belum di-commit",
              db.conn().execute("SELECT COUNT(*) AS n FROM lepas").fetchone()["n"] == 0)
        db.release()

        # Skema Postgres dari schema_pg.sql, dibandingkan dengan SQLite segar.
        lite = sqlite3.connect(":memory:")
        lite.executescript(db.SCHEMA)
        for stmt in db.MIGRATIONS:
            try:
                lite.execute(stmt)
            except sqlite3.OperationalError:
                pass  # kolom sudah ada
        tabel = [r[0] for r in lite.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        SQLITE_COLS = {t: {r[1] for r in lite.execute(f"PRAGMA table_info({t})")}
                       for t in tabel}
        db.init(); db.init()  # harus idempoten
        cols = lambda t: {r["column_name"]: r["data_type"] for r in db.conn().execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_schema=? AND table_name=?", (db.DB_SCHEMA, t)).fetchall()}
        check("skema: kolom sama dengan SQLite", all(set(cols(t)) == SQLITE_COLS[t] for t in SQLITE_COLS))
        check("skema: secret perangkat bytea", cols("devices")["secret"] == "bytea")
        check("skema: waktu bigint", cols("invoices")["created_at"] == "bigint")
        check(f"skema: RLS aktif di {len(SQLITE_COLS)} tabel", len(SQLITE_COLS) == 17 and db.conn().execute(
            "SELECT COUNT(*) AS n FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
            "WHERE n.nspname=? AND c.relkind='r' AND c.relrowsecurity", (db.DB_SCHEMA,)).fetchone()["n"] == 17)
        check("skema: indeks unik payable pending", db.conn().execute(
            "SELECT indexdef FROM pg_indexes WHERE schemaname=? "
            "AND indexname='idx_invoices_pending_payable_unique'", (db.DB_SCHEMA,)).fetchone()["indexdef"]
              .endswith("WHERE (status = 'pending'::text)"))
        ins = ("INSERT INTO invoices (id, merchant_id, amount, unique_code, payable, created_at, expires_at)"
               " VALUES (?,?,?,?,?,?,?)")
        c = db.conn()
        c.execute(ins, ("i1", "m1", 1000, 1, 1001, 1, 2))
        try:
            c.execute(ins, ("i2", "m1", 1000, 1, 1001, 1, 2)); ok = False
        except db.IntegrityError:
            ok = True
        c.rollback()
        check("skema: payable pending ganda ditolak", ok)
        big = 999_999_999_999
        c.execute(ins, ("i3", "m1", big, 1, big, 1, 2))
        v = c.execute("SELECT amount FROM invoices WHERE id=?", ("i3",)).fetchone()["amount"]
        c.rollback()
        check("skema: nominal besar jadi int", type(v) is int and v == big)
        db.release()

        # Retensi: kunci komposit dihapus per batch (tanpa rowid).
        import maintenance
        lama = db.now_ms() - 60 * 86_400_000
        for i, ts in enumerate((lama, lama, lama, db.now_ms())):
            c.execute("INSERT INTO seen_signatures (device_id, signature, seen_at) VALUES (?,?,?)",
                      ("dev-ret", f"sig{i}", ts))
        c.commit()
        maintenance.sweep_retention()
        check("retensi: kunci komposit terhapus per batch", db.conn().execute(
            "SELECT COUNT(*) AS n FROM seen_signatures").fetchone()["n"] == 1)
        db.release()

        # Siklus hidup koneksi di server sungguhan (satu thread per request).
        import http.cookiejar, json, re, subprocess, threading, time, urllib.error, urllib.parse, urllib.request
        PORT = "8797"
        BASE = f"http://127.0.0.1:{PORT}"
        env = dict(os.environ, DATABASE_URL=PG_URL, DB_SCHEMA="test_compat", DB_POOL_MAX="4",
                   PORT=PORT, HOST="127.0.0.1", ALLOW_REGISTRATION="1", BACKUP_INTERVAL_HOURS="0")
        proc = subprocess.Popen([sys.executable, "main.py"], cwd=os.path.dirname(os.path.abspath(__file__)),
                                env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def admin_query(sql):
            with psycopg.connect(PG_URL, autocommit=True, row_factory=psycopg.rows.dict_row) as a:
                return a.execute(sql).fetchall()

        try:
            siap = False
            for _ in range(100):
                try:
                    urllib.request.urlopen(BASE + "/healthz", timeout=1)
                    siap = True
                    break
                except Exception:
                    time.sleep(0.2)
            check("koneksi: server uji menyala", siap)
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

            def get(path, headers=None, timeout=30):
                r = urllib.request.Request(BASE + path, headers=headers or {})
                try:
                    with opener.open(r, timeout=timeout) as resp:
                        return resp.status, resp.read().decode()
                except urllib.error.HTTPError as e:
                    return e.code, e.read().decode()

            r = urllib.request.Request(BASE + "/register", method="POST", data=urllib.parse.urlencode(
                {"name": "Toko Koneksi", "email": "koneksi@test.id", "password": "password123"}).encode())
            html = opener.open(r, timeout=30).read().decode()
            api_key = re.search(r"API key utama Anda[^<]*<code>(qris_[^<]+)</code>", html).group(1)
            csrf = re.search(r"name='csrf' value='([^']+)'", get("/qris")[1]).group(1)
            from qris import build_static_sample
            opener.open(urllib.request.Request(BASE + "/qris", method="POST", data=urllib.parse.urlencode(
                {"csrf": csrf, "label": "QRIS", "provider": "dana",
                 "static_payload": build_static_sample()}).encode()), timeout=30).read()
            for _ in range(30):
                get("/dashboard")
            check("koneksi: tidak ada idle in transaction", admin_query(
                "SELECT COUNT(*) AS n FROM pg_stat_activity WHERE application_name='qristrack' "
                "AND state='idle in transaction'")[0]["n"] == 0)
            check("koneksi: tidak melebihi pool", admin_query(
                "SELECT COUNT(*) AS n FROM pg_stat_activity WHERE application_name='qristrack'")[0]["n"] <= 4 + 1)
            idle = lambda: admin_query(
                "SELECT COUNT(*) AS n FROM pg_stat_activity WHERE application_name='qristrack' "
                "AND state='idle in transaction'")[0]["n"]
            hasil = []
            poll = lambda: hasil.append(get("/api/v2/events?wait=10", {"X-API-Key": api_key}))
            polls = [threading.Thread(target=poll) for _ in range(5)]
            for t in polls:
                t.start()
            time.sleep(2)  # biarkan kelimanya masuk ke loop tidur
            t0 = time.time()
            status, _ = get("/dashboard", timeout=10)
            durasi = time.time() - t0
            check("koneksi: request biasa tetap dilayani saat 5 long-poll aktif",
                  status == 200 and durasi < 2.0, f"({status}, {durasi:.2f}s)")
            for t in polls:
                t.join()
            check("koneksi: 5 long-poll kosong semuanya 200", len(hasil) == 5 and all(
                st == 200 and json.loads(b)["events"] == [] for st, b in hasil), str([h[0] for h in hasil]))
            check("koneksi: tidak ada idle in transaction setelah long-poll", idle() == 0)
            # Long-poll yang menerima event setelah koneksinya dilepas di tiap putaran.
            hasil.clear()
            apiv2 = lambda path, body=None: urllib.request.urlopen(urllib.request.Request(
                BASE + path, method="POST", data=json.dumps(body or {}).encode(),
                headers={"X-API-Key": api_key, "Content-Type": "application/json"}), timeout=30)
            resp = apiv2("/api/v2/invoices", {"amount": 50000})
            check("koneksi: invoice uji dibuat", resp.status == 201)
            inv_id = json.loads(resp.read())["id"]
            t = threading.Thread(target=poll)
            t.start()
            time.sleep(2.5)
            apiv2(f"/api/v2/invoices/{inv_id}/cancel")  # menghasilkan event payment.cancelled
            t.join()
            check("koneksi: long-poll menerima event sesudah release",
                  len(hasil) == 1 and hasil[0][0] == 200 and len(json.loads(hasil[0][1])["events"]) >= 1)
            check("koneksi: tidak ada idle in transaction setelah poll berisi event", idle() == 0)
            admin_query("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                        "WHERE application_name='qristrack'")
            check("koneksi: pulih setelah koneksi diputus", get("/dashboard")[0] == 200)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    finally:
        if db._pool:
            db._pool.close()
        with psycopg.connect(PG_URL, autocommit=True) as admin:
            admin.execute("DROP SCHEMA IF EXISTS test_compat CASCADE")


    # Kunci pencocokan lintas proses: dua proses server memakai satu skema,
    # perangkat boleh mengirim event ke salah satunya.
    import base64, hashlib, hmac, http.cookiejar, json, re, subprocess, threading, time
    import urllib.error, urllib.parse, urllib.request
    import testdb
    from qris import build_static_sample
    PORTS = (8795, 8796)
    procs = []
    try:
        testdb.cleanup("lock")
        with psycopg.connect(PG_URL, autocommit=True) as admin:
            admin.execute("CREATE SCHEMA IF NOT EXISTS test_lock")
        for port in PORTS:  # berurutan: init skema tidak boleh balapan
            env = testdb.server_env(port, "lock", "")
            procs.append(subprocess.Popen(
                [sys.executable, "main.py"], cwd=os.path.dirname(os.path.abspath(__file__)),
                env=env, stdout=testdb.server_out("lock"), stderr=subprocess.STDOUT))
            for _ in range(100):
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=1)
                    break
                except Exception:
                    time.sleep(0.2)
            else:
                check(f"kunci: server {port} menyala", False)
        base = f"http://127.0.0.1:{PORTS[0]}"
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        page = lambda path, data=None: opener.open(urllib.request.Request(
            base + path, method="POST" if data is not None else "GET",
            data=urllib.parse.urlencode(data).encode() if data is not None else None), timeout=30).read().decode()
        csrf = lambda html: re.search(r"name='csrf' value='([^']+)'", html).group(1)
        html = page("/register", {"name": "Toko Kunci", "email": "kunci@test.id", "password": "password123"})
        api_key = re.search(r"API key utama Anda[^<]*<code>(qris_[^<]+)</code>", html).group(1)
        page("/qris", {"csrf": csrf(page("/qris")), "label": "QRIS", "provider": "dana",
                       "static_payload": build_static_sample()})
        page("/settings", {"csrf": csrf(page("/settings")), "name": "Toko Kunci",
                           "webhook_url": "http://127.0.0.1:9/hook", "webhook_secret": "s3cret"})
        html = page("/devices/pair-code", {"csrf": csrf(page("/devices"))})
        code = re.search(r"id='pair-code'>([A-Z0-9]{8})<", html).group(1)

        def signed(port, path, body, device=None):
            raw = json.dumps(body)
            r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=raw.encode(), method="POST",
                                       headers={"Content-Type": "application/json"})
            if device:
                ts = str(int(time.time()))
                r.add_header("X-KQ-Device", device["id"])
                r.add_header("X-KQ-Timestamp", ts)
                r.add_header("X-KQ-Signature", hmac.new(
                    device["secret"], f"{ts}\nPOST\n{path}\n{raw}".encode(), hashlib.sha256).hexdigest())
            try:
                with urllib.request.urlopen(r, timeout=60) as resp:
                    return resp.status, json.loads(resp.read())
            except urllib.error.HTTPError as e:
                return e.code, {}

        st, paired = signed(PORTS[0], "/v1/listener/pair", {"code": code, "name": "HP", "appVersion": "0.1.0"})
        dev = {"id": paired["deviceId"], "secret": base64.urlsafe_b64decode(paired["deviceSecret"] + "==")}

        def new_invoice(amount):
            r = urllib.request.Request(base + "/api/v2/invoices", method="POST", data=json.dumps(
                {"amount": amount}).encode(), headers={"X-API-Key": api_key, "Content-Type": "application/json"})
            inv_id = json.loads(urllib.request.urlopen(r, timeout=30).read())["id"]
            return testdb.query("SELECT payable FROM invoices WHERE id=?", (inv_id,))[0]["payable"]

        def kirim_serentak(jobs):
            """jobs: daftar (port, event). Semua thread dilepas bersamaan."""
            hasil, gerbang, urut = [], threading.Barrier(len(jobs)), __import__("itertools").count()

            def kerja(port, ev):
                gerbang.wait()
                # queuedAt unik: tanda tangan identik ditolak sebagai replay (401)
                st, res = signed(port, "/v1/listener/events", {"events": [dict(ev, queuedAt=next(urut))]}, dev)
                hasil.append((st, res["results"][0]["outcome"] if st == 200 else None))
            ts = [threading.Thread(target=kerja, args=j) for j in jobs]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
            return hasil

        def event(eid, payable):
            return {"id": eid, "pkg": "com.gojek.gopaymerchant", "title": "GoPay Merchant",
                    "text": f"Pembayaran QRIS Rp{payable:,}".replace(",", ".") + " diterima",
                    "postedAt": int(time.time() * 1000)}

        n_hook = lambda t: testdb.query(
            "SELECT COUNT(*) AS n FROM webhook_deliveries WHERE event_type=?", (t,))[0]["n"]

        # Skenario 1 dan 2 hanya pagar regresi di atas PK events dan UPDATE ber-penjaga
        # status; keduanya lolos juga tanpa kunci advisory, jadi BUKAN bukti kunci bekerja.
        # Bukti kunci ada di probe deterministik di bawah.
        # Skenario 1: event yang sama (id sama) dari 20 thread ke dua proses.
        payable = new_invoice(50000)
        hasil = kirim_serentak([(PORTS[i % 2], event("sama-1", payable)) for i in range(20)])
        check("dua proses: satu baris event", testdb.query("SELECT COUNT(*) AS n FROM events")[0]["n"] == 1)
        check("dua proses: tagihan lunas sekali", testdb.query("SELECT status FROM invoices")[0]["status"] == "paid")
        check("dua proses: satu webhook payment.paid", n_hook("payment.paid") == 1)
        check("dua proses: semua respons 200 dengan outcome paid",
              all(s == 200 and o == "paid" for s, o in hasil), str(hasil))

        # Skenario 2: id berbeda, nominal sama (PK events tidak melindungi).
        testdb.execute("DELETE FROM events"); testdb.execute("DELETE FROM webhook_deliveries")
        hasil, jobs = [], []
        for i in range(10):
            payable = new_invoice(60000 + i * 1000)
            jobs += [(PORTS[0], event(f"a{i}", payable)), (PORTS[1], event(f"b{i}", payable))]
        hasil = kirim_serentak(jobs)
        outcomes = sorted(o for _, o in hasil)
        check("id beda: semua respons 200", all(s == 200 for s, _ in hasil), str(hasil))
        check("id beda: tiap tagihan paid satu kali, event kedua unmatched",
              outcomes == ["paid"] * 10 + ["unmatched"] * 10, str(outcomes))
        check("id beda: 10 tagihan lunas oleh tepat 10 event", testdb.query(
            "SELECT COUNT(DISTINCT paid_event_id) AS n FROM invoices WHERE status='paid' "
            "AND payable>=60000")[0]["n"] == 10)
        check("id beda: 10 webhook payment.paid", n_hook("payment.paid") == 10)

        # Probe kunci: koneksi lain memegang kunci merchant, request harus tertahan.
        mid = testdb.query("SELECT id FROM merchants")[0]["id"]
        def probe(kunci, eid):
            with psycopg.connect(PG_URL, autocommit=False) as k:
                k.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (kunci,))
                out = []
                t = threading.Thread(target=lambda: out.append(signed(
                    PORTS[1], "/v1/listener/events", {"events": [event(eid, 12345)]}, dev)))
                t.start()
                t.join(1.0)
                tertahan = t.is_alive()
                k.commit()
            t.join(10)
            return tertahan, (not t.is_alive()) and out and out[0][0] == 200
        tertahan, selesai = probe(mid, "probe-1")
        check("kunci: request tertahan saat kunci merchant dipegang proses lain", tertahan)
        check("kunci: request selesai 200 setelah kunci dilepas", bool(selesai))
        tertahan, selesai = probe("merchant-lain", "probe-2")
        check("kunci: merchant lain tidak tertahan", not tertahan and bool(selesai))

        # Webhook worker tidak boleh menahan transaksi terbuka selama HTTP keluar.
        # Proses kedua dimatikan: pekerjanya tetap berputar tiap 2 detik dengan transaksi
        # sendiri, yang bisa tertangkap idle_tx() di bawah dan menggagalkannya secara palsu.
        procs[1].terminate()
        procs[1].wait(timeout=10)
        import http.server
        got, arrived = [], threading.Event()

        class Lambat(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
                got.append(1)
                arrived.set()
                time.sleep(3)
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *a):
                pass
        stub = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Lambat)
        threading.Thread(target=stub.serve_forever, daemon=True).start()

        def idle_tx():
            with psycopg.connect(PG_URL, autocommit=True) as a:
                return a.execute("SELECT COUNT(*) FROM pg_stat_activity WHERE application_name='qristrack' "
                                 "AND state='idle in transaction'").fetchone()[0]
        try:
            page("/settings", {"csrf": csrf(page("/settings")), "name": "Toko Kunci",
                               "webhook_url": f"http://127.0.0.1:{stub.server_port}/hook",
                               "webhook_secret": "s3cret"})
            # Antrean skenario sebelumnya (URL :9, di Windows tiap tolak ±2 detik) harus
            # habis dulu, kalau tidak worker masih sibuk saat pengiriman uji tiba.
            for _ in range(300):
                if not testdb.query("SELECT 1 FROM webhook_deliveries WHERE attempts=0"):
                    break
                time.sleep(0.2)
            testdb.execute("DELETE FROM webhook_deliveries")
            payable = new_invoice(70000)
            st, _ = signed(PORTS[0], "/v1/listener/events", {"events": [event("hook-1", payable)]}, dev)
            check("webhook lambat: event pelunasan diterima", st == 200)
            check("webhook lambat: stub menerima pengiriman", arrived.wait(15))
            time.sleep(1)  # stub masih tidur 3 detik: HTTP keluar sedang berjalan
            check("webhook lambat: tidak ada idle in transaction saat HTTP keluar", idle_tx() == 0)
            for _ in range(100):
                st_hook = testdb.query("SELECT status FROM webhook_deliveries WHERE event_type='payment.paid'")
                if st_hook and st_hook[0]["status"] != "pending":
                    break
                time.sleep(0.2)
            time.sleep(4)  # beri kesempatan kirim ulang yang salah
            check("webhook lambat: terkirim tepat sekali", len(got) == 1, str(len(got)))
            check("webhook lambat: baris pengiriman delivered", testdb.query(
                "SELECT status, attempts FROM webhook_deliveries WHERE event_type='payment.paid'")
                == [{"status": "delivered", "attempts": 1}])
        finally:
            stub.shutdown()

        # NUL di teks event: Postgres menolaknya, SQLite menyimpannya; dinormalkan ke U+FFFD.
        st, res = signed(PORTS[0], "/v1/listener/events",
                         {"events": [dict(event("nul-1", 12346), text="Pembayaran QRIS Rp12.346 diterima\u0000")]}, dev)
        check("NUL: event ber-NUL diterima 200", st == 200, str(res))
        check("NUL: teks tersimpan dengan U+FFFD", testdb.query(
            "SELECT text FROM events WHERE id LIKE ?", ("%nul-1",)) == [{"text": "Pembayaran QRIS Rp12.346 diterima\ufffd"}])
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        testdb.cleanup("lock")

    # Alat migrasi SQLite ke Postgres: dijalankan sebagai subproses karena
    # db.DB_SCHEMA tetap per proses dan skema test_compat sudah berisi.
    import subprocess
    import tempfile
    import migrate_sqlite_to_pg
    here = os.path.dirname(os.path.abspath(__file__))

    def bikin_sqlite(path, nul=False):
        """SQLite segar dari db.SCHEMA + MIGRATIONS; tiap tabel minimal 1 baris."""
        s = sqlite3.connect(path)
        s.executescript(db.SCHEMA)
        for stmt in db.MIGRATIONS:
            try:
                s.execute(stmt)
            except sqlite3.OperationalError:
                pass
        jumlah = {"contact_messages": 3, "invoices": 2}
        for t in tabel:
            info = s.execute(f"PRAGMA table_info({t})").fetchall()
            for i in range(1, jumlah.get(t, 1) + 1):
                v = {r[1]: (os.urandom(32) if r[2] == "BLOB" else i if r[2] == "INTEGER" else f"{r[1]}{i}")
                     for r in info}
                if t == "invoices":
                    v.update(status=("paid", "pending")[i - 1], payable=1000 + i)
                if t == "devices":
                    v["secret"] = SECRET
                if nul and t == "contact_messages" and i == 2:
                    v["message"] = "ada\x00nul"
                s.execute(f"INSERT INTO {t} ({','.join(v)}) VALUES ({','.join('?' * len(v))})", list(v.values()))  # noqa: S608 nama tabel/kolom dari kode, nilai lewat parameter
        s.commit()
        s.close()

    def jalankan(path, schema, *args):
        return subprocess.run([sys.executable, "-I", "migrate_sqlite_to_pg.py", "--sqlite", path, *args],
                              cwd=here, capture_output=True, text=True,
                              env=dict(os.environ, DATABASE_URL=PG_URL, DB_SCHEMA=schema))

    def pg_rows(schema, sql):
        with psycopg.connect(PG_URL, options=f"-c search_path={schema}") as pc:
            return pc.execute(sql).fetchall()

    SECRET = os.urandom(32)
    with tempfile.TemporaryDirectory() as tdir:
        try:
            lite_db = os.path.join(tdir, "src.db")
            bikin_sqlite(lite_db)
            before = os.path.getsize(lite_db), os.path.getmtime(lite_db)
            check("migrasi: tanpa --yes kode 4", migrate_sqlite_to_pg.main(["--sqlite", lite_db]) == 4)
            check("migrasi: tanpa --sqlite kode 4", migrate_sqlite_to_pg.main(["--yes"]) == 4)
            check("migrasi: berkas tidak ada kode 4",
                  migrate_sqlite_to_pg.main(["--sqlite", os.path.join(tdir, "tidak-ada.db"), "--yes"]) == 4)
            r = subprocess.run([sys.executable, "-I", "migrate_sqlite_to_pg.py", "--sqlite", lite_db, "--yes"],
                               cwd=here, capture_output=True, text=True,
                               env={k: v for k, v in os.environ.items() if k != "DATABASE_URL"})
            check("migrasi: tanpa DATABASE_URL kode 4", r.returncode == 4, r.stdout)

            r = jalankan(lite_db, "test_migr", "--yes")
            rc = r.returncode
            check("migrasi: kode keluar 0", rc == 0, r.stdout + r.stderr)
            check("migrasi: DATABASE_URL tidak dicetak", PG_URL not in r.stdout + r.stderr)
            n_pg = {t: pg_rows("test_migr", f"SELECT COUNT(*) FROM {t}")[0][0] for t in tabel}  # noqa: S608 nama tabel/kolom dari kode, nilai lewat parameter
            lite = sqlite3.connect(lite_db)
            n_sqlite = {t: lite.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tabel}  # noqa: S608 nama tabel/kolom dari kode, nilai lewat parameter
            lite.close()
            check("migrasi: jumlah baris sama di 17 tabel",
                  len(tabel) == 17 and all(n_pg[t] == n_sqlite[t] >= 1 for t in tabel), str(n_pg))
            pg_secret = pg_rows("test_migr", "SELECT secret FROM devices")[0][0]
            check("migrasi: secret perangkat identik", bytes(pg_secret) == SECRET and len(pg_secret) == 32)
            check("migrasi: status paid ikut tersalin", pg_rows(
                "test_migr", "SELECT COUNT(*) FROM invoices WHERE status='paid'")[0][0] == 1)
            with psycopg.connect(PG_URL, options="-c search_path=test_migr", autocommit=True) as pc:
                id_baru = pc.execute("INSERT INTO contact_messages (name,email,message,created_at) "
                                     "VALUES ('a','b','c',1) RETURNING id").fetchone()[0]
            check("migrasi: id contact_messages berikutnya 4", id_baru == 4, str(id_baru))
            r2 = jalankan(lite_db, "test_migr", "--yes")
            check("migrasi: menolak tujuan yang sudah berisi", r2.returncode == 2, r2.stdout + r2.stderr)
            check("migrasi: SQLite sumber tidak berubah",
                  (os.path.getsize(lite_db), os.path.getmtime(lite_db)) == before)

            # Teks ber-NUL ditolak Postgres: harus rollback total, bukan salinan separuh.
            nul_db = os.path.join(tdir, "nul.db")
            bikin_sqlite(nul_db, nul=True)
            r3 = jalankan(nul_db, "test_migr2", "--yes")
            check("migrasi: NUL membuat kode keluar bukan 0/2/3/4", r3.returncode == 1, r3.stdout + r3.stderr)
            check("migrasi: pesan galat menyebut tabel", "contact_messages" in r3.stdout, r3.stdout)
            check("migrasi: NUL tidak meninggalkan baris di tabel mana pun",
                  all(pg_rows("test_migr2", f"SELECT COUNT(*) FROM {t}")[0][0] == 0 for t in tabel))  # noqa: S608 nama tabel/kolom dari kode, nilai lewat parameter
        finally:
            for sk in ("test_migr", "test_migr2"):
                testdb.cleanup(sk[5:])

    # check_supabase.py: audit keamanan, dijalankan sebagai subproses melawan
    # role qris_app sungguhan di skema test_check (role anon/authenticated
    # tiruan dibuat agar blok REVOKE schema_pg.sql benar-benar jalan).
    import http.server
    import threading
    import check_supabase
    check("check: daftar tabel aplikasi berisi 17 tabel", len(check_supabase.TABEL) == 17)
    # URL qris_app dibangun dari bagian host:port saja: replace teks biasa
    # salah kena sandi kalau URL berbentuk postgres:postgres@host (CI).
    import secrets
    from urllib.parse import urlsplit, urlunsplit
    cs_sandi = secrets.token_hex(16)
    _u = urlsplit(PG_URL)
    cs_url = urlunsplit(_u._replace(netloc=f"qris_app:{cs_sandi}@{_u.netloc.rpartition('@')[2]}"))
    ROLES = ("anon", "authenticated", "qris_app")

    def cs_jalankan(url=cs_url, **extra):
        env = {k: v for k, v in os.environ.items() if not k.startswith("SUPABASE_")}
        env.update(DATABASE_URL=url, DB_SCHEMA="test_check", **extra)
        return subprocess.run([sys.executable, "-I", "check_supabase.py"], cwd=here,
                              capture_output=True, text=True, env=env)

    profil = []

    def cs_stub(status):
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                profil.append(self.headers.get("Accept-Profile"))
                self.send_response(status)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"[]")

            def log_message(self, *a):
                pass
        srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv

    dibuat = []
    adm = psycopg.connect(PG_URL, autocommit=True)
    try:
        for r in ROLES:
            if not adm.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (r,)).fetchone():
                # cs_sandi hanya heksadesimal, aman disisipkan sebagai literal
                adm.execute(f"CREATE ROLE {r} " + (f"LOGIN PASSWORD '{cs_sandi}'" if r == "qris_app" else "NOLOGIN"))
                dibuat.append(r)
        adm.execute("DROP SCHEMA IF EXISTS test_check CASCADE")
        adm.execute("CREATE SCHEMA test_check AUTHORIZATION qris_app")
        ri = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, '.'); import db; db.init()"], cwd=here,
                            capture_output=True, text=True,
                            env=dict(os.environ, DATABASE_URL=cs_url, DB_SCHEMA="test_check"))
        check("check: db.init sebagai qris_app berhasil", ri.returncode == 0, ri.stderr)
        check("check: REVOKE schema_pg.sql mencabut USAGE anon/authenticated", adm.execute(
            "SELECT NOT has_schema_privilege('anon','test_check','USAGE') AND "
            "NOT has_schema_privilege('authenticated','test_check','USAGE')").fetchone()[0])

        r = cs_jalankan()
        check("check: kasus aman keluar 0 tanpa TEMUAN", r.returncode == 0 and "TEMUAN" not in r.stdout
              and r.stdout.count("OK ") >= 5, r.stdout + r.stderr)

        r = cs_jalankan(url=PG_URL)
        check("check: login sebagai postgres jadi TEMUAN", r.returncode == 1 and
              "TEMUAN role koneksi" in r.stdout, r.stdout + r.stderr)

        adm.execute("GRANT USAGE ON SCHEMA test_check TO anon")
        r = cs_jalankan()
        adm.execute("REVOKE USAGE ON SCHEMA test_check FROM anon")
        check("check: USAGE anon jadi TEMUAN", r.returncode == 1 and
              "TEMUAN role anon" in r.stdout, r.stdout + r.stderr)

        adm.execute("ALTER TABLE test_check.invoices DISABLE ROW LEVEL SECURITY")
        r = cs_jalankan()
        adm.execute("ALTER TABLE test_check.invoices ENABLE ROW LEVEL SECURITY")
        check("check: RLS mati jadi TEMUAN", r.returncode == 1 and
              "TEMUAN RLS" in r.stdout and "invoices" in r.stdout, r.stdout + r.stderr)

        adm.execute("GRANT SELECT ON test_check.invoices TO authenticated")
        r = cs_jalankan()
        adm.execute("REVOKE SELECT ON test_check.invoices FROM authenticated")
        check("check: SELECT tabel authenticated jadi TEMUAN", r.returncode == 1 and
              "TEMUAN hak tabel" in r.stdout, r.stdout + r.stderr)

        adm.execute("CREATE TABLE public.invoices (id text)")
        r = cs_jalankan()
        adm.execute("DROP TABLE public.invoices")
        check("check: tabel aplikasi di public jadi TEMUAN", r.returncode == 1 and
              "TEMUAN tabel aplikasi di public" in r.stdout, r.stdout + r.stderr)

        for status, kode in ((200, 1), (404, 0)):
            srv = cs_stub(status)
            try:
                r = cs_jalankan(SUPABASE_URL=f"http://127.0.0.1:{srv.server_port}",
                                SUPABASE_ANON_KEY="kunci-palsu")
            finally:
                srv.shutdown()
            check(f"check: Data API status {status} mengirim Accept-Profile skema", profil[-1] == "test_check", str(profil))
            check(f"check: Data API status {status} keluar {kode}", r.returncode == kode and
                  ("TEMUAN Data API" in r.stdout) == (kode == 1) and "kunci-palsu" not in r.stdout,
                  r.stdout + r.stderr)
        r = cs_jalankan(SUPABASE_URL="http://127.0.0.1:1", SUPABASE_ANON_KEY="kunci-palsu")
        check("check: Data API tak terjangkau jadi TEMUAN", r.returncode == 1 and
              "TEMUAN tidak bisa memeriksa Data API" in r.stdout, r.stdout + r.stderr)
        r = subprocess.run([sys.executable, "-I", "check_supabase.py"], cwd=here, capture_output=True,
                           text=True, env={k: v for k, v in os.environ.items() if k != "DATABASE_URL"})
        check("check: tanpa DATABASE_URL keluar 4", r.returncode == 4 and "DATABASE_URL" in r.stdout, r.stdout)
    finally:
        adm.execute("DROP SCHEMA IF EXISTS test_check CASCADE")
        adm.execute("DROP TABLE IF EXISTS public.invoices")
        for r in dibuat:
            adm.execute(f"DROP OWNED BY {r}")
            adm.execute(f"DROP ROLE {r}")
        adm.close()

print(f"Semua {len(PASS)} pemeriksaan lolos.")
