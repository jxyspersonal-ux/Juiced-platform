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
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.HostnameVerifier
import javax.net.ssl.SSLSocketFactory

@RunWith(AndroidJUnit4::class)
class CustomerRentalFlowTest {
    private lateinit var server: MockWebServer
    private lateinit var statusView: TextView
    private var previousSocketFactory: SSLSocketFactory? = null
    private var previousHostnameVerifier: HostnameVerifier? = null

    @Before
    fun setUp() {
        val certificate = HeldCertificate.Builder()
            .addSubjectAlternativeName("localhost")
            .build()
        val serverCertificates = HandshakeCertificates.Builder()
            .heldCertificate(certificate)
            .build()
        val clientCertificates = HandshakeCertificates.Builder()
            .addTrustedCertificate(certificate.certificate)
            .build()
        previousSocketFactory = HttpsURLConnection.getDefaultSSLSocketFactory()
        previousHostnameVerifier = HttpsURLConnection.getDefaultHostnameVerifier()
        server = MockWebServer()
        server.useHttps(serverCertificates.sslSocketFactory(), false)
        server.start()
        HttpsURLConnection.setDefaultSSLSocketFactory(clientCertificates.sslSocketFactory())
        HttpsURLConnection.setDefaultHostnameVerifier(HostnameVerifier { host, _ -> host == "localhost" })
    }

    @After
    fun tearDown() {
        previousSocketFactory?.let { HttpsURLConnection.setDefaultSSLSocketFactory(it) }
        previousHostnameVerifier?.let { HttpsURLConnection.setDefaultHostnameVerifier(it) }
        server.shutdown()
    }

    @Test
    fun customerSeesServerCatalogAndSubmitsOnlySelectedPlanId() {
        val scenario = launchVerifiedActivity()
        try {
            enqueueCatalog()
            onActivity(scenario) { activity ->
                findButton(activity, "LOAD CUSTOMER RENTAL PRICES").performClick()
            }
            waitForStatus(scenario, "Loaded 3 server-priced plans")
            val catalogRequest = server.takeRequest(5, TimeUnit.SECONDS)
            assertEquals("/api/v1/rental-plans", catalogRequest?.path)

            server.enqueue(
                MockResponse()
                    .setResponseCode(201)
                    .setHeader("Content-Type", "application/json")
                    .setBody("""{"rental_id":"rental-ui-000001","status":"awaiting_payment","amount_minor":900,"currency":"USD"}""")
                    .setBodyDelay(700, TimeUnit.MILLISECONDS)
            )
            onActivity(scenario) { activity ->
                val spinner = findSpinner(activity)
                assertEquals(3, spinner.adapter.count)
                assertTrue(spinner.adapter.getItem(0).toString().contains("$6.00"))
                assertTrue(spinner.adapter.getItem(0).toString().contains("30 minutes"))
                assertTrue(spinner.adapter.getItem(1).toString().contains("$9.00"))
                assertTrue(spinner.adapter.getItem(1).toString().contains("60 minutes"))
                assertTrue(spinner.adapter.getItem(2).toString().contains("$15.00"))
                assertTrue(spinner.adapter.getItem(2).toString().contains("120 minutes"))
                spinner.setSelection(1)
                val create = findButton(activity, "CREATE CUSTOMER RENTAL")
                create.performClick()
                assertFalse("Create must be disabled while the request is in flight", create.isEnabled)
            }
            waitForStatus(scenario, "Rental confirmed: rental-ui-000001")
            val createRequest = server.takeRequest(5, TimeUnit.SECONDS)
            assertEquals("POST", createRequest?.method)
            assertEquals("/api/v1/device/rentals", createRequest?.path)
            val createBody = createRequest!!.body.readUtf8()
            assertEquals("60_minutes", JSONObject(createBody).getString("plan_id"))
            assertFalse("Client must not submit its own price", createBody.contains("amount_minor"))
            assertNotNull("A station-scoped idempotency key is required", createRequest.getHeader("Idempotency-Key"))
            onActivity(scenario) { activity ->
                assertTrue("Returned backend rental_id should populate the rental field", findEditText(activity, "Existing JUICED rental ID").text.toString() == "rental-ui-000001")
            }
        } finally {
            scenario.close()
        }
    }

    @Test
    fun emptyMalformedAndUnavailableCatalogsShowSafeCustomerStates() {
        val scenario = launchVerifiedActivity()
        try {
            onActivity(scenario) {
                assertFalse(findButton(it, "CREATE CUSTOMER RENTAL").isEnabled)
            }
            server.enqueue(jsonResponse(200, """{"plans":[]}"""))
            onActivity(scenario) { findButton(it, "LOAD CUSTOMER RENTAL PRICES").performClick() }
            waitForStatus(scenario, "server returned no usable rental plans")
            onActivity(scenario) { assertFalse(findButton(it, "CREATE CUSTOMER RENTAL").isEnabled) }
            server.takeRequest(5, TimeUnit.SECONDS)

            server.enqueue(jsonResponse(200, """{"unexpected":true}"""))
            onActivity(scenario) { findButton(it, "LOAD CUSTOMER RENTAL PRICES").performClick() }
            waitForStatus(scenario, "response is missing plans")
            server.takeRequest(5, TimeUnit.SECONDS)

            server.enqueue(jsonResponse(503, """{"detail":"Disposable API unavailable"}"""))
            onActivity(scenario) { findButton(it, "LOAD CUSTOMER RENTAL PRICES").performClick() }
            waitForStatus(scenario, "Unable to load customer prices")
            server.takeRequest(5, TimeUnit.SECONDS)
        } finally {
            scenario.close()
        }
    }

