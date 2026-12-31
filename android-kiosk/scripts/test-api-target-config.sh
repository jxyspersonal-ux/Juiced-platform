#!/usr/bin/env bash
# Prove which API targets the Android build accepts. Uses placeholder hosts only.
set -euo pipefail
cd "$(dirname "$0")/.."
unset ORG_GRADLE_PROJECT_juicedApiEnvironment ORG_GRADLE_PROJECT_juicedApiBaseUrl

configure() { gradle -q :app:help --no-configuration-cache "$@" >/tmp/api-target.log 2>&1; }
accepts() {
  if ! configure "$@"; then cat /tmp/api-target.log; echo "::error::Expected to be accepted: $*"; exit 1; fi
  echo "accepted: ${*:-(no properties)}"
}
rejects() {
  local expected=$1; shift
  if configure "$@"; then echo "::error::Expected to be rejected: $*"; exit 1; fi
  if ! grep -q "$expected" /tmp/api-target.log; then
    cat /tmp/api-target.log; echo "::error::Rejected for the wrong reason: $*"; exit 1
  fi
  echo "rejected: $*"
}

accepts
accepts -PjuicedApiEnvironment=ci
accepts -PjuicedApiEnvironment=staging -PjuicedApiBaseUrl=https://api.example.test
rejects "is required for STAGING and PRODUCTION" -PjuicedApiEnvironment=staging
rejects "is required for STAGING and PRODUCTION" -PjuicedApiEnvironment=production
rejects "must be one of" -PjuicedApiEnvironment=live
for url in http://api.example.test https:// https:///path https://user:pw@api.example.test \
           https://api.example.test/v1 "https://api.example.test?x=1" "https://bad host"; do
  rejects "must be an absolute HTTPS origin" -PjuicedApiEnvironment=staging "-PjuicedApiBaseUrl=$url"
done
