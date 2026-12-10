"""Logika semua tool studio-mcp. Fungsi biasa (mudah dites); server.py mendaftarkannya ke MCP.

Studio Video Realistik: talking head dengan tokoh orang asli + suara kloning.
Mode mock (STUDIO_MOCK=1, bawaan): GPU dan ComfyUI palsu, mengembalikan file contoh tanpa biaya.
Alat media lokal (FFmpeg, librosa, OpenCV) selalu dipakai sungguhan.
"""
import json
import re
import struct
import uuid
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from studio import config, db

KOLOM_VIDEO = {"judul", "topik", "hook", "naskah", "durasi_detik", "fase", "status", "audio_path",
               "master_path", "caption_path", "ekspor", "publikasi"}
KOLOM_SEGMEN = {"teks", "ekspresi", "bingkai", "audio", "detik", "klip", "klip_h", "seed", "status"}
GERBANG_MANUSIA = {"G1", "G4"}
GERBANG_OTOMATIS = {"G2", "G3"}
MAKS_PERCOBAAN = 3
MAKS_KATA_SEGMEN = 40          # ~17 detik bicara: batas aman satu klip wajah
TOLERANSI_DURASI = 0.15         # naskah boleh meleset 15% dari durasi target
TEMPLATE_COMFY = {"voxcpm_clone", "wan22_s2v", "upscale_esrgan"}
VERTIKAL = {"shorts", "tiktok", "reels"}


class Tolak(ToolError):
    """Aksi ditolak dengan alasan yang jelas untuk agen."""


def mock() -> bool:
    return config.env("STUDIO_MOCK", "1") == "1"


def _con():
    c = db.connect()
    db.init(c)
    _migrasi(c)
    return c


def _migrasi(c):
    kolom = {r[1] for r in c.execute("PRAGMA table_info(segmen)")}
    if "klip_h" not in kolom:
        c.execute("ALTER TABLE segmen ADD COLUMN klip_h TEXT")
        c.commit()


def _row(r):
    return dict(r) if r else None


def _json_in(v):
    return json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v


def folder_video(vid: int) -> Path:
    c = _con()
    dasar = db.setting(c, "folder_video") or str(config.DATA_DIR / "video")
    c.close()
    p = Path(dasar) / f"v{vid:04d}"
    p.mkdir(parents=True, exist_ok=True)
    return p


def orientasi(platform: list) -> list:
    """Platform -> orientasi yang harus dirender. Vertikal dan/atau horizontal."""
    o = []
    if any(p in VERTIKAL for p in platform):
        o.append("vertikal")
    if "youtube" in platform:
        o.append("horizontal")
    return o or ["vertikal"]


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


# ---------------- Log ----------------
def activity_add(pesan: str, agen: str = "produser", video_id: int | None = None) -> dict:
    """Catat kegiatan agen ke log dashboard."""
    c = _con()
    db.aktivitas(c, pesan, agen, video_id)
    c.close()
    return {"ok": True}


def defect_add(jenis: str, deskripsi: str, video_id: int | None = None, segmen_id: int | None = None,
               perbaikan: str = "", usulan_sop: str = "") -> dict:
    """Catat cacat yang ditemukan (untuk perbaikan SOP)."""
    if jenis not in db.JENIS_CACAT:
        raise Tolak(f"Jenis cacat tidak dikenal. Pilih: {', '.join(db.JENIS_CACAT)}")
    c = _con()
    cur = c.execute(
        "INSERT INTO defects(video_id,segmen_id,jenis,deskripsi,perbaikan,usulan_sop,created_at) VALUES (?,?,?,?,?,?,?)",
        (video_id, segmen_id, jenis, deskripsi, perbaikan or None, usulan_sop or None, db.sekarang()),
    )
    c.commit()
    c.close()
    return {"id": cur.lastrowid}


# ---------------- Project, tokoh, suara ----------------
def _project(c, pid):
    p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p:
        raise Tolak(f"Project {pid} tidak ada.")
    return p


def project_list() -> list:
    """Daftar project (kanal). Tiap project punya niche, tokoh, suara, durasi, platform sendiri."""
    c = _con()
    r = [dict(x, platform=db.js(x["platform"], []), pilar=db.js(x["pilar"], []))
         for x in c.execute("SELECT * FROM projects WHERE aktif=1 ORDER BY id")]
    c.close()
    return r


def project_get(project_id: int) -> dict:
    """Detail project + tokoh + suara + target kata naskah + orientasi render."""
    c = _con()
    try:
        p = dict(_project(c, project_id))
        p["platform"] = db.js(p["platform"], [])
        p["pilar"] = db.js(p["pilar"], [])
        p["tokoh"] = _row(c.execute("SELECT * FROM tokoh WHERE id=?", (p["tokoh_id"],)).fetchone()) if p["tokoh_id"] else None
        p["suara"] = _row(c.execute("SELECT * FROM suara WHERE id=?", (p["suara_id"],)).fetchone()) if p["suara_id"] else None
        p["target_kata"] = db.target_kata(p["durasi_detik"])
        p["orientasi"] = orientasi(p["platform"])
        p["video_terakhir"] = [dict(x) for x in c.execute(
            "SELECT id, judul, topik, status FROM videos WHERE project_id=? ORDER BY id DESC LIMIT 15", (project_id,))]
        return p
    finally:
        c.close()


