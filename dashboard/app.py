"""Dashboard lokal Studio Animasi AI. Tidak memanggil LLM: hanya baca/tulis database & file."""
import asyncio
import hmac
import os
import re
import shutil
import subprocess
from contextlib import asynccontextmanager
import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Form, Request
from urllib.parse import quote

from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from studio import config, db, seed
from studio.perusahaan import AGEN, DEPARTEMEN
from studio_mcp import alat

DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(_app):
    c = db.connect()
    db.init(c)
    seed.isi(c)
    c.close()
    tugas = asyncio.create_task(_penjaga()) if os.environ.get("STUDIO_PENJAGA", "1") == "1" else None
    yield
    if tugas:
        tugas.cancel()


async def _penjaga():
    """Lapis kedua auto-stop: tiap menit cek idle, batas biaya, batas jam sesi."""
    while True:
        await asyncio.sleep(60)
        try:
            await asyncio.to_thread(alat.penjaga_tick)
        except Exception as e:  # jangan sampai dashboard mati karena penjaga
            c = db.connect()
            db.aktivitas(c, f"Penjaga GPU error: {e}", "penjaga")
            c.close()


app = FastAPI(title="Studio Animasi AI", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=DIR / "static"), name="static")
tpl = Jinja2Templates(directory=DIR / "templates")
tpl.env.filters["js"] = db.js
tpl.env.globals.update(NAMA_FASE=db.NAMA_FASE, FASE=db.FASE, GERBANG=db.GERBANG)

LOKAL = {"127.0.0.1", "::1", "localhost", "testclient"}


def waktu(iso):
    if not iso:
        return "-"
    try:
        t = datetime.fromisoformat(iso).astimezone()
    except ValueError:
        return iso
    return t.strftime("%d %b %H:%M")


tpl.env.filters["waktu"] = waktu
tpl.env.filters["berkas"] = lambda p: f"/file?p={quote(str(p))}" if p else ""


def _folder_boleh():
    c = con()
    f = db.setting(c, "folder_episode")
    c.close()
    return [config.DATA_DIR.resolve()] + ([Path(f).resolve()] if f else [])


@app.get("/file")
def berkas(p: str):
    """Sajikan file media HANYA dari folder data/episode (tidak bisa membaca file lain di PC)."""
    path = Path(p).resolve()
    if not any(path.is_relative_to(d) for d in _folder_boleh()) or not path.is_file():
        return HTMLResponse("Tidak boleh", status_code=404)
    return FileResponse(path)


def con():
    c = db.connect()
    db.init(c)
    return c


# ---------- PIN untuk akses dari HP / jaringan lokal ----------
@app.middleware("http")
async def jaga_pin(request: Request, call_next):
    host = request.client.host if request.client else ""
    path = request.url.path
    if host in LOKAL or path.startswith("/static") or path == "/masuk":
        return await call_next(request)
    pin = config.env("DASHBOARD_PIN")
    if not pin:
        return HTMLResponse(
            "<h2>Akses dari perangkat lain ditolak</h2><p>Isi DASHBOARD_PIN di file .env di PC, lalu nyalakan ulang dashboard.</p>",
            status_code=403,
        )
    if hmac.compare_digest(request.cookies.get("studio_pin", ""), pin):
        return await call_next(request)
    return RedirectResponse("/masuk", status_code=303)


@app.get("/masuk", response_class=HTMLResponse)
def masuk_form(request: Request, salah: int = 0):
    return tpl.TemplateResponse(request, "masuk.html", {"salah": salah})


@app.post("/masuk")
def masuk(pin: str = Form(...)):
    benar = config.env("DASHBOARD_PIN")
    if benar and hmac.compare_digest(pin, benar):
        r = RedirectResponse("/", status_code=303)
        r.set_cookie("studio_pin", pin, httponly=True, samesite="strict", max_age=30 * 86400)
        return r
    return RedirectResponse("/masuk?salah=1", status_code=303)


# ---------- Hitungan bersama ----------
def biaya(c):
    bulan = datetime.now(timezone.utc).strftime("%Y-%m")
    hari = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    q = "SELECT COALESCE(SUM(biaya),0) FROM pod_sessions WHERE substr(mulai,1,{n})=?"
    return {
        "hari": c.execute(q.format(n=10), (hari,)).fetchone()[0],
        "bulan": c.execute(q.format(n=7), (bulan,)).fetchone()[0],
        "batas_hari": float(db.setting(c, "batas_harian_usd") or 0),
        "batas_bulan": float(db.setting(c, "batas_bulanan_usd") or 0),
    }


