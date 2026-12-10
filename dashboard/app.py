"""Dashboard lokal Studio Video Realistik. Tidak memanggil LLM: hanya baca/tulis database & file."""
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


app = FastAPI(title="Studio Video Realistik", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=DIR / "static"), name="static")
tpl = Jinja2Templates(directory=DIR / "templates")
tpl.env.filters["js"] = db.js
tpl.env.globals.update(NAMA_FASE=db.NAMA_FASE, FASE=db.FASE, GERBANG=db.GERBANG, PLATFORM_ALL=db.PLATFORM)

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
    f = db.setting(c, "folder_video")
    c.close()
    return [config.DATA_DIR.resolve()] + ([Path(f).resolve()] if f else [])


@app.get("/file")
def berkas(p: str):
    """Sajikan file media HANYA dari folder data/video (tidak bisa membaca file lain di PC)."""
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


def perintah(aksi: str, video_id=None, project_id=None, topik: str = "") -> str:
    if aksi == "baru":
        return f"/video-baru {project_id} {topik}".strip()
    if aksi == "lanjut":
        return f"/lanjutkan {video_id}"
    if aksi == "qc":
        return f"/qc {video_id}"
    return "/status"


def gerbang_menunggu(c):
    return c.execute(
        "SELECT g.*, v.judul, p.nama project FROM gates g JOIN videos v ON v.id=g.video_id JOIN projects p ON p.id=v.project_id "
        "WHERE g.status='menunggu' ORDER BY g.created_at"
    ).fetchall()


def ctx(c, **kw):
    kw.setdefault("menunggu_n", len(gerbang_menunggu(c)))
    kw.setdefault("mock", config.env("STUDIO_MOCK", "1") == "1")
    kw.setdefault("projects_nav", c.execute("SELECT id, nama FROM projects WHERE aktif=1 ORDER BY id").fetchall())
    return kw


def _kesiapan(c, p) -> list:
    return alat._siap_produksi(c, p)


# ---------- Halaman ----------
@app.get("/", response_class=HTMLResponse)
def beranda(request: Request):
    c = con()
    vids = c.execute("SELECT v.*, p.nama project FROM videos v JOIN projects p ON p.id=v.project_id ORDER BY v.updated_at DESC LIMIT 30").fetchall()
    bulan = datetime.now(timezone.utc).strftime("%Y-%m")
    projects = c.execute("SELECT * FROM projects WHERE aktif=1 ORDER BY id").fetchall()
    data = ctx(
        c,
        kpi={
            "berjalan": sum(1 for v in vids if v["status"] in ("berjalan", "menunggu")),
            "menunggu": len(gerbang_menunggu(c)),
            "selesai_bulan": c.execute("SELECT COUNT(*) FROM videos WHERE status='selesai' AND substr(selesai_at,1,7)=?", (bulan,)).fetchone()[0],
        },
        biaya=biaya(c), pod=pod(c), videos=vids, projects=projects,
        kesiapan={p["id"]: _kesiapan(c, p) for p in projects},
        gerbang=gerbang_menunggu(c),
        aktivitas=c.execute("SELECT a.*, v.judul FROM activity a LEFT JOIN videos v ON v.id=a.video_id ORDER BY a.created_at DESC LIMIT 10").fetchall(),
        mode=db.setting(c, "mode_jalankan"),
    )
    c.close()
    return tpl.TemplateResponse(request, "beranda.html", data)


@app.post("/video/baru", response_class=HTMLResponse)
def video_baru(request: Request, project_id: int = Form(...), topik: str = Form("")):
    c = con()
    mode = db.setting(c, "mode_jalankan")
    db.aktivitas(c, f"Minta video baru di project {project_id} (topik: {topik or 'bebas'})")
    c.close()
    return _beri_perintah(request, perintah("baru", project_id=project_id, topik=topik), mode)


@app.post("/jalankan", response_class=HTMLResponse)
def jalankan(request: Request, aksi: str = Form(...), video_id: int = Form(None)):
    c = con()
    mode = db.setting(c, "mode_jalankan")
    c.close()
    return _beri_perintah(request, perintah(aksi, video_id), mode)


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


# ---------- Project ----------
def _platform_form(form) -> list:
    return [p for p in db.PLATFORM if form.get(f"pl_{p}")]