def _siap_produksi(c, p) -> list:
    """Syarat sebelum suara/video dibuat: tokoh & suara ada, berizin, file ada."""
    masalah = []
    t = c.execute("SELECT * FROM tokoh WHERE id=?", (p["tokoh_id"],)).fetchone() if p["tokoh_id"] else None
    s = c.execute("SELECT * FROM suara WHERE id=?", (p["suara_id"],)).fetchone() if p["suara_id"] else None
    if not t:
        masalah.append("Project belum punya tokoh.")
    else:
        if not t["izin"]:
            masalah.append(f"Tokoh '{t['nama']}' belum dicentang izin pemakaian wajah.")
        if not t["foto"] or not Path(t["foto"]).exists():
            masalah.append(f"Foto tokoh '{t['nama']}' belum diunggah.")
    if not s:
        masalah.append("Project belum punya profil suara.")
    else:
        if not s["izin"]:
            masalah.append(f"Suara '{s['nama']}' belum dicentang izin kloning.")
        if not s["sampel"] or not Path(s["sampel"]).exists():
            masalah.append(f"Sampel suara '{s['nama']}' belum diunggah.")
    return masalah


# ---------------- Video ----------------
def _video(c, vid):
    v = c.execute("SELECT * FROM videos WHERE id=?", (vid,)).fetchone()
    if not v:
        raise Tolak(f"Video {vid} tidak ada.")
    return v


def video_create(project_id: int, judul: str, topik: str = "", durasi_detik: int = 0) -> dict:
    """Buat video baru di project. durasi_detik 0 = pakai durasi bawaan project."""
    if not judul.strip():
        raise Tolak("Judul wajib diisi.")
    c = _con()
    try:
        p = _project(c, project_id)
        dur = int(durasi_detik or p["durasi_detik"])
        if dur < 10 or dur > 1800:
            raise Tolak("Durasi 10 detik sampai 30 menit.")
        t = db.sekarang()
        cur = c.execute("INSERT INTO videos(project_id,judul,topik,durasi_detik,fase,status,created_at,updated_at) "
                        "VALUES (?,?,?,?,0,'berjalan',?,?)", (project_id, judul.strip(), topik.strip() or None, dur, t, t))
        c.commit()
        vid = cur.lastrowid
        db.aktivitas(c, f"Video baru '{judul.strip()}' ({dur} dtk)", "produser", vid)
    finally:
        c.close()
    return {"id": vid, "durasi_detik": dur, "target_kata": db.target_kata(dur), "folder": str(folder_video(vid))}


def video_list(project_id: int = 0, status: str = "") -> list:
    """Daftar video terbaru. project_id 0 = semua project; status kosong = semua."""
    c = _con()
    q, a = "SELECT v.id, v.judul, v.fase, v.status, v.durasi_detik, v.updated_at, p.nama project FROM videos v JOIN projects p ON p.id=v.project_id WHERE 1=1", []
    if project_id:
        q, a = q + " AND v.project_id=?", a + [project_id]
    if status:
        q, a = q + " AND v.status=?", a + [status]
    r = [dict(x, nama_fase=db.NAMA_FASE.get(x["fase"])) for x in c.execute(q + " ORDER BY v.updated_at DESC LIMIT 50", a)]
    c.close()
    return r


def video_get(video_id: int) -> dict:
    """Detail video: naskah, segmen, gerbang, aset, project."""
    c = _con()
    try:
        v = dict(_video(c, video_id))
    finally:
        c.close()
    v["ekspor"] = db.js(v["ekspor"], {})
    v["publikasi"] = db.js(v["publikasi"], {})
    v["nama_fase"] = db.NAMA_FASE.get(v["fase"])
    v["target_kata"] = db.target_kata(v["durasi_detik"])
    c = _con()
    v["segmen"] = [dict(r) for r in c.execute("SELECT * FROM segmen WHERE video_id=? ORDER BY urutan", (video_id,))]
    v["gates"] = [dict(r) for r in c.execute("SELECT * FROM gates WHERE video_id=? ORDER BY id", (video_id,))]
    v["assets"] = [dict(r) for r in c.execute("SELECT * FROM assets WHERE video_id=? ORDER BY id", (video_id,))]
    c.close()
    v["project"] = project_get(v["project_id"])
    v["folder"] = str(folder_video(video_id))
    return v


def video_update(video_id: int, perubahan: dict) -> dict:
    """Ubah kolom video (judul, topik, hook, fase, status, publikasi, ...)."""
    salah = set(perubahan) - KOLOM_VIDEO
    if salah:
        raise Tolak(f"Kolom tidak dikenal: {', '.join(sorted(salah))}")
    if not perubahan:
        raise Tolak("Tidak ada perubahan.")
    if "fase" in perubahan and perubahan["fase"] not in db.NAMA_FASE:
        raise Tolak(f"Fase harus 0-{max(db.NAMA_FASE)}.")
    c = _con()
    try:
        _video(c, video_id)
        kolom = dict(perubahan)
        kolom["updated_at"] = db.sekarang()
        if perubahan.get("status") == "selesai":
            kolom["selesai_at"] = db.sekarang()
        c.execute(f"UPDATE videos SET {', '.join(f'{k}=?' for k in kolom)} WHERE id=?",
                  [*(_json_in(x) for x in kolom.values()), video_id])
        c.commit()
    finally:
        c.close()
    return {"ok": True}


def _jumlah_kata(teks: str) -> int:
    return len(re.findall(r"\S+", teks or ""))


