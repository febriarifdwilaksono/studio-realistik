---
name: prompt-keyframe
description: Menulis prompt gambar keyframe awal dan akhir.
---

# SOP prompt-keyframe

## Gambar awal
Prompt dari skill kontinuitas + pose awal. Rasio 9:16. Buat 4 variasi seed.

## Gambar akhir
**Diedit dari gambar awal** (Qwen-Image-Edit) dengan instruksi singkat: hanya ubah pose ke pose akhir, sisanya tetap (baju, wajah, latar, cahaya).
Contoh: "make the old man turn his head to the left, keep everything else identical".

## Hindari
Tangan dekat kamera, jari terlihat jelas, teks/logo.
Prompt negatif: extra fingers, deformed hands, face morphing, identity change, flickering, jitter, sudden movement, camera shake, text, watermark