@app.get("/project", response_class=HTMLResponse)
def project_daftar(request: Request):
    c = con()
    projects = c.execute(
        "SELECT p.*, t.nama tokoh, s.nama suara, (SELECT COUNT(*) FROM videos v WHERE v.project_id=p.id) n_video "
        "FROM projects p LEFT JOIN tokoh t ON t.id=p.tokoh_id LEFT JOIN suara s ON s.id=p.suara_id ORDER BY p.aktif DESC, p.id").fetchall()
    data = ctx(c, projects=projects, kesiapan={p["id"]: _kesiapan(c, p) for p in projects})
    c.close()
    return tpl.TemplateResponse(request, "projects.html", data)


@app.post("/project")
def project_buat(nama: str = Form(...), niche: str = Form(...)):
    if not nama.strip() or not niche.strip():
        return RedirectResponse("/project", status_code=303)
    c = con()
    pid = c.execute("INSERT INTO projects(nama,niche,pilar,created_at) VALUES (?,?,?,?)",
                    (nama.strip(), niche.strip(), "[]", db.sekarang())).lastrowid
    c.commit()
    db.aktivitas(c, f"Project baru '{nama.strip()}'", "Bi")
    c.close()
    return RedirectResponse(f"/project/{pid}", status_code=303)


@app.get("/project/{pid}", response_class=HTMLResponse)
def project_detail(request: Request, pid: int, tersimpan: int = 0):
    c = con()
    p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p:
        c.close()
        return HTMLResponse("Project tidak ditemukan", status_code=404)
    data = ctx(
        c, p=p, tersimpan=tersimpan, platform_dipilih=db.js(p["platform"], []), pilar=db.js(p["pilar"], []),
        tokoh=c.execute("SELECT * FROM tokoh ORDER BY nama").fetchall(),
        suara=c.execute("SELECT * FROM suara ORDER BY nama").fetchall(),
        videos=c.execute("SELECT * FROM videos WHERE project_id=? ORDER BY updated_at DESC", (pid,)).fetchall(),
        kesiapan=_kesiapan(c, p), target_kata=db.target_kata(p["durasi_detik"]),
        orientasi=alat.orientasi(db.js(p["platform"], [])), mode=db.setting(c, "mode_jalankan"),
    )
    c.close()
    return tpl.TemplateResponse(request, "project.html", data)


@app.post("/project/{pid}")
async def project_simpan(request: Request, pid: int):
    form = await request.form()
    c = con()
    p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p:
        c.close()
        return RedirectResponse("/project", status_code=303)
    try:
        durasi = max(10, min(1800, int(float(form.get("durasi_menit", 1)) * 60 + float(form.get("durasi_detik_sisa", 0)))))
    except ValueError:
        durasi = p["durasi_detik"]
    pilar = [b.strip() for b in str(form.get("pilar", "")).splitlines() if b.strip()]
    platform = _platform_form(form) or db.js(p["platform"], [])
    def _pilih(kunci):  # field tidak dikirim = tidak diubah; dikirim kosong = dilepas
        if kunci not in form:
            return p[kunci]
        return int(form[kunci]) if str(form[kunci]).isdigit() else None
    tokoh_id, suara_id = _pilih("tokoh_id"), _pilih("suara_id")
    c.execute("UPDATE projects SET nama=?, niche=?, pilar=?, gaya=?, bahasa=?, tokoh_id=?, suara_id=?, durasi_detik=?, "
              "platform=?, caption=?, aktif=? WHERE id=?",
              (str(form.get("nama") or p["nama"]).strip(), str(form.get("niche") or p["niche"]).strip(),
               json.dumps(pilar, ensure_ascii=False), str(form.get("gaya", "")).strip() or None,
               str(form.get("bahasa") or "id").strip(), tokoh_id, suara_id, durasi, json.dumps(platform),
               1 if form.get("caption") else 0, 0 if form.get("arsip") else 1, pid))
    c.commit()
    db.aktivitas(c, f"Project '{p['nama']}' diubah (durasi {durasi} dtk, platform {', '.join(platform)})", "Bi")
    c.close()
    return RedirectResponse(f"/project/{pid}?tersimpan=1", status_code=303)


