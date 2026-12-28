package com.juiced.payments.hardware

import android.content.Context
import android.content.SharedPreferences
import org.json.JSONObject

/**
 * Durable at-most-once command journal.
 *
 * The EXECUTING marker is synchronously persisted BEFORE any future actuator call.
 * If the process dies after that point, the command becomes OUTCOME_UNKNOWN and
 * must be reconciled against physical telemetry; it is never automatically replayed.
 */
class StationCommandJournal(context: Context) {
    enum class State { RECEIVED, EXECUTING, OUTCOME_UNKNOWN, CONFIRMED, FAILED }

    data class Entry(val commandId: String, val payloadHash: String, val state: State)

    private val prefs: SharedPreferences =
        context.getSharedPreferences("juiced_station_command_journal_v1", Context.MODE_PRIVATE)

    @Synchronized
    fun recordReceived(commandId: String, payloadHash: String): Entry {
        require(commandId.isNotBlank() && commandId.length <= 128) { "Invalid command ID" }
        require(payloadHash.matches(Regex("[a-fA-F0-9]{64}"))) { "Payload hash must be SHA-256" }
        val existing = read(commandId)
        if (existing != null) {
            require(existing.payloadHash.equals(payloadHash, ignoreCase = true)) {
                "Command ID was reused with a different payload"
            }
            return existing
        }
        val entry = Entry(commandId, payloadHash.lowercase(), State.RECEIVED)
        persist(entry)
        return entry
    }

    /** Returns true only once. Caller must not actuate unless this returns true. */
    @Synchronized
    fun claimForExecution(commandId: String): Boolean {
        val entry = read(commandId) ?: error("Command must be durably received before execution")
        if (entry.state != State.RECEIVED) return false
        persist(entry.copy(state = State.EXECUTING))
        return true
    }

    @Synchronized
    fun markOutcomeUnknown(commandId: String) = transition(commandId, State.EXECUTING, State.OUTCOME_UNKNOWN)

    @Synchronized
    fun markConfirmed(commandId: String) = transition(commandId, State.EXECUTING, State.CONFIRMED)

    @Synchronized
    fun markFailed(commandId: String) = transition(commandId, State.EXECUTING, State.FAILED)

    @Synchronized
    fun get(commandId: String): Entry? = read(commandId)

    /** Call once on process startup before accepting new dispense work. */
    @Synchronized
    fun recoverInterruptedExecutions(): List<Entry> {
        val recovered = mutableListOf<Entry>()
        for ((key, value) in prefs.all) {
            if (!key.startsWith(PREFIX)) continue
            val json = runCatching { JSONObject(value as String) }.getOrElse {
                error("Command journal is corrupted; station command processing must remain disabled")
            }
            val commandId = json.optString("commandId")
            val payloadHash = json.optString("payloadHash")
            val stateName = json.optString("state")
            val state = runCatching { State.valueOf(stateName) }.getOrElse {
                error("Command journal contains an unknown state; station command processing must remain disabled")
            }
            check(commandId.isNotBlank() && commandId.length <= 128 && key == PREFIX + commandId) {
                "Command journal identity is inconsistent; station command processing must remain disabled"
            }
            check(payloadHash.matches(Regex("[a-fA-F0-9]{64}"))) {
                "Command journal payload hash is invalid; station command processing must remain disabled"
            }
            if (state != State.EXECUTING) continue
            val entry = Entry(commandId, payloadHash.lowercase(), State.OUTCOME_UNKNOWN)
            persist(entry)
            recovered += entry
        }
        return recovered
    }

    private fun transition(commandId: String, expected: State, next: State) {
        val entry = read(commandId) ?: error("Unknown command ID")
        if (entry.state == next) return
        check(entry.state == expected) { "Invalid command transition: ${entry.state} -> $next" }
        persist(entry.copy(state = next))
    }

    private fun read(commandId: String): Entry? {
        val raw = prefs.getString(PREFIX + commandId, null) ?: return null
        val json = JSONObject(raw)
        return Entry(
            json.getString("commandId"),
            json.getString("payloadHash"),
            State.valueOf(json.getString("state"))
        )
    }

    private fun persist(entry: Entry) {
        val value = JSONObject()
            .put("commandId", entry.commandId)
            .put("payloadHash", entry.payloadHash)
            .put("state", entry.state.name)
            .toString()
        check(prefs.edit().putString(PREFIX + entry.commandId, value).commit()) {
            "Could not durably persist station command state"
        }
    }

    companion object { private const val PREFIX = "command:" }
}
