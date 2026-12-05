package com.ejemplo.peliculas.data

// Guía: https://developer.android.com/topic/libraries/architecture y https://www.example.com/docs
const val TMDB_URL = "https://api.themoviedb.org/3/"
const val METRICAS_URL = "https://metricas.cartelera-demo.test/v1/"

interface PeliculasApi {
    @GET("movie/{id}/watch/providers")
    suspend fun proveedores(@Path("id") id: Int): Proveedores
}
