package com.juiced.payments.hardware

import android.content.Context
import android.content.SharedPreferences
import org.json.JSONObject

/**
 * Durable retry queue for station hardware events.
 * Event identity, exact JSON payload, and enqueue order remain stable across retries and restarts.
 * Acknowledged entries are removed only after the API returns a successful response.
 */
class StationEventOutbox(context: Context) {
    data class PendingEvent(val eventId: String, val payload: JSONObject, val sequence: Long)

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
        val key = PREFIX + eventId
        val existing = prefs.getString(key, null)
        if (existing != null) {
            check(existing == encoded) { "Event ID was reused with a different payload" }
            return PendingEvent(eventId, JSONObject(existing), sequenceFor(eventId))
        }
        check(prefs.all.keys.count { it.startsWith(PREFIX) } < MAX_PENDING_EVENTS) {
            "Hardware event outbox is full; reconcile delivery before accepting more events"
        }
        val sequence = nextSequence()
        check(sequence < Long.MAX_VALUE) { "Event outbox sequence exhausted; event processing must remain disabled" }
        check(
            prefs.edit()
                .putString(key, encoded)
                .putString(SEQUENCE_PREFIX + eventId, sequence.toString())
                .putString(NEXT_SEQUENCE_KEY, (sequence + 1).toString())
                .commit()
        ) { "Could not durably persist hardware event and enqueue order" }
        return PendingEvent(eventId, JSONObject(encoded), sequence)
    }

    @Synchronized
    fun pending(): List<PendingEvent> {
        val entries = prefs.all.entries.filter { it.key.startsWith(PREFIX) }.map { (key, value) ->
            val raw = value as? String
                ?: error("Event outbox contains an invalid record; event processing must remain disabled")
            val payload = runCatching { JSONObject(raw) }.getOrElse {
                error("Event outbox is corrupted; event processing must remain disabled")
            }
            val eventId = payload.optString("event_id")
            check(eventId.length in 8..120 && key == PREFIX + eventId) {
                "Event outbox identity is inconsistent; event processing must remain disabled"
            }
            PendingEvent(eventId, payload, sequenceFor(eventId))
        }
        check(entries.map { it.sequence }.toSet().size == entries.size) {
            "Event outbox contains duplicate enqueue sequences; event processing must remain disabled"
        }
        return entries.sortedBy { it.sequence }
    }

    /** Remove only after a successful server response; safe if called more than once. */
    @Synchronized
    fun markDelivered(eventId: String) {
        require(eventId.length in 8..120) { "Invalid event ID" }
        val key = PREFIX + eventId
        if (!prefs.contains(key)) return
        // Do not discard an entry whose ordering metadata is missing or corrupt.
        sequenceFor(eventId)
        check(
            prefs.edit()
                .remove(key)
                .remove(SEQUENCE_PREFIX + eventId)
                .commit()
        ) { "Could not remove acknowledged hardware event" }
    }

    private fun sequenceFor(eventId: String): Long {
        val raw = prefs.getString(SEQUENCE_PREFIX + eventId, null)
            ?: error("Event outbox is missing enqueue order metadata; event processing must remain disabled")
        return raw.toLongOrNull()?.takeIf { it >= 0L }
            ?: error("Event outbox enqueue order metadata is invalid; event processing must remain disabled")
    }

    private fun nextSequence(): Long {
        val raw = prefs.getString(NEXT_SEQUENCE_KEY, null)
        if (raw == null) {
            check(prefs.all.keys.none { it.startsWith(PREFIX) }) {
                "Event outbox sequence counter is missing; event processing must remain disabled"
            }
            return 0L
        }
        return raw.toLongOrNull()?.takeIf { it >= 0L }
            ?: error("Event outbox sequence counter is invalid; event processing must remain disabled")
    }

    companion object {
        private const val PREFIX = "event:"
        private const val SEQUENCE_PREFIX = "sequence:"
        private const val NEXT_SEQUENCE_KEY = "meta:next_sequence"
        private const val MAX_PENDING_EVENTS = 500
    }
}
