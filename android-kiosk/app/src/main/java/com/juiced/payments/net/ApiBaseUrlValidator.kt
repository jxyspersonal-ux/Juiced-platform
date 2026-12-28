package com.juiced.payments.net

import java.net.URI

/**
 * Validates the API base URL before any station credential can be sent.
 * Only absolute HTTPS origins/paths are accepted; credentials and URL
 * parameters must never be embedded in the configured base URL.
 */
object ApiBaseUrlValidator {
    fun validate(baseUrl: String): URI {
        val value = baseUrl.trim()
        val uri = runCatching { URI(value) }.getOrNull()
            ?: throw IllegalArgumentException("JUICED API base URL must be a valid absolute HTTPS URL")
        require(
            uri.isAbsolute &&
                uri.scheme.equals("https", ignoreCase = true) &&
                !uri.host.isNullOrBlank() &&
                uri.rawUserInfo == null &&
                uri.rawQuery == null &&
                uri.rawFragment == null &&
                (uri.port == -1 || uri.port in 1..65535)
        ) {
            "JUICED API base URL must be an absolute HTTPS URL with a valid host and no embedded credentials, query, or fragment"
        }
        return uri
    }

    fun displayLabel(environment: String, baseUrl: String): String {
        val environmentLabel = environment.trim().ifBlank { "unconfigured" }.uppercase()
        val host = runCatching { validate(baseUrl).host }.getOrNull()
            ?: "API HOST NOT CONFIGURED"
        return "$environmentLabel · $host"
    }
}
