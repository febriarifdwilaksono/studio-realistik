import asyncio
import json

import pytest

from studio import db
from studio_mcp import alat
from studio_mcp.server import mcp


def panggil(nama, **arg):
    try:
        r = asyncio.run(mcp.call_tool(nama, arg))
    except Exception as e:
        raise RuntimeError(str(e)) from e
    if getattr(r, "is_error", False) or getattr(r, "isError", False):
        raise RuntimeError(r.content[0].text)
    teks = r.content[0].text if r.content else "null"
    return json.loads(teks) if teks[:1] in "{[" else teks


def test_semua_tool_brief_terdaftar():
    nama = {t.name for t in asyncio.run(mcp.list_tools())}
    wajib = {"episode_create", "episode_get", "episode_update", "shot_upsert", "shot_list", "asset_register",
             "gate_request", "gate_status", "library_list", "library_get", "library_add", "music_analyze",
             "music_trim", "frames_extract", "qc_metrics", "identity_score", "animatic_build", "ffmpeg_cut",
             "ffmpeg_concat", "audio_mix", "loop_check", "pod_status", "pod_start", "pod_stop", "pod_create",
             "cost_summary", "comfy_upload_image", "comfy_run", "comfy_wait", "comfy_download", "defect_add",
             "activity_add"}
    assert wajib <= nama


def test_alur_episode_sampai_g1_terlihat_di_db():
    e = panggil("episode_create", judul="Uji MCP", tema="haru")
    eid = e["id"]
    panggil("episode_update", episode_id=eid, perubahan={"logline": "Anak + payung + peduli", "fase": 1,
                                                          "skor_rubrik": {"universal": 5}})
    panggil("shot_upsert", episode_id=eid, urutan=1, data={"durasi_ketukan": 2, "durasi_detik": 1.5, "jenis": "wide"})
    panggil("shot_upsert", episode_id=eid, urutan=1, data={"jenis": "close-up"})
    assert len(alat.shot_list(eid)) == 1
    g = panggil("gate_request", episode_id=eid, gate="G1", ringkasan="Cerita siap")
    assert g["status"] == "menunggu"
    assert panggil("gate_status", episode_id=eid, gate="G1")["boleh_lanjut"] is False
    c = db.connect()
    assert c.execute("SELECT status FROM episodes WHERE id=?", (eid,)).fetchone()[0] == "menunggu"
    c.execute("UPDATE gates SET status='disetujui' WHERE id=?", (g["id"],))
    c.commit()
    c.close()
    assert panggil("gate_status", episode_id=eid, gate="G1")["boleh_lanjut"] is True
    ep = panggil("episode_get", episode_id=eid)
    assert ep["skor_rubrik"] == {"universal": 5} and ep["shots"][0]["jenis"] == "close-up"


def test_gate_auto_tiga_kali_gagal_ditandai():
    eid = alat.episode_create("Uji G3")["id"]
    for i in range(2):
        assert alat.gate_auto(eid, "G3", False, "jari")["ditandai"] is False
    assert alat.gate_auto(eid, "G3", False, "jari")["ditandai"] is True
    with pytest.raises(alat.Tolak):
        alat.gate_auto(eid, "G1", True, "x")


def test_pod_tidak_bisa_nyala_tanpa_izin_bi():
    alat.pod_stop()
    with pytest.raises(RuntimeError, match="izin"):
        panggil("pod_start")
    alat.izinkan_pod(5)
    assert panggil("pod_start")["status"] == "nyala"
    assert alat.pod_status()["izin_aktif"] is False  # izin sekali pakai
    alat.pod_idle_tick(99)
    assert alat.pod_status()["status"] == "mati"


def test_comfy_mock(tmp_path):
    alat.izinkan_pod(5)
    alat.pod_start()
    with pytest.raises(alat.Tolak, match="4n\\+1"):
        alat.comfy_run("wan22_flf2v_draft", {"frames": 50})
    with pytest.raises(alat.Tolak, match="kurang"):
        alat.comfy_run("wan22_flf2v_draft", {"frames": 33, "prompt": "x"})
    p = {"frames": 33, "prompt": "x", "negative": "y", "seed": 1, "width": 480, "height": 832,
         "start_image": "a.png", "end_image": "b.png"}
    job = alat.comfy_run("wan22_flf2v_draft", p)["job_id"]
    assert alat.comfy_wait(job)["status"] == "selesai"
    f = alat.comfy_download(job, str(tmp_path))["file"]
    assert f.endswith(".mp4")
    alat.pod_stop()


def test_pustaka_musik_wajib_lisensi():
    with pytest.raises(alat.Tolak):
        alat.library_add("musik", "Lagu tanpa lisensi")
    assert alat.library_add("musik", "Lagu", {"bpm": 90}, lisensi="CC0")["id"]
    assert alat.defect_add("jari", "uji")["id"]
