#!/bin/sh
# JUICED Android emulator smoke test.
# Run as one script file: android-emulator-runner executes its "script"
# commands line-by-line, so multiline shell constructs must not be embedded
# directly in the action input.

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
    echo "Android instrumentation task completed successfully." > "$DIAG_DIR/result.txt"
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
  booted="$(timeout 10 adb -s "$SERIAL" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || :)"
  if [ "$booted" = "1" ]; then
    break
  fi
  attempt=$((attempt + 1))
  sleep 2
done
if [ "$booted" != "1" ]; then
  echo "::error::Android did not finish booting within 120 seconds after ADB readiness."
  exit 1
fi

adb devices -l
api="$(adb -s "$SERIAL" shell getprop ro.build.version.sdk | tr -d '\r')"
abi="$(adb -s "$SERIAL" shell getprop ro.product.cpu.abi | tr -d '\r')"
echo "Android API: $api"
echo "Emulator ABI: $abi"
if [ "$api" != "35" ]; then
  echo "::error::Expected Android API 35, received $api."
  exit 1
fi
case "$abi" in
  x86_64|x86) ;;
  *)
    echo "::error::Unexpected emulator ABI: $abi."
    exit 1
    ;;
esac

adb -s "$SERIAL" shell pm path android
echo "Running connected Android instrumentation tests."
if gradle -p android-kiosk :app:connectedDebugAndroidTest --no-daemon --stacktrace --info > "$TEST_LOG" 2>&1; then
  cat "$TEST_LOG"
else
  status=$?
  cat "$TEST_LOG"
  echo "::error::connectedDebugAndroidTest failed with exit code $status."
  exit "$status"
fi
