#!/usr/bin/env bash
set -euo pipefail

# The SHA-1 of the keychain's one Developer ID Application identity, which signs the app and its
# installer: notarized, they open on any Mac.
IDENTITIES="$(security find-identity -v -p codesigning | awk '/"Developer ID Application: / { print $2 }')"
COUNT="$(grep -c . <<<"$IDENTITIES" || true)"
[[ "$COUNT" == 1 ]] || {
  echo "The keychain holds $COUNT valid Developer ID Application identities; signing takes exactly one. 'security find-identity -v -p codesigning' lists them." >&2
  exit 1
}
echo "$IDENTITIES"
