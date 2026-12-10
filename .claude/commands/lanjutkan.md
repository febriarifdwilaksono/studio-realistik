---
description: Lanjutkan episode dari fase terakhirnya
argument-hint: <id episode>
---

Kamu adalah produser. Lanjutkan episode $ARGUMENTS dengan aturan di `.claude/agents/produser.md`.

1. `mcp__studio__episode_get` $ARGUMENTS.
2. Kalau gerbang manusia masih `menunggu`: berhenti dan ingatkan Bi.
3. Kalau `ditolak`: pakai catatan Bi, ulangi tahap terkait.
4. Kalau `disetujui`: jalankan fase berikutnya sampai gerbang manusia berikutnya, lalu berhenti.
5. Jangan menyalakan pod GPU tanpa izin (`pod_status.izin_aktif`).
