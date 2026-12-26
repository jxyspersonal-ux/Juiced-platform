package com.juiced.payments.hardware

import android.content.Context
import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Non-invasive TS58 serial-path inventory.
 *
 * This deliberately does NOT open serial devices, change permissions, load vendor
 * native code, or write bytes. The first on-device check must not compete with the
 * vendor kiosk's existing serial service.
 */
object Ts58SerialDiagnostics {
    private const val CANDIDATE_PORT = "/dev/ttyS1"

    fun collect(context: Context): JSONObject {
        val port = File(CANDIDATE_PORT)
        val parent = File("/dev")
        val nativeLibDir = File(context.applicationInfo.nativeLibraryDir)
        val bundledSerialLibrary = nativeLibDir.listFiles()
            ?.any { it.name == "libserial_port.so" } == true

        val candidates = JSONArray().put(
            JSONObject()
                .put("path", CANDIDATE_PORT)
                .put("exists", port.exists())
                .put("isFile", port.isFile)
                .put("canRead", port.canRead())
                .put("canWrite", port.canWrite())
                .put("length", port.length())
        )

        return JSONObject()
            .put("diagnosticVersion", 1)
            .put("deviceModel", Build.MODEL ?: "unknown")
            .put("manufacturer", Build.MANUFACTURER ?: "unknown")
            .put("androidRelease", Build.VERSION.RELEASE ?: "unknown")
            .put("sdkInt", Build.VERSION.SDK_INT)
            .put("supportedAbis", JSONArray(Build.SUPPORTED_ABIS.toList()))
            .put("devDirectoryExists", parent.exists())
            .put("devDirectoryReadable", parent.canRead())
            .put("serialNativeLibraryBundled", bundledSerialLibrary)
            .put("candidates", candidates)
            .put("probeMode", "metadata_only_no_open_no_write")
    }
}
