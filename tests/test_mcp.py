"""Alur talking head lengkap lewat tool studio-mcp (mode mock: tanpa GPU, tanpa biaya; media lokal sungguhan)."""
import asyncio
import json

import pytest

from studio import db
from studio_mcp import alat, comfy, media
from studio_mcp.server import mcp
from tests.bantu import naskah, project_siap, setujui


def test_semua_tool_terdaftar():
    nama = {t.name for t in asyncio.run(mcp.list_tools())}
    wajib = {"project_get", "video_create", "naskah_set", "gate_request", "gate_auto", "suara_buat", "suara_nilai",
             "wajah_buat", "caption_buat", "master_rakit", "ekspor_platform", "pod_start", "pod_stop", "cost_summary",
             "comfy_run", "defect_add", "activity_add"}
    assert wajib <= nama
    assert not ({"episode_create", "shot_upsert", "animatic_build", "library_add"} & nama)  # sisa studio animasi sudah dibuang


def test_project_pertama_resilience():
    c = db.connect(); db.init(c)
    from studio import seed
    seed.isi(c)
    p = c.execute("SELECT * FROM projects ORDER BY id LIMIT 1").fetchone()
    c.close()
    assert "resilience" in p["niche"] and json.loads(p["platform"]) == ["youtube", "shorts", "tiktok", "reels"]
    r = alat.project_get(p["id"])
    assert r["orientasi"] == ["vertikal", "horizontal"] and r["target_kata"] == 138


def test_naskah_dicek_panjangnya():
    pid = project_siap(durasi=20)  # 20 dtk = 46 kata
    vid = alat.video_create(pid, "Uji panjang")["id"]
    with pytest.raises(alat.Tolak, match="target 46"):
        alat.naskah_set(vid, naskah(20))
    with pytest.raises(alat.Tolak, match="Maks 40"):
        alat.naskah_set(vid, naskah(46, per_segmen=46))
    with pytest.raises(alat.Tolak, match="bingkai"):
        alat.naskah_set(vid, [{"teks": "x " * 30, "bingkai": "lebar"}])
    r = alat.naskah_set(vid, naskah(46))
    assert r["kata"] == 46 and r["segmen"] == 3


def test_durasi_per_video_bisa_beda():
    pid = project_siap(durasi=60)
    r = alat.video_create(pid, "Video panjang", durasi_detik=300)
    assert r["durasi_detik"] == 300 and r["target_kata"] == 690
    with pytest.raises(alat.Tolak):
        alat.video_create(pid, "terlalu pendek", durasi_detik=5)


def test_produksi_ditolak_tanpa_izin_dan_tanpa_g1():
    pid = project_siap()
    vid = alat.video_create(pid, "Uji izin")["id"]
    alat.naskah_set(vid, naskah(46))
    with pytest.raises(alat.Tolak, match="G1"):
        alat.suara_buat(vid, 1)
    c = db.connect()
    c.execute("UPDATE tokoh SET izin=0 WHERE id=(SELECT tokoh_id FROM projects WHERE id=?)", (pid,)); c.commit(); c.close()
    alat.gate_request(vid, "G1", "naskah siap")
    setujui(vid, "G1")
    with pytest.raises(alat.Tolak, match="izin pemakaian wajah"):
        alat.suara_buat(vid, 1)


