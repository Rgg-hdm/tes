# AsmaCare 3.0 — prototipe akademik

## Instalasi Windows
Ekstrak ZIP, buka terminal pada folder proyek, jalankan:

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python reset_admin.py
    .venv\Scripts\python app.py

Buka http://127.0.0.1:5000. Email admin: admin@asma.local. Password ditentukan sendiri melalui reset_admin.py. Password admin lama dinonaktifkan. Database asli disalin; jangan publikasikan data akun. Bootstrap memerlukan internet. Untuk sesi persisten tetapkan SECRET_KEY melalui environment; tanpa itu sesi berakhir saat server dimulai ulang.

## Perubahan
CSRF, logout POST, session refresh, debug nonaktif, koneksi SQLite ditutup, transaksi konsultasi dan log atomik, modul inferensi terpisah, edit/hapus master, nonaktif gejala, edit/hapus pengguna dengan perlindungan admin, navigasi dan tema baru. Akun yang terkait konsultasi tidak dapat dihapus. Registrasi menyediakan pembuatan akun pengguna.

## Batasan
Bobot positif CF masih simulasi; skor bukan probabilitas penyakit. Jangan gunakan untuk diagnosis atau terapi. Validasi pakar, audit keamanan, rate limiting, HTTPS dan pengujian integrasi diperlukan sebelum deployment. Backend rute masih dalam app.py. Dependensi Flask tidak tersedia di lingkungan pemeriksaan dan instalasi gagal karena jaringan; pengujian browser dan ekspor belum dilakukan.

## Diagram alur (Mermaid)
```mermaid
flowchart TD
 A[Login] --> B[Pilih gejala dan bobot]
 B --> C[Hitung CF per aturan]
 C --> D[Gabungkan CF per kondisi]
 D --> E[Simpan konsultasi dan aktivitas]
 E --> F[Tampilkan hasil simulasi]
```

## ERD ringkas
users 1:N konsultasi; konsultasi 1:N konsultasi_detail; gejala 1:N konsultasi_detail; penyakit 1:N aturan; gejala 1:N aturan. aktivitas menyimpan user_id tanpa foreign key.

## Versi 3.0 — knowledge base penelitian
25 gejala, 4 kategori, 43 aturan dari Al Morizha dkk. (2026), DOI 10.61132/saturnus.v4i4.1833, Tabel 4 hlm. 91. Nama gejala diparafrasakan, kode dinormalisasi G01–G25. GINA 2025 dan ERS 2022 adalah landasan klinis, bukan sumber angka CF. Kategori penelitian dapat tumpang tindih. Bobot belum divalidasi lokal. Perubahan manual aturan atau master terkait menghapus atribusi jurnal. Migrasi database lama dengan riwayat tidak otomatis dilakukan. Database paket sudah dimigrasikan. Jangan gunakan untuk diagnosis atau terapi. Pemeriksaan darurat sederhana bukan triase tervalidasi. Hasil menyimpan snapshot kontribusi dan skor. Contoh jurnal menghasilkan 0.98279428096, 0.36, 0.32, 0.32; kategori Nokturnal ikut dihitung sesuai Tabel 4. Pengujian Flask/browser belum dilakukan karena Flask tidak tersedia.
