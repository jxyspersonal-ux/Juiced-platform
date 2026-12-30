package com.juiced.payments

import android.app.Activity
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.TextView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith

/** The operator must be able to see which server will receive the station credential. */
@RunWith(AndroidJUnit4::class)
class ApiTargetLabelTest {
    @Test
    fun ciBuildInheritsNoServiceHostAndSaysSo() {
        assertEquals("CI", BuildConfig.JUICED_API_ENVIRONMENT)
        assertEquals("", BuildConfig.JUICED_API_BASE_URL)
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                assertEquals("", urlField(activity).text.toString())
                assertEquals(
                    "API TARGET: CI · NOT CONFIGURED — enter the approved HTTPS host",
                    targetLabel(activity)
                )
            }
        }
    }

    @Test
    fun labelFollowsTheHostActuallyEntered() {
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                urlField(activity).setText("https://kiosk-api.example.test")
                assertEquals("API TARGET: CI · kiosk-api.example.test", targetLabel(activity))
                urlField(activity).setText("")
                assertEquals(
                    "API TARGET: CI · NOT CONFIGURED — enter the approved HTTPS host",
                    targetLabel(activity)
                )
            }
        }
    }

    private fun urlField(activity: Activity) =
        views(activity.findViewById(android.R.id.content))
            .filterIsInstance<EditText>().single { it.hint?.toString() == "JUICED HTTPS API URL" }

    private fun targetLabel(activity: Activity) =
        views(activity.findViewById(android.R.id.content))
            .filterIsInstance<TextView>().single { it.text.startsWith("API TARGET:") }.text.toString()

    private fun views(root: View): List<View> =
        if (root is ViewGroup) listOf(root) + (0 until root.childCount).flatMap { views(root.getChildAt(it)) }
        else listOf(root)
}