def test_alur_lengkap_sampai_ekspor_empat_platform():
    pid = project_siap(durasi=20)
    vid = alat.video_create(pid, "Bangkit setelah gagal", "gagal usaha")["id"]
    alat.naskah_set(vid, naskah(46), hook="Aku pernah bangkrut dua kali.")
    g = alat.gate_request(vid, "G1", "hook + 3 segmen")
    assert g["status"] == "menunggu" and alat.video_get(vid)["status"] == "menunggu"
    setujui(vid, "G1")
    for s in alat.segmen_list(vid):
        r = alat.suara_buat(vid, s["urutan"])
        assert r["detik"] > 1
        assert alat.suara_nilai(vid, s["urutan"])["lulus"]
    narasi = alat.narasi_gabung(vid)
    assert len(narasi["mulai_segmen"]) == 3
    alat.gate_auto(vid, "G2", True, "mirip")
    for s in alat.segmen_list(vid):
        for o in ("vertikal", "horizontal"):
            alat.wajah_buat(vid, s["urutan"], o)
    alat.gate_auto(vid, "G3", True, "bibir sinkron")
    assert alat.caption_buat(vid)["kata"] == 46
    m = alat.master_rakit(vid)
    assert (m["vertikal"]["lebar"], m["vertikal"]["tinggi"]) == (1080, 1920)
    assert (m["horizontal"]["lebar"], m["horizontal"]["tinggi"]) == (1920, 1080)
    assert abs(m["vertikal"]["durasi"] - narasi["durasi"]) < 0.5
    e = alat.ekspor_platform(vid)
    assert set(e) == {"youtube", "shorts", "tiktok", "reels"}
    assert (e["tiktok"]["lebar"], e["tiktok"]["tinggi"]) == (1080, 1920)
    assert (e["youtube"]["lebar"], e["youtube"]["tinggi"]) == (1920, 1080)
    v = alat.video_get(vid)
    assert v["fase"] == 5 and set(v["ekspor"]) == set(e)


def test_hanya_vertikal_tidak_render_horizontal():
    pid = project_siap(platform=("tiktok", "reels"))
    assert alat.project_get(pid)["orientasi"] == ["vertikal"]


def test_gate_auto_tiga_kali_gagal_ditandai():
    pid = project_siap()
    vid = alat.video_create(pid, "Uji QC")["id"]
    for _ in range(2):
        assert not alat.gate_auto(vid, "G3", False, "bibir telat")["ditandai"]
    r = alat.gate_auto(vid, "G3", False, "bibir telat")
    assert r["ditandai"] and alat.video_get(vid)["status"] == "ditandai"
    with pytest.raises(alat.Tolak):
        alat.gate_auto(vid, "G1", True, "x")
    with pytest.raises(alat.Tolak):
        alat.gate_request(vid, "G2", "x")


def test_pod_tidak_bisa_nyala_tanpa_izin_bi():
    c = db.connect(); db.init(c); db.set_setting(c, "izin_pod_sampai", ""); c.close()
    with pytest.raises(alat.Tolak, match="izin"):
        alat.pod_start()


def test_s2v_disambung_per_77_frame():
    wf = comfy.bangun_s2v({"foto": "a.png", "audio": "a.wav", "prompt": "p", "lebar": 480, "tinggi": 832,
                           "frames": 16 * 12 + 1, "seed": 1, "awalan": "x"})
    jenis = [v["class_type"] for v in wf.values()]
    assert jenis.count("WanSoundImageToVideo") == 1 and jenis.count("WanSoundImageToVideoExtend") == 2  # 193 frame = 3 potongan
    for k, v in wf.items():
        for x in v["inputs"].values():
            if isinstance(x, list) and len(x) == 2 and isinstance(x[0], str):
                assert x[0] in wf, (k, x)


def test_defect_jenis_talking_head():
    assert alat.defect_add("bibir tidak sinkron", "telat 3 frame")["id"]
    with pytest.raises(alat.Tolak):
        alat.defect_add("jari", "x")


def test_database_animasi_lama_disisihkan(tmp_path):
    import sqlite3
    f = tmp_path / "studio.db"
    c = sqlite3.connect(f); c.execute("CREATE TABLE episodes (id INTEGER)"); c.execute("CREATE TABLE activity (episode_id INTEGER)"); c.commit(); c.close()
    c = db.connect(f); db.init(c)
    assert c.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0
    c.close()
    assert len(list(tmp_path.glob("studio-animasi-lama-*.db"))) == 1
