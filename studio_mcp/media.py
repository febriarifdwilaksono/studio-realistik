"""Alat media lokal di CPU: FFmpeg, librosa, OpenCV, PySceneDetect, DINOv2.

FFmpeg diambil dari PATH, kalau tidak ada dari paket imageio-ffmpeg (sudah membawa ffmpeg.exe untuk Windows).
Semua fungsi mengembalikan dict biasa supaya mudah dibaca agen.
"""
import json
import math
import shutil
import subprocess
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from studio import config, db

LEBAR, TINGGI = 1080, 1920


class GagalMedia(ToolError):
    pass


def ffmpeg_exe() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:  # pragma: no cover
        raise GagalMedia("FFmpeg tidak ditemukan. Jalankan 'uv sync' (paket imageio-ffmpeg).") from e


def jalankan_ffmpeg(args: list) -> None:
    cmd = [ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", *map(str, args)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise GagalMedia(f"FFmpeg gagal: {r.stderr.strip()[-600:]}")


def _wajib_ada(path) -> Path:
    p = Path(path)
    if not p.exists():
        raise GagalMedia(f"File tidak ada: {p}")
    return p


def _siapkan(tujuan) -> Path:
    p = Path(tujuan)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def info_video(path) -> dict:
    import cv2
    cap = cv2.VideoCapture(str(_wajib_ada(path)))
    fps = cap.get(cv2.CAP_PROP_FPS) or 0
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    cap.release()
    return {"fps": round(fps, 3), "frame": n, "lebar": w, "tinggi": h, "durasi": round(n / fps, 3) if fps else 0}


# ---------------- contoh ----------------
def video_contoh(tujuan, detik: float = 3.0, lebar: int = 432, tinggi: int = 768, fps: int = 16) -> dict:
    p = _siapkan(tujuan)
    jalankan_ffmpeg(["-f", "lavfi", "-i", f"testsrc2=size={lebar}x{tinggi}:rate={fps}:duration={detik}",
                     "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", p])
    return {"file": str(p)}


def lagu_contoh(tujuan, bpm: float = 90, detik: float = 24) -> dict:
    """Klik metronom + nada (dibuat sendiri, bebas lisensi) untuk uji beat map."""
    import numpy as np
    import soundfile as sf
    sr = 22050
    t = np.arange(int(sr * detik)) / sr
    y = 0.15 * np.sin(2 * math.pi * 220 * t)
    jarak = 60.0 / bpm
    for i, mulai in enumerate(np.arange(0, detik, jarak)):
        a = int(mulai * sr)
        n = int(0.05 * sr)
        amp = 0.9 if i % 4 == 0 else 0.5
        y[a:a + n] += amp * np.sin(2 * math.pi * 1000 * t[:n]) * np.exp(-t[:n] * 60)
    p = _siapkan(tujuan)
    sf.write(str(p), y.astype("float32"), sr)
    return {"file": str(p), "bpm": bpm}


# ---------------- musik ----------------
def analisis_musik(path, bpm_perkiraan: float = 0) -> dict:
    import librosa
    import numpy as np
    y, sr = librosa.load(str(_wajib_ada(path)), sr=22050, mono=True)
    durasi = len(y) / sr
    onset = librosa.onset.onset_strength(y=y, sr=sr)
    kw = {"start_bpm": bpm_perkiraan} if bpm_perkiraan else {}
    tempo, beats = librosa.beat.beat_track(onset_envelope=onset, sr=sr, **kw)
    tempo = float(np.atleast_1d(tempo)[0])
    waktu = librosa.frames_to_time(beats, sr=sr)
    # downbeat: fase (0-3) dengan onset terkuat
    fase = 0
    if len(beats) >= 8:
        kuat = [onset[beats[i::4]].mean() for i in range(4)]
        fase = int(np.argmax(kuat))
    downbeat = waktu[fase::4]
    rms = librosa.feature.rms(y=y)[0]
    t_rms = librosa.frames_to_time(np.arange(len(rms)), sr=sr)
    puncak = sorted(np.argsort(rms)[-5:])
    energi = [{"detik": round(float(t_rms[i]), 2), "rms": round(float(rms[i]), 4)} for i in puncak]
    return {"bpm": round(tempo, 1), "durasi": round(durasi, 2),
            "ketukan": [round(float(x), 3) for x in waktu],
            "downbeat": [round(float(x), 3) for x in downbeat],
            "energi": energi}


def potong_musik(path, mulai: float, durasi: float, tujuan, fade: float = 0.5) -> dict:
    p = _siapkan(tujuan)
    akhir = max(0.0, durasi - fade)
    jalankan_ffmpeg(["-ss", mulai, "-t", durasi, "-i", _wajib_ada(path),
                     "-af", f"afade=t=in:st=0:d={fade},afade=t=out:st={akhir}:d={fade}", p])
    return {"file": str(p), "durasi": durasi}


# ---------------- QC ----------------
def ambil_frame(video, jumlah: int = 6, tujuan: str = "") -> dict:
    import cv2
    v = _wajib_ada(video)
    folder = Path(tujuan) if tujuan else v.parent / f"{v.stem}_frame"
    folder.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(v))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    if n <= 0:
        raise GagalMedia("Video kosong atau tidak terbaca.")
    jumlah = max(1, min(jumlah, n))
    idx = sorted({round(i * (n - 1) / max(1, jumlah - 1)) for i in range(jumlah)})
    hasil = []
    for i in idx:
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, fr = cap.read()
        if ok:
            f = folder / f"frame_{i:04d}.jpg"
            cv2.imwrite(str(f), fr)
            hasil.append(str(f))
    cap.release()
    return {"frame": hasil, "catatan": "Lihat file ini dengan alat Read untuk QC visual."}


