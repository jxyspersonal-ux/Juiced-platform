package com.juiced.payments.stripe

import android.content.Context
import com.stripe.stripeterminal.Terminal
import com.stripe.stripeterminal.external.callable.TerminalListener
import com.stripe.stripeterminal.external.models.CardLanguagePreferenceIfAvailable
import com.stripe.stripeterminal.log.LogLevel

/** Initializes the Stripe Terminal SDK once the kiosk has supplied a configured JUICED API client. */
object JuicedTerminalBootstrap {
    @Synchronized
    fun initialize(
        context: Context,
        tokenProvider: JuicedTerminalTokenProvider,
        listener: TerminalListener
    ) {
        if (Terminal.isInitialized()) {
            Terminal.getInstance().setTerminalListener(listener)
            return
        }
        Terminal.init(
            context.applicationContext,
            LogLevel.INFO,
            tokenProvider,
            listener,
            null,
            CardLanguagePreferenceIfAvailable
        )
    }
}
