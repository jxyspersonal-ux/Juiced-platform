package com.juiced.payments.hardware

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.assertThrows
import org.junit.Test
import java.nio.charset.StandardCharsets

class Ts58CaptureFixtureTest {
    private fun fixture(chunks: List<Ts58CaptureChunk>): Ts58CaptureFixture {
        val raw = chunks.flatMap { it.bytes().asIterable() }.toByteArray()
        return Ts58CaptureFixture(
            provenance = Ts58CaptureProvenance(
                captureId = "capture-test-001",
                stationModel = "ZC-H133M",
                firmwareVersion = "supplier-version-to-be-recorded",
                devicePort = "supplier-approved-port",
                baudRate = 115200,
                captureMethod = "supplier-approved-read-only-capture",
                supplierApprovalReference = "SUPPLIER-APPROVAL-REFERENCE",
                operatorNotes = "Synthetic unit-test bytes only; not a TS58 capture",
                captureStartedAtUtc = "2026-12-27T15:00:00Z",
                captureEndedAtUtc = "2026-12-27T15:00:02Z",
                dataBits = 8,
                parity = "none",
                stopBits = 1
            ),
            chunks = chunks,
            expectedRawSha256 = Ts58CaptureFixture.sha256(raw)
        )
    }

    @Test
    fun fixturePreservesExactBytesChunkBoundariesAndTimestampsDuringReplay() {
        val captured = fixture(
            listOf(
                Ts58CaptureChunk("2026-12-27T15:00:00Z", "5b4f"),
                Ts58CaptureChunk("2026-12-27T15:00:01Z", "4b3a3132335d")
            )
        )
        val profile = SerialFrameProfile(
            byteArrayOf('['.code.toByte()),
            byteArrayOf(']'.code.toByte()),
            32,
            SerialFrameIntegrityVerifier { String(it, StandardCharsets.US_ASCII).startsWith("OK:") }
        )

        val replay = Ts58CaptureFixtureReplay.replay(captured, profile)

        assertEquals("5b4f4b3a3132335d", captured.rawHex())
        assertEquals(captured.rawHex(), replay.chunks.joinToString("") { it.rawHex.lowercase() })
        assertEquals(listOf("2026-12-27T15:00:00Z", "2026-12-27T15:00:01Z"), replay.chunks.map { it.capturedAtUtc })
        assertEquals(listOf("OK:123"), replay.verifiedFrames.map { String(it, StandardCharsets.US_ASCII) })
        assertEquals(captured.expectedRawSha256, replay.rawSha256)
    }

    @Test
    fun fixtureRejectsRawByteHashMismatch() {
        val chunk = Ts58CaptureChunk("2026-12-27T15:00:00Z", "4142")
        assertThrows(IllegalArgumentException::class.java) {
            Ts58CaptureFixture(
                Ts58CaptureProvenance("id", "model", "fw", "port", 115200, "read-only", "approval", "notes", "2026-12-27T15:00:00Z", "2026-12-27T15:00:02Z", 8, "none", 1),
                listOf(chunk),
                "0".repeat(64)
            )
        }
    }

    @Test
    fun fixtureRejectsMissingSupplierApprovalProvenance() {
        assertThrows(IllegalArgumentException::class.java) {
            Ts58CaptureProvenance("id", "model", "fw", "port", 115200, "read-only", " ", "notes", "2026-12-27T15:00:00Z", "2026-12-27T15:00:02Z", 8, "none", 1)
        }
    }

    @Test
    fun fixtureRejectsOutOfOrderChunkTimestamps() {
        val chunks = listOf(
            Ts58CaptureChunk("2026-12-27T15:00:01Z", "41"),
            Ts58CaptureChunk("2026-12-27T15:00:00Z", "42")
        )
        val raw = chunks.flatMap { it.bytes().asIterable() }.toByteArray()
        assertThrows(IllegalArgumentException::class.java) {
            Ts58CaptureFixture(
                Ts58CaptureProvenance("id", "model", "fw", "port", 115200, "read-only", "approval", "notes", "2026-12-27T15:00:00Z", "2026-12-27T15:00:02Z", 8, "none", 1),
                chunks,
                Ts58CaptureFixture.sha256(raw)
            )
        }
    }

    @Test
    fun fixtureRejectsChunkOutsideCaptureWindow() {
        val chunk = Ts58CaptureChunk("2026-12-27T15:00:03Z", "41")
        val raw = chunk.bytes()
        assertThrows(IllegalArgumentException::class.java) {
            Ts58CaptureFixture(
                Ts58CaptureProvenance("id", "model", "fw", "port", 115200, "read-only", "approval", "notes", "2026-12-27T15:00:00Z", "2026-12-27T15:00:02Z", 8, "none", 1),
                listOf(chunk),
                Ts58CaptureFixture.sha256(raw)
            )
        }
    }

    @Test
    fun provenanceRejectsUnrecordedOrUnsupportedSerialSettings() {
        assertThrows(IllegalArgumentException::class.java) {
            Ts58CaptureProvenance("id", "model", "fw", "port", 115200, "read-only", "approval", "notes", "2026-12-27T15:00:00Z", "2026-12-27T15:00:02Z", 7, "even", 2)
        }
    }

    @Test
    fun outboundChecksumVerifierAcceptsOnlyRecoveredVendorEnvelope() {
        val body = "7@ABCad13".toByteArray(StandardCharsets.US_ASCII)
        assertTrue(Ts58OutboundChecksumFixtureVerifier.verifyBody(body, "secret"))
        assertFalse(Ts58OutboundChecksumFixtureVerifier.verifyBody("7@ABC0000".toByteArray(), "secret"))
        assertFalse(Ts58OutboundChecksumFixtureVerifier.verifyBody(body, ""))
    }

    @Test
    fun telemetryParserAcceptsExistingDocumentedPayloadExamplesAfterFrameVerification() {
        val heartbeat = Ts58TelemetryParser.parse(
            "ACT:heartbeat;STATUS:0;APN:5;SLOTSTATUS:0F-0F;USABLE_BATTERY:3;TOTAL:8;CSQ:21;"
        )
        val returned = Ts58TelemetryParser.parse(
            "ACT:return_back;ID:BAT-123;STATIONID:ST-1;SLOT:4;POWER:88;VOL:4.1;CUR:1.2;USBTYPE:3;SLOTSTATUS:1;BATSTATUS:0;"
        )
        val failedReturn = Ts58TelemetryParser.parse("ACT:return_key;ID:BAT-123;SLOT:4;")

        assertEquals("heartbeat", heartbeat.act)
        assertEquals("return_back", returned.act)
        assertEquals("return_key", failedReturn.act)
        assertEquals("BAT-123", returned.fields["ID"])
    }
}
