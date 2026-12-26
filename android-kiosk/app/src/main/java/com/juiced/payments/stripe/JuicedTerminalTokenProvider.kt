package com.juiced.payments.stripe

import com.juiced.payments.net.JuicedApi
import com.stripe.stripeterminal.external.callable.ConnectionTokenCallback
import com.stripe.stripeterminal.external.callable.ConnectionTokenProvider
import com.stripe.stripeterminal.external.models.ConnectionTokenException

/**
 * Stripe Terminal connection-token bridge.
 * Tokens are fetched just-in-time from JUICED; they are never cached or embedded.
 */
class JuicedTerminalTokenProvider(
    private val api: JuicedApi
) : ConnectionTokenProvider {
    override fun fetchConnectionToken(callback: ConnectionTokenCallback) {
        api.connectionToken { result ->
            result.fold(
                onSuccess = callback::onSuccess,
                onFailure = { error ->
                    callback.onFailure(
                        ConnectionTokenException(
                            error.message ?: "Unable to obtain a JUICED Terminal connection token",
                            error
                        )
                    )
                }
            )
        }
    }
}
