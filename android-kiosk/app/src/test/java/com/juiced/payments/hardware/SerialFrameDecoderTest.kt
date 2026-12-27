package com.juiced.payments.hardware

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.charset.StandardCharsets.US_ASCII

class SerialFrameDecoderTest {
    private fun profile(maxBytes: Int = 32) = SerialFrameProfile(
        startDelimiter = byteArrayOf('['.code.toByte()),
        endDelimiter = byteArrayOf(']'.code.toByte()),
        maxFrameBytes = maxBytes,
        // Synthetic test rule only. This is not a TS58 checksum specification.
        integrityVerifier = SerialFrameIntegrityVerifier { body ->
            String(body, US_ASCII).startsWith("OK:")
        }
    )

    @Test
    fun fragmentedFrameIsBufferedUntilCompleteAndVerified() {
        val decoder = SerialFrameDecoder(profile())
        val first = decoder.accept("[O".toByteArray(US_ASCII))
        assertTrue(first.verifiedFrames.isEmpty())
        assertEquals(2, first.bufferedBytes)

        val second = decoder.accept("K:123]".toByteArray(US_ASCII))
        assertEquals(1, second.verifiedFrames.size)
        assertEquals("OK:123", String(second.verifiedFrames.single(), US_ASCII))
        assertEquals(0, second.bufferedBytes)
    }

    @Test
    fun concatenatedFramesAreSeparatedInOrder() {
        val decoder = SerialFrameDecoder(profile())
        val result = decoder.accept("noise[OK:1][OK:2]".toByteArray(US_ASCII))
        assertEquals(listOf("OK:1", "OK:2"), result.verifiedFrames.map { String(it, US_ASCII) })
        assertEquals(5, result.discardedNoiseBytes)
        assertEquals(0, result.bufferedBytes)
    }

    @Test
    fun invalidIntegrityFrameIsRejectedAndFollowingFrameStillDecodes() {
        val decoder = SerialFrameDecoder(profile())
        val result = decoder.accept("[BAD:1][OK:2]".toByteArray(US_ASCII))
        assertEquals(1, result.rejectedFrames)
        assertEquals(listOf("OK:2"), result.verifiedFrames.map { String(it, US_ASCII) })
    }

    @Test
    fun partialStartDelimiterSuffixIsPreservedAcrossChunks() {
        val decoder = SerialFrameDecoder(
            SerialFrameProfile(
                startDelimiter = byteArrayOf('<'.code.toByte(), '<'.code.toByte()),
                endDelimiter = byteArrayOf('>'.code.toByte(), '>'.code.toByte()),
                maxFrameBytes = 32,
                integrityVerifier = SerialFrameIntegrityVerifier { it.isNotEmpty() }
            )
        )
        val first = decoder.accept("noise<".toByteArray(US_ASCII))
        assertEquals(5, first.discardedNoiseBytes)
        assertEquals(1, first.bufferedBytes)
        val second = decoder.accept("<payload>>".toByteArray(US_ASCII))
        assertEquals(listOf("payload"), second.verifiedFrames.map { String(it, US_ASCII) })
    }

    @Test
    fun oversizedFrameIsRejectedAndDecoderCanResynchronize() {
        val decoder = SerialFrameDecoder(profile(maxBytes = 8))
        val result = decoder.accept("[123456789012[OK:1]".toByteArray(US_ASCII))
        assertTrue(result.rejectedFrames >= 1)
        assertEquals(listOf("OK:1"), result.verifiedFrames.map { String(it, US_ASCII) })
        assertTrue(result.bufferedBytes <= 8)
    }


    @Test
    fun oversizedRecoveryPreservesStartDelimiterSplitAcrossReads() {
        val decoder = SerialFrameDecoder(
            SerialFrameProfile(
                startDelimiter = byteArrayOf('<'.code.toByte(), '<'.code.toByte()),
                endDelimiter = byteArrayOf('>'.code.toByte(), '>'.code.toByte()),
                maxFrameBytes = 8,
                integrityVerifier = SerialFrameIntegrityVerifier { it.isNotEmpty() }
            )
        )
        val oversized = decoder.accept("<<123456<".toByteArray(US_ASCII))
        assertTrue(oversized.rejectedFrames >= 1)
        assertEquals(1, oversized.bufferedBytes)

        val recovered = decoder.accept("<OK>>".toByteArray(US_ASCII))
        assertEquals(listOf("OK"), recovered.verifiedFrames.map { String(it, US_ASCII) })
        assertEquals(0, recovered.bufferedBytes)
    }

    @Test
    fun incompleteFrameCanBeExplicitlyReset() {
        val decoder = SerialFrameDecoder(profile())
        decoder.accept("[OK:partial".toByteArray(US_ASCII))
        decoder.reset()
        assertEquals(0, decoder.accept("orphan]".toByteArray(US_ASCII)).bufferedBytes)
        assertTrue(decoder.accept("[OK:ready]".toByteArray(US_ASCII)).verifiedFrames.isNotEmpty())
    }
}
