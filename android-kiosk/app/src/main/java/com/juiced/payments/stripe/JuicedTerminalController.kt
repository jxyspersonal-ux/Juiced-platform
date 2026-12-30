package com.juiced.payments.stripe

import android.content.Context
import android.os.Handler
import android.os.Looper
import com.juiced.payments.net.JuicedApi
import com.stripe.stripeterminal.Terminal
import com.stripe.stripeterminal.external.callable.Callback
import com.stripe.stripeterminal.external.callable.DiscoveryListener
import com.stripe.stripeterminal.external.callable.MobileReaderListener
import com.stripe.stripeterminal.external.callable.PaymentIntentCallback
import com.stripe.stripeterminal.external.callable.ReaderCallback
import com.stripe.stripeterminal.external.callable.TerminalListener
import com.stripe.stripeterminal.external.models.ConnectionConfiguration
import com.stripe.stripeterminal.external.models.DiscoveryConfiguration
import com.stripe.stripeterminal.external.models.PaymentIntent
import com.stripe.stripeterminal.external.models.PaymentIntentStatus
import com.stripe.stripeterminal.external.models.Reader
import com.stripe.stripeterminal.external.models.ReaderSoftwareUpdate
import com.stripe.stripeterminal.external.models.TerminalException

/** Stripe Terminal orchestration. All payment intents originate on the JUICED server. */
class JuicedTerminalController(
    private val context: Context,
    private val api: JuicedApi,
    private val locationId: String,
    private val listener: (String) -> Unit,
    private val onRentalResolved: (String, String) -> Unit = { _, _ -> }
) {
    private var discoveryCancelable: com.stripe.stripeterminal.external.callable.Cancelable? = null
    private var paymentInProgress = false
    private val mainHandler = Handler(Looper.getMainLooper())
    private var statusPoll: Runnable? = null

    private val terminalListener = object : TerminalListener {
        override fun onConnectionStatusChange(status: com.stripe.stripeterminal.external.models.ConnectionStatus) {
            listener("Reader connection: $status")
        }
        override fun onPaymentStatusChange(status: com.stripe.stripeterminal.external.models.PaymentStatus) {
            listener("Payment status: $status")
        }
    }

    fun initialize() {
        JuicedTerminalBootstrap.initialize(context, JuicedTerminalTokenProvider(api), terminalListener)
        listener("Stripe Terminal initialized in the configured JUICED environment.")
    }

    /** Sandbox reader discovery for CI and development. */
    fun discoverSimulatedReader() = discoverReader(simulated = true)

    /** Physical Bluetooth discovery for the Stripe Reader M2. */
    fun discoverBluetoothReader() = discoverReader(simulated = false)

    private fun discoverReader(simulated: Boolean) {
        if (Terminal.getInstance().connectionStatus != com.stripe.stripeterminal.external.models.ConnectionStatus.NOT_CONNECTED) {
            listener("Disconnect the current reader before starting discovery.")
            return
        }
        val readerKind = if (simulated) "simulated" else "physical Stripe Reader M2"
        listener("Searching for Stripe's $readerKind…")
        discoveryCancelable = Terminal.getInstance().discoverReaders(
            DiscoveryConfiguration.BluetoothDiscoveryConfiguration(timeout = 20, isSimulated = simulated),
            object : DiscoveryListener {
                override fun onUpdateDiscoveredReaders(readers: List<Reader>) {
                    val candidate = readers.firstOrNull {
                        ReaderDiscoveryPolicy.accepts(
                            isSimulated = it.isSimulated,
                            deviceTypeName = it.deviceType.name,
                            simulatedDiscovery = simulated
                        )
                    }
                    if (candidate == null) {
                        listener("No $readerKind found yet.")
                        return
                    }
                    listener("Reader found: ${candidate.label ?: candidate.deviceType.name}. Connecting…")
                    connect(candidate)
                }
            },
            object : Callback {
                override fun onSuccess() { listener("Reader discovery completed.") }
                override fun onFailure(e: TerminalException) { listener("Reader discovery failed: ${e.errorMessage}") }
            }
        )
    }

    private fun connect(reader: Reader) {
        // Simulated Bluetooth readers are registered to a mock Location.
        // Prefer its discovered Location; use the configured test Location as fallback.
        val effectiveLocationId = reader.location?.id?.takeIf { it.isNotBlank() }
            ?: locationId.takeIf { it.isNotBlank() }
        if (effectiveLocationId == null) {
            listener("No Stripe Terminal Location is available. Configure a test Location before connecting the physical M2.")
            return
        }
        val readerListener = object : MobileReaderListener {
            override fun onReportAvailableUpdate(update: ReaderSoftwareUpdate) {
                listener("Reader software update available. Complete the update before production use.")
            }
        }
        val config = ConnectionConfiguration.BluetoothConnectionConfiguration(
            locationId = effectiveLocationId,
            autoReconnectOnUnexpectedDisconnect = false,
            bluetoothReaderListener = readerListener
        )
        Terminal.getInstance().connectReader(reader, config, object : ReaderCallback {
            override fun onSuccess(reader: Reader) {
                listener("Connected to ${reader.label ?: "simulated reader"}. Ready for a sandbox rental.")
            }
            override fun onFailure(e: TerminalException) {
                listener("Reader connection failed: ${e.errorMessage}")
            }
        })
    }

    /** Create/reuse the rental PaymentIntent on JUICED, retrieve it in Terminal, then process it. */
    fun payRental(rentalId: String) {
        if (paymentInProgress) {
            listener("A payment attempt is already processing or awaiting server verification. Do not start another attempt.")
            return
        }
        if (Terminal.getInstance().connectedReader == null) {
            listener("Connect a reader before starting payment.")
            return
        }
        paymentInProgress = true
        listener("Requesting the rental's PaymentIntent from JUICED…")
        api.createPaymentIntent(rentalId) { result ->
            result.onFailure {
                paymentInProgress = false
                listener("JUICED payment setup failed: ${it.message}")
            }
            result.onSuccess { payload ->
                val clientSecret = payload.optString("client_secret")
                val expectedAmount = payload.optLong("amount_minor", -1)
                val currency = payload.optString("currency").lowercase()
                if (clientSecret.isBlank() || expectedAmount <= 0 || currency.length != 3) {
                    paymentInProgress = false
                    listener("JUICED returned an incomplete PaymentIntent response. Payment stopped.")
                    return@onSuccess
                }
                Terminal.getInstance().retrievePaymentIntent(clientSecret, object : PaymentIntentCallback {
                    override fun onSuccess(paymentIntent: PaymentIntent) {
                        if (paymentIntent.amount != expectedAmount || paymentIntent.currency?.lowercase() != currency) {
                            paymentInProgress = false
                            listener("Payment amount or currency mismatch. Payment stopped.")
                            return
                        }
                        if (paymentIntent.status != PaymentIntentStatus.REQUIRES_PAYMENT_METHOD) {
                            paymentInProgress = false
                            listener("PaymentIntent is not in a retryable card-collection state (${paymentIntent.status}). Payment stopped.")
                            return
                        }
                        listener("Collecting card payment for ${currency.uppercase()} ${(expectedAmount / 100.0)}…")
                        Terminal.getInstance().collectPaymentMethod(paymentIntent, object : PaymentIntentCallback {
                            override fun onSuccess(collected: PaymentIntent) {
                                // Card collection is a separate Terminal step. Only its returned intent
                                // may be passed to processPaymentIntent.
                                Terminal.getInstance().processPaymentIntent(collected, callback = object : PaymentIntentCallback {
                                    override fun onSuccess(completed: PaymentIntent) {
                                        // Reader completion is not rental activation. Wait for verified webhook and station callback.
                                        listener("Reader completed payment processing (${completed.status}). Waiting for JUICED payment and station verification. Do not retry.")
                                        pollRentalStatus(rentalId, 0)
                                    }
                                    override fun onFailure(e: TerminalException) {
                                        paymentInProgress = false
                                        listener("Payment processing failed: ${e.errorMessage}. No battery release is authorized.")
                                    }
                                })
                            }
                            override fun onFailure(e: TerminalException) {
                                paymentInProgress = false
                                listener("Card collection failed: ${e.errorMessage}. No battery release is authorized.")
                            }
                        })
                    }
                    override fun onFailure(e: TerminalException) {
                        paymentInProgress = false
                        listener("Could not retrieve PaymentIntent: ${e.errorMessage}")
                    }
                })
            }
        }
    }

    /** Recover the server-side state after app restart or an interrupted reader session. */
    fun refreshRentalStatus(rentalId: String) {
        paymentInProgress = true
        pollRentalStatus(rentalId, 0)
    }

    private fun pollRentalStatus(rentalId: String, attempt: Int) {
        if (attempt >= 45) {
            paymentInProgress = false
            listener("Payment was processed, but JUICED has not confirmed the rental yet. Do not retry payment; check the owner dashboard.")
            return
        }
        api.getRentalStatus(rentalId) { result ->
            result.onSuccess { rental ->
                when (rental.optString("status")) {
                    "active" -> {
                        paymentInProgress = false
                        val expiry = rental.optString("expires_at")
                        listener("JUICED verified payment and battery dispense. Rental is ACTIVE. Expires: $expiry")
                        onRentalResolved(rentalId, "active")
                    }
                    "dispense_exception", "dispense_request_uncertain" -> {
                        paymentInProgress = false
                        listener("Payment is recorded, but the station dispense needs operator reconciliation. Do not retry payment.")
                    }
                    "returned", "expired", "cancelled" -> {
                        paymentInProgress = false
                        listener("JUICED confirmed the rental is closed (${rental.optString("status")}).")
                        onRentalResolved(rentalId, rental.optString("status"))
                    }
                    else -> scheduleStatusPoll(rentalId, attempt + 1)
                }
            }.onFailure {
                scheduleStatusPoll(rentalId, attempt + 1)
            }
        }
    }

    private fun scheduleStatusPoll(rentalId: String, attempt: Int) {
        val task = Runnable { pollRentalStatus(rentalId, attempt) }
        statusPoll = task
        mainHandler.postDelayed(task, 2_000)
    }

    fun disconnect() {
        Terminal.getInstance().disconnectReader(object : Callback {
            override fun onSuccess() { listener("Reader disconnected.") }
            override fun onFailure(e: TerminalException) { listener("Disconnect failed: ${e.errorMessage}") }
        })
    }

    /** Cancel in-flight discovery without shutting down Terminal's process-scoped token provider. */
    fun close() {
        statusPoll?.let(mainHandler::removeCallbacks)
        statusPoll = null
        discoveryCancelable?.cancel(object : Callback {
            override fun onSuccess() { listener("Reader discovery canceled.") }
            override fun onFailure(e: TerminalException) { listener("Discovery cancellation: ${e.errorMessage}") }
        })
        discoveryCancelable = null
    }
}
