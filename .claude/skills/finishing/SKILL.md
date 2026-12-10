---
name: finishing
description: Interpolasi RIFE dan upscale Real-ESRGAN.
---

# SOP finishing

1. RIFE 2x: 16 -> 32 fps (`rife_interp`).
2. Turunkan ke 30 fps saat edit (FFmpeg `fps=30`).
3. Real-ESRGAN (`upscale_esrgan`) ke 1080×1920.
4. Hanya klip yang lulus QC draf yang di-finishing (hemat GPU).

## Memanggil template
- `comfy_upload_image(klip)` -> `comfy_run("rife_interp", {video})`
- `comfy_upload_image(hasil RIFE)` -> `comfy_run("upscale_esrgan", {video, fps: 32})`
