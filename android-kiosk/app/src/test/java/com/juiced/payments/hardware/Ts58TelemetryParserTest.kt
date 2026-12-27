package com.juiced.payments.hardware

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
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
}
