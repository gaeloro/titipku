"""Test integrasi TitipKu — skenario pengguna utama SPESIFIKASI.md:
daftar -> login -> check-in Sedang -> muncul di daftar -> check-out
dengan biaya Rp4.000 (<= 1 jam) dan status diambil; plus pagar peran
admin untuk ringkasan.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("JWT_RAHASIA", "rahasia-uji-titipku-l148")
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

import app as modul_app  # noqa: E402


def buat_klien(tmp_path):
    return TestClient(modul_app.buat_app(f"sqlite:///{tmp_path}/uji.db"))


def daftar_login(klien, email, peran="pelanggan"):
    r = klien.post("/api/auth/daftar", json={
        "email": email, "kata_sandi": "sandi-uji", "peran": peran})
    assert r.status_code == 201, r.text
    r = klien.post("/api/auth/login", json={
        "email": email, "kata_sandi": "sandi-uji"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['akses_token']}"}


def test_skenario_utama(tmp_path):
    klien = buat_klien(tmp_path)
    kepala = daftar_login(klien, "pelanggan@uji.id")

    r = klien.post("/api/titipan", headers=kepala, json={
        "nama_barang": "Koper Kabin", "ukuran": "sedang"})
    assert r.status_code == 201, r.text
    titipan = r.json()
    assert titipan["kode"].startswith("TPK-")
    assert titipan["status"] == "dititipkan"

    r = klien.get("/api/titipan", headers=kepala)
    assert [t["kode"] for t in r.json()["data"]] == [titipan["kode"]]

    r = klien.post(f"/api/titipan/{titipan['id']}/ambil", headers=kepala)
    assert r.status_code == 200, r.text
    selesai = r.json()
    assert selesai["status"] == "diambil"
    assert selesai["biaya"] == 4000  # sedang, <= 1 jam -> 1 x Rp4.000

    r = klien.post(f"/api/titipan/{titipan['id']}/ambil", headers=kepala)
    assert r.status_code == 409  # tidak bisa diambil dua kali


def test_pagar_dan_kepemilikan(tmp_path):
    klien = buat_klien(tmp_path)
    admin = daftar_login(klien, "admin@uji.id", peran="admin")
    pelanggan = daftar_login(klien, "lain@uji.id")

    r = klien.post("/api/titipan", headers=pelanggan, json={
        "nama_barang": "Tas Ransel", "ukuran": "kecil"})
    id_t = r.json()["id"]
    # Orang lain tidak bisa mengambil (404, bukan membocorkan keberadaan)
    r = klien.post(f"/api/titipan/{id_t}/ambil", headers=admin)
    assert r.status_code in (403, 404)
    # Ringkasan hanya untuk admin
    assert klien.get("/api/admin/ringkasan", headers=pelanggan).status_code == 403
    r = klien.get("/api/admin/ringkasan", headers=admin)
    assert r.status_code == 200
    isi = r.json()
    assert isi["aktif_total"] == 1 and isi["aktif_per_ukuran"]["kecil"] == 1
    # Ukuran tidak sah ditolak
    r = klien.post("/api/titipan", headers=pelanggan, json={
        "nama_barang": "Apa Saja", "ukuran": "raksasa"})
    assert r.status_code == 422
    # Tanpa token ditolak
    assert klien.get("/api/titipan").status_code == 401


def test_jalur_galat_dan_hardening(tmp_path):
    klien = buat_klien(tmp_path)
    kepala = daftar_login(klien, "utama@uji.id")

    # Email duplikat -> 409
    r = klien.post("/api/auth/daftar", json={
        "email": "utama@uji.id", "kata_sandi": "sandi-lain"})
    assert r.status_code == 409
    # Sandi salah -> 401; token palsu -> 401; tanpa token -> 401
    r = klien.post("/api/auth/login", json={
        "email": "utama@uji.id", "kata_sandi": "bukan-sandi"})
    assert r.status_code == 401
    assert klien.get("/api/titipan", headers={
        "Authorization": "Bearer token.palsu.rusak"}).status_code == 401
    assert klien.get("/api/titipan").status_code == 401
    # Daftar kosong di awal
    assert klien.get("/api/titipan", headers=kepala).json()["data"] == []
    # Header keamanan terpasang (KO-03)
    r = klien.get("/api/titipan", headers=kepala)
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    # Badan raksasa -> 413 (IN-06)
    r = klien.post("/api/titipan",
                   headers={**kepala, "Content-Type": "application/json"},
                   content=b"x" * 1_000_001)
    assert r.status_code == 413
    # Barang dengan nama terlalu panjang -> 422 (IN-02)
    r = klien.post("/api/titipan", headers=kepala, json={
        "nama_barang": "x" * 201, "ukuran": "kecil"})
    assert r.status_code == 422


def test_rate_limit_login(tmp_path):
    klien = buat_klien(tmp_path)
    daftar_login(klien, "korban@uji.id")
    for _ in range(5):
        r = klien.post("/api/auth/login", json={
            "email": "korban@uji.id", "kata_sandi": "salah-terus"})
        assert r.status_code == 401
    # Percobaan ke-6 — walau sandi benar — ditolak 429 (AU-05)
    r = klien.post("/api/auth/login", json={
        "email": "korban@uji.id", "kata_sandi": "sandi-uji"})
    assert r.status_code == 429


def test_admin_kedua_ditolak_dan_pendapatan(tmp_path):
    klien = buat_klien(tmp_path)
    admin = daftar_login(klien, "admin1@uji.id", peran="admin")
    # Admin kedua tidak bisa dibuat lewat registrasi (AU-03)
    r = klien.post("/api/auth/daftar", json={
        "email": "admin2@uji.id", "kata_sandi": "sandi-uji",
        "peran": "admin"})
    assert r.status_code == 403
    # Pendapatan tercatat setelah check-out besar (1 x Rp7.000)
    r = klien.post("/api/titipan", headers=admin, json={
        "nama_barang": "Piano", "ukuran": "besar"})
    id_t = r.json()["id"]
    klien.post(f"/api/titipan/{id_t}/ambil", headers=admin)
    isi = klien.get("/api/admin/ringkasan", headers=admin).json()
    assert isi["sudah_diambil"] == 1
    assert isi["total_pendapatan"] == 7000
    assert isi["aktif_total"] == 0
