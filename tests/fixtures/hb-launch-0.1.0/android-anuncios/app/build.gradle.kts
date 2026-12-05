plugins {
    alias(libs.plugins.android.application)
}

val APP_ID = "com.ejemplo.peliculas"

android {
    namespace = "com.ejemplo.peliculas"
    compileSdk = 35

    defaultConfig {
        applicationId = APP_ID
        minSdk = libs.versions.min.sdk.get().toInt()
        targetSdk = libs.versions.target.sdk
            .get().toInt()
        versionCode = libs.versions.app.version.code.get().toInt()
        versionName = libs.versions.app.version.name.get()
    }

    buildTypes {
        release {
            isMinifyEnabled = true
        }
        debug {
            applicationIdSuffix = ".debug"
        }
        create("qa") {
            initWith(getByName("debug"))
        }
    }
}

dependencies {
    implementation(project(":core:network"))
    implementation(libs.play.services.ads)
    implementation(platform(libs.firebase.bom))
    implementation(libs.bundles.firebase)
    implementation(libs.datastore)
    debugImplementation(libs.chucker)
    "qaImplementation"(libs.leakcanary)
    releaseImplementation(libs.chucker.noop)
    testImplementation(libs.junit)
    testImplementation(libs.mockwebserver)
}
