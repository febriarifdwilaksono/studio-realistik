# Studio Video Realistik

Pabrik video **talking head realistis**: tokoh orang asli berbicara ke kamera dengan **suara kloning dari suara aslinya**. Project pertama: niche **resilience**. Tayang di YouTube, YouTube Shorts, TikTok, dan Instagram Reels.

- **Project:** tiap project punya niche, pilar konten, gaya bicara, tokoh, suara, durasi (bebas, 10 detik sampai 30 menit), dan platform sendiri.
- **Alur satu video:** topik -> naskah (panjang mengikuti durasi) -> **G1 kamu setujui** -> suara kloning per segmen (VoxCPM2) -> QC suara -> klip wajah bicara dari foto tokoh (Wan2.2-S2V) -> QC wajah & bibir -> caption per kata -> ekspor per platform -> **G4 kamu setujui** -> teks unggahan + label AI. Unggah dilakukan sendiri.
- **Kantor depan:** dashboard lokal (FastAPI + HTMX + SQLite) di http://localhost:8800, tidak memanggil AI.
- **Karyawan:** Claude Code dengan langganan Claude (10 agen, 7 SOP, slash command). Tanpa API key Claude.
- **Peralatan:** `studio-mcp`, MCP server lokal yang membaca/menulis database dan menjalankan FFmpeg, librosa, OpenCV.
- **Pabrik:** pod GPU sewaan dengan ComfyUI (Wan2.2-S2V 14B, VoxCPM2, Real-ESRGAN).
- **Etika:** tokoh dan suara hanya boleh dipakai setelah dicentang izin pemiliknya; tiap unggahan diingatkan memasang label konten AI.

## Instalasi dari nol (PC Windows baru)
1. Pasang [Git](https://git-scm.com/download/win) dan [Claude Code](https://claude.com/claude-code), lalu login dengan akun langganan Claude.
2. Ambil kode:
   ```
   cd /d D:\
   git clone -b claude/project-thread-l7jpn0 https://github.com/febriarifdwilaksono/studio-realistik "Video Realistik"
   ```
3. Klik dua kali `D:\Video Realistik\start.bat`. Pertama kali: `uv` dan semua paket (termasuk FFmpeg) dipasang otomatis, file `.env` dibuat, dashboard terbuka.
4. Dashboard > **Tokoh**: unggah foto wajah + centang izin. **Suara**: unggah rekaman 10-30 detik + transkrip + centang izin. **Project & Video**: atur durasi dan platform.
5. (Opsional) Skor kemiripan tampilan DINOv2: `uv sync --group dinov2` (±1 GB, CPU).
6. (Opsional) Akses dari HP: isi `DASHBOARD_PIN=` di `.env`, nyalakan ulang, buka `http://<IP-PC>:8800`.

## Memakai
Buka Claude Code di folder `Video Realistik` (server `studio` dari `.mcp.json` aktif otomatis; setujui sekali saat ditanya).
- `/video-baru <id project> [topik]`: agen bekerja sampai G1 (setujui naskah) lalu berhenti
- `/lanjutkan <id>`: lanjut setelah approve di dashboard
- `/status`, `/qc <id>`

Panduan harian: [PANDUAN.md](PANDUAN.md). Masalah yang diketahui: [MASALAH.md](MASALAH.md). Lisensi: [LICENSES.md](LICENSES.md).

## Menyiapkan RunPod (sekali)
1. Di console RunPod: matikan auto top-up saldo (pengaman terakhir), buat API key.
2. Buat network volume ±150 GB di **Secure Cloud** (network volume tidak ada di Community Cloud), pilih data center yang punya RTX 4090 atau A6000.
3. Dashboard > Pengaturan: isi API key, volume ID, data center, harga per jam GPU; matikan mode mock.
4. Dashboard > GPU & Biaya: centang konfirmasi, nyalakan pod. Tunggu ComfyUI siap (bisa beberapa menit).
5. Buka Jupyter pod (port 8888), unggah folder `scripts/`, jalankan `bash scripts/setup_volume.sh`, lalu restart pod. Model (±35 GB) tersimpan di volume, tidak diunduh ulang.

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

## Status
- Dashboard, database, agen, SOP, dan alur mock lengkap teruji (`uv run pytest`): naskah -> suara -> klip -> caption -> master -> ekspor 4 platform.
- Workflow GPU disusun dari skema node ComfyUI terbaru dan template resmi Wan2.2-S2V, model diverifikasi di Hugging Face. Belum dicoba di GPU sungguhan (menunggu API key & izin biaya).
