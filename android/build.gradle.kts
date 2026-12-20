plugins {
    id("com.android.application") version "9.5.3" apply false
    // AGP 9 mengompilasi Kotlin sendiri (Kotlin bawaan), jadi plugin
    // org.jetbrains.kotlin.android tidak dipakai lagi. Versi plugin compose
    // di sini juga menentukan versi Kotlin Gradle Plugin yang dipakai AGP.
    id("org.jetbrains.kotlin.plugin.compose") version "2.5.0" apply false
    id("com.google.devtools.ksp") version "2.3.15" apply false
}
