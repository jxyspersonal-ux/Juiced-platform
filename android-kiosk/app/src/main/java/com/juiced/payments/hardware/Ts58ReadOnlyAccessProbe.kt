package com.juiced.payments.hardware

import android.system.ErrnoException
import android.system.Os
import android.system.OsConstants
import java.io.FileDescriptor

/**
 * Performs only an O_RDONLY open/close check on one supplier-approved candidate UART.
 *
 * It does not read or write bytes, configure termios, request root, or claim
 * that the UART is free of other processes. Authorization is a traceable operator
 * attestation; the supplier approval reference must be independently verified.
 */
object Ts58ReadOnlyAccessProbe {
    data class Result(
        val path: String,
        val opened: Boolean,
        val detail: String
    )

    fun probe(path: String, authorization: Ts58ProbeAuthorization): Result {
        authorization.validate(path)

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
