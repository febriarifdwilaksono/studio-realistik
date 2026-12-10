"""M4: alat media lokal sungguhan (FFmpeg, librosa, OpenCV, PySceneDetect)."""
import pytest

from studio_mcp import alat, media


@pytest.fixture(scope="module")
def bahan(tmp_path_factory):
    d = tmp_path_factory.mktemp("media")
    lagu = media.lagu_contoh(d / "lagu.wav", bpm=90, detik=20)["file"]
    v1 = media.video_contoh(d / "a.mp4", detik=2)["file"]
    v2 = media.video_contoh(d / "b.mp4", detik=2)["file"]
    return d, lagu, v1, v2


def test_beat_map(bahan):
    d, lagu, *_ = bahan
    r = alat.music_analyze(lagu, 90)
    assert 85 <= r["bpm"] <= 95
    assert len(r["ketukan"]) >= 25 and r["downbeat"]
    t = alat.music_trim(lagu, 1.0, 16.0, str(d / "potong.m4a"))
    assert media.Path(t["file"]).exists()


def test_qc_frame_metrik_loop(bahan):
    d, _, v1, _ = bahan
    fr = alat.frames_extract(v1, 4, str(d / "fr"))["frame"]
    assert len(fr) == 4
    m = alat.qc_metrics(v1)
    assert m["frame"] == 32 and "flicker_frame" in m
    assert "lulus" in alat.loop_check(v1)


def test_edit_sambung_dan_audio(bahan):
    d, lagu, v1, v2 = bahan
    potong = alat.ffmpeg_cut(v1, 0.5, 1.0, str(d / "cut.mp4"))["file"]
    s = alat.ffmpeg_concat([potong, v2], str(d / "gabung.mp4"), grain=4)
    assert (s["lebar"], s["tinggi"]) == (1080, 1920)
    assert 2.8 <= s["durasi"] <= 3.2
    a = alat.audio_mix(s["file"], lagu, str(d / "final.mp4"))
    assert media.Path(a["file"]).exists()


def test_animatic_dari_shot_list(bahan):
    d, lagu, *_ = bahan
    eid = alat.episode_create("Uji animatic")["id"]
    for i, dur in enumerate([1.5, 2.0, 1.0], 1):
        alat.shot_upsert(eid, i, {"durasi_detik": dur, "jenis": "wide", "blocking": f"aksi {i}"})
    r = alat.animatic_build(eid, lagu)
    assert r["shot"] == 3 and r["dengan_musik"]
    assert 4.3 <= r["durasi"] <= 4.7
    assert alat.episode_get(eid)["animatic_path"] == r["file"]
