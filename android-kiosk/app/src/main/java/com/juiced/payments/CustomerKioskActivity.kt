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

/**
 * Customer-facing kiosk shell. It intentionally exposes no station credentials,
 * API configuration, Stripe configuration, or hardware diagnostics.
 *
 * Checkout remains disabled in this preview until the payment and durable
 * checkout-recovery flow is integrated and verified.
 */
class CustomerKioskActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var plansContainer: LinearLayout
    private var api: JuicedApi? = null
    private var selectedPlanId: String? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = (
            View.SYSTEM_UI_FLAG_FULLSCREEN or
                View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
            )
        renderCustomerScreen()
        verifyProvisionedStation()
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
        content.addView(plansContainer, LinearLayout.LayoutParams(-1, -2))
        content.addView(footer, LinearLayout.LayoutParams(-1, -2))
        setContentView(ScrollView(this).apply { addView(content) })
    }

    private fun verifyProvisionedStation() {
        val credential = runCatching { DeviceCredentialStore(this).load() }.getOrNull()
        if (credential.isNullOrBlank()) {
            status.text = "This station is not provisioned yet. Please ask an attendant for assistance."
            return
        }
        val client = runCatching { JuicedApi(CUSTOMER_PREVIEW_API_BASE_URL, credential) }.getOrElse {
            status.text = "Station connection is unavailable. Please ask an attendant for assistance."
            return
        }
        status.text = "Verifying station security…"
        client.verifyDevice { result ->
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
            result.fold(
                onSuccess = { response ->
                    val plans = response.optJSONArray("plans")
                    if (plans == null) {
                        status.text = "The rental catalog is unavailable. Please try again later."
                        return@fold
                    }
                    plansContainer.removeAllViews()
                    selectedPlanId = null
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
                            status.text = "$label selected. Checkout is not enabled in this preview."
                            for (childIndex in 0 until plansContainer.childCount) {
                                plansContainer.getChildAt(childIndex).isSelected = plansContainer.getChildAt(childIndex) === choice
                            }
                        }
                        plansContainer.addView(choice, LinearLayout.LayoutParams(-1, 76).apply {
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

    /** Hidden operator entry; the admin credential is verified server-side and never saved. */
    private fun openOperatorGate() {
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
                    JuicedApi(CUSTOMER_PREVIEW_API_BASE_URL, "operator-gate-placeholder")
                }.getOrElse {
                    status.text = "Operator verification is unavailable."
                    return@setPositiveButton
                }
                verifier.verifyAdmin(token) { result ->
                    verifier.close()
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

    private companion object {
        // Temporary staging target; issue #22 owns the explicit per-build environment configuration.
        const val CUSTOMER_PREVIEW_API_BASE_URL = "https://juiced-stripe-staging.onrender.com"
    }
}
