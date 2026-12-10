---
name: qc-video
description: QC klip video: frame sampel, metrik OpenCV, visi Claude.
---

# SOP qc-video

## Langkah per klip
1. `qc_metrics`: flicker_frame, lonjakan_gerak_frame, potongan_tak_terduga.
2. `frames_extract` 6 frame, buka dengan Read: wajah berubah? baju berubah? benda muncul/hilang? tubuh menembus benda?
3. Pilih titik potong terbaik (bagian paling stabil) sesuai durasi ketukan shot.
4. `qc_record` (jenis `video`) + `defect_add` untuk tiap cacat.

## Putusan
Semua lulus -> `gate_auto G4 lulus`. Gagal -> ulang animator dengan seed lain (maks 3 kali).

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
