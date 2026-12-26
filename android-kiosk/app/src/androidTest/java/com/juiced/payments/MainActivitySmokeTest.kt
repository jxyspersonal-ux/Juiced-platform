package com.juiced.payments

import android.view.ViewGroup
import android.widget.TextView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MainActivitySmokeTest {
    @Test
    fun launchesSandboxPaymentScreen() {
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                val root = activity.findViewById<ViewGroup>(android.R.id.content)
                assertTrue("JUICED sandbox title should be visible", containsText(root, "JUICED PAYMENTS"))
            }
        }
    }

    private fun containsText(group: ViewGroup, expected: String): Boolean {
        for (index in 0 until group.childCount) {
            val child = group.getChildAt(index)
            if (child is TextView && child.text.toString().contains(expected)) return true
            if (child is ViewGroup && containsText(child, expected)) return true
        }
        return false
    }
}
