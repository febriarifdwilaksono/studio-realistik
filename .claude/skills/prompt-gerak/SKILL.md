---
name: prompt-gerak
description: Prompt gerak Wan 2.2 First-Last Frame dan aturan animator.
---

# SOP prompt-gerak

## Format prompt gerak
**subjek + satu aksi fisik + kecepatan + gerak kamera + apa yang tetap diam**
Contoh: "the old man slowly turns his head to the left, slow speed, camera static, background and cat stay still".

Prompt negatif tetap:
`extra fingers, deformed hands, face morphing, identity change, flickering, jitter, sudden movement, camera shake, text, watermark`

## Animator
- Wan 2.2 14B berjalan 16 fps.
- Jumlah frame = 4n+1 sesuai durasi: ≈2 dtk -> 33, ≈3 dtk -> 49, 5 dtk -> 81 (`comfy_run` menolak angka lain).
- Draf: model distill 4 langkah (LightX2V) dengan template `wan22_flf2v_draft`, 2-3 seed.
- Render ulang langkah penuh (`wan22_flf2v_full`) hanya untuk shot yang cacat halus.
- Catat seed yang dipakai di `shot_upsert`.

## Memanggil template
`comfy_upload_image` untuk keyframe awal & akhir, lalu
`comfy_run("wan22_flf2v_draft", {start_image, end_image, prompt, negative, seed, frames, width: 480, height: 832})`.
Resolusi draf 480x832 (cepat); finishing yang menaikkan ke 1080x1920.
