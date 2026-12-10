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
| DINOv2 small (`facebook/dinov2-small`) | Apache-2.0 | skor kemiripan karakter, CPU |
| PyTorch | BSD-3-Clause | |
| Transformers | Apache-2.0 | |
| Pillow | MIT-CMU (HPND) | |

## Direncanakan (M5, diverifikasi ulang sebelum dipasang)
| Komponen | Lisensi (perkiraan, wajib dicek) |
|---|---|
| ComfyUI | GPL-3.0 (alat, berjalan di pod) |
| Wan 2.2 I2V 14B | Apache-2.0 |
| LightX2V distill 4 langkah | cek di model card |
| Qwen-Image-Edit | Apache-2.0 |
| RIFE | MIT |
| Real-ESRGAN | BSD-3-Clause |
| ai-toolkit (ostris) | MIT |

## Ditolak
| Komponen | Alasan |
|---|---|
| Model wajah pretrained InsightFace | non-komersial |

## Musik
Tiap lagu di pustaka wajib punya kolom lisensi (`library_add` menolak musik tanpa lisensi). CC BY = kredit di caption (dikerjakan agen `publisher`).