def pod(c):
    return {
        "status": db.setting(c, "pod_status"),
        "idle": db.setting(c, "pod_idle_menit"),
        "gpu": db.setting(c, "gpu_default"),
        "harga": db.setting(c, "harga_per_jam"),
        "auto_stop": db.setting(c, "auto_stop_menit"),
    }


def perintah(aksi: str, episode_id=None, tema: str = "") -> str:
    if aksi == "baru":
        return f'/episode-baru {tema}'.strip()
    if aksi == "lanjut":
        return f"/lanjutkan {episode_id}"
    if aksi == "qc":
        return f"/qc {episode_id}"
    return "/status"


def gerbang_menunggu(c):
    return c.execute(
        "SELECT g.*, e.judul FROM gates g JOIN episodes e ON e.id=g.episode_id "
        "WHERE g.status='menunggu' ORDER BY g.created_at"
    ).fetchall()


def ctx(c, **kw):
    kw.setdefault("menunggu_n", len(gerbang_menunggu(c)))
    kw.setdefault("mock", config.env("STUDIO_MOCK", "1") == "1")
    return kw


# ---------- Halaman ----------
@app.get("/", response_class=HTMLResponse)
def beranda(request: Request):
    c = con()
    eps = c.execute("SELECT * FROM episodes ORDER BY updated_at DESC").fetchall()
    bulan = datetime.now(timezone.utc).strftime("%Y-%m")
    data = ctx(
        c,
        kpi={
            "berjalan": sum(1 for e in eps if e["status"] in ("berjalan", "menunggu")),
            "menunggu": len(gerbang_menunggu(c)),
            "selesai_bulan": sum(1 for e in eps if e["status"] == "selesai" and (e["selesai_at"] or "").startswith(bulan)),
        },
        biaya=biaya(c), pod=pod(c), episodes=eps,
        gerbang=gerbang_menunggu(c),
        aktivitas=c.execute("SELECT a.*, e.judul FROM activity a LEFT JOIN episodes e ON e.id=a.episode_id ORDER BY a.created_at DESC LIMIT 10").fetchall(),
        cacat=c.execute("SELECT d.*, e.judul FROM defects d LEFT JOIN episodes e ON e.id=d.episode_id ORDER BY d.created_at DESC LIMIT 5").fetchall(),
        mode=db.setting(c, "mode_jalankan"),
    )
    c.close()
    return tpl.TemplateResponse(request, "beranda.html", data)


@app.post("/episode/baru", response_class=HTMLResponse)
def episode_baru(request: Request, tema: str = Form("")):
    c = con()
    mode = db.setting(c, "mode_jalankan")
    db.aktivitas(c, f"Minta episode baru (tema: {tema or 'bebas'})")
    c.close()
    return _beri_perintah(request, perintah("baru", tema=tema), mode)


@app.post("/jalankan", response_class=HTMLResponse)
def jalankan(request: Request, aksi: str = Form(...), episode_id: int = Form(None)):
    c = con()
    mode = db.setting(c, "mode_jalankan")
    c.close()
    return _beri_perintah(request, perintah(aksi, episode_id), mode)


# ---------- Mode B: claude -p di latar (memakai kuota langganan) ----------
LOG_DIR = config.DATA_DIR / "claude_log"
_proses: dict = {}


def _beri_perintah(request, cmd: str, mode: str):
    if mode != "claude-p":
        return tpl.TemplateResponse(request, "_perintah.html", {"cmd": cmd, "mode": mode})
    exe = shutil.which("claude")
    if not exe:
        return HTMLResponse('<div class="flash bad">Perintah <code>claude</code> tidak ditemukan. Pasang Claude Code atau pakai mode salin.</div>')
    if any(p.poll() is None for p in _proses.values()):
        return HTMLResponse('<div class="flash warn">Masih ada perintah yang berjalan. Tunggu selesai dulu.</div>')
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    nama = datetime.now().strftime("%Y%m%d-%H%M%S")
    log = (LOG_DIR / f"{nama}.log").open("w", encoding="utf-8")
    log.write(f"$ claude -p \"{cmd}\"\n\n")
    log.flush()
    _proses[nama] = subprocess.Popen([exe, "-p", cmd], cwd=config.ROOT, stdout=log, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL, text=True)
    c = con()
    db.aktivitas(c, f"claude -p dijalankan: {cmd}", "Bi")
    c.close()
    return HTMLResponse(f'''<div class="flash ok">Berjalan di latar (memakai kuota langganan Claude).
      <pre class="log-claude" hx-get="/claude-log/{nama}" hx-trigger="every 3s" hx-swap="innerHTML">mulai...</pre></div>''')


