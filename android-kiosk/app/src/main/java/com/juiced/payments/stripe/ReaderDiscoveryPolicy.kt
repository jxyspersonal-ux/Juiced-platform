package com.juiced.payments.stripe

/**
 * Keeps the physical M2 action from connecting to a different Bluetooth reader model.
 *
 * Stripe's Bluetooth discovery can return several non-simulated reader types.
 * The M2-specific action must accept only STRIPE_M2. Simulated discovery retains
 * the SDK's isSimulated classification and does not constrain model type.
 */
internal object ReaderDiscoveryPolicy {
    fun accepts(
        isSimulated: Boolean,
        deviceTypeName: String,
        simulatedDiscovery: Boolean
    ): Boolean = if (simulatedDiscovery) {
        isSimulated
    } else {
        !isSimulated && deviceTypeName == "STRIPE_M2"
    }
}
