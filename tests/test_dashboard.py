import os

import pytest
from fastapi.testclient import TestClient

from dashboard.app import app
from studio import config, db


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_data_sementara():
    assert str(config.DATA_DIR) == os.environ["STUDIO_DATA"]


HALAMAN = ["/", "/persetujuan", "/pustaka", "/pustaka?kategori=musik", "/pustaka?kategori=gerakan",
           "/cacat", "/gpu", "/lora", "/agen", "/pengaturan", "/panduan", "/episode/1", "/persetujuan/1"]


@pytest.mark.parametrize("url", HALAMAN)
def test_halaman_tampil(client, url):
    r = client.get(url)
    assert r.status_code == 200, r.text[:500]
    assert "Studio Animasi" in r.text


def test_episode_tidak_ada(client):
    assert client.get("/episode/999").status_code == 404


def test_mulai_episode_baru_beri_perintah(client):
    r = client.post("/episode/baru", data={"tema": "persahabatan"})
    assert "/episode-baru persahabatan" in r.text


def test_tolak_wajib_catatan_lalu_setujui(client):
    c = db.connect()
    gid = c.execute("SELECT id FROM gates WHERE status='menunggu' ORDER BY id LIMIT 1").fetchone()[0]
    r = client.post(f"/persetujuan/{gid}/tolak", data={"catatan": ""})
    assert "Tulis catatan" in r.text
    assert c.execute("SELECT status FROM gates WHERE id=?", (gid,)).fetchone()[0] == "menunggu"
    r = client.post(f"/persetujuan/{gid}/setujui", data={"catatan": "oke"})
    assert "disetujui" in r.text
    assert c.execute("SELECT status FROM gates WHERE id=?", (gid,)).fetchone()[0] == "disetujui"
    r = client.post(f"/persetujuan/{gid}/tolak", data={"catatan": "telat"})
    assert "sudah diputuskan" in r.text
    c.close()


def test_pod_butuh_konfirmasi_dan_batas_biaya(client):
    c = db.connect()
    r = client.post("/gpu/nyalakan", data={})
    assert "konfirmasi" in r.text and db.setting(c, "pod_status") == "mati"
    db.set_setting(c, "batas_harian_usd", "0")
    r = client.post("/gpu/nyalakan", data={"konfirmasi": "ya"})
    assert "Ditolak" in r.text and db.setting(c, "pod_status") == "mati"
    db.set_setting(c, "batas_harian_usd", "5")
    r = client.post("/gpu/nyalakan", data={"konfirmasi": "ya"})
    assert db.setting(c, "pod_status") == "nyala"
    client.post("/gpu/matikan")
    assert db.setting(c, "pod_status") == "mati"
    c.close()


def test_api_key_tersamar(client):
    rahasia = "rpa_RAHASIA1234567890ABCD"
    client.post("/pengaturan", data={"runpod_api_key": rahasia, "mock": "1", "harga_per_jam": "0.5"})
    r = client.get("/pengaturan")
    assert rahasia not in r.text
    assert "****ABCD" in r.text
    c = db.connect()
    assert db.setting(c, "harga_per_jam") == "0.5"
    c.close()


def test_pustaka_tambah(client):
    client.post("/pustaka", data={"kategori": "lokasi", "nama": "Taman kota", "lisensi": "buatan sendiri"})
    assert "Taman kota" in client.get("/pustaka?kategori=lokasi").text


def test_akses_luar_butuh_pin():
    with TestClient(app, client=("192.168.1.20", 5000)) as c:
        r = c.get("/", follow_redirects=False)
        assert r.status_code == 403
        os.environ["DASHBOARD_PIN"] = "2468"
        try:
            assert c.get("/", follow_redirects=False).status_code == 303
            c.post("/masuk", data={"pin": "2468"})
            assert c.get("/").status_code == 200
        finally:
            os.environ.pop("DASHBOARD_PIN")


def test_mode_claude_p(client, monkeypatch, tmp_path):
    import stat
    import sys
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
    r = client.post("/jalankan", data={"aksi": "lanjut", "episode_id": 1})
    assert "claude-log/" in r.text
    import re, time
    nama = re.search(r"claude-log/([\d-]+)", r.text).group(1)
    for _ in range(50):
        r = client.get(f"/claude-log/{nama}")
        if r.status_code == 286:
            break
        time.sleep(0.1)
    assert "halo dari claude palsu: /lanjutkan 1" in r.text
    db.set_setting(c, "mode_jalankan", "salin")
    c.close()
