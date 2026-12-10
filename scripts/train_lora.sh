#!/usr/bin/env bash
# Latih LoRA karakter dengan ai-toolkit (ostris, MIT) di pod yang sama.
#   bash train_lora.sh <nama_karakter> <kata_pemicu>
# Dataset: unggah 15-30 gambar karakter (+ file .txt caption opsional) ke /workspace/lora_dataset/<nama_karakter>/
# Hasil: /workspace/runpod-slim/ComfyUI/models/loras/<nama_karakter>.safetensors (langsung dipakai keyframe).
# Pantau: log di terminal ini, atau UI ai-toolkit kalau dijalankan (port 8675).
set -euo pipefail
NAMA=${1:?nama karakter}; PEMICU=${2:?kata pemicu}
AT=/workspace/ai-toolkit
DATA=/workspace/lora_dataset/$NAMA
[ -d "$DATA" ] || { echo "Dataset tidak ada: $DATA"; exit 1; }
if [ ! -d "$AT" ]; then
  git clone --depth 1 https://github.com/ostris/ai-toolkit "$AT"
  python -m venv "$AT/venv"
  "$AT/venv/bin/pip" install -q -r "$AT/requirements.txt"
fi
for f in "$DATA"/*.{png,jpg,jpeg,webp}; do
  [ -e "$f" ] || continue
  t="${f%.*}.txt"; [ -s "$t" ] || echo "$PEMICU" > "$t"
done
CFG=/workspace/lora_$NAMA.yaml
cat > "$CFG" <<YAML
job: extension
config:
  name: $NAMA
  process:
    - type: sd_trainer
      training_folder: /workspace/lora_output
      device: cuda:0
      trigger_word: $PEMICU
      network: {type: lora, linear: 16, linear_alpha: 16}
      save: {dtype: float16, save_every: 500, max_step_saves_to_keep: 2}
      datasets:
        - folder_path: $DATA
          caption_ext: txt
          resolution: [768, 1024]
      train:
        batch_size: 1
        steps: 2000
        gradient_accumulation_steps: 1
        train_unet: true
        train_text_encoder: false
        gradient_checkpointing: true
        noise_scheduler: flowmatch
        optimizer: adamw8bit
        lr: 1e-4
        dtype: bf16
      model:
        # Periksa nama arsitektur di config/examples ai-toolkit versi terbaru (qwen_image_edit_plus untuk 2511).
        name_or_path: Qwen/Qwen-Image-Edit-2511
        arch: qwen_image_edit_plus
        quantize: true
YAML
cd "$AT" && "$AT/venv/bin/python" run.py "$CFG"
cp "$(ls -t /workspace/lora_output/$NAMA/*.safetensors | head -1)" "/workspace/runpod-slim/ComfyUI/models/loras/$NAMA.safetensors"
echo "LoRA siap: $NAMA.safetensors. Catat di dashboard > Pustaka > karakter."
