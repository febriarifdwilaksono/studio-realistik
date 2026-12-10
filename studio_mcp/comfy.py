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


# ---------------- Wan2.2-S2V: foto + suara -> video bicara ----------------
NEG_S2V = ("static, frozen face, blurry, low quality, jpeg artifacts, deformed face, extra fingers, bad hands, "
           "distorted mouth, crooked teeth, subtitles, text, watermark, cartoon, painting")
CHUNK_S2V = 77  # frame per potongan (16 fps, ~4,8 detik), sama dengan template resmi ComfyUI


def bangun_s2v(p: dict) -> dict:
    """Workflow API Wan2.2-S2V 14B (mengikuti template resmi video_wan2_2_14B_s2v ComfyUI).

    Potongan pertama WanSoundImageToVideo, sisanya WanSoundImageToVideoExtend berantai (audio otomatis
    digeser sesuai panjang latent). Mode cepat: LoRA lightx2v 4 langkah, cfg 1 (dipakai template resmi).
    p: foto, audio, prompt, lebar, tinggi, frames, seed, awalan, [cepat=True], [negative]
    """
    cepat = p.get("cepat", True)
    n = max(1, -(-int(p["frames"]) // CHUNK_S2V))
    steps, cfg = (4, 1.0) if cepat else (20, 6.0)
    g = {
        "unet": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.2_s2v_14B_fp8_scaled.safetensors", "weight_dtype": "default"}},
        "clip": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan", "device": "default"}},
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": "wan_2.1_vae.safetensors"}},
        "aenc": {"class_type": "AudioEncoderLoader", "inputs": {"audio_encoder_name": "wav2vec2_large_english_fp16.safetensors"}},
        "audio": {"class_type": "LoadAudio", "inputs": {"audio": p["audio"]}},
        "aout": {"class_type": "AudioEncoderEncode", "inputs": {"audio_encoder": ["aenc", 0], "audio": ["audio", 0]}},
        "foto": {"class_type": "LoadImage", "inputs": {"image": p["foto"]}},
        "pos": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["clip", 0], "text": p["prompt"]}},
        "neg": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["clip", 0], "text": p.get("negative") or NEG_S2V}},
    }
    model = ["unet", 0]
    if cepat:
        g["lora"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": model, "lora_name": "wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors", "strength_model": 1.0}}
        model = ["lora", 0]
    g["shift"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": model, "shift": 8.0}}

    def sampler(nama, cond, latent):
        g[nama] = {"class_type": "KSampler", "inputs": {"model": ["shift", 0], "seed": int(p["seed"]), "steps": steps, "cfg": cfg,
                                                       "sampler_name": "uni_pc", "scheduler": "simple", "positive": [cond, 0],
                                                       "negative": [cond, 1], "latent_image": [cond, 2], "denoise": 1.0}}
        return [nama, 0]

    g["s2v1"] = {"class_type": "WanSoundImageToVideo", "inputs": {
        "positive": ["pos", 0], "negative": ["neg", 0], "vae": ["vae", 0], "width": int(p["lebar"]), "height": int(p["tinggi"]),
        "length": CHUNK_S2V, "batch_size": 1, "audio_encoder_output": ["aout", 0], "ref_image": ["foto", 0]}}
    acc = sampler("ks1", "s2v1", None)
    for i in range(2, n + 1):
        g[f"s2v{i}"] = {"class_type": "WanSoundImageToVideoExtend", "inputs": {
            "positive": ["pos", 0], "negative": ["neg", 0], "vae": ["vae", 0], "length": CHUNK_S2V,
            "video_latent": acc, "audio_encoder_output": ["aout", 0], "ref_image": ["foto", 0]}}
        baru = sampler(f"ks{i}", f"s2v{i}", None)
        g[f"cat{i}"] = {"class_type": "LatentConcat", "inputs": {"samples1": acc, "samples2": baru, "dim": "t"}}
        acc = [f"cat{i}", 0]
    # trik template resmi: frame pertama digandakan sebelum decode lalu dibuang (frame awal tidak "gosong")
    g["cut"] = {"class_type": "LatentCut", "inputs": {"samples": acc, "dim": "t", "index": 0, "amount": 1}}
    g["dobel"] = {"class_type": "LatentConcat", "inputs": {"samples1": ["cut", 0], "samples2": acc, "dim": "t"}}
    g["decode"] = {"class_type": "VAEDecode", "inputs": {"samples": ["dobel", 0], "vae": ["vae", 0]}}
    g["buang"] = {"class_type": "ImageFromBatch", "inputs": {"image": ["decode", 0], "batch_index": 4, "length": 4096}}
    g["video"] = {"class_type": "CreateVideo", "inputs": {"images": ["buang", 0], "fps": 16.0, "audio": ["audio", 0]}}
    g["simpan"] = {"class_type": "SaveVideo", "inputs": {"video": ["video", 0], "filename_prefix": f"video/{p['awalan']}", "format": "auto", "codec": "auto"}}
    return g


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
