package com.juiced.payments.net

import android.os.Handler
import android.os.Looper
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.util.concurrent.Executors

/** Minimal HTTPS-only JUICED API client. Secrets are supplied at runtime, never embedded. */
class JuicedApi(
    private val baseUrl: String,
    private val deviceToken: String
) {
    private val executor = Executors.newSingleThreadExecutor()
    private val mainHandler = Handler(Looper.getMainLooper())

    init {
        require(baseUrl.startsWith("https://")) { "JUICED API must use HTTPS" }
        require(deviceToken.isNotBlank()) { "Payment-device token is required" }
    }

    data class ApiResult(val status: Int, val body: JSONObject)

    /** Verify an operator credential without persisting it on the kiosk. */
    fun verifyAdmin(adminToken: String, callback: (Result<JSONObject>) -> Unit) {
        // Report bad input through the callback; throwing here would crash the kiosk UI.
        if (adminToken.length < 24 || adminToken.any { it.isWhitespace() || it.code !in 33..126 }) {
            mainHandler.post { callback(Result.failure(IllegalArgumentException("Administrator token is malformed"))) }
            return
        }
        request("/api/v1/admin/summary", "GET", JSONObject(), authToken = adminToken) { result ->
            callback(result.map { it.body })
        }
    }

    fun verifyDevice(callback: (Result<JSONObject>) -> Unit) {
        request("/api/v1/device/identity", "GET", JSONObject()) { result ->
            callback(result.map { it.body })
        }
    }

    fun connectionToken(callback: (Result<String>) -> Unit) = request(
        path = "/api/v1/terminal/connection-token",
        method = "POST",
        payload = JSONObject()
    ) { result ->
        callback(result.mapCatching { response ->
            response.body.optString("secret").takeIf { it.isNotBlank() }
                ?: error("JUICED did not return a Terminal connection token")
        })
    }

    /** Public catalog; the server is the sole source of rental prices and durations. */
    fun getRentalPlans(callback: (Result<JSONObject>) -> Unit) {
        request("/api/v1/rental-plans", "GET", JSONObject()) { result ->
            callback(result.map { it.body })
        }
    }

    /** Create a rental using a server-defined plan; clients cannot submit a price. */
    fun createCustomerRental(
        rentalId: String,
        planId: String,
        idempotencyKey: String,
        slotNumber: Int? = null,
        callback: (Result<JSONObject>) -> Unit
    ) {
        require(rentalId.matches(Regex("[A-Za-z0-9-]{8,80}"))) { "Invalid rental ID" }
        require(planId.matches(Regex("[A-Za-z0-9_-]{3,40}"))) { "Invalid rental plan ID" }
        require(idempotencyKey.length in 8..120 && idempotencyKey.all { it.isLetterOrDigit() || it in "-_." }) { "Invalid idempotency key" }
        require(slotNumber == null || slotNumber in 1..1000) { "Invalid slot number" }
        val payload = JSONObject()
            .put("id", rentalId)
            .put("plan_id", planId)
        slotNumber?.let { payload.put("slot_number", it) }
        request("/api/v1/device/rentals", "POST", payload, extraHeaders = mapOf("Idempotency-Key" to idempotencyKey)) { result ->
            callback(result.map { it.body })
        }
    }

    fun createPaymentIntent(rentalId: String, callback: (Result<JSONObject>) -> Unit) {
        require(rentalId.matches(Regex("[A-Za-z0-9-]{8,80}"))) { "Invalid rental ID" }
        request("/api/v1/rentals/$rentalId/payment-intent", "POST", JSONObject()) { result ->
            callback(result.map { it.body })
        }
    }

    fun uploadSerialDiagnostics(stationDid: String, diagnostic: JSONObject, callback: (Result<JSONObject>) -> Unit) {
        require(stationDid.length in 2..120) { "Invalid station DID" }
        val payload = JSONObject().put("station_did", stationDid).put("diagnostic", diagnostic)
        request("/api/v1/device/hardware/serial-diagnostics", "POST", payload) { result ->
            callback(result.map { it.body })
        }
    }

    fun pollLocalHardwareCommands(stationDid: String, callback: (Result<JSONObject>) -> Unit) {
        require(stationDid.length in 2..120) { "Invalid station DID" }
        val encodedDid = URLEncoder.encode(stationDid, "UTF-8")
        request("/api/v1/device/hardware/commands?station_did=$encodedDid", "GET", JSONObject()) { result ->
            callback(result.map { it.body })
        }
    }

    fun reportHardwareEvent(event: JSONObject, callback: (Result<JSONObject>) -> Unit) {
        request("/api/v1/device/hardware/events", "POST", event) { result ->
            callback(result.map { it.body })
        }
    }

    fun acknowledgeLocalHardwareCommand(commandId: String, stationDid: String, callback: (Result<JSONObject>) -> Unit) {
        require(commandId.isNotBlank() && commandId.length <= 128) { "Invalid command ID" }
        require(stationDid.length in 2..120) { "Invalid station DID" }
        val encodedId = URLEncoder.encode(commandId, "UTF-8")
        val encodedDid = URLEncoder.encode(stationDid, "UTF-8")
        request(
            "/api/v1/device/hardware/commands/$encodedId/ack?station_did=$encodedDid",
            "POST",
            JSONObject()
        ) { result -> callback(result.map { it.body }) }
    }

    fun getHardwareReconciliationQueue(adminToken: String, callback: (Result<org.json.JSONArray>) -> Unit) {
        require(adminToken.length >= 24) { "A valid admin token is required" }
        request("/api/v1/admin/hardware/reconciliation-queue", "GET", JSONObject(), authToken = adminToken) { result ->
            callback(result.mapCatching { response ->
                response.body.optJSONArray("items")
                    ?: error("JUICED reconciliation queue response is missing items")
            })
        }
    }

    fun reconcileUncertainHardwareCommand(
        adminToken: String,
        commandId: String,
        stationDid: String,
        eventId: String,
        decision: String,
        evidenceReference: String,
        slotNumber: Int?,
        batteryId: String?,
        notes: String?,
        callback: (Result<JSONObject>) -> Unit
    ) {
        require(adminToken.length >= 24) { "A valid admin token is required" }
        require(commandId.isNotBlank() && commandId.length <= 80) { "Invalid command ID" }
        require(stationDid.length in 2..120) { "Invalid station DID" }
        require(eventId.length in 8..120) { "Invalid reconciliation event ID" }
        require(decision in setOf("confirm_dispense", "confirm_no_dispense")) { "Invalid reconciliation decision" }
        require(evidenceReference.length in 3..160) { "A recorded inspection reference is required" }
        val payload = JSONObject()
            .put("station_did", stationDid)
            .put("event_id", eventId)
            .put("decision", decision)
            .put("evidence_type", "manual_inspection")
            .put("evidence_reference", evidenceReference)
        slotNumber?.let { payload.put("slot_number", it) }
        batteryId?.let { payload.put("battery_id", it) }
        notes?.let { payload.put("notes", it) }
        val encodedId = URLEncoder.encode(commandId, "UTF-8")
        request(
            "/api/v1/admin/hardware/commands/$encodedId/reconcile",
            "POST",
            payload,
            authToken = adminToken
        ) { result -> callback(result.map { it.body }) }
    }

    fun getRentalStatus(rentalId: String, callback: (Result<JSONObject>) -> Unit) {
        require(rentalId.matches(Regex("[A-Za-z0-9-]{8,80}"))) { "Invalid rental ID" }
        request("/api/v1/rentals/$rentalId", "GET", JSONObject()) { result ->
            callback(result.map { it.body })
        }
    }

    private fun request(
        path: String,
        method: String,
        payload: JSONObject,
        authToken: String = deviceToken,
        extraHeaders: Map<String, String> = emptyMap(),
        callback: (Result<ApiResult>) -> Unit
    ) {
        executor.execute {
            val result = runCatching {
                val connection = URL(baseUrl.trimEnd('/') + path).openConnection() as HttpURLConnection
                try {
                    connection.requestMethod = method
                    connection.connectTimeout = 10_000
                    connection.readTimeout = 15_000
                    connection.setRequestProperty("Authorization", "Bearer $authToken")
                    connection.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                    connection.setRequestProperty("Accept", "application/json")
                    extraHeaders.forEach { (name, value) -> connection.setRequestProperty(name, value) }
                    connection.doOutput = method != "GET"
                    if (connection.doOutput) {
                        connection.outputStream.use { it.write(payload.toString().toByteArray(Charsets.UTF_8)) }
                    }
                    val status = connection.responseCode
                    val stream = if (status in 200..299) connection.inputStream else connection.errorStream
                    val text = stream?.use { input -> BufferedReader(InputStreamReader(input)).readText() }.orEmpty()
                    val body = if (text.isBlank()) JSONObject() else JSONObject(text)
                    if (status !in 200..299) {
                        val nested = body.optJSONObject("error")
                        val message = nested?.optString("message")?.takeIf { it.isNotBlank() && it != "null" }
                            ?: body.optString("detail").takeIf { it.isNotBlank() && it != "null" }
                            ?: body.optString("error").takeIf { it.isNotBlank() && it != "null" }
                            ?: "JUICED API request failed ($status)"
                        throw JuicedApiException(status, message)
                    }
                    ApiResult(status, body)
                } finally {
                    connection.disconnect()
                }
            }
            mainHandler.post { callback(result) }
        }
    }

    /** Keep this client alive for the process lifetime: Terminal retains its token provider. */
    fun close() { executor.shutdownNow() }
}

class JuicedApiException(val statusCode: Int, message: String) : Exception(message)