@app.get("/claude-log/{nama}", response_class=HTMLResponse)
def claude_log(nama: str):
    if not re.fullmatch(r"\d{8}-\d{6}", nama):
        return HTMLResponse("", status_code=404)
    f = LOG_DIR / f"{nama}.log"
    teks = f.read_text(encoding="utf-8", errors="replace")[-6000:] if f.exists() else ""
    p = _proses.get(nama)
    selesai = p is not None and p.poll() is not None
    from html import escape
    isi = escape(teks) + (f"\n\n[selesai, kode {p.returncode}]" if selesai else "")
    r = HTMLResponse(isi)
    if selesai:
        r.status_code = 286  # htmx: hentikan polling
    return r


@app.get("/episode/{eid}", response_class=HTMLResponse)
def episode(request: Request, eid: int):
    c = con()
    e = c.execute("SELECT * FROM episodes WHERE id=?", (eid,)).fetchone()
    if not e:
        c.close()
        return HTMLResponse("Episode tidak ditemukan", status_code=404)
    data = ctx(
        c, e=e,
        shots=c.execute("SELECT * FROM shots WHERE episode_id=? ORDER BY urutan", (eid,)).fetchall(),
        gates=c.execute("SELECT * FROM gates WHERE episode_id=? ORDER BY created_at", (eid,)).fetchall(),
        qc=c.execute("SELECT * FROM qc_runs WHERE episode_id=? ORDER BY created_at DESC", (eid,)).fetchall(),
        musik=c.execute("SELECT * FROM library WHERE id=?", (e["musik_id"],)).fetchone() if e["musik_id"] else None,
        aktivitas=c.execute("SELECT * FROM activity WHERE episode_id=? ORDER BY created_at DESC LIMIT 20", (eid,)).fetchall(),
    )
    c.close()
    return tpl.TemplateResponse(request, "episode.html", data)


@app.get("/persetujuan", response_class=HTMLResponse)
def persetujuan(request: Request):
    c = con()
    data = ctx(
        c, gerbang=gerbang_menunggu(c),
        riwayat=c.execute(
            "SELECT g.*, e.judul FROM gates g JOIN episodes e ON e.id=g.episode_id "
            "WHERE g.status!='menunggu' ORDER BY g.decided_at DESC LIMIT 20"
        ).fetchall(),
    )
    c.close()
    return tpl.TemplateResponse(request, "persetujuan.html", data)


@app.get("/persetujuan/{gid}", response_class=HTMLResponse)
def persetujuan_detail(request: Request, gid: int):
    c = con()
    g = c.execute("SELECT g.*, e.judul, e.logline, e.beat_sheet, e.skor_rubrik, e.animatic_path, e.final_path FROM gates g JOIN episodes e ON e.id=g.episode_id WHERE g.id=?", (gid,)).fetchone()
    if not g:
        c.close()
        return HTMLResponse("Gerbang tidak ditemukan", status_code=404)
    data = ctx(c, g=g)
    c.close()
    return tpl.TemplateResponse(request, "gerbang.html", data)


@app.post("/persetujuan/{gid}/{aksi}", response_class=HTMLResponse)
def putuskan(request: Request, gid: int, aksi: str, catatan: str = Form("")):
    if aksi not in ("setujui", "tolak"):
        return HTMLResponse("Aksi tidak dikenal", status_code=400)
    if aksi == "tolak" and not catatan.strip():
        return HTMLResponse('<div class="flash bad">Tulis catatan dulu supaya agen tahu apa yang harus diperbaiki.</div>')
    c = con()
    g = c.execute("SELECT * FROM gates WHERE id=?", (gid,)).fetchone()
    if not g or g["status"] != "menunggu":
        c.close()
        return HTMLResponse('<div class="flash bad">Gerbang ini sudah diputuskan.</div>')
    status = "disetujui" if aksi == "setujui" else "ditolak"
    c.execute("UPDATE gates SET status=?, catatan=?, decided_at=? WHERE id=?", (status, catatan.strip() or None, db.sekarang(), gid))
    sisa = c.execute("SELECT COUNT(*) FROM gates WHERE episode_id=? AND status='menunggu'", (g["episode_id"],)).fetchone()[0]
    c.execute("UPDATE episodes SET status=?, updated_at=? WHERE id=?", ("menunggu" if sisa else "berjalan", db.sekarang(), g["episode_id"]))
    c.commit()
    db.aktivitas(c, f"{g['gate']} {status}" + (f": {catatan.strip()}" if catatan.strip() else ""), "Bi", g["episode_id"])
    c.close()
    kelas = "ok" if status == "disetujui" else "warn"
    lanjut = perintah("lanjut", g["episode_id"])
    return HTMLResponse(
        f'<div class="flash {kelas}">{g["gate"]} {status}. Jalankan <code>{lanjut}</code> di Claude Code supaya agen melanjutkan.</div>'
    )


