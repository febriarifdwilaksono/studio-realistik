"""Alat media lokal di CPU: FFmpeg, librosa, OpenCV, DINOv2 (opsional).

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

SR = 48000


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


# ---------------- suara ----------------
def durasi_audio(path) -> float:
    import soundfile as sf
    return round(float(sf.info(str(_wajib_ada(path))).duration), 3)


def suara_contoh(tujuan, detik: float = 3.0, nada: float = 140.0) -> dict:
    """Audio mirip ucapan (nada naik turun + jeda) untuk mode mock. Bukan suara manusia."""
    import numpy as np
    import soundfile as sf
    p = _siapkan(tujuan)
    t = np.arange(int(SR * detik)) / SR
    f0 = nada * (1 + 0.15 * np.sin(2 * math.pi * 0.7 * t))
    gelombang = 0.3 * np.sin(2 * math.pi * np.cumsum(f0) / SR)
    suku = (np.sin(2 * math.pi * 3.5 * t) > -0.3).astype("float32")  # ritme suku kata
    sf.write(str(p), (gelombang * suku).astype("float32"), SR)
    return {"file": str(p), "durasi": round(detik, 3)}


def _sidik_suara(path):
    import librosa
    import numpy as np
    y, sr = librosa.load(str(_wajib_ada(path)), sr=16000, mono=True)
    if len(y) < sr // 2:
        raise GagalMedia(f"Audio terlalu pendek untuk dinilai: {path}")
    m = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=20)
    return np.concatenate([m.mean(axis=1), m.std(axis=1)])


def kemiripan_suara(hasil, sampel_asli) -> dict:
    """Skor kasar 0..1 (MFCC) suara hasil vs rekaman asli. Penyaring cepat, bukan pengenal pembicara.

    Untuk penilaian akhir tetap dengarkan sendiri; G2 juga memakai telinga agen (cek salah ucap, robot)."""
    import numpy as np
    a, b = _sidik_suara(hasil), _sidik_suara(sampel_asli)
    a, b = a - a.mean(), b - b.mean()
    skor = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))
    skor = round((skor + 1) / 2, 4)
    return {"skor": skor, "ambang": 0.85, "lulus": skor >= 0.85, "metode": "mfcc (kasar)"}


def gabung_audio(daftar: list, tujuan, jeda: float = 0.15) -> dict:
    """Sambung audio per segmen jadi satu narasi (jeda pendek antar segmen), 48 kHz mono."""
    import numpy as np
    import soundfile as sf
    import librosa
    p = _siapkan(tujuan)
    potong, titik, t = [], [], 0.0
    sunyi = np.zeros(int(SR * jeda), dtype="float32")
    for i, f in enumerate(daftar):
        y, _ = librosa.load(str(_wajib_ada(f)), sr=SR, mono=True)
        titik.append(round(t, 3))
        potong.append(y.astype("float32"))
        t += len(y) / SR
        if i < len(daftar) - 1:
            potong.append(sunyi)
            t += jeda
    sf.write(str(p), np.concatenate(potong) if potong else sunyi, SR)
    return {"file": str(p), "durasi": round(t, 3), "mulai_segmen": titik}


# ---------------- caption ----------------
def timing_kata(segmen: list, jeda: float = 0.15) -> list:
    """segmen = [{teks, detik}] -> [(mulai, selesai, kata)]. Waktu dibagi sebanding panjang huruf tiap kata."""
    hasil, t = [], 0.0
    for i, s in enumerate(segmen):
        kata = s["teks"].split()
        dur = float(s.get("detik") or 0)
        bobot = [len(k) + 2 for k in kata]
        total = sum(bobot) or 1
        mulai = t
        for k, b in zip(kata, bobot):
            d = dur * b / total
            hasil.append((round(mulai, 3), round(mulai + d, 3), k))
            mulai += d
        t += dur + (jeda if i < len(segmen) - 1 else 0)
    return hasil


def _jam(d: float, ass=False) -> str:
    j, s = divmod(d, 3600)
    m, s = divmod(s, 60)
    if ass:
        return f"{int(j)}:{int(m):02d}:{s:05.2f}"
    return f"{int(j):02d}:{int(m):02d}:{int(s):02d},{int(round((s % 1) * 1000)) % 1000:03d}"


def _kelompok(kata: list, per: int):
    for i in range(0, len(kata), per):
        g = kata[i:i + per]
        yield g[0][0], g[-1][1], g


def tulis_srt(kata: list, tujuan, per_baris: int = 7) -> str:
    p = _siapkan(tujuan)
    baris = [f"{i}\n{_jam(a)} --> {_jam(b)}\n{' '.join(k[2] for k in g)}\n"
             for i, (a, b, g) in enumerate(_kelompok(kata, per_baris), 1)]
    p.write_text("\n".join(baris), encoding="utf-8")
    return str(p)


def tulis_ass(kata: list, tujuan, w: int, h: int, per_baris: int = 3) -> str:
    """Caption gaya short: 3 kata sekali muncul, kata yang sedang diucapkan disorot kuning."""
    p = _siapkan(tujuan)
    vertikal = h > w
    ukuran = int(h * (0.045 if vertikal else 0.06))
    margin = int(h * (0.28 if vertikal else 0.08))
    kepala = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: %d\nPlayResY: %d\nWrapStyle: 0\n\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding\n"
        "Style: Utama,Arial,%d,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,%d,2,2,60,60,%d,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    ) % (w, h, ukuran, max(3, ukuran // 12), margin)
    baris = []
    for _, _, g in _kelompok(kata, per_baris):
        for j, (a, b, _k) in enumerate(g):
            teks = " ".join(("{\\c&H00E5FF&}" + x[2].upper() + "{\\c&HFFFFFF&}") if j == n else x[2].upper() for n, x in enumerate(g))
            baris.append(f"Dialogue: 0,{_jam(a, True)},{_jam(b, True)},Utama,,0,0,0,,{teks}")
    p.write_text(kepala + "\n".join(baris) + "\n", encoding="utf-8")
    return str(p)


# ---------------- rakit & ekspor ----------------
def _jalur_filter(path) -> str:
    return "'" + Path(path).resolve().as_posix().replace(":", "\\:") + "'"


def rakit_master(klip: list, audio, tujuan, w: int, h: int, fps: int = 30, lufs: float = -14.0, jeda: float = 0.15) -> dict:
    """klip = [{file, bingkai}] berurutan. Bingkai 'dekat' = punch-in 115% (menutupi sambungan antar klip).

    Suara diambil dari narasi utuh (audio), bukan dari klip, supaya tidak ada suara dobel atau terpotong."""
    if not klip:
        raise GagalMedia("Belum ada klip wajah.")
    p = _siapkan(tujuan)
    args, rantai = [], []
    for i, k in enumerate(klip):
        args += ["-i", _wajib_ada(k["file"])]
        zoom = 1.15 if k.get("bingkai") == "dekat" else 1.0
        sw, sh = int(w * zoom) // 2 * 2, int(h * zoom) // 2 * 2
        rantai.append(f"[{i}:v]scale={sw}:{sh}:force_original_aspect_ratio=increase:flags=lanczos,"
                      f"crop={w}:{h}:(iw-{w})/2:(ih-{h})/3,fps={fps},setsar=1,format=yuv420p[v{i}]")
        if k.get("detik"):
            rantai[-1] = rantai[-1].replace(f"[v{i}]", f",tpad=stop_mode=clone:stop_duration={float(k['detik']) + jeda:.3f},trim=duration={float(k['detik']) + jeda:.3f}[v{i}]")
    n = len(klip)
    args += ["-i", _wajib_ada(audio)]
    fc = ";".join(rantai) + ";" + "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[vout]"
    jalankan_ffmpeg([*args, "-filter_complex", fc, "-map", "[vout]", "-map", f"{n}:a",
                     "-af", f"loudnorm=I={lufs}:TP=-1.0:LRA=11", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                     "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", p])
    return {"file": str(p), **info_video(p)}


def ekspor(master, tujuan, w: int, h: int, ass: str = "", maks_detik: float = 0) -> dict:
    """Ubah master ke ukuran platform dan bakar caption. Kalau caption gagal dibakar, video tetap dibuat."""
    p = _siapkan(tujuan)
    durasi = info_video(master)["durasi"]
    if maks_detik and durasi > maks_detik:
        raise GagalMedia(f"Durasi {durasi:.0f} dtk melebihi batas platform {maks_detik:.0f} dtk. Perpendek naskah atau pilih platform lain.")
    dasar = f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}:(iw-{w})/2:(ih-{h})/3,setsar=1"
    umum = ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", p]
    terbakar = False
    if ass and Path(ass).exists():
        try:
            jalankan_ffmpeg(["-i", _wajib_ada(master), "-vf", f"{dasar},ass={_jalur_filter(ass)}", *umum])
            terbakar = True
        except GagalMedia:
            terbakar = False
    if not terbakar:
        jalankan_ffmpeg(["-i", _wajib_ada(master), "-vf", dasar, *umum])
    return {"file": str(p), "caption_terbakar": terbakar, **info_video(p)}
