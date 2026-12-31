package com.juiced.payments

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.os.Bundle
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import com.juiced.payments.net.JuicedApi
import com.juiced.payments.security.DeviceCredentialStore
import com.juiced.payments.stripe.JuicedTerminalController
import com.stripe.stripeterminal.Terminal
import java.util.UUID

/**
 * Customer-facing kiosk shell. It intentionally exposes no station credentials,
 * API configuration, Stripe configuration, or hardware diagnostics.
 *
 * Selecting a tier starts a server-priced rental; card payment is collected at
 * the reader, and the battery is released only after payment and the hardware gate.
 */
class CustomerKioskActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var plansContainer: LinearLayout
    private var api: JuicedApi? = null
    private var selectedPlanId: String? = null
    private var selectedAmountMinor: Int = -1
    private var verifying = false
    private var creatingRental = false
    private lateinit var rentButton: Button
    // Stable per-selection checkout identity so a double-tap or retry is one rental.
    private var checkoutRentalId: String? = null
    private var checkoutIdempotencyKey: String? = null
    private var terminalController: JuicedTerminalController? = null
    // Hand a started rental to a connected reader. Returns false when none is ready,
    // so the screen fails closed. Replaced in instrumentation to test the hand-off.
    internal var readerPaymentLauncher: (String, Int) -> Boolean = { rentalId, _ -> launchReaderPayment(rentalId) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = (
            View.SYSTEM_UI_FLAG_FULLSCREEN or
                View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
            )
        renderCustomerScreen()
    }

    override fun onStart() {
        super.onStart()
        // Also runs when an operator returns from diagnostics after provisioning.
        if (api == null && !verifying) verifyProvisionedStation()
    }

    private fun renderCustomerScreen() {
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(28, 28, 28, 24)
            setBackgroundColor(0xFF101510.toInt())
        }

        val brand = TextView(this).apply {
            text = "JUICED"
            textSize = 38f
            letterSpacing = 0.12f
            gravity = Gravity.CENTER
            setTextColor(0xFF7CFF00.toInt())
            setOnLongClickListener {
                openOperatorGate()
                true
            }
        }
        val tagline = TextView(this).apply {
            text = "POWER WHEN YOU NEED IT"
            textSize = 13f
            letterSpacing = 0.16f
            gravity = Gravity.CENTER
            setTextColor(0xFFB7D6B7.toInt())
        }
        status = TextView(this).apply {
            text = "Checking this station…"
            textSize = 16f
            gravity = Gravity.CENTER
            setTextColor(0xFFFFFFFF.toInt())
            setPadding(8, 22, 8, 22)
        }
        val heading = TextView(this).apply {
            text = "Choose your rental"
            textSize = 23f
            gravity = Gravity.CENTER
            setTextColor(0xFFFFFFFF.toInt())
            setPadding(0, 14, 0, 12)
        }
        plansContainer = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        val footer = TextView(this).apply {
            text = "CUSTOMER PREVIEW · RENTAL CHECKOUT IS NOT ENABLED"
            textSize = 11f
            gravity = Gravity.CENTER
            setTextColor(0xFF9AA69A.toInt())
            setPadding(8, 24, 8, 4)
        }

        content.addView(brand, LinearLayout.LayoutParams(-1, -2))
        content.addView(tagline, LinearLayout.LayoutParams(-1, -2))
        content.addView(status, LinearLayout.LayoutParams(-1, -2))
        content.addView(heading, LinearLayout.LayoutParams(-1, -2))
        rentButton = Button(this).apply {
            text = "Rent"
            textSize = 20f
            isAllCaps = false
            setTextColor(0xFFFFFFFF.toInt())
            setBackgroundColor(0xFF2E7D16.toInt())
            setPadding(12, 22, 12, 22)
            visibility = View.GONE
            minHeight = (72 * resources.displayMetrics.density).toInt()
            setOnClickListener { startCheckout() }
        }
        content.addView(plansContainer, LinearLayout.LayoutParams(-1, -2))
        content.addView(rentButton, LinearLayout.LayoutParams(-1, -2))
        content.addView(footer, LinearLayout.LayoutParams(-1, -2))
        setContentView(ScrollView(this).apply { addView(content) })
    }

    private fun verifyProvisionedStation() {
        if (apiBaseUrl.isBlank()) {
            status.text = "This station has not been set up yet. Please ask an attendant for assistance."
            return
        }
        val credential = runCatching { DeviceCredentialStore(this).load() }.getOrNull()
        if (credential.isNullOrBlank()) {
            status.text = "This station is not provisioned yet. Please ask an attendant for assistance."
            return
        }
        val client = runCatching { JuicedApi(apiBaseUrl, credential) }.getOrElse {
            status.text = "Station connection is unavailable. Please ask an attendant for assistance."
            return
        }
        status.text = "Verifying station security…"
        verifying = true
        client.verifyDevice { result ->
            verifying = false
            if (isDestroyed) {
                client.close()
                return@verifyDevice
            }
            result.fold(
                onSuccess = { identity ->
                    val machineId = identity.optString("machine_id")
                    val stationDid = identity.optString("station_did")
                    if (machineId.isBlank() || stationDid.isBlank()) {
                        client.close()
                        status.text = "Station identity could not be verified. Rentals are unavailable."
                    } else {
                        api?.close()
                        api = client
                        status.text = "Station verified. Select an available rental plan."
                        loadApprovedPlans()
                    }
                },
                onFailure = {
                    client.close()
                    status.text = "Station verification failed. Rentals are unavailable."
                }
            )
        }
    }

    private fun loadApprovedPlans() {
        val client = api ?: return
        status.text = "Loading current rental plans…"
        client.getRentalPlans { result ->
            if (isDestroyed) return@getRentalPlans
            result.fold(
                onSuccess = { response ->
                    val plans = response.optJSONArray("plans")
                    if (plans == null) {
                        status.text = "The rental catalog is unavailable. Please try again later."
                        return@fold
                    }
                    plansContainer.removeAllViews()
                    selectedPlanId = null
                    selectedAmountMinor = -1
                    checkoutRentalId = null
                    checkoutIdempotencyKey = null
                    rentButton.visibility = View.GONE
                    var count = 0
                    for (index in 0 until plans.length()) {
                        val plan = plans.optJSONObject(index) ?: continue
                        val planId = plan.optString("plan_id")
                        val label = plan.optString("label").ifBlank { "Rental plan" }
                        val amount = plan.optInt("amount_minor", -1)
                        val duration = plan.optInt("duration_minutes", -1)
                        // The first-release customer UI exposes only the approved
                        // 30-, 60-, and 120-minute plans; all-day remains withheld.
                        if (planId.isBlank() || amount < 0 || duration !in setOf(30, 60, 120)) continue
                        val price = "$" + (amount / 100) + "." + (amount % 100).toString().padStart(2, '0')
                        val durationLabel = when (duration) {
                            30 -> "30 minutes"
                            60 -> "1 hour"
                            else -> "2 hours"
                        }
                        val choice = Button(this)
                        choice.text = "$label\n$price · $durationLabel"
                        choice.textSize = 18f
                        choice.isAllCaps = false
                        choice.setTextColor(0xFFFFFFFF.toInt())
                        choice.setBackgroundColor(0xFF263026.toInt())
                        choice.setPadding(12, 18, 12, 18)
                        choice.setOnClickListener {
                            selectedPlanId = planId
                            selectedAmountMinor = amount
                            // A new selection is a new checkout identity.
                            checkoutRentalId = null
                            checkoutIdempotencyKey = null
                            rentButton.text = "Rent for $price"
                            rentButton.visibility = View.VISIBLE
                            rentButton.isEnabled = true
                            status.text = "$label selected. Tap Rent to begin."
                            for (childIndex in 0 until plansContainer.childCount) {
                                val option = plansContainer.getChildAt(childIndex)
                                option.isSelected = option === choice
                                option.setBackgroundColor(if (option === choice) 0xFF3F7A12.toInt() else 0xFF263026.toInt())
                            }
                        }
                        choice.minHeight = (72 * resources.displayMetrics.density).toInt()
                        plansContainer.addView(choice, LinearLayout.LayoutParams(-1, -2).apply {
                            bottomMargin = 12
                        })
                        count++
                    }
                    status.text = if (count == 0) {
                        "No approved rental plans are currently available."
                    } else {
                        "Station verified. Select a rental plan below."
                    }
                },
                onFailure = {
                    status.text = "Unable to load rental plans. Please try again later."
                }
            )
        }
    }

    /**
     * Hand the started rental to the connected Stripe Terminal reader. Returns false
     * when no reader is ready, so the customer screen fails closed instead of asking
     * the customer to tap a card that cannot be read. The real card collection needs
     * the station's Stripe test configuration and a connected reader; it is isolated
     * here behind readerPaymentLauncher so the hand-off stays testable without them.
     */
    private fun launchReaderPayment(rentalId: String): Boolean = runCatching {
        val client = api
        if (client != null && Terminal.isInitialized() &&
            Terminal.getInstance().connectedReader != null) {
            val controller = terminalController ?: JuicedTerminalController(
                applicationContext, client, "",
                { message -> runOnUiThread { if (!isDestroyed) status.text = message } }
            ).also { terminalController = it }
            controller.payRental(rentalId)
            true
        } else {
            false
        }
    }.getOrDefault(false)

    private fun formatPrice(amountMinor: Int): String =
        "$" + (amountMinor / 100) + "." + (amountMinor % 100).toString().padStart(2, '0')

    private fun setChoicesEnabled(enabled: Boolean) {
        for (index in 0 until plansContainer.childCount) plansContainer.getChildAt(index).isEnabled = enabled
    }

    /**
     * Start the rental at the server-defined price. The kiosk never submits an
     * amount; a stable rental ID and idempotency key make a double-tap or retry
     * resolve to one rental. Card payment is collected at the reader next, and the
     * battery is released only after payment and the hardware gate.
     */
    private fun startCheckout() {
        val planId = selectedPlanId ?: return
        val client = api ?: return
        if (creatingRental) return
        creatingRental = true
        setChoicesEnabled(false)
        rentButton.isEnabled = false
        status.text = "Starting your rental..."
        val rentalId = checkoutRentalId
            ?: ("rental-" + UUID.randomUUID().toString().replace("-", "")).also { checkoutRentalId = it }
        val key = checkoutIdempotencyKey
            ?: UUID.randomUUID().toString().replace("-", "").also { checkoutIdempotencyKey = it }
        client.createCustomerRental(rentalId, planId, key) { result ->
            if (isDestroyed) return@createCustomerRental
            creatingRental = false
            result.fold(
                onSuccess = { rental ->
                    val amount = rental.optInt("amount_minor", selectedAmountMinor)
                    rentButton.visibility = View.GONE
                    status.text = if (readerPaymentLauncher(rentalId, amount)) {
                        "Rental started. Follow the prompt on the reader to pay " + formatPrice(amount) + "."
                    } else {
                        "Rental started. Payment isn't available at this station yet. " +
                            "Please ask an attendant to finish paying " + formatPrice(amount) + "."
                    }
                },
                onFailure = {
                    setChoicesEnabled(true)
                    rentButton.isEnabled = true
                    status.text = "We couldn't start your rental. Please tap Rent to try again."
                }
            )
        }
    }

    /** Hidden operator entry; the admin credential is verified server-side and never saved. */
    private fun openOperatorGate() {
        if (apiBaseUrl.isBlank()) {
            // Without a server there is nothing to verify an administrator against, and
            // no station can be provisioned unless diagnostics opens. The build refuses
            // a blank URL for STAGING and PRODUCTION, so this path exists only in
            // developer and CI builds; the label check keeps it that way.
            if (BuildConfig.JUICED_API_ENVIRONMENT in setOf("STAGING", "PRODUCTION")) {
                status.text = "Operator verification is unavailable."
            } else {
                startActivity(Intent(this, MainActivity::class.java))
            }
            return
        }
        val tokenInput = EditText(this).apply {
            hint = "Administrator bearer token"
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            setSingleLine(true)
        }
        AlertDialog.Builder(this)
            .setTitle("Operator access")
            .setMessage("Administrator authentication is required.")
            .setView(tokenInput)
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Verify") { _, _ ->
                val token = tokenInput.text.toString().trim()
                if (token.isBlank()) {
                    status.text = "Operator authentication was not provided."
                    return@setPositiveButton
                }
                status.text = "Verifying operator access…"
                val verifier = runCatching {
                    JuicedApi(apiBaseUrl, "operator-gate-placeholder")
                }.getOrElse {
                    status.text = "Operator verification is unavailable."
                    return@setPositiveButton
                }
                verifier.verifyAdmin(token) { result ->
                    verifier.close()
                    if (isDestroyed) return@verifyAdmin
                    result.fold(
                        onSuccess = {
                            startActivity(Intent(this, MainActivity::class.java))
                        },
                        onFailure = {
                            status.text = "Operator access denied."
                        }
                    )
                }
            }
            .show()
    }

    override fun onDestroy() {
        api?.close()
        super.onDestroy()
    }

    internal companion object {
        // Chosen at build time (issue #22). The station credential must never be sent
        // to a host that this build did not name. Instrumentation points it at a mock.
        internal var apiBaseUrl: String = BuildConfig.JUICED_API_BASE_URL
    }
}
