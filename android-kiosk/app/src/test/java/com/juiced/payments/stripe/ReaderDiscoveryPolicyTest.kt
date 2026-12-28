package com.juiced.payments.stripe

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ReaderDiscoveryPolicyTest {
    @Test
    fun simulatedDiscoveryAcceptsSimulatedReaders() {
        assertTrue(ReaderDiscoveryPolicy.accepts(
            isSimulated = true,
            deviceTypeName = "STRIPE_M2",
            simulatedDiscovery = true
        ))
    }

    @Test
    fun simulatedDiscoveryRejectsPhysicalReaders() {
        assertFalse(ReaderDiscoveryPolicy.accepts(
            isSimulated = false,
            deviceTypeName = "STRIPE_M2",
            simulatedDiscovery = true
        ))
    }

    @Test
    fun physicalM2DiscoveryAcceptsOnlyNonSimulatedM2() {
        assertTrue(ReaderDiscoveryPolicy.accepts(
            isSimulated = false,
            deviceTypeName = "STRIPE_M2",
            simulatedDiscovery = false
        ))
    }

    @Test
    fun physicalM2DiscoveryRejectsOtherPhysicalReaderModels() {
        listOf("WISEPAD_3", "CHIPPER_2X", "WISEPOS_E", "UNKNOWN").forEach { type ->
            assertFalse(
                "Physical M2 discovery must reject $type",
                ReaderDiscoveryPolicy.accepts(
                    isSimulated = false,
                    deviceTypeName = type,
                    simulatedDiscovery = false
                )
            )
        }
    }

    @Test
    fun physicalM2DiscoveryRejectsSimulatedM2() {
        assertFalse(ReaderDiscoveryPolicy.accepts(
            isSimulated = true,
            deviceTypeName = "STRIPE_M2",
            simulatedDiscovery = false
        ))
    }
}
