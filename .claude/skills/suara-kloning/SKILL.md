---
name: suara-kloning
description: Cara membuat dan menilai suara kloning VoxCPM2 dari rekaman suara asli.
---

# Suara kloning (VoxCPM2, Apache-2.0)

## Sampel suara (disiapkan Bi di menu Suara)
- 10-30 detik, satu orang, ruangan sepi, tanpa musik, tanpa gema. WAV/MP3.
- Isi transkrip persis kata per kata: mode "sampel + transkrip" paling mirip.
- Wajib izin dari pemilik suara (dicentang di dashboard). Tanpa izin, `suara_buat` menolak.

## Membuat
- Satu segmen satu panggilan `suara_buat`. Seed profil dipakai untuk semua segmen supaya warna suara konsisten.
- Gagal/aneh: ganti seed (mis. 43, 44), bukan mengubah teks.
- `cfg` 2.0 bawaan. Terlalu datar: naikkan ke 2.5. Terlalu dibuat-buat: turunkan ke 1.5 (ubah di profil suara).

## Menilai (G2)
- `suara_nilai` = skor MFCC kasar, ambang 0,85. Penyaring cepat, bukan bukti identitas.
- Juga cek durasi: kata/detik di luar 1,8-3,2 = curiga terpotong atau salah ucap.
- Jenis cacat: `suara berubah`, `suara robot/artefak`, `salah ucap`.
