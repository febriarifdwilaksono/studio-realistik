"""SQLite = sumber kebenaran tunggal. Dipakai bersama dashboard dan studio-mcp.

Studio Video Realistik: video talking head dengan tokoh orang asli dan suara kloning.
Satu project = satu kanal/niche (tokoh, suara, durasi, platform sendiri). Satu video = satu tayangan.
"""
import json
import sqlite3
from datetime import datetime, timezone

from . import config

FASE = [
    (0, "Ide"),
    (1, "Naskah"),
    (2, "Suara"),
    (3, "Video wajah"),
    (4, "Edit & caption"),
    (5, "Ekspor"),
    (6, "Tayang"),
]
NAMA_FASE = dict(FASE)

GERBANG = {
    "G1": ("Setujui naskah", "manusia"),
    "G2": ("QC suara (mirip suara asli)", "otomatis"),
    "G3": ("QC wajah & gerak bibir", "otomatis"),
    "G4": ("Setujui video akhir", "manusia"),
}

# Ukuran ekspor. Batas durasi = batas unggah platform per Des 2026 (cek ulang kalau platform berubah).
PLATFORM = {
    "youtube": {"nama": "YouTube (horizontal)", "w": 1920, "h": 1080, "maks_detik": 0},
    "shorts": {"nama": "YouTube Shorts", "w": 1080, "h": 1920, "maks_detik": 180},
    "tiktok": {"nama": "TikTok", "w": 1080, "h": 1920, "maks_detik": 600},
    "reels": {"nama": "Instagram Reels", "w": 1080, "h": 1920, "maks_detik": 180},
}

JENIS_CACAT = [
    "bibir tidak sinkron", "wajah berubah", "suara berubah", "suara robot/artefak",
    "salah ucap", "mata/kedip aneh", "mulut/gigi rusak", "tangan rusak", "flicker",
    "sambungan terlihat", "caption salah", "naskah lemah",
]

KATA_PER_DETIK = 2.3  # tempo bicara bahasa Indonesia yang nyaman (~140 kata/menit)

PENGATURAN_BAWAAN = {
    "gpu_default": "RTX 4090 24 GB",
    "harga_per_jam": "0.69",
    "kurs_usd": "16500",
    "batas_harian_usd": "5",
    "batas_bulanan_usd": "50",
    "auto_stop_menit": "15",
    "mode_jalankan": "salin",   # salin | claude-p
    "folder_video": "",
    "pod_status": "mati",       # mati | nyala
    "pod_idle_menit": "0",
    "runpod_cloud": "SECURE",   # network volume hanya ada di Secure Cloud
    "runpod_volume_id": "",
    "runpod_data_center": "",
    "pod_id": "",
    "maks_jam_sesi": "4",
    "izin_pod_sampai": "",
    "project_aktif": "",
}

SKEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS tokoh (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nama TEXT NOT NULL,
  foto TEXT,                     -- foto wajah jelas, menghadap kamera
  video_ref TEXT,                -- opsional: video asli untuk gaya gerak
  deskripsi TEXT,                -- penampilan, baju, latar (untuk prompt)
  izin INTEGER NOT NULL DEFAULT 0,  -- orang asli WAJIB memberi izin wajahnya dipakai
  catatan_izin TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS suara (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nama TEXT NOT NULL,
  sampel TEXT,                   -- rekaman suara asli 10-30 detik, bersih
  transkrip TEXT,                -- teks persis dari sampel (mode kloning paling mirip)
  izin INTEGER NOT NULL DEFAULT 0,
  model TEXT NOT NULL DEFAULT 'VoxCPM2',
  seed INTEGER DEFAULT 42,
  cfg REAL DEFAULT 2.0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS projects (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nama TEXT NOT NULL,
  niche TEXT NOT NULL,
  pilar TEXT,                    -- JSON [pilar konten]
  gaya TEXT,                     -- gaya bicara & sudut pandang
  bahasa TEXT NOT NULL DEFAULT 'id',
  tokoh_id INTEGER REFERENCES tokoh(id),
  suara_id INTEGER REFERENCES suara(id),
  durasi_detik INTEGER NOT NULL DEFAULT 60,
  platform TEXT NOT NULL DEFAULT '["youtube","shorts","tiktok","reels"]',
  caption INTEGER NOT NULL DEFAULT 1,
  aktif INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS videos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  judul TEXT NOT NULL,
  topik TEXT,
  hook TEXT,
  naskah TEXT,
  durasi_detik INTEGER NOT NULL DEFAULT 60,
  fase INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'berjalan',  -- berjalan | menunggu | selesai | ditandai
  audio_path TEXT,
  master_path TEXT,
  caption_path TEXT,
  ekspor TEXT,                   -- JSON {platform: path}
  publikasi TEXT,                -- JSON {platform: {judul, deskripsi, tagar}}
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  selesai_at TEXT
);
CREATE TABLE IF NOT EXISTS segmen (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  video_id INTEGER NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
  urutan INTEGER NOT NULL,
  teks TEXT NOT NULL,
  ekspresi TEXT,                 -- tenang, hangat, tegas, ...
  bingkai TEXT DEFAULT 'medium', -- medium | dekat (punch-in menutupi sambungan)
  audio TEXT,
  detik REAL,
  klip TEXT,
  seed INTEGER,
  status TEXT DEFAULT 'rencana',
  UNIQUE(video_id, urutan)
);
CREATE TABLE IF NOT EXISTS assets (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  video_id INTEGER REFERENCES videos(id) ON DELETE CASCADE,
  segmen_id INTEGER REFERENCES segmen(id) ON DELETE CASCADE,
  jenis TEXT NOT NULL,
  path TEXT NOT NULL,
  meta TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS gates (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  video_id INTEGER NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
  gate TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'menunggu',  -- menunggu | disetujui | ditolak | lulus | gagal
  ringkasan TEXT,
  file_preview TEXT,
  catatan TEXT,
  percobaan INTEGER DEFAULT 1,
  created_at TEXT NOT NULL,
  decided_at TEXT
);
CREATE TABLE IF NOT EXISTS qc_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  video_id INTEGER REFERENCES videos(id) ON DELETE CASCADE,
  segmen_id INTEGER REFERENCES segmen(id) ON DELETE CASCADE,
  jenis TEXT NOT NULL,           -- suara | wajah | sinkron | akhir
  skor REAL,
  lulus INTEGER,
  seed INTEGER,
  catatan TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pod_sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  pod_id TEXT,
  gpu TEXT,
  harga_per_jam REAL,
  mulai TEXT NOT NULL,
  selesai TEXT,
  biaya REAL DEFAULT 0,
  video_id INTEGER REFERENCES videos(id),
  catatan TEXT
);
CREATE TABLE IF NOT EXISTS defects (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  video_id INTEGER REFERENCES videos(id) ON DELETE CASCADE,
  segmen_id INTEGER REFERENCES segmen(id) ON DELETE SET NULL,
  jenis TEXT NOT NULL,
  deskripsi TEXT,
  perbaikan TEXT,
  usulan_sop TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS activity (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  video_id INTEGER REFERENCES videos(id) ON DELETE CASCADE,
  agen TEXT,
  pesan TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_activity_waktu ON activity(created_at);
CREATE INDEX IF NOT EXISTS idx_gates_status ON gates(status);
CREATE INDEX IF NOT EXISTS idx_videos_project ON videos(project_id);
"""


def sekarang() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


_SUDAH_DICEK: set = set()


def _sisihkan_db_lama(path) -> None:
    """Database versi studio animasi (tabel episodes) tidak cocok: disimpan dengan nama lain, tidak dihapus."""
    if path in _SUDAH_DICEK:
        return
    _SUDAH_DICEK.add(path)
    if not path.exists():
        return
    c = sqlite3.connect(path, timeout=10)
    try:
        lama = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='episodes'").fetchone()
    finally:
        c.close()
    if lama:
        tujuan = path.with_name(f"{path.stem}-animasi-lama-{datetime.now():%Y%m%d%H%M%S}{path.suffix}")
        path.rename(tujuan)
        for ekor in ("-wal", "-shm"):
            f = path.with_name(path.name + ekor)
            if f.exists():
                f.rename(tujuan.with_name(tujuan.name + ekor))


def connect(path=None) -> sqlite3.Connection:
    path = path or config.DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    _sisihkan_db_lama(path)
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    return con


def init(con: sqlite3.Connection) -> None:
    con.executescript(SKEMA)
    for k, v in PENGATURAN_BAWAAN.items():
        con.execute("INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)", (k, v))
    con.commit()


def setting(con, kunci: str) -> str:
    r = con.execute("SELECT value FROM settings WHERE key=?", (kunci,)).fetchone()
    return r["value"] if r else PENGATURAN_BAWAAN.get(kunci, "")


def set_setting(con, kunci: str, nilai: str) -> None:
    con.execute(
        "INSERT INTO settings(key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (kunci, str(nilai)),
    )
    con.commit()


def aktivitas(con, pesan: str, agen: str = "dashboard", video_id=None) -> None:
    con.execute(
        "INSERT INTO activity(video_id, agen, pesan, created_at) VALUES (?,?,?,?)",
        (video_id, agen, pesan, sekarang()),
    )
    con.commit()


def js(teks, bawaan=None):
    """Baca kolom JSON dengan aman."""
    if not teks:
        return bawaan
    try:
        return json.loads(teks)
    except (ValueError, TypeError):
        return bawaan


def target_kata(durasi_detik: float) -> int:
    return int(round(durasi_detik * KATA_PER_DETIK))
