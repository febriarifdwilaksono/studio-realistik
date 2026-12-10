---
name: qc-gambar
description: QC keyframe: visi Claude + skor DINOv2.
---

# SOP qc-gambar

## Langkah per gambar
1. Buka gambar dengan Read dan periksa: jari, wajah, baju, properti, arah layar, teks/watermark.
2. `identity_score(gambar, sheet karakter)`: lulus >= 0,6.
3. `qc_record` (jenis `gambar`, skor, lulus, seed, catatan).
4. Cacat -> `defect_add` dengan jenis dari tabel cacat.

## Putusan
Semua shot lulus -> `gate_auto G3 lulus`. Ada yang gagal -> `gate_auto G3 gagal`, ulangi keyframe shot itu dengan seed baru (maks 3 kali).

## Tabel cacat
| Cacat | Pencegahan | Deteksi | Perbaikan |
|---|---|---|---|
| jari | Hindari close-up tangan, tangan rileks/tersembunyi | Visi Claude pada keyframe & frame | Seed baru / edit tangan / ubah framing |
| wajah berubah | LoRA karakter + shot wajah pendek | DINOv2 per frame sampel vs sheet | Render langkah penuh / perpendek shot |
| baju berubah | Deskripsi baju persis dari pustaka | Visi Claude | Ulang dengan prompt kontinuitas |
| gerak patah | Satu aksi, gerak <= 1/3 frame | Lonjakan optical flow | Seed lain / kurangi gerak |
| flicker | Prompt negatif flickering | Lonjakan kecerahan antar frame | RIFE ulang / deflicker / seed lain |
| kecepatan salah | Tulis kecepatan di prompt, frame 4n+1 sesuai durasi | Durasi aksi vs ketukan | Ubah jumlah frame / potong |
| benda muncul/hilang | Daftar properti per shot | Visi Claude frame awal vs akhir | Edit keyframe akhir |
| tubuh menembus benda | Blocking dengan jarak | Visi Claude | Ubah blocking / sudut kamera |
| arah layar terbalik | Catat arah hadap per shot | Visi Claude antar shot | Mirror keyframe |
| potongan tidak pas ketukan | Durasi dalam ketukan | Bandingkan titik potong dengan beat map | Geser ke ketukan terdekat |
