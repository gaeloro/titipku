"""TitipKu — backend API penitipan barang (FastAPI + SQLite).

Pola dipadatkan dari L082: lapisan rute -> layanan -> db, auth JWT,
aturan admin-pertama (L135). Biaya check-out: tarif per ukuran dikali
jam terpakai (dibulatkan ke atas, minimum 1 jam).
"""
import math
import os
import secrets
import time
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import (Column, DateTime, ForeignKey, Integer, String,
                        create_engine)
from sqlalchemy.orm import declarative_base, sessionmaker

TARIF = {"kecil": 2000, "sedang": 4000, "besar": 7000}

Basis = declarative_base()


class Pengguna(Basis):
    __tablename__ = "pengguna"
    id = Column(Integer, primary_key=True)
    email = Column(String(200), unique=True, nullable=False)
    hash_sandi = Column(String(200), nullable=False)
    peran = Column(String(20), default="pelanggan")


class Titipan(Basis):
    __tablename__ = "titipan"
    id = Column(Integer, primary_key=True)
    kode = Column(String(12), unique=True, nullable=False)
    pengguna_id = Column(Integer, ForeignKey("pengguna.id"), nullable=False)
    nama_barang = Column(String(200), nullable=False)
    ukuran = Column(String(10), nullable=False)
    masuk_pada = Column(DateTime, nullable=False)
    keluar_pada = Column(DateTime, nullable=True)
    biaya = Column(Integer, nullable=True)
    status = Column(String(12), default="dititipkan")


def _rahasia() -> str:
    if os.environ.get("JWT_RAHASIA"):
        return os.environ["JWT_RAHASIA"]
    raise RuntimeError("JWT_RAHASIA belum diatur")


