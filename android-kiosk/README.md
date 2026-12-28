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
gradle -p android-kiosk :app:verifyTs58Abi :app:assembleDebug --no-daemon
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


## Explicit API environment configuration

The APK no longer contains a default Render API host. Every distributable build must provide both an environment name and an HTTPS API base URL. The selected environment and hostname are shown on the diagnostic screen; credentials are never part of BuildConfig.

Examples:

```bash
# Local HTTPS development backend
gradle -p android-kiosk :app:verifyJuicedApiEnvironment :app:assembleDebug \
  -PjuicedEnvironment=local \
  -PjuicedApiBaseUrl=https://localhost:8443

# Staging: use only the staging host explicitly approved for the TS58
gradle -p android-kiosk :app:verifyJuicedApiEnvironment :app:assembleDebug \
  -PjuicedEnvironment=staging \
  -PjuicedApiBaseUrl=https://<approved-staging-host>

# Production: separate explicit production configuration
gradle -p android-kiosk :app:verifyJuicedApiEnvironment :app:assembleRelease \
  -PjuicedEnvironment=production \
  -PjuicedApiBaseUrl=https://<approved-production-host>
```

The same values can be supplied as `JUICED_ENVIRONMENT` and `JUICED_API_BASE_URL`. Gradle properties take precedence over environment variables. The verification task rejects missing configuration, non-HTTPS hosts, embedded URL credentials, and the previously hardcoded `juiced-api-5pii.onrender.com` host for staging. CI uses a clearly labeled non-routable `ci.invalid` host for compile/smoke tests; the disposable HTTPS backend used by instrumentation tests remains supplied separately through the test-runner arguments.

**Staging host confirmation remains an operator gate:** the prior conversation did not contain an explicit user confirmation of the canonical staging URL, so this change intentionally does not substitute the assistant-recommended `juiced-stripe-staging.onrender.com` host as fact. The staging APK must be built with the host confirmed by the operator.
