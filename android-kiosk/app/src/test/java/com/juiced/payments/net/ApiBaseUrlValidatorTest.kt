package com.juiced.payments.net

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class ApiBaseUrlValidatorTest {
    @Test
    fun acceptsAbsoluteHttpsHostAndOptionalPortAndPath() {
        val uri = ApiBaseUrlValidator.validate("https://staging.example.com:8443/api")
        assertEquals("https", uri.scheme)
        assertEquals("staging.example.com", uri.host)
        assertEquals(8443, uri.port)
        assertEquals("/api", uri.path)
    }

    @Test
    fun rejectsHttpAndMissingHost() {
        assertThrows(IllegalArgumentException::class.java) {
            ApiBaseUrlValidator.validate("http://staging.example.com")
        }
        assertThrows(IllegalArgumentException::class.java) {
            ApiBaseUrlValidator.validate("https:///api")
        }
        assertThrows(IllegalArgumentException::class.java) {
            ApiBaseUrlValidator.validate("https://")
        }
    }

    @Test
    fun rejectsEmbeddedCredentialsQueryAndFragment() {
        listOf(
            "https://user:secret@staging.example.com",
            "https://staging.example.com?token=secret",
            "https://staging.example.com#fragment"
        ).forEach { value ->
            assertThrows(IllegalArgumentException::class.java) {
                ApiBaseUrlValidator.validate(value)
            }
        }
    }

    @Test
    fun rejectsOutOfRangePortAndRelativeUrl() {
        assertThrows(IllegalArgumentException::class.java) {
            ApiBaseUrlValidator.validate("https://staging.example.com:65536")
        }
        assertThrows(IllegalArgumentException::class.java) {
            ApiBaseUrlValidator.validate("/api")
        }
    }

    @Test
    fun displayLabelUsesConfiguredEnvironmentAndActualHost() {
        assertEquals(
            "STAGING · staging.example.com",
            ApiBaseUrlValidator.displayLabel("staging", "https://staging.example.com")
        )
        assertEquals(
            "UNCONFIGURED · API HOST NOT CONFIGURED",
            ApiBaseUrlValidator.displayLabel("unconfigured", "")
        )
    }
}
