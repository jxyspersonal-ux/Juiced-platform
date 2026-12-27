package com.juiced.payments.hardware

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
    private val acknowledge: (String, String, (Result<JSONObject>) -> Unit) -> Unit
) {
    fun persistAndAcknowledge(
        command: JSONObject,
        stationDid: String,
        callback: (Result<JSONObject>) -> Unit
    ) {
        val commandId = command.optString("command_id")
            .takeIf { it.isNotBlank() && it.length <= 128 } ?: error("Command is missing or has an invalid command_id")
        val rentalId = command.optString("rental_id")
            .takeIf { it.matches(Regex("[A-Za-z0-9-]{8,80}")) } ?: error("Command has an invalid rental_id")
        require(command.optString("operation") == "release_slot") {
            "Unsupported station operation; command was not acknowledged"
        }
        val params = command.optJSONObject("params")
            ?: error("Release command is missing parameters")
        val slotNumber = params.optInt("slot_number", -1)
        val cableType = params.optInt("cable_type", -1)
        require(slotNumber in 1..1000) { "Release command has an invalid slot number" }
        require(cableType in 1..3) { "Release command has an invalid cable type" }
        require(params.optString("rental_id") == rentalId) {
            "Release command rental identity does not match its parameters"
        }
        val hash = sha256(canonical(command))
        journal.recordReceived(commandId, hash)
        // ACK is deliberately after the synchronous durable journal commit.
        acknowledge(commandId, stationDid, callback)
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
