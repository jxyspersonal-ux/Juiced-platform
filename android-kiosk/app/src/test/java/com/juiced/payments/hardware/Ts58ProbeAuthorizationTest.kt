package com.juiced.payments.hardware

import org.junit.Assert.assertThrows
import org.junit.Test

class Ts58ProbeAuthorizationTest {
    @Test
    fun acceptsOnlyTheSupplierApprovedCandidatePort() {
        val authorization = Ts58ProbeAuthorization(
            supplierApprovalReference = "SUP-CASE-1234",
            supplierServiceStoppedConfirmed = true,
            approvedPortPath = "/dev/ttyS7"
        )
        authorization.validate("/dev/ttyS7")
        assertThrows(IllegalArgumentException::class.java) {
            authorization.validate("/dev/ttyS1")
        }
    }

    @Test
    fun rejectsMissingSupplierApprovalReference() {
        val authorization = Ts58ProbeAuthorization(
            supplierApprovalReference = " ",
            supplierServiceStoppedConfirmed = true,
            approvedPortPath = "/dev/ttyS7"
        )
        assertThrows(IllegalArgumentException::class.java) {
            authorization.validate("/dev/ttyS7")
        }
    }

    @Test
    fun rejectsProbeWhenSupplierServiceIsNotConfirmedStopped() {
        val authorization = Ts58ProbeAuthorization(
            supplierApprovalReference = "SUP-CASE-1234",
            supplierServiceStoppedConfirmed = false,
            approvedPortPath = "/dev/ttyS7"
        )
        assertThrows(IllegalArgumentException::class.java) {
            authorization.validate("/dev/ttyS7")
        }
    }

    @Test
    fun rejectsUnapprovedOrUnknownCandidatePorts() {
        val authorization = Ts58ProbeAuthorization(
            supplierApprovalReference = "SUP-CASE-1234",
            supplierServiceStoppedConfirmed = true,
            approvedPortPath = "/dev/ttyS9"
        )
        assertThrows(IllegalArgumentException::class.java) {
            authorization.validate("/dev/ttyS9")
        }
    }
}
