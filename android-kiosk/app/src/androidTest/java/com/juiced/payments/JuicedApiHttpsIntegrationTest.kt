package com.juiced.payments

import androidx.test.ext.junit.runners.AndroidJUnit4
import com.juiced.payments.net.JuicedApi
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference
import javax.net.ssl.HttpsURLConnection

@RunWith(AndroidJUnit4::class)
class JuicedApiHttpsIntegrationTest {
    @Test
    fun verifiesStationIdentityOverHttpsAndSendsBearerCredential() {
        val heldCertificate = HeldCertificate.Builder()
            .addSubjectAlternativeName("localhost")
            .build()
        val serverCertificates = HandshakeCertificates.Builder()
            .heldCertificate(heldCertificate)
            .build()
        val clientCertificates = HandshakeCertificates.Builder()
            .addTrustedCertificate(heldCertificate.certificate)
            .build()
        val previousSocketFactory = HttpsURLConnection.getDefaultSSLSocketFactory()
        val previousHostnameVerifier = HttpsURLConnection.getDefaultHostnameVerifier()
        val server = MockWebServer()
        server.useHttps(serverCertificates.sslSocketFactory(), false)
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody("""{"machine_id":"android-ci-station","station_did":"DID-ANDROID-CI-001"}""")
        )
        server.start()
        try {
            HttpsURLConnection.setDefaultSSLSocketFactory(clientCertificates.sslSocketFactory())
            val api = JuicedApi("https://localhost:${server.port}", "ci-station-token")
            val completed = CountDownLatch(1)
            val response = AtomicReference<Result<JSONObject>>()
            api.verifyDevice {
                response.set(it)
                completed.countDown()
            }

            assertTrue("JUICED identity request should complete", completed.await(10, TimeUnit.SECONDS))
            val identity = response.get().getOrThrow()
            assertEquals("android-ci-station", identity.getString("machine_id"))
            assertEquals("DID-ANDROID-CI-001", identity.getString("station_did"))

            val request = server.takeRequest(5, TimeUnit.SECONDS)
            assertEquals("GET", request?.method)
            assertEquals("/api/v1/device/identity", request?.path)
            assertEquals("Bearer ci-station-token", request?.getHeader("Authorization"))
            api.close()
        } finally {
            HttpsURLConnection.setDefaultSSLSocketFactory(previousSocketFactory)
            HttpsURLConnection.setDefaultHostnameVerifier(previousHostnameVerifier)
            server.shutdown()
        }
    }

    @Test
    fun retrievesRentalStatusAndSurfacesUnauthorizedResponse() {
        val certificate = HeldCertificate.Builder()
            .addSubjectAlternativeName("localhost")
            .build()
        val serverCertificates = HandshakeCertificates.Builder()
            .heldCertificate(certificate)
            .build()
        val clientCertificates = HandshakeCertificates.Builder()
            .addTrustedCertificate(certificate.certificate)
            .build()
        val previousSocketFactory = HttpsURLConnection.getDefaultSSLSocketFactory()
        val server = MockWebServer()
        server.useHttps(serverCertificates.sslSocketFactory(), false)
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody("""{"id":"rental-ci-000001","machine_id":"android-ci-station","status":"awaiting_payment","payment_status":"pending"}""")
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(401)
                .setHeader("Content-Type", "application/json")
                .setBody("""{"detail":"Unauthorized"}""")
        )
        server.start()
        val api = JuicedApi("https://localhost:${server.port}", "ci-station-token")
        try {
            HttpsURLConnection.setDefaultSSLSocketFactory(clientCertificates.sslSocketFactory())

            val statusLatch = CountDownLatch(1)
            val statusResult = AtomicReference<Result<JSONObject>>()
            api.getRentalStatus("rental-ci-000001") {
                statusResult.set(it)
                statusLatch.countDown()
            }
            assertTrue("Rental status request should complete", statusLatch.await(10, TimeUnit.SECONDS))
            assertEquals("awaiting_payment", statusResult.get().getOrThrow().getString("status"))

            val statusRequest = server.takeRequest(5, TimeUnit.SECONDS)
            assertEquals("GET", statusRequest?.method)
            assertEquals("/api/v1/rentals/rental-ci-000001", statusRequest?.path)
            assertEquals("Bearer ci-station-token", statusRequest?.getHeader("Authorization"))

            val deniedLatch = CountDownLatch(1)
            val deniedResult = AtomicReference<Result<JSONObject>>()
            api.verifyDevice {
                deniedResult.set(it)
                deniedLatch.countDown()
            }
            assertTrue("Unauthorized response should complete", deniedLatch.await(10, TimeUnit.SECONDS))
            val error = deniedResult.get().exceptionOrNull()
            assertTrue("401 should be surfaced as JuicedApiException", error is com.juiced.payments.net.JuicedApiException)
            assertEquals(401, (error as com.juiced.payments.net.JuicedApiException).statusCode)
            assertEquals("Unauthorized", error.message)

            val deniedRequest = server.takeRequest(5, TimeUnit.SECONDS)
            assertEquals("/api/v1/device/identity", deniedRequest?.path)
            assertEquals("Bearer ci-station-token", deniedRequest?.getHeader("Authorization"))
        } finally {
            api.close()
            HttpsURLConnection.setDefaultSSLSocketFactory(previousSocketFactory)
            server.shutdown()
        }
    }

    @Test
    fun requestsSandboxTerminalAndRentalPaymentEndpointsWithoutCreatingLiveCharges() {
        val certificate = HeldCertificate.Builder()
            .addSubjectAlternativeName("localhost")
            .build()
        val serverCertificates = HandshakeCertificates.Builder()
            .heldCertificate(certificate)
            .build()
        val clientCertificates = HandshakeCertificates.Builder()
            .addTrustedCertificate(certificate.certificate)
            .build()
        val previousSocketFactory = HttpsURLConnection.getDefaultSSLSocketFactory()
        val server = MockWebServer()
        server.useHttps(serverCertificates.sslSocketFactory(), false)
        repeat(2) {
            server.enqueue(
                MockResponse()
                    .setResponseCode(503)
                    .setHeader("Content-Type", "application/json")
                    .setBody("""{"detail":"JUICED sandbox requires a Stripe test secret key (sk_test_...). Live keys are blocked."}""")
            )
        }
        server.start()
        val api = JuicedApi("https://localhost:${server.port}", "ci-station-token")
        try {
            HttpsURLConnection.setDefaultSSLSocketFactory(clientCertificates.sslSocketFactory())

            val tokenLatch = CountDownLatch(1)
            val tokenResult = AtomicReference<Result<String>>()
            api.connectionToken {
                tokenResult.set(it)
                tokenLatch.countDown()
            }
            assertTrue("Terminal token request should complete", tokenLatch.await(10, TimeUnit.SECONDS))
            val tokenError = tokenResult.get().exceptionOrNull()
            assertTrue(tokenError is com.juiced.payments.net.JuicedApiException)
            assertEquals(503, (tokenError as com.juiced.payments.net.JuicedApiException).statusCode)
            assertTrue(tokenError.message!!.contains("Live keys are blocked"))

            val tokenRequest = server.takeRequest(5, TimeUnit.SECONDS)
            assertEquals("POST", tokenRequest?.method)
            assertEquals("/api/v1/terminal/connection-token", tokenRequest?.path)
            assertEquals("Bearer ci-station-token", tokenRequest?.getHeader("Authorization"))

            val paymentLatch = CountDownLatch(1)
            val paymentResult = AtomicReference<Result<JSONObject>>()
            api.createPaymentIntent("rental-ci-000001") {
                paymentResult.set(it)
                paymentLatch.countDown()
            }
            assertTrue("Rental PaymentIntent request should complete", paymentLatch.await(10, TimeUnit.SECONDS))
            val paymentError = paymentResult.get().exceptionOrNull()
            assertTrue(paymentError is com.juiced.payments.net.JuicedApiException)
            assertEquals(503, (paymentError as com.juiced.payments.net.JuicedApiException).statusCode)

            val paymentRequest = server.takeRequest(5, TimeUnit.SECONDS)
            assertEquals("POST", paymentRequest?.method)
            assertEquals("/api/v1/rentals/rental-ci-000001/payment-intent", paymentRequest?.path)
            assertEquals("Bearer ci-station-token", paymentRequest?.getHeader("Authorization"))
        } finally {
            api.close()
            HttpsURLConnection.setDefaultSSLSocketFactory(previousSocketFactory)
            server.shutdown()
        }
    }

    @Test
    fun rejectsNonHttpsApiEndpointBeforeSendingCredentials() {
        val error = runCatching { JuicedApi("http://localhost:8080", "ci-station-token") }.exceptionOrNull()
        assertTrue("HTTP endpoint must be rejected", error is IllegalArgumentException)
    }

    @Test
    fun rejectsApiTargetsThatAreNotPlainHttpsOrigins() {
        val invalidTargets = listOf(
            "juiced-api-5pii.onrender.com",
            "https://",
            "https://user:password@localhost:8443",
            "https://localhost:8443/api",
            "https://localhost:8443?target=other",
            "https://localhost:8443/#fragment"
        )
        invalidTargets.forEach { target ->
            val error = runCatching { JuicedApi(target, "ci-station-token") }.exceptionOrNull()
            assertTrue("Unsafe API target must be rejected: $target", error is IllegalArgumentException)
        }
    }
}
