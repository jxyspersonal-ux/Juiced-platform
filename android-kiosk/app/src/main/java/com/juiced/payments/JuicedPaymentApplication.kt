package com.juiced.payments

import android.app.Application
import com.stripe.stripeterminal.TerminalApplicationDelegate

/**
 * Stripe Terminal requires an Application lifecycle delegate so SDK-owned
 * processes and resources are correctly initialized and cleaned up.
 */
class JuicedPaymentApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        TerminalApplicationDelegate.onCreate(this)
    }
}
