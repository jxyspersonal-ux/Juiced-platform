package com.juiced.payments.hardware

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.nio.charset.StandardCharsets

class Ts58ProtocolCodecTest {
    @Test
    fun crc16ModbusMatchesStandardCheckVector() {
        assertEquals(0x4B37, Ts58ProtocolCodec.crc16Modbus("123456789".toByteArray(StandardCharsets.US_ASCII)))
    }

    @Test
    fun authenticatedFrameMatchesRecoveredVendorEnvelope() {
        assertEquals("{7@ABCad13}", Ts58ProtocolCodec.authenticatedFrame(7, "ABC", "secret"))
    }

    @Test
    fun batteryWorkflowPayloadMatchesRecoveredSeriesServiceMessage() {
        assertEquals("BW,1730000000,ORDER-123,", Ts58ProtocolCodec.batteryWorkflowPayload(1730000000L, "ORDER-123"))
    }

    @Test
    fun directFrameOmitsChecksumAsVendorDirectPathDoes() {
        assertEquals("{7@ABC}", Ts58ProtocolCodec.directFrame(7, "ABC"))
    }

    @Test
    fun authenticatedFrameRejectsMissingSecret() {
        assertThrows(IllegalArgumentException::class.java) {
            Ts58ProtocolCodec.authenticatedFrame(7, "ABC", "")
        }
    }

    @Test
    fun authenticatedFrameRejectsNegativeCommandId() {
        assertThrows(IllegalArgumentException::class.java) {
            Ts58ProtocolCodec.authenticatedFrame(-1, "ABC", "secret")
        }
    }

    @Test
    fun batteryWorkflowPayloadRejectsBlankOpaqueToken() {
        assertThrows(IllegalArgumentException::class.java) {
            Ts58ProtocolCodec.batteryWorkflowPayload(1730000000L, "  ")
        }
    }

    @Test
    fun driverRefusesUnverifiedCommandIdsBeforeWriting() {
        var writes = 0
        val driver = Ts58HardwareDriver(Ts58SerialTransport { writes++ }, { "secret" })
        assertThrows(IllegalStateException::class.java) {
            driver.sendAuthenticated(7, "ABC")
        }
        assertEquals(0, writes)
    }

    @Test
    fun driverRefusesMissingStationSecretBeforeWriting() {
        var writes = 0
        val driver = Ts58HardwareDriver(Ts58SerialTransport { writes++ }, { null }, setOf(7))
        assertThrows(IllegalStateException::class.java) {
            driver.sendAuthenticated(7, "ABC")
        }
        assertEquals(0, writes)
    }

    @Test
    fun driverWritesOnlyAnExplicitlyVerifiedCommand() {
        var sent = ""
        val driver = Ts58HardwareDriver(
            Ts58SerialTransport { sent = String(it, StandardCharsets.UTF_8) },
            { "secret" },
            setOf(7)
        )
        assertEquals("{7@ABCad13}", driver.sendAuthenticated(7, "ABC"))
        assertEquals("{7@ABCad13}", sent)
    }
}
