"""Penjaga idle Studio Video Realistik (custom node ComfyUI tanpa node).

Termuat setiap ComfyUI menyala (dari network volume). Kalau antrean ComfyUI kosong selama N menit
(/workspace/studio_idle_menit.txt, bawaan 15), pod dimatikan dengan runpodctl yang sudah ada di pod.
Bekerja walaupun PC Bi mati. Lapis kedua ada di dashboard PC.
"""
import json
import os
import subprocess
import threading
import time
import urllib.request

NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}


def _menit():
    try:
        return max(1, int(open("/workspace/studio_idle_menit.txt").read().strip()))
    except Exception:
        return 15


def _sibuk():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8188/queue", timeout=5) as r:
            q = json.load(r)
        return bool(q.get("queue_running") or q.get("queue_pending"))
    except Exception:
        return True  # ComfyUI belum siap: jangan matikan


def _matikan():
    pod = os.environ.get("RUNPOD_POD_ID", "")
    print(f"[studio_penjaga] idle, mematikan pod {pod}", flush=True)
    for cmd in (["runpodctl", "stop", "pod", pod], ["runpodctl", "pod", "stop", pod]):
        try:
            if subprocess.run(cmd, timeout=60).returncode == 0:
                return
        except Exception:
            pass
    print("[studio_penjaga] gagal mematikan lewat runpodctl; dashboard PC jadi lapis kedua.", flush=True)


def _jaga():
    time.sleep(300)  # beri waktu boot & unggah pertama
    idle_sejak = time.time()
    while True:
        if _sibuk():
            idle_sejak = time.time()
        elif time.time() - idle_sejak >= _menit() * 60:
            _matikan()
            idle_sejak = time.time()
        time.sleep(30)


if os.environ.get("RUNPOD_POD_ID"):
    threading.Thread(target=_jaga, daemon=True, name="studio_penjaga").start()