@app.get("/pustaka", response_class=HTMLResponse)
def pustaka(request: Request, kategori: str = "karakter"):
    if kategori not in db.KATEGORI_PUSTAKA:
        kategori = "karakter"
    c = con()
    data = ctx(
        c, kategori=kategori, kategori_list=db.KATEGORI_PUSTAKA,
        items=c.execute("SELECT * FROM library WHERE kategori=? ORDER BY nama", (kategori,)).fetchall(),
    )
    c.close()
    return tpl.TemplateResponse(request, "pustaka.html", data)


@app.post("/pustaka")
def pustaka_tambah(kategori: str = Form(...), nama: str = Form(...), lisensi: str = Form(""), catatan: str = Form("")):
    if kategori not in db.KATEGORI_PUSTAKA or not nama.strip():
        return RedirectResponse("/pustaka", status_code=303)
    c = con()
    c.execute(
        "INSERT INTO library(kategori,nama,data,lisensi,created_at) VALUES (?,?,?,?,?)",
        (kategori, nama.strip(), json.dumps({"deskripsi": catatan.strip()}), lisensi.strip(), db.sekarang()),
    )
    c.commit()
    db.aktivitas(c, f"Pustaka {kategori}: tambah '{nama.strip()}'", "Bi")
    c.close()
    return RedirectResponse(f"/pustaka?kategori={kategori}", status_code=303)


@app.get("/cacat", response_class=HTMLResponse)
def cacat(request: Request):
    c = con()
    data = ctx(
        c,
        per_jenis=c.execute("SELECT jenis, COUNT(*) n FROM defects GROUP BY jenis ORDER BY n DESC").fetchall(),
        semua=c.execute("SELECT d.*, e.judul FROM defects d LEFT JOIN episodes e ON e.id=d.episode_id ORDER BY d.created_at DESC").fetchall(),
        tren=c.execute("SELECT substr(created_at,1,10) hari, COUNT(*) n FROM defects GROUP BY hari ORDER BY hari DESC LIMIT 14").fetchall(),
        jenis_cacat=db.JENIS_CACAT,
    )
    c.close()
    return tpl.TemplateResponse(request, "cacat.html", data)


@app.get("/gpu", response_class=HTMLResponse)
def gpu(request: Request):
    c = con()
    data = ctx(c, pod=pod(c), biaya=biaya(c), status=alat.pod_status(), sesi=c.execute("SELECT * FROM pod_sessions ORDER BY mulai DESC LIMIT 30").fetchall())
    c.close()
    return tpl.TemplateResponse(request, "gpu.html", data)


@app.post("/gpu/{aksi}", response_class=HTMLResponse)
def gpu_aksi(request: Request, aksi: str, konfirmasi: str = Form("")):
    """Menyalakan butuh centang konfirmasi Bi; batas biaya dicek di studio_mcp.alat."""
    try:
        if aksi == "nyalakan":
            if konfirmasi != "ya":
                return HTMLResponse('<div class="flash bad">Centang konfirmasi biaya dulu.</div>')
            alat.izinkan_pod()
            alat.pod_start()
            pesan = "Pod menyala" + (" (mock, tanpa biaya)." if alat.mock() else ".")
        elif aksi == "izinkan":
            if konfirmasi != "ya":
                return HTMLResponse('<div class="flash bad">Centang konfirmasi biaya dulu.</div>')
            alat.izinkan_pod(30)
            pesan = "Agen boleh menyalakan pod dalam 30 menit ke depan (sekali pakai)."
        elif aksi == "matikan":
            alat.pod_stop("dimatikan Bi")
            pesan = "Pod dimatikan."
        else:
            return HTMLResponse("Aksi tidak dikenal", status_code=400)
    except alat.Tolak as e:
        c = con()
        db.set_setting(c, "izin_pod_sampai", "")
        c.close()
        return HTMLResponse(f'<div class="flash bad">Ditolak: {e}</div>')
    return HTMLResponse(f'<div class="flash ok">{pesan} Muat ulang halaman untuk melihat status.</div>')


