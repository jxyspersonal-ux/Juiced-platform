package com.juiced.payments.hardware

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class Ts58ReadOnlySerialTransportTest {
    @Test
    fun primaryPortAndBaudAreExplicitApkAnalysisCandidates() {
        assertEquals("/dev/ttyS7", Ts58ReadOnlySerialTransport.PRIMARY_PATH)
        assertEquals(115200, Ts58ReadOnlySerialTransport.BAUD_RATE)
        assertEquals(8, Ts58ReadOnlySerialTransport.DATA_BITS)
        assertEquals(1, Ts58ReadOnlySerialTransport.STOP_BITS)
        assertEquals("none", Ts58ReadOnlySerialTransport.PARITY)
    }

    @Test
    fun captureLimitIsBounded() {
        assertEquals(512, Ts58ReadOnlySerialTransport.DEFAULT_MAX_CAPTURE_BYTES)
        assertFalse(Ts58ReadOnlySerialTransport.DEFAULT_MAX_CAPTURE_BYTES > 512)
    }
}
