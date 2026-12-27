package com.juiced.payments.hardware

import org.json.JSONObject
import java.security.MessageDigest
import java.util.UUID

/**
 * Converts only parsed, already-framed telemetry into API event records.
 * The caller must supply payload bytes from a separately verified transport/framing layer.
 * This class never reads a UART, infers frames, or treats unknown telemetry as a success.
 */
class Ts58TelemetryEventMapper {
    data class Mapping(val event: JSONObject?, val ignoredReason: String?)

    fun mapVerifiedPayload(
        stationDid: String,
        payload: String,
        resolveRentalForBattery: (String) -> String?
    ): Mapping {
        require(stationDid.length in 2..120) { "Invalid station DID" }
        val message = Ts58TelemetryParser.parse(payload)
        val eventId = stableEventId(stationDid, payload, message.act)
        return when (message.act) {
            "heartbeat" -> Mapping(
                JSONObject()
                    .put("station_did", stationDid)
                    .put("event_id", eventId)
                    .put("event_type", "heartbeat")
                    .put("payload", fieldsJson(message.fields)),
                null
            )
            "return_back" -> {
                val batteryId = message.fields["ID"]
                    ?.takeIf { it.length in 1..120 }
                    ?: throw IllegalArgumentException("Successful return telemetry is missing a battery ID")
                val slot = message.intOrNull("SLOT")
                    ?.takeIf { it in 1..1000 }
                    ?: throw IllegalArgumentException("Successful return telemetry has no valid slot")
                val rentalId = resolveRentalForBattery(batteryId)
                    ?.takeIf { it.matches(Regex("[A-Za-z0-9-]{8,80}")) }
                    ?: throw IllegalStateException("Battery return cannot be correlated to a known rental; event was not queued")
                Mapping(
                    JSONObject()
                        .put("station_did", stationDid)
                        .put("event_id", eventId)
                        .put("event_type", "battery_returned")
                        .put("rental_id", rentalId)
                        .put("battery_id", batteryId)
                        .put("slot_number", slot)
                        .put("payload", fieldsJson(message.fields)),
                    null
                )
            }
            "return_key" -> Mapping(
                null,
                "Controller reported return_key; it is not a successful return and has no supported failure-event mapping."
            )
            else -> error("Parser returned an unsupported telemetry action")
        }
    }

    private fun fieldsJson(fields: Map<String, String>): JSONObject =
        JSONObject().also { json -> fields.toSortedMap().forEach { (key, value) -> json.put(key, value) } }

    private fun stableEventId(stationDid: String, payload: String, act: String): String {
        // Heartbeats are observations, not content-addressed facts: each observation
        // gets a fresh ID, then the outbox preserves it unchanged across retries.
        if (act == "heartbeat") return "ts58-" + UUID.randomUUID().toString()
        // Return telemetry is content-addressed so replaying the same controller frame
        // cannot create a second battery-return event.
        val source = stationDid + ":" + payload.trim()
        val digest = MessageDigest.getInstance("SHA-256")
            .digest(source.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }
        return "ts58-" + digest.take(48)
    }
}

/** Parse, correlate, and durably enqueue one verified telemetry payload. */
class StationTelemetryIngestor(
    private val mapper: Ts58TelemetryEventMapper,
    private val outbox: StationEventOutbox
) {
    fun acceptVerifiedPayload(
        stationDid: String,
        payload: String,
        resolveRentalForBattery: (String) -> String?
    ): Ts58TelemetryEventMapper.Mapping {
        val mapping = mapper.mapVerifiedPayload(stationDid, payload, resolveRentalForBattery)
        mapping.event?.let { outbox.enqueue(it) }
        return mapping
    }
}