def metrik_qc(video) -> dict:
    """Flicker (lonjakan kecerahan) + lonjakan gerak (optical flow) + potongan tak terduga."""
    import cv2
    import numpy as np
    cap = cv2.VideoCapture(str(_wajib_ada(video)))
    terang, gerak, prev = [], [], None
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(cv2.resize(fr, (180, 320)), cv2.COLOR_BGR2GRAY)
        terang.append(float(g.mean()))
        if prev is not None:
            flow = cv2.calcOpticalFlowFarneback(prev, g, None, 0.5, 3, 15, 3, 5, 1.2, 0)
            gerak.append(float(np.linalg.norm(flow, axis=2).mean()))
        prev = g
    cap.release()
    if len(terang) < 2:
        raise GagalMedia("Video terlalu pendek untuk QC.")
    d = np.abs(np.diff(terang))
    ambang_f = max(4.0, 3 * float(np.median(d)))
    flicker = [i + 1 for i, x in enumerate(d) if x > ambang_f]
    gm = np.array(gerak)
    ambang_g = max(1.0, 3 * float(np.median(gm))) if len(gm) else 0
    lonjak = [i + 1 for i, x in enumerate(gm) if x > ambang_g]
    potongan = []
    try:
        from scenedetect import detect, ContentDetector
        potongan = [s[0].get_frames() for s in detect(str(video), ContentDetector())][1:]
    except Exception:
        pass
    lulus = len(flicker) <= 1 and len(lonjak) <= 1 and not potongan
    return {"frame": len(terang), "flicker_frame": flicker, "lonjakan_gerak_frame": lonjak,
            "potongan_tak_terduga": potongan, "gerak_rata": round(float(gm.mean()), 3) if len(gm) else 0,
            "lulus": lulus}


_DINO = {}


def skor_identitas(gambar, sheet) -> dict:
    """Kemiripan karakter vs sheet pakai DINOv2 small (Apache-2.0) di CPU. 0..1, makin tinggi makin mirip."""
    try:
        import torch
        from PIL import Image
        from transformers import AutoImageProcessor, AutoModel
    except ImportError:
        raise GagalMedia("DINOv2 belum terpasang. Jalankan: uv sync --group dinov2")
    if not _DINO:
        _DINO["proc"] = AutoImageProcessor.from_pretrained("facebook/dinov2-small")
        _DINO["model"] = AutoModel.from_pretrained("facebook/dinov2-small").eval()

    def emb(p):
        img = Image.open(_wajib_ada(p)).convert("RGB")
        with torch.no_grad():
            out = _DINO["model"](**_DINO["proc"](images=img, return_tensors="pt"))
        v = out.last_hidden_state[:, 0]
        return torch.nn.functional.normalize(v, dim=-1)

    skor = float((emb(gambar) * emb(sheet)).sum())
    return {"skor": round(skor, 4), "lulus": skor >= 0.6, "ambang": 0.6, "model": "facebook/dinov2-small"}


def cek_loop(video) -> dict:
    """Bandingkan frame pertama & terakhir: makin mirip, makin mulus saat diulang."""
    import cv2
    import numpy as np
    cap = cv2.VideoCapture(str(_wajib_ada(video)))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    ok1, a = cap.read()
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, n - 1))
    ok2, b = cap.read()
    cap.release()
    if not (ok1 and ok2):
        raise GagalMedia("Tidak bisa membaca frame awal/akhir.")
    a = cv2.resize(a, (180, 320)).astype("float32")
    b = cv2.resize(b, (180, 320)).astype("float32")
    selisih = float(np.abs(a - b).mean()) / 255
    ha = cv2.calcHist([a.astype("uint8")], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3)
    hb = cv2.calcHist([b.astype("uint8")], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3)
    korelasi = float(cv2.compareHist(ha, hb, cv2.HISTCMP_CORREL))
    return {"selisih": round(selisih, 4), "korelasi_warna": round(korelasi, 4), "lulus": selisih < 0.12 and korelasi > 0.8}


# ---------------- edit ----------------
def potong_video(video, mulai: float, durasi: float, tujuan) -> dict:
    p = _siapkan(tujuan)
    jalankan_ffmpeg(["-ss", mulai, "-i", _wajib_ada(video), "-t", durasi, "-an",
                     "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", p])
    return {"file": str(p), "durasi": durasi}