def naskah_set(video_id: int, segmen: list, hook: str = "") -> dict:
    """Simpan naskah sebagai daftar segmen [{teks, ekspresi, bingkai}] berurutan.

    Dicek: jumlah kata sesuai durasi target (+-15%), tiap segmen maks 40 kata, bingkai medium/dekat.
    Menyimpan ulang = segmen lama dihapus (suara & klip ikut diulang)."""
    if not segmen:
        raise Tolak("Segmen kosong.")
    for i, s in enumerate(segmen, 1):
        if not str(s.get("teks", "")).strip():
            raise Tolak(f"Segmen {i} tidak punya teks.")
        if _jumlah_kata(s["teks"]) > MAKS_KATA_SEGMEN:
            raise Tolak(f"Segmen {i} {_jumlah_kata(s['teks'])} kata. Maks {MAKS_KATA_SEGMEN} kata per segmen (pecah jadi dua).")
        if s.get("bingkai", "medium") not in ("medium", "dekat"):
            raise Tolak(f"Segmen {i}: bingkai harus 'medium' atau 'dekat'.")
    c = _con()
    try:
        v = _video(c, video_id)
        total = sum(_jumlah_kata(s["teks"]) for s in segmen)
        target = db.target_kata(v["durasi_detik"])
        if abs(total - target) > target * TOLERANSI_DURASI:
            raise Tolak(f"Naskah {total} kata, target {target} kata untuk {v['durasi_detik']} detik "
                        f"(boleh {int(target * (1 - TOLERANSI_DURASI))}-{int(target * (1 + TOLERANSI_DURASI))}). Sesuaikan panjangnya.")
        c.execute("DELETE FROM segmen WHERE video_id=?", (video_id,))
        for i, s in enumerate(segmen, 1):
            c.execute("INSERT INTO segmen(video_id,urutan,teks,ekspresi,bingkai) VALUES (?,?,?,?,?)",
                      (video_id, i, s["teks"].strip(), s.get("ekspresi") or None, s.get("bingkai") or "medium"))
        naskah = "\n\n".join(s["teks"].strip() for s in segmen)
        c.execute("UPDATE videos SET naskah=?, hook=COALESCE(NULLIF(?,''),hook), fase=MAX(fase,1), updated_at=? WHERE id=?",
                  (naskah, hook, db.sekarang(), video_id))
        c.commit()
        db.aktivitas(c, f"Naskah disimpan: {len(segmen)} segmen, {total} kata (~{total / db.KATA_PER_DETIK:.0f} dtk)", "penulis", video_id)
    finally:
        c.close()
    return {"segmen": len(segmen), "kata": total, "target_kata": target, "perkiraan_detik": round(total / db.KATA_PER_DETIK)}


def segmen_list(video_id: int) -> list:
    c = _con()
    r = [dict(x) for x in c.execute("SELECT * FROM segmen WHERE video_id=? ORDER BY urutan", (video_id,))]
    c.close()
    return r


def segmen_update(video_id: int, urutan: int, data: dict) -> dict:
    """Ubah satu segmen (ekspresi, bingkai, seed, status, ...). Teks diubah lewat naskah_set."""
    salah = set(data) - KOLOM_SEGMEN
    if salah:
        raise Tolak(f"Kolom tidak dikenal: {', '.join(sorted(salah))}")
    c = _con()
    try:
        s = c.execute("SELECT id FROM segmen WHERE video_id=? AND urutan=?", (video_id, urutan)).fetchone()
        if not s:
            raise Tolak(f"Segmen {urutan} tidak ada.")
        if data:
            c.execute(f"UPDATE segmen SET {', '.join(f'{k}=?' for k in data)} WHERE id=?", [*data.values(), s["id"]])
        c.execute("UPDATE videos SET updated_at=? WHERE id=?", (db.sekarang(), video_id))
        c.commit()
        return {"id": s["id"]}
    finally:
        c.close()


def asset_register(jenis: str, path: str, video_id: int | None = None, segmen_id: int | None = None, meta: dict | None = None) -> dict:
    c = _con()
    cur = c.execute("INSERT INTO assets(video_id,segmen_id,jenis,path,meta,created_at) VALUES (?,?,?,?,?,?)",
                    (video_id, segmen_id, jenis, path, _json_in(meta or {}), db.sekarang()))
    c.commit()
    c.close()
    return {"id": cur.lastrowid}


# ---------------- Gerbang ----------------
def gate_request(video_id: int, gate: str, ringkasan: str, file_preview: str = "") -> dict:
    """Gerbang manusia (G1 naskah, G4 video akhir): agen BERHENTI sampai Bi memutuskan di dashboard."""
    if gate not in GERBANG_MANUSIA:
        raise Tolak("gate_request hanya untuk G1 dan G4. Untuk G2/G3 pakai gate_auto.")
    c = _con()
    try:
        _video(c, video_id)
        ada = c.execute("SELECT id FROM gates WHERE video_id=? AND gate=? AND status='menunggu'", (video_id, gate)).fetchone()
        if ada:
            return {"id": ada["id"], "status": "menunggu", "pesan": "Sudah menunggu keputusan Bi. Berhenti."}
        n = c.execute("SELECT COUNT(*) FROM gates WHERE video_id=? AND gate=?", (video_id, gate)).fetchone()[0]
        cur = c.execute("INSERT INTO gates(video_id,gate,status,ringkasan,file_preview,percobaan,created_at) VALUES (?,?,'menunggu',?,?,?,?)",
                        (video_id, gate, ringkasan, file_preview or None, n + 1, db.sekarang()))
        c.execute("UPDATE videos SET status='menunggu', updated_at=? WHERE id=?", (db.sekarang(), video_id))
        c.commit()
        db.aktivitas(c, f"Minta persetujuan {gate} ({db.GERBANG[gate][0]})", "produser", video_id)
        return {"id": cur.lastrowid, "status": "menunggu", "pesan": "Berhenti. Lanjut setelah Bi approve di dashboard."}
    finally:
        c.close()


