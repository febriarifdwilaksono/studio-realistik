"""Klien RunPod REST v2 (https://api.runpod.io/v2). Hanya dipanggil oleh studio_mcp.alat
SETELAH pemeriksaan izin Bi & batas biaya. Tidak pernah mencetak API key."""
import httpx

from studio import config

BASE = "https://api.runpod.io/v2"
# Template resmi ComfyUI (CUDA 12.8, RTX 4090 / A6000 / L40). Diverifikasi Agu 2026; cek ulang kalau gagal.
IMAGE_COMFY = "runpod/comfyui:cuda12.8"
PORTS = ["8188/http", "8888/http", "22/tcp"]


class GagalRunPod(Exception):
    pass


def _kunci() -> str:
    k = config.env("RUNPOD_API_KEY")
    if not k:
        raise GagalRunPod("RUNPOD_API_KEY belum diisi. Isi di dashboard > Pengaturan.")
    return k


def _req(metode: str, path: str, **kw) -> dict:
    with httpx.Client(timeout=30) as c:
        r = c.request(metode, BASE + path, headers={"Authorization": f"Bearer {_kunci()}"}, **kw)
    if r.status_code >= 400:
        try:
            e = r.json()
            pesan = f"{e.get('title', '')}: {e.get('detail', '')}"
        except ValueError:
            pesan = r.text[:300]
        raise GagalRunPod(f"RunPod {r.status_code} {pesan}".strip())
    return r.json() if r.content else {}


def buat_pod(nama: str, gpu: str, cloud: str = "SECURE", volume_id: str = "", disk: int = 60,
             data_center: str = "") -> dict:
    body = {"name": nama, "image": IMAGE_COMFY, "cloud": cloud, "gpu": {"id": gpu, "count": 1},
            "disk": disk, "ports": PORTS, "env": {}}
    if volume_id:
        body["mounts"] = {"network": [{"volumeId": volume_id, "path": "/workspace"}]}
    if data_center:
        body["dataCenterIds"] = [data_center]
    return _req("POST", "/pods", json=body)


def lihat_pod(pod_id: str) -> dict:
    return _req("GET", f"/pods/{pod_id}")


def aksi_pod(pod_id: str, aksi: str) -> dict:
    if aksi not in ("start", "stop"):
        raise GagalRunPod("Aksi pod hanya start/stop.")
    return _req("POST", f"/pods/{pod_id}/action", json={"action": aksi})


def hapus_pod(pod_id: str) -> dict:
    return _req("DELETE", f"/pods/{pod_id}")


def buat_volume(nama: str, ukuran_gb: int, data_center: str) -> dict:
    return _req("POST", "/network-volumes", json={"name": nama, "size": ukuran_gb, "dataCenterId": data_center})


def url_comfy(pod_id: str) -> str:
    """URL proxy publik ComfyUI. PERHATIAN: tanpa login; siapa pun yang tahu URL bisa memakainya."""
    return f"https://{pod_id}-8188.proxy.runpod.net"
