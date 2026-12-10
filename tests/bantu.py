"""Pembantu tes: project siap produksi (tokoh berfoto + suara bersampel, keduanya berizin)."""
from studio import config, db
from studio_mcp import alat, media

KALIMAT = "aku pernah gagal total dan rasanya dunia berhenti tapi ternyata dari situ aku belajar bangkit pelan pelan"


def project_siap(nama="Uji", durasi=20, platform=("youtube", "shorts", "tiktok", "reels")):
    import json
    c = db.connect(); db.init(c)
    folder = config.DATA_DIR / "uji"
    foto = alat._png(folder / "foto.png", 64, 96)
    sampel = media.suara_contoh(folder / "sampel.wav", 3.0)["file"]
    t = db.sekarang()
    tid = c.execute("INSERT INTO tokoh(nama,foto,deskripsi,izin,created_at) VALUES (?,?,?,1,?)", ("Tokoh uji", str(foto), "a man", t)).lastrowid
    sid = c.execute("INSERT INTO suara(nama,sampel,transkrip,izin,created_at) VALUES (?,?,?,1,?)", ("Suara uji", sampel, "halo", t)).lastrowid
    pid = c.execute("INSERT INTO projects(nama,niche,pilar,tokoh_id,suara_id,durasi_detik,platform,created_at) VALUES (?,?,?,?,?,?,?,?)",
                    (nama, "resilience", "[]", tid, sid, durasi, json.dumps(list(platform)), t)).lastrowid
    c.commit(); c.close()
    return pid


def naskah(kata_total: int, per_segmen: int = 18):
    kata = (KALIMAT.split() * 200)[:kata_total]
    seg, i, n = [], 0, 0
    while i < len(kata):
        seg.append({"teks": " ".join(kata[i:i + per_segmen]), "ekspresi": "hangat", "bingkai": "dekat" if n % 2 else "medium"})
        i += per_segmen; n += 1
    return seg


def setujui(video_id, gate):
    c = db.connect()
    c.execute("UPDATE gates SET status='disetujui', decided_at=? WHERE video_id=? AND gate=? AND status='menunggu'", (db.sekarang(), video_id, gate))
    c.commit(); c.close()
