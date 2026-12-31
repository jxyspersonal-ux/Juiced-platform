package com.juiced.payments

import android.app.Activity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/**
 * CI-only guard tests for the physical Stripe Reader M2 entry point.
 *
 * These tests deliberately launch no Terminal session and perform no Bluetooth
 * discovery. They verify that the UI keeps the physical-reader action distinct
 * and fails closed until the operator initializes the configured sandbox session.
 */
@RunWith(AndroidJUnit4::class)
class PhysicalReaderM2DiscoveryGateTest {
    @Test
    fun physicalM2DiscoveryIsDistinctFromSimulatedReaderDiscovery() {
        withActivity { activity ->
            val root = contentRoot(activity)
            assertNotNull(findButton(root, "FIND PHYSICAL READER M2"))
            assertNotNull(findButton(root, "FIND SIMULATED READER"))
        }
    }

    @Test
    fun physicalM2DiscoveryIsBlockedBeforeTerminalInitialization() {
        withActivity { activity ->
            val root = contentRoot(activity)
            clickButton(root, "FIND PHYSICAL READER M2")
            assertTrue(
                "Physical discovery must remain blocked until a configured Terminal session exists",
                containsText(root, "Initialize Stripe Terminal first.")
            )
        }
    }

    @Test
    fun sandboxPaymentIsBlockedBeforeTerminalInitializationEvenWithRentalId() {
        withActivity { activity ->
            val root = contentRoot(activity)
            val rentalId = findEditText(root, "Existing JUICED rental ID")
            assertNotNull("Existing rental ID field should be visible", rentalId)
            rentalId!!.setText("ci-existing-rental-no-terminal-session")

            // Assert the static release-separation warning before the click changes the
            // transient status message. Then independently verify the fail-closed action.
            assertTrue(
                "Payment confirmation must remain separate from physical battery release",
                containsText(root, "Payment confirmation is not a battery-release command.")
            )

            clickButton(root, "RUN SANDBOX RENTAL PAYMENT")

            assertTrue(
                "A rental ID alone must not start payment without an initialized Terminal session",
                containsText(root, "Initialize Stripe Terminal first.")
            )
        }
    }

    private fun withActivity(block: (Activity) -> Unit) {
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity(block)
        }
    }

    private fun contentRoot(activity: Activity): ViewGroup =
        activity.findViewById(android.R.id.content)

    private fun containsText(group: ViewGroup, expected: String): Boolean {
        for (index in 0 until group.childCount) {
            val child = group.getChildAt(index)
            if (child is TextView && child.text.toString().contains(expected)) return true
            if (child is ViewGroup && containsText(child, expected)) return true
        }
        return false
    }

    private fun findEditText(group: ViewGroup, expectedHint: String): EditText? {
        for (index in 0 until group.childCount) {
            val child = group.getChildAt(index)
            if (child is EditText && child.hint.toString().contains(expectedHint)) return child
            if (child is ViewGroup) findEditText(child, expectedHint)?.let { return it }
        }
        return null
    }

    private fun clickButton(group: ViewGroup, label: String) {
        val button = findButton(group, label)
        assertNotNull("Expected button: $label", button)
        button!!.performClick()
    }

    private fun findButton(group: ViewGroup, label: String): Button? {
        for (index in 0 until group.childCount) {
            val child: View = group.getChildAt(index)
            if (child is Button && child.text.toString() == label) return child
            if (child is ViewGroup) findButton(child, label)?.let { return it }
        }
        return null
    }
}