LORA_DIR = config.DATA_DIR / "lora_dataset"


@app.get("/lora", response_class=HTMLResponse)
def lora(request: Request):
    c = con()
    LORA_DIR.mkdir(parents=True, exist_ok=True)
    data_set = [{"nama": d.name, "n": len([f for f in d.iterdir() if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")])}
                for d in sorted(LORA_DIR.iterdir()) if d.is_dir()]
    data = ctx(c, data_set=data_set, karakter=c.execute("SELECT * FROM library WHERE kategori='karakter' ORDER BY nama").fetchall(),
               folder=str(LORA_DIR))
    c.close()
    return tpl.TemplateResponse(request, "lora.html", data)


@app.post("/lora")
async def lora_unggah(request: Request):
    form = await request.form()
    nama = re.sub(r"[^a-z0-9_]", "", str(form.get("nama", "")).lower())
    if not nama:
        return RedirectResponse("/lora", status_code=303)
    folder = LORA_DIR / nama
    folder.mkdir(parents=True, exist_ok=True)
    n = 0
    for f in form.getlist("gambar"):
        if hasattr(f, "filename") and Path(f.filename).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            (folder / Path(f.filename).name).write_bytes(await f.read())
            n += 1
    c = con()
    db.aktivitas(c, f"Dataset LoRA '{nama}': +{n} gambar", "Bi")
    c.close()
    return RedirectResponse("/lora", status_code=303)


@app.get("/agen", response_class=HTMLResponse)
def agen(request: Request):
    c = con()
    stat = {r["agen"]: r["n"] for r in c.execute("SELECT agen, COUNT(*) n FROM activity GROUP BY agen")}
    data = ctx(c, agen=AGEN, departemen=DEPARTEMEN, stat=stat)
    c.close()
    return tpl.TemplateResponse(request, "agen.html", data)


@app.get("/pengaturan", response_class=HTMLResponse)
def pengaturan(request: Request, tersimpan: int = 0):
    c = con()
    s = {k: db.setting(c, k) for k in db.PENGATURAN_BAWAAN}
    data = ctx(
        c, s=s, tersimpan=tersimpan,
        api_key=config.samarkan(config.env("RUNPOD_API_KEY")),
        pin_ada=bool(config.env("DASHBOARD_PIN")),
        data_dir=str(config.DATA_DIR),
    )
    c.close()
    return tpl.TemplateResponse(request, "pengaturan.html", data)


@app.post("/pengaturan")
async def pengaturan_simpan(request: Request):
    form = await request.form()
    c = con()
    angka = {"harga_per_jam", "kurs_usd", "batas_harian_usd", "batas_bulanan_usd", "auto_stop_menit"}
    angka |= {"maks_jam_sesi"}
    for k in ("gpu_default", "harga_per_jam", "kurs_usd", "batas_harian_usd", "batas_bulanan_usd", "auto_stop_menit",
              "mode_jalankan", "folder_episode", "runpod_cloud", "runpod_volume_id", "runpod_data_center", "maks_jam_sesi"):
        if k in form:
            v = str(form[k]).strip()
            if k in angka:
                try:
                    float(v)
                except ValueError:
                    continue
            if k == "mode_jalankan" and v not in ("salin", "claude-p"):
                continue
            if k == "runpod_cloud" and v not in ("SECURE", "COMMUNITY"):
                continue
            db.set_setting(c, k, v)
    kunci = str(form.get("runpod_api_key", "")).strip()
    if kunci:
        config.tulis_env("RUNPOD_API_KEY", kunci)
    mock = "1" if form.get("mock") else "0"
    config.tulis_env("STUDIO_MOCK", mock)
    db.aktivitas(c, "Pengaturan diubah", "Bi")
    c.close()
    return RedirectResponse("/pengaturan?tersimpan=1", status_code=303)


@app.get("/panduan", response_class=HTMLResponse)
def panduan(request: Request):
    c = con()
    data = ctx(c)
    c.close()
    return tpl.TemplateResponse(request, "panduan.html", data)
