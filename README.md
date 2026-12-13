# CatatUang

CatatUang adalah aplikasi web untuk mencatat pemasukan dan pengeluaran pribadi. Pengguna bisa membuat akun, mencatat transaksi, melihat riwayat, dan memantau total pemasukan, pengeluaran, serta saldo di dashboard.

Aplikasi ini dikembangkan dengan pendekatan **DevSecOps**, jadi keamanan tidak hanya dicek di akhir, tapi dimasukkan ke setiap tahap: perancangan (threat modeling), penulisan kode, pipeline CI/CD, sampai monitoring setelah aplikasi berjalan.

## Teknologi

| Bagian | Yang dipakai |
|---|---|
| Aplikasi | Python 3.12, Flask, Gunicorn |
| Database | MySQL 8 |
| Container | Docker dan Docker Compose |
| CI/CD | GitHub Actions |
| Monitoring | Prometheus, Grafana Alloy, Loki, Grafana |

## Arsitektur Singkat

Semua komponen berjalan sebagai container dan dibagi ke empat jaringan Docker:

| Jaringan | Isi | Keterangan |
|---|---|---|
| `frontend` | app, grafana | Satu-satunya yang punya port ke host, itu pun hanya di `127.0.0.1` |
| `backend` | app, db, db-init | Internal, database tidak bisa diakses dari luar |
| `monitoring` | app, prometheus, alloy, loki, grafana | Internal, untuk metrics dan log |
| `docker-api` | alloy, docker-proxy | Internal, khusus untuk membaca log container |

## Fitur Keamanan Aplikasi

- Password disimpan dalam bentuk hash (Werkzeug)
- Semua query memakai parameterized query untuk mencegah SQL Injection
- Token CSRF di setiap form POST
- Transaksi hanya bisa dibuka, diubah, atau dihapus oleh pemiliknya (mencegah IDOR)
- Rate limiting: login 5 kali per menit dan registrasi 3 kali per menit
- Security headers: CSP, X-Frame-Options, X-Content-Type-Options, dan lainnya
- Cookie session HttpOnly dan SameSite=Lax
- Container aplikasi berjalan sebagai user non-root, dengan `no-new-privileges`, `cap_drop: ALL`, serta batas memori, CPU, dan jumlah proses
- Setiap kejadian keamanan dicatat ke `security.log`

## Cara Menjalankan

1. Salin file environment, lalu isi password, secret key, dan pengaturan email:
   ```powershell
   copy .env.example .env
   ```
2. Build image aplikasi. Nama tag harus sama dengan `APP_IMAGE` (atau nilai default di `docker-compose.yml`):
   ```powershell
   docker build -t catatuang-app:v1.0.0-security-monitoring .
   ```
3. Jalankan semua service:
   ```powershell
   docker compose up -d
   ```
4. Buka aplikasi di http://127.0.0.1:5000 dan Grafana di http://127.0.0.1:3000

> Jangan menjalankan `docker compose down -v` karena perintah itu ikut menghapus volume database.

## Pipeline CI/CD

Pipeline ada di `.github/workflows/ci.yml` dan berjalan setiap ada push atau pull request ke branch yang terdaftar. Kalau salah satu job gagal, pull request tidak di-merge.

| Job | Isi pemeriksaan |
|---|---|
| Gitleaks Secret Detection | Mencari password, token, atau kunci rahasia di seluruh riwayat commit |
| Security Scan and Automated Testing | Bandit (SAST), pip-audit (kerentanan library), pytest (11 test) |
| Docker Build and Image Security Scan | Build image lalu scan dengan Trivy, gagal jika ada kerentanan HIGH atau CRITICAL yang sudah ada perbaikannya |
| Infrastructure as Code Security Scan | Checkov untuk memeriksa `docker-compose.yml` |
| DAST - Dynamic Security Testing | Menjalankan aplikasi dengan Docker Compose, lalu menyerangnya dengan skenario serangan dan OWASP ZAP |

Job DAST baru berjalan setelah job test dan scan image lolos.

## DAST Otomatis

DAST dijalankan terhadap aplikasi yang benar-benar hidup di runner GitHub Actions, bukan hanya membaca kode.

- **`dast/dast_attack.py`** menjalankan 7 skenario serangan: security headers, SQL Injection pada login, request tanpa token CSRF, stored XSS, IDOR (edit dan hapus transaksi milik akun lain), dan brute force login sampai kena rate limit. Kalau ada satu yang gagal, pipeline merah.
- **OWASP ZAP baseline scan** menjelajahi aplikasi dan memeriksa response. Aturan di `.zap/rules.tsv` membuat pipeline gagal jika header keamanan, flag cookie, atau token CSRF hilang.
- Laporan ZAP (HTML dan JSON) bisa diunduh dari bagian **Artifacts** di setiap run GitHub Actions.

Script serangan juga bisa dijalankan di laptop selama aplikasi sedang berjalan:

```powershell
$env:BASE_URL = "http://127.0.0.1:5000"
python dast/dast_attack.py
```

## Monitoring dan Alert

- **Prometheus** mengambil metrics aplikasi setiap 15 detik dari port internal 9200, termasuk metric `catatuang_security_events_total` untuk kejadian keamanan.
- **Grafana Alloy** mengirim `security.log` dan log semua container ke **Loki**. Log container dibaca lewat `docker-socket-proxy` yang hanya mengizinkan akses baca.
- **Grafana** menampilkan dashboard dan mengirim alert lewat email untuk tiga kondisi:

| Alert | Kondisi |
|---|---|
| Aplikasi CatatUang Down | Prometheus tidak bisa mengambil metrics aplikasi selama 1 menit |
| Dugaan Brute Force Login | Jumlah `LOGIN_GAGAL` + `RATE_LIMIT` lebih dari 10 dalam 5 menit |
| Error 5xx Tinggi | Lebih dari 5% request berakhir error 5xx selama 5 menit |

Datasource, dashboard, dan alert dibuat otomatis dari folder `monitoring/grafana/provisioning`.

## Dokumentasi

- [Security Testing Report](docs/SECURITY_TESTING_REPORT.md)
- [Incident Response Runbook](docs/incident-response.md)
- [Rollback Procedure](docs/rollback-procedure.md)

## Struktur Folder

```
.github/workflows/   Pipeline CI/CD
.zap/                Aturan OWASP ZAP
dast/                Script DAST otomatis
docs/                Dokumentasi keamanan dan operasional
evidence/            Screenshot bukti pengujian
monitoring/          Konfigurasi Prometheus, Alloy, Loki, dan Grafana
templates/, static/  Tampilan aplikasi
tests/               Pengujian otomatis (pytest)
app.py               Aplikasi Flask
```
