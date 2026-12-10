---
name: musik-beatmap
description: Memilih lagu sesuai kurva emosi dan memotong di ketukan.
---

# SOP musik-beatmap

## Patokan tempo
- Haru: 60-85 BPM
- Hangat: 85-110 BPM
- Ceria: > 110 BPM

## Langkah
1. Pilih dari pustaka musik (`library_list musik`) yang suasananya cocok dengan kurva emosi. Lisensi wajib aman komersial dan tercatat.
2. `music_analyze` -> bpm, ketukan, downbeat, titik energi.
3. Potongan 16-20 dtk, mulai di downbeat, puncak energi lagu dekat puncak cerita (70-80%).
4. `music_trim` dengan fade 0,5 dtk.
5. Musik **ditanam saat edit** (bukan dibuat bersama video).

## Potongan di ketukan
- Toleransi 2 frame (30 fps = 0,067 dtk).
- Shot biasa 2 ketukan, close-up 2-3 ketukan, puncak 4 ketukan.
