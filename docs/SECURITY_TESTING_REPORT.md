# SECURITY TESTING REPORT
## Secure Personal Finance Management Application

### 1. Informasi Pengujian

| Informasi | Keterangan |
|---|---|
| Nama aplikasi | CatatUang |
| Jenis pengujian | Security Testing manual dan DAST otomatis |
| Tanggal pengujian | 23 November 2026 (manual), 13 Desember 2026 (DAST otomatis) |
| Environment | Docker Desktop |
| Backend | Flask |
| Database | MySQL 8.0 |
| Web Server | Gunicorn |
| Branch | feature-part-b-security-testing |

### 2. Tujuan Pengujian

Security Testing dilakukan untuk mengevaluasi mekanisme keamanan aplikasi CatatUang, khususnya perlindungan terhadap SQL Injection, Cross-Site Scripting (XSS), akses tidak sah, penyalahgunaan autentikasi, Cross-Site Request Forgery (CSRF), dan keamanan HTTP response headers.

### 3. Hasil Pengujian

#### 3.1 SQL Injection

**Pengujian Login**

Payload:
`' OR '1'='1' --`

Hasil: Aplikasi menolak percobaan login dan menampilkan pesan username atau password salah.

Analisis: Query login menggunakan parameterized query dengan placeholder `%s`, sehingga input pengguna tidak digabungkan langsung ke perintah SQL.

**Pengujian Filter Riwayat**

Payload:
`' OR '1'='1' --`

Hasil: Halaman riwayat tetap berjalan normal dan tidak menampilkan error SQL.

Analisis: Parameter `jenis` divalidasi menggunakan `JENIS_VALID`. Input yang tidak valid dikosongkan sebelum digunakan dalam query.

Kesimpulan: Tidak ditemukan indikasi SQL Injection pada kedua skenario yang diuji.

#### 3.2 Cross-Site Scripting (XSS)

Payload:
`<script>alert('XSS Test')</script>`

Lokasi pengujian:
- Deskripsi transaksi pada halaman Riwayat.
- Kolom deskripsi pada halaman Edit Transaksi.

Hasil: Payload ditampilkan sebagai teks biasa dan tidak mengeksekusi JavaScript. Tidak muncul pop-up XSS.

Kesimpulan: Perlindungan terhadap XSS bekerja pada kedua skenario yang diuji.

#### 3.3 Authentication Testing

Pengujian dilakukan dengan logout dari aplikasi, kemudian mencoba mengakses endpoint `/dashboard` secara langsung.

Hasil: Aplikasi mengarahkan pengguna kembali ke halaman login.

Analisis: Endpoint dashboard dilindungi oleh mekanisme `login_required`.

Kesimpulan: Pengguna yang belum terautentikasi tidak dapat mengakses dashboard pada skenario pengujian.

#### 3.4 Broken Access Control / IDOR

Pengujian menggunakan dua akun:
- Akun A: Reefandi.
- Akun B: UserTestB.

Transaksi milik akun B memiliki ID 21.

Pengujian dilakukan dengan login menggunakan akun A, kemudian mencoba mengakses:

`/transaksi/edit/21`

Hasil: Aplikasi menampilkan HTTP 404 dan menolak akses terhadap transaksi milik akun B.

Selain itu, transaksi akun B tidak muncul dalam riwayat akun A.

Analisis: Backend menggunakan kombinasi ID transaksi dan user_id untuk mengambil data transaksi.

Kesimpulan: Isolasi data antar pengguna berjalan pada skenario yang diuji.

#### 3.5 Proteksi Endpoint Penghapusan

Pemeriksaan dilakukan melalui analisis kode fungsi `hapus_transaksi()`.

Ditemukan pemeriksaan kepemilikan transaksi menggunakan `ambil_transaksi(cursor, id, user_id)` sebelum penghapusan dilakukan.

Query DELETE juga menggunakan parameter:

`DELETE FROM transaksi WHERE id = %s AND user_id = %s`

