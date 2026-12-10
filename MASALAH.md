# Masalah yang diketahui

1. **Belum dicoba dengan GPU sungguhan.** Workflow ComfyUI disusun dari skema node ComfyUI terbaru (Des 2026) dan nama file model yang diverifikasi di Hugging Face, tapi belum pernah dijalankan di pod. Uji pertama (M6) mungkin perlu penyesuaian kecil (nama node, shift, resolusi).
2. **URL ComfyUI di RunPod publik tanpa login** (`https://<pod>-8188.proxy.runpod.net`). Jangan bagikan; pod dimatikan saat idle.
3. **Penjaga idle di dalam pod memakai `runpodctl`** yang tersedia di pod RunPod. Kalau perintah itu tidak ada atau tidak berwenang, pod tidak mati sendiri dan hanya penjaga dashboard yang bekerja (butuh PC menyala). Cek log pod setelah uji pertama.
4. **Training LoRA tidak memakai antrean ComfyUI**, jadi penjaga idle di pod bisa mematikan pod di tengah training. Naikkan `/workspace/studio_idle_menit.txt` sementara saat training.
5. **Konfigurasi `train_lora.sh`** (arsitektur `qwen_image_edit_plus`) mengikuti contoh ai-toolkit; cocokkan dengan `config/examples` versi terbaru sebelum training pertama.
6. **Biaya di dashboard adalah perkiraan** (durasi × harga per jam saat pod dinyalakan). Biaya network volume (±$0,07/GB/bulan) tidak dihitung.
7. **DINOv2** belum dites di lingkungan pengembangan (unduhan model diblokir); dites pertama kali di PC.
8. **Mode `claude -p`** butuh Claude Code terpasang dan login di PC. Alat di luar `.claude/settings.json` akan ditolak dalam mode ini.
9. **Template film otomatis & LUT** belum ada di pustaka; editor menjalankan tanpa LUT sampai ditambahkan.
