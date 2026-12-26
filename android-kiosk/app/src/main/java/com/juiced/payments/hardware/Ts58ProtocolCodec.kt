package com.juiced.payments.hardware

import java.nio.charset.StandardCharsets
import java.util.Locale

object Ts58ProtocolCodec {
    fun crc16Modbus(bytes: ByteArray): Int {
        var crc = 0xFFFF
        for (byte in bytes) {
            crc = crc xor (byte.toInt() and 0xFF)
            repeat(8) {
                crc = if ((crc and 1) != 0) (crc ushr 1) xor 0xA001 else crc ushr 1
            }
        }
        return crc and 0xFFFF
    }

    fun crcHex(payload: String, stationSecret: String): String {
        require(stationSecret.isNotEmpty()) { "Station protocol secret is required" }
        val bytes = (payload + stationSecret).toByteArray(StandardCharsets.UTF_8)
        return String.format(Locale.US, "%04x", crc16Modbus(bytes))
    }

    fun authenticatedFrame(commandId: Int, payload: String, stationSecret: String): String {
        require(commandId >= 0) { "Command ID cannot be negative" }
        return "{$commandId@$payload${crcHex(payload, stationSecret)}}"
    }

    fun batteryWorkflowPayload(epochSeconds: Long, queuedOrder: String): String {
        require(epochSeconds >= 0) { "Timestamp cannot be negative" }
        require(queuedOrder.isNotBlank()) { "Queued battery order is required" }
        return "BW,$epochSeconds,$queuedOrder,"
    }

    fun directFrame(commandId: Int, payload: String): String {
        require(commandId >= 0) { "Command ID cannot be negative" }
        return "{$commandId@$payload}"
    }
}

fun interface Ts58SerialTransport {
    fun write(bytes: ByteArray)
}

/** Physical writes require an injected transport and an explicit verified command allowlist. */
class Ts58HardwareDriver(
    private val transport: Ts58SerialTransport,
    private val stationSecret: () -> String?,
    private val verifiedCommandIds: Set<Int> = emptySet()
) {
    fun sendBatteryWorkflowOrder(epochSeconds: Long, queuedOrder: String): String {
        return sendAuthenticated(0, Ts58ProtocolCodec.batteryWorkflowPayload(epochSeconds, queuedOrder))
    }

    fun sendAuthenticated(commandId: Int, payload: String): String {
        check(commandId in verifiedCommandIds) {
            "TS58 command ID has not been verified; transmission is disabled"
        }
        val secret = stationSecret()?.takeIf { it.isNotEmpty() }
            ?: error("Station protocol secret is not provisioned")
        val frame = Ts58ProtocolCodec.authenticatedFrame(commandId, payload, secret)
        transport.write(frame.toByteArray(StandardCharsets.UTF_8))
        return frame
    }
}