Kesimpulan: Implementasi kode telah membatasi penghapusan berdasarkan kepemilikan transaksi. Pada pengujian manual, endpoint ini hanya diverifikasi melalui pemeriksaan kode. Pengujian langsung terhadap penghapusan lintas pengguna kemudian dilakukan secara otomatis oleh DAST pada pipeline (lihat bagian 5), dan permintaan tersebut ditolak dengan HTTP 404.

#### 3.6 Rate Limiting

Konfigurasi yang ditemukan:
- Registrasi: 3 request per menit.
- Login: 5 request per menit.

Pengujian login dilakukan menggunakan akun pengujian dengan password yang salah.

Hasil:
- Lima percobaan login gagal tercatat.
- Percobaan berikutnya terkena pembatasan.
- Browser menampilkan HTTP 429 Too Many Requests.
- Log aplikasi mencatat `RATE_LIMIT`.

Kesimpulan: Rate limiting login berhasil diuji secara langsung.

#### 3.7 Cross-Site Request Forgery (CSRF)

Pengujian dilakukan dengan mengirimkan HTTP POST ke endpoint `/login` tanpa menyertakan token CSRF.

Hasil:
- HTTP Response: 302 FOUND.
- Redirect: `/login`.
- Aplikasi mencatat `CSRF_DITOLAK`.

Analisis: Fungsi `cek_csrf()` memeriksa token pada session dan form menggunakan `secrets.compare_digest()`.

Kesimpulan: Request POST tanpa token CSRF yang valid berhasil ditolak.

#### 3.8 Security Headers

Pemeriksaan dilakukan menggunakan perintah:

`curl.exe -I http://localhost:5000`

Header yang ditemukan:
- X-Content-Type-Options: nosniff
- X-Frame-Options: DENY
- Referrer-Policy: same-origin
- Content-Security-Policy
- Cross-Origin-Opener-Policy: same-origin
- Cross-Origin-Resource-Policy: same-origin
- Cross-Origin-Embedder-Policy: require-corp
- Permissions-Policy
- Cache-Control: no-store

Kesimpulan: Header keamanan ditemukan pada HTTP response yang diuji.

### 4. Rekapitulasi Hasil

| No. | Pengujian | Hasil |
|---|---|---|
| 1 | SQL Injection Login | Tidak ditemukan indikasi kerentanan |
| 2 | SQL Injection Riwayat | Tidak ditemukan indikasi kerentanan |
| 3 | XSS Deskripsi Transaksi | Tidak berhasil dieksekusi |
| 4 | XSS Halaman Edit | Tidak berhasil dieksekusi |
| 5 | Authentication Testing | Berhasil dilindungi |
| 6 | Broken Access Control / IDOR | Akses ditolak |
| 7 | Isolasi Data Pengguna | Berjalan sesuai harapan |
| 8 | Proteksi Endpoint Penghapusan | Terverifikasi melalui pemeriksaan kode dan DAST otomatis |
| 9 | Rate Limiting | Berhasil diuji |
| 10 | CSRF Protection | Berhasil diuji |
| 11 | Security Headers | Ditemukan pada response |

### 5. DAST Otomatis pada Pipeline CI/CD

Setelah pengujian manual, sebagian besar skenario di atas dijadikan pengujian otomatis pada job **DAST - Dynamic Security Testing** di `.github/workflows/ci.yml`. Job ini berjalan setelah job pengujian dan pemindaian image berhasil.

Alur job DAST:

1. GitHub Actions membuat file `.env` khusus CI dengan password acak.
2. Image aplikasi dibangun, lalu aplikasi dan database dijalankan dengan `docker compose up -d app`.
3. Job menunggu sampai halaman `/login` dapat diakses.
4. Script `dast/dast_attack.py` menjalankan skenario serangan.
5. OWASP ZAP baseline scan dijalankan terhadap `http://127.0.0.1:5000`.
6. Laporan ZAP disimpan sebagai artifact `zap-report`.

#### 5.1 Skenario Serangan

Script `dast/dast_attack.py` mengirim request HTTP ke aplikasi yang sedang berjalan. Script membuat dua akun uji (korban dan penyerang) dengan nama acak, lalu menjalankan skenario berikut.