def buat_app(db_url: str = "sqlite:///titipku.db") -> FastAPI:
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Basis.metadata.create_all(engine)
    Sesi = sessionmaker(bind=engine, expire_on_commit=False)
    app = FastAPI(title="TitipKu", version="1.1.0")

    # ---- Hardening L149 ----
    # AU-05: rate limit login per email (5 gagal / 60 detik -> 429)
    gagal_login: dict[str, list[float]] = {}
    # KO-04: jejak audit mutasi ke berkas log JSON-lines
    berkas_log = os.environ.get("BERKAS_LOG", "akses.log")

    @app.middleware("http")
    async def pelindung(request: Request, call_next):
        # IN-06: batas ukuran badan 1 MB
        if int(request.headers.get("content-length") or 0) > 1_000_000:
            return JSONResponse({"detail": "badan terlalu besar"},
                                status_code=413)
        respons = await call_next(request)
        # KO-03: header keamanan pada semua respons
        respons.headers["X-Content-Type-Options"] = "nosniff"
        respons.headers["X-Frame-Options"] = "DENY"
        respons.headers["Content-Security-Policy"] = \
            "default-src 'self'; style-src 'self' 'unsafe-inline'"
        if request.method in ("POST", "PUT", "DELETE"):
            import json as _json
            baris = {"waktu": datetime.now(timezone.utc).isoformat(),
                     "metode": request.method,
                     "jalur": request.url.path,
                     "status": respons.status_code}
            try:
                with open(berkas_log, "a", encoding="utf-8") as f:
                    f.write(_json.dumps(baris) + "\n")
            except OSError:
                pass
        return respons

    # ---------------- auth ----------------
    class AkunMasuk(BaseModel):
        email: str = Field(max_length=200)
        kata_sandi: str = Field(min_length=6, max_length=100)
        peran: str = "pelanggan"

    def pengguna_saat_ini(authorization: str = Header(default="")):
        if not authorization.startswith("Bearer "):
            raise HTTPException(401, "token tidak ada")
        try:
            isi = jwt.decode(authorization[7:], _rahasia(),
                             algorithms=["HS256"])
        except jwt.PyJWTError:
            raise HTTPException(401, "token tidak sah")
        return isi

    @app.post("/api/auth/daftar", status_code=201)
    def daftar(data: AkunMasuk):
        with Sesi() as s:
            if s.query(Pengguna).filter_by(email=data.email).first():
                raise HTTPException(409, "email sudah terdaftar")
            peran = data.peran
            if peran == "admin" and s.query(Pengguna).filter_by(
                    peran="admin").first():
                raise HTTPException(403, "admin sudah ada")
            p = Pengguna(
                email=data.email,
                hash_sandi=bcrypt.hashpw(
                    data.kata_sandi.encode(), bcrypt.gensalt()).decode(),
                peran=peran)
            s.add(p)
            s.commit()
            return {"id": p.id, "email": p.email, "peran": p.peran}

    @app.post("/api/auth/login")
    def login(data: AkunMasuk):
        kini = time.time()
        riwayat = [t for t in gagal_login.get(data.email, [])
                   if kini - t < 60]
        if len(riwayat) >= 5:
            raise HTTPException(429, "terlalu banyak percobaan, tunggu sebentar")
        with Sesi() as s:
            p = s.query(Pengguna).filter_by(email=data.email).first()
            if not p or not bcrypt.checkpw(data.kata_sandi.encode(),
                                           p.hash_sandi.encode()):
                gagal_login[data.email] = riwayat + [kini]
                raise HTTPException(401, "email atau kata sandi salah")
            gagal_login.pop(data.email, None)
            # AU-07: token berumur 8 jam
            token = jwt.encode(
                {"sub": p.email, "pengguna_id": p.id, "peran": p.peran,
                 "exp": datetime.now(timezone.utc) + timedelta(hours=8)},
                _rahasia(), algorithm="HS256")
            return {"akses_token": token, "peran": p.peran}

    # ---------------- titipan ----------------
    class TitipanBaru(BaseModel):
        nama_barang: str = Field(min_length=1, max_length=200)
        ukuran: str

    def _seri(t: Titipan) -> dict:
        return {"id": t.id, "kode": t.kode, "nama_barang": t.nama_barang,
                "ukuran": t.ukuran,
                "masuk_pada": t.masuk_pada.isoformat(),
                "keluar_pada": t.keluar_pada.isoformat() if t.keluar_pada else None,
                "biaya": t.biaya, "status": t.status}

    @app.post("/api/titipan", status_code=201)
    def check_in(data: TitipanBaru, isi=Depends(pengguna_saat_ini)):
        if data.ukuran not in TARIF:
            raise HTTPException(422, "ukuran harus kecil/sedang/besar")
        with Sesi() as s:
            t = Titipan(
                kode="TPK-" + secrets.token_hex(3).upper(),
                pengguna_id=isi["pengguna_id"],
                nama_barang=data.nama_barang, ukuran=data.ukuran,
                masuk_pada=datetime.now(timezone.utc).replace(tzinfo=None))
            s.add(t)
            s.commit()
            return _seri(t)

    @app.get("/api/titipan")
    def daftar_titipan(isi=Depends(pengguna_saat_ini)):
        with Sesi() as s:
            rows = s.query(Titipan).filter_by(
                pengguna_id=isi["pengguna_id"]).order_by(Titipan.id).all()
            return {"data": [_seri(t) for t in rows]}

    @app.post("/api/titipan/{id_titipan}/ambil")
    def check_out(id_titipan: int, isi=Depends(pengguna_saat_ini)):
        with Sesi() as s:
            t = s.get(Titipan, id_titipan)
            if not t or t.pengguna_id != isi["pengguna_id"]:
                raise HTTPException(404, "titipan tidak ditemukan")
            if t.status == "diambil":
                raise HTTPException(409, "titipan sudah diambil")
            kini = datetime.now(timezone.utc).replace(tzinfo=None)
            jam = max(1, math.ceil(
                (kini - t.masuk_pada).total_seconds() / 3600))
            t.keluar_pada = kini
            t.biaya = TARIF[t.ukuran] * jam
            t.status = "diambil"
            s.commit()
            return _seri(t)

    @app.get("/api/admin/ringkasan")
    def ringkasan(isi=Depends(pengguna_saat_ini)):
        if isi["peran"] != "admin":
            raise HTTPException(403, "hanya admin")
        with Sesi() as s:
            semua = s.query(Titipan).all()
            aktif = [t for t in semua if t.status == "dititipkan"]
            selesai = [t for t in semua if t.status == "diambil"]
            return {
                "aktif_total": len(aktif),
                "aktif_per_ukuran": {
                    u: sum(1 for t in aktif if t.ukuran == u) for u in TARIF},
                "sudah_diambil": len(selesai),
                "total_pendapatan": sum(t.biaya or 0 for t in selesai),
            }

    # Frontend satu halaman dilayani backend yang sama (keputusan
    # SPESIFIKASI: tanpa build step, satu laptop kasir).
    from pathlib import Path

    from fastapi.staticfiles import StaticFiles
    dir_frontend = Path(__file__).parent.parent / "frontend"
    if dir_frontend.exists():
        app.mount("/", StaticFiles(directory=dir_frontend, html=True),
                  name="frontend")

    return app

app = buat_app()
