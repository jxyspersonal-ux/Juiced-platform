package com.juiced.payments.hardware

import java.util.concurrent.atomic.AtomicBoolean

/**
 * Receive-only TS58 UART capture.
 *
 * Opening this transport is more consequential than a metadata-only probe:
 * reads consume bytes from the UART. The factory therefore requires the same
 * supplier-approval and stopped-service attestation as the open/close probe.
 * The attestation must be independently verified by the operator; it is not
 * cryptographically authenticated by this app.
 *
 * Native code opens O_RDONLY|O_NOCTTY|O_NONBLOCK, inspects existing termios,
 * and refuses capture unless the port is already 115200 8-N-1 and byte-preserving.
 * It never calls tcsetattr, changes UART settings, transmits bytes, or opens a
 * write-capable descriptor. Do not capture until the supplier service is stopped
 * and the approved physical UART mapping is independently confirmed.
 */
class Ts58ReadOnlySerialTransport private constructor(private var nativeHandle: Long) : AutoCloseable {
    private val closed = AtomicBoolean(false)

    data class Capture(val bytes: ByteArray, val mayHaveMoreData: Boolean)

    @Synchronized
    fun captureAvailable(maxBytes: Int = DEFAULT_MAX_CAPTURE_BYTES): Capture {
        check(!closed.get()) { "UART transport is closed" }
        require(maxBytes in 1..DEFAULT_MAX_CAPTURE_BYTES) { "Capture limit must be 1..$DEFAULT_MAX_CAPTURE_BYTES" }
        val result = nativeRead(nativeHandle, maxBytes)
        // A full buffer may mean more bytes remain; a single nonblocking read cannot prove truncation.
        return Capture(result, result.size == maxBytes)
    }

    @Synchronized
    override fun close() {
        if (closed.compareAndSet(false, true)) {
            val handle = nativeHandle
            nativeHandle = 0L
            nativeClose(handle)
        }
    }

    companion object {
        /** APK-analysis candidate only; this is not a verified physical controller mapping. */
        const val PRIMARY_PATH = "/dev/ttyS7"
        const val BAUD_RATE = 115200
        const val DATA_BITS = 8
        const val STOP_BITS = 1
        const val PARITY = "none"
        const val DEFAULT_MAX_CAPTURE_BYTES = 512

        init { System.loadLibrary("juiced_ts58_uart") }

        /**
         * Opens exactly the one candidate port recorded in the supplier approval.
         * The approval reference and stopped-service confirmation are operator
         * attestations and must be independently checked before this method is used.
         */
        fun openApprovedReceiveOnly(
            authorization: Ts58ProbeAuthorization
        ): Ts58ReadOnlySerialTransport {
            val path = authorization.approvedPortPath
            authorization.validate(path)
            val handle = nativeOpen(path, BAUD_RATE)
            check(handle > 0L) {
                "Could not open approved port $path with its existing $BAUD_RATE 8-N-1 settings; no UART settings were changed"
            }
            return Ts58ReadOnlySerialTransport(handle)
        }

        @JvmStatic private external fun nativeOpen(path: String, baud: Int): Long
        @JvmStatic private external fun nativeRead(handle: Long, maxBytes: Int): ByteArray
        @JvmStatic private external fun nativeClose(handle: Long)
    }
}
