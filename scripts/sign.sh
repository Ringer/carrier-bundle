#!/usr/bin/env bash
# Sign a carrier bundle for publishing.
#
#   scripts/sign.sh android/carrier-bundle.json          # live channel
#   scripts/sign.sh android/test/carrier-bundle.json     # test channel
#
# Writes <bundle>.sig next to the bundle: the base64 of a DER ECDSA P-256 signature
# (SHA256withECDSA) over the exact bytes of the JSON. Change one byte of the JSON after
# signing and every phone rejects it, so sign last, then commit both files together.
#
# The private key never enters this repo. By default it is read from the Credentials folder
# next to this checkout; override with RINGER_BUNDLE_KEY. macOS bash 3.2-safe.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
KEY="${RINGER_BUNDLE_KEY:-$ROOT/../Credentials/ringer_carrier_bundle_signing_p256.pem}"
BUNDLE="${1:?usage: scripts/sign.sh <path/to/carrier-bundle.json>}"

[ -f "$KEY" ] || { echo "signing key not found: $KEY" >&2; exit 1; }
[ -f "$BUNDLE" ] || { echo "bundle not found: $BUNDLE" >&2; exit 1; }

# Refuse to sign anything that is not strict JSON (no duplicate keys, no NaN) or whose channel
# doesn't match its folder: a signature on a broken file is a publishing mistake waiting to happen.
python3 -I "$ROOT/scripts/lint_bundle.py" "$BUNDLE" || { echo "not signed: $BUNDLE" >&2; exit 1; }

TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
openssl dgst -sha256 -sign "$KEY" -out "$TMP" "$BUNDLE"
openssl base64 -A -in "$TMP" > "$BUNDLE.sig"
echo "signed: $BUNDLE.sig"

"$ROOT/scripts/verify.sh" "$BUNDLE"
