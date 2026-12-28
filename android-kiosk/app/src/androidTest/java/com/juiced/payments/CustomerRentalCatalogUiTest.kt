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
import javax.net.ssl.SSLSocketFactory

@RunWith(AndroidJUnit4::class)
class CustomerRentalCatalogUiTest {
    private lateinit var server: MockWebServer
    private lateinit var originalSocketFactory: SSLSocketFactory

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
        originalSocketFactory = HttpsURLConnection.getDefaultSSLSocketFactory()
        HttpsURLConnection.setDefaultSSLSocketFactory(clientTls.sslSocketFactory())
    }

    @After
    fun tearDown() {
        HttpsURLConnection.setDefaultSSLSocketFactory(originalSocketFactory)
        server.shutdown()
    }

    @Test
    fun loadsServerCatalogRendersPricesAndSubmitsSelectedPlanIdOnly() {
        server.enqueue(jsonResponse("""{"station_did":"station-test-01","machine_id":"machine-test-01"}"""))
        server.enqueue(jsonResponse(
            """{"plans":[
                {"plan_id":"30_minutes","label":"30 Minutes","amount_minor":600,"duration_minutes":30},
                {"plan_id":"1_hour","label":"1 Hour","amount_minor":900,"duration_minutes":60}
            ]}"""
        ))
        server.enqueue(jsonResponse(
            """{"id":"rental-test-0001","amount_minor":900,"duration_minutes":60,"status":"awaiting_payment"}"""
        ))

        val apiBaseUrl = server.url("/").toString().removeSuffix("/")
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                setText(activity, "JUICED HTTPS API URL", apiBaseUrl)
                setText(activity, "Station-specific bearer token", "test-station-token")
                clickButton(activity, "VERIFY JUICED STATION CONNECTION")
            }
            awaitStatus(scenario, "Station verified")

            scenario.onActivity { activity ->
                clickButton(activity, "LOAD CUSTOMER RENTAL PRICES")
            }
            awaitStatus(scenario, "Loaded 2 server-priced plans")

            scenario.onActivity { activity ->
                val spinner = findSpinner(activity)
                assertNotNull("Customer plan selector should be visible", spinner)
                assertEquals(2, spinner!!.adapter.count)
                assertEquals(
                    "30 Minutes · $6.00 · 30 minutes",
                    spinner.adapter.getItem(0).toString()
                )
                assertEquals(
                    "1 Hour · $9.00 · 60 minutes",
                    spinner.adapter.getItem(1).toString()
                )
                spinner.setSelection(1)
                clickButton(activity, "CREATE CUSTOMER RENTAL")
            }

            awaitStatus(scenario, "Rental created")
            val identityRequest = server.takeRequest(2, TimeUnit.SECONDS)
            val catalogRequest = server.takeRequest(2, TimeUnit.SECONDS)
            val rentalRequest = server.takeRequest(2, TimeUnit.SECONDS)
            assertNotNull(identityRequest)
            assertNotNull(catalogRequest)
            assertNotNull(rentalRequest)
            assertEquals("/api/v1/device/identity", identityRequest!!.path)
            assertEquals("/api/v1/rental-plans", catalogRequest!!.path)
            assertEquals("/api/v1/device/rentals", rentalRequest!!.path)
            val body = JSONObject(rentalRequest.body.readUtf8())
            assertEquals("1_hour", body.getString("plan_id"))
            assertFalse("Client must not submit a price", body.has("amount_minor"))
            assertFalse("Client must not submit a duration", body.has("duration_minutes"))
        }
    }

    @Test
    fun emptyCatalogShowsSafeEmptyStateAndDoesNotEnableRentalCreation() {
        server.enqueue(jsonResponse("""{"station_did":"station-test-01","machine_id":"machine-test-01"}"""))
        server.enqueue(jsonResponse("""{"plans":[]}"""))
        val apiBaseUrl = server.url("/").toString().removeSuffix("/")
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                setText(activity, "JUICED HTTPS API URL", apiBaseUrl)
                setText(activity, "Station-specific bearer token", "test-station-token")
                clickButton(activity, "VERIFY JUICED STATION CONNECTION")
            }
            awaitStatus(scenario, "Station verified")
            scenario.onActivity { clickButton(it, "LOAD CUSTOMER RENTAL PRICES") }
            awaitStatus(scenario, "The server returned no usable rental plans.")
            scenario.onActivity { activity ->
                assertEquals(0, findSpinner(activity)!!.adapter.count)
                clickButton(activity, "CREATE CUSTOMER RENTAL")
                assertTrue(findStatus(activity).text.toString().contains("select a plan first"))
                assertEquals(2, server.requestCount)
            }
        }
    }

    @Test
    fun malformedCatalogResponseShowsSafeErrorAndDoesNotCreateRental() {
        server.enqueue(jsonResponse("""{"station_did":"station-test-01","machine_id":"machine-test-01"}"""))
        server.enqueue(
            MockResponse().setHeader("Content-Type", "application/json")
                .setBody("""{"plans":[not-valid-json]}""")
        )
        val apiBaseUrl = server.url("/").toString().removeSuffix("/")
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                setText(activity, "JUICED HTTPS API URL", apiBaseUrl)
                setText(activity, "Station-specific bearer token", "test-station-token")
                clickButton(activity, "VERIFY JUICED STATION CONNECTION")
            }
            awaitStatus(scenario, "Station verified")
            scenario.onActivity { clickButton(it, "LOAD CUSTOMER RENTAL PRICES") }
            awaitStatus(scenario, "Unable to load customer prices")
            scenario.onActivity { activity ->
                assertTrue(findStatus(activity).text.toString().contains("Unable to load customer prices"))
                assertEquals(2, server.requestCount)
            }
        }
    }

    @Test
    fun apiFailureIsShownWithoutCreatingARental() {
        server.enqueue(jsonResponse("""{"station_did":"station-test-01","machine_id":"machine-test-01"}"""))
        server.enqueue(
            MockResponse().setResponseCode(503)
                .setHeader("Content-Type", "application/json")
                .setBody("""{"detail":"catalog temporarily unavailable"}""")
        )
        val apiBaseUrl = server.url("/").toString().removeSuffix("/")
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                setText(activity, "JUICED HTTPS API URL", apiBaseUrl)
                setText(activity, "Station-specific bearer token", "test-station-token")
                clickButton(activity, "VERIFY JUICED STATION CONNECTION")
            }
            awaitStatus(scenario, "Station verified")
            scenario.onActivity { clickButton(it, "LOAD CUSTOMER RENTAL PRICES") }
            awaitStatus(scenario, "Unable to load customer prices")
            scenario.onActivity { activity ->
                assertTrue(findStatus(activity).text.toString().contains("catalog temporarily unavailable"))
                assertEquals(2, server.requestCount)
            }
        }
    }

    private fun jsonResponse(body: String) = MockResponse()
        .setHeader("Content-Type", "application/json")
        .setBody(body)

    private fun awaitStatus(scenario: ActivityScenario<MainActivity>, expected: String) {
        val deadline = System.currentTimeMillis() + 5_000
        var actual = ""
        while (System.currentTimeMillis() < deadline) {
            InstrumentationRegistry.getInstrumentation().waitForIdleSync()
            scenario.onActivity { actual = findStatus(it).text.toString() }
            if (actual.contains(expected)) return
            Thread.sleep(50)
        }
        assertTrue("Expected status containing '$expected', got '$actual'", actual.contains(expected))
    }

    private fun setText(activity: Activity, hint: String, value: String) {
        val field = findEditText(activity, hint)
        assertNotNull("Expected input with hint $hint", field)
        field!!.setText(value)
    }

    private fun findEditText(activity: Activity, hint: String): EditText? =
        findViews(activity).filterIsInstance<EditText>().firstOrNull {
            it.hint.toString().contains(hint)
        }

    private fun findSpinner(activity: Activity): Spinner? =
        findViews(activity).filterIsInstance<Spinner>().firstOrNull()

    private fun findStatus(activity: Activity): TextView =
        findViews(activity).filterIsInstance<TextView>().first {
            it.text.toString().contains("TS58 target") ||
                it.text.toString().contains("Station verified") ||
                it.text.toString().contains("Loading") ||
                it.text.toString().contains("Unable to load") ||
                it.text.toString().contains("The server returned") ||
                it.text.toString().contains("Loaded") ||
                it.text.toString().contains("Rental created")
        }

    private fun clickButton(activity: Activity, label: String) {
        val button = findViews(activity).filterIsInstance<Button>()
            .firstOrNull { it.text.toString() == label }
        assertNotNull("Expected button $label", button)
        button!!.performClick()
    }

    private fun findViews(activity: Activity): List<View> {
        val result = mutableListOf<View>()
        fun visit(view: View) {
            result += view
            if (view is ViewGroup) {
                for (index in 0 until view.childCount) visit(view.getChildAt(index))
            }
        }
        visit(activity.findViewById(android.R.id.content))
        return result
    }
}
