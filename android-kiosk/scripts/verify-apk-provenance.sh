#!/usr/bin/env bash
# Verify APK package metadata, expected native ABI, APK signature, and emit provenance.
# This validates a CI artifact; it does not create or authorize a production release.
set -euo pipefail

if [[ $# -lt 2 || $# -gt 3 ]]; then
  echo "Usage: $0 <apk-path> <expected-abi> [output-file]" >&2
  exit 2
fi

APK="$1"
EXPECTED_ABI="$2"
OUTPUT="${3:-apk-provenance.txt}"
BUILD_TOOLS="${ANDROID_HOME:?ANDROID_HOME must be set}/build-tools/35.0.0"
AAPT="$BUILD_TOOLS/aapt"
APKSIGNER="$BUILD_TOOLS/apksigner"

[[ -f "$APK" ]] || { echo "::error::APK not found: $APK"; exit 1; }
[[ -x "$AAPT" ]] || { echo "::error::aapt not found: $AAPT"; exit 1; }
[[ -x "$APKSIGNER" ]] || { echo "::error::apksigner not found: $APKSIGNER"; exit 1; }

CONTENTS="$(unzip -Z1 "$APK")"
if ! grep -q "^lib/$EXPECTED_ABI/" <<< "$CONTENTS"; then
  echo "::error::APK does not contain native libraries for $EXPECTED_ABI."
  exit 1
fi

BADGING="$("$AAPT" dump badging "$APK")"
PACKAGE_LINE="$(grep -m1 "^package:" <<< "$BADGING")"
APP_ID="$(sed -n "s/^package: name='\([^']*\)'.*/\1/p" <<< "$PACKAGE_LINE")"
VERSION_CODE="$(sed -n "s/^package:.*versionCode='\([^']*\)'.*/\1/p" <<< "$PACKAGE_LINE")"
VERSION_NAME="$(sed -n "s/^package:.*versionName='\([^']*\)'.*/\1/p" <<< "$PACKAGE_LINE")"
if [[ ! "$APP_ID" =~ ^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+$ ]]; then
  echo "::error::Extracted application ID is not a valid Android package name: $APP_ID"
  exit 1
fi
EXPECTED_APP_ID="${JUICED_EXPECTED_APPLICATION_ID:-com.juiced.payments}"
if [[ "$APP_ID" != "$EXPECTED_APP_ID" ]]; then
  echo "::error::Unexpected application ID '$APP_ID'; expected '$EXPECTED_APP_ID'."
  exit 1
fi
[[ "$VERSION_CODE" =~ ^[0-9]+$ ]] || {
  echo "::error::Extracted versionCode is not numeric."
  exit 1
}
[[ -n "$APP_ID" && -n "$VERSION_CODE" && -n "$VERSION_NAME" ]] || {
  echo "::error::Unable to extract package/version metadata from APK."
  exit 1
}

SIGNATURE_REPORT="$("$APKSIGNER" verify --verbose --print-certs "$APK")"
CERT_SHA256="$(sed -n 's/.*certificate SHA-256 digest: *//p' <<< "$SIGNATURE_REPORT" | head -n1 | tr '[:upper:]' '[:lower:]')"
[[ "$CERT_SHA256" =~ ^[0-9a-f]{64}$ ]] || {
  echo "::error::APK signature verification did not yield a SHA-256 signer certificate fingerprint."
  exit 1
}

APK_SHA256="$(sha256sum "$APK" | awk '{print $1}')"
BUILD_COMMIT_SHA="${JUICED_BUILD_COMMIT:-${GITHUB_SHA:-$(git rev-parse HEAD 2>/dev/null || echo unknown)}}"
PR_HEAD_COMMIT_SHA="${JUICED_PR_HEAD_COMMIT:-not_pull_request}"
PR_BASE_COMMIT_SHA="${JUICED_PR_BASE_COMMIT:-not_pull_request}"
EVENT_NAME="${JUICED_EVENT_NAME:-${GITHUB_EVENT_NAME:-unknown}}"
WORKFLOW_URL=""
if [[ -n "${GITHUB_SERVER_URL:-}" && -n "${GITHUB_REPOSITORY:-}" && -n "${GITHUB_RUN_ID:-}" ]]; then
  WORKFLOW_URL="$GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID"
fi

{
  echo "artifact_path=$APK"
  echo "expected_application_id=$EXPECTED_APP_ID"
  echo "application_id=$APP_ID"
  echo "version_code=$VERSION_CODE"
  echo "version_name=$VERSION_NAME"
  echo "expected_native_abi=$EXPECTED_ABI"
  echo "apk_sha256=$APK_SHA256"
  echo "signer_certificate_sha256=$CERT_SHA256"
  echo "build_commit=$BUILD_COMMIT_SHA"
  echo "source_commit=$BUILD_COMMIT_SHA"
  echo "pull_request_head_commit=$PR_HEAD_COMMIT_SHA"
  echo "pull_request_base_commit=$PR_BASE_COMMIT_SHA"
  echo "event_name=$EVENT_NAME"
  echo "workflow_run_url=${WORKFLOW_URL:-unavailable}"
  echo "signature_verification=PASS"
} > "$OUTPUT"

cat "$OUTPUT"
