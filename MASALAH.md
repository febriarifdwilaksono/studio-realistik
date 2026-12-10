# Masalah yang diketahui

1. **Belum dicoba dengan GPU sungguhan.** Workflow Wan2.2-S2V dibangun mengikuti template resmi ComfyUI (`video_wan2_2_14B_s2v`) dan skema node terbaru, VoxCPM2 lewat node `wildminder/ComfyUI-VoxCPM`. Uji pertama mungkin perlu penyesuaian kecil (nama pilihan model VoxCPM, format SaveVideo).
2. **Bahasa Indonesia dan gerak bibir.** Pengenal audio Wan2.2-S2V (wav2vec2) dilatih dengan bahasa Inggris. Gerak bibir untuk bahasa Indonesia biasanya tetap cocok karena mengikuti bunyi, tapi perlu dibuktikan di uji pertama. Cadangan: InfiniteTalk (Apache-2.0).
3. **Kemiripan suara di G2 masih kasar** (MFCC). Cukup untuk menangkap suara yang jelas berbeda, bukan bukti identitas. Penilaian akhir tetap telingamu di G4. Peningkatan berikutnya: pengenal pembicara ECAPA seperti di aplikasi YT-Motion.
4. **Sambungan antarklip.** Tiap segmen dibuat terpisah dari foto yang sama; pergantian bingkai medium/dekat menutupi sambungan. Kalau masih terasa, naikkan panjang segmen atau gunakan satu klip panjang per menit.
5. **Render vertikal + horizontal = biaya dua kali.** Matikan platform yang tidak dipakai di pengaturan project.
6. **URL ComfyUI di RunPod publik tanpa login** (`https://<pod>-8188.proxy.runpod.net`). Jangan bagikan; pod dimatikan saat idle.
7. **Penjaga idle di dalam pod memakai `runpodctl`.** Kalau tidak tersedia, hanya penjaga dashboard yang bekerja (butuh PC menyala).
8. **Biaya di dashboard adalah perkiraan** (durasi × harga per jam). Biaya network volume (±$0,07/GB/bulan) tidak dihitung.
9. **Batas durasi platform** (Shorts 3 menit, Reels 3 menit, TikTok 10 menit unggahan) bisa berubah; ubah di `studio/db.py` (`PLATFORM`).
10. **Caption terbakar butuh FFmpeg dengan libass.** Kalau tidak ada, video tetap diekspor tanpa caption terbakar dan file SRT tetap bisa diunggah sebagai subtitle.
11. **Mode `claude -p`** butuh Claude Code terpasang dan login di PC.
