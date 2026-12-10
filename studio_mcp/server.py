"""studio-mcp: MCP server lokal (stdio). Didaftarkan di .mcp.json, dipanggil Claude Code.

Jalankan manual: uv run python -m studio_mcp.server
"""
from mcp.server.mcpserver import MCPServer

from . import alat

mcp = MCPServer(
    "studio",
    instructions=(
        "Peralatan Studio Video Realistik (talking head, tokoh orang asli, suara kloning). SQLite adalah sumber "
        "kebenaran: tulis naskah, seed, QC, dan biaya lewat tool ini. Di gerbang manusia (G1 naskah, G4 video akhir) "
        "panggil gate_request lalu BERHENTI. Pod GPU hanya bisa dinyalakan setelah Bi memberi izin di dashboard. "
        "Suara dan wajah hanya boleh dibuat dari tokoh/suara yang sudah dicentang izinnya."
    ),
)

TOOLS = [
    # project & video
    alat.project_list, alat.project_get,
    alat.video_create, alat.video_list, alat.video_get, alat.video_update,
    alat.naskah_set, alat.segmen_list, alat.segmen_update, alat.asset_register,
    # gerbang & QC
    alat.gate_request, alat.gate_status, alat.gate_auto, alat.qc_record,
    # produksi
    alat.suara_buat, alat.suara_nilai, alat.narasi_gabung, alat.wajah_buat,
    alat.frames_extract, alat.qc_metrics, alat.identity_score,
    # edit & ekspor
    alat.caption_buat, alat.master_rakit, alat.ekspor_platform,
    # GPU
    alat.pod_status, alat.pod_start, alat.pod_stop, alat.pod_create, alat.cost_summary,
    # ComfyUI (tingkat rendah)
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