def gate_status(video_id: int, gate: str) -> dict:
    c = _con()
    g = c.execute("SELECT * FROM gates WHERE video_id=? AND gate=? ORDER BY id DESC LIMIT 1", (video_id, gate)).fetchone()
    c.close()
    if not g:
        return {"status": "belum", "boleh_lanjut": False}
    return {"status": g["status"], "catatan": g["catatan"], "percobaan": g["percobaan"],
            "boleh_lanjut": g["status"] in ("disetujui", "lulus")}


def gate_auto(video_id: int, gate: str, lulus: bool, ringkasan: str) -> dict:
    """Gerbang otomatis (G2 suara, G3 wajah & bibir). Gagal 3 kali = video ditandai untuk dicek Bi."""
    if gate not in GERBANG_OTOMATIS:
        raise Tolak("gate_auto hanya untuk G2 dan G3.")
    c = _con()
    gagal = c.execute("SELECT COUNT(*) FROM gates WHERE video_id=? AND gate=? AND status='gagal'", (video_id, gate)).fetchone()[0]
    status = "lulus" if lulus else "gagal"
    t = db.sekarang()
    c.execute("INSERT INTO gates(video_id,gate,status,ringkasan,percobaan,created_at,decided_at) VALUES (?,?,?,?,?,?,?)",
              (video_id, gate, status, ringkasan, gagal + 1, t, t))
    ditandai = (not lulus) and gagal + 1 >= MAKS_PERCOBAAN
    if ditandai:
        c.execute("UPDATE videos SET status='ditandai', updated_at=? WHERE id=?", (t, video_id))
    c.commit()
    db.aktivitas(c, f"{gate} {status}" + (" - 3x gagal, ditandai untuk Bi" if ditandai else ""), "qc", video_id)
    c.close()
    return {"status": status, "percobaan": gagal + 1, "ditandai": ditandai,
            "pesan": "Berhenti, tunggu Bi." if ditandai else ("Lanjut." if lulus else "Ulangi tahap sebelumnya (seed lain).")}


def qc_record(video_id: int, jenis: str, skor: float, lulus: bool, segmen_id: int | None = None, seed: int | None = None, catatan: str = "") -> dict:
    if jenis not in ("suara", "wajah", "sinkron", "akhir"):
        raise Tolak("jenis: suara | wajah | sinkron | akhir")
    c = _con()
    cur = c.execute("INSERT INTO qc_runs(video_id,segmen_id,jenis,skor,lulus,seed,catatan,created_at) VALUES (?,?,?,?,?,?,?,?)",
                    (video_id, segmen_id, jenis, skor, int(bool(lulus)), seed, catatan or None, db.sekarang()))
    c.commit()
    c.close()
    return {"id": cur.lastrowid}


# ---------------- Produksi: suara ----------------
def _konteks(video_id: int, urutan: int):
    c = _con()
    try:
        v = _video(c, video_id)
        p = _project(c, v["project_id"])
        masalah = _siap_produksi(c, p)
        if masalah:
            raise Tolak("Belum siap produksi: " + " ".join(masalah) + " Lengkapi di dashboard (menu Tokoh & Suara).")
        s = c.execute("SELECT * FROM segmen WHERE video_id=? AND urutan=?", (video_id, urutan)).fetchone()
        if not s:
            raise Tolak(f"Segmen {urutan} tidak ada. Simpan naskah dulu (naskah_set).")
        if not gate_status(video_id, "G1")["boleh_lanjut"]:
            raise Tolak("Naskah belum disetujui Bi (G1). Berhenti.")
        tokoh = c.execute("SELECT * FROM tokoh WHERE id=?", (p["tokoh_id"],)).fetchone()
        suara = c.execute("SELECT * FROM suara WHERE id=?", (p["suara_id"],)).fetchone()
        return dict(v), dict(p), dict(s), dict(tokoh), dict(suara)
    finally:
        c.close()


def suara_buat(video_id: int, urutan: int, seed: int = 0) -> dict:
    """Buat suara satu segmen dari kloning suara asli (VoxCPM2 di GPU). seed 0 = seed profil suara."""
    from . import media
    v, p, s, _tokoh, suara = _konteks(video_id, urutan)
    seed = int(seed or suara["seed"] or 42)
    tujuan = folder_video(video_id) / "suara" / f"seg{urutan:02d}_s{seed}.wav"
    if mock():
        media.suara_contoh(tujuan, max(1.0, _jumlah_kata(s["teks"]) / db.KATA_PER_DETIK))
    else:
        nama = comfy_upload_image(suara["sampel"])["nama"]
        job = comfy_run("voxcpm_clone", {"teks": s["teks"], "sampel": nama, "transkrip": suara["transkrip"] or "",
                                         "model": suara["model"], "seed": seed, "cfg": float(suara["cfg"] or 2.0),
                                         "awalan": f"v{video_id}_seg{urutan}"})["job_id"]
        hasil = comfy_wait(job, 600)
        if hasil["status"] != "selesai":
            raise Tolak(f"Suara gagal dibuat: {hasil.get('error')}")
        tujuan = Path(comfy_download(job, str(tujuan))["file"])
    detik = media.durasi_audio(tujuan)
    segmen_update(video_id, urutan, {"audio": str(tujuan), "detik": detik, "seed": seed, "status": "suara"})
    return {"file": str(tujuan), "detik": detik, "seed": seed, "mock": mock()}


