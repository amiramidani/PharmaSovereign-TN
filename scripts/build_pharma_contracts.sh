#!/usr/bin/env bash
# Reproducible local Solidity build. Does not deploy anything or replace existing artifacts.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
BUILD_DIR=$(mktemp -d)
mkdir -p "$BUILD_DIR/src" "$BUILD_DIR/lib"
cp contracts/PharmaSovereignLedger.sol contracts/PharmaCustodyToken.sol "$BUILD_DIR/src/"
git clone --depth 1 --branch v5.1.0 https://github.com/OpenZeppelin/openzeppelin-contracts.git "$BUILD_DIR/lib/openzeppelin-contracts"
test "$(git -C "$BUILD_DIR/lib/openzeppelin-contracts" rev-parse HEAD)" = 69c8def5f222ff96f2b5beff05dfba996368aa79
cat > "$BUILD_DIR/foundry.toml" <<'EOF'
[profile.default]
src = "src"
out = "out"
libs = ["lib"]
solc_version = "0.8.24"
remappings = ["@openzeppelin/contracts/=lib/openzeppelin-contracts/contracts/"]
EOF
docker run --rm --pull never -v "$BUILD_DIR:/work" -w /work --entrypoint forge ghcr.io/foundry-rs/foundry:latest build
for contract in PharmaSovereignLedger PharmaCustodyToken; do
    src="$BUILD_DIR/out/$contract.sol/$contract.json"
    dest="$ROOT/contracts/out/$contract.sol/$contract.json"
    test -s "$src"
    mkdir -p "$(dirname "$dest")"
    if [ -e "$dest" ]; then
        echo "[PRESERVED] $dest"
    else
        cp "$src" "$dest"
        echo "[OK] $dest"
    fi
done
echo "Build source retained: $BUILD_DIR"
echo "No deployment performed. Existing deployment metadata was not changed."
