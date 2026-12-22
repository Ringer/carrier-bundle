#!/usr/bin/env bash
# Check a bundle's signature against the public keys in keys/, the same keys the app pins.
#
#   scripts/verify.sh android/carrier-bundle.json
#
# Runs scripts/lint_bundle.py first (strict JSON, channel matches folder). Passes if any key in keys/ verifies <bundle>.sig over the bundle's exact bytes. Anyone can
# run this: it needs only the public keys committed here. macOS bash 3.2-safe.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUNDLE="${1:?usage: scripts/verify.sh <path/to/carrier-bundle.json>}"
SIG="$BUNDLE.sig"

[ -f "$BUNDLE" ] || { echo "bundle not found: $BUNDLE" >&2; exit 1; }
[ -f "$SIG" ] || { echo "signature not found: $SIG" >&2; exit 1; }

python3 -I "$ROOT/scripts/lint_bundle.py" "$BUNDLE" || { echo "NOT verified: $BUNDLE fails the lint" >&2; exit 1; }

TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
openssl base64 -d -A -in "$SIG" -out "$TMP"

for pub in "$ROOT"/keys/*.pub.pem; do
    if openssl dgst -sha256 -verify "$pub" -signature "$TMP" "$BUNDLE" >/dev/null 2>&1; then
        echo "verified: $BUNDLE (key $(basename "$pub"))"
        exit 0
    fi
done
echo "NOT verified: no key in keys/ matches $SIG" >&2
exit 1