# ---------- Video ----------
@app.get("/video/{vid}", response_class=HTMLResponse)
def video(request: Request, vid: int):
    c = con()
    v = c.execute("SELECT v.*, p.nama project, p.platform FROM videos v JOIN projects p ON p.id=v.project_id WHERE v.id=?", (vid,)).fetchone()
    if not v:
        c.close()
        return HTMLResponse("Video tidak ditemukan", status_code=404)
    seg = c.execute("SELECT * FROM segmen WHERE video_id=? ORDER BY urutan", (vid,)).fetchall()
    data = ctx(
        c, v=v, segmen=seg, kata=sum(len((s["teks"] or "").split()) for s in seg), target_kata=db.target_kata(v["durasi_detik"]),
        ekspor=db.js(v["ekspor"], {}), publikasi=db.js(v["publikasi"], {}), master=db.js(v["master_path"], {}),
        gates=c.execute("SELECT * FROM gates WHERE video_id=? ORDER BY created_at", (vid,)).fetchall(),
        qc=c.execute("SELECT * FROM qc_runs WHERE video_id=? ORDER BY created_at DESC LIMIT 30", (vid,)).fetchall(),
        aktivitas=c.execute("SELECT * FROM activity WHERE video_id=? ORDER BY created_at DESC LIMIT 20", (vid,)).fetchall(),
        PLATFORM=db.PLATFORM,
    )
    c.close()
    return tpl.TemplateResponse(request, "video.html", data)


# ---------- Persetujuan ----------
@app.get("/persetujuan", response_class=HTMLResponse)
def persetujuan(request: Request):
    c = con()
    data = ctx(
        c, gerbang=gerbang_menunggu(c),
        riwayat=c.execute(
            "SELECT g.*, v.judul FROM gates g JOIN videos v ON v.id=g.video_id "
            "WHERE g.status!='menunggu' ORDER BY g.decided_at DESC LIMIT 20"
        ).fetchall(),
    )
    c.close()
    return tpl.TemplateResponse(request, "persetujuan.html", data)


@app.get("/persetujuan/{gid}", response_class=HTMLResponse)
def persetujuan_detail(request: Request, gid: int):
    c = con()
    g = c.execute("SELECT g.*, v.judul, v.hook, v.topik, v.durasi_detik, v.ekspor, v.publikasi FROM gates g "
                  "JOIN videos v ON v.id=g.video_id WHERE g.id=?", (gid,)).fetchone()
    if not g:
        c.close()
        return HTMLResponse("Gerbang tidak ditemukan", status_code=404)
    seg = c.execute("SELECT * FROM segmen WHERE video_id=? ORDER BY urutan", (g["video_id"],)).fetchall()
    data = ctx(c, g=g, segmen=seg, kata=sum(len((s["teks"] or "").split()) for s in seg),
               target_kata=db.target_kata(g["durasi_detik"]), ekspor=db.js(g["ekspor"], {}), PLATFORM=db.PLATFORM)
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
    sisa = c.execute("SELECT COUNT(*) FROM gates WHERE video_id=? AND status='menunggu'", (g["video_id"],)).fetchone()[0]
    c.execute("UPDATE videos SET status=?, updated_at=? WHERE id=?", ("menunggu" if sisa else "berjalan", db.sekarang(), g["video_id"]))
    c.commit()
    db.aktivitas(c, f"{g['gate']} {status}" + (f": {catatan.strip()}" if catatan.strip() else ""), "Bi", g["video_id"])
    c.close()
    kelas = "ok" if status == "disetujui" else "warn"
    lanjut = perintah("lanjut", g["video_id"])
    return HTMLResponse(
        f'<div class="flash {kelas}">{g["gate"]} {status}. Jalankan <code>{lanjut}</code> di Claude Code supaya agen melanjutkan.</div>'
    )


# ---------- Tokoh & suara (orang asli: wajib izin) ----------
GAMBAR = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO = {".mp4", ".mov", ".webm", ".mkv"}
AUDIO = {".wav", ".mp3", ".flac", ".m4a", ".ogg"}


async def _simpan_unggahan(f, folder: Path, nama: str, boleh: set):
    if not hasattr(f, "filename") or not f.filename:
        return None
    ext = Path(f.filename).suffix.lower()
    if ext not in boleh:
        return None
    folder.mkdir(parents=True, exist_ok=True)
    tujuan = folder / f"{nama}{ext}"
    tujuan.write_bytes(await f.read())
    return str(tujuan)


