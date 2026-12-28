package com.juiced.payments

import android.util.Base64
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.juiced.payments.net.JuicedApi
import com.juiced.payments.net.JuicedApiException
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.io.ByteArrayInputStream
import java.security.cert.CertificateFactory
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.TrustManagerFactory
import java.security.KeyStore

@RunWith(AndroidJUnit4::class)
class JuicedRealBackendIntegrationTest {
    @Test fun emulatorConnectsToDisposableRealJuicedApiOverHttps() {
        val args = InstrumentationRegistry.getArguments()
        val base = requireNotNull(args.getString("juicedApiBaseUrl")) { "Missing JUICED API base URL" }
        val token = requireNotNull(args.getString("juicedDeviceToken")) { "Missing temporary station credential" }
        val certB64 = requireNotNull(args.getString("juicedApiCertB64")) { "Missing JUICED API TLS certificate" }
        assertTrue("JUICED API base URL must not be blank", base.isNotBlank())
        assertTrue("Temporary station credential must not be blank", token.isNotBlank())
        assertTrue("JUICED API TLS certificate must not be blank", certB64.isNotBlank())
        val certBytes = Base64.decode(certB64, Base64.DEFAULT)
        assertTrue("JUICED API TLS certificate decoded to zero bytes", certBytes.isNotEmpty())
        val cert = CertificateFactory.getInstance("X.509").generateCertificate(ByteArrayInputStream(certBytes))
        val store = KeyStore.getInstance(KeyStore.getDefaultType()).apply { load(null); setCertificateEntry("juiced-ci", cert) }
        val trust = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm()).apply { init(store) }
        val ssl = SSLContext.getInstance("TLS").apply { init(null, trust.trustManagers, null) }
        val previous = HttpsURLConnection.getDefaultSSLSocketFactory()
        HttpsURLConnection.setDefaultSSLSocketFactory(ssl.socketFactory)
        val api = JuicedApi(base, token)
        try {
            val identity = call<JSONObject> { api.verifyDevice(it) }.getOrThrow()
            assertEquals("ci-android-station", identity.getString("machine_id"))
            assertEquals("DID-ANDROID-REAL-API-001", identity.getString("station_did"))

            val rental = call<JSONObject> { api.getRentalStatus("ci-android-rental-0001", it) }.getOrThrow()
            assertEquals("awaiting_payment", rental.getString("status"))
            assertEquals("ci-android-station", rental.getString("machine_id"))
            assertEquals(600, rental.getInt("amount_minor"))

            val terminalError = call<String> { api.connectionToken(it) }.exceptionOrNull()
            assertTrue("Stripe sandbox must fail closed without configured secret: $terminalError", terminalError is JuicedApiException)
            assertEquals(503, (terminalError as JuicedApiException).statusCode)
            assertTrue(terminalError.message!!.contains("Live keys are blocked"))

            val paymentError = call<JSONObject> { api.createPaymentIntent("ci-android-rental-0001", it) }.exceptionOrNull()
            assertTrue(paymentError is JuicedApiException)
            assertEquals(503, (paymentError as JuicedApiException).statusCode)
            assertTrue(paymentError.message!!.contains("Live keys are blocked"))
        } finally {
            api.close()
            HttpsURLConnection.setDefaultSSLSocketFactory(previous)
        }
    }

    private fun <T> call(start: ((Result<T>) -> Unit) -> Unit): Result<T> {
        val latch = CountDownLatch(1)
        val result = AtomicReference<Result<T>>()
        start { result.set(it); latch.countDown() }
        assertTrue("JUICED backend request timed out", latch.await(20, TimeUnit.SECONDS))
        return result.get()
    }
}
