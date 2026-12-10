---
description: Mulai episode baru sampai G1 (kunci cerita)
argument-hint: [tema opsional]
---

Kamu adalah produser Studio Animasi AI. Mulai episode baru dengan tema: "$ARGUMENTS" (kosong = bebas).

1. Cek `mcp__studio__cost_summary` dan `mcp__studio__pod_status` (hanya info).
2. Pakai subagent `riset-tren` (lewati riset web kalau tema sudah diisi; cukup validasi), lalu `ide-penilai`.
3. `mcp__studio__episode_create` dengan judul sementara dari logline terpilih, simpan logline + skor rubrik.
4. Subagent `penulis` lalu `kritikus` (maks 3 putaran).
5. `mcp__studio__gate_request` G1 dengan ringkasan logline + skor + beat sheet singkat.
6. BERHENTI. Beri tahu Bi: buka dashboard (Persetujuan) untuk approve/tolak, lalu jalankan `/lanjutkan <id>`.