def sambung(klip: list, tujuan, lut: str = "", grain: float = 0.0, fps: int = 30) -> dict:
    if not klip:
        raise GagalMedia("Daftar klip kosong.")
    p = _siapkan(tujuan)
    args = []
    for k in klip:
        args += ["-i", _wajib_ada(k)]
    norm = "".join(f"[{i}:v]scale={LEBAR}:{TINGGI}:force_original_aspect_ratio=increase,crop={LEBAR}:{TINGGI},fps={fps},setsar=1,format=yuv420p[v{i}];" for i in range(len(klip)))
    rantai = f"{''.join(f'[v{i}]' for i in range(len(klip)))}concat=n={len(klip)}:v=1:a=0"
    if lut:
        rantai += f",lut3d=file='{Path(_wajib_ada(lut)).as_posix().replace(':', chr(92) + ':')}'"
    if grain > 0:
        rantai += f",noise=alls={int(grain)}:allf=t"
    jalankan_ffmpeg([*args, "-filter_complex", norm + rantai + "[out]", "-map", "[out]",
                     "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", p])
    return {"file": str(p), **info_video(p)}


def campur_audio(video, musik, tujuan, lufs: float = -14.0) -> dict:
    p = _siapkan(tujuan)
    jalankan_ffmpeg(["-i", _wajib_ada(video), "-i", _wajib_ada(musik), "-map", "0:v", "-map", "1:a",
                     "-af", f"loudnorm=I={lufs}:TP=-1.0:LRA=11", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                     "-ar", "48000", "-shortest", p])
    return {"file": str(p), "lufs_target": lufs}


def _kartu_shot(teks: str, tujuan: Path, lebar=540, tinggi=960) -> Path:
    import cv2
    import numpy as np
    img = np.full((tinggi, lebar, 3), (40, 34, 30), dtype="uint8")
    y = 120
    for baris in teks.split("\n"):
        kata, buf = baris.split(), ""
        for k in kata:
            if len(buf) + len(k) > 26:
                cv2.putText(img, buf, (30, y), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (230, 230, 230), 2, cv2.LINE_AA)
                y, buf = y + 42, ""
            buf += k + " "
        cv2.putText(img, buf, (30, y), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (230, 230, 230), 2, cv2.LINE_AA)
        y += 60
    cv2.imwrite(str(tujuan), img)
    return tujuan


def bangun_animatic(episode_id: int, musik: str = "") -> dict:
    """Gambar kasar per shot (keyframe awal kalau ada, kalau tidak kartu teks) + lagu, resolusi rendah."""
    from .alat import folder_episode, _con
    c = _con()
    e = c.execute("SELECT * FROM episodes WHERE id=?", (episode_id,)).fetchone()
    shots = c.execute("SELECT * FROM shots WHERE episode_id=? ORDER BY urutan", (episode_id,)).fetchall()
    c.close()
    if not e or not shots:
        raise GagalMedia("Episode belum punya shot list.")
    folder = folder_episode(episode_id) / "animatic"
    folder.mkdir(parents=True, exist_ok=True)
    klip = []
    for s in shots:
        gambar = s["keyframe_awal"]
        if not gambar or not Path(gambar).exists():
            gambar = str(_kartu_shot(f"Shot {s['urutan']} ({s['durasi_detik']} dtk)\n{s['jenis'] or ''}\n{s['blocking'] or ''}\n{s['pose_awal'] or ''} -> {s['pose_akhir'] or ''}",
                                     folder / f"kartu_{s['urutan']:02d}.png"))
        out = folder / f"shot_{s['urutan']:02d}.mp4"
        dur = float(s["durasi_detik"] or 2)
        jalankan_ffmpeg(["-loop", "1", "-i", gambar, "-t", dur,
                         "-vf", "scale=540:960:force_original_aspect_ratio=increase,crop=540:960,fps=30,format=yuv420p",
                         "-c:v", "libx264", "-preset", "ultrafast", out])
        klip.append(out)
    daftar = folder / "daftar.txt"
    daftar.write_text("".join(f"file '{k.as_posix()}'\n" for k in klip), encoding="utf-8")
    tanpa_suara = folder / "animatic_bisu.mp4"
    jalankan_ffmpeg(["-f", "concat", "-safe", "0", "-i", daftar, "-c", "copy", tanpa_suara])
    hasil = folder_episode(episode_id) / "animatic.mp4"
    if not musik and e["musik_id"]:
        c = _con()
        m = c.execute("SELECT file FROM library WHERE id=?", (e["musik_id"],)).fetchone()
        c.close()
        musik = (m["file"] if m and m["file"] else "") or ""
    if musik and Path(musik).exists():
        jalankan_ffmpeg(["-i", tanpa_suara, "-i", musik, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                         "-c:a", "aac", "-shortest", hasil])
    else:
        shutil.copy(tanpa_suara, hasil)
    c = _con()
    c.execute("UPDATE episodes SET animatic_path=?, updated_at=? WHERE id=?", (str(hasil), db.sekarang(), episode_id))
    c.commit()
    c.close()
    return {"file": str(hasil), "shot": len(klip), "dengan_musik": bool(musik and Path(musik).exists()), **info_video(hasil)}
