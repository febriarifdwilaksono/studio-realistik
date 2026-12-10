import os

import pytest
from fastapi.testclient import TestClient

from dashboard.app import app
from studio import config, db
from studio_mcp import alat
from tests.bantu import naskah, project_siap


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_data_sementara():
    assert str(config.DATA_DIR) == os.environ["STUDIO_DATA"]


HALAMAN = ["/", "/project", "/project/1", "/persetujuan", "/tokoh", "/suara", "/cacat", "/gpu", "/agen", "/pengaturan", "/panduan"]


@pytest.mark.parametrize("url", HALAMAN)
def test_halaman_tampil(client, url):
    r = client.get(url)
    assert r.status_code == 200, r.text[:500]
    assert "Studio Video Realistik" in r.text
    for sisa in ("Animasi", "LoRA", "Pustaka", "animatic", "Episode"):
        assert sisa not in r.text, (url, sisa)


def test_menu_lama_hilang(client):
    for url in ("/pustaka", "/lora", "/episode/1"):
        assert client.get(url).status_code == 404


def test_beranda_ingatkan_tokoh_dan_suara_belum_siap(client):
    r = client.get("/")
    assert "belum siap produksi" in r.text and "izin" in r.text


def test_video_baru_beri_perintah(client):
    r = client.post("/video/baru", data={"project_id": 1, "topik": "bangkit setelah PHK"})
    assert "/video-baru 1 bangkit setelah PHK" in r.text


def test_atur_durasi_dan_platform_project(client):
    client.post("/project/1", data={"nama": "Resilience", "niche": "resilience", "durasi_menit": "2", "durasi_detik_sisa": "30",
                                     "pl_tiktok": "on", "pl_reels": "on", "caption": "on", "pilar": "Bangkit\nTangguh"})
    p = alat.project_get(1)
    assert p["durasi_detik"] == 150 and p["platform"] == ["tiktok", "reels"] and p["pilar"] == ["Bangkit", "Tangguh"]
    assert p["orientasi"] == ["vertikal"]
    client.post("/project/1", data={"durasi_menit": "1", "durasi_detik_sisa": "0", "pl_youtube": "on", "pl_shorts": "on",
                                     "pl_tiktok": "on", "pl_reels": "on", "caption": "on"})


def test_unggah_tokoh_dan_suara_dengan_izin(client):
    from studio_mcp import media
    import io
    png = alat._png(config.DATA_DIR / "u" / "f.png").read_bytes()
    wav = open(media.suara_contoh(config.DATA_DIR / "u" / "s.wav", 1.0)["file"], "rb").read()
    client.post("/tokoh", data={"id": "1", "nama": "Bi", "deskripsi": "a man", "izin": "on"}, files={"foto": ("wajah.jpg", io.BytesIO(png), "image/jpeg")})
    client.post("/suara", data={"id": "1", "nama": "Suara Bi", "transkrip": "halo", "izin": "on", "seed": "7", "cfg": "2"},
                files={"sampel": ("rekaman.wav", io.BytesIO(wav), "audio/wav")})
    p = alat.project_get(1)
    assert p["tokoh"]["izin"] == 1 and p["tokoh"]["foto"].endswith("foto.jpg")
    assert p["suara"]["izin"] == 1 and p["suara"]["seed"] == 7
    assert client.get(f"/file?p={p['tokoh']['foto']}").status_code == 200
    assert "belum siap produksi" not in client.get("/").text
    assert client.get("/file?p=/etc/passwd").status_code == 404


def test_persetujuan_naskah(client):
    pid = project_siap(durasi=20)
    vid = alat.video_create(pid, "Bangkit lagi")["id"]
    alat.naskah_set(vid, naskah(46), hook="Aku pernah gagal total.")
    gid = alat.gate_request(vid, "G1", "naskah siap")["id"]
    r = client.get(f"/persetujuan/{gid}")
    assert "Aku pernah gagal total." in r.text and "46 kata" in r.text
    assert client.get(f"/video/{vid}").status_code == 200
    r = client.post(f"/persetujuan/{gid}/tolak", data={"catatan": ""})
    assert "Tulis catatan" in r.text
    r = client.post(f"/persetujuan/{gid}/setujui", data={"catatan": "oke"})
    assert "disetujui" in r.text and "/lanjutkan" in r.text
    assert alat.gate_status(vid, "G1")["boleh_lanjut"]
    assert "sudah diputuskan" in client.post(f"/persetujuan/{gid}/tolak", data={"catatan": "telat"}).text


def test_pod_butuh_konfirmasi_dan_batas_biaya(client):
    c = db.connect()
    r = client.post("/gpu/nyalakan", data={})
    assert "konfirmasi" in r.text and db.setting(c, "pod_status") == "mati"
    db.set_setting(c, "batas_harian_usd", "0")
    r = client.post("/gpu/nyalakan", data={"konfirmasi": "ya"})
    assert "Ditolak" in r.text and db.setting(c, "pod_status") == "mati"
    db.set_setting(c, "batas_harian_usd", "5")
    client.post("/gpu/nyalakan", data={"konfirmasi": "ya"})
    assert db.setting(c, "pod_status") == "nyala"
    client.post("/gpu/matikan")
    assert db.setting(c, "pod_status") == "mati"
    c.close()


def test_api_key_tersamar(client):
    rahasia = "rpa_RAHASIA1234567890ABCD"
    client.post("/pengaturan", data={"runpod_api_key": rahasia, "mock": "1", "harga_per_jam": "0.5"})
    r = client.get("/pengaturan")
    assert rahasia not in r.text and "****ABCD" in r.text


def test_akses_luar_butuh_pin():
    with TestClient(app, client=("192.168.1.20", 5000)) as c:
        assert c.get("/", follow_redirects=False).status_code == 403
        os.environ["DASHBOARD_PIN"] = "2468"
        try:
            assert c.get("/", follow_redirects=False).status_code == 303
            c.post("/masuk", data={"pin": "2468"})
            assert c.get("/").status_code == 200
        finally:
            os.environ.pop("DASHBOARD_PIN")


def test_mode_claude_p(client, monkeypatch, tmp_path):
    import re
    import stat
    import sys
    import time
    if sys.platform == "win32":
        palsu = tmp_path / "claude.cmd"
        palsu.write_text("@echo halo dari claude palsu: %~2\r\n")
    else:
        palsu = tmp_path / "claude"
        palsu.write_text("#!/bin/sh\necho halo dari claude palsu: $2\n")
        palsu.chmod(palsu.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    c = db.connect()
    db.set_setting(c, "mode_jalankan", "claude-p")
    r = client.post("/jalankan", data={"aksi": "lanjut", "video_id": 1})
    nama = re.search(r"claude-log/([\d-]+)", r.text).group(1)
    for _ in range(50):
        r = client.get(f"/claude-log/{nama}")
        if r.status_code == 286:
            break
        time.sleep(0.1)
    assert "halo dari claude palsu: /lanjutkan 1" in r.text
    db.set_setting(c, "mode_jalankan", "salin")
    c.close()