| No. | Skenario | Hasil yang Diharapkan | Hasil 13 Desember 2026 |
|---|---|---|---|
| 1 | Security headers pada `/login` | CSP, X-Frame-Options DENY, X-Content-Type-Options nosniff tersedia | Lulus |
| 2 | SQL Injection login (`' OR '1'='1' -- `) | Ditolak dengan HTTP 401 | Lulus (401) |
| 3 | Tambah transaksi tanpa token CSRF | Ditolak, transaksi tidak tersimpan | Lulus (302 ke dashboard) |
| 4 | Stored XSS pada deskripsi transaksi | Payload tampil sebagai teks di halaman riwayat | Lulus |
| 5 | IDOR: membuka edit transaksi milik akun lain | HTTP 404 | Lulus (404) |
| 6 | IDOR: menghapus transaksi milik akun lain | HTTP 404 | Lulus (404) |
| 7 | Brute force login | Diblokir dengan HTTP 429 | Lulus (429) |

Jika salah satu skenario gagal, script berhenti dengan exit code 1 sehingga pipeline gagal.

#### 5.2 OWASP ZAP Baseline Scan

ZAP menjelajahi aplikasi selama maksimal 2 menit dan memeriksa response menggunakan aturan pasif. Aturan pada `.zap/rules.tsv` menetapkan temuan berikut sebagai **FAIL**:

| ID | Aturan |
|---|---|
| 10020 | Anti-clickjacking Header (X-Frame-Options) |
| 10021 | X-Content-Type-Options Header Missing |
| 10038 | Content Security Policy Header Not Set |
| 10010 | Cookie No HttpOnly Flag |
| 10054 | Cookie without SameSite Attribute |
| 10202 | Absence of Anti-CSRF Tokens |

Aturan 10011 (Cookie Without Secure Flag) diabaikan karena pipeline menggunakan HTTP. Pada server produksi, opsi `SESSION_COOKIE_SECURE=true` diaktifkan.

Hasil scan: **FAIL 0, WARN 3, PASS 65**. Ketiga peringatan bersifat informasi:

| ID | Peringatan | Penjelasan |
|---|---|---|
| 10049 | Non-Storable Content | Disengaja, aplikasi mengirim `Cache-Control: no-store` agar data keuangan tidak tersimpan di cache browser |
| 10111 | Authentication Request Identified | ZAP mengenali form login |
| 10112 | Session Management Response Identified | ZAP mengenali cookie session |

#### 5.3 Keterbatasan

ZAP baseline scan hanya melakukan pemindaian pasif pada halaman yang dapat diakses tanpa login. Pengujian halaman yang membutuhkan login dilakukan oleh skenario serangan pada bagian 5.1.

### 6. Kesimpulan

Berdasarkan pengujian yang telah dilakukan, aplikasi CatatUang telah menerapkan beberapa mekanisme keamanan, seperti parameterized query, validasi input, autentikasi pengguna, pembatasan akses berdasarkan kepemilikan data, rate limiting, CSRF token, serta HTTP security headers.

Seluruh skenario pengujian langsung memberikan hasil sesuai perlindungan yang diharapkan. Sebagian besar skenario juga dijalankan secara otomatis oleh DAST di pipeline CI/CD, sehingga setiap perubahan kode diuji kembali sebelum digabungkan ke branch utama.

Namun, hasil ini terbatas pada skenario dan environment pengujian yang dilakukan. Pengujian ini belum dapat menjamin bahwa seluruh kemungkinan kerentanan keamanan telah ditemukan atau ditangani.

### 7. Bukti Pengujian

Seluruh screenshot dan bukti pendukung disimpan dalam direktori:

`evidence/part-b/`

Bukti tersebut mencakup hasil pengujian SQL Injection, XSS, autentikasi, kontrol akses, rate limiting, CSRF, dan security headers. Hasil DAST otomatis dapat dilihat pada log job DAST dan artifact `zap-report` di setiap run GitHub Actions.