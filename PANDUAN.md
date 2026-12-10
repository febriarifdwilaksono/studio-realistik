# Panduan harian

## Pagi: nyalakan
1. Klik dua kali `start.bat`. Dashboard terbuka.
2. Lihat Beranda: ada yang menunggu keputusanmu? Biaya kemarin wajar?

## Bikin episode
1. Beranda > isi tema (boleh kosong) > **Mulai Episode Baru**.
2. Salin perintah yang muncul, tempel di Claude Code (folder project). Atau, kalau Pengaturan > Tombol Jalankan = `claude -p`, perintah langsung jalan dan log-nya tampil di dashboard (memakai kuota langganan).
3. Agen bekerja sendiri sampai butuh kamu.

## Tiga keputusanmu
| Gerbang | Yang dilihat | Tips |
|---|---|---|
| G1 Kunci cerita | logline, skor, beat sheet | Bayangkan tanpa suara. Jelas? |
| G2 Kunci animatic | video kasar + lagu | Titik terakhir sebelum GPU dipakai banyak. Tolak sekarang lebih murah. |
| G5 QC akhir | video final + checklist | Centang semua, baru Approve. |

Tolak = wajib tulis catatan (agen membacanya). Setelah memutuskan, jalankan `/lanjutkan <nomor>`.

## Saat agen butuh GPU
Agen akan berhenti dan bilang butuh izin. Buka GPU & Biaya, centang konfirmasi, lalu:
- **Nyalakan pod sekarang**, atau
- **Izinkan agen menyalakan (30 mnt)** supaya agen yang menyalakan saat perlu.
Lalu jalankan lagi `/lanjutkan <nomor>`.

Pod mati sendiri kalau menganggur (bawaan 15 menit), kalau batas biaya tercapai, atau kalau sesi terlalu lama. Selesai kerja, boleh klik **Matikan pod** sendiri.

## Mingguan
- Log Cacat: cacat apa yang paling sering? Baca "Usulan perubahan SOP" dan putuskan apakah SOP di `.claude/skills/` diubah.
- Pustaka: tambah lagu (wajib isi lisensi), karakter, lokasi.
- LoRA: latih karakter baru di halaman LoRA.

## Kalau ada yang aneh
- Dashboard tidak terbuka: lihat jendela hitam `start.bat`, cari tulisan error.
- Agen tidak menemukan tool `studio`: di Claude Code ketik `/mcp`, pastikan `studio` tersambung.
- Biaya tidak cocok dengan RunPod: angka dashboard adalah perkiraan (durasi × harga). Tagihan resmi ada di console RunPod.
