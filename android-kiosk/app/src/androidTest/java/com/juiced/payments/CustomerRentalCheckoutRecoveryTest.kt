package com.juiced.payments

import android.app.Activity
import android.os.SystemClock
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.Spinner
import android.widget.TextView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.TimeUnit
import javax.net.ssl.HostnameVerifier
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLSocketFactory

@RunWith(AndroidJUnit4::class)
class CustomerRentalCheckoutRecoveryTest {
    private lateinit var server: MockWebServer
    private lateinit var statusView: TextView
    private var oldSocketFactory: SSLSocketFactory? = null
    private var oldHostnameVerifier: HostnameVerifier? = null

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
    }

    @After
    fun tearDown() {
        oldSocketFactory?.let { HttpsURLConnection.setDefaultSSLSocketFactory(it) }
        oldHostnameVerifier?.let { HttpsURLConnection.setDefaultHostnameVerifier(it) }
        server.shutdown()
    }

    @Test
    fun createButtonLocksDuringRequestAndStaysLockedWhilePaymentIsPending() {
        val scenario = launchReadyCustomerCheckout()
        try {
            server.enqueue(response(201, """{"rental_id":"rental-lock-0001","status":"awaiting_payment","amount_minor":600,"currency":"USD"}""").setBodyDelay(900, TimeUnit.MILLISECONDS))
            onActivity(scenario) { activity ->
                val button = button(activity, "CREATE CUSTOMER RENTAL")
                assertTrue("A valid server catalog enables checkout", button.isEnabled)
                button.performClick()
                assertFalse("Checkout must lock immediately while request is in flight", button.isEnabled)
            }
            waitForStatus(scenario, "Rental confirmed: rental-lock-0001")
            onActivity(scenario) { activity ->
                assertFalse("Rental creation must remain locked after the create request resolves while payment is pending", button(activity, "CREATE CUSTOMER RENTAL").isEnabled)
                assertFalse("Plan selection must remain locked while payment is pending", spinner(activity).isEnabled)
                assertEquals("rental-lock-0001", input(activity, "Existing JUICED rental ID").text.toString())
            }
            val request = server.takeRequest(5, TimeUnit.SECONDS)
            assertEquals("/api/v1/device/rentals", request?.path)
            assertNotNull(request?.getHeader("Idempotency-Key"))
        } finally {
            scenario.close()
        }
    }

    @Test
    fun failedCreateRetryReusesTheSameRentalIdAndIdempotencyKey() {
        val scenario = launchReadyCustomerCheckout()
        try {
            server.enqueue(response(503, """{"detail":"Temporary checkout failure"}"""))
            onActivity(scenario) { button(it, "CREATE CUSTOMER RENTAL").performClick() }
            waitForStatus(scenario, "Rental request not confirmed")
            val first = server.takeRequest(5, TimeUnit.SECONDS)!!
            val firstBody = JSONObject(first.body.readUtf8())
            val firstKey = first.getHeader("Idempotency-Key")
            assertNotNull("First attempt needs a stable idempotency key", firstKey)

            server.enqueue(response(201, """{"rental_id":"rental-retry-0001","status":"awaiting_payment","amount_minor":600,"currency":"USD"}"""))
            onActivity(scenario) { button(it, "CREATE CUSTOMER RENTAL").performClick() }
            waitForStatus(scenario, "Rental confirmed: rental-retry-0001")
            val retry = server.takeRequest(5, TimeUnit.SECONDS)!!
            val retryBody = JSONObject(retry.body.readUtf8())
            assertEquals(firstKey, retry.getHeader("Idempotency-Key"))
            assertEquals(firstBody.getString("id"), retryBody.getString("id"))
            assertEquals(firstBody.getString("plan_id"), retryBody.getString("plan_id"))
        } finally {
            scenario.close()
        }
    }

    @Test
    fun serverCatalogDisplaysAuthoritativePlansAndSubmitsOnlySelectedPlanId() {
        val scenario = launchReadyCustomerCheckout()
        try {
            server.enqueue(response(200, catalogJson()))
            onActivity(scenario) { button(it, "LOAD CUSTOMER RENTAL PRICES").performClick() }
            waitForStatus(scenario, "Loaded 3 server-priced plans")
            assertEquals("/api/v1/rental-plans", server.takeRequest(5, TimeUnit.SECONDS)?.path)

            server.enqueue(response(201, """{"rental_id":"rental-catalog-0001","status":"awaiting_payment","amount_minor":900,"currency":"USD"}"""))
            onActivity(scenario) { activity ->
                val plans = spinner(activity)
                assertEquals(3, plans.adapter.count)
                assertEquals("30 minutes · $6.00 · 30 minutes", plans.adapter.getItem(0).toString())
                assertEquals("1 hour · $9.00 · 60 minutes", plans.adapter.getItem(1).toString())
                assertEquals("2 hours · $15.00 · 120 minutes", plans.adapter.getItem(2).toString())
                plans.setSelection(1)
                button(activity, "CREATE CUSTOMER RENTAL").performClick()
            }
            waitForStatus(scenario, "Rental confirmed: rental-catalog-0001")
            val request = server.takeRequest(5, TimeUnit.SECONDS)!!
            assertEquals("/api/v1/device/rentals", request.path)
            val bodyText = request.body.readUtf8()
            val body = JSONObject(bodyText)
            assertEquals("1_hour", body.getString("plan_id"))
            assertFalse("The client must not choose the amount", body.has("amount_minor"))
            assertFalse("The client must not choose the duration", body.has("duration_minutes"))
            assertNotNull(request.getHeader("Idempotency-Key"))
        } finally {
            scenario.close()
        }
    }

    @Test
    fun emptyMalformedAndUnavailableCatalogsNeverEnableRentalCreation() {
        val scenario = launchReadyCustomerCheckout()
        try {
            server.enqueue(response(200, """{"plans":[]}"""))
            onActivity(scenario) { button(it, "LOAD CUSTOMER RENTAL PRICES").performClick() }
            waitForStatus(scenario, "no usable rental plans")
            assertEquals("/api/v1/rental-plans", server.takeRequest(5, TimeUnit.SECONDS)?.path)
            onActivity(scenario) {
                assertEquals(0, spinner(it).adapter.count)
                assertFalse(button(it, "CREATE CUSTOMER RENTAL").isEnabled)
            }

            server.enqueue(response(200, """{"unexpected":true}"""))
            onActivity(scenario) { button(it, "LOAD CUSTOMER RENTAL PRICES").performClick() }
            waitForStatus(scenario, "Price catalog response is missing plans")
            assertEquals("/api/v1/rental-plans", server.takeRequest(5, TimeUnit.SECONDS)?.path)
            onActivity(scenario) { assertFalse(button(it, "CREATE CUSTOMER RENTAL").isEnabled) }

            server.enqueue(response(503, """{"detail":"Disposable catalog service unavailable"}"""))
            onActivity(scenario) { button(it, "LOAD CUSTOMER RENTAL PRICES").performClick() }
            waitForStatus(scenario, "Unable to load customer prices")
            assertEquals("/api/v1/rental-plans", server.takeRequest(5, TimeUnit.SECONDS)?.path)
            onActivity(scenario) { assertFalse(button(it, "CREATE CUSTOMER RENTAL").isEnabled) }
        } finally {
            scenario.close()
        }
    }

    private fun catalogJson() = """{"plans":[
        {"plan_id":"30_minutes","label":"30 minutes","amount_minor":600,"duration_minutes":30},
        {"plan_id":"1_hour","label":"1 hour","amount_minor":900,"duration_minutes":60},
        {"plan_id":"2_hours","label":"2 hours","amount_minor":1500,"duration_minutes":120}
    ],"currency":"usd"}"""

    private fun launchReadyCustomerCheckout(): ActivityScenario<MainActivity> {
        server.enqueue(response(200, """{"machine_id":"android-ui-station","station_did":"DID-ANDROID-UI-001"}"""))
        val scenario = ActivityScenario.launch(MainActivity::class.java)
        onActivity(scenario) { activity ->
            activity.getSharedPreferences("juiced_customer_checkout", Activity.MODE_PRIVATE).edit().clear().commit()
            input(activity, "JUICED HTTPS API URL").setText("https://localhost:${server.port}")
            input(activity, "Station-specific bearer token").setText("ci-ui-station-token")
            input(activity, "TS58 station DID / device ID").setText("DID-ANDROID-UI-001")
            statusView = findInitialStatus(activity)
            button(activity, "VERIFY JUICED STATION CONNECTION").performClick()
        }
        waitForStatus(scenario, "HTTPS connection successful")
        val identity = server.takeRequest(5, TimeUnit.SECONDS)
        assertEquals("/api/v1/device/identity", identity?.path)

        server.enqueue(response(200, """{"plans":[{"plan_id":"30_minutes","label":"30 minutes","amount_minor":600,"duration_minutes":30}],"currency":"usd"}"""))
        onActivity(scenario) {
            assertFalse("Customer checkout stays disabled until the catalog is loaded", button(it, "CREATE CUSTOMER RENTAL").isEnabled)
            button(it, "LOAD CUSTOMER RENTAL PRICES").performClick()
        }
        waitForStatus(scenario, "Loaded 1 server-priced plans")
        val catalog = server.takeRequest(5, TimeUnit.SECONDS)
        assertEquals("/api/v1/rental-plans", catalog?.path)
        onActivity(scenario) {
            assertEquals(1, spinner(it).adapter.count)
            assertTrue(button(it, "CREATE CUSTOMER RENTAL").isEnabled)
        }
        return scenario
    }

    private fun response(code: Int, body: String) = MockResponse()
        .setResponseCode(code)
        .setHeader("Content-Type", "application/json")
        .setBody(body)

    private fun waitForStatus(scenario: ActivityScenario<MainActivity>, expected: String) {
        val deadline = SystemClock.uptimeMillis() + 10_000
        var actual = ""
        while (SystemClock.uptimeMillis() < deadline) {
            InstrumentationRegistry.getInstrumentation().waitForIdleSync()
            onActivity(scenario) { actual = statusView.text.toString() }
            if (actual.contains(expected, ignoreCase = true)) return
            SystemClock.sleep(50)
        }
        throw AssertionError("Timed out waiting for '$expected'; last status: '$actual'")
    }

    private fun onActivity(scenario: ActivityScenario<MainActivity>, action: (MainActivity) -> Unit) {
        scenario.onActivity(action)
        InstrumentationRegistry.getInstrumentation().waitForIdleSync()
    }

    private fun findInitialStatus(activity: Activity): TextView =
        findText(activity.findViewById(android.R.id.content)) { it.startsWith("TS58 target") }
            ?: error("Initial status view not found")

    private fun button(activity: Activity, label: String): Button =
        findView(activity.findViewById(android.R.id.content)) { it is Button && it.text.toString() == label } as? Button
            ?: error("Button not found: $label")

    private fun input(activity: Activity, hint: String): EditText =
        findView(activity.findViewById(android.R.id.content)) { it is EditText && it.hint.toString() == hint } as? EditText
            ?: error("Input not found: $hint")

    private fun spinner(activity: Activity): Spinner =
        findView(activity.findViewById(android.R.id.content)) { it is Spinner } as? Spinner
            ?: error("Customer plan selector not found")

    private fun findText(group: ViewGroup, predicate: (String) -> Boolean): TextView? {
        for (i in 0 until group.childCount) {
            val child = group.getChildAt(i)
            if (child is TextView && predicate(child.text.toString())) return child
            if (child is ViewGroup) findText(child, predicate)?.let { return it }
        }
        return null
    }

    private fun findView(group: ViewGroup, predicate: (View) -> Boolean): View? {
        for (i in 0 until group.childCount) {
            val child = group.getChildAt(i)
            if (predicate(child)) return child
            if (child is ViewGroup) findView(child, predicate)?.let { return it }
        }
        return null
    }
}
