# SPESIFIKASI — TitipKu

## Masalah nyata
Tempat penitipan barang kecil (stasiun, mal, ruang tunggu, penitipan di
acara) masih mencatat titipan di buku kertas: nomor antrean hilang,
biaya dihitung manual dan sering salah, dan pemilik tempat tidak tahu
berapa loker yang terisi saat ini. TitipKu mengganti buku itu dengan
satu aplikasi web ringan yang bisa dijalankan di satu laptop kasir.

## Pengguna
- **Pelanggan**: menitipkan barang, melihat titipannya, mengambil
  kembali dan melihat biaya final sebelum membayar.
- **Petugas/Admin** (akun pertama yang terdaftar): melihat ringkasan
  okupansi & pendapatan, dan daftar semua titipan aktif.

## Fitur inti (MVP)
1. Registrasi & login (JWT); akun pertama otomatis menjadi admin
   (aturan bootstrap yang sama dengan L135).
2. **Check-in titipan**: nama barang + ukuran (Kecil/Sedang/Besar) →
   sistem mengeluarkan kode titipan unik dan mencatat waktu masuk.
   Tarif per jam: Kecil Rp2.000, Sedang Rp4.000, Besar Rp7.000.
3. **Daftar titipan saya**: titipan aktif milik pengguna yang login.
4. **Check-out**: biaya = tarif × jam terpakai (dibulatkan ke atas,
   minimum 1 jam); status berubah menjadi `diambil` dan tidak bisa
   diubah lagi.
5. **Ringkasan admin**: jumlah titipan aktif per ukuran, total yang
   sudah diambil, dan total pendapatan dari check-out.

## Di luar cakupan (sengaja, untuk versi berikutnya)
Pembayaran daring, notifikasi SMS/email, banyak cabang, loker fisik
bernavigasi peta, aplikasi mobile, cetak struk termal.

## Tumpukan (dipilih dari seluruh kurikulum)
- Backend: FastAPI + SQLite (SQLAlchemy) — pola L082 yang sudah
  terbukti, diperkecil; auth JWT + bcrypt (L075/L130).
- Frontend: satu halaman HTML + JavaScript vanilla yang dilayani
  backend yang sama (tanpa build step — keputusan sadar untuk target
  "satu laptop kasir"; pola fetch & DOM dari Jalur 8).
- Kualitas: gerbang satu perintah (L115) + CI GitHub Actions (L116)
  sejak commit pertama.
- Test: skenario pengguna utama sebagai test integrasi (pytest) dan
  E2E browser sungguhan (Chrome headless).

## Skenario pengguna utama (yang diverifikasi otomatis)
Daftar → login → check-in 1 barang Sedang → barang muncul di daftar →
check-out → biaya yang tampil = Rp4.000 (≤1 jam) dan status `diambil`.
