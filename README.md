# Studio Animasi AI

Perusahaan agen AI untuk Shorts animasi 3D tanpa dialog. Dashboard lokal (FastAPI + HTMX + SQLite) jadi kantor depan, Claude Code langganan jadi otak (tanpa API key), GPU sewaan + ComfyUI jadi pabrik.

## Menyalakan (Windows)
Klik dua kali `start.bat`. Dashboard terbuka di http://localhost:8800.
Dari HP: isi `DASHBOARD_PIN` di `.env`, lalu buka `http://<IP-PC>:8800`.

## Memakai dengan Claude Code
Buka Claude Code di folder ini. Server `studio` (dari `.mcp.json`) aktif otomatis.
- `/episode-baru [tema]` : agen bekerja sampai G1 lalu berhenti
- `/lanjutkan <id>` : lanjut setelah Bi approve di dashboard
- `/status`, `/qc <id>`

## Pengaman uang GPU
Agen tidak bisa menyalakan pod sendiri: Bi harus klik izin di dashboard (GPU & Biaya), izinnya sekali pakai dan habis 30 menit. Batas biaya harian/bulanan dicek setiap kali.

## Status
- M1 Kerangka: dashboard 9 halaman, skema SQLite, `start.bat`
- M2 studio-mcp: 35 tool, mode mock (`STUDIO_MOCK=1`)
- M3 Perusahaan: 16 agen, 11 skill, 4 slash command
- M4 Alat media lokal: FFmpeg (ikut terpasang lewat imageio-ffmpeg), librosa, OpenCV, PySceneDetect. DINOv2 opsional: `uv sync --group dinov2`
- M5 Pabrik GPU: klien RunPod REST v2 + ComfyUI, 5 workflow, `scripts/setup_volume.sh`, `scripts/train_lora.sh`, penjaga idle di dalam pod + di dashboard, batas biaya & jam sesi. Belum dicoba dengan GPU sungguhan.
- M6–M7: belum

## Menyiapkan RunPod (sekali)
1. Buat network volume ±150 GB di Secure Cloud (data center yang punya RTX 4090/A6000). Catat ID & data center di Pengaturan.
2. Isi API key di Pengaturan, matikan mode mock.
3. Izinkan & nyalakan pod di GPU & Biaya. Buka Jupyter pod, unggah folder `scripts/`, jalankan `bash scripts/setup_volume.sh`, lalu restart pod.

## Tes
`uv run pytest`
