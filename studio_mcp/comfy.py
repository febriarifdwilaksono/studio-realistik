"""Klien ComfyUI HTTP API + pengisi placeholder workflow.

Proxy RunPod memutus koneksi di 100 detik, jadi semua permintaan pendek dan comfy_wait memakai polling.
"""
import copy
import json
import re
import time
import uuid
from pathlib import Path

import httpx

from studio import config

FOLDER = config.ROOT / "comfy_workflows"
POLA = re.compile(r"\{\{(\w+)\}\}")


def muat_template(nama: str) -> dict:
    f = FOLDER / f"{nama}.json"
    if not f.exists():
        raise FileNotFoundError(f"Template tidak ada: {f.name}")
    return json.loads(f.read_text(encoding="utf-8"))


def placeholder(wf) -> set:
    s = json.dumps(wf)
    return set(POLA.findall(s))


def isi(wf: dict, params: dict) -> dict:
    """Ganti "{{x}}" dengan nilai params. String yang HANYA berisi placeholder diganti dengan tipe asli (angka tetap angka)."""
    kurang = placeholder(wf) - set(params)
    if kurang:
        raise ValueError(f"Parameter kurang: {', '.join(sorted(kurang))}")

    def jalan(v):
        if isinstance(v, dict):
            return {k: jalan(x) for k, x in v.items() if not k.startswith("_")}
        if isinstance(v, list):
            return [jalan(x) for x in v]
        if isinstance(v, str):
            m = POLA.fullmatch(v)
            if m:
                return params[m.group(1)]
            return POLA.sub(lambda m: str(params[m.group(1)]), v)
        return v

    return jalan(copy.deepcopy(wf))


class Comfy:
    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.client_id = uuid.uuid4().hex

    def _c(self):
        return httpx.Client(timeout=60, follow_redirects=True)

    def siap(self) -> bool:
        try:
            with self._c() as c:
                return c.get(self.base + "/system_stats").status_code == 200
        except httpx.HTTPError:
            return False

    def antrean_kosong(self) -> bool:
        with self._c() as c:
            q = c.get(self.base + "/queue").json()
        return not q.get("queue_running") and not q.get("queue_pending")

    def unggah(self, path: str) -> str:
        p = Path(path)
        with self._c() as c, p.open("rb") as f:
            r = c.post(self.base + "/upload/image", files={"image": (p.name, f, "image/png")}, data={"overwrite": "true"})
        r.raise_for_status()
        return r.json()["name"]

    def jalankan(self, wf: dict) -> str:
        with self._c() as c:
            r = c.post(self.base + "/prompt", json={"prompt": wf, "client_id": self.client_id})
        if r.status_code >= 400:
            raise RuntimeError(f"ComfyUI menolak workflow: {r.text[:500]}")
        return r.json()["prompt_id"]

    def riwayat(self, prompt_id: str) -> dict | None:
        with self._c() as c:
            h = c.get(f"{self.base}/history/{prompt_id}").json()
        return h.get(prompt_id)

    def tunggu(self, prompt_id: str, batas_detik: int = 1800, jeda: float = 5.0) -> dict:
        mulai = time.time()
        while time.time() - mulai < batas_detik:
            h = self.riwayat(prompt_id)
            if h and h.get("status", {}).get("completed"):
                return h
            if h and h.get("status", {}).get("status_str") == "error":
                raise RuntimeError(f"Job ComfyUI gagal: {json.dumps(h['status'])[:500]}")
            time.sleep(jeda)
        raise TimeoutError(f"Job {prompt_id} belum selesai setelah {batas_detik} detik.")

    def keluaran(self, riwayat: dict) -> list:
        hasil = []
        for node in riwayat.get("outputs", {}).values():
            for kunci in ("images", "videos", "gifs", "video"):
                for f in node.get(kunci, []) or []:
                    if isinstance(f, dict) and f.get("filename"):
                        hasil.append(f)
        return hasil

    def unduh(self, berkas: dict, tujuan: Path) -> Path:
        tujuan.parent.mkdir(parents=True, exist_ok=True)
        params = {"filename": berkas["filename"], "subfolder": berkas.get("subfolder", ""), "type": berkas.get("type", "output")}
        with self._c() as c, c.stream("GET", self.base + "/view", params=params) as r:
            r.raise_for_status()
            with tujuan.open("wb") as f:
                for b in r.iter_bytes():
                    f.write(b)
        return tujuan
