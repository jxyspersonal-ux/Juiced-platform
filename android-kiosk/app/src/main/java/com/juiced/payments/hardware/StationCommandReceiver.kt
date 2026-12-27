package com.juiced.payments.hardware

import com.juiced.payments.net.JuicedApi
import org.json.JSONArray
import org.json.JSONObject
import java.security.MessageDigest

/**
 * Safely receives and acknowledges server commands without executing hardware.
 * The durable journal write must succeed before the server acknowledgment is sent.
 * No actuator or serial transport is referenced by this class.
 */
class StationCommandReceiver(
    private val journal: StationCommandJournal,
    private val api: JuicedApi
) {
    fun persistAndAcknowledge(
        command: JSONObject,
        stationDid: String,
        callback: (Result<JSONObject>) -> Unit
    ) {
        val commandId = command.optString("command_id")
            .takeIf { it.isNotBlank() } ?: error("Command is missing command_id")
        val hash = sha256(canonical(command))
        journal.recordReceived(commandId, hash)
        // ACK is deliberately after the synchronous durable journal commit.
        api.acknowledgeLocalHardwareCommand(commandId, stationDid, callback)
    }

    private fun sha256(value: String): String =
        MessageDigest.getInstance("SHA-256")
            .digest(value.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }

    private fun canonical(value: JSONObject): String {
        val keys = value.keys().asSequence().toList().sorted()
        return keys.joinToString(prefix = "{", postfix = "}") { key ->
            JSONObject.quote(key) + ":" + canonicalValue(value.get(key))
        }
    }

    private fun canonical(value: JSONArray): String =
        (0 until value.length()).joinToString(prefix = "[", postfix = "]") {
            canonicalValue(value.get(it))
        }

    private fun canonicalValue(value: Any?): String = when (value) {
        is JSONObject -> canonical(value)
        is JSONArray -> canonical(value)
        JSONObject.NULL -> "null"
        is String -> JSONObject.quote(value)
        else -> value.toString()
    }
}