def suara_nilai(video_id: int, urutan: int) -> dict:
    """Bandingkan suara segmen dengan sampel suara asli (skor kasar 0..1) dan catat ke QC."""
    from . import media
    v, p, s, _t, suara = _konteks(video_id, urutan)
    if not s["audio"]:
        raise Tolak("Segmen belum punya suara.")
    if mock():
        r = {"skor": 0.9, "ambang": 0.85, "lulus": True, "metode": "mock"}
    else:
        r = media.kemiripan_suara(s["audio"], suara["sampel"])
    qc_record(video_id, "suara", r["skor"], r["lulus"], s["id"], s["seed"], r["metode"])
    return r


def narasi_gabung(video_id: int) -> dict:
    """Sambung suara semua segmen jadi satu narasi (dipakai video akhir & caption)."""
    from . import media
    seg = segmen_list(video_id)
    if not seg or any(not s["audio"] for s in seg):
        raise Tolak("Masih ada segmen tanpa suara.")
    r = media.gabung_audio([s["audio"] for s in seg], folder_video(video_id) / "narasi.wav")
    video_update(video_id, {"audio_path": r["file"], "fase": 2})
    return r


# ---------------- Produksi: wajah bicara ----------------
UKURAN_RENDER = {"vertikal": (480, 832), "horizontal": (832, 480)}


def wajah_buat(video_id: int, urutan: int, orientasi_render: str = "vertikal", seed: int = 0) -> dict:
    """Buat klip tokoh berbicara untuk satu segmen (Wan2.2-S2V: foto tokoh + suara segmen -> video)."""
    from . import media
    if orientasi_render not in UKURAN_RENDER:
        raise Tolak("orientasi_render: vertikal | horizontal")
    v, p, s, tokoh, _suara = _konteks(video_id, urutan)
    if not s["audio"]:
        raise Tolak("Segmen belum punya suara. Jalankan suara_buat dulu.")
    seed = int(seed or s["seed"] or 7)
    w, h = UKURAN_RENDER[orientasi_render]
    frame = int(float(s["detik"]) * 16) // 4 * 4 + 1  # Wan: 16 fps, 4n+1
    tujuan = folder_video(video_id) / "klip" / f"seg{urutan:02d}_{orientasi_render[0]}_s{seed}.mp4"
    if mock():
        media.video_contoh(tujuan, detik=float(s["detik"]), lebar=w, tinggi=h)
    else:
        foto = comfy_upload_image(tokoh["foto"])["nama"]
        audio = comfy_upload_image(s["audio"])["nama"]
        prompt = f"{tokoh['deskripsi'] or 'a person'} talking to the camera, {s['ekspresi'] or 'calm, warm'} expression, natural head movement, realistic, sharp focus"
        job = comfy_run("wan22_s2v", {"foto": foto, "audio": audio, "prompt": prompt, "lebar": w, "tinggi": h,
                                      "frames": frame, "seed": seed, "awalan": f"v{video_id}_seg{urutan}"})["job_id"]
        hasil = comfy_wait(job, 3600)
        if hasil["status"] != "selesai":
            raise Tolak(f"Klip gagal dibuat: {hasil.get('error')}")
        tujuan = Path(comfy_download(job, str(tujuan))["file"])
    kolom = "klip" if orientasi_render == "vertikal" else "klip_h"
    segmen_update(video_id, urutan, {kolom: str(tujuan), "status": "klip"})
    return {"file": str(tujuan), "frame": frame, "seed": seed, "mock": mock()}


def frames_extract(video: str, jumlah: int = 6, tujuan: str = "") -> dict:
    """Ambil beberapa frame dari video untuk dilihat (QC wajah, bibir, tangan)."""
    from . import media
    return media.ambil_frame(video, jumlah, tujuan)


def qc_metrics(video: str) -> dict:
    """Metrik OpenCV: flicker, lonjakan gerak, potongan adegan."""
    from . import media
    return media.metrik_qc(video)


def identity_score(gambar: str, foto_tokoh: str) -> dict:
    """Kemiripan tampilan frame vs foto tokoh (DINOv2, opsional: uv sync --group dinov2)."""
    from . import media
    return media.skor_identitas(gambar, foto_tokoh)


# ---------------- Edit, caption, ekspor ----------------
def caption_buat(video_id: int) -> dict:
    """Buat caption per kata dari naskah + durasi suara tiap segmen (SRT untuk unggah, ASS untuk dibakar)."""
    from . import media
    seg = segmen_list(video_id)
    if not seg or any(not s["detik"] for s in seg):
        raise Tolak("Semua segmen harus sudah punya suara.")
    kata = media.timing_kata([{"teks": s["teks"], "detik": s["detik"]} for s in seg])
    srt = media.tulis_srt(kata, folder_video(video_id) / "caption.srt")
    video_update(video_id, {"caption_path": srt})
    return {"srt": srt, "kata": len(kata)}


