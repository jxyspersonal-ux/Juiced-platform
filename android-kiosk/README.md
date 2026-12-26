# JUICED Android Kiosk Companion

Android application source for the TS58 kiosk and Stripe Terminal reader integration.

## Target hardware

- Android 10 / API 29
- Allwinner A133 family
- 2 GB RAM, 16 GB storage
- 1280×800 display
- 32-bit ARM userspace (`armeabi-v7a`)

## Build status

This source scaffold is not yet a verified APK. A complete build requires an Android SDK and Gradle environment, dependency resolution, and an ABI inspection of the resolved Stripe Terminal SDK artifacts.

## Hardware validation gates

- Confirm Bluetooth behavior and Stripe Reader M2 discovery on the actual kiosk.
- Verify the installed Stripe Terminal SDK includes compatible 32-bit ARM native libraries.
- Confirm payment-intent creation and server-side payment confirmation.
- Do not enable battery release until the machine controller protocol is independently verified.
