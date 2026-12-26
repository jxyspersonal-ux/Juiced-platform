package com.juiced.payments.hardware

import android.content.Context
import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Static path inventory only: never opens ports, changes permissions, or writes bytes. */
object Ts58SerialDiagnostics {
    private val candidatePorts = listOf(
        "/dev/ttyS7", "/dev/ttyS1", "/dev/ttyHS2", "/dev/ttyBBposUart",
        "/dev/ttyHSL0", "/dev/ttyMT0", "/dev/ttyMT1", "/dev/ttyMT2",
        "/dev/ttyMT3", "/dev/ttyST0"
    )

    fun collect(context: Context): JSONObject {
        val parent = File("/dev")
        val nativeLibDir = File(context.applicationInfo.nativeLibraryDir)
        val bundledSerialLibrary = nativeLibDir.listFiles()
            ?.any { it.name == "libserial_port.so" } == true
        val candidates = JSONArray()
        candidatePorts.forEach { path ->
            val port = File(path)
            candidates.put(
                JSONObject()
                    .put("path", path)
                    .put("exists", port.exists())
                    .put("isFile", port.isFile)
                    .put("canRead", port.canRead())
                    .put("canWrite", port.canWrite())
                    .put("length", port.length())
                    .put("priorApkAnalysisCandidate", path == "/dev/ttyS7")
                    .put("priorApkAnalysisSuggestedBaudRate", if (path == "/dev/ttyS7") 115200 else JSONObject.NULL)
            )
        }
        return JSONObject()
            .put("diagnosticVersion", 2)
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
