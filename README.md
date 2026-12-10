# Studio Animasi AI

Perusahaan agen AI untuk Shorts animasi 3D tanpa dialog. Dashboard lokal (FastAPI + HTMX + SQLite) jadi kantor depan, Claude Code langganan jadi otak (tanpa API key), GPU sewaan + ComfyUI jadi pabrik.

## Menyalakan (Windows)
Klik dua kali `start.bat`. Dashboard terbuka di http://localhost:8800.
Dari HP: isi `DASHBOARD_PIN` di `.env`, lalu buka `http://<IP-PC>:8800`.

## Status
- M1 Kerangka: dashboard 9 halaman dengan data contoh, skema SQLite, `start.bat`.
- M2–M7: belum.

## Tes
`uv run pytest`
