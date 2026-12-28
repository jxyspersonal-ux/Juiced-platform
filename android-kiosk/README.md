# JUICED Android Kiosk Companion

Android payment companion for the TS58 kiosk and Stripe Terminal Reader M2.

## Target hardware
- Android 10 / API 29
- Allwinner A133 family
- 2 GB RAM, 16 GB storage
- 1280×800 display
- 32-bit ARM userspace (`armeabi-v7a`)

## Implemented in source
- Stripe Terminal 6.2.0 initialization and process-lifecycle delegate.
- HTTPS-only JUICED API client for connection tokens and rental PaymentIntents.
- Simulated Bluetooth reader discovery and connection.
- PaymentIntent retrieval, amount/currency/status checks, `collectPaymentMethod`, then `processPaymentIntent`.
- Duplicate-payment guard while a payment is processing or awaiting backend verification.
- Reader disconnect and discovery cancellation.
- No battery-release actuator or machine-controller commands are exposed.

## Build and verification

The CI build uses Gradle 8.13, Java 17, and the preinstalled Android SDK 35 on GitHub's hosted runner. It does not automatically accept additional Android SDK license agreements.
The `Android kiosk build` GitHub Actions workflow runs:
```bash
gradle -p android-kiosk :app:verifyTs58Abi :app:assembleDebug --no-daemon -PjuicedApiEnvironment=ci
```
It uploads the debug APK before emulator smoke testing as a 30-day workflow artifact. The ABI task inspects resolved runtime AAR/JAR native libraries for `armeabi-v7a`.

## Device configuration
At runtime, provide:
- JUICED HTTPS API base URL
- Payment-device bearer token for the sandbox backend
- Stripe TEST Terminal Location ID (the simulated reader's registered mock Location is preferred automatically)
- Existing JUICED rental ID in `awaiting_payment` state

Never embed Stripe secret keys in the app or commit device bearer tokens.

## Remaining release gates
1. A successful CI build and passing native ABI task.
2. Successful simulated-reader sandbox payment and backend webhook reconciliation.
3. Actual TS58 + Reader M2 Bluetooth discovery, connection, and test payment.
4. Per-machine device credentials and secure configuration.
5. Independently verified kiosk controller protocol before any battery release is enabled.


## TS58 independent hardware investigation

The original vendor APK's SeriesService configures TaskSeries1 for /dev/ttyS7 at 115200 baud. The APK also references /dev/ttyS1, /dev/ttyHS2, /dev/ttyBBposUart, /dev/ttyHSL0, /dev/ttyMT0-3, and /dev/ttyST0. The Android diagnostic reports existence and app-level read/write metadata for these paths only; it does not open or write to them.

The recovered authenticated frame is {commandId@payload<crc>}. The CRC input is payload concatenated with the station secret and uses CRC-16/MODBUS (initial value 0xFFFF, reflected polynomial 0xA001, four lowercase hex digits). A separate vendor direct-send method omits the checksum.

Ts58ProtocolCodec contains these recovered encoding primitives. Ts58HardwareDriver requires an injected transport and an explicit verified-command allowlist, which is empty by default. Command IDs, payload semantics, serial-port access, and physical dispense/return have not been enabled pending an on-device diagnostic and hardware protocol verification.

The backend's JUICED_LOCAL_HARDWARE_ENABLED flag is false by default. When explicitly enabled, Stripe-confirmed rentals can be queued to the JUICED-owned local station API; only correlated dispense and battery-return events update rental state. No supplier cloud request is made by that local queue path.


### Recovered BW serial workflow

The vendor APK queues BW order strings, avoids duplicates, caps the queue at 100, and sends the head item as BW,<epoch-seconds>,<queued-order>, through command ID 0. It schedules retries at 3-second intervals and processes BW responses to finish queue entries. JUICED has a payload builder for this message, but the order schema and physical controller action are not yet verified; command ID 0 remains disabled by default.


## Current-branch APK provenance

The Android CI workflow verifies the current TS58 debug APK after building it and before emulator tests. It checks the exact application ID (`com.juiced.payments`), the `armeabi-v7a` native library, Android package/version metadata, and APK signature. It emits a provenance record with the APK SHA-256, signer-certificate SHA-256 fingerprint, source commit, and workflow run URL.

The provenance record is uploaded separately as `juiced-ts58-apk-provenance` with 90-day retention. This is an auditable **debug/sandbox** artifact, not a production-signed release. A valid debug signature proves artifact integrity and signer identity only; it does not authorize production use or hardware release. Physical TS58 installation, Reader M2 sandbox validation, supplier-approved read-only controller investigation, and separate owner authorization remain outstanding.


## Explicit API environment configuration

The Android app must not silently select a Render service. Build environment and optional API origin are explicit Gradle inputs:

```bash
# Staging: only after the operator confirms the canonical Render service and database.
gradle -p android-kiosk :app:assembleDebug \
  -PjuicedApiEnvironment=staging \
  -PjuicedApiBaseUrl=https://your-approved-staging-host

# Local/developer build: the API field starts blank and requires an explicit HTTPS origin.
gradle -p android-kiosk :app:assembleDebug -PjuicedApiEnvironment=local
```

Supported labels are `local`, `ci`, `staging`, and `production`. Staging and production builds fail at configuration time unless an explicit HTTPS origin is supplied. The URL must be an HTTPS origin without embedded credentials, query, fragment, or path. The app displays the build environment and currently entered HTTPS host before station credentials are used. CI builds are labeled `CI` and use a disposable HTTPS backend supplied by the emulator test runner.

Do not copy a station credential between Render services. The candidate staging host must be confirmed by the operator; this change deliberately does not hard-code either Render hostname.
