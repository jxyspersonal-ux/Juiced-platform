package com.juiced.payments

import android.app.Activity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.Spinner
import android.widget.TextView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.juiced.payments.security.DeviceCredentialStore
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.junit.After
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.TimeUnit
import javax.net.ssl.HttpsURLConnection

/**
 * Exercises the actual customer catalog and rental controls against a disposable
 * local HTTPS server. No live payment provider, production API, or hardware is used.
 */
@RunWith(AndroidJUnit4::class)
class CustomerRentalUiTest {
    private lateinit var server: MockWebServer
    private lateinit var scenario: ActivityScenario<MainActivity>
    private var previousSocketFactory: javax.net.ssl.SSLSocketFactory? = null
    private var previousHostnameVerifier: javax.net.ssl.HostnameVerifier? = null

    @Before
    fun setUp() {
        val certificate = HeldCertificate.Builder()
            .addSubjectAlternativeName("localhost")
            .build()
        val serverTls = HandshakeCertificates.Builder()
            .heldCertificate(certificate)
            .build()
        val clientTls = HandshakeCertificates.Builder()
            .addTrustedCertificate(certificate.certificate)
            .build()

        server = MockWebServer()
        server.useHttps(serverTls.sslSocketFactory(), false)
        server.start()

        previousSocketFactory = HttpsURLConnection.getDefaultSSLSocketFactory()
        previousHostnameVerifier = HttpsURLConnection.getDefaultHostnameVerifier()
        HttpsURLConnection.setDefaultSSLSocketFactory(clientTls.sslSocketFactory())
        HttpsURLConnection.setDefaultHostnameVerifier { host, _ -> host == "localhost" }

        val context = InstrumentationRegistry.getInstrumentation().targetContext
        DeviceCredentialStore(context).clear()
        context.getSharedPreferences("juiced_customer_checkout", 0).edit().clear().commit()
    }

    @After
    fun tearDown() {
        if (::scenario.isInitialized) scenario.close()
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        DeviceCredentialStore(context).clear()
        context.getSharedPreferences("juiced_customer_checkout", 0).edit().clear().commit()
        previousSocketFactory?.let(HttpsURLConnection::setDefaultSSLSocketFactory)
        previousHostnameVerifier?.let(HttpsURLConnection::setDefaultHostnameVerifier)
        server.shutdown()
    }

