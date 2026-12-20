#!/usr/bin/env python3
"""Wizard setup interaktif (tanya-jawab) untuk server MCP QRISTrack.

Jalankan: python3 setup.py
Wizard akan menanyakan alamat server dan API key, menguji koneksi,
lalu membuatkan konfigurasi siap pakai untuk klien MCP pilihan Anda.
"""
from __future__ import annotations

import getpass
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER_PATH = os.path.join(HERE, "qris_mcp_server.py")


def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    try:
        val = input(f"{prompt}{suffix}: ").strip()
    except EOFError:
        val = ""
    return val or default


def ask_secret(prompt: str) -> str:
    if not sys.stdin.isatty():  # dipipa/diuji otomatis: baca biasa
        return ask(prompt)
    try:
        return getpass.getpass(f"{prompt}: ").strip()
    except Exception:
        return ask(prompt)


def test_connection(base: str, key: str) -> tuple[bool, str]:
    req = urllib.request.Request(base.rstrip("/") + "/api/v2/devices")  # noqa: S310 URL dari konfigurasi operator, bukan input pengguna
    req.add_header("Authorization", f"Bearer {key}")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: S310 URL dari konfigurasi operator, bukan input pengguna
            data = json.loads(resp.read().decode() or "{}")
            n = len(data.get("data", data)) if isinstance(data, (dict, list)) else 0
            return True, f"terhubung, {n} perangkat terbaca"
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return False, (f"HTTP {e.code}: API key ditolak / scope kurang. "
                           "Periksa key di dashboard menu Pengaturan.")
        return False, f"HTTP {e.code} dari server"
    except Exception as e:
        return False, f"tidak bisa menghubungi server: {e}"


def main() -> None:
    print("=== Setup MCP QRISTrack ===")
    print("Jawab pertanyaan berikut; tekan Enter untuk memakai nilai bawaan.\n")

    base = ask("1) Alamat server QRISTrack", "http://127.0.0.1:8791")
    print("   (contoh: https://qris.tokoanda.id — tanpa garis miring di akhir)")
    key = ask_secret("2) API key merchant (dari dashboard > Pengaturan)")
    if not key:
        print("API key kosong — buat dulu di dashboard, lalu jalankan lagi.")
        return

    print("\nMenguji koneksi...")
    ok, msg = test_connection(base, key)
    print(("OK: " if ok else "GAGAL: ") + msg)
    if not ok:
        lanjut = ask("Tetap lanjut membuat konfigurasi? (y/n)", "n")
        if lanjut.lower() != "y":
            return

    print("\n3) Klien MCP yang akan dipakai:")
    print("   1. Claude Desktop")
    print("   2. Muse")
    print("   3. Lainnya (JSON generik)")
    pilihan = ask("Pilih nomor", "1")

    env = {"QRIS_API_BASE": base.rstrip("/"), "QRIS_API_KEY": key}
    if pilihan == "2":
        config_text = (
            "Jalankan perintah ini:\n\n"
            f"claude mcp add qristrack "
            f"-e QRIS_API_BASE={env['QRIS_API_BASE']} "
            f"-e QRIS_API_KEY={key} "
            f"-- python3 {SERVER_PATH}\n")
    else:
        config = {"mcpServers": {"qristrack": {
            "command": "python3",
            "args": [SERVER_PATH],
            "env": env,
        }}}
        config_text = json.dumps(config, indent=2)
        if pilihan == "1":
            config_text = ("Tempelkan ke claude_desktop_config.json "
                           "(gabungkan dengan mcpServers yang sudah ada):\n\n"
                           + config_text)

    print("\n=== Konfigurasi Anda ===\n")
    print(config_text)

    simpan = ask("\nSimpan konfigurasi ini ke file? (y/n)", "n")
    if simpan.lower() == "y":
        path = ask("Nama file", os.path.join(HERE, "mcp-config.json"))
        # Berkas memuat API key: buat dengan izin 0600 (hanya pemilik), bukan bawaan umask.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        if hasattr(os, "fchmod"):  # berkas lama tidak ikut mode 0600 dari os.open
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(config_text + "\n")
        print(f"Tersimpan ke {path}")

    print("\nSelesai. Setelah klien MCP dimuat ulang, coba tanya AI Anda:")
    print('  "HP listener saya masih online?" atau '
          '"Buatkan tagihan Rp50.000 untuk top up saldo."')


if __name__ == "__main__":
    main()
