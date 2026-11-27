#!/usr/bin/env bash
# Fuse the LoRA adapter into the base model and register it with Ollama as $NAME (Q4_K_M).
#
#   training/export_to_ollama.sh                 # -> ollama model "rulebook-clerk"
#   NAME=rulebook-clerk-v2 training/export_to_ollama.sh
#
# Then gate it:  venv/bin/python training/evaluate.py --model rulebook-clerk
# And serve it:  CHAT_MODEL=rulebook-clerk in .env, docker compose --profile app up -d orchestrator
set -euo pipefail
cd "$(dirname "$0")/.."

NAME=${NAME:-rulebook-clerk}
BASE=${BASE:-mlx-community/Llama-3.2-3B-Instruct}
ADAPTERS=${ADAPTERS:-training/adapters}
FUSED=training/fused/$NAME
# 4-bit, the same size class as the stock llama3.2:3b (Q4_K_M). Ollama >= 0.40 imports safetensors
# through its MLX engine and accepts int4 | int8 | nvfp4 | mxfp4 | mxfp8; older Ollama wants q4_K_M.
QUANT=${QUANT:-int4}
TEMPLATE_FROM=${TEMPLATE_FROM:-llama3.2:3b}

[[ -f $ADAPTERS/adapters.safetensors ]] || { echo "no adapter in $ADAPTERS; train first"; exit 1; }
command -v ollama >/dev/null || { echo "ollama CLI not found"; exit 1; }

echo "🔧 fusing $ADAPTERS into $BASE -> $FUSED"
rm -rf "$FUSED"
training/.venv/bin/mlx_lm.fuse --model "$BASE" --adapter-path "$ADAPTERS" --save-path "$FUSED"

# Reuse the stock llama3.2 chat template and stop tokens so the prompt format at serving time
# is the one the base model (and our fine-tune) was trained with.
echo "📝 writing Modelfile (template from $TEMPLATE_FROM)"
{
  echo "FROM ."
  ollama show "$TEMPLATE_FROM" --modelfile | awk '
    /^TEMPLATE """/ {t=1} t {print} t && /"""$/ && !/^TEMPLATE """$/ {t=0} t && /^"""$/ {t=0}
    /^PARAMETER stop/ {print}'
  echo "PARAMETER temperature 0"
  echo "PARAMETER num_ctx 4096"
} > "$FUSED/Modelfile"

echo "📦 ollama create $NAME (quantize $QUANT)"
(cd "$FUSED" && ollama create "$NAME" --quantize "$QUANT" -f Modelfile)
ollama list | grep -E "^$NAME[: ]" || true
echo "✅ done. Next: venv/bin/python training/evaluate.py --model $NAME"
