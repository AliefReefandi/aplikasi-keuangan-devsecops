"""
DAST otomatis untuk CatatUang.

Script ini menyerang aplikasi yang SEDANG BERJALAN lewat HTTP (black-box),
sama seperti pengujian manual di docs/SECURITY_TESTING_REPORT.md,
tapi dijalankan otomatis di pipeline CI.

Jika ada satu skenario yang gagal, script keluar dengan exit code 1
sehingga pipeline ikut gagal (fail-fast).

Pemakaian:
    BASE_URL=http://127.0.0.1:5000 python dast/dast_attack.py
"""

import os
import re
import secrets
import sys
from datetime import date, timedelta

import requests

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:5000").rstrip("/")
TIMEOUT = 10
TANGGAL = (date.today() - timedelta(days=1)).isoformat()
XSS_PAYLOAD = "<script>alert('dast')</script>"

hasil = []


def catat(nama, lulus, keterangan=""):
    hasil.append((nama, lulus, keterangan))
    status = "LULUS" if lulus else "GAGAL"
    print(f"[{status}] {nama}" + (f" -> {keterangan}" if keterangan else ""))


def ambil_csrf(sesi, path):
    r = sesi.get(BASE_URL + path, timeout=TIMEOUT)
    cocok = re.search(r'name="csrf_token" value="([^"]+)"', r.text)
    if not cocok:
        raise RuntimeError(f"Token CSRF tidak ditemukan di {path}")
    return cocok.group(1)


def daftar(sesi, username, password):
    token = ambil_csrf(sesi, "/register")
    return sesi.post(
        BASE_URL + "/register",
        data={
            "csrf_token": token,
            "username": username,
            "password": password,
            "konfirmasi_password": password,
        },
        allow_redirects=False,
        timeout=TIMEOUT,
    )


def login(sesi, username, password):
    token = ambil_csrf(sesi, "/login")
    return sesi.post(
        BASE_URL + "/login",
        data={"csrf_token": token, "username": username, "password": password},
        allow_redirects=False,
        timeout=TIMEOUT,
    )


def tambah_transaksi(sesi, deskripsi):
    token = ambil_csrf(sesi, "/transaksi")
    r = sesi.post(
        BASE_URL + "/transaksi",
        data={
            "csrf_token": token,
            "jenis": "pemasukan",
            "nominal": "100000",
            "kategori": "Gaji",
            "deskripsi": deskripsi,
            "tanggal": TANGGAL,
        },
        allow_redirects=False,
        timeout=TIMEOUT,
    )
    cocok = re.search(r"baru=(\d+)", r.headers.get("Location", ""))
    return r, (int(cocok.group(1)) if cocok else None)


def uji_security_headers():
    r = requests.get(BASE_URL + "/login", timeout=TIMEOUT)
    wajib = {
        "Content-Security-Policy": None,
        "X-Frame-Options": "DENY",
        "X-Content-Type-Options": "nosniff",
    }
    kurang = [
        h for h, nilai in wajib.items()
        if h not in r.headers or (nilai and r.headers[h] != nilai)
    ]
    catat("Security headers", not kurang, f"kurang/salah: {kurang}" if kurang else "")


def uji_sql_injection():
    sesi = requests.Session()
    r = login(sesi, "' OR '1'='1' -- ", "apa saja")
    lulus = r.status_code == 401 and "/dashboard" not in r.headers.get("Location", "")
    catat("SQL Injection pada login", lulus, f"status {r.status_code}")

def uji_endpoint_debug():
    r = requests.get(BASE_URL + "/test-db", allow_redirects=False, timeout=TIMEOUT)
    catat("Endpoint debug /test-db tidak tersedia", r.status_code == 404, f"status {r.status_code}")

def uji_csrf(sesi):
    r = sesi.post(
        BASE_URL + "/transaksi",
        data={
            "jenis": "pemasukan",
            "nominal": "5000",
            "kategori": "Tanpa token",
            "deskripsi": "",
            "tanggal": TANGGAL,
        },
        allow_redirects=False,
        timeout=TIMEOUT,
    )
    tersimpan = "baru=" in r.headers.get("Location", "")
    catat("CSRF (request tanpa token ditolak)", not tersimpan, f"status {r.status_code}")


def uji_xss(sesi):
    r, transaksi_id = tambah_transaksi(sesi, XSS_PAYLOAD)
    if transaksi_id is None:
        catat("Stored XSS di deskripsi transaksi", False, f"gagal menambah transaksi (status {r.status_code})")
        return None
    halaman = sesi.get(BASE_URL + "/riwayat", timeout=TIMEOUT).text
    lulus = XSS_PAYLOAD not in halaman and "&lt;script&gt;" in halaman
    catat("Stored XSS di deskripsi transaksi", lulus, "payload tampil sebagai teks" if lulus else "payload tidak di-escape")
    return transaksi_id


def uji_idor(sesi_penyerang, id_korban):
    r = sesi_penyerang.get(f"{BASE_URL}/transaksi/edit/{id_korban}", allow_redirects=False, timeout=TIMEOUT)
    catat("IDOR: buka edit transaksi milik user lain", r.status_code == 404, f"status {r.status_code}")

    token = ambil_csrf(sesi_penyerang, "/transaksi")
    r = sesi_penyerang.post(
        f"{BASE_URL}/transaksi/hapus/{id_korban}",
        data={"csrf_token": token},
        allow_redirects=False,
        timeout=TIMEOUT,
    )
    catat("IDOR: hapus transaksi milik user lain", r.status_code == 404, f"status {r.status_code}")


def uji_rate_limit():
    sesi = requests.Session()
    kode = []
    for _ in range(8):
        token = ambil_csrf(sesi, "/login")
        r = sesi.post(
            BASE_URL + "/login",
            data={"csrf_token": token, "username": "dast_bruteforce", "password": "salah123"},
            allow_redirects=False,
            timeout=TIMEOUT,
        )
        kode.append(r.status_code)
        if r.status_code == 429:
            break
    catat("Rate limit login (brute force)", 429 in kode, f"status: {kode}")


def main():
    print(f"Target DAST: {BASE_URL}\n")
    akhiran = secrets.token_hex(3)
    password = "Dast" + secrets.token_hex(4) + "9"
    korban, penyerang = f"dast_korban_{akhiran}", f"dast_penyerang_{akhiran}"

    uji_security_headers()
    uji_sql_injection()
    uji_endpoint_debug()

    sesi_korban = requests.Session()
    sesi_penyerang = requests.Session()
    for sesi, nama in ((sesi_korban, korban), (sesi_penyerang, penyerang)):
        r = daftar(sesi, nama, password)
        if r.status_code != 302:
            print(f"Registrasi {nama} gagal (status {r.status_code}), pengujian dihentikan.")
            sys.exit(1)
        r = login(sesi, nama, password)
        if "/dashboard" not in r.headers.get("Location", ""):
            print(f"Login {nama} gagal (status {r.status_code}), pengujian dihentikan.")
            sys.exit(1)

    uji_csrf(sesi_korban)
    id_korban = uji_xss(sesi_korban)
    if id_korban is not None:
        uji_idor(sesi_penyerang, id_korban)

    # Dijalankan terakhir karena akan memblokir login dari IP ini selama 1 menit.
    uji_rate_limit()

    gagal = [h for h in hasil if not h[1]]
    print(f"\nRingkasan: {len(hasil) - len(gagal)} lulus, {len(gagal)} gagal dari {len(hasil)} skenario")
    sys.exit(1 if gagal else 0)


if __name__ == "__main__":
    main()
