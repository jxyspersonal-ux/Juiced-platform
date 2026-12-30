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
class CheckoutPersistenceTest {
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
    fun createdRentalKeepsCheckoutIdentityUntilBackendConfirmsActive() {
        val scenario = launchVerifiedActivity(clearPreferences = true)
        try {
            loadCatalog(scenario, expectPending = false)
            server.enqueue(response(201, """{"rental_id":"rental-persist-active-001","status":"awaiting_payment","amount_minor":600,"currency":"USD"}"""))
            onActivity(scenario) { button(it, "CREATE CUSTOMER RENTAL").performClick() }
            waitForStatus(scenario, "Rental confirmed: rental-persist-active-001")
            val createRequest = server.takeRequest(5, TimeUnit.SECONDS)
            assertEquals("/api/v1/device/rentals", createRequest?.path)
            val createBody = createRequest!!.body.readUtf8()
            val createKey = createRequest.getHeader("Idempotency-Key")
            assertNotNull(createKey)
            val requestRentalId = org.json.JSONObject(createBody).getString("id")
            val prefs = preferences(scenario)
            assertEquals("payment_pending", prefs.getString("checkout_state", null))
            assertEquals(requestRentalId, prefs.getString("request_rental_id", null))
            assertEquals("rental-persist-active-001", prefs.getString("rental_id", null))
            assertEquals("30_minutes", prefs.getString("plan_id", null))
            assertEquals(createKey, prefs.getString("idempotency_key", null))

            onActivity(scenario) {
                val createButton = button(it, "CREATE CUSTOMER RENTAL")
                assertFalse("A second rental must remain blocked while payment is pending", createButton.isEnabled)
                createButton.performClick()
            }
            assertEquals("No second create request should be sent", null, server.takeRequest(300, TimeUnit.MILLISECONDS))

            server.enqueue(response(200, """{"id":"rental-persist-active-001","status":"active","payment_status":"succeeded","expires_at":"2026-12-28T12:00:00Z"}"""))
            onActivity(scenario) { button(it, "CHECK EXISTING RENTAL STATUS").performClick() }
            val statusRequest = server.takeRequest(5, TimeUnit.SECONDS)
            assertEquals("/api/v1/rentals/rental-persist-active-001", statusRequest?.path)
            waitForStatus(scenario, "Rental is ACTIVE")
            assertFalse(prefs.contains("checkout_state"))
            assertFalse(prefs.contains("idempotency_key"))
            assertFalse(prefs.contains("rental_id"))
            onActivity(scenario) { assertTrue(button(it, "CREATE CUSTOMER RENTAL").isEnabled) }
        } finally {
            scenario.close()
        }
    }

    @Test
    fun failedDurableIdentityWriteSendsNoRentalRequest() {
        val scenario = launchVerifiedActivity(clearPreferences = true)
        try {
            loadCatalog(scenario, expectPending = false)
            onActivity(scenario) { activity ->
                activity.commitCheckoutIdentity = { false }
                button(activity, "CREATE CUSTOMER RENTAL").performClick()
            }
            waitForStatus(scenario, "No rental request was sent")
            assertEquals("A failed durable write must send nothing", null, server.takeRequest(500, TimeUnit.MILLISECONDS))
            assertFalse(preferences(scenario).contains("rental_id"))

            // Once storage works again, the same screen sends exactly one request,
            // and its identity is already on record.
            server.enqueue(response(201, """{"rental_id":"rental-persist-write-001","status":"awaiting_payment","amount_minor":600,"currency":"USD"}"""))
            onActivity(scenario) { activity ->
                activity.commitCheckoutIdentity = { it.commit() }
                button(activity, "CREATE CUSTOMER RENTAL").performClick()
            }
            waitForStatus(scenario, "Rental confirmed: rental-persist-write-001")
            val request = server.takeRequest(5, TimeUnit.SECONDS)!!
            assertEquals("/api/v1/device/rentals", request.path)
            assertEquals(request.getHeader("Idempotency-Key"), preferences(scenario).getString("idempotency_key", null))
            assertEquals("Exactly one create request is expected", null, server.takeRequest(300, TimeUnit.MILLISECONDS))
        } finally {
            scenario.close()
        }
    }

