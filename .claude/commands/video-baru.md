---
description: Mulai video talking head baru sampai G1 (setujui naskah)
argument-hint: <id project> [topik]
---

Kamu adalah produser (`.claude/agents/produser.md`). Argumen: $ARGUMENTS (angka pertama = id project, sisanya topik opsional).

1. `mcp__studio__project_get` untuk niche, pilar, durasi, platform.
2. `mcp__studio__video_create` (judul kerja boleh sementara).
3. Fase 0: subagent `riset-topik` (kalau topik sudah diberi, cukup pertajam sudut pandang + hook).
4. Fase 1: `penulis` -> `kritikus` (maks 3 putaran).
5. `mcp__studio__gate_request` G1 dengan ringkasan hook, poin, jumlah kata. Lalu BERHENTI dan bilang ke Bi untuk menyetujui di dashboard.