    @Test
    fun failedRentalRetryReusesSameIdempotencyKeyAndRentalIdentity() {
        val scenario = launchVerifiedActivity()
        try {
            server.enqueue(jsonResponse(200, catalogJson()))
            onActivity(scenario) { findButton(it, "LOAD CUSTOMER RENTAL PRICES").performClick() }
            waitForStatus(scenario, "Loaded 3 server-priced plans")
            server.takeRequest(5, TimeUnit.SECONDS)

            server.enqueue(jsonResponse(503, """{"detail":"Temporary checkout failure"}"""))
            onActivity(scenario) { activity ->
                findSpinner(activity).setSelection(0)
                findButton(activity, "CREATE CUSTOMER RENTAL").performClick()
            }
            waitForStatus(scenario, "Rental request not confirmed")
            val first = server.takeRequest(5, TimeUnit.SECONDS)
            val firstBody = first!!.body.readUtf8()
            assertEquals("30_minutes", JSONObject(firstBody).getString("plan_id"))

            server.enqueue(jsonResponse(201, """{"rental_id":"rental-ui-retry-0001","status":"awaiting_payment","amount_minor":600,"currency":"USD"}"""))
            onActivity(scenario) { findButton(it, "CREATE CUSTOMER RENTAL").performClick() }
            waitForStatus(scenario, "Rental confirmed: rental-ui-retry-0001")
            val retry = server.takeRequest(5, TimeUnit.SECONDS)
            assertEquals(first.getHeader("Idempotency-Key"), retry?.getHeader("Idempotency-Key"))
            assertEquals(
                JSONObject(firstBody).getString("id"),
                JSONObject(retry!!.body.readUtf8()).getString("id")
            )
        } finally {
            scenario.close()
        }
    }

    private fun launchVerifiedActivity(): ActivityScenario<MainActivity> {
        server.enqueue(jsonResponse(200, """{"machine_id":"android-ui-station","station_did":"DID-ANDROID-UI-001"}"""))
        val scenario = ActivityScenario.launch(MainActivity::class.java)
        onActivity(scenario) { activity ->
            activity.getSharedPreferences("juiced_customer_checkout", Activity.MODE_PRIVATE).edit().clear().commit()
            findEditText(activity, "JUICED HTTPS API URL").setText("https://localhost:${server.port}")
            findEditText(activity, "Station-specific bearer token").setText("ci-ui-station-token")
            findEditText(activity, "TS58 station DID / device ID").setText("DID-ANDROID-UI-001")
            statusView = findInitialStatus(activity)
            findButton(activity, "VERIFY JUICED STATION CONNECTION").performClick()
        }
        waitForStatus(scenario, "HTTPS connection successful")
        val identityRequest = server.takeRequest(5, TimeUnit.SECONDS)
        assertEquals("/api/v1/device/identity", identityRequest?.path)
        assertEquals("Bearer ci-ui-station-token", identityRequest?.getHeader("Authorization"))
        return scenario
    }

    private fun enqueueCatalog() = server.enqueue(jsonResponse(200, catalogJson()))

    private fun catalogJson() = """{"plans":[
        {"plan_id":"30_minutes","label":"30 Minutes","amount_minor":600,"duration_minutes":30},
        {"plan_id":"60_minutes","label":"1 Hour","amount_minor":900,"duration_minutes":60},
        {"plan_id":"120_minutes","label":"2 Hours","amount_minor":1500,"duration_minutes":120}
    ],"currency":"usd"}"""

    private fun jsonResponse(status: Int, body: String) = MockResponse()
        .setResponseCode(status)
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
        throw AssertionError("Timed out waiting for status '$expected'; last status was '$actual'")
    }

    private fun onActivity(scenario: ActivityScenario<MainActivity>, action: (MainActivity) -> Unit) {
        scenario.onActivity(action)
        InstrumentationRegistry.getInstrumentation().waitForIdleSync()
    }

    private fun findInitialStatus(activity: Activity): TextView {
        return findTextView(activity.findViewById(android.R.id.content)) {
            it.startsWith("TS58 target")
        } ?: error("Initial status view not found")
    }

    private fun findButton(activity: Activity, label: String): Button =
        findView(activity.findViewById(android.R.id.content)) { it is Button && it.text.toString() == label } as? Button
            ?: error("Button not found: $label")

    private fun findEditText(activity: Activity, hint: String): EditText =
        findView(activity.findViewById(android.R.id.content)) { it is EditText && it.hint.toString() == hint } as? EditText
            ?: error("Input not found: $hint")

    private fun findSpinner(activity: Activity): Spinner =
        findView(activity.findViewById(android.R.id.content)) { it is Spinner } as? Spinner
            ?: error("Customer plan selector not found")

    private fun findTextView(group: ViewGroup, predicate: (String) -> Boolean): TextView? {
        for (index in 0 until group.childCount) {
            val child = group.getChildAt(index)
            if (child is TextView && predicate(child.text.toString())) return child
            if (child is ViewGroup) findTextView(child, predicate)?.let { return it }
        }
        return null
    }

    private fun findView(group: ViewGroup, predicate: (View) -> Boolean): View? {
        for (index in 0 until group.childCount) {
            val child = group.getChildAt(index)
            if (predicate(child)) return child
            if (child is ViewGroup) findView(child, predicate)?.let { return it }
        }
        return null
    }
}
