"""studio-mcp: MCP server lokal (stdio). Didaftarkan di .mcp.json, dipanggil Claude Code.

Jalankan manual: uv run python -m studio_mcp.server
"""
from mcp.server.mcpserver import MCPServer

from . import alat

mcp = MCPServer(
    "studio",
    instructions=(
        "Peralatan kantor Studio Animasi AI. SQLite adalah sumber kebenaran: tulis semua keputusan, seed, "
        "QC, dan biaya lewat tool ini. Di gerbang manusia (G1, G2, G5) panggil gate_request lalu BERHENTI. "
        "Pod GPU hanya bisa dinyalakan setelah Bi memberi izin di dashboard."
    ),
)

TOOLS = [
    # episode
    alat.episode_create, alat.episode_list, alat.episode_get, alat.episode_update, alat.shot_upsert, alat.shot_list, alat.asset_register,
    # gerbang
    alat.gate_request, alat.gate_status, alat.gate_auto,
    # pustaka
    alat.library_list, alat.library_get, alat.library_add,
    # musik
    alat.music_analyze, alat.music_trim,
    # QC
    alat.frames_extract, alat.qc_metrics, alat.identity_score, alat.qc_record,
    # edit
    alat.animatic_build, alat.ffmpeg_cut, alat.ffmpeg_concat, alat.audio_mix, alat.loop_check,
    # GPU
    alat.pod_status, alat.pod_start, alat.pod_stop, alat.pod_create, alat.cost_summary,
    # ComfyUI
    alat.comfy_upload_image, alat.comfy_run, alat.comfy_wait, alat.comfy_download,
    # log
    alat.defect_add, alat.activity_add,
]

for f in TOOLS:
    mcp.tool()(f)


def main():
    mcp.run("stdio")


if __name__ == "__main__":
    main()
