#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPORT="$ROOT/examples/sample-package-report.json"
OUT="${1:-$ROOT/demo-output}"

if [[ -e "$OUT" ]]; then
    echo "Refusing to overwrite existing demo output: $OUT" >&2
    exit 2
fi
mkdir -p "$OUT"

ldb generate-driver "$REPORT" --inf demo-usb.inf --install-section DemoUsb.Install.NT --bus usb --output "$OUT/usb-demo"
ldb generate-driver "$REPORT" --inf demo-pci.inf --install-section DemoPci.Install.NT --bus pci --output "$OUT/pci-demo"
ldb test-driver "$OUT/usb-demo" --mode virtual --devices "$ROOT/examples/synthetic-usb-devices.json"
ldb test-driver "$OUT/pci-demo" --mode virtual --devices "$ROOT/examples/synthetic-pci-devices.json"

echo
echo "Demo projects created in: $OUT"
echo "No physical devices were accessed; no modules were built, installed or loaded."