    @Test
    fun serverCatalogRendersPlanAndSubmitsOnlySelectedPlanId() {
        launchAndVerifyStation()
        server.enqueue(json("""{"plans":[
            {"plan_id":"1_hour","label":"1 Hour","amount_minor":600,"duration_minutes":60},
            {"plan_id":"2_hours","label":"2 Hours","amount_minor":900,"duration_minutes":120}
        ]}"""))
        click("LOAD CUSTOMER RENTAL PRICES")
        awaitStatus("Loaded 2 server-priced plans")
        takeCatalogRequest()

        onActivity { activity ->
            val spinner = findSpinner(activity)
            assertEquals(2, spinner.adapter.count)
            assertTrue(spinner.adapter.getItem(0).toString().contains("$6.00"))
            assertTrue(spinner.adapter.getItem(0).toString().contains("60 minutes"))
            assertTrue(spinner.adapter.getItem(1).toString().contains("$9.00"))
            spinner.setSelection(1)
            assertEquals(1, spinner.selectedItemPosition)
        }

        server.enqueue(json("""{"id":"rental-ui-00000001","amount_minor":900,"status":"awaiting_payment"}"""))
        click("CREATE CUSTOMER RENTAL")
        awaitStatus("Rental confirmed:")
        onActivity { activity ->
            val confirmation = requireNotNull(
                findView(activity.findViewById(android.R.id.content)) {
                    it is TextView && it.text.toString().startsWith("Rental confirmed:")
                } as? TextView
            ) { "Rental confirmation status is missing" }
            assertTrue(
                "Expected selected-plan confirmation to show $9.00; actual: ${confirmation.text}",
                confirmation.text.toString().contains("9.00")
            )
        }

        val request = requireNotNull(server.takeRequest(3, TimeUnit.SECONDS))
        assertEquals("POST", request.method)
        assertEquals("/api/v1/device/rentals", request.path)
        val body = request.body.readUtf8()
        assertTrue(body, body.contains(""""plan_id":"2_hours""""))
        assertFalse("Client must not submit a price: $body", body.contains("amount_minor"))
        assertFalse("Client must not submit a price: $body", body.contains("price"))
        assertTrue(request.getHeader("Idempotency-Key").orEmpty().length >= 8)
    }

    @Test
    fun emptyCatalogShowsEmptyStateAndBlocksRentalCreation() {
        launchAndVerifyStation()
        server.enqueue(json("""{"plans":[]}"""))
        click("LOAD CUSTOMER RENTAL PRICES")
        awaitStatus("no usable rental plans")
        takeCatalogRequest()

        onActivity { activity ->
            assertEquals(0, findSpinner(activity).adapter.count)
        }
        click("CREATE CUSTOMER RENTAL")
        awaitStatus("Load the current rental catalog")
        assertNull("No rental request should be sent for an empty catalog", server.takeRequest(200, TimeUnit.MILLISECONDS))
    }

    @Test
    fun malformedCatalogResponseFailsClosed() {
        launchAndVerifyStation()
        server.enqueue(json("""{"items":[]}"""))
        click("LOAD CUSTOMER RENTAL PRICES")
        awaitStatus("missing plans")
        takeCatalogRequest()
        click("CREATE CUSTOMER RENTAL")
        awaitStatus("Load the current rental catalog")
        assertNull(server.takeRequest(200, TimeUnit.MILLISECONDS))
    }

    @Test
    fun catalogHttpFailureIsShownWithoutEnablingCheckout() {
        launchAndVerifyStation()
        server.enqueue(
            MockResponse().setResponseCode(503)
                .setBody("""{"detail":"catalog temporarily unavailable"}""")
        )
        click("LOAD CUSTOMER RENTAL PRICES")
        awaitStatus("Unable to load customer prices")
        takeCatalogRequest()
        click("CREATE CUSTOMER RENTAL")
        awaitStatus("Load the current rental catalog")
        assertNull(server.takeRequest(200, TimeUnit.MILLISECONDS))
    }

    @Test
    fun createButtonAndPlanSelectorStayDisabledFromRequestUntilPaymentResolves() {
        launchAndVerifyStation()
        server.enqueue(json("""{"plans":[
            {"plan_id":"1_hour","label":"1 Hour","amount_minor":600,"duration_minutes":60}
        ]}"""))
        click("LOAD CUSTOMER RENTAL PRICES")
        awaitStatus("Loaded 1 server-priced plans")
        takeCatalogRequest()

        server.enqueue(
            json("""{"id":"rental-ui-00000002","amount_minor":600,"status":"awaiting_payment"}""")
                .setBodyDelay(700, TimeUnit.MILLISECONDS)
        )
        click("CREATE CUSTOMER RENTAL")
        onActivity { activity ->
            assertFalse(findButton(activity, "CREATE CUSTOMER RENTAL").isEnabled)
            assertFalse(findSpinner(activity).isEnabled)
        }
        awaitStatus("Rental confirmed:")
        // Creating a rental is not payment. A second checkout stays blocked until
        // the backend reports an authoritative terminal state.
        onActivity { activity ->
            assertFalse(findButton(activity, "CREATE CUSTOMER RENTAL").isEnabled)
            assertFalse(findSpinner(activity).isEnabled)
        }
    }

    @Test
    fun failedCreateRetryReusesSameIdempotencyKeyAndRentalId() {
        launchAndVerifyStation()
        server.enqueue(json("""{"plans":[
            {"plan_id":"1_hour","label":"1 Hour","amount_minor":600,"duration_minutes":60}
        ]}"""))
        click("LOAD CUSTOMER RENTAL PRICES")
        awaitStatus("Loaded 1 server-priced plans")
        takeCatalogRequest()

        server.enqueue(
            MockResponse().setResponseCode(503)
                .setBody("""{"detail":"temporary test failure"}""")
        )
        click("CREATE CUSTOMER RENTAL")
        awaitStatus("Rental request not confirmed:")
        val first = requireNotNull(server.takeRequest(3, TimeUnit.SECONDS))
        assertEquals("POST", first.method)
        val firstBody = first.body.readUtf8()
        val firstKey = first.getHeader("Idempotency-Key")
        assertNotNull(firstKey)

        server.enqueue(json("""{"id":"rental-ui-00000003","amount_minor":600,"status":"awaiting_payment"}"""))
        click("CREATE CUSTOMER RENTAL")
        awaitStatus("Rental confirmed:")
        val second = requireNotNull(server.takeRequest(3, TimeUnit.SECONDS))
        val secondBody = second.body.readUtf8()

        assertEquals(firstKey, second.getHeader("Idempotency-Key"))
        assertEquals(firstBody, secondBody)
    }

    private fun launchAndVerifyStation() {
        // Resolve MockWebServer's host name on the instrumentation thread,
        // not inside ActivityScenario.onActivity (the Android main thread).
        val baseUrl = server.url("/")
            .toString()
            .replace("http://", "https://")
            .removeSuffix("/")
        server.enqueue(json("""{"machine_id":"test-machine","station_did":"DID-UI-TEST-001"}"""))
        scenario = ActivityScenario.launch(MainActivity::class.java)
        onActivity { activity ->
            findEditText(activity, "JUICED HTTPS API URL")
                .setText(baseUrl)
            findEditText(activity, "Station-specific bearer token").setText("test-station-token-0123456789")
            findButton(activity, "VERIFY JUICED STATION CONNECTION").performClick()
        }
        awaitStatus("HTTPS connection successful")
        val identityRequest = requireNotNull(server.takeRequest(3, TimeUnit.SECONDS))
        assertEquals("GET", identityRequest.method)
        assertEquals("/api/v1/device/identity", identityRequest.path)
    }

    private fun takeCatalogRequest() {
        val request = requireNotNull(server.takeRequest(3, TimeUnit.SECONDS))
        assertEquals("GET", request.method)
        assertEquals("/api/v1/rental-plans", request.path)
    }

    private fun json(body: String) = MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(body)

    private fun click(label: String) = onActivity { activity ->
        findButton(activity, label).performClick()
    }

    private fun awaitStatus(expected: String) {
        val deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5)
        var found = false
        while (System.nanoTime() < deadline && !found) {
            InstrumentationRegistry.getInstrumentation().waitForIdleSync()
            onActivity { activity -> found = containsText(activity.findViewById(android.R.id.content), expected) }
            if (!found) Thread.sleep(25)
        }
        assertTrue("Timed out waiting for status containing: $expected", found)
    }

    private fun onActivity(block: (Activity) -> Unit) {
        scenario.onActivity(block)
        InstrumentationRegistry.getInstrumentation().waitForIdleSync()
    }

    private fun findEditText(activity: Activity, hint: String): EditText =
        requireNotNull(findView(activity.findViewById(android.R.id.content)) {
            it is EditText && it.hint?.toString()?.contains(hint) == true
        } as? EditText) { "Missing EditText with hint: $hint" }

    private fun findButton(activity: Activity, label: String): Button =
        requireNotNull(findView(activity.findViewById(android.R.id.content)) {
            it is Button && it.text.toString() == label
        } as? Button) { "Missing button: $label" }

    private fun findSpinner(activity: Activity): Spinner =
        requireNotNull(findView(activity.findViewById(android.R.id.content)) { it is Spinner } as? Spinner) {
            "Customer rental plan selector is missing"
        }

    private fun findView(root: View, predicate: (View) -> Boolean): View? {
        if (predicate(root)) return root
        if (root is ViewGroup) {
            for (index in 0 until root.childCount) {
                findView(root.getChildAt(index), predicate)?.let { return it }
            }
        }
        return null
    }

    private fun containsText(root: View, expected: String): Boolean {
        if (root is TextView && root.text.toString().contains(expected)) return true
        if (root is ViewGroup) {
            for (index in 0 until root.childCount) {
                if (containsText(root.getChildAt(index), expected)) return true
            }
        }
        return false
    }
}
