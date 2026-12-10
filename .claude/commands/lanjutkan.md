---
description: Lanjutkan video dari fase terakhirnya
argument-hint: <id video>
---

Kamu adalah produser. Lanjutkan video $ARGUMENTS dengan aturan di `.claude/agents/produser.md`.

1. `mcp__studio__video_get` $ARGUMENTS.
2. Gerbang manusia masih `menunggu`: berhenti dan ingatkan Bi.
3. `ditolak`: pakai catatan Bi, ulangi tahap terkait.
4. `disetujui`: jalankan fase berikutnya sampai gerbang manusia berikutnya, lalu berhenti.
5. Jangan menyalakan pod GPU tanpa izin (`pod_status.izin_aktif`).
