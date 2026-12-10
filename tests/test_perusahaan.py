"""M3: file agen, skill, dan slash command lengkap dan konsisten dengan studio-mcp."""
import asyncio
import re
from pathlib import Path

from studio.perusahaan import AGEN
from studio_mcp.server import mcp

ROOT = Path(__file__).resolve().parent.parent / ".claude"
TOOLS = {t.name for t in asyncio.run(mcp.list_tools())}
SKILL_WAJIB = {"narasi", "musik-beatmap", "sutradara-blocking", "kontinuitas", "prompt-keyframe", "prompt-gerak",
               "qc-gambar", "qc-video", "finishing", "edit-ffmpeg", "publisher"}


def kepala(teks):
    m = re.match(r"---\n(.*?)\n---\n", teks, re.S)
    assert m, "frontmatter hilang"
    return dict(b.split(": ", 1) for b in m.group(1).splitlines() if ": " in b)


def test_semua_agen_ada_dan_tool_valid():
    for _, nama, _, skill in AGEN:
        f = ROOT / "agents" / f"{nama}.md"
        assert f.exists(), nama
        k = kepala(f.read_text(encoding="utf-8"))
        assert k["name"] == nama
        for t in k["tools"].split(", "):
            if t.startswith("mcp__studio__"):
                assert t.removeprefix("mcp__studio__") in TOOLS, (nama, t)
        teks = f.read_text(encoding="utf-8")
        for bagian in ("## Input", "## Output", "## Kriteria lulus", "## Kapan berhenti"):
            assert bagian in teks, (nama, bagian)
        for s in skill:
            assert (ROOT / "skills" / s / "SKILL.md").exists(), (nama, s)


def test_skill_wajib():
    for s in SKILL_WAJIB:
        k = kepala((ROOT / "skills" / s / "SKILL.md").read_text(encoding="utf-8"))
        assert k["name"] == s and k["description"]


def test_slash_command():
    for c in ("episode-baru", "lanjutkan", "status", "qc"):
        assert (ROOT / "commands" / f"{c}.md").exists()
    teks = (ROOT / "commands" / "episode-baru.md").read_text(encoding="utf-8")
    assert "gate_request" in teks and "BERHENTI" in teks
