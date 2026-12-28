val juicedApiEnvironment = providers.gradleProperty("juicedEnvironment")
    .orElse(providers.environmentVariable("JUICED_ENVIRONMENT"))
    .orElse("unconfigured")
    .get()
val juicedApiBaseUrl = providers.gradleProperty("juicedApiBaseUrl")
    .orElse(providers.environmentVariable("JUICED_API_BASE_URL"))
    .orElse("")
    .get()
fun asJavaString(value: String): String =
    "\"" + value.replace("\\", "\\\\").replace("\"", "\\\"") + "\""

import java.util.zip.ZipFile
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.juiced.payments"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.juiced.payments"
        minSdk = 26
        targetSdk = 29
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        versionCode = 2
        versionName = "0.1.1-diagnostic"
        ndk { abiFilters += setOf("armeabi-v7a") }
        buildConfigField("String", "JUICED_ENVIRONMENT", asJavaString(juicedApiEnvironment))
        buildConfigField("String", "JUICED_API_BASE_URL", asJavaString(juicedApiBaseUrl))
        externalNativeBuild { cmake { cppFlags += listOf("-std=c++17") } }
    }

    buildFeatures { buildConfig = true }

    externalNativeBuild { cmake { path = file("src/main/cpp/CMakeLists.txt"); version = "3.22.1" } }

    buildTypes {
        getByName("debug") {
            // Include x86_64 for hosted emulator instrumentation tests.
            // Release remains restricted to the TS58 ARMv7 ABI.
            ndk { abiFilters += "x86_64" }
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
    }
}

dependencies {
    implementation("com.stripe:stripeterminal:6.2.0")
    implementation("androidx.core:core-ktx:1.15.0")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    androidTestImplementation("androidx.test:runner:1.6.2")
    androidTestImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
    androidTestImplementation("com.squareup.okhttp3:okhttp-tls:4.12.0")
}

tasks.register("verifyTs58Abi") {
    group = "verification"
    description = "Verify all resolved Android native libraries support TS58 32-bit ARM"
    doLast {
        val artifacts = configurations.getByName("debugRuntimeClasspath").resolvedConfiguration.resolvedArtifacts
        val missing = mutableListOf<String>()
        val nativeReports = mutableListOf<String>()
        artifacts.forEach { artifact ->
            val file = artifact.file
            if (file.extension.equals("aar", true) || file.extension.equals("jar", true)) {
                ZipFile(file).use { zip ->
                    val nativeEntries = zip.entries().asSequence()
                        .filter { entry -> !entry.isDirectory && entry.name.startsWith("jni/") && entry.name.endsWith(".so") }
                        .toList()
                    if (nativeEntries.isNotEmpty()) {
                        val supportedEntries = nativeEntries.filter { entry -> entry.name.startsWith("jni/armeabi-v7a/") }
                        nativeReports += "${artifact.moduleVersion.id}: ${nativeEntries.map { entry -> entry.name }.sorted().joinToString()}"
                        if (supportedEntries.isEmpty()) missing += "${artifact.moduleVersion.id}: native code present, but no jni/armeabi-v7a/*.so"
                    }
                }
            }
        }
        println("Native-library inventory:")
        nativeReports.forEach { println("  $it") }
        if (nativeReports.isEmpty()) println("  No native .so files found in resolved AAR/JAR artifacts.")
        if (missing.isNotEmpty()) throw GradleException("TS58 ABI check FAILED:\n" + missing.joinToString("\n"))
        println("TS58 ABI dependency check passed. Physical-device validation is still required.")
    }
}


// Run this task for every distributable build. It prevents the APK from silently
// inheriting the obsolete API host or an unconfigured environment.
tasks.register("verifyJuicedApiEnvironment") {
    group = "verification"
    description = "Require an explicit HTTPS API host and environment for this APK"
    doLast {
        val environment = juicedApiEnvironment.trim().lowercase()
        require(environment in setOf("local", "ci", "staging", "production")) {
            "Set -PjuicedEnvironment and -PjuicedApiBaseUrl (or JUICED_ENVIRONMENT and JUICED_API_BASE_URL)."
        }
        val uri = runCatching { java.net.URI(juicedApiBaseUrl.trim()) }.getOrNull()
        require(
            uri != null && uri.isAbsolute && uri.scheme.equals("https", ignoreCase = true) &&
                !uri.host.isNullOrBlank() && uri.rawUserInfo == null &&
                uri.rawQuery == null && uri.rawFragment == null &&
                (uri.port == -1 || uri.port in 1..65535)
        ) {
            "JUICED_API_BASE_URL must be an absolute HTTPS base URL with a valid host and no embedded credentials, query, or fragment."
        }
        if (environment == "staging") {
            require(!uri!!.host.equals("juiced-api-5pii.onrender.com", ignoreCase = true)) {
                "The obsolete juiced-api-5pii.onrender.com host cannot be used for a staging APK."
            }
        }
        println("JUICED APK environment: $environment; API host: ${uri!!.host}")
    }
}
