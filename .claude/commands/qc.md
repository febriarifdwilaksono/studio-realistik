---
description: Jalankan ulang QC gambar & video untuk satu episode
argument-hint: <id episode>
---

Untuk episode $ARGUMENTS:
1. `mcp__studio__episode_get`.
2. Kalau shot punya keyframe: pakai subagent `qc-gambar`.
3. Kalau shot punya klip: pakai subagent `qc-video`.
4. Laporkan hasil dan cacat yang dicatat. Jangan render ulang tanpa diminta.
