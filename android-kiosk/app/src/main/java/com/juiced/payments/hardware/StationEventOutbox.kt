package com.juiced.payments.hardware

import android.content.Context
import android.content.SharedPreferences
import org.json.JSONObject

/**
 * Durable retry queue for station hardware events.
 * Event identity and exact JSON payload remain stable across retries and process restarts.
 * Queue order is a persisted monotonic sequence, never derived from event IDs.
 * Acknowledged entries are removed only after the API returns a successful response.
 */
class StationEventOutbox(context: Context) {
    data class PendingEvent(val eventId: String, val payload: JSONObject)

    private data class StoredEvent(val key: String, val sequence: Long, val event: PendingEvent)

    private val prefs: SharedPreferences =
        context.getSharedPreferences("juiced_station_event_outbox_v1", Context.MODE_PRIVATE)

    @Synchronized
    fun enqueue(event: JSONObject): PendingEvent {
        val eventId = event.optString("event_id")
        require(eventId.length in 8..120) { "Event ID must contain 8 to 120 characters" }
        require(event.optString("station_did").length in 2..120) { "Event station DID is invalid" }
        require(event.optString("event_type") in setOf("dispense_confirmed", "battery_returned", "dispense_failed", "heartbeat")) {
            "Unsupported hardware event type"
        }
        val encoded = event.toString()
        require(encoded.toByteArray(Charsets.UTF_8).size <= 16_384) { "Hardware event exceeds the API 16 KB limit" }

        // Validate/migrate the existing queue before accepting another durable event.
        val existing = pending().firstOrNull { it.eventId == eventId }
        if (existing != null) {
            check(existing.payload.toString() == encoded) { "Event ID was reused with a different payload" }
            return existing
        }
        check(pending().size < MAX_PENDING_EVENTS) {
            "Hardware event outbox is full; reconcile delivery before accepting more events"
        }

        val sequence = nextSequence()
        val key = sequencedKey(sequence, eventId)
        check(!prefs.contains(key)) { "Outbox sequence collision; event processing must remain disabled" }
        check(prefs.edit()
            .putLong(NEXT_SEQUENCE_KEY, sequence + 1)
            .putString(key, encoded)
            .commit()) {
            "Could not durably persist hardware event"
        }
        return PendingEvent(eventId, JSONObject(encoded))
    }

    @Synchronized
    fun pending(): List<PendingEvent> = readStoredEvents().map { it.event }

    /** Remove only after a successful server response; safe if called more than once. */
    @Synchronized
    fun markDelivered(eventId: String) {
        require(eventId.length in 8..120) { "Invalid event ID" }
        val stored = readStoredEvents().firstOrNull { it.event.eventId == eventId } ?: return
        check(prefs.edit().remove(stored.key).commit()) {
            "Could not remove acknowledged hardware event"
        }
    }

    /**
     * Old versions keyed entries by event ID, so their original enqueue order was not recorded
     * and cannot be reconstructed. Upgrade those entries once in deterministic key order;
     * every event enqueued by this version receives a true monotonic FIFO sequence.
     */
    private fun migrateLegacyEntries() {
        val legacy = prefs.all.keys
            .filter { it.startsWith(PREFIX) && sequenceFromKey(it) == null }
            .sorted()
        if (legacy.isEmpty()) return

        var sequence = nextSequence()
        val editor = prefs.edit()
        for (oldKey in legacy) {
            val raw = prefs.getString(oldKey, null)
                ?: error("Event outbox contains an invalid legacy record; event processing must remain disabled")
            val payload = runCatching { JSONObject(raw) }.getOrElse {
                error("Event outbox is corrupted; event processing must remain disabled")
            }
            val eventId = payload.optString("event_id")
            check(eventId.length in 8..120 && oldKey == PREFIX + eventId) {
                "Legacy event outbox identity is inconsistent; event processing must remain disabled"
            }
            val newKey = sequencedKey(sequence, eventId)
            check(!prefs.contains(newKey)) { "Legacy event migration collided with an existing entry" }
            editor.remove(oldKey).putString(newKey, raw)
            sequence += 1
        }
        check(editor.putLong(NEXT_SEQUENCE_KEY, sequence).commit()) {
            "Could not migrate legacy event outbox ordering"
        }
    }

    private fun readStoredEvents(): List<StoredEvent> {
        migrateLegacyEntries()
        return prefs.all.entries
            .filter { it.key.startsWith(PREFIX) }
            .map { (key, value) ->
                val raw = value as? String
                    ?: error("Event outbox contains an invalid record; event processing must remain disabled")
                val payload = runCatching { JSONObject(raw) }.getOrElse {
                    error("Event outbox is corrupted; event processing must remain disabled")
                }
                val eventId = payload.optString("event_id")
                val sequence = sequenceFromKey(key)
                    ?: error("Event outbox ordering metadata is invalid; event processing must remain disabled")
                check(eventId.length in 8..120 && key == sequencedKey(sequence, eventId)) {
                    "Event outbox identity is inconsistent; event processing must remain disabled"
                }
                StoredEvent(key, sequence, PendingEvent(eventId, payload))
            }
            .sortedBy { it.sequence }
    }

    private fun nextSequence(): Long {
        val sequence = try {
            prefs.getLong(NEXT_SEQUENCE_KEY, 0L)
        } catch (_: ClassCastException) {
            error("Event outbox sequence metadata is corrupt; event processing must remain disabled")
        }
        check(sequence >= 0L && sequence < Long.MAX_VALUE) {
            "Event outbox sequence is exhausted or invalid; event processing must remain disabled"
        }
        return sequence
    }

    private fun sequenceFromKey(key: String): Long? {
        if (!key.startsWith(PREFIX)) return null
        val suffix = key.removePrefix(PREFIX)
        val separator = suffix.indexOf(':')
        if (separator != SEQUENCE_WIDTH || suffix.substring(0, separator).any { !it.isDigit() }) return null
        return suffix.substring(0, separator).toLongOrNull()
    }

    private fun sequencedKey(sequence: Long, eventId: String): String =
        PREFIX + sequence.toString().padStart(SEQUENCE_WIDTH, '0') + ":" + eventId

    companion object {
        private const val PREFIX = "event:"
        private const val NEXT_SEQUENCE_KEY = "next_sequence"
        private const val SEQUENCE_WIDTH = 20
        private const val MAX_PENDING_EVENTS = 500
    }
}