def master_rakit(video_id: int) -> dict:
    """Rakit klip semua segmen + narasi utuh jadi master per orientasi (-14 LUFS, punch-in di bingkai 'dekat')."""
    from . import media
    v = video_get(video_id)
    if not v["audio_path"]:
        narasi_gabung(video_id)
        v = video_get(video_id)
    hasil = {}
    for o in v["project"]["orientasi"]:
        kolom = "klip" if o == "vertikal" else "klip_h"
        if any(not s[kolom] for s in v["segmen"]):
            raise Tolak(f"Masih ada segmen tanpa klip {o}. Jalankan wajah_buat dengan orientasi_render='{o}'.")
        w, h = (1080, 1920) if o == "vertikal" else (1920, 1080)
        klip = [{"file": s[kolom], "bingkai": s["bingkai"], "detik": s["detik"]} for s in v["segmen"]]
        hasil[o] = media.rakit_master(klip, v["audio_path"], folder_video(video_id) / f"master_{o}.mp4", w, h)
    video_update(video_id, {"master_path": json.dumps({o: r["file"] for o, r in hasil.items()}), "fase": 4})
    return hasil


def ekspor_platform(video_id: int, platform: list | None = None) -> dict:
    """Ekspor video siap unggah per platform (ukuran, batas durasi, caption terbakar kalau project memakai caption)."""
    from . import media
    v = video_get(video_id)
    master = db.js(v["master_path"], {})
    if not master:
        raise Tolak("Master belum dirakit (master_rakit).")
    platform = platform or v["project"]["platform"]
    seg = v["segmen"]
    kata = media.timing_kata([{"teks": s["teks"], "detik": s["detik"]} for s in seg])
    hasil = db.js(v["ekspor"], {}) if isinstance(v["ekspor"], str) else dict(v["ekspor"])
    laporan = {}
    for pl in platform:
        if pl not in db.PLATFORM:
            raise Tolak(f"Platform tidak dikenal: {pl}. Pilih: {', '.join(db.PLATFORM)}")
        spek = db.PLATFORM[pl]
        o = "vertikal" if spek["h"] > spek["w"] else "horizontal"
        if o not in master:
            raise Tolak(f"Tidak ada master {o} untuk {spek['nama']}.")
        ass = ""
        if v["project"]["caption"]:
            ass = media.tulis_ass(kata, folder_video(video_id) / f"caption_{o}.ass", spek["w"], spek["h"],
                                  per_baris=3 if o == "vertikal" else 6)
        r = media.ekspor(master[o], folder_video(video_id) / "ekspor" / f"{pl}.mp4", spek["w"], spek["h"], ass, spek["maks_detik"])
        hasil[pl] = r["file"]
        laporan[pl] = r
    video_update(video_id, {"ekspor": hasil, "fase": 5})
    return laporan


# ---------------- GPU (pengaman uang) ----------------
def _biaya(c):
    """Biaya hari ini & bulan ini, termasuk sesi yang masih berjalan (diperkirakan dari durasi x harga)."""
    n = datetime.now(timezone.utc)
    hari, bulan = n.strftime("%Y-%m-%d"), n.strftime("%Y-%m")
    th = tb = 0.0
    for s in c.execute("SELECT * FROM pod_sessions WHERE substr(mulai,1,7)=?", (bulan,)):
        b = s["biaya"] or 0.0
        if s["selesai"] is None and s["catatan"] != "mock":
            b = _biaya_sesi(s)
        tb += b
        if s["mulai"][:10] == hari:
            th += b
    return th, tb


def _biaya_sesi(s) -> float:
    mulai = datetime.fromisoformat(s["mulai"])
    akhir = datetime.fromisoformat(s["selesai"]) if s["selesai"] else datetime.now(timezone.utc)
    return round((akhir - mulai).total_seconds() / 3600 * (s["harga_per_jam"] or 0), 4)


def cost_summary() -> dict:
    c = _con()
    hari, bulan = _biaya(c)
    r = {"hari_usd": round(hari, 2), "bulan_usd": round(bulan, 2),
         "batas_hari_usd": float(db.setting(c, "batas_harian_usd")), "batas_bulan_usd": float(db.setting(c, "batas_bulanan_usd")),
         "harga_per_jam": float(db.setting(c, "harga_per_jam")), "gpu": db.setting(c, "gpu_default")}
    c.close()
    return r


def _sesi_aktif(c):
    return c.execute("SELECT * FROM pod_sessions WHERE selesai IS NULL ORDER BY id DESC LIMIT 1").fetchone()


def pod_status() -> dict:
    c = _con()
    status = db.setting(c, "pod_status")
    pod_id = db.setting(c, "pod_id")
    info = {}
    if not mock() and pod_id:
        from . import runpod
        try:
            p = runpod.lihat_pod(pod_id)
            info = {"runpod_status": p.get("status"), "harga_runpod": p.get("cost")}
            if p.get("status") != "RUNNING" and status == "nyala":
                _tutup_sesi(c, "mati di RunPod (penjaga di pod atau manual)")
                status = "mati"
        except Exception as e:
            info = {"runpod_error": str(e)[:200]}
    sesi = _sesi_aktif(c)
    r = {"status": status, "pod_id": pod_id or None, "idle_menit": int(float(db.setting(c, "pod_idle_menit") or 0)),
         "auto_stop_menit": int(float(db.setting(c, "auto_stop_menit"))), "mock": mock(),
         "izin_aktif": _izin_aktif(c), "sesi": _row(sesi), **info}
    if not mock() and pod_id and status == "nyala":
        from . import runpod
        r["comfy_url"] = runpod.url_comfy(pod_id)
    c.close()
    return r


def _izin_aktif(c) -> bool:
    sampai = db.setting(c, "izin_pod_sampai")
    if not sampai:
        return False
    return datetime.fromisoformat(sampai) > datetime.now(timezone.utc)


