package com.juiced.payments.hardware

import com.juiced.payments.net.JuicedApi
import org.json.JSONObject

/**
 * Delivers durable station events in order. Failed requests remain queued with the same event_id.
 * A successful duplicate response is still a successful server acknowledgment.
 */
class StationEventDelivery(
    private val outbox: StationEventOutbox,
    private val api: JuicedApi
) {
    fun deliverNext(callback: (Result<JSONObject>) -> Unit) {
        val next = outbox.pending().firstOrNull()
        if (next == null) {
            callback(Result.success(JSONObject().put("delivered", false).put("reason", "queue_empty")))
            return
        }
        api.reportHardwareEvent(next.payload) { result ->
            val finalized = result.mapCatching {
                outbox.markDelivered(next.eventId)
                it
            }
            callback(finalized)
        }
    }
}
