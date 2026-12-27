package com.juiced.payments.hardware

import android.system.ErrnoException
import android.system.Os
import android.system.OsConstants
import java.io.FileDescriptor

/**
 * Performs only an O_RDONLY open/close check on a candidate UART.
 *
 * It does not read or write bytes, configure termios, request root, or claim
 * that the UART is free of other processes. Run only after the operator has
 * confirmed the supplier controller service is stopped.
 */
object Ts58ReadOnlyAccessProbe {
    data class Result(
        val path: String,
        val opened: Boolean,
        val detail: String
    )

    fun probe(path: String): Result {
        require(path in setOf("/dev/ttyS7", "/dev/ttyS1")) {
            "Only documented TS58 candidate UART paths may be checked"
        }

        var descriptor: FileDescriptor? = null
        return try {
            descriptor = Os.open(
                path,
                OsConstants.O_RDONLY or OsConstants.O_NOCTTY or OsConstants.O_NONBLOCK,
                0
            )
            Result(path, true, "Read-only open succeeded; no bytes read or written.")
        } catch (error: ErrnoException) {
            Result(path, false, "Open failed: errno=${error.errno} (${error.message ?: "unknown"})")
        } catch (error: SecurityException) {
            Result(path, false, "Open denied by Android/Linux permissions: ${error.message ?: "permission denied"}")
        } catch (error: Exception) {
            Result(path, false, "Open failed: ${error.javaClass.simpleName}: ${error.message ?: "no detail"}")
        } finally {
            descriptor?.let { runCatching { Os.close(it) } }
        }
    }
}
