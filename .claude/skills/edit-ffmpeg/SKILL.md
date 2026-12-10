---
name: edit-ffmpeg
description: Merakit video final: potong di ketukan, LUT, grain, -14 LUFS, uji loop.
---

# SOP edit-ffmpeg

1. `ffmpeg_cut` tiap klip pada titik potong terpilih, durasi = ketukan shot (toleransi 2 frame).
2. `ffmpeg_concat` semua klip -> 1080×1920 30 fps, LUT (kalau ada di pustaka), grain halus 3-5.
3. `audio_mix` dengan potongan lagu, loudnorm -14 LUFS, true peak -1.
4. `loop_check`: frame akhir harus mirip frame awal. Gagal -> sesuaikan penutup.
5. `episode_update final_path`.

Animatic: `animatic_build` (resolusi rendah, kartu teks/keyframe + lagu).
