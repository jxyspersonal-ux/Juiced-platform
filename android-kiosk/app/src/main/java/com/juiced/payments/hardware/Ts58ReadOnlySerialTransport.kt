package com.juiced.payments.hardware

import java.util.concurrent.atomic.AtomicBoolean

/**
 * Receive-only TS58 UART transport. Native termios is used because Android's
 * public android.system API does not expose termios configuration.
 *
 * Opens /dev/ttyS7 O_RDONLY|O_NOCTTY|O_NONBLOCK, temporarily configures raw
 * 115200 8-N-1, and restores the original termios settings on close.
 * This still consumes received bytes; use only during a supplier-approved quiet window.
 * No serial write JNI method exists.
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
        const val PRIMARY_PATH = "/dev/ttyS7"
        const val BAUD_RATE = 115200
        const val DATA_BITS = 8
        const val STOP_BITS = 1
        const val PARITY = "none"
        const val DEFAULT_MAX_CAPTURE_BYTES = 512

        init { System.loadLibrary("juiced_ts58_uart") }

        fun openPrimaryReceiveOnly(): Ts58ReadOnlySerialTransport {
            val handle = nativeOpen(PRIMARY_PATH, BAUD_RATE)
            check(handle > 0L) { "Could not open/configure $PRIMARY_PATH at $BAUD_RATE baud" }
            return Ts58ReadOnlySerialTransport(handle)
        }

        @JvmStatic private external fun nativeOpen(path: String, baud: Int): Long
        @JvmStatic private external fun nativeRead(handle: Long, maxBytes: Int): ByteArray
        @JvmStatic private external fun nativeClose(handle: Long)
    }
}
