package com.juiced.payments.hardware

import java.util.concurrent.atomic.AtomicBoolean

/**
 * Receive-only TS58 UART capture. Opens /dev/ttyS7 O_RDONLY|O_NOCTTY|O_NONBLOCK.
 * Native code only inspects existing termios settings and refuses capture unless
 * the port is already 115200 8-N-1. It never calls tcsetattr, changes UART settings,
 * transmits bytes, or opens a write-capable descriptor. Reading consumes received
 * bytes, so use only after the supplier confirms the service is stopped and the
 * physical UART path is verified.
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
            check(handle > 0L) { "Could not open $PRIMARY_PATH with existing $BAUD_RATE 8-N-1 settings; no UART settings were changed" }
            return Ts58ReadOnlySerialTransport(handle)
        }

        @JvmStatic private external fun nativeOpen(path: String, baud: Int): Long
        @JvmStatic private external fun nativeRead(handle: Long, maxBytes: Int): ByteArray
        @JvmStatic private external fun nativeClose(handle: Long)
    }
}
