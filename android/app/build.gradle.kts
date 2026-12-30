plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}
android {
    namespace = "edu.securebank.lab"
    compileSdk = 35
    defaultConfig {
        applicationId = "edu.securebank.lab"
        minSdk = 26
        targetSdk = 35
        versionCode = 3
        versionName = "1.2-khr"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildTypes {
        release { isMinifyEnabled = true; proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt")) }
    }
}
