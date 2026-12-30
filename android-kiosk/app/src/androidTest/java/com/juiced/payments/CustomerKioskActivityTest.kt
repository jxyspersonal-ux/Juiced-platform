package com.juiced.payments

import android.content.ComponentName
import android.os.SystemClock
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.juiced.payments.net.JuicedApi
import com.juiced.payments.security.DeviceCredentialStore
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import javax.net.ssl.HostnameVerifier
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLSocketFactory

/** Customer screen against a local HTTPS mock. No real station, server or payment is used. */
@RunWith(AndroidJUnit4::class)
class CustomerKioskActivityTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private lateinit var server: MockWebServer
    private lateinit var oldSocketFactory: SSLSocketFactory
    private lateinit var oldHostnameVerifier: HostnameVerifier

    @Before
    fun setUp() {
        val certificate = HeldCertificate.Builder().addSubjectAlternativeName("localhost").build()
        val serverTls = HandshakeCertificates.Builder().heldCertificate(certificate).build()
        val clientTls = HandshakeCertificates.Builder().addTrustedCertificate(certificate.certificate).build()
        oldSocketFactory = HttpsURLConnection.getDefaultSSLSocketFactory()
        oldHostnameVerifier = HttpsURLConnection.getDefaultHostnameVerifier()
        server = MockWebServer()
        server.useHttps(serverTls.sslSocketFactory(), false)
        server.start()
        HttpsURLConnection.setDefaultSSLSocketFactory(clientTls.sslSocketFactory())
        HttpsURLConnection.setDefaultHostnameVerifier(HostnameVerifier { host, _ -> host == "localhost" })
        DeviceCredentialStore(context).clear()
        CustomerKioskActivity.apiBaseUrl = "https://localhost:${server.port}"
    }

    @After
    fun tearDown() {
        CustomerKioskActivity.apiBaseUrl = BuildConfig.JUICED_API_BASE_URL
        DeviceCredentialStore(context).clear()
        HttpsURLConnection.setDefaultSSLSocketFactory(oldSocketFactory)
        HttpsURLConnection.setDefaultHostnameVerifier(oldHostnameVerifier)
        server.shutdown()
    }

    @Test
    fun customerScreenIsTheLauncherAndDiagnosticsIsNotExported() {
        val launcher = context.packageManager.getLaunchIntentForPackage(context.packageName)
        assertEquals(CustomerKioskActivity::class.java.name, launcher?.component?.className)
        val diagnostics = context.packageManager
            .getActivityInfo(ComponentName(context, MainActivity::class.java), 0)
        assertFalse(diagnostics.exported)
    }

    @Test
    fun buildWithoutAServerSendsNothingEvenWhenACredentialIsStored() {
        CustomerKioskActivity.apiBaseUrl = ""
        DeviceCredentialStore(context).save(STATION_TOKEN)
        ActivityScenario.launch(CustomerKioskActivity::class.java).use { scenario ->
            awaitText(scenario, "has not been set up yet")
            assertNull(server.takeRequest(500, TimeUnit.MILLISECONDS))
        }
    }

    @Test
    fun unprovisionedStationShowsNoOperatorControlsAndSendsNothing() {
        ActivityScenario.launch(CustomerKioskActivity::class.java).use { scenario ->
            awaitText(scenario, "not provisioned yet")
            scenario.onActivity { activity ->
                val all = views(activity.window.decorView)
                assertTrue("Customers must see no input fields", all.none { it is EditText })
                assertTrue("No plan is offered before verification", all.none { it is Button && it.visibility == View.VISIBLE })
                val text = all.filterIsInstance<TextView>().joinToString("\n") { it.text }
                listOf("token", "https", "stripe", "serial", "diagnostic").forEach {
                    assertFalse("Customer screen must not mention '$it'", text.contains(it, ignoreCase = true))
                }
            }
            assertNull(server.takeRequest(500, TimeUnit.MILLISECONDS))
        }
    }

    @Test
    fun verifiedStationShowsOnlyApprovedServerPricedPlansAndNeverCreatesARental() {
        DeviceCredentialStore(context).save(STATION_TOKEN)
        enqueue(200, """{"machine_id":"kiosk-shell","station_did":"DID-KIOSK-SHELL"}""")
        enqueue(200, """{"plans":[
            {"plan_id":"30_minutes","label":"Quick","amount_minor":600,"duration_minutes":30},
            {"plan_id":"2_hours","label":"Long","amount_minor":1500,"duration_minutes":120},
            {"plan_id":"all_day","label":"All day","amount_minor":3000,"duration_minutes":1440}]}""")
        ActivityScenario.launch(CustomerKioskActivity::class.java).use { scenario ->
            awaitText(scenario, "Select a rental plan below")
            val identity = server.takeRequest(5, TimeUnit.SECONDS)!!
            assertEquals("/api/v1/device/identity", identity.path)
            assertEquals("Bearer $STATION_TOKEN", identity.getHeader("Authorization"))
            assertEquals("/api/v1/rental-plans", server.takeRequest(5, TimeUnit.SECONDS)!!.path)
            scenario.onActivity { activity ->
                val plans = planButtons(activity)
                assertEquals(listOf("Quick\n$6.00 · 30 minutes", "Long\n$15.00 · 2 hours"),
                    plans.map { it.text.toString() })
                plans[1].performClick()
                assertTrue(plans[1].isSelected)
                assertFalse(plans[0].isSelected)
                // A "Rent" action appears priced from the server, but selecting sends nothing.
                assertEquals("Rent for $15.00", rentButton(activity)!!.text.toString())
            }
            awaitText(scenario, "Tap Rent to begin")
            assertNull("Selecting a plan must not contact the server", server.takeRequest(500, TimeUnit.MILLISECONDS))
        }
    }

    @Test
    fun tappingRentStartsExactlyOneServerPricedRentalAndPromptsForTheReader() {
        DeviceCredentialStore(context).save(STATION_TOKEN)
        enqueue(200, """{"machine_id":"kiosk-shell","station_did":"DID-KIOSK-SHELL"}""")
        enqueue(200, """{"plans":[
            {"plan_id":"30_minutes","label":"Quick","amount_minor":600,"duration_minutes":30}]}""")
        enqueue(200, """{"id":"placeholder","amount_minor":600,"currency":"usd","status":"awaiting_payment"}""")
        ActivityScenario.launch(CustomerKioskActivity::class.java).use { scenario ->
            awaitText(scenario, "Select a rental plan below")
            assertEquals("/api/v1/device/identity", server.takeRequest(5, TimeUnit.SECONDS)!!.path)
            assertEquals("/api/v1/rental-plans", server.takeRequest(5, TimeUnit.SECONDS)!!.path)
            val handedOff = java.util.concurrent.atomic.AtomicReference<String>()
            scenario.onActivity { activity ->
                activity.readerPaymentLauncher = { id, _ -> handedOff.set(id); true }
                planButtons(activity).single().performClick()
                rentButton(activity)!!.performClick()
            }
            awaitText(scenario, "Follow the prompt on the reader to pay $6.00")

            val create = server.takeRequest(5, TimeUnit.SECONDS)!!
            assertEquals("POST", create.method)
            assertEquals("/api/v1/device/rentals", create.path)
            val key = create.getHeader("Idempotency-Key")
            assertTrue("idempotency key must be present and long enough", (key?.length ?: 0) >= 8)
            val body = create.body.readUtf8()
            assertTrue(body.contains("\"plan_id\":\"30_minutes\""))
            assertTrue("rental id must be client-generated", body.contains("\"id\":\"rental-"))
            assertFalse("kiosk must never submit an amount", body.contains("amount"))

            // The same rental was handed to the reader, and the Rent button is gone.
            assertEquals(org.json.JSONObject(body).getString("id"), handedOff.get())
            scenario.onActivity { activity -> assertNull(rentButton(activity)) }
            assertNull("exactly one create request", server.takeRequest(500, TimeUnit.MILLISECONDS))
        }
    }

    @Test
    fun doubleTapRentCreatesOnlyOneRental() {
        DeviceCredentialStore(context).save(STATION_TOKEN)
        enqueue(200, """{"machine_id":"kiosk-shell","station_did":"DID-KIOSK-SHELL"}""")
        enqueue(200, """{"plans":[
            {"plan_id":"30_minutes","label":"Quick","amount_minor":600,"duration_minutes":30}]}""")
        enqueue(200, """{"id":"placeholder","amount_minor":600,"currency":"usd","status":"awaiting_payment"}""")
        ActivityScenario.launch(CustomerKioskActivity::class.java).use { scenario ->
            awaitText(scenario, "Select a rental plan below")
            server.takeRequest(5, TimeUnit.SECONDS)
            server.takeRequest(5, TimeUnit.SECONDS)
            scenario.onActivity { activity ->
                activity.readerPaymentLauncher = { _, _ -> true }
                planButtons(activity).single().performClick()
                val rent = rentButton(activity)!!
                rent.performClick()
                rent.performClick()
            }
            awaitText(scenario, "Follow the prompt on the reader to pay $6.00")
            assertEquals("/api/v1/device/rentals", server.takeRequest(5, TimeUnit.SECONDS)!!.path)
            assertNull("a double tap must not create a second rental",
                server.takeRequest(500, TimeUnit.MILLISECONDS))
        }
    }

    @Test
    fun rentWithNoReaderReadyFailsClosedAndDoesNotClaimPayment() {
        DeviceCredentialStore(context).save(STATION_TOKEN)
        enqueue(200, """{"machine_id":"kiosk-shell","station_did":"DID-KIOSK-SHELL"}""")
        enqueue(200, """{"plans":[
            {"plan_id":"30_minutes","label":"Quick","amount_minor":600,"duration_minutes":30}]}""")
        enqueue(200, """{"id":"placeholder","amount_minor":600,"currency":"usd","status":"awaiting_payment"}""")
        ActivityScenario.launch(CustomerKioskActivity::class.java).use { scenario ->
            awaitText(scenario, "Select a rental plan below")
            server.takeRequest(5, TimeUnit.SECONDS)
            server.takeRequest(5, TimeUnit.SECONDS)
            scenario.onActivity { activity ->
                activity.readerPaymentLauncher = { _, _ -> false }
                planButtons(activity).single().performClick()
                rentButton(activity)!!.performClick()
            }
            // The rental still starts (an attendant can finish it), but the screen never
            // tells the customer to tap a card when no reader can read it.
            awaitText(scenario, "Please ask an attendant to finish paying $6.00")
            assertEquals("/api/v1/device/rentals", server.takeRequest(5, TimeUnit.SECONDS)!!.path)
        }
    }

    @Test
    fun rejectedStationCredentialOffersNoPlans() {
        DeviceCredentialStore(context).save(STATION_TOKEN)
        enqueue(401, """{"detail":"Unauthorized"}""")
        ActivityScenario.launch(CustomerKioskActivity::class.java).use { scenario ->
            awaitText(scenario, "Station verification failed")
            scenario.onActivity { activity ->
                assertTrue(views(activity.window.decorView).none { it is Button && it.visibility == View.VISIBLE })
            }
        }
    }

    @Test
    fun malformedAdministratorTokenFailsWithoutThrowingOrSendingIt() {
        val api = JuicedApi("https://localhost:${server.port}", "operator-gate-placeholder")
        try {
            for (token in listOf("short", "contains spaces and is long enough", "line\nbreak-and-long-enough-token")) {
                val done = CountDownLatch(1)
                var outcome: Result<org.json.JSONObject>? = null
                api.verifyAdmin(token) { outcome = it; done.countDown() }
                assertTrue(done.await(5, TimeUnit.SECONDS))
                assertTrue(outcome!!.isFailure)
            }
            assertNull(server.takeRequest(300, TimeUnit.MILLISECONDS))
        } finally {
            api.close()
        }
    }

    private fun planButtons(activity: android.app.Activity) =
        views(activity.window.decorView).filterIsInstance<Button>().filter { it.text.contains("·") }

    private fun rentButton(activity: android.app.Activity): Button? =
        views(activity.window.decorView).filterIsInstance<Button>()
            .filter { it.text.startsWith("Rent") && it.visibility == View.VISIBLE }
            .singleOrNull()

    private fun enqueue(code: Int, body: String) = server.enqueue(
        MockResponse().setResponseCode(code).setHeader("Content-Type", "application/json").setBody(body)
    )

    private fun awaitText(scenario: ActivityScenario<CustomerKioskActivity>, expected: String) {
        val deadline = SystemClock.uptimeMillis() + 10_000
        var text = ""
        while (SystemClock.uptimeMillis() < deadline) {
            scenario.onActivity { activity ->
                text = views(activity.window.decorView).filterIsInstance<TextView>().joinToString(" | ") { it.text }
            }
            if (text.contains(expected)) return
            SystemClock.sleep(50)
        }
        throw AssertionError("Timed out waiting for '$expected'; screen shows: $text")
    }

    private fun views(root: View): List<View> =
        if (root is ViewGroup) listOf(root) + (0 until root.childCount).flatMap { views(root.getChildAt(it)) }
        else listOf(root)

    private companion object {
        const val STATION_TOKEN = "ci-kiosk-shell-station-token"
    }
}
