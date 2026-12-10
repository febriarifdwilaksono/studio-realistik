"""File agen, skill, dan slash command lengkap dan konsisten dengan studio-mcp."""
import asyncio
import re
from pathlib import Path

from studio.perusahaan import AGEN
from studio_mcp.server import mcp

ROOT = Path(__file__).resolve().parent.parent / ".claude"
TOOLS = {t.name for t in asyncio.run(mcp.list_tools())}
SKILL_WAJIB = {"riset-resilience", "naskah-talking-head", "suara-kloning", "wajah-bicara", "qc-talking-head",
               "edit-ekspor", "publikasi-platform"}


def kepala(teks):
    m = re.match(r"---\n(.*?)\n---\n", teks, re.S)
    assert m, "frontmatter hilang"
    return dict(b.split(": ", 1) for b in m.group(1).splitlines() if ": " in b)


def test_semua_agen_ada_dan_tool_valid():
    file = {f.stem for f in (ROOT / "agents").glob("*.md")}
    assert file == {a[1] for a in AGEN}  # tidak ada agen animasi tersisa
    for _, nama, _, skill in AGEN:
        teks = (ROOT / "agents" / f"{nama}.md").read_text(encoding="utf-8")
        k = kepala(teks)
        assert k["name"] == nama
        for t in k["tools"].split(", "):
            if t.startswith("mcp__studio__"):
                assert t.removeprefix("mcp__studio__") in TOOLS, (nama, t)
        for bagian in ("## Input", "## Output", "## Kriteria lulus", "## Kapan berhenti"):
            assert bagian in teks, (nama, bagian)
        for s in skill:
            assert (ROOT / "skills" / s / "SKILL.md").exists(), (nama, s)


def test_skill_wajib_dan_tanpa_sisa_animasi():
    assert {d.name for d in (ROOT / "skills").iterdir()} == SKILL_WAJIB
    for s in SKILL_WAJIB:
        k = kepala((ROOT / "skills" / s / "SKILL.md").read_text(encoding="utf-8"))
        assert k["name"] == s and k["description"]
    semua = " ".join(f.read_text(encoding="utf-8").lower() for f in ROOT.rglob("*.md"))
    for kata in ("animatic", "keyframe", "beat sheet", "tanpa dialog", "episode"):
        assert kata not in semua, kata


def test_slash_command():
    for c in ("video-baru", "lanjutkan", "status", "qc"):
        assert (ROOT / "commands" / f"{c}.md").exists()
    teks = (ROOT / "commands" / "video-baru.md").read_text(encoding="utf-8")
    assert "gate_request" in teks and "BERHENTI" in teks


def test_label_ai_wajib_di_publikasi():
    teks = (ROOT / "skills" / "publikasi-platform" / "SKILL.md").read_text(encoding="utf-8")
    for p in ("YouTube", "TikTok", "Instagram"):
        assert p in teks
    assert "label" in teks.lower()
