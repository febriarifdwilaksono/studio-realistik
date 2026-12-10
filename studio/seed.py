"""Data contoh supaya semua halaman dashboard bisa dilihat (M1)."""
import json
from datetime import datetime, timedelta, timezone

from . import db


def _t(hari=0, jam=0, menit=0):
    t = datetime.now(timezone.utc) - timedelta(days=hari, hours=jam, minutes=menit)
    return t.isoformat(timespec="seconds")


BEAT = [
    {"babak": "Hook", "mulai": 0.0, "selesai": 1.5, "isi": "Kakek menatap kursi kosong di teras, cangkir kedua masih terisi."},
    {"babak": "Bukti 1", "mulai": 1.5, "selesai": 5.0, "isi": "Kucing oranye melompat ke kursi, kakek tersenyum tipis."},
    {"babak": "Bukti 2", "mulai": 5.0, "selesai": 8.5, "isi": "Kakek menyodorkan selimut kecil, kucing menggulung di dalamnya."},
    {"babak": "Puncak", "mulai": 8.5, "selesai": 13.0, "isi": "Kucing menyentuhkan kepala ke tangan kakek; kakek memejam haru."},
    {"babak": "Penutup", "mulai": 13.0, "selesai": 16.0, "isi": "Dua cangkir, dua sosok, matahari terbenam; kembali ke kursi."},
]


