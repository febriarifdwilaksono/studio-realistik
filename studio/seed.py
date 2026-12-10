"""Isi awal: project pertama (talking head, niche resilience) dengan tokoh & suara kosong.

Tidak ada video palsu. Foto tokoh, sampel suara, dan izin diisi Bi sendiri di dashboard.
"""
import json

from . import db

PILAR_RESILIENCE = [
    "Bangkit setelah gagal",
    "Mental tangguh saat tekanan",
    "Kebiasaan kecil yang menguatkan",
    "Kisah nyata orang yang bangkit",
    "Cara berpikir yang menguatkan",
]


def isi(con, paksa: bool = False) -> bool:
    """Isi project pertama kalau database masih kosong. Kembalikan True kalau mengisi."""
    if not paksa and con.execute("SELECT COUNT(*) FROM projects").fetchone()[0]:
        return False
    t = db.sekarang()
    tid = con.execute("INSERT INTO tokoh(nama,deskripsi,izin,created_at) VALUES (?,?,0,?)",
                      ("Tokoh utama (isi nama)", "a man in a plain dark shirt, sitting in a tidy home office, soft window light", t)).lastrowid
    sid = con.execute("INSERT INTO suara(nama,izin,created_at) VALUES (?,0,?)", ("Suara asli tokoh utama", t)).lastrowid
    pid = con.execute(
        "INSERT INTO projects(nama,niche,pilar,gaya,bahasa,tokoh_id,suara_id,durasi_detik,platform,caption,aktif,created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,1,1,?)",
        ("Resilience", "resilience: bangkit, tangguh, dan tumbuh dari masa sulit", json.dumps(PILAR_RESILIENCE, ensure_ascii=False),
         "hangat, jujur, seperti kakak yang pernah jatuh lalu bangkit; bahasa Indonesia lisan; tanpa menggurui",
         "id", tid, sid, 60, json.dumps(["youtube", "shorts", "tiktok", "reels"]), t)).lastrowid
    db.set_setting(con, "project_aktif", str(pid))
    con.commit()
    return True
