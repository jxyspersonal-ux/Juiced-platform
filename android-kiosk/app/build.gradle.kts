import java.net.URI
import java.util.zip.ZipFile
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

val juicedApiEnvironment = providers.gradleProperty("juicedApiEnvironment").orElse("UNCONFIGURED").get().trim().uppercase()
val juicedApiBaseUrl = providers.gradleProperty("juicedApiBaseUrl").orElse("").get().trim()
val allowedApiEnvironments = setOf("UNCONFIGURED", "LOCAL", "CI", "STAGING", "PRODUCTION")
if (juicedApiEnvironment !in allowedApiEnvironments) {
    throw GradleException("juicedApiEnvironment must be one of: ${allowedApiEnvironments.joinToString()}")
}
if (juicedApiEnvironment in setOf("STAGING", "PRODUCTION") && juicedApiBaseUrl.isBlank()) {
    throw GradleException("An explicit juicedApiBaseUrl is required for STAGING and PRODUCTION builds.")
}
if (juicedApiBaseUrl.isNotBlank()) {
    val target = runCatching { URI(juicedApiBaseUrl) }.getOrNull()
    val isPlainHttpsOrigin = target != null &&
        target.scheme == "https" &&
        !target.host.isNullOrBlank() &&
        target.userInfo == null &&
        target.query == null &&
        target.fragment == null &&
        target.path.orEmpty() in setOf("", "/")
    if (!isPlainHttpsOrigin) {
        throw GradleException("juicedApiBaseUrl must be an absolute HTTPS origin such as https://api.example.com, with no credentials, path, query or fragment.")
    }
}
val escapedApiBaseUrl = juicedApiBaseUrl.replace("\\", "\\\\").replace("\"", "\\\"")

android {
    namespace = "com.juiced.payments"
    buildFeatures { buildConfig = true }
    compileSdk = 35

    defaultConfig {
        applicationId = "com.juiced.payments"
        buildConfigField("String", "JUICED_API_ENVIRONMENT", "\"$juicedApiEnvironment\"")
        buildConfigField("String", "JUICED_API_BASE_URL", "\"$escapedApiBaseUrl\"")
        minSdk = 26
        targetSdk = 29
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        versionCode = 2
        versionName = "0.1.1-diagnostic"
        ndk { abiFilters += setOf("armeabi-v7a") }
        externalNativeBuild { cmake { cppFlags += listOf("-std=c++17") } }
    }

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
