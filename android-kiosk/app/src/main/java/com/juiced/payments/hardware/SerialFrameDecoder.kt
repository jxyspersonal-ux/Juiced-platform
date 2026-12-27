package com.juiced.payments.hardware

/**
 * A deliberately profile-driven serial frame boundary decoder.
 *
 * No production TS58 receive profile is supplied: receive delimiters, checksum
 * coverage, secret handling, and acknowledgement semantics are not verified.
 * Callers must provide values backed by captured supplier-approved fixtures.
 */
fun interface SerialFrameIntegrityVerifier {
    /** Return true only when the frame body passes the documented integrity rule. */
    fun verify(body: ByteArray): Boolean
}

data class SerialFrameProfile(
    val startDelimiter: ByteArray,
    val endDelimiter: ByteArray,
    val maxFrameBytes: Int,
    val integrityVerifier: SerialFrameIntegrityVerifier
) {
    init {
        require(startDelimiter.isNotEmpty()) { "Start delimiter is required" }
        require(endDelimiter.isNotEmpty()) { "End delimiter is required" }
        require(maxFrameBytes >= startDelimiter.size + endDelimiter.size + 1) {
            "Maximum frame size cannot hold delimiters and a body"
        }
    }
}

/**
 * Incremental, bounded decoder. It preserves incomplete frames between calls,
 * emits only complete frames that pass the supplied verifier, and drops noise,
 * malformed/oversized frames, and invalid-integrity frames.
 *
 * This class does not imply that its profile matches any particular TS58
 * firmware revision. It has no default profile and cannot activate hardware.
 */
class SerialFrameDecoder(private val profile: SerialFrameProfile) {
    data class Result(
        val verifiedFrames: List<ByteArray>,
        val discardedNoiseBytes: Int,
        val rejectedFrames: Int,
        val bufferedBytes: Int
    )

    private val buffer = ArrayList<Byte>(profile.maxFrameBytes)

    @Synchronized
    fun accept(chunk: ByteArray): Result {
        val frames = mutableListOf<ByteArray>()
        var noise = 0
        var rejected = 0

        for (byte in chunk) {
            buffer.add(byte)
            if (buffer.size > profile.maxFrameBytes) {
                // Fail closed: discard through the next possible start delimiter.
                val start = findSequence(buffer, profile.startDelimiter, 1)
                if (start >= 0) {
                    repeat(start) { buffer.removeAt(0) }
                } else {
                    // Preserve a possible partial start delimiter at the tail so
                    // a delimiter split across the next read can still resync.
                    val keep = longestSuffixMatchingPrefix(buffer, profile.startDelimiter)
                    val discard = buffer.size - keep
                    if (discard > 0) {
                        repeat(discard) { buffer.removeAt(0) }
                        noise += discard
                    }
                }
                rejected++
                continue
            }

            while (true) {
                val start = findSequence(buffer, profile.startDelimiter, 0)
                if (start < 0) {
                    val keep = longestSuffixMatchingPrefix(buffer, profile.startDelimiter)
                    val discard = buffer.size - keep
                    if (discard > 0) {
                        repeat(discard) { buffer.removeAt(0) }
                        noise += discard
                    }
                    break
                }
                if (start > 0) {
                    repeat(start) { buffer.removeAt(0) }
                    noise += start
                }

                val end = findSequence(buffer, profile.endDelimiter, profile.startDelimiter.size)
                if (end < 0) break

                val frameEndExclusive = end + profile.endDelimiter.size
                val body = buffer.subList(profile.startDelimiter.size, end).toByteArray()
                repeat(frameEndExclusive) { buffer.removeAt(0) }
                if (body.isNotEmpty() && profile.integrityVerifier.verify(body)) {
                    frames += body
                } else {
                    rejected++
                }
            }
        }
        return Result(frames, noise, rejected, buffer.size)
    }

    @Synchronized
    fun reset() {
        buffer.clear()
    }

    private fun findSequence(source: List<Byte>, target: ByteArray, from: Int): Int {
        if (target.isEmpty() || source.size < target.size) return -1
        val last = source.size - target.size
        for (index in from.coerceAtLeast(0)..last) {
            var matches = true
            for (offset in target.indices) {
                if (source[index + offset] != target[offset]) {
                    matches = false
                    break
                }
            }
            if (matches) return index
        }
        return -1
    }

    private fun longestSuffixMatchingPrefix(source: List<Byte>, target: ByteArray): Int {
        val maximum = minOf(source.size, target.size - 1)
        for (length in maximum downTo 1) {
            var matches = true
            for (offset in 0 until length) {
                if (source[source.size - length + offset] != target[offset]) {
                    matches = false
                    break
                }
            }
            if (matches) return length
        }
        return 0
    }
}
