package com.juiced.payments

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.bluetooth.BluetoothManager
import android.content.Context
import android.content.pm.PackageManager
import android.location.LocationManager
import android.os.Build
import android.os.Bundle
import android.text.Editable
import android.text.TextWatcher
import android.view.Gravity
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.ScrollView
import android.widget.TextView
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import com.juiced.payments.hardware.Ts58SerialDiagnostics
import com.juiced.payments.hardware.Ts58ReadOnlyAccessProbe
import com.juiced.payments.hardware.StationCommandJournal
import com.juiced.payments.hardware.StationEventOutbox
import com.juiced.payments.hardware.StationEventDelivery
import com.juiced.payments.net.JuicedApi
import com.juiced.payments.security.DeviceCredentialStore
import com.juiced.payments.stripe.JuicedTerminalController

/** Sandbox-first payment companion. No release actuator is exposed in this application. */
class MainActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var apiTargetLabel: TextView
    private lateinit var apiUrl: EditText
    private lateinit var deviceToken: EditText
    private lateinit var locationId: EditText
    private lateinit var rentalId: EditText
    private lateinit var stationDid: EditText
    private lateinit var credentialStore: DeviceCredentialStore
    private lateinit var commandJournal: StationCommandJournal
    private lateinit var eventOutbox: StationEventOutbox
    private var recoveredCommandCount = 0
    private var commandRecoveryError: String? = null
    private var juicedApi: JuicedApi? = null
    private var controller: JuicedTerminalController? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        credentialStore = DeviceCredentialStore(this)
        commandJournal = StationCommandJournal(this)
        eventOutbox = StationEventOutbox(this)
        runCatching { commandJournal.recoverInterruptedExecutions().size }
            .onSuccess { recoveredCommandCount = it }
            .onFailure { commandRecoveryError = it.message ?: "Unknown journal recovery error" }
        render()
        refreshPermissionState()
    }

    private fun render() {
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(28, 22, 28, 22)
            setBackgroundColor(0xFF101510.toInt())
        }
        fun field(hintText: String, secret: Boolean = false) = EditText(this).apply {
            hint = hintText
            textSize = 15f
            setSingleLine(true)
            setTextColor(0xFFFFFFFF.toInt())
            setHintTextColor(0xFF9AA69A.toInt())
            setBackgroundColor(0xFF263026.toInt())
            setPadding(14, 8, 14, 8)
            if (secret) inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
            content.addView(this, LinearLayout.LayoutParams(-1, 54).apply { bottomMargin = 8 })
        }
        val title = TextView(this).apply {
            text = "JUICED TS58 DIAGNOSTICS"
            textSize = 25f
            setTextColor(0xFF7CFF00.toInt())
            gravity = Gravity.CENTER
        }
        val buildLabel = TextView(this).apply {
            text = "DIAGNOSTIC BUILD · 0.1.1-diagnostic"
            textSize = 13f
            setTextColor(0xFFB7D6B7.toInt())
            gravity = Gravity.CENTER
        }
        status = TextView(this).apply {
            textSize = 15f
            setTextColor(0xFFFFFFFF.toInt())
            gravity = Gravity.CENTER
            setPadding(0, 14, 0, 14)
        }
        content.addView(title, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = 4 })
        content.addView(buildLabel, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = 4 })
        apiTargetLabel = TextView(this).apply {
            textSize = 12f
            setTextColor(0xFFFFD166.toInt())
            gravity = Gravity.CENTER
            setPadding(0, 2, 0, 8)
        }
        content.addView(apiTargetLabel, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = 6 })
        content.addView(status, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = 10 })
        content.addView(Button(this).apply {
            text = "RETRY QUEUED HARDWARE EVENTS"
            setOnClickListener {
                val api = juicedApi
                if (api == null) {
                    show("Verify this station's HTTPS identity before delivering queued events.")
                    return@setOnClickListener
                }
                val pending = runCatching { eventOutbox.pending() }.getOrElse {
                    show("CRITICAL EVENT OUTBOX HOLD: ${it.message}")
                    return@setOnClickListener
                }
                if (pending.isEmpty()) {
                    show("No queued hardware events.")
                    return@setOnClickListener
                }
                show("Retrying event ${pending.first().eventId}; its original event ID and payload are retained.")
                StationEventDelivery(eventOutbox, api).deliverNext { result ->
                    show(result.fold(
                        { "Event delivery acknowledged. Remaining queued: ${runCatching { eventOutbox.pending().size }.getOrDefault(-1)}" },
                        { "Event remains safely queued for retry: ${it.message}" }
                    ))
                }
            }
        })
        apiUrl = field("JUICED HTTPS API URL").apply {
            setText(BuildConfig.JUICED_API_BASE_URL)
            addTextChangedListener(object : TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
                override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = updateApiTargetLabel()
                override fun afterTextChanged(s: Editable?) = Unit
            })
        }
        updateApiTargetLabel()
        deviceToken = field("Station-specific bearer token", true)
        credentialStore.load()?.let { deviceToken.setText(it) }
        stationDid = field("TS58 station DID / device ID")
        content.addView(Button(this).apply {
            text = "VERIFY JUICED STATION CONNECTION"
            setOnClickListener { verifyStationConnection() }
        })
        content.addView(Button(this).apply {
            text = "RUN READ-ONLY TS58 SERIAL DIAGNOSTIC"
            setOnClickListener {
                // This button is deliberately local-only. It never reads credentials,
                // constructs an API client, or attempts an authenticated request.
                val report = Ts58SerialDiagnostics.collect(this@MainActivity)
                show(
                    "LOCAL READ-ONLY TS58 DIAGNOSTIC (not uploaded)\\n" +
                    "No payment-device token is needed for this check.\\n" +
                    "No serial port was opened and no bytes were sent.\\n\\n" +
                    report.toString(2)
                )
            }
        })
        content.addView(Button(this).apply {
            text = "CHECK ONE SUPPLIER-APPROVED UART (OPEN/CLOSE ONLY)"
            setOnClickListener {
                val approvalReference = EditText(this@MainActivity).apply {
                    hint = "Supplier approval / service ticket reference"
                    setSingleLine(true)
                    setTextColor(0xFF000000.toInt())
                }
                val portChoice = RadioGroup(this@MainActivity).apply {
                    orientation = RadioGroup.VERTICAL
                }
                val ttyS7 = RadioButton(this@MainActivity).apply { text = "/dev/ttyS7 (vendor-observed candidate)" }
                val ttyS1 = RadioButton(this@MainActivity).apply { text = "/dev/ttyS1 (unverified candidate)" }
                portChoice.addView(ttyS7)
                portChoice.addView(ttyS1)
                ttyS7.isChecked = true
                val form = LinearLayout(this@MainActivity).apply {
                    orientation = LinearLayout.VERTICAL
                    setPadding(32, 12, 32, 8)
                    addView(TextView(this@MainActivity).apply {
                        text = "Only proceed with a supplier approval reference for this specific candidate port and confirmation that the supplier controller service has stopped. Opening a UART can affect its driver even without reading or writing. This check opens and closes ONE port only; it does not establish controller mapping."
                        setTextColor(0xFF202020.toInt())
                    })
                    addView(approvalReference)
                    addView(portChoice)
                }
                AlertDialog.Builder(this@MainActivity)
                    .setTitle("Supplier-approved read-only access check")
                    .setView(form)
                    .setNegativeButton("CANCEL", null)
                    .setPositiveButton("I CONFIRM SERVICE STOPPED AND PORT APPROVED") { _, _ ->
                        val selectedPort = if (ttyS1.isChecked) "/dev/ttyS1" else "/dev/ttyS7"
                        val authorization = runCatching {
                            com.juiced.payments.hardware.Ts58ProbeAuthorization(
                                supplierApprovalReference = approvalReference.text.toString(),
                                supplierServiceStoppedConfirmed = true,
                                approvedPortPath = selectedPort
                            )
                        }
                        if (authorization.isFailure) {
                            show("UART access check blocked: ${authorization.exceptionOrNull()?.message}")
                        } else {
                            val result = Ts58ReadOnlyAccessProbe.probe(selectedPort, authorization.getOrThrow())
                            show(
                                "SUPPLIER-APPROVED READ-ONLY UART ACCESS CHECK\\n" +
                                "Approval reference: ${approvalReference.text}\\n" +
                                "Selected port: ${result.path}\\n" +
                                "No bytes were read or written; no UART settings were changed.\\n\\n" +
                                "${if (result.opened) "OPEN SUCCEEDED" else "OPEN FAILED"}\\n" +
                                "${result.detail}\\n\\n" +
                                "An open result proves OS open permission only. It does not prove controller mapping, protocol compatibility, or safe physical operation."
                            )
                        }
                    }
                    .show()
            }
        })
        content.addView(Button(this).apply {
            text = "UPLOAD DIAGNOSTIC (REQUIRES STATION TOKEN)"
            setOnClickListener {
                val did = stationDid.text.toString().trim()
                val token = deviceToken.text.toString().trim()
                if (token.isBlank() || did.isBlank()) {
                    show("Station DID and station-specific token are required only for upload.")
                    return@setOnClickListener
                }
                val report = Ts58SerialDiagnostics.collect(this@MainActivity)
                val api = runCatching { JuicedApi(apiUrl.text.toString().trim(), token) }.getOrElse {
                    show("API configuration error: ${it.message}")
                    return@setOnClickListener
                }
                api.uploadSerialDiagnostics(did, report) { result ->
                    show(result.fold(
                        { "Read-only diagnostic uploaded successfully." },
                        { "Diagnostic upload failed: ${it.message}" }
                    ))
                    api.close()
                }
            }
        })
        content.addView(Button(this).apply {
            text = "CLEAR SAVED STATION CREDENTIAL"
            setOnClickListener {
                if (controller != null) show("Disconnect and restart the app before clearing the active station credential.")
                else {
                    credentialStore.clear()
                    deviceToken.text.clear()
                    show("Saved station credential cleared from this device.")
                }
            }
        })
        locationId = field("Stripe TEST Terminal Location ID (tml_…)")
        rentalId = field("Existing JUICED rental ID")
        content.addView(Button(this).apply {
            text = "ENABLE LOCATION PERMISSION"
            setOnClickListener { requestReaderPermission() }
        })
        content.addView(Button(this).apply {
            text = "INITIALIZE STRIPE TERMINAL"
            setOnClickListener { initializeTerminal() }
        })
        content.addView(Button(this).apply {
            text = "FIND SIMULATED READER"
            setOnClickListener { controller?.discoverSimulatedReader() ?: show("Initialize Stripe Terminal first.") }
        })
        content.addView(Button(this).apply {
            text = "FIND PHYSICAL READER M2"
            setOnClickListener { controller?.discoverBluetoothReader() ?: show("Initialize Stripe Terminal first.") }
        })
        content.addView(Button(this).apply {
            text = "RUN SANDBOX RENTAL PAYMENT"
            setOnClickListener {
                val id = rentalId.text.toString().trim()
                if (id.isBlank()) show("Enter an existing rental ID first.") else controller?.payRental(id) ?: show("Initialize Stripe Terminal first.")
            }
        })
        content.addView(Button(this).apply {
            text = "CHECK EXISTING RENTAL STATUS"
            setOnClickListener {
                val id = rentalId.text.toString().trim()
                if (id.isBlank()) show("Enter the existing rental ID first.") else controller?.refreshRentalStatus(id) ?: show("Initialize Stripe Terminal first.")
            }
        })
        content.addView(Button(this).apply {
            text = "DISCONNECT READER"
            setOnClickListener { controller?.disconnect() ?: show("No Terminal session initialized.") }
        })
        setContentView(ScrollView(this).apply { addView(content) })
    }

    private fun verifyStationConnection() {
        val base = apiUrl.text.toString().trim()
        val token = deviceToken.text.toString().trim()
        if (token.isBlank()) {
            show("Enter this machine's station-specific credential first.")
            return
        }
        val api = runCatching { JuicedApi(base, token) }.getOrElse {
            show("API configuration error: ${it.message}")
            return
        }
        show("Connecting securely to JUICED and verifying station identity…")
        api.verifyDevice { result ->
            result.fold(
                onSuccess = { identity ->
                    val verifiedDid = identity.optString("station_did")
                    val enteredDid = stationDid.text.toString().trim()
                    if (verifiedDid.isBlank() || (enteredDid.isNotBlank() && enteredDid != verifiedDid)) {
                        api.close()
                        show("Station identity mismatch. Check the station DID before continuing.")
                    } else {
                        runCatching {
                            credentialStore.save(token)
                            if (juicedApi !== api) juicedApi?.close()
                            juicedApi = api
                            if (enteredDid.isBlank()) stationDid.setText(verifiedDid)
                            show("HTTPS connection successful. Station verified: ${identity.optString("machine_id")} · ${verifiedDid}")
                        }.onFailure {
                            api.close()
                            show("Secure credential storage failed: ${it.message}")
                        }
                    }
                },
                onFailure = {
                    api.close()
                    show("JUICED station verification failed: ${it.message}")
                }
            )
        }
    }

    private fun initializeTerminal() {
        if (!hasLocationPermission() || !isLocationEnabled()) {
            show("Enable location permission and device location services before initializing Stripe Terminal.")
            requestReaderPermission()
            return
        }
        if (!isBluetoothEnabled()) {
            show("Enable Bluetooth before reader discovery.")
            return
        }
        val base = apiUrl.text.toString().trim()
        val token = deviceToken.text.toString().trim()
        val location = locationId.text.toString().trim()
        try {
            if (controller != null) {
                show("Stripe Terminal is already initialized. Restart the app to change the API URL or station credential.")
                return
            }
            val api = JuicedApi(base, token)
            show("Verifying this station's individual JUICED credential…")
            api.verifyDevice { result ->
                result.fold(
                    onSuccess = { identity ->
                        runCatching {
                            credentialStore.save(token)
                            juicedApi = api
                            controller = JuicedTerminalController(applicationContext, api, location, ::show)
                            controller?.initialize()
                            show("Station verified: ${identity.optString("machine_id")} · Stripe Terminal initializing.")
                        }.onFailure { error ->
                            api.close()
                            show("Secure credential storage failed: ${error.message}")
                        }
                    },
                    onFailure = { error ->
                        api.close()
                        show("Station credential rejected: ${error.message}")
                    }
                )
            }
        } catch (e: Exception) {
            show("Configuration error: ${e.message}")
        }
    }

    private fun updateApiTargetLabel() {
        if (!::apiTargetLabel.isInitialized || !::apiUrl.isInitialized) return
        val environment = BuildConfig.JUICED_API_ENVIRONMENT
        val configuredHost = runCatching {
            java.net.URI(apiUrl.text.toString().trim()).takeIf {
                it.scheme?.equals("https", ignoreCase = true) == true &&
                    !it.host.isNullOrBlank() &&
                    it.rawUserInfo == null &&
                    it.rawQuery == null &&
                    it.rawFragment == null &&
                    it.rawPath in listOf("", "/")
            }?.host?.takeIf { it.isNotBlank() }
        }.getOrNull()
        apiTargetLabel.text = if (configuredHost == null) {
            "API TARGET: $environment · NOT CONFIGURED — enter the approved HTTPS host"
        } else {
            "API TARGET: $environment · $configuredHost"
        }
    }

    private fun show(message: String) {
        runOnUiThread { status.text = message }
    }

    private fun requiredReaderLocationPermission(): String =
        if (Build.VERSION.SDK_INT <= Build.VERSION_CODES.R) Manifest.permission.ACCESS_FINE_LOCATION
        else Manifest.permission.ACCESS_COARSE_LOCATION

    private fun hasLocationPermission() = ContextCompat.checkSelfPermission(this, requiredReaderLocationPermission()) == PackageManager.PERMISSION_GRANTED

    private fun requestReaderPermission() {
        if (hasLocationPermission()) { refreshPermissionState(); return }
        ActivityCompat.requestPermissions(this, arrayOf(requiredReaderLocationPermission()), REQUEST_LOCATION)
    }

    @Deprecated("Android 10 target uses the platform permission callback")
    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == REQUEST_LOCATION) refreshPermissionState()
    }

    override fun onResume() { super.onResume(); if (::status.isInitialized) refreshPermissionState() }
    override fun onDestroy() {
        // Terminal is process-scoped and retains its ConnectionTokenProvider.
        // Cancel discovery, but do not close the API executor while Terminal may
        // still request a fresh connection token after an Activity recreation.
        controller?.close()
        super.onDestroy()
    }

    private fun refreshPermissionState() {
        if (!::status.isInitialized) return
        status.text = buildString {
            append("TS58 target · Android ${Build.VERSION.RELEASE} / API ${Build.VERSION.SDK_INT}\n")
            append("Location permission: ${if (hasLocationPermission()) "granted" else "required"}\n")
            append("Location services: ${if (isLocationEnabled()) "enabled" else "disabled"}\n")
            append("Bluetooth: ${if (isBluetoothEnabled()) "enabled" else "disabled or unavailable"}\n\n")
            append("Sandbox-only workflow. Payment confirmation is not a battery-release command.\\n")
            if (recoveredCommandCount > 0) append("SAFETY HOLD: $recoveredCommandCount interrupted command(s) require physical reconciliation; they will not be replayed automatically.\\n")
            if (commandRecoveryError != null) append("CRITICAL SAFETY HOLD: command journal recovery failed. Command processing must remain disabled. $commandRecoveryError")
        }
    }

    private fun isBluetoothEnabled(): Boolean = runCatching {
        val manager = getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager
        manager.adapter?.isEnabled == true
    }.getOrDefault(false)

    private fun isLocationEnabled(): Boolean = runCatching {
        val manager = getSystemService(Context.LOCATION_SERVICE) as LocationManager
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) manager.isLocationEnabled
        else manager.isProviderEnabled(LocationManager.GPS_PROVIDER) || manager.isProviderEnabled(LocationManager.NETWORK_PROVIDER)
    }.getOrDefault(false)

    companion object { private const val REQUEST_LOCATION = 4102 }
}
