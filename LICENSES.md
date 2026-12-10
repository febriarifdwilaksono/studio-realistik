# Lisensi

Channel dimonetisasi: hanya komponen yang aman untuk penggunaan komersial.

## Terpasang (dicek dari metadata paket, 10 Des 2026)
| Komponen | Versi | Lisensi | Komersial |
|---|---|---|---|
| FastAPI | 0.166.0 | MIT | ya |
| Uvicorn | 0.56.0 | BSD-3-Clause | ya |
| Jinja2 | 3.1.6 | BSD-3-Clause | ya |
| python-multipart | 0.0.34 | Apache-2.0 | ya |
| htmx | 2.0.11 (disalin di `dashboard/static`) | 0BSD | ya |
| mcp (SDK resmi Python) | 2.3.0 | MIT | ya |
| librosa | 1.0.1 | ISC | ya |
| soundfile | 0.14.0 | BSD-3-Clause | ya |
| OpenCV (opencv-python-headless) | 5.1.0.95 | Apache-2.0 | ya |
| PySceneDetect | 0.7.4 | BSD-3-Clause | ya |
| imageio-ffmpeg | 0.8.2 | BSD-2-Clause (biner FFmpeg di dalamnya: GPL/LGPL, dipakai sebagai program terpisah; video hasil tidak terikat GPL) | ya |
| NumPy | 2.5.5 | BSD-3-Clause | ya |

## Opsional (`uv sync --group dinov2`)
| Komponen | Lisensi | Catatan |
|---|---|---|
| DINOv2 small (`facebook/dinov2-small`) | Apache-2.0 | skor kemiripan tampilan (pelengkap QC wajah), CPU |
| PyTorch | BSD-3-Clause | |
| Transformers | Apache-2.0 | |
| Pillow | MIT-CMU (HPND) | |

## Model & alat GPU (diverifikasi di Hugging Face / GitHub, 11 Des 2026)
| Komponen | File / repo | Lisensi |
|---|---|---|
| Wan2.2-S2V 14B (fp8, repackaged) | Comfy-Org/Wan_2.2_ComfyUI_Repackaged, asli Wan-AI/Wan2.2-S2V-14B | Apache-2.0 |
| wav2vec2 large (pengenal audio S2V) | Comfy-Org/Wan_2.2_ComfyUI_Repackaged (split_files/audio_encoders) | Apache-2.0 |
| LightX2V 4 langkah (LoRA, dipakai template resmi S2V) | Comfy-Org/Wan_2.2_ComfyUI_Repackaged (split_files/loras) | Apache-2.0 |
| UMT5-XXL fp8, VAE Wan 2.1 | Comfy-Org/Wan_2.2_ComfyUI_Repackaged | Apache-2.0 |
| VoxCPM2 (kloning suara) | openbmb/VoxCPM2 | Apache-2.0 |
| ComfyUI-VoxCPM (node) | wildminder/ComfyUI-VoxCPM | Apache-2.0 |
| Real-ESRGAN x4plus | Comfy-Org/Real-ESRGAN_repackaged | BSD-3-Clause |
| ComfyUI (template resmi RunPod `runpod/comfyui:cuda12.8`) | comfyanonymous/ComfyUI | GPL-3.0 (alat; hasil video tidak terikat) |
| httpx | encode/httpx | BSD-3-Clause |

## Cadangan yang sudah dicek (belum dipasang)
| Komponen | Lisensi |
|---|---|
| InfiniteTalk (MeiGen-AI/InfiniteTalk) | Apache-2.0 |
| Chatterbox (ResembleAI/chatterbox) | MIT |
| MuseTalk (TMElyralab/MuseTalk) | MIT |

## Ditolak
| Komponen | Alasan |
|---|---|
| Model wajah pretrained InsightFace | non-komersial |
| OpenAudio S1 mini (fishaudio) | CC BY-NC-SA, non-komersial |
| LatentSync 1.6 | OpenRAIL++ (ada batasan pemakaian), tidak dipakai dulu |
| IndexTTS-2 | lisensi tidak jelas di Hugging Face |

## Wajah dan suara orang asli
Model berlisensi komersial tidak otomatis memberi hak atas wajah dan suara seseorang. Aplikasi menolak membuat suara atau video sebelum izin tokoh dan pemilik suara dicentang di dashboard. Tiap unggahan memakai label konten AI di platform.
