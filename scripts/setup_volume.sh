#!/usr/bin/env bash
# Jalankan SEKALI di terminal Jupyter pod (port 8888) dengan network volume terpasang di /workspace.
# Mengunduh model gratis (Hugging Face), memasang node RIFE, dan penjaga idle (auto-stop).
#   bash setup_volume.sh          -> unduh semua
#   bash setup_volume.sh --cek    -> hanya cek URL masih ada (tanpa unduh)
set -euo pipefail
COMFY=/workspace/runpod-slim/ComfyUI
DIR="$(cd "$(dirname "$0")" && pwd)"
CEK=${1:-}
[ -d "$COMFY" ] || { echo "ComfyUI belum ada di $COMFY. Tunggu pod selesai boot pertama."; exit 1; }

gagal=0
while read -r folder repo path; do
  [[ -z "$folder" || "$folder" == \#* ]] && continue
  url="https://huggingface.co/$repo/resolve/main/$path"
  tujuan="$COMFY/models/$folder/$(basename "$path")"
  if ! curl -sfIL "$url" >/dev/null; then echo "HILANG: $url"; gagal=1; continue; fi
  [ "$CEK" = "--cek" ] && { echo "ada: $(basename "$path")"; continue; }
  if [ -s "$tujuan" ]; then echo "sudah ada: $(basename "$path")"; continue; fi
  mkdir -p "$(dirname "$tujuan")"
  echo "unduh: $(basename "$path")"
  curl -fL --retry 3 -C - -o "$tujuan.part" "$url" && mv "$tujuan.part" "$tujuan"
done < "$DIR/models.txt"
[ $gagal = 1 ] && { echo "Ada model yang hilang dari Hugging Face. Perbarui scripts/models.txt."; exit 1; }
[ "$CEK" = "--cek" ] && exit 0

# Node RIFE (ComfyUI-Frame-Interpolation, MIT). Model RIFE diunduh otomatis oleh node saat dipakai.
if [ ! -d "$COMFY/custom_nodes/ComfyUI-Frame-Interpolation" ]; then
  git clone --depth 1 https://github.com/Fannovel16/ComfyUI-Frame-Interpolation "$COMFY/custom_nodes/ComfyUI-Frame-Interpolation"
  (cd "$COMFY/custom_nodes/ComfyUI-Frame-Interpolation" && python install.py)
fi

# Penjaga idle: ikut termuat setiap ComfyUI menyala, mematikan pod sendiri saat menganggur.
mkdir -p "$COMFY/custom_nodes/studio_penjaga"
cp "$DIR/studio_penjaga/__init__.py" "$COMFY/custom_nodes/studio_penjaga/__init__.py"
echo "${STUDIO_IDLE_MENIT:-15}" > /workspace/studio_idle_menit.txt
echo "Selesai. Restart pod supaya node baru termuat."
