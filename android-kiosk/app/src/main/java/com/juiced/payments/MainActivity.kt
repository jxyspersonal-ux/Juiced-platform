package com.juiced.payments

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.bluetooth.BluetoothManager
import android.content.Context
import android.content.SharedPreferences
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
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.ArrayAdapter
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
import java.util.UUID

/** Sandbox-first payment companion. No release actuator is exposed in this application. */
class MainActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var apiTargetLabel: TextView
    private lateinit var apiUrl: EditText
    private lateinit var deviceToken: EditText
    private lateinit var locationId: EditText
    private lateinit var rentalId: EditText
    private lateinit var stationDid: EditText
    private lateinit var customerPlanSelector: Spinner
    private lateinit var customerRentalButton: Button
    private val customerPlanIds = mutableListOf<String>()
    private val checkoutPrefs by lazy { getSharedPreferences("juiced_customer_checkout", MODE_PRIVATE) }
    // Durable-write boundary for the checkout identity. Instrumentation replaces this
    // to prove that a failed disk write sends no rental request.
    internal var commitCheckoutIdentity: (SharedPreferences.Editor) -> Boolean = { it.commit() }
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
            text = "LOAD CUSTOMER RENTAL PRICES"
            setOnClickListener {
                val api = juicedApi
                if (api == null) {
                    show("Verify station identity before loading the customer price catalog.")
                    return@setOnClickListener
                }
                customerRentalButton.isEnabled = false
                show("Loading the current JUICED customer rental plans…")
                api.getRentalPlans { result ->
                    show(result.fold(
                        { response ->
                            val plans = response.optJSONArray("plans")
                            if (plans == null) "Price catalog response is missing plans."
                            else {
                                val labels = mutableListOf<String>()
                                customerPlanIds.clear()
                                for (i in 0 until plans.length()) {
                                    val plan = plans.optJSONObject(i) ?: continue
                                    val planId = plan.optString("plan_id")
                                    val label = plan.optString("label")
                                    val amount = plan.optInt("amount_minor", -1)
                                    val minutes = plan.optInt("duration_minutes", -1)
                                    if (planId.isBlank() || amount < 0 || minutes <= 0 || planId == "all_day") continue
                                    customerPlanIds.add(planId)
                                    val duration = if (minutes == 1440) "24 hours" else "$minutes minutes"
                                    labels.add("$label · $${amount / 100}.${String.format("%02d", amount % 100)} · $duration")
                                }
                                customerPlanSelector.adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_item, labels).also {
                                    it.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
                                }
                                val savedPlanId = checkoutPrefs.getString("plan_id", null)
                                val savedPlanIndex = customerPlanIds.indexOf(savedPlanId)
                                if (savedPlanIndex >= 0) customerPlanSelector.setSelection(savedPlanIndex)
                                val savedRentalId = checkoutPrefs.getString("rental_id", null)
                                val checkoutState = checkoutPrefs.getString("checkout_state", null)
                                val paymentPending = checkoutState == "payment_pending"
                                val createRecoveryIncomplete = checkoutState == "creating" &&
                                    (savedPlanId.isNullOrBlank() ||
                                     checkoutPrefs.getString("request_rental_id", null).isNullOrBlank() ||
                                     checkoutPrefs.getString("idempotency_key", null).isNullOrBlank())
                                if (paymentPending || createRecoveryIncomplete) {
                                    if (!savedRentalId.isNullOrBlank()) rentalId.setText(savedRentalId)
                                    customerRentalButton.isEnabled = false
                                    customerPlanSelector.isEnabled = false
                                } else {
                                    customerRentalButton.isEnabled = labels.isNotEmpty()
                                    customerPlanSelector.isEnabled = true
                                }
                                if (labels.isEmpty()) "The server returned no usable rental plans."
                                else if (paymentPending && !savedRentalId.isNullOrBlank()) "Existing rental $savedRentalId is awaiting payment or reconciliation. Use the payment and status controls; a second rental is blocked."
                                else if (paymentPending) "A previous checkout is pending but its rental ID is unavailable. New rentals remain blocked; contact the operator for reconciliation."
                                else if (createRecoveryIncomplete) "A previous create attempt has incomplete idempotency data. New rentals remain blocked; contact the operator for reconciliation."
                                else "Loaded ${labels.size} server-priced plans. Select one and create a customer rental."
                            }
                        },
                        { error -> "Unable to load customer prices: " + error.message }
                    ))
                }
            }
        })

        customerPlanSelector = Spinner(this)
        content.addView(customerPlanSelector, LinearLayout.LayoutParams(-1, 54).apply { bottomMargin = 8 })
        customerRentalButton = Button(this).apply {
            isEnabled = false
            text = "CREATE CUSTOMER RENTAL"
            setOnClickListener {
                val api = juicedApi
                if (api == null) {
                    show("Verify this station's HTTPS identity before creating a rental.")
                    return@setOnClickListener
                }
                val planId = customerPlanIds.getOrNull(customerPlanSelector.selectedItemPosition)
                if (planId == null) {
                    show("Load the current rental catalog and select a plan first.")
                    return@setOnClickListener
                }
                val prefs = checkoutPrefs
                val savedPlan = prefs.getString("plan_id", null)
                val savedKey = prefs.getString("idempotency_key", null)
                val savedRequestRentalId = prefs.getString("request_rental_id", null)
                val checkoutState = prefs.getString("checkout_state", null)
                if (checkoutState == "payment_pending") {
                    show("An existing rental is awaiting payment or reconciliation. Check or retry that rental before starting another.")
                    return@setOnClickListener
                }
                if (checkoutState == "creating" &&
                    (savedPlan.isNullOrBlank() || savedKey.isNullOrBlank() || savedRequestRentalId.isNullOrBlank())) {
                    show("Previous checkout recovery data is incomplete. New rental creation is blocked; contact the operator for reconciliation.")
                    return@setOnClickListener
                }
                if (savedKey != null && savedPlan != planId) {
                    show("A previous checkout is awaiting confirmation. Select its original plan and retry it before starting another rental.")
                    return@setOnClickListener
                }
                val requestKey = savedKey ?: UUID.randomUUID().toString()
                val requestRentalId = savedRequestRentalId ?: UUID.randomUUID().toString().replace("-", "")
                // Keep the client request ID separate from the backend rental ID.
                // Persist both idempotency inputs before the request so an ambiguous
                // timeout or process restart can replay the exact same create operation.
                // This identity is the idempotency boundary. It must be on
                // durable storage before the first network byte is sent; an
                // asynchronous apply() could be lost if Android kills the process.
                val identitySaved = commitCheckoutIdentity(
                    prefs.edit()
                        .putString("plan_id", planId)
                        .putString("idempotency_key", requestKey)
                        .putString("request_rental_id", requestRentalId)
                        .putString("checkout_state", "creating")
                )
                if (!identitySaved) {
                    show("Checkout could not be saved safely on this device. No rental request was sent. Contact the operator before retrying.")
                    return@setOnClickListener
                }
                customerRentalButton.isEnabled = false
                customerPlanSelector.isEnabled = false
                show("Creating or safely recovering the same customer rental…")
                api.createCustomerRental(requestRentalId, planId, requestKey, null) { result ->
                    result.fold(
                        onSuccess = { rental ->
                            val confirmedRentalId = rental.optString("rental_id").ifBlank { rental.optString("id").ifBlank { requestRentalId } }
                            prefs.edit()
                                .putString("rental_id", confirmedRentalId)
                                .putString("checkout_state", "payment_pending")
                                .apply()
                            rentalId.setText(confirmedRentalId)
                            customerRentalButton.isEnabled = false
                            customerPlanSelector.isEnabled = false
                            val amount = rental.optInt("amount_minor", -1)
                            show("Rental confirmed: $confirmedRentalId · ${amount / 100}.${String.format("%02d", amount % 100)}. Payment is still pending. Complete payment or check status before starting another rental.")
                        },
                        onFailure = { error ->
                            customerRentalButton.isEnabled = true
                            customerPlanSelector.isEnabled = true
                            prefs.edit().putString("checkout_state", "creating").apply()
                            show("Rental request not confirmed: ${error.message}. Retry the same plan; JUICED will reuse the saved idempotency key.")
                        }
                    )
                }
            }
        }
        content.addView(customerRentalButton)
        content.addView(Button(this).apply {
            text = "RUN READ-ONLY TS58 SERIAL DIAGNOSTIC"
            setOnClickListener {
                // This button is deliberately local-only. It never reads credentials,
                // constructs an API client, or attempts an authenticated request.
                val report = Ts58SerialDiagnostics.collect(this@MainActivity)
                show(
                    "LOCAL READ-ONLY TS58 DIAGNOSTIC (not uploaded)\n" +
                    "No payment-device token is needed for this check.\n" +
                    "No serial port was opened and no bytes were sent.\n\n" +
                    report.toString(2)
                )
            }
        })
        content.addView(Button(this).apply {
            text = "CHECK UART READ-ONLY ACCESS (SUPPLIER SERVICE MUST BE STOPPED)"
            setOnClickListener {
                AlertDialog.Builder(this@MainActivity)
                    .setTitle("Confirm supplier service is stopped")
                    .setMessage(
                        "This check opens and immediately closes /dev/ttyS7 and /dev/ttyS1 " +
                        "in read-only mode. It sends and receives no bytes and does not configure the UART. " +
                        "Do not continue unless the supplier controller/service has been safely stopped. " +
                        "An open result does not prove the port is unused or identify the connected controller."
                    )
                    .setNegativeButton("CANCEL", null)
                    .setPositiveButton("I CONFIRM — RUN CHECK") { _, _ ->
                        val primary = Ts58ReadOnlyAccessProbe.probe("/dev/ttyS7")
                        val secondary = Ts58ReadOnlyAccessProbe.probe("/dev/ttyS1")
                        show(
                            "READ-ONLY UART ACCESS CHECK\n" +
                            "No bytes were read or written.\n" +
                            "No UART settings were changed.\n\n" +
                            "${primary.path}: ${if (primary.opened) "OPEN SUCCEEDED" else "OPEN FAILED"}\n" +
                            "${primary.detail}\n\n" +
                            "${secondary.path}: ${if (secondary.opened) "OPEN SUCCEEDED" else "OPEN FAILED"}\n" +
                            "${secondary.detail}\n\n" +
                            "This checks OS open permission only; it does not prove the UART is unused or communicating."
                        )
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
        checkoutPrefs.getString("rental_id", null)?.let { rentalId.setText(it) }
        content.addView(TextView(this).apply {
            text = "Payment confirmation is not a battery-release command."
            textSize = 13f
            setTextColor(0xFFFFD166.toInt())
            gravity = Gravity.CENTER
            setPadding(8, 8, 8, 12)
        }, LinearLayout.LayoutParams(-1, -2))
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
                if (id.isBlank()) show("Enter the existing rental ID first.") else checkExistingRentalStatus(id)
            }
        })
        content.addView(Button(this).apply {
            text = "DISCONNECT READER"
            setOnClickListener { controller?.disconnect() ?: show("No Terminal session initialized.") }
        })
        setContentView(ScrollView(this).apply { addView(content) })
    }

    private fun clearCheckoutIfResolved(resolvedRentalId: String, status: String) {
        if (status !in setOf("active", "returned", "expired", "cancelled")) return
        if (checkoutPrefs.getString("rental_id", null) != resolvedRentalId) return
        checkoutPrefs.edit().clear().apply()
        if (::customerRentalButton.isInitialized) customerRentalButton.isEnabled = customerPlanIds.isNotEmpty()
        if (::customerPlanSelector.isInitialized) customerPlanSelector.isEnabled = true
    }

    private fun checkExistingRentalStatus(id: String) {
        val api = juicedApi
        if (api == null) {
            show("Verify this station's HTTPS identity before checking rental status.")
            return
        }
        show("Checking the authoritative JUICED rental status…")
        api.getRentalStatus(id) { result ->
            result.fold(
                onSuccess = { rental ->
                    val status = rental.optString("status")
                    when (status) {
                        "active" -> {
                            clearCheckoutIfResolved(id, status)
                            show("Rental is ACTIVE. JUICED confirmed payment and battery dispense.")
                        }
                        "returned", "expired", "cancelled" -> {
                            clearCheckoutIfResolved(id, status)
                            show("JUICED confirmed the rental is closed ($status).")
                        }
                        "awaiting_payment" -> show("Payment remains unresolved. Retry payment for this rental; new rental creation stays blocked.")
                        "paid_waiting_for_dispense", "dispense_exception", "dispense_request_uncertain", "dispensed_waiting_for_payment" ->
                            show("Payment or battery dispense requires reconciliation. Keep this checkout saved; do not create another rental.")
                        else -> show("Rental status '$status' is not terminal. Checkout identity remains saved.")
                    }
                },
                onFailure = { error ->
                    show("Could not verify the existing rental status: ${error.message}. Checkout identity remains saved.")
                }
            )
        }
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
                            controller = JuicedTerminalController(applicationContext, api, location, ::show) { resolvedRentalId, resolvedStatus ->
                                clearCheckoutIfResolved(resolvedRentalId, resolvedStatus)
                            }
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
            android.net.Uri.parse(apiUrl.text.toString().trim()).host?.takeIf { it.isNotBlank() }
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
            append("Sandbox-only workflow. Payment confirmation is not a battery-release command.\n")
            if (recoveredCommandCount > 0) append("SAFETY HOLD: $recoveredCommandCount interrupted command(s) require physical reconciliation; they will not be replayed automatically.\n")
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
