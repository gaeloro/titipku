<!-- Draf README repo untuk proyek L148 (TitipKu MVP) — PERSIAPAN L151.
     Sumber: exercises/L148 (SPESIFIKASI.md, backend/app.py, tests/). -->

# TitipKu — Penitipan Barang Tanpa Buku Kertas

Satu kalimat: TitipKu adalah aplikasi web penitipan barang untuk
tempat kecil (stasiun, mal, acara) yang mengganti buku kertas dengan
check-in berkode unik, tarif per jam menurut ukuran, dan check-out
dengan biaya otomatis.

## Cara menjalankan

1. Pasang dependensi: `pip install -r requirements.txt`
2. Atur rahasia token: `export JWT_RAHASIA=<bebas-minimal-16-karakter>`
3. Jalankan server: `cd backend && python -m uvicorn app:app --port 8000`
4. Buka `http://127.0.0.1:8000` di browser
5. Daftar akun pertama (otomatis menjadi admin), lalu mulai menitipkan

## Fitur

- Registrasi & login JWT (bcrypt); akun pertama menjadi admin
  (bootstrap aman — admin kedua ditolak 403).
- Check-in titipan: kode unik `TPK-XXXXXX`, tarif Kecil Rp2.000/jam,
  Sedang Rp4.000/jam, Besar Rp7.000/jam.
- Check-out: biaya = tarif × jam terpakai (dibulatkan ke atas,
  minimum 1 jam); titipan yang sudah diambil terkunci (409 bila
  diambil ulang).
- Kepemilikan ditegakkan: titipan orang lain tidak terlihat dan
  tidak bisa diambil (404).
- Ringkasan admin: okupansi per ukuran, jumlah selesai, dan total
  pendapatan.
- Frontend satu halaman HTML + JavaScript vanilla yang dilayani
  backend yang sama — tanpa build step, sesuai target "satu laptop
  kasir".

## Kualitas

- `./gerbang.sh` — gerbang satu perintah (kompilasi + test integrasi).
- `tests/test_titipku.py` — skenario pengguna utama + pagar peran.
- `tests/e2e_titipku.mjs` — E2E Chrome headless melawan server nyata.
- CI GitHub Actions menjalankan gerbang yang sama pada setiap push & PR.

## Demo / kode

- Demo: <tautan deploy — placeholder; saat ini berjalan lokal sebagai
  service di mesin pengembangan>
- Kode: <tautan repo GitHub — placeholder, isi setelah repo dibuat>
