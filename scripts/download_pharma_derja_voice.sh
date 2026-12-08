#!/bin/sh
set -eu
DIR="$HOME/.cache/pharma-whisper/derja-ct2"
mkdir -p "$DIR"
BASE=https://huggingface.co/TheBiggyBang/whisper-small-tunisian-derja-ct2/resolve/4ea515fe3223e66f4a771b0c7059995e74eb5bfb
for name in config.json preprocessor_config.json tokenizer.json vocabulary.json model.bin; do
    if [ ! -s "$DIR/$name" ]; then
        curl -fL --retry 2 "$BASE/$name" -o "$DIR/$name.part"
        mv "$DIR/$name.part" "$DIR/$name"
    fi
done
python3 - "$DIR" <<'PYMODEL'
import json,sys
from pathlib import Path
p=Path(sys.argv[1])
for name in ("config.json","preprocessor_config.json","tokenizer.json","vocabulary.json"):
    json.loads((p/name).read_text())
assert 240_000_000 < (p/"model.bin").stat().st_size < 260_000_000
print("[OK] Pinned Tunisian CT2 model files present")
PYMODEL
