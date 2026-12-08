#!/usr/bin/env bash
# Isolated compilation and tests; no RPC or deployment.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
BUILD_DIR=$(mktemp -d)
mkdir -p "$BUILD_DIR/src/test" "$BUILD_DIR/lib"
cp contracts/PharmaSovereignLedger.sol contracts/PharmaCustodyToken.sol "$BUILD_DIR/src/"
cp contracts/test/PharmaSovereignLedger.t.sol contracts/test/PharmaCustodyToken.t.sol contracts/test/PharmaCustodyCallback.t.sol "$BUILD_DIR/src/test/"
PIN=69c8def5f222ff96f2b5beff05dfba996368aa79
LOCAL="$ROOT/contracts/lib/openzeppelin-contracts"
if [ -f "$LOCAL/contracts/token/ERC1155/ERC1155.sol" ] && [ "$(git -C "$LOCAL" rev-parse HEAD)" = "$PIN" ] && [ -z "$(git -C "$LOCAL" status --porcelain)" ]; then
    mkdir -p "$BUILD_DIR/lib/openzeppelin-contracts"
    cp -R "$LOCAL/contracts" "$BUILD_DIR/lib/openzeppelin-contracts/"
else
    git clone --depth 1 --branch v5.1.0 https://github.com/OpenZeppelin/openzeppelin-contracts.git "$BUILD_DIR/lib/openzeppelin-contracts"
    test "$(git -C "$BUILD_DIR/lib/openzeppelin-contracts" rev-parse HEAD)" = "$PIN"
fi
cat > "$BUILD_DIR/foundry.toml" <<'EOF'
[profile.default]
src = "src"
test = "src/test"
out = "out"
libs = ["lib"]
solc_version = "0.8.24"
remappings = ["@openzeppelin/contracts/=lib/openzeppelin-contracts/contracts/"]
EOF
echo "[BUILD DIRECTORY] $BUILD_DIR"
docker run --rm --pull never -v "$BUILD_DIR:/work" -w /work --entrypoint forge ghcr.io/foundry-rs/foundry:latest test -vv
printf '\n[OK] Isolated Solidity tests passed. Existing artifacts and deployments untouched.\n'