def izinkan_pod(menit: int = 30) -> None:
    """Dipanggil HANYA dari dashboard (tombol Bi). Tidak didaftarkan sebagai tool MCP."""
    c = _con()
    db.set_setting(c, "izin_pod_sampai", (datetime.now(timezone.utc) + timedelta(minutes=menit)).isoformat(timespec="seconds"))
    db.aktivitas(c, f"Bi mengizinkan pod dinyalakan ({menit} menit)", "Bi")
    c.close()


def _cek_boleh_nyala(c):
    if not _izin_aktif(c):
        raise Tolak("Belum ada izin. Minta Bi klik 'Izinkan' di dashboard (GPU & Biaya). Berhenti dulu.")
    hari, bulan = _biaya(c)
    if hari >= float(db.setting(c, "batas_harian_usd")) or bulan >= float(db.setting(c, "batas_bulanan_usd")):
        raise Tolak("Batas biaya harian atau bulanan sudah terlewati. Pod tidak boleh dinyalakan.")


def pod_start(video_id: int | None = None) -> dict:
    """Nyalakan pod GPU (mulai biaya). Hanya berhasil kalau Bi sudah memberi izin di dashboard."""
    c = _con()
    try:
        if db.setting(c, "pod_status") == "nyala":
            return {"status": "nyala", "pesan": "Pod sudah menyala."}
        _cek_boleh_nyala(c)
        harga = float(db.setting(c, "harga_per_jam"))
        if mock():
            pod_id, catatan = f"mock-{uuid.uuid4().hex[:6]}", "mock"
        else:
            from . import runpod
            pod_id = db.setting(c, "pod_id")
            try:
                if pod_id:
                    p = runpod.aksi_pod(pod_id, "start")
                else:
                    p = runpod.buat_pod("studio-realistik", db.setting(c, "gpu_default"), db.setting(c, "runpod_cloud"),
                                        db.setting(c, "runpod_volume_id"), data_center=db.setting(c, "runpod_data_center"))
                    pod_id = p["id"]
                    db.set_setting(c, "pod_id", pod_id)
            except runpod.GagalRunPod as e:
                raise Tolak(str(e))
            harga = float(p.get("cost") or harga)
            catatan = "runpod"
        c.execute("INSERT INTO pod_sessions(pod_id,gpu,harga_per_jam,mulai,video_id,catatan) VALUES (?,?,?,?,?,?)",
                  (pod_id, db.setting(c, "gpu_default"), harga, db.sekarang(), video_id, catatan))
        c.commit()
        db.set_setting(c, "pod_status", "nyala")
        db.set_setting(c, "pod_idle_menit", "0")
        db.set_setting(c, "izin_pod_sampai", "")  # izin sekali pakai
        db.aktivitas(c, f"Pod dinyalakan ({catatan}, ${harga}/jam)", "produser", video_id)
        hasil = {"status": "nyala", "pod_id": pod_id, "mock": mock(), "harga_per_jam": harga}
        if not mock():
            from . import runpod
            hasil["comfy_url"] = runpod.url_comfy(pod_id)
            hasil["pesan"] = "Tunggu ComfyUI siap (404 -> 502 -> 200), bisa beberapa menit di network volume."
        return hasil
    finally:
        c.close()


def pod_create(video_id: int | None = None) -> dict:
    """Buat pod baru (mulai biaya). Aturan sama dengan pod_start: butuh izin Bi + batas biaya."""
    c = _con()
    db.set_setting(c, "pod_id", "")
    c.close()
    return pod_start(video_id)


def _tutup_sesi(c, alasan: str):
    sesi = _sesi_aktif(c)
    if sesi:
        biaya = 0.0 if sesi["catatan"] == "mock" else _biaya_sesi(sesi)
        c.execute("UPDATE pod_sessions SET selesai=?, biaya=? WHERE id=?", (db.sekarang(), biaya, sesi["id"]))
        c.commit()
    db.set_setting(c, "pod_status", "mati")
    db.set_setting(c, "pod_idle_menit", "0")
    db.aktivitas(c, f"Pod dimatikan ({alasan})", "produser")


def pod_stop(alasan: str = "selesai") -> dict:
    """Matikan pod. Selalu boleh, tanpa izin."""
    c = _con()
    pesan = ""
    if not mock() and db.setting(c, "pod_id"):
        from . import runpod
        try:
            runpod.aksi_pod(db.setting(c, "pod_id"), "stop")
        except Exception as e:
            pesan = f"Gagal memanggil RunPod ({e}); cek console RunPod!"
            db.aktivitas(c, pesan, "penjaga")
    _tutup_sesi(c, alasan)
    c.close()
    return {"status": "mati", "pesan": pesan}


def pod_idle_tick(menit_idle: int) -> dict:
    """Catat idle dan matikan pod kalau melewati batas."""
    c = _con()
    db.set_setting(c, "pod_idle_menit", str(menit_idle))
    batas = int(float(db.setting(c, "auto_stop_menit")))
    nyala = db.setting(c, "pod_status") == "nyala"
    c.close()
    if nyala and menit_idle >= batas:
        pod_stop(f"idle {menit_idle} menit")
        return {"dimatikan": True}
    return {"dimatikan": False}


