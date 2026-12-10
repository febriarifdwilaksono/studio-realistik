# Panduan harian

## Sekali di awal
1. Klik dua kali `start.bat`. Dashboard terbuka di `http://localhost:8800`.
2. **Tokoh**: ganti nama tokoh, unggah foto wajah (menghadap kamera, setengah badan, cahaya rata, latar rapi), tulis deskripsi singkat bahasa Inggris, centang izin.
3. **Suara**: unggah rekaman suara asli 10-30 detik (ruang sepi, tanpa musik), tulis transkripnya persis, centang izin.
4. **Project & Video > Resilience**: cek niche, pilar, gaya bicara, durasi (menit + detik), platform, caption. Simpan.

## Bikin video
1. Beranda > pilih project, isi topik (boleh kosong) > **Buat Video Baru**.
2. Salin perintah yang muncul, tempel di Claude Code (folder project). Kalau Pengaturan > Tombol Jalankan = `claude -p`, perintah langsung jalan dan log-nya tampil di dashboard.
3. Agen bekerja sendiri sampai butuh kamu.

## Dua keputusanmu
| Gerbang | Yang dilihat | Tips |
|---|---|---|
| G1 Setujui naskah | hook, naskah per segmen, jumlah kata | Baca keras-keras. Kalau tidak akan kamu ucapkan sendiri, tolak dengan catatan. |
| G4 Setujui video akhir | hasil ekspor per platform | Cek wajah, suara, bibir, caption. Centang checklist. |

G2 (suara mirip) dan G3 (wajah & bibir) diperiksa agen. Gagal 3 kali = video ditandai untukmu.
Setelah memutuskan, jalankan `/lanjutkan <nomor>` (tombol ada di halaman).

## Unggah
Halaman video berisi file per platform, subtitle SRT, serta judul/deskripsi/tagar per platform. Saat unggah **nyalakan label AI**: YouTube "Altered or synthetic content", TikTok "AI-generated content", Instagram "AI info".

## Uang GPU
- Pod tidak pernah menyala tanpa izinmu (GPU & Biaya > centang > Izinkan/Nyalakan), mati sendiri saat idle, ditolak kalau batas biaya terlewati.
- Video untuk YouTube horizontal **dan** vertikal = dirender dua kali. Matikan platform yang tidak dipakai.

## Kalau ada yang aneh
Lihat Log Cacat dan Aktivitas di Beranda. Mode mock (Pengaturan) membuat semuanya bisa dicoba tanpa biaya.
