"""M5: pabrik GPU. Jalur RunPod asli dites dengan klien palsu (tanpa jaringan, tanpa biaya)."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from studio import config, db
from studio_mcp import alat, comfy, runpod

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def asli(monkeypatch):
    """Matikan mock + ganti panggilan HTTP RunPod dengan pencatat."""
    monkeypatch.setenv("STUDIO_MOCK", "0")
    panggilan = []

    def buat_pod(nama, gpu, cloud="SECURE", volume_id="", disk=60, data_center=""):
        panggilan.append(("buat", gpu, cloud, volume_id))
        return {"id": "abc123", "status": "RUNNING", "cost": 0.74}

    monkeypatch.setattr(runpod, "buat_pod", buat_pod)
    monkeypatch.setattr(runpod, "aksi_pod", lambda pid, a: panggilan.append((a, pid)) or {"id": pid, "cost": 0.74})
    monkeypatch.setattr(runpod, "lihat_pod", lambda pid: {"id": pid, "status": "RUNNING", "cost": 0.74})
    c = db.connect(); db.init(c)
    db.set_setting(c, "pod_id", ""); db.set_setting(c, "pod_status", "mati"); db.set_setting(c, "runpod_volume_id", "vol9")
    c.close()
    yield panggilan
    c = db.connect()
    c.execute("DELETE FROM pod_sessions WHERE catatan='runpod'"); c.commit()
    db.set_setting(c, "pod_status", "mati"); db.set_setting(c, "pod_id", "")
    c.close()


def test_runpod_tanpa_izin_tidak_memanggil_api(asli):
    with pytest.raises(alat.Tolak, match="izin"):
        alat.pod_start()
    assert asli == []


def test_runpod_buat_lalu_stop_lalu_start_lagi(asli):
    alat.izinkan_pod(5)
    r = alat.pod_start()
    assert r["pod_id"] == "abc123" and r["comfy_url"] == "https://abc123-8188.proxy.runpod.net"
    assert asli[0] == ("buat", "RTX 4090 24 GB", "SECURE", "vol9")
    alat.pod_stop("uji")
    assert ("stop", "abc123") in asli
    alat.izinkan_pod(5)
    alat.pod_start()
    assert ("start", "abc123") in asli  # pod lama dinyalakan lagi, bukan buat baru (volume tetap)


def test_penjaga_mematikan_saat_biaya_lewat_batas(asli):
    alat.izinkan_pod(5)
    alat.pod_start()
    c = db.connect()
    lalu = (datetime.now(timezone.utc) - timedelta(hours=10)).isoformat(timespec="seconds")
    c.execute("UPDATE pod_sessions SET mulai=? WHERE selesai IS NULL", (lalu,)); c.commit()
    c.close()
    r = alat.penjaga_tick()
    assert r["aksi"] == "mati"
    assert ("stop", "abc123") in asli
    assert alat.pod_status()["status"] == "mati"


def test_placeholder_angka_tetap_angka():
    wf = {"a": {"inputs": {"seed": "{{seed}}", "text": "kucing {{aksi}}"}}, "_info": "x"}
    hasil = comfy.isi(wf, {"seed": 42, "aksi": "melompat"})
    assert hasil == {"a": {"inputs": {"seed": 42, "text": "kucing melompat"}}}
    with pytest.raises(ValueError):
        comfy.isi(wf, {"seed": 1})


@pytest.mark.parametrize("nama", sorted(alat.TEMPLATE_COMFY))
def test_template_valid(nama):
    wf = comfy.muat_template(nama)
    node = {k: v for k, v in wf.items() if not k.startswith("_")}
    for k, v in node.items():
        assert "class_type" in v
        for x in v["inputs"].values():
            if isinstance(x, list) and len(x) == 2 and isinstance(x[0], str):
                assert x[0] in node, (nama, k, x)  # semua sambungan menunjuk node yang ada
    if nama.startswith("wan22"):
        assert comfy.placeholder(wf) >= {"frames", "start_image", "end_image", "seed", "prompt"}


def test_model_di_template_ada_di_setup_volume():
    daftar = {l.split()[-1].rsplit("/", 1)[-1] for l in (ROOT / "scripts/models.txt").read_text().splitlines() if l and not l.startswith("#")}
    for nama in alat.TEMPLATE_COMFY:
        s = json.dumps(comfy.muat_template(nama))
        for kunci in ("unet_name", "clip_name", "vae_name", "model_name"):
            for v in comfy.json.loads(s).values():
                if isinstance(v, dict) and kunci in v.get("inputs", {}):
                    assert v["inputs"][kunci] in daftar, (nama, v["inputs"][kunci])


def test_penjaga_pod_bisa_dimuat():
    src = (ROOT / "scripts/studio_penjaga/__init__.py").read_text()
    compile(src, "studio_penjaga", "exec")
    assert "runpodctl" in src and "queue" in src
