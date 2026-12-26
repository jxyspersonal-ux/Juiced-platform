#!/bin/sh
# JUICED Android emulator smoke test for the dedicated x86_64 emulator flavor.
set -u

DIAG_DIR="emulator-diagnostics"
SERIAL="emulator-${EMULATOR_PORT:-5554}"
TEST_LOG="$DIAG_DIR/instrumentation.log"
mkdir -p "$DIAG_DIR"

finish_with_diagnostics() {
  status=$?
  trap - 0
  if [ "$status" -ne 0 ]; then
    echo "Emulator smoke test failed with exit code $status." > "$DIAG_DIR/result.txt"
    adb devices -l > "$DIAG_DIR/adb-devices.txt" 2>&1 || :
    adb -s "$SERIAL" shell getprop > "$DIAG_DIR/device-properties.txt" 2>&1 || :
    adb -s "$SERIAL" logcat -d -t 3000 > "$DIAG_DIR/logcat.txt" 2>&1 || :
  else
    echo "Android emulator-flavor instrumentation task completed successfully." > "$DIAG_DIR/result.txt"
    adb devices -l > "$DIAG_DIR/adb-devices.txt" 2>&1 || :
    adb -s "$SERIAL" logcat -d -t 1000 > "$DIAG_DIR/logcat.txt" 2>&1 || :
  fi
  exit "$status"
}
trap finish_with_diagnostics 0

echo "Waiting for Android device $SERIAL"
adb start-server
if ! timeout 120 adb -s "$SERIAL" wait-for-device; then
  echo "::error::ADB did not report $SERIAL within 120 seconds."
  exit 1
fi

booted=""
attempt=0
while [ "$attempt" -lt 60 ]; do
  booted="$(timeout 10 adb -s "$SERIAL" shell getprop sys.boot_completed 2>/dev/null | tr -d "\r" || :)"
  if [ "$booted" = "1" ]; then break; fi
  attempt=$((attempt + 1))
  sleep 2
done
if [ "$booted" != "1" ]; then
  echo "::error::Android did not finish booting within 120 seconds after ADB readiness."
  exit 1
fi

adb devices -l
api="$(adb -s "$SERIAL" shell getprop ro.build.version.sdk | tr -d "\r")"
abi="$(adb -s "$SERIAL" shell getprop ro.product.cpu.abi | tr -d "\r")"
echo "Android API: $api"
echo "Emulator ABI: $abi"
if [ "$api" != "35" ]; then
  echo "::error::Expected Android API 35, received $api."
  exit 1
fi
if [ "$abi" != "x86_64" ]; then
  echo "::error::Expected x86_64 emulator, received $abi."
  exit 1
fi

echo "Running emulator-flavor connected instrumentation tests."
if gradle -p android-kiosk :app:connectedEmulatorDebugAndroidTest --no-daemon --stacktrace --info > "$TEST_LOG" 2>&1; then
  cat "$TEST_LOG"
else
  status=$?
  cat "$TEST_LOG"
  echo "::error::connectedEmulatorDebugAndroidTest failed with exit code $status."
  exit "$status"
fi

# Do not treat Gradle's exit code alone as proof of the expected suite.
python3 - <<'PY'
import glob
import shutil
import sys
import xml.etree.ElementTree as ET

reports = glob.glob(
    "android-kiosk/app/build/outputs/androidTest-results/connected/debug/flavors/emulator/TEST-*.xml"
)
if not reports:
    print("::error::No emulator instrumentation JUnit XML report was generated.")
    sys.exit(1)

total = failures = errors = skipped = 0
for report in reports:
    root = ET.parse(report).getroot()
    total += int(root.attrib.get("tests", 0))
    failures += int(root.attrib.get("failures", 0))
    errors += int(root.attrib.get("errors", 0))
    skipped += int(root.attrib.get("skipped", 0))
    shutil.copy2(report, "emulator-diagnostics/" + report.rsplit("/", 1)[-1])

print(f"Instrumentation results: {total} tests, {failures} failures, {errors} errors, {skipped} skipped.")
if total < 6:
    print(f"::error::Expected at least 6 instrumentation tests; only {total} were reported.")
    sys.exit(1)
if failures or errors:
    print("::error::Instrumentation report contains failures or errors.")
    sys.exit(1)
with open("emulator-diagnostics/result.txt", "w", encoding="utf-8") as result:
    result.write(f"PASS: {total} instrumentation tests; 0 failures; 0 errors; {skipped} skipped.\n")
PY
