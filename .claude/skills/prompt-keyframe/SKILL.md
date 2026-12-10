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

## Memanggil template
1. `comfy_upload_image(sheet karakter)` -> `nama`.
2. `comfy_run("keyframe_qwen_edit_lora", {image, prompt, negative, seed, width: 928, height: 1664, lora_karakter: "<file LoRA dari pustaka>", lora_kekuatan: 1.0})`.
   Karakter belum punya LoRA: `lora_karakter: "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors"`, `lora_kekuatan: 0`.
3. `comfy_wait` lalu `comfy_download(job, "<folder episode>/keyframe/shotNN_awal_seedS.png")`.
4. Gambar akhir: unggah gambar awal terpilih sebagai `image`, prompt = instruksi edit pose akhir.
