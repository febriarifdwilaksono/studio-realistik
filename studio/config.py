"""Konfigurasi: path dan nilai dari .env. Dibaca saat modul dimuat."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = Path(os.environ.get("STUDIO_ENV_FILE", ROOT / ".env"))


def baca_env(path: Path = None) -> dict:
    path = path or ENV_FILE
    hasil = {}
    if path.exists():
        for baris in path.read_text(encoding="utf-8").splitlines():
            baris = baris.strip()
            if not baris or baris.startswith("#") or "=" not in baris:
                continue
            k, v = baris.split("=", 1)
            hasil[k.strip()] = v.strip()
    return hasil


def tulis_env(kunci: str, nilai: str, path: Path = None) -> None:
    """Ubah/ tambah satu kunci di .env tanpa mengganggu baris lain."""
    path = path or ENV_FILE
    baris = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    ketemu = False
    for i, b in enumerate(baris):
        if b.split("=", 1)[0].strip() == kunci:
            baris[i] = f"{kunci}={nilai}"
            ketemu = True
    if not ketemu:
        baris.append(f"{kunci}={nilai}")
    path.write_text("\n".join(baris) + "\n", encoding="utf-8")


def env(kunci: str, bawaan: str = "") -> str:
    return os.environ.get(kunci) or baca_env().get(kunci) or bawaan


DATA_DIR = Path(env("STUDIO_DATA") or ROOT / "data")
DB_PATH = DATA_DIR / "studio.db"


def samarkan(rahasia: str) -> str:
    """Tampilkan rahasia tersamar: hanya 4 karakter terakhir."""
    if not rahasia:
        return ""
    if len(rahasia) <= 8:
        return "****"
    return "****" + rahasia[-4:]
