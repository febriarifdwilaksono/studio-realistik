"""Logika semua tool studio-mcp. Fungsi biasa (mudah dites); server.py mendaftarkannya ke MCP.

Mode mock (STUDIO_MOCK=1, bawaan): GPU dan ComfyUI palsu, mengembalikan file contoh tanpa biaya.
Alat media lokal (FFmpeg, librosa, OpenCV, DINOv2) dipakai sungguhan kalau terpasang (M4),
kalau tidak, ikut mode mock.
"""
import json
import shutil
import struct
import uuid
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from studio import config, db

KOLOM_EPISODE = {"judul", "tema", "logline", "skor_rubrik", "beat_sheet", "kurva_emosi", "beat_map",
                 "musik_id", "fase", "status", "animatic_path", "final_path"}
KOLOM_SHOT = {"durasi_ketukan", "durasi_detik", "jenis", "blocking", "pose_awal", "pose_akhir",
              "gerak_kamera", "prompt", "keyframe_awal", "keyframe_akhir", "klip", "seed", "status"}
GERBANG_MANUSIA = {"G1", "G2", "G5"}
GERBANG_OTOMATIS = {"G3", "G4"}
MAKS_PERCOBAAN = 3
TEMPLATE_COMFY = {"keyframe_qwen_edit_lora", "wan22_flf2v_draft", "wan22_flf2v_full", "rife_interp", "upscale_esrgan"}


class Tolak(ToolError):
    """Aksi ditolak dengan alasan yang jelas untuk agen."""


def mock() -> bool:
    return config.env("STUDIO_MOCK", "1") == "1"


def _con():
    c = db.connect()
    db.init(c)
    return c


def _row(r):
    return dict(r) if r else None


def _json_in(v):
    return json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v


def folder_episode(eid: int) -> Path:
    c = _con()
    dasar = db.setting(c, "folder_episode") or str(config.DATA_DIR / "episode")
    c.close()
    p = Path(dasar) / f"ep{eid:04d}"
    p.mkdir(parents=True, exist_ok=True)
    return p


