#!/usr/bin/env bash
# Check the committed import definition and its pbi-tools round trip without modifying the checkout.
set -euo pipefail

python pipeline/model/build_bim.py --check
# The CLI interprets leading slashes as option prefixes. Pass it a relative output path.
temp_dir="$(mktemp -d .bim-check.XXXXXXXX)"
trap 'rm -rf -- "$temp_dir"' EXIT
curl -fsSL --retry 3 --connect-timeout 15 --max-time 120 -o "$temp_dir/pbi-tools.zip" \
    https://github.com/pbi-tools/pbi-tools/releases/download/1.2.0/pbi-tools.core.1.2.0_linux-x64.zip
# Verify the pinned artifact before extracting or running it.
echo "ac3a3434f837e49fab1ba69a29cac78b3fb11fc1476c91a7ee87a85ef0131d5e  $temp_dir/pbi-tools.zip" | sha256sum -c -
unzip -oq "$temp_dir/pbi-tools.zip" -d "$temp_dir/pbi-tools"
chmod +x "$temp_dir/pbi-tools/pbi-tools.core"
timeout 180s "$temp_dir/pbi-tools/pbi-tools.core" convert dashboard/model.bim "$temp_dir/bim-tmdl" -modelSerialization Tmdl </dev/null
python pipeline/model/build_bim.py --check-tmdl "$temp_dir/bim-tmdl"
