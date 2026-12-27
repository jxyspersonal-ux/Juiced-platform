package com.juiced.payments

import android.os.Looper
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
    fun rejectsNonHttpsApiEndpointBeforeSendingCredentials() {
        val error = runCatching { JuicedApi("http://localhost:8080", "ci-station-token") }.exceptionOrNull()
        assertTrue("HTTP endpoint must be rejected", error is IllegalArgumentException)
    }
}
