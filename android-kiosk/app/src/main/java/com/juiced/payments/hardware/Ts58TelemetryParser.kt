package com.juiced.payments.hardware

import java.nio.charset.StandardCharsets

/**
 * Parses the documented semicolon-delimited TS58 serial telemetry payload
 * AFTER transport framing has been removed by a separately verified layer.
 *
 * This parser deliberately does not infer frame boundaries, validate a
 * checksum, or execute commands. Unknown fields are preserved as strings.
 */
object Ts58TelemetryParser {
    private val supportedActs = setOf("heartbeat", "return_back", "return_key")
    const val MAX_PAYLOAD_BYTES = 512
    const val MAX_FIELDS = 32

    data class Message(val act: String, val fields: Map<String, String>) {
        fun intOrNull(name: String): Int? = fields[name]?.toIntOrNull()
    }

    fun parse(payload: String): Message {
        require(payload.isNotBlank()) { "Serial telemetry payload is empty" }
        require(payload.toByteArray(StandardCharsets.UTF_8).size <= MAX_PAYLOAD_BYTES) {
            "Serial telemetry payload exceeds $MAX_PAYLOAD_BYTES bytes"
        }
        val normalized = payload.trim().removeSuffix("\r\n").removeSuffix("\r").removeSuffix("\n")
        val segments = normalized.split(';').filter { it.isNotBlank() }
        require(segments.size <= MAX_FIELDS) { "Serial telemetry contains more than $MAX_FIELDS fields" }
        val fields = linkedMapOf<String, String>()
        segments.forEach { segment ->
            val part = segment.trim()
            if (part.isNotEmpty()) {
                val separator = part.indexOf(':')
                require(separator > 0) { "Malformed telemetry field: $part" }
                val key = part.substring(0, separator).trim().uppercase()
                val value = part.substring(separator + 1).trim()
                require(key.matches(Regex("[A-Z][A-Z0-9_]*"))) { "Invalid telemetry key: $key" }
                require(value.isNotEmpty()) { "Telemetry value is empty for $key" }
                require(!fields.containsKey(key)) { "Duplicate telemetry field: $key" }
                fields[key] = value
            }
        }
        val act = fields["ACT"]?.lowercase()
            ?: throw IllegalArgumentException("Telemetry message is missing ACT")
        require(act in supportedActs) { "Unsupported TS58 telemetry ACT: $act" }
        return Message(act, fields)
    }
}
