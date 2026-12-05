plugins {
    alias(libs.plugins.android.library)
}

android {
    namespace = "com.ejemplo.peliculas.network"
}

dependencies {
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation(libs.okhttp.logging)
}
