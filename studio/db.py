"""SQLite = sumber kebenaran tunggal. Dipakai bersama dashboard dan studio-mcp."""
import json
import sqlite3
from datetime import datetime, timezone

from . import config

FASE = [
    (0, "Ide"),
    (1, "Cerita"),
    (2, "Musik"),
    (3, "Produksi"),
    (4, "Keyframe"),
    (5, "Animasi"),
    (6, "Pasca"),
    (7, "Upload"),
]
NAMA_FASE = dict(FASE)

GERBANG = {
    "G1": ("Kunci cerita", "manusia"),
    "G2": ("Kunci animatic", "manusia"),
    "G3": ("QC keyframe", "otomatis"),
    "G4": ("QC video", "otomatis"),
    "G5": ("QC akhir", "manusia"),
}

KATEGORI_PUSTAKA = ["karakter", "lokasi", "baju", "properti", "gerakan", "musik"]

JENIS_CACAT = [
    "jari", "wajah berubah", "baju berubah", "gerak patah", "flicker",
    "kecepatan salah", "benda muncul/hilang", "tubuh menembus benda",
    "arah layar terbalik", "potongan tidak pas ketukan",
]

PENGATURAN_BAWAAN = {
    "gpu_default": "RTX 4090 24 GB",
    "harga_per_jam": "0.69",
    "kurs_usd": "16500",
    "batas_harian_usd": "5",
    "batas_bulanan_usd": "50",
    "auto_stop_menit": "15",
    "mode_jalankan": "salin",   # salin | claude-p
    "folder_episode": "",
    "pod_status": "mati",       # mati | nyala
    "pod_idle_menit": "0",
    "runpod_cloud": "SECURE",        # network volume hanya ada di Secure Cloud
    "runpod_volume_id": "",
    "runpod_data_center": "",
    "pod_id": "",
    "maks_jam_sesi": "4",
    "izin_pod_sampai": "",
}

SKEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS episodes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  judul TEXT NOT NULL,
  tema TEXT,
  logline TEXT,
  skor_rubrik TEXT,              -- JSON {kriteria: poin}
  beat_sheet TEXT,               -- JSON [{babak, mulai, selesai, isi}]
  kurva_emosi TEXT,              -- JSON [angka 0-10]
  beat_map TEXT,                 -- JSON {bpm, ketukan:[detik]}
  musik_id INTEGER REFERENCES library(id),
  fase INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'berjalan',  -- berjalan | menunggu | selesai | ditandai
  animatic_path TEXT,
  final_path TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  selesai_at TEXT
);
CREATE TABLE IF NOT EXISTS shots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  episode_id INTEGER NOT NULL REFERENCES episodes(id) ON DELETE CASCADE,
  urutan INTEGER NOT NULL,
  durasi_ketukan INTEGER,
  durasi_detik REAL,
  jenis TEXT,
  blocking TEXT,
  pose_awal TEXT,
  pose_akhir TEXT,
  gerak_kamera TEXT,
  prompt TEXT,
  keyframe_awal TEXT,
  keyframe_akhir TEXT,
  klip TEXT,
  seed INTEGER,
  status TEXT DEFAULT 'rencana',
  UNIQUE(episode_id, urutan)
);
CREATE TABLE IF NOT EXISTS assets (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  episode_id INTEGER REFERENCES episodes(id) ON DELETE CASCADE,
  shot_id INTEGER REFERENCES shots(id) ON DELETE CASCADE,
  jenis TEXT NOT NULL,
  path TEXT NOT NULL,
  meta TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS gates (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  episode_id INTEGER NOT NULL REFERENCES episodes(id) ON DELETE CASCADE,
  gate TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'menunggu',  -- menunggu | disetujui | ditolak | lulus | gagal
  ringkasan TEXT,
  file_preview TEXT,
  catatan TEXT,
  percobaan INTEGER DEFAULT 1,
  created_at TEXT NOT NULL,
  decided_at TEXT
);
CREATE TABLE IF NOT EXISTS library (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kategori TEXT NOT NULL,
  nama TEXT NOT NULL,
  data TEXT,                     -- JSON bebas per kategori
  file TEXT,
  lisensi TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS qc_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  episode_id INTEGER REFERENCES episodes(id) ON DELETE CASCADE,
  shot_id INTEGER REFERENCES shots(id) ON DELETE CASCADE,
  jenis TEXT NOT NULL,           -- gambar | video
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
  episode_id INTEGER REFERENCES episodes(id),
  catatan TEXT
);
CREATE TABLE IF NOT EXISTS defects (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  episode_id INTEGER REFERENCES episodes(id) ON DELETE CASCADE,
  shot_id INTEGER REFERENCES shots(id) ON DELETE SET NULL,
  jenis TEXT NOT NULL,
  deskripsi TEXT,
  perbaikan TEXT,
  usulan_sop TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS activity (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  episode_id INTEGER REFERENCES episodes(id) ON DELETE CASCADE,
  agen TEXT,
  pesan TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_activity_waktu ON activity(created_at);
CREATE INDEX IF NOT EXISTS idx_gates_status ON gates(status);
"""


def sekarang() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path=None) -> sqlite3.Connection:
    path = path or config.DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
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


def aktivitas(con, pesan: str, agen: str = "dashboard", episode_id=None) -> None:
    con.execute(
        "INSERT INTO activity(episode_id, agen, pesan, created_at) VALUES (?,?,?,?)",
        (episode_id, agen, pesan, sekarang()),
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