    @Test
    fun incompleteCreatingCheckoutFailsClosedWhenRequestIdentityIsMissing() {
        InstrumentationRegistry.getInstrumentation().targetContext
            .getSharedPreferences("juiced_customer_checkout", Activity.MODE_PRIVATE)
            .edit()
            .clear()
            .putString("checkout_state", "creating")
            .putString("idempotency_key", "persisted-create-key-without-request-id")
            .putString("plan_id", "30_minutes")
            .remove("request_rental_id")
            .commit()
        val scenario = launchVerifiedActivity(clearPreferences = false)
        try {
            loadCatalog(scenario, expectPending = true)
            onActivity(scenario) { activity ->
                assertFalse("A create attempt with incomplete idempotency data must not generate a fresh ID", button(activity, "CREATE CUSTOMER RENTAL").isEnabled)
                assertFalse(spinner(activity).isEnabled)
            }
        } finally {
            scenario.close()
        }
    }

    @Test
    fun incompletePendingCheckoutFailsClosedInsteadOfAllowingNewRental() {
        InstrumentationRegistry.getInstrumentation().targetContext
            .getSharedPreferences("juiced_customer_checkout", Activity.MODE_PRIVATE)
            .edit()
            .clear()
            .putString("checkout_state", "payment_pending")
            .putString("idempotency_key", "persisted-key-without-rental-id")
            .putString("plan_id", "30_minutes")
            .remove("rental_id")
            .commit()
        val scenario = launchVerifiedActivity(clearPreferences = false)
        try {
            loadCatalog(scenario, expectPending = true)
            onActivity(scenario) { activity ->
                assertEquals("", input(activity, "Existing JUICED rental ID").text.toString())
                assertFalse("Missing pending metadata must fail closed", button(activity, "CREATE CUSTOMER RENTAL").isEnabled)
                assertFalse(spinner(activity).isEnabled)
            }
        } finally {
            scenario.close()
        }
    }

    @Test
    fun dispenseExceptionKeepsCheckoutIdentityForOperatorReconciliation() {
        val scenario = launchVerifiedActivity(clearPreferences = true)
        try {
            loadCatalog(scenario, expectPending = false)
            server.enqueue(response(201, """{"rental_id":"rental-persist-exception-001","status":"awaiting_payment","amount_minor":600,"currency":"USD"}"""))
            onActivity(scenario) { button(it, "CREATE CUSTOMER RENTAL").performClick() }
            waitForStatus(scenario, "Rental confirmed: rental-persist-exception-001")
            server.takeRequest(5, TimeUnit.SECONDS)

            server.enqueue(response(200, """{"id":"rental-persist-exception-001","status":"dispense_exception","payment_status":"succeeded"}"""))
            onActivity(scenario) { button(it, "CHECK EXISTING RENTAL STATUS").performClick() }
            assertEquals("/api/v1/rentals/rental-persist-exception-001", server.takeRequest(5, TimeUnit.SECONDS)?.path)
            waitForStatus(scenario, "requires reconciliation")
            val prefs = preferences(scenario)
            assertEquals("payment_pending", prefs.getString("checkout_state", null))
            assertNotNull(prefs.getString("idempotency_key", null))
            assertFalse("A new rental stays blocked while dispense reconciliation is unresolved", buttonEnabled(scenario, "CREATE CUSTOMER RENTAL"))
        } finally {
            scenario.close()
        }
    }

