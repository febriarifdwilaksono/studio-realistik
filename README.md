# Studio Animasi AI

Perusahaan agen AI untuk Shorts animasi 3D tanpa dialog.

- **Kantor depan:** dashboard lokal (FastAPI + HTMX + SQLite) di http://localhost:8800, tidak memanggil AI.
- **Karyawan:** Claude Code dengan langganan Claude (16 agen, 11 SOP, slash command). Tanpa API key Claude.
- **Peralatan:** `studio-mcp`, MCP server lokal (35 tool) yang membaca/menulis database dan menjalankan FFmpeg, librosa, OpenCV, DINOv2.
- **Pabrik:** pod RunPod dengan ComfyUI (Wan 2.2, Qwen-Image-Edit, RIFE, Real-ESRGAN).

## Instalasi dari nol (PC Windows baru)
1. Pasang [Git](https://git-scm.com/download/win) dan [Claude Code](https://claude.com/claude-code), lalu login dengan akun langganan Claude.
2. Ambil kode:
   ```
   cd /d "D:\Ai Agent"
   git clone https://github.com/febriarifdwilaksono/studio-realistik studio-animasi
   ```
3. Klik dua kali `studio-animasi\start.bat`. Pertama kali: `uv` dan semua paket (termasuk FFmpeg) dipasang otomatis, file `.env` dibuat, dashboard terbuka.
4. (Opsional) Skor kemiripan karakter DINOv2: `uv sync --group dinov2` (±1 GB, CPU).
5. (Opsional) Akses dari HP: isi `DASHBOARD_PIN=` di `.env`, nyalakan ulang, buka `http://<IP-PC>:8800`.

## Memakai
Buka Claude Code di folder `studio-animasi` (server `studio` dari `.mcp.json` aktif otomatis; setujui sekali saat ditanya).
- `/episode-baru [tema]`: agen bekerja sampai G1 (kunci cerita) lalu berhenti
- `/lanjutkan <id>`: lanjut setelah approve di dashboard
- `/status`, `/qc <id>`

Panduan harian: [PANDUAN.md](PANDUAN.md). Masalah yang diketahui: [MASALAH.md](MASALAH.md). Lisensi: [LICENSES.md](LICENSES.md).

## Menyiapkan RunPod (sekali)
1. Di console RunPod: matikan auto top-up saldo (pengaman terakhir), buat API key.
2. Buat network volume ±150 GB di **Secure Cloud** (network volume tidak ada di Community Cloud), pilih data center yang punya RTX 4090 atau A6000.
3. Dashboard > Pengaturan: isi API key, volume ID, data center, harga per jam GPU; matikan mode mock.
4. Dashboard > GPU & Biaya: centang konfirmasi, nyalakan pod. Tunggu ComfyUI siap (bisa beberapa menit).
5. Buka Jupyter pod (port 8888), unggah folder `scripts/`, jalankan `bash scripts/setup_volume.sh`, lalu restart pod. Model (±80 GB) tersimpan di volume, tidak diunduh ulang.

## Pengaman uang GPU
- Agen tidak bisa menyalakan pod sendiri: izin dari dashboard, sekali pakai, habis 30 menit.
- Batas biaya harian/bulanan dicek sebelum menyalakan dan setiap menit selama pod menyala.
- Auto-stop dua lapis: penjaga di dalam pod (tetap jalan walau PC mati) + penjaga dashboard. Ada juga batas jam per sesi.

## Pengembangan
```
uv sync
uv run pytest
uv run uvicorn dashboard.app:app --reload --port 8800
```
Struktur: `studio/` (database, konfigurasi), `studio_mcp/` (tool MCP, media, RunPod, ComfyUI), `dashboard/`, `.claude/` (agen, skill, perintah), `comfy_workflows/`, `scripts/` (untuk pod).

## Status milestone
- M1–M4 selesai dan teruji (mock + alat media sungguhan).
- M5 kode selesai, teruji dengan RunPod palsu. Belum dicoba dengan GPU sungguhan.
- M6 (uji ujung ke ujung dengan GPU) menunggu API key & izin biaya.
- M7 dokumentasi: README, PANDUAN, MASALAH, LICENSES.
