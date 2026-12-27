package com.juiced.payments.hardware

import android.system.Os
import android.system.OsConstants
import android.system.StructTermios
import java.io.FileDescriptor
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Receive-only TS58 UART transport.
 *
 * Opens only the vendor-identified ttyS7 in O_RDONLY mode, configures 115200
 * 8-N-1 raw input, and never exposes a write method. This is deliberately not
 * a command transport. Use only during a supplier-approved quiet test window.
 *
 * The actual incoming frame envelope/checksum coverage is not yet established;
 * callers must treat received bytes as an untrusted capture, not telemetry.
 */
class Ts58ReadOnlySerialTransport private constructor(
    private val path: String,
    private val descriptor: FileDescriptor
) : AutoCloseable {
    private val closed = AtomicBoolean(false)

    data class Capture(val bytes: ByteArray, val truncated: Boolean)

    /**
     * Reads at most maxBytes without transmitting. Because the fd is nonblocking,
     * this returns the bytes currently available and does not wait for a frame.
     */
    @Synchronized
    fun captureAvailable(maxBytes: Int = DEFAULT_MAX_CAPTURE_BYTES): Capture {
        check(!closed.get()) { "UART transport is closed" }
        require(maxBytes in 1..DEFAULT_MAX_CAPTURE_BYTES) { "Capture limit must be 1..$DEFAULT_MAX_CAPTURE_BYTES" }
        val buffer = ByteArray(maxBytes)
        var count = 0
        while (count < maxBytes) {
            val read = try {
                Os.read(descriptor, buffer, count, maxBytes - count)
            } catch (error: android.system.ErrnoException) {
                if (error.errno == OsConstants.EAGAIN || error.errno == OsConstants.EWOULDBLOCK) break
                throw IllegalStateException("UART read failed on $path: errno=${error.errno}", error)
            }
            if (read <= 0) break
            count += read
        }
        return Capture(buffer.copyOf(count), count == maxBytes)
    }

    @Synchronized
    override fun close() {
        if (closed.compareAndSet(false, true)) Os.close(descriptor)
    }

    companion object {
        const val PRIMARY_PATH = "/dev/ttyS7"
        const val BAUD_RATE = 115200
        const val DATA_BITS = 8
        const val STOP_BITS = 1
        const val PARITY = "none"
        const val DEFAULT_MAX_CAPTURE_BYTES = 512

        /**
         * Opens the primary vendor-configured UART receive-only.
         * No root escalation, chmod, modem-line toggling, or writes.
         */
        fun openPrimaryReceiveOnly(): Ts58ReadOnlySerialTransport {
            val fd = Os.open(
                PRIMARY_PATH,
                OsConstants.O_RDONLY or OsConstants.O_NOCTTY or OsConstants.O_NONBLOCK,
                0
            )
            try {
                configureRaw115200(fd)
                return Ts58ReadOnlySerialTransport(PRIMARY_PATH, fd)
            } catch (error: Throwable) {
                runCatching { Os.close(fd) }
                throw error
            }
        }

        private fun configureRaw115200(fd: FileDescriptor) {
            val termios: StructTermios = Os.tcgetattr(fd)
            termios.c_iflag = 0
            termios.c_oflag = 0
            termios.c_lflag = 0
            termios.c_cflag = (termios.c_cflag and OsConstants.CSIZE.inv()) or
                OsConstants.CS8 or OsConstants.CLOCAL or OsConstants.CREAD
            termios.c_cc[OsConstants.VMIN] = 0.toByte()
            termios.c_cc[OsConstants.VTIME] = 0.toByte()
            termios.c_ispeed = OsConstants.B115200
            termios.c_ospeed = OsConstants.B115200
            Os.tcsetattr(fd, OsConstants.TCSANOW, termios)
        }
    }
}
