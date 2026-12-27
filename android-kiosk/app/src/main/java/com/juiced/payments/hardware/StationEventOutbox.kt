package com.juiced.payments.hardware

import android.content.Context
import android.content.SharedPreferences
import org.json.JSONObject

/**
 * Durable retry queue for station hardware events.
 * Event identity and exact JSON payload remain stable across retries and process restarts.
 * Acknowledged entries are removed only after the API returns a successful response.
 */
class StationEventOutbox(context: Context) {
    data class PendingEvent(val eventId: String, val payload: JSONObject)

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
            return PendingEvent(eventId, JSONObject(existing))
        }
        check(prefs.all.keys.count { it.startsWith(PREFIX) } < MAX_PENDING_EVENTS) {
            "Hardware event outbox is full; reconcile delivery before accepting more events"
        }
        check(prefs.edit().putString(key, encoded).commit()) {
            "Could not durably persist hardware event"
        }
        return PendingEvent(eventId, JSONObject(encoded))
    }

    @Synchronized
    fun pending(): List<PendingEvent> = prefs.all.entries
        .filter { it.key.startsWith(PREFIX) }
        .sortedBy { it.key }
        .map { (key, value) ->
            val raw = value as? String
                ?: error("Event outbox contains an invalid record; event processing must remain disabled")
            val payload = runCatching { JSONObject(raw) }.getOrElse {
                error("Event outbox is corrupted; event processing must remain disabled")
            }
            val eventId = payload.optString("event_id")
            check(eventId.length in 8..120 && key == PREFIX + eventId) {
                "Event outbox identity is inconsistent; event processing must remain disabled"
            }
            PendingEvent(eventId, payload)
        }

    /** Remove only after a successful server response; safe if called more than once. */
    @Synchronized
    fun markDelivered(eventId: String) {
        require(eventId.length in 8..120) { "Invalid event ID" }
        val key = PREFIX + eventId
        if (!prefs.contains(key)) return
        check(prefs.edit().remove(key).commit()) { "Could not remove acknowledged hardware event" }
    }

    companion object { private const val PREFIX = "event:"; private const val MAX_PENDING_EVENTS = 500 }
}
