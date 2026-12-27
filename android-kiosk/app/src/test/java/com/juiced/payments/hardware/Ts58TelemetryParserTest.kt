package com.juiced.payments.hardware

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class Ts58TelemetryParserTest {
    @Test
    fun parsesDocumentedHeartbeatFieldsAndPreservesUnknownValues() {
        val message = Ts58TelemetryParser.parse(
            "ACT:heartbeat;STATUS:0;APN:5;SLOTSTATUS:0F-0F;USABLE_BATTERY:3;TOTAL:8;CSQ:21;\r\n"
        )
        assertEquals("heartbeat", message.act)
        assertEquals(0, message.intOrNull("STATUS"))
        assertEquals("0F-0F", message.fields["SLOTSTATUS"])
        assertEquals("21", message.fields["CSQ"])
    }

    @Test
    fun parsesSuccessfulReturnTelemetry() {
        val message = Ts58TelemetryParser.parse(
            "ACT:return_back;ID:BAT-123;STATIONID:ST-1;SLOT:4;POWER:88;VOL:4.1;CUR:1.2;USBTYPE:3;SLOTSTATUS:1;BATSTATUS:0;"
        )
        assertEquals("return_back", message.act)
        assertEquals("BAT-123", message.fields["ID"])
        assertEquals(4, message.intOrNull("SLOT"))
    }

    @Test
    fun parsesFailedReturnTelemetryWithoutTreatingItAsSuccess() {
        val message = Ts58TelemetryParser.parse("ACT:return_key;ID:BAT-123;SLOT:4;")
        assertEquals("return_key", message.act)
    }

    @Test
    fun rejectsUnsupportedAct() {
        assertThrows(IllegalArgumentException::class.java) {
            Ts58TelemetryParser.parse("ACT:dispense;SLOT:1;")
        }
    }

    @Test
    fun rejectsDuplicateKeysAndMalformedFields() {
        assertThrows(IllegalArgumentException::class.java) {
            Ts58TelemetryParser.parse("ACT:heartbeat;STATUS:0;STATUS:1;")
        }
        assertThrows(IllegalArgumentException::class.java) {
            Ts58TelemetryParser.parse("ACT:heartbeat;broken;")
        }
    }

    @Test
    fun rejectsPayloadLargerThanBoundedReceiveFrame() {
        val oversized = "ACT:heartbeat;DATA:" + "x".repeat(Ts58TelemetryParser.MAX_PAYLOAD_BYTES)
        assertThrows(IllegalArgumentException::class.java) {
            Ts58TelemetryParser.parse(oversized)
        }
    }

    @Test
    fun rejectsExcessiveFieldCount() {
        val fields = (1..Ts58TelemetryParser.MAX_FIELDS).joinToString(";") { "F$it:x" }
        assertThrows(IllegalArgumentException::class.java) {
            Ts58TelemetryParser.parse("ACT:heartbeat;$fields")
        }
    }

    @Test
    fun rejectsMissingActAndEmptyPayload() {
        assertThrows(IllegalArgumentException::class.java) { Ts58TelemetryParser.parse("STATUS:0;") }
        assertThrows(IllegalArgumentException::class.java) { Ts58TelemetryParser.parse("  ") }
    }

    @Test
    fun mapsHeartbeatToStableOutboxEvent() {
        val mapper = Ts58TelemetryEventMapper()
        val first = mapper.mapVerifiedPayload("DID-1", "ACT:heartbeat;STATUS:0;CSQ:21;", { null })
        val second = mapper.mapVerifiedPayload("DID-1", "ACT:heartbeat;STATUS:0;CSQ:21;", { null })
        assertEquals("heartbeat", first.event?.getString("event_type"))
        assertTrue(first.event?.getString("event_id") != second.event?.getString("event_id"))
        assertEquals("DID-1", first.event?.getString("station_did"))
    }

    @Test
    fun mapsSuccessfulBatteryReturnOnlyWhenRentalCorrelationExists() {
        val mapper = Ts58TelemetryEventMapper()
        val payload = "ACT:return_back;ID:BAT-123;SLOT:4;POWER:88;"
        val mapped = mapper.mapVerifiedPayload("DID-1", payload) { battery ->
            if (battery == "BAT-123") "rental-12345678" else null
        }
        assertEquals("battery_returned", mapped.event?.getString("event_type"))
        assertEquals("rental-12345678", mapped.event?.getString("rental_id"))
        assertEquals("BAT-123", mapped.event?.getString("battery_id"))
        assertEquals(4, mapped.event?.getInt("slot_number"))
    }

    @Test
    fun replayedReturnTelemetryProducesSameEventIdentity() {
        val mapper = Ts58TelemetryEventMapper()
        val payload = "ACT:return_back;ID:BAT-123;SLOT:4;"
        val first = mapper.mapVerifiedPayload("DID-1", payload) { "rental-12345678" }
        val second = mapper.mapVerifiedPayload("DID-1", payload) { "rental-12345678" }
        assertEquals(first.event?.getString("event_id"), second.event?.getString("event_id"))
    }

    @Test
    fun refusesUncorrelatedReturnAndDoesNotInventRental() {
        val mapper = Ts58TelemetryEventMapper()
        assertThrows(IllegalStateException::class.java) {
            mapper.mapVerifiedPayload("DID-1", "ACT:return_back;ID:BAT-123;SLOT:4;") { null }
        }
    }

    @Test
    fun failedReturnTelemetryIsNotMappedAsSuccessOrDispenseFailure() {
        val mapper = Ts58TelemetryEventMapper()
        val mapped = mapper.mapVerifiedPayload("DID-1", "ACT:return_key;ID:BAT-123;SLOT:4;") { null }
        assertEquals(null, mapped.event)
        assertEquals(true, mapped.ignoredReason?.contains("not a successful return"))
    }
}
