"""Alat media lokal: suara, caption per kata, rakit, ekspor (FFmpeg/librosa sungguhan)."""
import pytest

from studio_mcp import media


def test_timing_kata_mengikuti_durasi():
    k = media.timing_kata([{"teks": "satu dua tiga", "detik": 1.5}, {"teks": "empat lima", "detik": 1.0}])
    assert [x[2] for x in k] == ["satu", "dua", "tiga", "empat", "lima"]
    assert k[0][0] == 0 and abs(k[2][1] - 1.5) < 0.01 and abs(k[3][0] - 1.65) < 0.01 and abs(k[-1][1] - 2.65) < 0.01


def test_srt_dan_ass(tmp_path):
    k = media.timing_kata([{"teks": "aku pernah gagal lalu bangkit lagi", "detik": 3.0}])
    srt = open(media.tulis_srt(k, tmp_path / "a.srt", per_baris=3), encoding="utf-8").read()
    assert srt.startswith("1\n00:00:00,000 --> ") and "aku pernah gagal" in srt
    ass = open(media.tulis_ass(k, tmp_path / "a.ass", 1080, 1920), encoding="utf-8").read()
    assert "PlayResY: 1920" in ass and ass.count("Dialogue:") == 6 and "\\c&H00E5FF&" in ass


def test_suara_mirip_diri_sendiri(tmp_path):
    a = media.suara_contoh(tmp_path / "a.wav", 2.0)["file"]
    assert media.durasi_audio(a) == 2.0
    assert media.kemiripan_suara(a, a)["skor"] > 0.99
    g = media.gabung_audio([a, a], tmp_path / "g.wav", jeda=0.2)
    assert abs(g["durasi"] - 4.2) < 0.01 and g["mulai_segmen"] == [0.0, 2.2]


def test_rakit_dan_ekspor_dengan_batas_durasi(tmp_path):
    klip = [media.video_contoh(tmp_path / f"k{i}.mp4", 1.0, 480, 832)["file"] for i in range(2)]
    a = media.suara_contoh(tmp_path / "a.wav", 2.0)["file"]
    m = media.rakit_master([{"file": klip[0], "bingkai": "medium", "detik": 0.9}, {"file": klip[1], "bingkai": "dekat", "detik": 0.9}],
                           a, tmp_path / "m.mp4", 1080, 1920)
    assert (m["lebar"], m["tinggi"]) == (1080, 1920) and 1.5 < m["durasi"] < 2.3
    ass = media.tulis_ass(media.timing_kata([{"teks": "halo semua", "detik": 1.8}]), tmp_path / "c.ass", 1080, 1920)
    e = media.ekspor(m["file"], tmp_path / "e.mp4", 1080, 1920, ass)
    assert (e["lebar"], e["tinggi"]) == (1080, 1920)
    with pytest.raises(media.GagalMedia, match="batas platform"):
        media.ekspor(m["file"], tmp_path / "x.mp4", 1080, 1920, "", maks_detik=1)


def test_frame_dan_metrik(tmp_path):
    v = media.video_contoh(tmp_path / "v.mp4", 2.0)["file"]
    f = media.ambil_frame(v, 4)
    assert len(f["frame"]) == 4
    assert "flicker_frame" in media.metrik_qc(v)
