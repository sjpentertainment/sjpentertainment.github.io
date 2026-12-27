plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.google.gms.google-services")
}

val signingEnv = listOf("ANDROID_KEYSTORE_PATH", "ANDROID_KEYSTORE_PASSWORD", "ANDROID_KEY_ALIAS", "ANDROID_KEY_PASSWORD")
val releaseSigningReady = signingEnv.all { !System.getenv(it).isNullOrBlank() }

android {
    namespace = "com.sjp.entertainment"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.sjp.entertainment"
        minSdk = 23
        targetSdk = 35
        versionCode = 1
        versionName = "1.0.0"
    }
    signingConfigs {
        create("release") {
            if (releaseSigningReady) {
                storeFile = file(System.getenv("ANDROID_KEYSTORE_PATH"))
                storePassword = System.getenv("ANDROID_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("ANDROID_KEY_ALIAS")
                keyPassword = System.getenv("ANDROID_KEY_PASSWORD")
            }
        }
    }
    flavorDimensions += "device"
    productFlavors {
        create("mobile") {
            dimension = "device"
            applicationIdSuffix = ".mobile"
            manifestPlaceholders["launcherCategory"] = "android.intent.category.LAUNCHER"
            manifestPlaceholders["appLabel"] = "SJP Entertainment"
        }
        create("tv") {
            dimension = "device"
            applicationIdSuffix = ".tv"
            manifestPlaceholders["launcherCategory"] = "android.intent.category.LEANBACK_LAUNCHER"
            manifestPlaceholders["appLabel"] = "SJP Entertainment TV"
        }
    }
    buildTypes {
        debug { applicationIdSuffix = ".debug" }
        release {
            // Temporary Firebase-compatible package IDs until production Firebase apps are registered.
            // Reuses the already-registered .debug clients in google-services.json.
            applicationIdSuffix = ".debug"
            if (releaseSigningReady) signingConfig = signingConfigs.getByName("release")
            isMinifyEnabled = false
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation(platform("com.google.firebase:firebase-bom:34.19.0"))
    implementation("com.google.firebase:firebase-messaging")
}
