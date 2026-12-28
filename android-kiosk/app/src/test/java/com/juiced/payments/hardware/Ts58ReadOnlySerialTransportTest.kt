package com.juiced.payments.hardware

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Test

class Ts58ReadOnlySerialTransportTest {
    @Test
    fun vendorObservedPortIsOnlyAnUnverifiedCandidate() {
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

    @Test
    fun receiveCaptureAuthorizationMustNameOneApprovedCandidate() {
        val authorization = Ts58ProbeAuthorization(
            supplierApprovalReference = "SUP-CASE-1234",
            supplierServiceStoppedConfirmed = true,
            approvedPortPath = "/dev/ttyS1"
        )
        authorization.validate("/dev/ttyS1")
        assertThrows(IllegalArgumentException::class.java) {
            authorization.validate("/dev/ttyS7")
        }
    }

    @Test
    fun receiveCaptureRejectsAuthorizationWithoutStoppedServiceConfirmation() {
        val authorization = Ts58ProbeAuthorization(
            supplierApprovalReference = "SUP-CASE-1234",
            supplierServiceStoppedConfirmed = false,
            approvedPortPath = "/dev/ttyS7"
        )
        assertThrows(IllegalArgumentException::class.java) {
            authorization.validate(authorization.approvedPortPath)
        }
    }

    @Test
    fun receiveCaptureRejectsBlankSupplierApprovalReference() {
        val authorization = Ts58ProbeAuthorization(
            supplierApprovalReference = "   ",
            supplierServiceStoppedConfirmed = true,
            approvedPortPath = "/dev/ttyS7"
        )
        assertThrows(IllegalArgumentException::class.java) {
            authorization.validate(authorization.approvedPortPath)
        }
    }

    @Test
    fun receiveCaptureRejectsUnknownDevicePathEvenWithApprovalAttestation() {
        val authorization = Ts58ProbeAuthorization(
            supplierApprovalReference = "SUP-CASE-1234",
            supplierServiceStoppedConfirmed = true,
            approvedPortPath = "/dev/ttyUSB0"
        )
        assertThrows(IllegalArgumentException::class.java) {
            authorization.validate(authorization.approvedPortPath)
        }
    }
}
