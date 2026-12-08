#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

cd "$ROOT"

LIB="contracts/lib/openzeppelin-contracts"

EXPECTED_COMMIT="c64a1edb67b6e3f4a15cca8909c9482ad33a02b0"

test -f "$LIB/contracts/token/ERC1155/ERC1155.sol"

ACTUAL_COMMIT="$(git -C "$LIB" rev-parse HEAD)"

test "$ACTUAL_COMMIT" = "$EXPECTED_COMMIT"

test -z "$(git -C "$LIB" status --porcelain)"

BUILD_DIR="$(mktemp -d "${TMPDIR:-/tmp}/pharma-solidity.XXXXXX")"

mkdir -p "$BUILD_DIR/src"
mkdir -p "$BUILD_DIR/test"
mkdir -p "$BUILD_DIR/lib/openzeppelin-contracts"

cp contracts/PharmaSovereignLedger.sol \
   "$BUILD_DIR/src/"

cp contracts/PharmaCustodyToken.sol \
   "$BUILD_DIR/src/"

cp contracts/test/PharmaSovereignLedger.t.sol \
   "$BUILD_DIR/test/"

cp contracts/test/PharmaCustodyToken.t.sol \
   "$BUILD_DIR/test/"

cp -R "$LIB/contracts" \
   "$BUILD_DIR/lib/openzeppelin-contracts/"

python3 - "$BUILD_DIR" <<'PY'
import sys
from pathlib import Path

root = Path(sys.argv[1])

for path in (root / "test").glob("*.sol"):

    source = path.read_text()

    for name in (
        "PharmaSovereignLedger",
        "PharmaCustodyToken",
    ):

        source = source.replace(
            f"../{name}.sol",
            f"../src/{name}.sol",
        )

    path.write_text(source)

print("[PASS] Solidity imports configured")
PY

cat > "$BUILD_DIR/foundry.toml" <<'TOML'
[profile.default]
src = "src"
test = "test"
out = "out"
cache_path = "cache"
libs = ["lib"]
solc_version = "0.8.39"

remappings = [
    "@openzeppelin/contracts/=lib/openzeppelin-contracts/contracts/"
]
TOML

MAIN_ARTIFACT="contracts/out/PharmaSovereignLedger.sol/PharmaSovereignLedger.json"

BEFORE=""

if test -f "$MAIN_ARTIFACT"; then

    BEFORE="$(shasum -a 256 "$MAIN_ARTIFACT")"

fi

IMAGE="${PHARMA_FOUNDRY_IMAGE:-}"

if test -z "$IMAGE"; then

    CONTAINER_ID="$(docker compose ps -q anvil-blockchain)"

    if test -n "$CONTAINER_ID"; then

        IMAGE="$(docker inspect \
          --format '{{.Image}}' "$CONTAINER_ID")"

    else

        IMAGE="ghcr.io/foundry-rs/foundry@sha256:477ed6a2574fcec250633915433201994a92dc7476697cda02adf684d9b42092"

    fi

fi

echo "OpenZeppelin commit: $ACTUAL_COMMIT"

echo "Solidity version: 0.8.39"

echo "Foundry image: $IMAGE"

echo "Build directory: $BUILD_DIR"

docker run --rm \
  --user 0:0 \
  --memory 2g \
  -v "$BUILD_DIR:/work" \
  -w /work \
  --entrypoint sh \
  "$IMAGE" \
  -c 'forge --version && forge test -vv'

if test -n "$BEFORE"; then

    AFTER="$(shasum -a 256 "$MAIN_ARTIFACT")"

    test "$BEFORE" = "$AFTER"

    echo "[PASS] Existing deployment artifact unchanged"

fi

test -s "$BUILD_DIR/out/PharmaCustodyToken.sol/PharmaCustodyToken.json"

echo "[PASS] Custody contract compiled"

echo "Compiled artifacts: $BUILD_DIR/out"

echo "[PASS] Reproducible Solidity test suite"
