"""Daftar agen per departemen (sumber: brief). File .claude/agents/*.md dibuat di M3."""

AGEN = [
    ("Direksi", "produser", "Menjalankan pipeline episode fase demi fase, memanggil subagent, berhenti di gerbang manusia", []),
    ("Kreatif", "riset-tren", "Cari tema emosi yang sedang naik dari sumber gratis", []),
    ("Kreatif", "ide-penilai", "20 ide, nilai rubrik 25 poin, pilih 1 logline", ["narasi"]),
    ("Kreatif", "penulis", "Beat sheet 5 babak + kurva emosi", ["narasi"]),
    ("Kreatif", "kritikus", "Penonton skeptis: paham tanpa suara, logika, klise (maks 3 putaran)", ["narasi"]),
    ("Musik", "musik", "Pilih lagu sesuai kurva emosi, beat map, potong 16-20 detik", ["musik-beatmap"]),
    ("Produksi", "sutradara", "Shot list: durasi ketukan, jenis shot, blocking, pose, kamera", ["sutradara-blocking"]),
    ("Produksi", "kontinuitas", "Tempel karakter, baju, lokasi, properti dari pustaka ke tiap prompt", ["kontinuitas"]),
    ("Produksi", "animatic", "Gambar kasar per shot + sambung dengan lagu", ["edit-ffmpeg"]),
    ("Visual", "keyframe", "Gambar awal lalu gambar akhir, 4 variasi", ["prompt-keyframe", "kontinuitas"]),
    ("Visual", "qc-gambar", "Visi Claude + skor kemiripan DINOv2", ["qc-gambar"]),
    ("Animasi", "animator", "Wan 2.2 First-Last Frame, 2-3 seed", ["prompt-gerak"]),
    ("Animasi", "finishing", "RIFE + Real-ESRGAN ke 1080x1920", ["finishing"]),
    ("Animasi", "qc-video", "Sampel frame + metrik OpenCV + visi Claude", ["qc-video"]),
    ("Pasca", "editor", "FFmpeg: potong di ketukan, LUT, grain, -14 LUFS, uji loop", ["edit-ffmpeg"]),
    ("Distribusi", "publisher", "Judul, caption, tagar; upload manual", ["publisher"]),
]

DEPARTEMEN = list(dict.fromkeys(a[0] for a in AGEN))
