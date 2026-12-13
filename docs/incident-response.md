# Incident Response Runbook — CatatUang

## 1. Tujuan

Dokumen ini menjelaskan prosedur penanganan insiden pada aplikasi CatatUang yang terdeteksi melalui alert Grafana, yaitu dugaan brute force login, aplikasi tidak aktif, dan tingginya error server.

## 2. Deteksi Insiden

Insiden terdeteksi melalui Grafana Alerting. Seluruh alert rule dibuat otomatis dari file `monitoring/grafana/provisioning/alerting/rules.yml` dan dievaluasi setiap 30 detik.

| Alert | Kondisi | Durasi (`for`) | Severity |
|---|---|---|---|
| Dugaan Brute Force Login | Jumlah event `LOGIN_GAGAL` + `RATE_LIMIT` lebih dari 10 dalam 5 menit | 30 detik | warning |
| Aplikasi CatatUang Down | Prometheus tidak dapat mengambil metrics aplikasi (`up = 0`) | 1 menit | critical |
| Error 5xx Tinggi | Lebih dari 5% request berakhir dengan error 5xx dalam 5 menit | 5 menit | critical |

Event `LOGIN_GAGAL` dan `RATE_LIMIT` dihitung bersama agar serangan cepat (yang langsung terkena rate limit) maupun serangan lambat (yang tidak melewati batas rate limit) tetap terdeteksi.

Notifikasi dikirim melalui email kepada administrator. Email pertama dikirim sekitar 30 detik setelah alert aktif, dan pengingat untuk alert yang sama dikirim ulang setiap 4 jam selama alert masih aktif.

## 3. Prosedur Umum

**Tahap 1 — Identifikasi**

Administrator memeriksa email notifikasi dari Grafana, lalu membuka dashboard **CatatUang - Monitoring Aplikasi & Keamanan** untuk melihat kondisi aplikasi dan jenis event keamanan yang meningkat.

**Tahap 2 — Investigasi**

Administrator memeriksa log melalui panel **Log Keamanan (security.log)** di dashboard atau melalui Grafana Explore dengan datasource Loki.

| Kebutuhan | Query Loki |
|---|---|
| Log keamanan aplikasi | `{job="catatuang-security"}` |
| Login gagal saja | `{job="catatuang-security"} \|= "LOGIN_GAGAL"` |
| Log container aplikasi (termasuk access log) | `{job="docker", service="app"}` |
| Log container database | `{job="docker", service="db"}` |

Hal yang perlu diperhatikan:
- IP address sumber aktivitas.
- Username yang digunakan.
- Waktu kejadian.
- Jumlah dan pola request.

**Tahap 3 — Mitigasi**

Tindakan disesuaikan dengan jenis insiden (lihat bagian 4).

**Tahap 4 — Pemulihan**

Administrator memastikan aplikasi dapat diakses kembali, fitur login dan transaksi berjalan normal, status alert di Grafana kembali menjadi **Normal**, dan email **[RESOLVED]** diterima.

**Tahap 5 — Dokumentasi**

Administrator menyimpan bukti alert, log aktivitas, waktu kejadian, tindakan mitigasi, dan hasil penanganan insiden.

## 4. Penanganan per Jenis Insiden

### 4.1 Dugaan Brute Force Login

1. Pastikan rate limiting berjalan, yaitu terdapat event `RATE_LIMIT` di log dan penyerang menerima HTTP 429.
2. Catat IP address dan username yang menjadi sasaran.
3. Jika serangan terus berlanjut, batasi akses dari IP tersebut. Pada lingkungan server, pemblokiran dapat dilakukan melalui firewall. Pada lingkungan pengembangan saat ini, mekanisme ini belum diterapkan.
4. Hubungi pemilik akun jika ada indikasi akun berhasil diakses, lalu lakukan reset password dan hapus sesi yang aktif.

### 4.2 Aplikasi CatatUang Down

1. Periksa status container:
   ```powershell
   docker compose ps
   docker compose logs --tail=50 app
   ```
2. Jika container berhenti karena error sementara, jalankan kembali:
   ```powershell
   docker compose up -d app
   ```
3. Jika aplikasi gagal berjalan setelah deployment versi baru, lakukan rollback sesuai [Rollback Procedure](rollback-procedure.md).

### 4.3 Error 5xx Tinggi

1. Periksa log container aplikasi dan database melalui Grafana Explore (`{job="docker", service="app"}` dan `{job="docker", service="db"}`).
2. Pastikan container database berstatus **healthy**:
   ```powershell
   docker compose ps db
   ```
3. Jika database tidak berjalan, jalankan kembali dengan `docker compose up -d db`.
4. Jika error muncul setelah deployment versi baru, lakukan rollback sesuai [Rollback Procedure](rollback-procedure.md).

## 5. Monitoring Setelah Insiden

Setelah insiden ditangani, administrator memantau dashboard Grafana dan memastikan tidak terdapat peningkatan event keamanan atau error yang mencurigakan.

## 6. Evaluasi

Hasil penanganan insiden digunakan untuk mengevaluasi efektivitas mekanisme keamanan aplikasi dan menentukan perbaikan yang diperlukan, misalnya menyesuaikan batas alert atau menambahkan aturan rate limiting.
