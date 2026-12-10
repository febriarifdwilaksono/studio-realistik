---
name: wajah-bicara
description: Cara membuat klip tokoh berbicara dengan Wan2.2-S2V dari foto + suara.
---

# Wajah bicara (Wan2.2-S2V 14B, Apache-2.0)

## Foto tokoh (disiapkan Bi di menu Tokoh)
- Foto asli orangnya, wajah jelas menghadap kamera, setengah badan, cahaya rata, resolusi >= 1024 px.
- Latar foto = latar video. Pilih latar yang rapi (ruang kerja, rak buku, dinding polos).
- Pakai foto vertikal untuk klip vertikal; untuk horizontal, foto yang menyisakan ruang kiri-kanan.
- Wajib izin dari orangnya. Tanpa izin, `wajah_buat` menolak.

## Membuat
- `wajah_buat(video, urutan, orientasi_render, seed)`. Ukuran render 480x832 (vertikal) atau 832x480 (horizontal); editor menaikkan ke 1080p.
- Workflow memotong per 77 frame (~4,8 detik) dan menyambung otomatis; mode cepat LoRA lightx2v 4 langkah.
- Pakai seed yang sama untuk semua segmen. Ganti seed hanya untuk segmen yang gagal QC.
- Prompt dibangun dari deskripsi tokoh + ekspresi segmen. Deskripsi tokoh: baju, latar, gaya rambut, dalam bahasa Inggris singkat.

## Biaya
- Hanya lewat pod yang dinyalakan dengan izin Bi. Satu video 60 detik kira-kira 13 potongan x jumlah orientasi.
