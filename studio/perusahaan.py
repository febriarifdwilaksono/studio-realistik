"""Daftar agen Studio Video Realistik per departemen. File agen ada di .claude/agents/<nama>.md."""

AGEN = [
    ('Direksi', 'produser', 'Orkestrator video talking head. Pakai untuk menjalankan atau melanjutkan satu video fase demi fase dan berhenti di gerbang manusia.', []),
    ('Kreatif', 'riset-topik', 'Cari topik resilience (atau niche project) yang sedang dicari orang, lalu pilih satu topik + sudut pandang + hook.', ['riset-resilience']),
    ('Kreatif', 'penulis', 'Tulis naskah talking head yang diucapkan tokoh: hook, isi, penutup; panjang sesuai durasi.', ['naskah-talking-head', 'riset-resilience']),
    ('Kreatif', 'kritikus', 'Penonton skeptis yang menguji naskah: hook, klaim berlebihan, nasihat berbahaya, klise, enak diucapkan.', ['naskah-talking-head']),
    ('Produksi', 'pengisi-suara', 'Buat suara tiap segmen dari kloning suara asli tokoh (VoxCPM2 di GPU).', ['suara-kloning']),
    ('Produksi', 'qc-suara', 'QC suara: kemiripan dengan suara asli, salah ucap, suara robot; memutuskan G2.', ['suara-kloning']),
    ('Produksi', 'pembuat-wajah', 'Buat klip tokoh berbicara per segmen dengan Wan2.2-S2V (foto tokoh + suara).', ['wajah-bicara']),
    ('Produksi', 'qc-wajah', 'QC klip: wajah tetap sama dengan foto, bibir sinkron, mata, tangan, flicker; memutuskan G3.', ['qc-talking-head']),
    ('Pasca', 'editor', 'Rakit master, caption per kata, dan ekspor siap unggah untuk YouTube, Shorts, TikTok, Reels.', ['edit-ekspor']),
    ('Distribusi', 'publisher', 'Siapkan judul, deskripsi, tagar per platform plus label konten AI. Unggah dilakukan Bi sendiri.', ['publikasi-platform']),
]

DEPARTEMEN = list(dict.fromkeys(a[0] for a in AGEN))