@app.get("/tokoh", response_class=HTMLResponse)
def tokoh(request: Request):
    c = con()
    data = ctx(c, tokoh=c.execute("SELECT * FROM tokoh ORDER BY id").fetchall())
    c.close()
    return tpl.TemplateResponse(request, "tokoh.html", data)


@app.post("/tokoh")
async def tokoh_simpan(request: Request):
    form = await request.form()
    c = con()
    tid = str(form.get("id", ""))
    nama = str(form.get("nama", "")).strip()
    if tid.isdigit():
        t = c.execute("SELECT * FROM tokoh WHERE id=?", (int(tid),)).fetchone()
    else:
        if not nama:
            c.close()
            return RedirectResponse("/tokoh", status_code=303)
        t = c.execute("SELECT * FROM tokoh WHERE id=?", (c.execute("INSERT INTO tokoh(nama,created_at) VALUES (?,?)", (nama, db.sekarang())).lastrowid,)).fetchone()
    folder = config.DATA_DIR / "tokoh" / str(t["id"])
    foto = await _simpan_unggahan(form.get("foto"), folder, "foto", GAMBAR) or t["foto"]
    vref = await _simpan_unggahan(form.get("video_ref"), folder, "video_ref", VIDEO) or t["video_ref"]
    izin = 1 if form.get("izin") else 0
    c.execute("UPDATE tokoh SET nama=?, deskripsi=?, foto=?, video_ref=?, izin=?, catatan_izin=? WHERE id=?",
              (nama or t["nama"], str(form.get("deskripsi", "")).strip() or None, foto, vref, izin,
               str(form.get("catatan_izin", "")).strip() or None, t["id"]))
    c.commit()
    db.aktivitas(c, f"Tokoh '{nama or t['nama']}' disimpan (izin {'ya' if izin else 'belum'})", "Bi")
    c.close()
    return RedirectResponse("/tokoh", status_code=303)


@app.get("/suara", response_class=HTMLResponse)
def suara(request: Request):
    c = con()
    data = ctx(c, suara=c.execute("SELECT * FROM suara ORDER BY id").fetchall())
    c.close()
    return tpl.TemplateResponse(request, "suara.html", data)


@app.post("/suara")
async def suara_simpan(request: Request):
    form = await request.form()
    c = con()
    sid = str(form.get("id", ""))
    nama = str(form.get("nama", "")).strip()
    if sid.isdigit():
        s = c.execute("SELECT * FROM suara WHERE id=?", (int(sid),)).fetchone()
    else:
        if not nama:
            c.close()
            return RedirectResponse("/suara", status_code=303)
        s = c.execute("SELECT * FROM suara WHERE id=?", (c.execute("INSERT INTO suara(nama,created_at) VALUES (?,?)", (nama, db.sekarang())).lastrowid,)).fetchone()
    sampel = await _simpan_unggahan(form.get("sampel"), config.DATA_DIR / "suara" / str(s["id"]), "sampel", AUDIO) or s["sampel"]
    try:
        seed, cfg = int(form.get("seed") or s["seed"] or 42), float(form.get("cfg") or s["cfg"] or 2.0)
    except ValueError:
        seed, cfg = s["seed"], s["cfg"]
    izin = 1 if form.get("izin") else 0
    c.execute("UPDATE suara SET nama=?, sampel=?, transkrip=?, izin=?, seed=?, cfg=? WHERE id=?",
              (nama or s["nama"], sampel, str(form.get("transkrip", "")).strip() or None, izin, seed, max(1.0, min(3.0, cfg)), s["id"]))
    c.commit()
    db.aktivitas(c, f"Suara '{nama or s['nama']}' disimpan (izin {'ya' if izin else 'belum'})", "Bi")
    c.close()
    return RedirectResponse("/suara", status_code=303)


# ---------- Log cacat ----------
@app.get("/cacat", response_class=HTMLResponse)
def cacat(request: Request):
    c = con()
    data = ctx(
        c,
        per_jenis=c.execute("SELECT jenis, COUNT(*) n FROM defects GROUP BY jenis ORDER BY n DESC").fetchall(),
        semua=c.execute("SELECT d.*, v.judul FROM defects d LEFT JOIN videos v ON v.id=d.video_id ORDER BY d.created_at DESC").fetchall(),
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
              "mode_jalankan", "folder_video", "runpod_cloud", "runpod_volume_id", "runpod_data_center", "maks_jam_sesi"):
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