# ---------------- file contoh untuk mode mock ----------------
def _png(path: Path, w=54, h=96, warna=(124, 156, 255)) -> Path:
    raw = b"".join(b"\x00" + bytes(warna) * w for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def _file_mock(path: Path, isi: str = "MOCK") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".png":
        return _png(path)
    path.write_text(isi, encoding="utf-8")
    return path


# ---------------- Log ----------------
def activity_add(pesan: str, agen: str = "produser", episode_id: int | None = None) -> dict:
    c = _con()
    db.aktivitas(c, pesan, agen, episode_id)
    c.close()
    return {"ok": True}


def defect_add(jenis: str, deskripsi: str, episode_id: int | None = None, shot_id: int | None = None,
               perbaikan: str = "", usulan_sop: str = "") -> dict:
    if jenis not in db.JENIS_CACAT:
        raise Tolak(f"Jenis cacat tidak dikenal. Pilih: {', '.join(db.JENIS_CACAT)}")
    c = _con()
    cur = c.execute(
        "INSERT INTO defects(episode_id,shot_id,jenis,deskripsi,perbaikan,usulan_sop,created_at) VALUES (?,?,?,?,?,?,?)",
        (episode_id, shot_id, jenis, deskripsi, perbaikan or None, usulan_sop or None, db.sekarang()),
    )
    c.commit()
    c.close()
    return {"id": cur.lastrowid}


# ---------------- Episode ----------------
def episode_create(judul: str, tema: str = "") -> dict:
    if not judul.strip():
        raise Tolak("Judul wajib diisi.")
    c = _con()
    t = db.sekarang()
    cur = c.execute("INSERT INTO episodes(judul,tema,fase,status,created_at,updated_at) VALUES (?,?,0,'berjalan',?,?)",
                    (judul.strip(), tema.strip() or None, t, t))
    c.commit()
    eid = cur.lastrowid
    db.aktivitas(c, f"Episode baru '{judul.strip()}'", "produser", eid)
    c.close()
    folder_episode(eid)
    return {"id": eid, "folder": str(folder_episode(eid))}


def episode_list(status: str = "") -> list:
    """Daftar episode (terbaru dulu). status kosong = semua; contoh: berjalan, menunggu, selesai, ditandai."""
    c = _con()
    q = "SELECT id, judul, fase, status, updated_at FROM episodes" + (" WHERE status=?" if status else "") + " ORDER BY updated_at DESC LIMIT 50"
    r = [dict(x, nama_fase=db.NAMA_FASE.get(x["fase"])) for x in c.execute(q, (status,) if status else ())]
    c.close()
    return r


def episode_get(episode_id: int) -> dict:
    c = _con()
    e = c.execute("SELECT * FROM episodes WHERE id=?", (episode_id,)).fetchone()
    if not e:
        c.close()
        raise Tolak(f"Episode {episode_id} tidak ada.")
    hasil = dict(e)
    for k in ("skor_rubrik", "beat_sheet", "kurva_emosi", "beat_map"):
        hasil[k] = db.js(hasil[k], hasil[k])
    hasil["nama_fase"] = db.NAMA_FASE.get(e["fase"])
    hasil["shots"] = [dict(r) for r in c.execute("SELECT * FROM shots WHERE episode_id=? ORDER BY urutan", (episode_id,))]
    hasil["gates"] = [dict(r) for r in c.execute("SELECT * FROM gates WHERE episode_id=? ORDER BY id", (episode_id,))]
    hasil["assets"] = [dict(r) for r in c.execute("SELECT * FROM assets WHERE episode_id=? ORDER BY id", (episode_id,))]
    hasil["folder"] = str(folder_episode(episode_id))
    c.close()
    return hasil


def episode_update(episode_id: int, perubahan: dict) -> dict:
    salah = set(perubahan) - KOLOM_EPISODE
    if salah:
        raise Tolak(f"Kolom tidak dikenal: {', '.join(sorted(salah))}")
    if not perubahan:
        raise Tolak("Tidak ada perubahan.")
    if "fase" in perubahan and perubahan["fase"] not in db.NAMA_FASE:
        raise Tolak("Fase harus 0-7.")
    c = _con()
    if not c.execute("SELECT 1 FROM episodes WHERE id=?", (episode_id,)).fetchone():
        c.close()
        raise Tolak(f"Episode {episode_id} tidak ada.")
    kolom = dict(perubahan)
    kolom["updated_at"] = db.sekarang()
    if perubahan.get("status") == "selesai":
        kolom["selesai_at"] = db.sekarang()
    c.execute(f"UPDATE episodes SET {', '.join(f'{k}=?' for k in kolom)} WHERE id=?",
              [*(_json_in(v) for v in kolom.values()), episode_id])
    c.commit()
    c.close()
    return {"ok": True}


def shot_upsert(episode_id: int, urutan: int, data: dict) -> dict:
    salah = set(data) - KOLOM_SHOT
    if salah:
        raise Tolak(f"Kolom tidak dikenal: {', '.join(sorted(salah))}")
    c = _con()
    ada = c.execute("SELECT id FROM shots WHERE episode_id=? AND urutan=?", (episode_id, urutan)).fetchone()
    if ada:
        if data:
            c.execute(f"UPDATE shots SET {', '.join(f'{k}=?' for k in data)} WHERE id=?", [*data.values(), ada["id"]])
        sid = ada["id"]
    else:
        kol = ["episode_id", "urutan", *data]
        cur = c.execute(f"INSERT INTO shots({','.join(kol)}) VALUES ({','.join('?' * len(kol))})", [episode_id, urutan, *data.values()])
        sid = cur.lastrowid
    c.execute("UPDATE episodes SET updated_at=? WHERE id=?", (db.sekarang(), episode_id))
    c.commit()
    c.close()
    return {"id": sid}


def shot_list(episode_id: int) -> list:
    c = _con()
    r = [dict(x) for x in c.execute("SELECT * FROM shots WHERE episode_id=? ORDER BY urutan", (episode_id,))]
    c.close()
    return r


def asset_register(jenis: str, path: str, episode_id: int | None = None, shot_id: int | None = None, meta: dict | None = None) -> dict:
    c = _con()
    cur = c.execute("INSERT INTO assets(episode_id,shot_id,jenis,path,meta,created_at) VALUES (?,?,?,?,?,?)",
                    (episode_id, shot_id, jenis, path, _json_in(meta or {}), db.sekarang()))
    c.commit()
    c.close()
    return {"id": cur.lastrowid}


# ---------------- Gerbang ----------------
def gate_request(episode_id: int, gate: str, ringkasan: str, file_preview: str = "") -> dict:
    """Gerbang manusia (G1, G2, G5): agen BERHENTI sampai Bi memutuskan di dashboard."""
    if gate not in GERBANG_MANUSIA:
        raise Tolak("gate_request hanya untuk G1, G2, G5. Untuk G3/G4 pakai gate_auto.")
    c = _con()
    ada = c.execute("SELECT id FROM gates WHERE episode_id=? AND gate=? AND status='menunggu'", (episode_id, gate)).fetchone()
    if ada:
        c.close()
        return {"id": ada["id"], "status": "menunggu", "pesan": "Sudah menunggu keputusan Bi. Berhenti."}
    n = c.execute("SELECT COUNT(*) FROM gates WHERE episode_id=? AND gate=?", (episode_id, gate)).fetchone()[0]
    cur = c.execute("INSERT INTO gates(episode_id,gate,status,ringkasan,file_preview,percobaan,created_at) VALUES (?,?,'menunggu',?,?,?,?)",
                    (episode_id, gate, ringkasan, file_preview or None, n + 1, db.sekarang()))
    c.execute("UPDATE episodes SET status='menunggu', updated_at=? WHERE id=?", (db.sekarang(), episode_id))
    c.commit()
    db.aktivitas(c, f"Minta persetujuan {gate} ({db.GERBANG[gate][0]})", "produser", episode_id)
    c.close()
    return {"id": cur.lastrowid, "status": "menunggu", "pesan": "Berhenti. Lanjut setelah Bi approve di dashboard."}


def gate_status(episode_id: int, gate: str) -> dict:
    c = _con()
    g = c.execute("SELECT * FROM gates WHERE episode_id=? AND gate=? ORDER BY id DESC LIMIT 1", (episode_id, gate)).fetchone()
    c.close()
    if not g:
        return {"status": "belum", "boleh_lanjut": False}
    return {"status": g["status"], "catatan": g["catatan"], "percobaan": g["percobaan"],
            "boleh_lanjut": g["status"] in ("disetujui", "lulus")}


def gate_auto(episode_id: int, gate: str, lulus: bool, ringkasan: str) -> dict:
    """Gerbang otomatis (G3, G4). Gagal 3 kali = episode ditandai untuk dicek Bi."""
    if gate not in GERBANG_OTOMATIS:
        raise Tolak("gate_auto hanya untuk G3 dan G4.")
    c = _con()
    gagal = c.execute("SELECT COUNT(*) FROM gates WHERE episode_id=? AND gate=? AND status='gagal'", (episode_id, gate)).fetchone()[0]
    status = "lulus" if lulus else "gagal"
    t = db.sekarang()
    c.execute("INSERT INTO gates(episode_id,gate,status,ringkasan,percobaan,created_at,decided_at) VALUES (?,?,?,?,?,?,?)",
              (episode_id, gate, status, ringkasan, gagal + 1, t, t))
    ditandai = (not lulus) and gagal + 1 >= MAKS_PERCOBAAN
    if ditandai:
        c.execute("UPDATE episodes SET status='ditandai', updated_at=? WHERE id=?", (t, episode_id))
    c.commit()
    db.aktivitas(c, f"{gate} {status}" + (" - 3x gagal, ditandai untuk Bi" if ditandai else ""), "qc", episode_id)
    c.close()
    return {"status": status, "percobaan": gagal + 1, "ditandai": ditandai,
            "pesan": "Berhenti, tunggu Bi." if ditandai else ("Lanjut." if lulus else "Ulangi tahap sebelumnya.")}


# ---------------- Pustaka ----------------
def library_list(kategori: str) -> list:
    if kategori not in db.KATEGORI_PUSTAKA:
        raise Tolak(f"Kategori: {', '.join(db.KATEGORI_PUSTAKA)}")
    c = _con()
    r = [dict(x, data=db.js(x["data"], {})) for x in c.execute("SELECT * FROM library WHERE kategori=? ORDER BY nama", (kategori,))]
    c.close()
    return r


def library_get(item_id: int) -> dict:
    c = _con()
    r = c.execute("SELECT * FROM library WHERE id=?", (item_id,)).fetchone()
    c.close()
    if not r:
        raise Tolak(f"Item pustaka {item_id} tidak ada.")
    return dict(r, data=db.js(r["data"], {}))


def library_add(kategori: str, nama: str, data: dict | None = None, file: str = "", lisensi: str = "") -> dict:
    if kategori not in db.KATEGORI_PUSTAKA:
        raise Tolak(f"Kategori: {', '.join(db.KATEGORI_PUSTAKA)}")
    if kategori == "musik" and not lisensi.strip():
        raise Tolak("Musik wajib dicatat lisensinya (channel dimonetisasi).")
    c = _con()
    cur = c.execute("INSERT INTO library(kategori,nama,data,file,lisensi,created_at) VALUES (?,?,?,?,?,?)",
                    (kategori, nama, _json_in(data or {}), file or None, lisensi or None, db.sekarang()))
    c.commit()
    c.close()
    return {"id": cur.lastrowid}


# ---------------- Musik ----------------
def music_analyze(path: str, bpm_perkiraan: float = 0) -> dict:
    from . import media
    return media.analisis_musik(path, bpm_perkiraan)


def music_trim(path: str, mulai: float, durasi: float, tujuan: str, fade: float = 0.5) -> dict:
    from . import media
    return media.potong_musik(path, mulai, durasi, tujuan, fade)


# ---------------- QC lokal ----------------
def frames_extract(video: str, jumlah: int = 6, tujuan: str = "") -> dict:
    from . import media
    return media.ambil_frame(video, jumlah, tujuan)


def qc_metrics(video: str) -> dict:
    from . import media
    return media.metrik_qc(video)


def identity_score(gambar: str, sheet: str) -> dict:
    from . import media
    return media.skor_identitas(gambar, sheet)


def qc_record(episode_id: int, jenis: str, skor: float, lulus: bool, shot_id: int | None = None, seed: int | None = None, catatan: str = "") -> dict:
    c = _con()
    cur = c.execute("INSERT INTO qc_runs(episode_id,shot_id,jenis,skor,lulus,seed,catatan,created_at) VALUES (?,?,?,?,?,?,?,?)",
                    (episode_id, shot_id, jenis, skor, int(bool(lulus)), seed, catatan or None, db.sekarang()))
    c.commit()
    c.close()
    return {"id": cur.lastrowid}


# ---------------- Edit ----------------
def animatic_build(episode_id: int, musik: str = "") -> dict:
    from . import media
    return media.bangun_animatic(episode_id, musik)


def ffmpeg_cut(video: str, mulai: float, durasi: float, tujuan: str) -> dict:
    from . import media
    return media.potong_video(video, mulai, durasi, tujuan)


def ffmpeg_concat(klip: list, tujuan: str, lut: str = "", grain: float = 0.0) -> dict:
    from . import media
    return media.sambung(klip, tujuan, lut, grain)


def audio_mix(video: str, musik: str, tujuan: str, lufs: float = -14.0) -> dict:
    from . import media
    return media.campur_audio(video, musik, tujuan, lufs)


def loop_check(video: str) -> dict:
    from . import media
    return media.cek_loop(video)


# ---------------- GPU (pengaman uang) ----------------
def _biaya(c):
    n = datetime.now(timezone.utc)
    q = "SELECT COALESCE(SUM(biaya),0) FROM pod_sessions WHERE substr(mulai,1,{n})=?"
    return (c.execute(q.format(n=10), (n.strftime("%Y-%m-%d"),)).fetchone()[0],
            c.execute(q.format(n=7), (n.strftime("%Y-%m"),)).fetchone()[0])


def cost_summary() -> dict:
    c = _con()
    hari, bulan = _biaya(c)
    r = {"hari_usd": round(hari, 2), "bulan_usd": round(bulan, 2),
         "batas_hari_usd": float(db.setting(c, "batas_harian_usd")), "batas_bulan_usd": float(db.setting(c, "batas_bulanan_usd")),
         "harga_per_jam": float(db.setting(c, "harga_per_jam")), "gpu": db.setting(c, "gpu_default")}
    c.close()
    return r


def pod_status() -> dict:
    c = _con()
    sesi = c.execute("SELECT * FROM pod_sessions WHERE selesai IS NULL ORDER BY id DESC LIMIT 1").fetchone()
    r = {"status": db.setting(c, "pod_status"), "idle_menit": int(float(db.setting(c, "pod_idle_menit") or 0)),
         "auto_stop_menit": int(float(db.setting(c, "auto_stop_menit"))), "mock": mock(),
         "izin_aktif": _izin_aktif(c), "sesi": _row(sesi)}
    c.close()
    return r


def _izin_aktif(c) -> bool:
    sampai = db.setting(c, "izin_pod_sampai")
    if not sampai:
        return False
    return datetime.fromisoformat(sampai) > datetime.now(timezone.utc)


def izinkan_pod(menit: int = 30) -> None:
    """Dipanggil HANYA dari dashboard (tombol Bi). Agen tidak punya akses ke fungsi ini lewat MCP."""
    c = _con()
    db.set_setting(c, "izin_pod_sampai", (datetime.now(timezone.utc) + timedelta(minutes=menit)).isoformat(timespec="seconds"))
    db.aktivitas(c, f"Bi mengizinkan pod dinyalakan ({menit} menit)", "Bi")
    c.close()


def _cek_boleh_nyala(c):
    if not _izin_aktif(c):
        raise Tolak("Belum ada izin. Minta Bi klik 'Izinkan & nyalakan pod' di dashboard (GPU & Biaya). Berhenti dulu.")
    hari, bulan = _biaya(c)
    if hari >= float(db.setting(c, "batas_harian_usd")) or bulan >= float(db.setting(c, "batas_bulanan_usd")):
        raise Tolak("Batas biaya harian atau bulanan sudah terlewati. Pod tidak boleh dinyalakan.")


def pod_start(episode_id: int | None = None) -> dict:
    c = _con()
    try:
        _cek_boleh_nyala(c)
        if db.setting(c, "pod_status") == "nyala":
            return {"status": "nyala", "pesan": "Pod sudah menyala."}
        if not mock():
            raise Tolak("Integrasi GPU asli dibangun di M5. Nyalakan mode mock.")
        c.execute("INSERT INTO pod_sessions(pod_id,gpu,harga_per_jam,mulai,episode_id,catatan) VALUES (?,?,?,?,?,?)",
                  (f"mock-{uuid.uuid4().hex[:6]}", db.setting(c, "gpu_default"), float(db.setting(c, "harga_per_jam")),
                   db.sekarang(), episode_id, "mock"))
        c.commit()
        db.set_setting(c, "pod_status", "nyala")
        db.set_setting(c, "pod_idle_menit", "0")
        db.set_setting(c, "izin_pod_sampai", "")  # izin sekali pakai
        db.aktivitas(c, "Pod dinyalakan (mock)", "produser", episode_id)
        return {"status": "nyala", "mock": True}
    finally:
        c.close()


def pod_create(episode_id: int | None = None) -> dict:
    """Membuat pod baru = mulai biaya. Aturannya sama dengan pod_start."""
    return pod_start(episode_id)


def pod_stop(alasan: str = "selesai") -> dict:
    c = _con()
    sesi = c.execute("SELECT * FROM pod_sessions WHERE selesai IS NULL ORDER BY id DESC LIMIT 1").fetchone()
    if sesi:
        mulai = datetime.fromisoformat(sesi["mulai"])
        jam = (datetime.now(timezone.utc) - mulai).total_seconds() / 3600
        biaya = 0.0 if (sesi["catatan"] == "mock") else round(jam * (sesi["harga_per_jam"] or 0), 4)
        c.execute("UPDATE pod_sessions SET selesai=?, biaya=? WHERE id=?", (db.sekarang(), biaya, sesi["id"]))
        c.commit()
    db.set_setting(c, "pod_status", "mati")
    db.set_setting(c, "pod_idle_menit", "0")
    db.aktivitas(c, f"Pod dimatikan ({alasan})", "produser")
    c.close()
    return {"status": "mati"}


def pod_idle_tick(menit_idle: int) -> dict:
    """Penjaga lapis kedua: catat idle dan matikan pod kalau melewati batas."""
    c = _con()
    db.set_setting(c, "pod_idle_menit", str(menit_idle))
    batas = int(float(db.setting(c, "auto_stop_menit")))
    nyala = db.setting(c, "pod_status") == "nyala"
    c.close()
    if nyala and menit_idle >= batas:
        pod_stop(f"idle {menit_idle} menit")
        return {"dimatikan": True}
    return {"dimatikan": False}


# ---------------- ComfyUI ----------------
def _job_dir() -> Path:
    p = config.DATA_DIR / "comfy_jobs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _wajib_nyala():
    c = _con()
    s = db.setting(c, "pod_status")
    c.close()
    if s != "nyala":
        raise Tolak("Pod mati. Nyalakan dulu (butuh izin Bi).")


def comfy_upload_image(path: str) -> dict:
    _wajib_nyala()
    if not Path(path).exists():
        raise Tolak(f"File tidak ada: {path}")
    return {"nama": Path(path).name, "mock": mock()}


def comfy_run(template: str, params: dict) -> dict:
    _wajib_nyala()
    if template not in TEMPLATE_COMFY:
        raise Tolak(f"Template: {', '.join(sorted(TEMPLATE_COMFY))}")
    if template.startswith("wan22") and "frames" in params:
        f = int(params["frames"])
        if (f - 1) % 4:
            raise Tolak("Jumlah frame Wan harus 4n+1 (33, 49, 81, ...).")
    job = f"job-{uuid.uuid4().hex[:8]}"
    (_job_dir() / f"{job}.json").write_text(json.dumps({"template": template, "params": params, "status": "selesai" if mock() else "antre"}), encoding="utf-8")
    return {"job_id": job, "mock": mock()}


def comfy_wait(job_id: str, batas_detik: int = 900) -> dict:
    f = _job_dir() / f"{job_id}.json"
    if not f.exists():
        raise Tolak(f"Job {job_id} tidak dikenal.")
    return {"job_id": job_id, "status": json.loads(f.read_text(encoding="utf-8"))["status"]}


def comfy_download(job_id: str, tujuan: str) -> dict:
    f = _job_dir() / f"{job_id}.json"
    if not f.exists():
        raise Tolak(f"Job {job_id} tidak dikenal.")
    info = json.loads(f.read_text(encoding="utf-8"))
    ext = ".png" if info["template"] == "keyframe_qwen_edit_lora" else ".mp4"
    tujuan_p = Path(tujuan)
    if tujuan_p.suffix == "":
        tujuan_p = tujuan_p / f"{job_id}{ext}"
    if mock():
        from . import media
        if ext == ".png":
            _png(tujuan_p, 432, 768)
        else:
            media.video_contoh(tujuan_p, detik=float(info["params"].get("frames", 49)) / 16)
    return {"file": str(tujuan_p), "mock": mock()}
