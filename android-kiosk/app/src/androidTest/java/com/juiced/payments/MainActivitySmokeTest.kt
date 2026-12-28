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

@RunWith(AndroidJUnit4::class)
class MainActivitySmokeTest {
    @Test
    fun launchesTs58DiagnosticScreen() {
        withActivity { activity ->
            val root = contentRoot(activity)
            assertTrue(
                "JUICED TS58 diagnostic title should be visible",
                containsText(root, "JUICED TS58 DIAGNOSTICS")
            )
            assertTrue(
                "Diagnostic build identifier should be visible",
                containsText(root, "0.1.1-diagnostic")
            )
            assertTrue(
                "The configured build environment should be visible",
                containsText(root, "API TARGET: CI")
            )
            assertTrue(
                "The app must not display the retired hard-coded Render target",
                !containsText(root, "juiced-api-5pii.onrender.com")
            )
            assertTrue(
                "Read-only serial diagnostic action should be visible",
                containsText(root, "RUN READ-ONLY TS58 SERIAL DIAGNOSTIC")
            )
            assertTrue(
                "Standalone station verification action should be visible",
                containsText(root, "VERIFY JUICED STATION CONNECTION")
            )
        }
    }

    @Test
    fun displaysSandboxOnlySafetyBoundary() {
        withActivity { activity ->
            assertTrue(
                containsText(
                    contentRoot(activity),
                    "Payment confirmation is not a battery-release command."
                )
            )
        }
    }

    @Test
    fun displaysRequiredStationAndStripeConfigurationFields() {
        withActivity { activity ->
            val root = contentRoot(activity)
            listOf(
                "JUICED HTTPS API URL",
                "Station-specific bearer token",
                "TS58 station DID / device ID",
                "Stripe TEST Terminal Location ID",
                "Existing JUICED rental ID"
            ).forEach { hint ->
                assertTrue("Expected configuration field: $hint", containsHint(root, hint))
            }
        }
    }

    @Test
    fun readerDiscoveryWithoutSessionShowsSafeMessage() {
        withActivity { activity ->
            val root = contentRoot(activity)
            clickButton(root, "FIND SIMULATED READER")
            assertTrue(containsText(root, "Initialize Stripe Terminal first."))
        }
    }

    @Test
    fun paymentWithoutRentalIdIsBlocked() {
        withActivity { activity ->
            val root = contentRoot(activity)
            clickButton(root, "RUN SANDBOX RENTAL PAYMENT")
            assertTrue(containsText(root, "Enter an existing rental ID first."))
        }
    }

    @Test
    fun disconnectWithoutSessionShowsSafeMessage() {
        withActivity { activity ->
            val root = contentRoot(activity)
            clickButton(root, "DISCONNECT READER")
            assertTrue(containsText(root, "No Terminal session initialized."))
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

    private fun containsHint(group: ViewGroup, expected: String): Boolean {
        for (index in 0 until group.childCount) {
            val child = group.getChildAt(index)
            if (child is EditText && child.hint.toString().contains(expected)) return true
            if (child is ViewGroup && containsHint(child, expected)) return true
        }
        return false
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