def penjaga_tick() -> dict:
    """Penjaga lapis kedua (dashboard, tiap 1 menit): idle, batas biaya, batas jam per sesi."""
    c = _con()
    if db.setting(c, "pod_status") != "nyala":
        c.close()
        return {"aksi": "tidak ada"}
    sesi = _sesi_aktif(c)
    hari, bulan = _biaya(c)
    batas_h, batas_b = float(db.setting(c, "batas_harian_usd")), float(db.setting(c, "batas_bulanan_usd"))
    maks_jam = float(db.setting(c, "maks_jam_sesi") or 4)
    idle = int(float(db.setting(c, "pod_idle_menit") or 0))
    pod_id = db.setting(c, "pod_id")
    c.close()
    if hari >= batas_h or bulan >= batas_b:
        pod_stop("batas biaya tercapai")
        return {"aksi": "mati", "alasan": "biaya"}
    if sesi and (datetime.now(timezone.utc) - datetime.fromisoformat(sesi["mulai"])).total_seconds() / 3600 >= maks_jam:
        pod_stop(f"sesi melewati {maks_jam} jam")
        return {"aksi": "mati", "alasan": "jam"}
    sibuk = False
    if not mock() and pod_id:
        from . import comfy, runpod
        try:
            sibuk = not comfy.Comfy(runpod.url_comfy(pod_id)).antrean_kosong()
        except Exception:
            sibuk = False
    hasil = pod_idle_tick(0 if sibuk else idle + 1)
    return {"aksi": "mati" if hasil["dimatikan"] else "jaga", "idle_menit": 0 if sibuk else idle + 1}


# ---------------- ComfyUI ----------------
def _job_dir() -> Path:
    p = config.DATA_DIR / "comfy_jobs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _comfy():
    c = _con()
    s, pod_id = db.setting(c, "pod_status"), db.setting(c, "pod_id")
    db.set_setting(c, "pod_idle_menit", "0")  # ada kerja = tidak idle
    c.close()
    if s != "nyala":
        raise Tolak("Pod mati. Nyalakan dulu (butuh izin Bi).")
    if mock():
        return None
    from . import comfy, runpod
    return comfy.Comfy(runpod.url_comfy(pod_id))


def comfy_upload_image(path: str) -> dict:
    """Unggah gambar/video ke folder input ComfyUI. Kembalikan nama untuk parameter template."""
    cf = _comfy()
    if not Path(path).exists():
        raise Tolak(f"File tidak ada: {path}")
    if cf is None:
        return {"nama": Path(path).name, "mock": True}
    return {"nama": cf.unggah(path), "mock": False}


def comfy_run(template: str, params: dict) -> dict:
    """Jalankan workflow dari comfy_workflows/<template>.json dengan placeholder diisi params."""
    from . import comfy
    if template not in TEMPLATE_COMFY:
        raise Tolak(f"Template: {', '.join(sorted(TEMPLATE_COMFY))}")
    if template.startswith("wan22") and "frames" in params:
        f = int(params["frames"])
        if (f - 1) % 4:
            raise Tolak("Jumlah frame Wan harus 4n+1 (33, 49, 81, ...).")
    try:
        wf = comfy.bangun_s2v(params) if template == "wan22_s2v" else comfy.isi(comfy.muat_template(template), params)
    except (ValueError, KeyError) as e:
        raise Tolak(str(e))
    cf = _comfy()
    job = f"job-{uuid.uuid4().hex[:8]}"
    info = {"template": template, "params": params, "status": "selesai" if cf is None else "antre"}
    if cf is not None:
        info["prompt_id"] = cf.jalankan(wf)
    (_job_dir() / f"{job}.json").write_text(json.dumps(info), encoding="utf-8")
    return {"job_id": job, "mock": cf is None}


def _job(job_id):
    f = _job_dir() / f"{job_id}.json"
    if not f.exists():
        raise Tolak(f"Job {job_id} tidak dikenal.")
    return f, json.loads(f.read_text(encoding="utf-8"))


def comfy_wait(job_id: str, batas_detik: int = 1800) -> dict:
    """Tunggu job selesai (polling pendek, aman untuk batas 100 detik proxy)."""
    f, info = _job(job_id)
    if info["status"] == "selesai" or "prompt_id" not in info:
        return {"job_id": job_id, "status": info["status"]}
    cf = _comfy()
    try:
        cf.tunggu(info["prompt_id"], batas_detik)
        info["status"] = "selesai"
    except Exception as e:
        info["status"] = "gagal"
        info["error"] = str(e)[:500]
    f.write_text(json.dumps(info), encoding="utf-8")
    return {"job_id": job_id, "status": info["status"], "error": info.get("error")}


def comfy_download(job_id: str, tujuan: str) -> dict:
    """Unduh hasil job ke folder/file tujuan (di PC)."""
    f, info = _job(job_id)
    ext = {"voxcpm_clone": ".wav", "upscale_esrgan": ".png"}.get(info["template"], ".mp4")
    tujuan_p = Path(tujuan)
    if tujuan_p.suffix == "":
        tujuan_p = tujuan_p / f"{job_id}{ext}"
    if "prompt_id" not in info:
        from . import media
        if ext == ".png":
            _png(tujuan_p, 432, 768)
        elif ext == ".wav":
            media.suara_contoh(tujuan_p, 2.0)
        else:
            media.video_contoh(tujuan_p, detik=float(info["params"].get("frames", 49)) / 16)
        return {"file": str(tujuan_p), "mock": True}
    cf = _comfy()
    berkas = cf.keluaran(cf.riwayat(info["prompt_id"]) or {})
    if not berkas:
        raise Tolak("Job belum punya keluaran.")
    hasil = [str(cf.unduh(b, tujuan_p if i == 0 else tujuan_p.with_name(f"{tujuan_p.stem}_{i}{tujuan_p.suffix}"))) for i, b in enumerate(berkas)]
    return {"file": hasil[0], "semua": hasil, "mock": False}