    @Test
    fun appRestartRestoresPendingCheckoutAndKeepsPaymentRetryAvailable() {
        val firstScenario = launchVerifiedActivity(clearPreferences = true)
        var savedKey = ""
        var savedRequestRentalId = ""
        var savedRentalId = ""
        try {
            loadCatalog(firstScenario, expectPending = false)
            server.enqueue(response(201, """{"rental_id":"rental-persist-restart-001","status":"awaiting_payment","amount_minor":600,"currency":"USD"}"""))
            onActivity(firstScenario) { button(it, "CREATE CUSTOMER RENTAL").performClick() }
            waitForStatus(firstScenario, "Rental confirmed: rental-persist-restart-001")
            val createRequest = server.takeRequest(5, TimeUnit.SECONDS)!!
            savedKey = createRequest.getHeader("Idempotency-Key")!!
            savedRequestRentalId = org.json.JSONObject(createRequest.body.readUtf8()).getString("id")
            savedRentalId = "rental-persist-restart-001"
            val prefs = preferences(firstScenario)
            assertEquals("payment_pending", prefs.getString("checkout_state", null))
            assertEquals(savedRequestRentalId, prefs.getString("request_rental_id", null))
            assertEquals(savedRentalId, prefs.getString("rental_id", null))
        } finally {
            firstScenario.close()
        }

        val restarted = launchVerifiedActivity(clearPreferences = false)
        try {
            loadCatalog(restarted, expectPending = true)
            val prefs = preferences(restarted)
            assertEquals(savedKey, prefs.getString("idempotency_key", null))
            assertEquals(savedRequestRentalId, prefs.getString("request_rental_id", null))
            assertEquals(savedRentalId, prefs.getString("rental_id", null))
            onActivity(restarted) { activity ->
                assertEquals(savedRentalId, input(activity, "Existing JUICED rental ID").text.toString())
                assertEquals(0, spinner(activity).selectedItemPosition)
                assertFalse(button(activity, "CREATE CUSTOMER RENTAL").isEnabled)
                assertTrue("Payment retry remains available for the recovered rental", button(activity, "RUN SANDBOX RENTAL PAYMENT").isEnabled)
            }

            server.enqueue(response(200, """{"id":"rental-persist-restart-001","status":"awaiting_payment","payment_status":"requires_payment_method"}"""))
            onActivity(restarted) { button(it, "CHECK EXISTING RENTAL STATUS").performClick() }
            val statusRequest = server.takeRequest(5, TimeUnit.SECONDS)
            assertEquals("/api/v1/rentals/$savedRentalId", statusRequest?.path)
            assertEquals("payment_pending", prefs.getString("checkout_state", null))
            assertEquals(savedKey, prefs.getString("idempotency_key", null))
            assertFalse("An unresolved payment must not unlock new rental creation", buttonEnabled(restarted, "CREATE CUSTOMER RENTAL"))
        } finally {
            restarted.close()
        }
    }

    private fun launchVerifiedActivity(clearPreferences: Boolean): ActivityScenario<MainActivity> {
        if (clearPreferences) {
            InstrumentationRegistry.getInstrumentation().targetContext
                .getSharedPreferences("juiced_customer_checkout", Activity.MODE_PRIVATE)
                .edit().clear().commit()
        }
        server.enqueue(response(200, """{"machine_id":"android-persistence-station","station_did":"DID-PERSIST-001"}"""))
        val scenario = ActivityScenario.launch(MainActivity::class.java)
        onActivity(scenario) { activity ->
            input(activity, "JUICED HTTPS API URL").setText("https://localhost:${server.port}")
            input(activity, "Station-specific bearer token").setText("ci-persistence-station-token")
            input(activity, "TS58 station DID / device ID").setText("DID-PERSIST-001")
            statusView = findInitialStatus(activity)
            button(activity, "VERIFY JUICED STATION CONNECTION").performClick()
        }
        waitForStatus(scenario, "HTTPS connection successful")
        assertEquals("/api/v1/device/identity", server.takeRequest(5, TimeUnit.SECONDS)?.path)
        return scenario
    }

    private fun loadCatalog(scenario: ActivityScenario<MainActivity>, expectPending: Boolean) {
        server.enqueue(response(200, """{"plans":[{"plan_id":"30_minutes","label":"30 minutes","amount_minor":600,"duration_minutes":30}],"currency":"usd"}"""))
        onActivity(scenario) { button(it, "LOAD CUSTOMER RENTAL PRICES").performClick() }
        waitForStatus(scenario, if (expectPending) "blocked" else "Loaded 1 server-priced plans")
        assertEquals("/api/v1/rental-plans", server.takeRequest(5, TimeUnit.SECONDS)?.path)
    }

    private fun preferences(scenario: ActivityScenario<MainActivity>): android.content.SharedPreferences {
        var prefs: android.content.SharedPreferences? = null
        onActivity(scenario) { prefs = it.getSharedPreferences("juiced_customer_checkout", Activity.MODE_PRIVATE) }
        return prefs!!
    }

    private fun buttonEnabled(scenario: ActivityScenario<MainActivity>, label: String): Boolean {
        var enabled = false
        onActivity(scenario) { enabled = button(it, label).isEnabled }
        return enabled
    }

    private fun response(code: Int, body: String) = MockResponse()
        .setResponseCode(code)
        .setHeader("Content-Type", "application/json")
        .setBody(body)

    private fun waitForStatus(scenario: ActivityScenario<MainActivity>, expected: String) {
        val deadline = SystemClock.uptimeMillis() + 10_000
        var actual = ""
        while (SystemClock.uptimeMillis() < deadline) {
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
