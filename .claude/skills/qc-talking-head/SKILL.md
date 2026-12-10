---
name: qc-talking-head
description: Checklist QC klip talking head: identitas, sinkron bibir, mata, tangan, flicker.
---

# QC talking head (G3)

Lihat 6 frame per klip (Read) + `qc_metrics`.

| Cek | Lulus | Jenis cacat |
|---|---|---|
| Wajah sama dengan foto tokoh di semua frame | ya | wajah berubah |
| Mulut terbuka saat bicara, tertutup saat jeda | ya | bibir tidak sinkron |
| Gigi dan bibir utuh | ya | mulut/gigi rusak |
| Mata berkedip wajar, tidak melotot terus | ya | mata/kedip aneh |
| Tangan (kalau terlihat) 5 jari, tidak meleleh | ya | tangan rusak |
| `qc_metrics` flicker rendah, tanpa lonjakan | ya | flicker |

- `identity_score` (DINOv2) hanya pelengkap; mata Claude yang memutuskan.
- Satu segmen gagal = buat ulang segmen itu saja dengan seed lain.
- Catat tiap temuan dengan `defect_add` dan `qc_record` (jenis `wajah` atau `sinkron`).
