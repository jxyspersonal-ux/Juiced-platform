package com.juiced.payments.hardware

import java.security.MessageDigest
import java.time.Instant

/**
 * Offline capture fixture. Raw UART bytes are stored as exact hex per read chunk;
 * timestamps and provenance travel with the bytes. This type never opens a port.
 */
data class Ts58CaptureChunk(
    val capturedAtUtc: String,
    val rawHex: String
) {
    init {
        Instant.parse(capturedAtUtc)
        require(rawHex.isNotEmpty() && rawHex.length % 2 == 0) { "Chunk must contain complete bytes" }
        require(rawHex.matches(Regex("(?i)([0-9a-f]{2})+"))) { "Chunk rawHex must be contiguous hexadecimal bytes" }
    }

    fun bytes(): ByteArray = rawHex.chunked(2).map { it.toInt(16).toByte() }.toByteArray()
}

data class Ts58CaptureProvenance(
    val captureId: String,
    val stationModel: String,
    val firmwareVersion: String,
    val devicePort: String,
    val baudRate: Int,
    val captureMethod: String,
    val supplierApprovalReference: String,
    val operatorNotes: String,
    val captureStartedAtUtc: String,
    val captureEndedAtUtc: String,
    val dataBits: Int,
    val parity: String,
    val stopBits: Int
) {
    init {
        require(captureId.isNotBlank())
        require(stationModel.isNotBlank())
        require(firmwareVersion.isNotBlank())
        require(devicePort.isNotBlank())
        require(baudRate > 0)
        require(captureMethod.isNotBlank())
        require(supplierApprovalReference.isNotBlank()) {
            "Supplier approval reference is required before a capture can be treated as an approved fixture"
        }
        val started = Instant.parse(captureStartedAtUtc)
        val ended = Instant.parse(captureEndedAtUtc)
        require(!ended.isBefore(started)) { "Capture end time must not precede its start time" }
        require(dataBits == 8 && parity.lowercase() == "none" && stopBits == 1) {
            "Only explicitly recorded serial settings are accepted; current supported profile is 8-N-1"
        }
    }
}

data class Ts58CaptureFixture(
    val provenance: Ts58CaptureProvenance,
    val chunks: List<Ts58CaptureChunk>,
    val expectedRawSha256: String
) {
    init {
        require(chunks.isNotEmpty()) { "Capture must contain at least one read chunk" }
        require(expectedRawSha256.matches(Regex("(?i)[0-9a-f]{64}"))) { "Expected SHA-256 must be 64 hex characters" }
        val timestamps = chunks.map { Instant.parse(it.capturedAtUtc) }
        require(timestamps.zipWithNext().all { (a, b) -> !b.isBefore(a) }) {
            "Chunk timestamps must be monotonic"
        }
        val captureStart = Instant.parse(provenance.captureStartedAtUtc)
        val captureEnd = Instant.parse(provenance.captureEndedAtUtc)
        require(timestamps.all { !it.isBefore(captureStart) && !it.isAfter(captureEnd) }) {
            "Every chunk timestamp must fall within the recorded capture window"
        }
        require(sha256(rawBytes()).equals(expectedRawSha256, ignoreCase = true)) {
            "Capture SHA-256 does not match the preserved raw bytes"
        }
    }

    /** Exact concatenation of captured read chunks, with no normalization. */
    fun rawBytes(): ByteArray = chunks.flatMap { it.bytes().asIterable() }.toByteArray()

    fun rawHex(): String = chunks.joinToString("") { it.rawHex.lowercase() }

    companion object {
        fun sha256(bytes: ByteArray): String = MessageDigest.getInstance("SHA-256")
            .digest(bytes)
            .joinToString("") { "%02x".format(it) }
    }
}

/** Replays recorded read boundaries and timestamps; never touches a serial device. */
object Ts58CaptureFixtureReplay {
    data class ChunkResult(
        val capturedAtUtc: String,
        val rawHex: String,
        val decoderResult: SerialFrameDecoder.Result
    )

    data class ReplayResult(
        val captureId: String,
        val rawSha256: String,
        val chunks: List<ChunkResult>,
        val verifiedFrames: List<ByteArray>
    )

    fun replay(fixture: Ts58CaptureFixture, profile: SerialFrameProfile): ReplayResult {
        val decoder = SerialFrameDecoder(profile)
        val chunkResults = fixture.chunks.map { chunk ->
            ChunkResult(chunk.capturedAtUtc, chunk.rawHex, decoder.accept(chunk.bytes()))
        }
        return ReplayResult(
            captureId = fixture.provenance.captureId,
            rawSha256 = Ts58CaptureFixture.sha256(fixture.rawBytes()),
            chunks = chunkResults,
            verifiedFrames = chunkResults.flatMap { it.decoderResult.verifiedFrames }
        )
    }
}

/**
 * Verifies the recovered vendor OUTBOUND authenticated envelope only:
 * commandId@payload + four lowercase CRC-16/MODBUS hex digits.
 * This is not asserted to be the TS58 receive-frame checksum rule.
 */
object Ts58OutboundChecksumFixtureVerifier {
    fun verifyBody(body: ByteArray, stationSecret: String): Boolean {
        if (stationSecret.isEmpty()) return false
        val text = body.toString(Charsets.UTF_8)
        val at = text.indexOf('@')
        if (at <= 0 || at == text.lastIndex) return false
        val checksumStart = text.length - 4
        if (checksumStart <= at + 1) return false
        val commandId = text.substring(0, at)
        val checksum = text.substring(checksumStart)
        if (!commandId.matches(Regex("[0-9]+")) || !checksum.matches(Regex("(?i)[0-9a-f]{4}"))) return false
        val payload = text.substring(at + 1, checksumStart)
        return checksum.equals(Ts58ProtocolCodec.crcHex(payload, stationSecret), ignoreCase = true)
    }
}