def isi(con, paksa: bool = False) -> bool:
    """Isi data contoh kalau database masih kosong. Kembalikan True kalau mengisi."""
    if not paksa and con.execute("SELECT COUNT(*) FROM episodes").fetchone()[0]:
        return False

    lib = [
        ("karakter", "Kakek Darmo", {"kata_pemicu": "drm_kakek", "lora": "drm_kakek_v1.safetensors", "status_lora": "terlatih", "sheet": ""}, "Buatan sendiri"),
        ("karakter", "Kucing Jingga", {"kata_pemicu": "jgg_cat", "lora": "", "status_lora": "belum", "sheet": ""}, "Buatan sendiri"),
        ("lokasi", "Teras rumah kayu", {"deskripsi": "teras kayu, tanaman pot, sore hari"}, "Buatan sendiri"),
        ("baju", "Kemeja batik cokelat", {"deskripsi": "kemeja batik lengan pendek, sarung"}, "Buatan sendiri"),
        ("properti", "Dua cangkir teh", {"deskripsi": "cangkir enamel putih bergaris biru"}, "Buatan sendiri"),
        ("gerakan", "Mengusap kepala pelan", {"prompt": "old man slowly strokes cat head, camera static", "seed": 4417, "frame": 49}, "Buatan sendiri"),
        ("musik", "Contoh lagu haru", {"bpm": 72, "suasana": "haru", "durasi": 145}, "CC BY 4.0 (contoh)"),
        ("musik", "Contoh lagu ceria", {"bpm": 118, "suasana": "ceria", "durasi": 120}, "CC BY 4.0 (contoh)"),
    ]
    for kat, nama, data, lis in lib:
        con.execute(
            "INSERT INTO library(kategori,nama,data,lisensi,created_at) VALUES (?,?,?,?,?)",
            (kat, nama, json.dumps(data), lis, _t(5)),
        )

    episodes = [
        ("Cangkir kedua", "kesepian & ditemani", 3, "berjalan", 2),
        ("Payung untuk anjing", "kebaikan kecil", 1, "menunggu", 1),
        ("Surat di jendela", "rindu", 6, "menunggu", 0),
        ("Sepeda pertama", "bangga", 7, "selesai", 4),
        ("Kue ulang tahun gosong", "lucu & hangat", 0, "berjalan", 0),
    ]
    rubrik = {"paham tanpa suara": 5, "universal": 4, "momen aww": 5, "visual tunggal": 4, "bisa diulang": 4}
    kurva = [3, 4, 5, 6, 6, 7, 8, 9, 10, 8, 6]
    ketukan = [round(i * 60 / 72, 3) for i in range(20)]
    ids = []
    for judul, tema, fase, status, hari in episodes:
        cur = con.execute(
            "INSERT INTO episodes(judul,tema,logline,skor_rubrik,beat_sheet,kurva_emosi,beat_map,musik_id,fase,status,created_at,updated_at,selesai_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                judul, tema,
                f"{judul}: seorang tokoh + hal kecil + membuktikan {tema}." if fase >= 1 else None,
                json.dumps(rubrik) if fase >= 1 else None,
                json.dumps(BEAT) if fase >= 1 else None,
                json.dumps(kurva) if fase >= 1 else None,
                json.dumps({"bpm": 72, "ketukan": ketukan}) if fase >= 2 else None,
                7 if fase >= 2 else None,
                fase, status, _t(hari + 1), _t(hari), _t(hari) if status == "selesai" else None,
            ),
        )
        ids.append(cur.lastrowid)

    ep = ids[0]
    shots = [
        (1, 2, 1.67, "Medium, 35mm", "Kakek duduk di kanan frame", "menatap kursi kosong", "menoleh ke kiri", "dolly in pelan"),
        (2, 2, 1.67, "Wide, 24mm", "Kucing masuk dari kiri", "kucing di lantai", "kucing di kursi", "statis"),
        (3, 3, 2.5, "Close-up, 85mm", "Tangan kakek & selimut", "selimut terlipat", "selimut menutupi kucing", "statis"),
        (4, 4, 3.33, "Close-up, 85mm", "Kepala kucing ke tangan", "tangan diam", "kucing menyundul", "push in sangat pelan"),
        (5, 3, 2.5, "Wide, 24mm", "Siluet berdua", "duduk berdampingan", "matahari turun", "tilt up pelan"),
    ]
    for u, k, d, jenis, blk, pa, pk, cam in shots:
        con.execute(
            "INSERT INTO shots(episode_id,urutan,durasi_ketukan,durasi_detik,jenis,blocking,pose_awal,pose_akhir,gerak_kamera,prompt,seed,status)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (ep, u, k, d, jenis, blk, pa, pk, cam, f"drm_kakek, {pa} -> {pk}", 1000 + u, "keyframe" if u <= 2 else "rencana"),
        )

    gates = [
        (ids[1], "G1", "menunggu", "Logline: anak kecil memayungi anjing basah. Skor 22/25. Beat sheet 5 babak siap.", None),
        (ids[2], "G5", "menunggu", "Video final 17 dtk, loop mulus, -14 LUFS. Cek checklist akhir.", None),
        (ids[0], "G1", "disetujui", "Cerita dikunci.", "Bagus, lanjut."),
        (ids[0], "G3", "lulus", "4/5 keyframe lulus, 1 diulang (jari).", None),
        (ids[3], "G5", "disetujui", "Final disetujui.", None),
    ]
    for e, g, s, r, c in gates:
        con.execute(
            "INSERT INTO gates(episode_id,gate,status,ringkasan,catatan,created_at,decided_at) VALUES (?,?,?,?,?,?,?)",
            (e, g, s, r, c, _t(1), None if s == "menunggu" else _t(0, 5)),
        )

    for i, (lulus, skor) in enumerate([(1, 0.91), (0, 0.62), (1, 0.88)]):
        con.execute(
            "INSERT INTO qc_runs(episode_id,shot_id,jenis,skor,lulus,seed,catatan,created_at) VALUES (?,?,?,?,?,?,?,?)",
            (ep, 1 + (i % 2), "gambar", skor, lulus, 1000 + i, "DINOv2 vs sheet" if lulus else "jari kanan 6", _t(0, 3 - i)),
        )

    cacat = [
        ("jari", "Tangan kanan kakek berjari 6 di keyframe akhir shot 2", "Ulang dengan seed baru + prompt negatif", "Tambahkan 'hands hidden or relaxed' di SOP prompt-keyframe untuk close-up tangan"),
        ("flicker", "Kecerahan berkedip di detik 1,2 klip shot 4 (sepeda)", "RIFE ulang + deflicker", None),
        ("wajah berubah", "Wajah anak berubah di akhir klip", "Render ulang langkah penuh", "Kurangi durasi shot wajah ke 2 ketukan"),
        ("potongan tidak pas ketukan", "Cut shot 3 meleset 4 frame", "Geser titik potong ke ketukan terdekat", None),
        ("arah layar terbalik", "Kucing menghadap kanan padahal shot sebelumnya kiri", "Mirror keyframe akhir", None),
    ]
    for i, (j, d, p, u) in enumerate(cacat):
        con.execute(
            "INSERT INTO defects(episode_id,shot_id,jenis,deskripsi,perbaikan,usulan_sop,created_at) VALUES (?,?,?,?,?,?,?)",
            (ids[0] if i % 2 == 0 else ids[3], None, j, d, p, u, _t(i, 2)),
        )

    for i, (biaya, jam) in enumerate([(0.52, 0.75), (1.38, 2.0), (0.35, 0.5)]):
        mulai = _t(i * 3, 4)
        con.execute(
            "INSERT INTO pod_sessions(pod_id,gpu,harga_per_jam,mulai,selesai,biaya,episode_id,catatan) VALUES (?,?,?,?,?,?,?,?)",
            (f"mock-{i+1}", "RTX 4090 24 GB", 0.69, mulai, _t(i * 3, 4 - jam), biaya, ids[0], "contoh"),
        )

    log = [
        ("produser", "Memulai episode 'Cangkir kedua'", ids[0], 30),
        ("ide-penilai", "20 ide dinilai, terpilih skor 23/25", ids[0], 28),
        ("kritikus", "Putaran 2: lulus, tidak ada klise", ids[0], 25),
        ("musik", "Lagu haru 72 BPM dipotong 16 dtk", ids[0], 20),
        ("sutradara", "Shot list 5 shot dibuat", ids[0], 15),
        ("qc-gambar", "Shot 2 gagal: jari; diulang seed 1002", ids[0], 10),
        ("produser", "Menunggu G1 untuk 'Payung untuk anjing'", ids[1], 5),
    ]
    for agen, pesan, e, m in log:
        con.execute(
            "INSERT INTO activity(episode_id,agen,pesan,created_at) VALUES (?,?,?,?)",
            (e, agen, pesan, _t(0, 0, m)),
        )
    con.commit()
    return True
