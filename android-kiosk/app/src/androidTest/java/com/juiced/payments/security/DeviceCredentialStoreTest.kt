package com.juiced.payments.security

import java.security.KeyStore
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class DeviceCredentialStoreTest {
    private val context
        get() = InstrumentationRegistry.getInstrumentation().targetContext

    private lateinit var store: DeviceCredentialStore

    @Before
    fun setUp() {
        store = DeviceCredentialStore(context)
        store.clear()
    }

    @After
    fun tearDown() {
        store.clear()
    }

    @Test
    fun credentialRoundTripsWithoutPersistingPlaintext() {
        val token = "station-secret-test-token-0123456789abcdef"

        store.save(token)

        val preferences = context.getSharedPreferences(PREFERENCES, 0)
        val iv = preferences.getString(KEY_IV, null)
        val ciphertext = preferences.getString(KEY_CIPHERTEXT, null)

        assertNotNull("AES-GCM IV should be persisted", iv)
        assertNotNull("Encrypted credential should be persisted", ciphertext)
        assertNotEquals("The stored value must not be the raw token", token, ciphertext)
        assertFalse(
            "No preference value may contain the raw station credential",
            preferences.all.values.any { it is String && it.contains(token) }
        )
        assertEquals(token, store.load())
    }

    @Test
    fun clearRemovesEncryptedCredentialAndKeystoreKey() {
        store.save("station-secret-to-clear-0123456789abcdef")

        store.clear()

        assertNull(store.load())
        assertTrue(context.getSharedPreferences(PREFERENCES, 0).all.isEmpty())
        assertKeystoreKeyAbsent()
    }

    @Test
    fun corruptedCiphertextFailsClosedAndClearsStoredMaterial() {
        store.save("station-secret-corruption-test-0123456789")
        context.getSharedPreferences(PREFERENCES, 0).edit()
            .putString(KEY_CIPHERTEXT, "not-valid-base64%%%")
            .commit()

        assertNull(store.load())

        assertTrue(
            "Corrupt credential material must be removed rather than reused",
            context.getSharedPreferences(PREFERENCES, 0).all.isEmpty()
        )
        assertKeystoreKeyAbsent()
    }

    @Test
    fun missingCiphertextClearsRemainingIvAndKeystoreKey() {
        store.save("station-secret-missing-ciphertext-0123456789")
        context.getSharedPreferences(PREFERENCES, 0).edit()
            .remove(KEY_CIPHERTEXT)
            .commit()

        assertNull(store.load())

        assertTrue(
            "Incomplete credential material must be removed",
            context.getSharedPreferences(PREFERENCES, 0).all.isEmpty()
        )
        assertKeystoreKeyAbsent()
    }

    @Test
    fun missingIvClearsRemainingCiphertextAndKeystoreKey() {
        store.save("station-secret-missing-iv-0123456789abcdef")
        context.getSharedPreferences(PREFERENCES, 0).edit()
            .remove(KEY_IV)
            .commit()

        assertNull(store.load())

        assertTrue(
            "Incomplete credential material must be removed",
            context.getSharedPreferences(PREFERENCES, 0).all.isEmpty()
        )
        assertKeystoreKeyAbsent()
    }

    @Test
    fun blankCredentialIsRejectedWithoutWritingPreferences() {
        try {
            store.save("   ")
            fail("Expected blank station credential to be rejected")
        } catch (_: IllegalArgumentException) {
            // Expected: empty credentials must never be persisted.
        }

        assertTrue(context.getSharedPreferences(PREFERENCES, 0).all.isEmpty())
    }

    private fun assertKeystoreKeyAbsent() {
        val keyStore = KeyStore.getInstance(ANDROID_KEYSTORE)
        keyStore.load(null)
        assertNull(keyStore.getKey(KEY_ALIAS, null))
    }

    private companion object {
        const val ANDROID_KEYSTORE = "AndroidKeyStore"
        const val KEY_ALIAS = "juiced_station_credential_v1"
        const val PREFERENCES = "juiced_device_credential"
        const val KEY_IV = "credential_iv"
        const val KEY_CIPHERTEXT = "credential_ciphertext"
    }
}
