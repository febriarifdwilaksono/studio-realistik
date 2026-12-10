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
- M5–M7: belum

## Tes
`uv run pytest`
