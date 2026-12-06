#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lanzamiento.py — herramienta de hb-launch (Python 3.8+, solo librería estándar).

Lleva el registro del lanzamiento de una app: lo que se detecta en el proyecto, el encargo del dueño, las fuentes,
la matriz de cumplimiento, las brechas entre el código, la declaración de datos y la política de privacidad, la
ficha de cada tienda, las tareas para hb-implement, el checklist, las métricas y las puertas. Todo lo que es una
cuenta, una comparación o un veredicto lo calcula este script; el agente investiga, escribe y juzga.

Ejemplos:
  python3 -I lanzamiento.py detectar --proyecto ~/ruta/de/la/app
  python3 -I lanzamiento.py encargo --tiendas google-play --paises PE,MX --idiomas es-419 --modo autonomo
  python3 -I lanzamiento.py cumplimiento --tienda google-play --tema terceros --elemento tmdb --estado riesgo \
      --correccion "…" --fuentes S-2
  python3 -I lanzamiento.py siguiente --json
Cada comando tiene `--help`. El proyecto es `--proyecto` (por defecto, la raíz git de la carpeta actual) y la carpeta
del lanzamiento, `--carpeta`, la línea `Carpeta:` de la sección `## Lanzamiento` de AGENTS.md o <proyecto>/launch.
"""
import argparse
import contextlib
import csv
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import unicodedata
from datetime import date, datetime, timedelta
from html import escape, unescape
from pathlib import Path

VERSION = "0.3.2"
FORMATO = 1
CARPETA_DEFECTO = "launch"
REGISTRO = "lanzamiento.json"
REPORTE = "reporte.html"
CANDADO = ".lanzamiento.lock"
PENDIENTE = "<por completar"
# Lo que bloquea el cierre de una sesión (en español o en inglés) y lo que completa el dueño antes de publicar (no
# bloquea: el checklist lo lista como paso manual)
MARCA_PENDIENTE = re.compile(r"<(?:por completar|to complete)\b", re.I)
MARCA_DUENO = re.compile(r"<(?:lo completa el due[nñ]o|owner completes)\b", re.I)
GUION = os.path.abspath(__file__)
PLANTILLAS = Path(GUION).parent.parent / "assets" / "plantillas"

TIENDAS = {"google-play": "Google Play", "app-store": "App Store", "web": "Web"}
TIENDAS_APP = ("google-play", "app-store")
TIENDA_DE_PLATAFORMA = {"android": "google-play", "ios": "app-store", "web": "web"}
PUNTOS = {"primer-lanzamiento": "Primer lanzamiento", "publicada": "App publicada", "version-nueva": "Versión nueva",
          "medicion": "Medición"}
CUENTAS = {"personal": "personal", "empresa": "de empresa"}
PERSONAS = {"natural": "persona natural", "empresa": "empresa"}
ACCESOS = {"csv": "CSV exportados de la consola", "api": "una API configurada", "ninguno": "sin acceso (la ficha pública)"}
MODOS = ("guiado", "autonomo")
PUBLICA = {"dueno": "el dueño, a mano", "api": "una API de publicación configurada"}
PISTAS = ("interna", "cerrada", "abierta", "produccion")
DIAS_MEDICION = 28

ROLES = {"dueno": "Dueño", "marketing": "Marketing de producto", "legal": "Legal y cumplimiento",
         "lider-tecnico": "Líder técnico", "analista-datos": "Analista de datos", "jefe-producto": "Jefe de producto",
         "revisor": "Revisor", "juez": "Juez", "orquestador": "Orquestador"}
MODELOS = {"intermedio": "Sonnet 5.5", "alto": "Opus 5.5", "economico": "Haiku 5.5"}
ESFUERZO = {"intermedio": "medio", "alto": "alto", "economico": "bajo"}
ESFUERZO_CLI = {"bajo": "low", "medio": "medium", "alto": "high"}
FAMILIAS_CLAUDE = ("haiku", "sonnet", "opus", "fable")
NIVEL_REVISOR, NIVEL_JUEZ = "intermedio", "alto"

SESIONES = [
    {"id": "0", "nombre": "Encargo", "roles": ("jefe-producto",), "modelo": "alto", "archivo": "proyecto.md",
     "lee": "SKILL.md · Sesión 0 y references/deteccion.md"},
    {"id": "1a", "nombre": "Ficha y visibilidad (ASO y SEO)", "roles": ("marketing",), "modelo": "alto", "archivo": "1-ficha.md",
     "lee": "references/ficha.md y references/visibilidad.md"},
    {"id": "1b", "nombre": "Cumplimiento", "roles": ("legal", "lider-tecnico"), "modelo": "alto",
     "archivo": "1-cumplimiento.md", "lee": "references/cumplimiento.md"},
    {"id": "1c", "nombre": "Medición", "roles": ("analista-datos",), "modelo": "intermedio", "archivo": "1-medicion.md",
     "lee": "references/medicion.md"},
    {"id": "1d", "nombre": "Plan priorizado", "roles": ("jefe-producto",), "modelo": "alto", "archivo": "2-plan.md",
     "lee": "references/plan.md"},
    {"id": "2", "nombre": "Entregables", "roles": ("marketing", "legal", "lider-tecnico"), "modelo": "alto",
     "archivo": "ficha/", "lee": "references/ficha.md y references/legal.md"},
    {"id": "4", "nombre": "Medición después de publicar", "roles": ("analista-datos", "jefe-producto"),
     "modelo": "intermedio", "archivo": "4-medicion-<fecha>.md", "lee": "references/medicion.md"},
]
SESION = {s["id"]: s for s in SESIONES}
ORDEN_SESIONES = [s["id"] for s in SESIONES]
INVESTIGACION = ("1a", "1b", "1c")
SIN_REVISION = ("0", "1d", "4")  # la 0 es el encargo; la 1d y la 4 terminan en una puerta y las califica el juez
DEPENDE = {"0": [], "1a": ["0"], "1b": ["0"], "1c": ["0"], "1d": ["1a", "1b", "1c"], "P1": ["1d"], "2": ["P1"],
           "P2": ["2"]}
PUERTAS = {1: "Plan", 2: "Listo para publicar", 3: "Medición"}
ETAPA_PUERTA = {1: ("1a", "1b", "1c", "1d"), 2: ("2",), 3: ("4",)}
OMITIDAS = {"version-nueva": ("1a", "1c"), "medicion": ("1a", "1b", "1c", "1d", "2")}

RUBRICA_COMUN = (
    ("R1", "Fuentes oficiales: cada política, ley o término citado lleva su fuente y su fecha o versión"),
    ("R2", "Nada inventado: lo que se afirma del código sale de la detección o de una lectura del código"),
    ("R3", "El encargo: respeta las tiendas, los países, los idiomas y el objetivo del dueño"),
    ("R4", "Revisiones: las observaciones del revisor quedaron resueltas o explicadas"),
)
RUBRICA_PUERTA = {
    1: (("P1-1", "Lo que arriesga un strike va primero en el plan"),
        ("P1-2", "Cada bloqueante y cada riesgo tiene su corrección y su urgencia"),
        ("P1-3", "La ficha se compara con los competidores reales de la búsqueda"),
        ("P1-4", "Hay métricas con umbrales o una línea base para medir"),
        ("P1-5", "Cada mejora de visibilidad (ASO y SEO) alta o media tiene su decisión, con el estándar vigente")),
    2: (("P2-1", "El checklist automático está completo"),
        ("P2-2", "La declaración de datos y la política de privacidad coinciden con el código"),
        ("P2-3", "Los textos de la ficha caben en los límites y cumplen las políticas de metadatos"),
        ("P2-4", "Los avisos de «revisar con un abogado» están listados"),
        ("P2-5", "Las tareas de código tienen su motivo y su urgencia")),
    3: (("P3-1", "Cada métrica tiene su origen y su fecha"),
        ("P3-2", "La comparación con los umbrales está completa (lo que falta queda sin dato, no en contra)"),
        ("P3-3", "La decisión se sigue de los umbrales")),
}
VALORES_RUBRICA = {"cumple": "cumple", "reservas": "cumple con reservas", "no": "no cumple"}
VEREDICTOS = {1: ("seguir", "reciclar", "pausar"), 2: ("seguir", "reciclar", "pausar"),
              3: ("seguir", "iterar", "retirar")}
NOMBRE_VEREDICTO = {"seguir": ("Seguir", "bien", "🟢"), "reciclar": ("Reciclar", "aviso", "🟡"),
                    "pausar": ("Pausar", "neutro", "⏸"), "iterar": ("Iterar", "aviso", "🔁"),
                    "retirar": ("Retirar", "mal", "🔴")}

TIPOS_FUENTE = {"oficial": "oficial (política, ley o términos)", "terceros": "análisis de terceros",
                "medido": "dato medido", "usuario": "opinión de usuarios", "codigo": "lectura del código",
                "tienda": "ficha pública de una tienda"}
TEMAS = {"permisos": "Permisos", "datos": "Declaración de datos", "anuncios": "Anuncios y consentimiento",
         "pagos": "Pagos", "terceros": "APIs y contenidos de terceros", "cuenta": "Cuenta de desarrollador",
         "clasificacion": "Clasificación y público objetivo", "marcas": "Marcas y propiedad intelectual",
         "privacidad": "Política de privacidad", "ley": "Ley de protección de datos", "tecnico": "Revisión técnica",
         "otro": "Otro"}
ESTADOS_FILA = {"cumple": ("cumple", "bien"), "riesgo": ("riesgo", "aviso"), "bloqueante": ("bloqueante", "mal"),
                "no-aplica": ("no aplica", "neutro")}
URGENCIAS = ("alta", "media", "baja")
DONDE = {"codigo": "el código (tarea para hb-implement)", "ficha": "la ficha", "consola": "la consola de la tienda",
         "documentos": "los documentos legales", "cuenta": "la cuenta de desarrollador", "otro": "otro"}

# Las categorías de datos de la declaración de Google Play y la etiqueta de Apple, con las palabras que la política de
# privacidad usa para nombrarlas (en español y en inglés, sin acentos).
DATOS = {
    "ubicacion": ("Ubicación precisa", ("ubicacion", "location")),
    "ubicacion-aproximada": ("Ubicación aproximada", ("ubicacion", "location")),
    "informacion-personal": ("Información personal (nombre, correo, id de usuario)",
                             ("correo", "nombre", "email", "e-mail", "name", "informacion personal",
                              "personal information")),
    "financiera": ("Información financiera (compras)", ("compra", "pago", "purchase", "payment")),
    "salud": ("Salud y actividad física", ("salud", "health", "actividad fisica", "fitness")),
    "mensajes": ("Mensajes", ("mensaje", "message")),
    "fotos-videos": ("Fotos y videos", ("foto", "video", "photo", "imagen", "image")),
    "audio": ("Audio", ("audio", "voz", "voice", "microfono", "microphone")),
    "archivos": ("Archivos y documentos", ("archivo", "documento", "file", "document")),
    "calendario": ("Calendario", ("calendario", "calendar")),
    "contactos": ("Contactos", ("contacto", "contact")),
    "actividad-app": ("Actividad en la app", ("uso de la app", "actividad", "interaccion", "usage", "activity",
                                              "interaction")),
    "navegacion": ("Historial de navegación web", ("navegacion", "browsing")),
    "info-app-rendimiento": ("Información y rendimiento de la app (fallos y diagnósticos)",
                             ("fallo", "error", "diagnostic", "crash", "rendimiento", "performance")),
    "ids-dispositivo": ("Dispositivo u otros identificadores",
                        ("identificador", "identifier", "id de publicidad", "advertising id", "id del dispositivo",
                         "device id")),
    "almacenamiento-local": ("Datos guardados solo en el dispositivo",
                             ("en el dispositivo", "en tu dispositivo", "on your device", "on the device",
                              "localmente", "locally")),
}
PERMISOS_DATOS = {
    "ACCESS_FINE_LOCATION": "ubicacion", "ACCESS_COARSE_LOCATION": "ubicacion-aproximada",
    "ACCESS_BACKGROUND_LOCATION": "ubicacion", "READ_CONTACTS": "contactos", "CAMERA": "fotos-videos",
    "RECORD_AUDIO": "audio", "READ_CALENDAR": "calendario", "READ_MEDIA_IMAGES": "fotos-videos",
    "READ_MEDIA_VIDEO": "fotos-videos", "READ_MEDIA_AUDIO": "audio", "READ_EXTERNAL_STORAGE": "archivos",
    "BODY_SENSORS": "salud", "ACTIVITY_RECOGNITION": "salud", "READ_SMS": "mensajes", "AD_ID": "ids-dispositivo",
    "GET_ACCOUNTS": "informacion-personal",
    # iOS: las claves NS…UsageDescription de Info.plist
    "NSLocationWhenInUseUsageDescription": "ubicacion", "NSLocationAlwaysAndWhenInUseUsageDescription": "ubicacion",
    "NSContactsUsageDescription": "contactos", "NSCameraUsageDescription": "fotos-videos",
    "NSPhotoLibraryUsageDescription": "fotos-videos", "NSMicrophoneUsageDescription": "audio",
    "NSCalendarsUsageDescription": "calendario", "NSHealthShareUsageDescription": "salud",
    "NSUserTrackingUsageDescription": "ids-dispositivo",
}
# Permisos que Google Play revisa con una política propia y piden una declaración en la consola
PERMISOS_SENSIBLES = ("ACCESS_BACKGROUND_LOCATION", "QUERY_ALL_PACKAGES", "MANAGE_EXTERNAL_STORAGE", "READ_SMS",
                      "SEND_SMS", "RECEIVE_SMS", "READ_CALL_LOG", "WRITE_CALL_LOG", "PROCESS_OUTGOING_CALLS",
                      "REQUEST_INSTALL_PACKAGES", "SYSTEM_ALERT_WINDOW", "USE_EXACT_ALARM", "SCHEDULE_EXACT_ALARM",
                      "BIND_ACCESSIBILITY_SERVICE", "USE_FULL_SCREEN_INTENT", "READ_MEDIA_IMAGES", "READ_MEDIA_VIDEO",
                      "FOREGROUND_SERVICE_LOCATION", "FOREGROUND_SERVICE_CAMERA", "FOREGROUND_SERVICE_MICROPHONE",
                      "FOREGROUND_SERVICE_MEDIA_PROJECTION", "FOREGROUND_SERVICE_SPECIAL_USE", "BIND_VPN_SERVICE",
                      "REQUEST_DELETE_PACKAGES", "READ_CONTACTS", "WRITE_CONTACTS")

# El catálogo de SDKs: (ecosistema, nombre o prefijo, id, nombre visible, categoría, datos que recoge o envía, nota).
# maven: group:name de Gradle (prefijo); pod: CocoaPods o Swift Package; npm: package.json; pub: pubspec.yaml.
CATEGORIAS_SDK = {"anuncios": "anuncios", "analitica": "analítica", "errores": "errores", "pagos": "pagos",
                  "cuentas": "inicio de sesión y cuentas", "notificaciones": "notificaciones",
                  "atribucion": "atribución de instalaciones", "ubicacion": "ubicación", "mapas": "mapas",
                  "backend": "backend", "consentimiento": "consentimiento", "depuracion": "depuración",
                  "simulacion": "respuestas simuladas", "registro-red": "registro del tráfico de red",
                  "sin-efecto": "versión vacía (no-op)", "red": "red", "imagenes": "imágenes",
                  "almacenamiento": "almacenamiento local"}
DESARROLLO = ("depuracion", "simulacion", "registro-red")  # en la versión publicada: el líder técnico lo revisa
_AD = ("ids-dispositivo", "ubicacion-aproximada", "actividad-app", "info-app-rendimiento")
_AN = ("ids-dispositivo", "actividad-app", "info-app-rendimiento")
_ER = ("info-app-rendimiento", "ids-dispositivo")
SDKS = (
    ("maven", "com.google.android.gms:play-services-ads", "admob", "Google AdMob", "anuncios", _AD, ""),
    ("maven", "com.google.android.ump", "ump", "Google UMP (consentimiento)", "consentimiento", (), ""),
    ("maven", "com.google.firebase:firebase-analytics", "firebase-analytics", "Firebase Analytics", "analitica", _AN,
     ""),
    ("maven", "com.google.firebase:firebase-crashlytics", "crashlytics", "Firebase Crashlytics", "errores", _ER, ""),
    ("maven", "com.google.firebase:firebase-auth", "firebase-auth", "Firebase Authentication", "cuentas",
     ("informacion-personal", "ids-dispositivo"), ""),
    ("maven", "com.google.firebase:firebase-messaging", "fcm", "Firebase Cloud Messaging", "notificaciones",
     ("ids-dispositivo",), ""),
    ("maven", "com.google.firebase:firebase-firestore", "firestore", "Cloud Firestore", "backend",
     ("informacion-personal",), "lo que envía depende de lo que la app guarde"),
    ("maven", "com.android.billingclient", "play-billing", "Google Play Billing", "pagos", ("financiera",), ""),
    ("maven", "com.revenuecat.purchases", "revenuecat", "RevenueCat", "pagos", ("financiera", "ids-dispositivo"), ""),
    ("maven", "com.facebook.android", "meta-sdk", "Meta (Facebook) SDK", "analitica", _AN, ""),
    ("maven", "com.google.android.gms:play-services-auth", "google-sign-in", "Google Sign-In", "cuentas",
     ("informacion-personal",), ""),
    ("maven", "androidx.credentials", "credential-manager", "Credential Manager", "cuentas",
     ("informacion-personal",), ""),
    ("maven", "com.google.android.gms:play-services-location", "location", "Ubicación de Google Play Services",
     "ubicacion", ("ubicacion",), ""),
    ("maven", "com.google.android.gms:play-services-maps", "maps", "Google Maps", "mapas", ("ubicacion-aproximada",),
     ""),
    ("maven", "io.sentry", "sentry", "Sentry", "errores", _ER, ""),
    ("maven", "com.onesignal", "onesignal", "OneSignal", "notificaciones", ("ids-dispositivo",), ""),
    ("maven", "com.appsflyer", "appsflyer", "AppsFlyer", "atribucion", _AN, ""),
    ("maven", "com.adjust.sdk", "adjust", "Adjust", "atribucion", _AN, ""),
    ("maven", "com.amplitude", "amplitude", "Amplitude", "analitica", _AN, ""),
    ("maven", "com.mixpanel", "mixpanel", "Mixpanel", "analitica", _AN, ""),
    ("maven", "com.applovin", "applovin", "AppLovin", "anuncios", _AD, ""),
    ("maven", "com.unity3d.ads", "unity-ads", "Unity Ads", "anuncios", _AD, ""),
    ("maven", "com.ironsource", "ironsource", "ironSource", "anuncios", _AD, ""),
    ("maven", "com.github.chuckerteam.chucker:library-no-op", "chucker-no-op", "Chucker (no-op)", "sin-efecto", (),
     "la versión vacía: no registra nada"),
    ("maven", "com.github.chuckerteam.chucker:library", "chucker", "Chucker", "depuracion", (),
     "guarda el tráfico HTTP en el dispositivo y lo muestra en una notificación"),
    ("maven", "com.squareup.leakcanary", "leakcanary", "LeakCanary", "depuracion", (), ""),
    ("maven", "com.github.mirrajabi:okhttp-json-mock", "okhttp-json-mock", "okhttp-json-mock", "simulacion", (),
     "respuestas simuladas para desarrollo"),
    ("maven", "com.squareup.okhttp3:mockwebserver", "mockwebserver", "MockWebServer", "simulacion", (), ""),
    ("maven", "com.squareup.okhttp3:logging-interceptor", "okhttp-logging", "OkHttp logging interceptor",
     "registro-red", (), "en la versión publicada debe quedar apagado (nivel NONE)"),
    ("maven", "com.squareup.retrofit2", "retrofit", "Retrofit", "red", (), ""),
    ("maven", "com.squareup.okhttp3:okhttp", "okhttp", "OkHttp", "red", (), ""),
    ("maven", "io.ktor", "ktor", "Ktor", "red", (), ""),
    ("maven", "io.coil-kt", "coil", "Coil", "imagenes", (), ""),
    ("maven", "com.github.bumptech.glide", "glide", "Glide", "imagenes", (), ""),
    ("maven", "androidx.datastore", "datastore", "DataStore", "almacenamiento", (), ""),
    ("maven", "androidx.room", "room", "Room", "almacenamiento", (), ""),
    ("pod", "Google-Mobile-Ads-SDK", "admob", "Google AdMob", "anuncios", _AD, ""),
    ("pod", "GoogleMobileAds", "admob", "Google AdMob", "anuncios", _AD, ""),
    ("pod", "swift-package-manager-google-mobile-ads", "admob", "Google AdMob", "anuncios", _AD, ""),
    ("pod", "FirebaseAnalytics", "firebase-analytics", "Firebase Analytics", "analitica", _AN, ""),
    ("pod", "FirebaseCrashlytics", "crashlytics", "Firebase Crashlytics", "errores", _ER, ""),
    ("pod", "firebase-ios-sdk", "firebase", "Firebase", "analitica", _AN, "revisa qué productos de Firebase se usan"),
    ("pod", "Sentry", "sentry", "Sentry", "errores", _ER, ""),
    ("pod", "sentry-cocoa", "sentry", "Sentry", "errores", _ER, ""),
    ("pod", "RevenueCat", "revenuecat", "RevenueCat", "pagos", ("financiera", "ids-dispositivo"), ""),
    ("pod", "purchases-ios", "revenuecat", "RevenueCat", "pagos", ("financiera", "ids-dispositivo"), ""),
    ("pod", "FBSDKCoreKit", "meta-sdk", "Meta (Facebook) SDK", "analitica", _AN, ""),
    ("pod", "facebook-ios-sdk", "meta-sdk", "Meta (Facebook) SDK", "analitica", _AN, ""),
    ("pod", "OneSignal", "onesignal", "OneSignal", "notificaciones", ("ids-dispositivo",), ""),
    ("pod", "OneSignalXCFramework", "onesignal", "OneSignal", "notificaciones", ("ids-dispositivo",), ""),
    ("pod", "AppsFlyerFramework", "appsflyer", "AppsFlyer", "atribucion", _AN, ""),
    ("pod", "GoogleSignIn", "google-sign-in", "Google Sign-In", "cuentas", ("informacion-personal",), ""),
    ("pod", "Alamofire", "alamofire", "Alamofire", "red", (), ""),
    ("pod", "Kingfisher", "kingfisher", "Kingfisher", "imagenes", (), ""),
    ("npm", "firebase", "firebase", "Firebase", "analitica", _AN, "revisa qué productos de Firebase se usan"),
    ("npm", "@react-native-firebase/analytics", "firebase-analytics", "Firebase Analytics", "analitica", _AN, ""),
    ("npm", "@react-native-firebase/crashlytics", "crashlytics", "Firebase Crashlytics", "errores", _ER, ""),
    ("npm", "react-native-google-mobile-ads", "admob", "Google AdMob", "anuncios", _AD, ""),
    ("npm", "react-native-purchases", "revenuecat", "RevenueCat", "pagos", ("financiera", "ids-dispositivo"), ""),
    ("npm", "@sentry/", "sentry", "Sentry", "errores", _ER, ""),
    ("npm", "react-ga4", "google-analytics", "Google Analytics", "analitica", _AN, ""),
    ("npm", "@next/third-parties", "google-analytics", "Google Analytics (next/third-parties)", "analitica", _AN, ""),
    ("npm", "@vercel/analytics", "vercel-analytics", "Vercel Analytics", "analitica", ("actividad-app",), ""),
    ("npm", "posthog-js", "posthog", "PostHog", "analitica", _AN, ""),
    ("npm", "mixpanel-browser", "mixpanel", "Mixpanel", "analitica", _AN, ""),
    ("npm", "@amplitude/analytics-browser", "amplitude", "Amplitude", "analitica", _AN, ""),
    ("npm", "@stripe/stripe-js", "stripe", "Stripe", "pagos", ("financiera", "informacion-personal"), ""),
    ("npm", "stripe", "stripe", "Stripe", "pagos", ("financiera", "informacion-personal"), ""),
    ("npm", "next-auth", "next-auth", "NextAuth.js", "cuentas", ("informacion-personal",), ""),
    ("npm", "@auth0/", "auth0", "Auth0", "cuentas", ("informacion-personal",), ""),
    ("npm", "@supabase/supabase-js", "supabase", "Supabase", "backend", ("informacion-personal",),
     "lo que envía depende de lo que la app guarde"),
    ("pub", "google_mobile_ads", "admob", "Google AdMob", "anuncios", _AD, ""),
    ("pub", "firebase_analytics", "firebase-analytics", "Firebase Analytics", "analitica", _AN, ""),
    ("pub", "firebase_crashlytics", "crashlytics", "Firebase Crashlytics", "errores", _ER, ""),
    ("pub", "firebase_auth", "firebase-auth", "Firebase Authentication", "cuentas",
     ("informacion-personal", "ids-dispositivo"), ""),
    ("pub", "in_app_purchase", "iap", "Compras dentro de la app", "pagos", ("financiera",), ""),
    ("pub", "purchases_flutter", "revenuecat", "RevenueCat", "pagos", ("financiera", "ids-dispositivo"), ""),
    ("pub", "sentry_flutter", "sentry", "Sentry", "errores", _ER, ""),
)
# Los servicios de terceros que la app llama o cuyos datos muestra: (id, nombre, hosts o palabras en el código,
# términos, qué atribución piden, qué dicen del uso comercial). Los textos dicen qué verificar: legal lee los términos
# vigentes y los cita con su fecha.
SERVICIOS = (
    ("tmdb", "TMDB (The Movie Database)", ("themoviedb.org", "tmdb.org"),
     "https://www.themoviedb.org/api-terms-of-use",
     "un logo aprobado de TMDB (menos destacado que la marca de la app) y el aviso «This application uses TMDB and the "
     "TMDB APIs but is not endorsed, certified, or otherwise approved by TMDB» (o su traducción) en Acerca de o "
     "Créditos",
     "verifica en los términos vigentes si el uso comercial (por ejemplo, con anuncios) pide un acuerdo con TMDB"),
    ("justwatch", "JustWatch", ("justwatch", "watch/providers"),
     "https://support.justwatch.com/article/just-watchs-terms-of-use",
     "la atribución a JustWatch donde se muestran las plataformas (la piden los términos de TMDB para watch/providers)",
     "verifica si sus datos permiten el uso comercial sin un acuerdo con JustWatch"),
    ("openai", "OpenAI", ("api.openai.com",), "https://openai.com/policies/terms-of-use", "", ""),
    ("anthropic", "Anthropic", ("api.anthropic.com",), "https://www.anthropic.com/legal/commercial-terms", "", ""),
    ("google-maps", "Google Maps Platform", ("maps.googleapis.com",), "https://cloud.google.com/maps-platform/terms",
     "el logo y los avisos de Google en el mapa", ""),
    ("youtube", "YouTube API", ("youtube.com/", "googleapis.com/youtube"), "https://developers.google.com/youtube/terms",
     "", ""),
    ("spotify", "Spotify Web API", ("api.spotify.com",), "https://developer.spotify.com/terms", "", ""),
    ("openweather", "OpenWeather", ("openweathermap.org",), "https://openweather.co.uk/storage/app/media/Terms",
     "la atribución a OpenWeather", ""),
    ("firebase-backend", "Firebase (backend)", ("firebaseio.com", "firestore.googleapis.com"),
     "https://firebase.google.com/terms", "", ""),
    ("supabase-backend", "Supabase (backend)", ("supabase.co",), "https://supabase.com/terms", "", ""),
)
# Lo que la atribución de un servicio pide ver en la interfaz: el aviso (en los textos) y el logo (un recurso con su
# nombre). Sin estas pistas, basta con que el servicio se nombre en la interfaz.
ATRIBUCION_UI = {"tmdb": {"aviso": r"not endorsed|not (?:been )?certified|no est[aá] (?:avalad|respaldad|certificad)|"
                                   r"sin (?:estar )?(?:avalad|respaldad|certificad)|n[aã]o (?:é|e) (?:endossad|"
                                   r"certificad)", "logo": r"tmdb|themoviedb"}}
RECURSOS_GRAFICOS = (".png", ".webp", ".svg", ".jpg", ".jpeg", ".xml", ".pdf")
# Hosts que aparecen en el código y no son servicios que reciban datos de la app
HOSTS_IGNORADOS = ("schemas.android.com", "www.w3.org", "w3.org", "apache.org", "www.apache.org", "example.com",
                   "example.org", "localhost", "developer.android.com", "developer.apple.com", "play.google.com",
                   "apps.apple.com", "github.com", "raw.githubusercontent.com", "schemas.microsoft.com",
                   "xmlpull.org", "ns.adobe.com", "purl.org", "json-schema.org", "www.apple.com", "apple.com",
                   "maven.google.com", "jitpack.io", "gradle.org", "kotlinlang.org", "goo.gl", "plugins.gradle.org",
                   "creativecommons.org", "opensource.org", "www.gnu.org", "reactjs.org", "nextjs.org", "vercel.com",
                   "fonts.googleapis.com", "fonts.gstatic.com", "support.google.com", "policies.google.com")
CODIGO = (".kt", ".kts", ".java", ".swift", ".m", ".mm", ".dart", ".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte",
          ".html", ".xml", ".strings", ".json", ".plist")
SALTAR = ("node_modules", "build", "dist", ".gradle", ".git", "Pods", "DerivedData", ".idea", ".kotlin", "venv",
          ".venv", "__pycache__", "reports", "launch", "product", ".next", "out", "coverage", "fastlane", ".dart_tool",
          "generated", "test", "tests", "androidTest", "__tests__", "testFixtures", "debug", "UITests", "Tests",
          "mocks", "mock", "fixtures", "docs")
ALMACENAMIENTO = (("DataStore", r"\bdataStore\b|preferencesDataStore|DataStore<"),
                  ("SharedPreferences", r"getSharedPreferences|SharedPreferences\b"),
                  ("Room", r"@Database\b|Room\.databaseBuilder"), ("SQLite", r"SQLiteOpenHelper|sqflite"),
                  ("UserDefaults", r"\bUserDefaults\b"), ("Core Data", r"NSPersistentContainer|NSManagedObject"),
                  ("SwiftData", r"@Model\b|ModelContainer"), ("localStorage", r"\blocalStorage\b"),
                  ("IndexedDB", r"\bindexedDB\b"), ("Keychain", r"SecItemAdd|Keychain"),
                  ("Archivos", r"openFileOutput|FileManager\.default"))

# Los campos de la ficha de cada tienda: (id, nombre, límite de caracteres). Las palabras clave de App Store cuentan
# bytes, no caracteres.
CAMPOS_FICHA = {
    "google-play": (("titulo", "Título", 30), ("descripcion-corta", "Descripción corta", 80),
                    ("descripcion", "Descripción completa", 4000), ("notas", "Notas de la versión", 500)),
    "app-store": (("nombre", "Nombre", 30), ("subtitulo", "Subtítulo", 30), ("texto-promocional", "Texto promocional",
                                                                            170),
                  ("descripcion", "Descripción", 4000), ("palabras-clave", "Palabras clave", 100),
                  ("notas", "Novedades de esta versión", 4000)),
    "web": (("titulo", "Título (title)", 60), ("descripcion", "Descripción (meta description)", 160),
            ("nombre", "Nombre (name del manifiesto)", 45), ("nombre-corto", "Nombre corto (short_name)", 12)),
}
# Google no fija un límite para el título ni para la meta description de una web: corta lo que no cabe en el
# resultado. Pasarse es un aviso, no un error.
LIMITE_BLANDO = {("web", "titulo"), ("web", "descripcion")}
OBLIGATORIOS_FICHA = {"google-play": ("titulo", "descripcion-corta", "descripcion"),
                      "app-store": ("nombre", "subtitulo", "descripcion", "palabras-clave"),
                      "web": ("titulo", "descripcion")}
TITULOS_CAMPO = {"titulo": "titulo", "title": "titulo", "descripcioncorta": "descripcion-corta",
                 "shortdescription": "descripcion-corta", "descripcioncompleta": "descripcion",
                 "descripcion": "descripcion", "fulldescription": "descripcion", "description": "descripcion",
                 "notasdelaversion": "notas", "notas": "notas", "novedades": "notas",
                 "novedadesdeestaversion": "notas", "releasenotes": "notas", "whatsnew": "notas", "nombre": "nombre",
                 "name": "nombre", "subtitulo": "subtitulo", "subtitle": "subtitulo",
                 "textopromocional": "texto-promocional", "promotionaltext": "texto-promocional",
                 "palabrasclave": "palabras-clave", "keywords": "palabras-clave", "nombrecorto": "nombre-corto",
                 "shortname": "nombre-corto", "guiondecapturas": "capturas", "capturas": "capturas",
                 "screenshots": "capturas", "palabrasobjetivo": "objetivo", "palabrasclaveobjetivo": "objetivo",
                 "busquedasobjetivo": "objetivo", "targetkeywords": "objetivo"}
# Lo que la política de metadatos de Google Play no permite en el título (y desaconseja en la descripción corta):
# rango, rendimiento, precio o promoción, y llamados a la acción.
PALABRAS_PROMOCION = r"(#\s?1\b|\bn[º°o]\.?\s?1\b|\btop\b|\bbest\b|\bmejor(es)?\b|\bgratis\b|\bfree\b|\boferta\b|" \
                     r"\bsale\b|\bdescuento\b|\bdiscount\b|\bhot\b|\bdescarga ya\b|\bdownload now\b|" \
                     r"\binstala ya\b|\bapp del a[nñ]o\b|\bsin anuncios\b|\bno ads\b|\bad[- ]free\b)"
# «Nuevo» es promoción si habla de la app («¡Nueva!»), no si es parte del nicho («estrenos nuevos», «new releases»):
# va como aviso, para que lo decida quien escribe la ficha
PALABRA_NUEVO = r"\b(nuevo|nueva|new)\b"
# Palabras comunes que no cuentan como relleno de palabras clave
VACIAS = {"your", "with", "from", "that", "this", "have", "they", "them", "what", "when", "where", "will", "more",
          "para", "como", "esta", "este", "estos", "estas", "todo", "toda", "todos", "todas", "tiene", "puedes",
          "donde", "cuando", "sobre", "entre", "desde", "pero", "porque", "tambien", "mucho", "cada", "sobre",
          "voce", "seus", "suas", "pelo", "pela", "isso", "tambem", "sein", "ihre", "eine", "einen", "pour", "avec",
          "vous", "votre", "dans", "plus"}
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️]")
MARCAS_COMUNES = ("Netflix", "Disney+", "Disney Plus", "HBO", "HBO Max", "Prime Video", "Amazon", "Apple TV", "YouTube",
                  "Spotify", "Google", "WhatsApp", "Instagram", "TikTok", "Facebook", "Uber")
AVISO_NO_OFICIAL = ("no esta afiliad", "no es oficial", "no es una app oficial", "not affiliated", "not endorsed",
                    "unofficial", "no oficial", "sin afiliacion", "no avalad", "independiente")

# Las métricas que se leen de los CSV de las consolas: id → (nombre, cómo se agrega en un período, encabezados)
METRICAS = {
    "instalaciones": ("Instalaciones", "suma", ("dailyuserinstalls", "userinstalls", "dailydeviceinstalls",
                                                "installs", "instalaciones", "appunits", "firsttimedownloads",
                                                "descargas", "downloads", "installations", "newusers")),
    "desinstalaciones": ("Desinstalaciones", "suma", ("dailyuseruninstalls", "useruninstalls",
                                                      "dailydeviceuninstalls", "uninstalls", "desinstalaciones",
                                                      "deletions")),
    "activos": ("Usuarios activos", "ultimo", ("activedeviceinstalls", "monthlyactiveusers", "activedevices",
                                               "activeusers", "usuariosactivos", "activos", "dau", "mau")),
    "nota": ("Nota media", "ultimo", ("totalaveragerating", "averagerating", "rating", "nota", "valoracionmedia",
                                      "calificacion")),
    "resenas": ("Reseñas nuevas", "suma", ("reviews", "resenas", "numberofratings", "ratingscount")),
    "cierres": ("Cierres (crashes)", "suma", ("dailycrashes", "crashes", "cierres", "fallos")),
    "anr": ("ANR", "suma", ("dailyanrs", "anrs", "anr")),
    "sesiones": ("Sesiones", "suma", ("sessions", "sesiones")),
    "ingresos": ("Ingresos", "suma", ("revenue", "proceeds", "earnings", "estimatedearnings", "ingresos", "sales")),
    "retencion_d1": ("Retención al día 1", "promedio", ("d1retention", "day1retention", "retentiond1",
                                                        "retenciond1", "retencionaldia1")),
    "retencion_d7": ("Retención al día 7", "promedio", ("d7retention", "day7retention", "retentiond7",
                                                        "retenciond7", "retencionaldia7")),
    "retencion_d30": ("Retención al día 30", "promedio", ("d30retention", "day30retention", "retentiond30",
                                                          "retenciond30", "retencionaldia30")),
    "tasa_cierres": ("Tasa de cierres (usuarios afectados)", "promedio", ("userperceivedcrashrate", "usercrashrate",
                                                                         "crashrate", "tasadecierres")),
    "tasa_anr": ("Tasa de ANR (usuarios afectados)", "promedio", ("userperceivedanrrate", "useranrrate", "anrrate",
                                                                 "tasadeanr")),
    "visitantes_ficha": ("Visitantes de la ficha", "suma", ("storelistingvisitors", "uniqueproductpageviews",
                                                           "productpageviews", "visitantesdelaficha")),
    "adquisiciones_ficha": ("Instalaciones desde la ficha", "suma", ("storelistingacquisitions",
                                                                    "adquisicionesdelaficha")),
    "conversion_ficha": ("Conversión de la ficha (CTR)", "promedio", ("storelistingconversionrate",
                                                                     "storelistingctr", "conversionrate",
                                                                     "tasadeconversion")),
    "clics": ("Clics en Google", "suma", ("clicks", "clics")),
    "impresiones_tienda": ("Impresiones en la tienda", "suma", ("uniqueimpressions", "impresionesunicas",
                                                                 "storeimpressions")),
    "impresiones": ("Impresiones en Google", "suma", ("impressions", "impresiones")),
    "ctr": ("CTR en Google", "promedio", ("ctr",)),
    "posicion": ("Posición media en Google", "promedio", ("averageposition", "position", "posicionmedia",
                                                         "posicion")),
    "lcp": ("LCP, p75 (segundos)", "ultimo", ("largestcontentfulpaint", "lcp")),
    "inp": ("INP, p75 (milisegundos)", "ultimo", ("interactiontonextpaint", "inp")),
    "cls": ("CLS, p75", "ultimo", ("cumulativelayoutshift", "cls")),
}
ORIGENES_UMBRAL = {"prd": "el PRD de hb-product", "linea-base": "la línea base", "encargo": "el encargo del dueño",
                   "estandar": "el estándar de la tienda o de Google (Android vitals, Core Web Vitals), con su fuente",
                   "supuesto": "un supuesto (sin dato del dueño ni del PRD)"}
ORIGENES_DATO = {"csv": "CSV de la consola", "api": "API de la consola", "ficha": "ficha pública",
                 "manual": "dato del dueño"}


class Fallo(Exception):
    """Un error que se le explica al usuario, sin traza."""


# ---------------------------------------------------------------------------------------------------------------
# Utilidades

def hoy():
    """La fecha de hoy; `HB_LAUNCH_HOY=AAAA-MM-DD` la fija (para los tests y para reproducir un veredicto)."""
    texto = os.environ.get("HB_LAUNCH_HOY")
    if texto:
        try:
            return datetime.strptime(texto, "%Y-%m-%d").date()
        except ValueError:
            raise Fallo("HB_LAUNCH_HOY debe ser AAAA-MM-DD, no '%s'" % texto)
    return date.today()


def ahora():
    return "%sT%s" % (hoy().isoformat(), datetime.now().strftime("%H:%M"))


def origen():
    """Desde dónde se corrió el comando, solo si consta: Claude Code y otros agentes marcan los shells que abren."""
    if os.environ.get("CLAUDECODE") == "1":
        return "chat de Claude Code"
    agente = re.sub(r"[^\w.-]+", " ", os.environ.get("AI_AGENT") or "").strip()[:40]
    return "chat (%s)" % agente if agente else ""


def plano(texto):
    """Minúsculas y sin acentos, con los espacios: para buscar una palabra en un texto."""
    texto = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"\s+", " ", texto)


def normal(texto):
    """Minúsculas, sin acentos y solo letras y números: para comparar encabezados y nombres."""
    return re.sub(r"[^a-z0-9]+", "", plano(texto))


def lista(texto):
    return [parte.strip() for parte in str(texto or "").split(",") if parte.strip()]


def plural(cantidad, singular, plural_=None):
    if plural_ is None:
        plural_ = singular + ("s" if singular[-1] in "aeiouáéíóú" else "es")
    return "%s %s" % (cantidad, singular if cantidad == 1 else plural_)


def y_lista(elementos, conector="y"):
    elementos = [str(e) for e in elementos]
    if len(elementos) <= 1:
        return "".join(elementos)
    return "%s %s %s" % (", ".join(elementos[:-1]), conector, elementos[-1])


def numero(valor):
    """1234.5 → '1 234,5'; un entero, sin decimales; una tasa menor que 1, con dos decimales."""
    if valor is None:
        return "—"
    if abs(valor - round(valor)) < 0.005 and abs(valor) >= 1:
        return "{:,.0f}".format(valor).replace(",", " ")
    return ("{:,.%df}" % (2 if abs(valor) >= 1 else 3)).format(valor).replace(",", " ").replace(".", ",").rstrip(
        "0").rstrip(",")


def leer_json(ruta, defecto=None):
    try:
        with open(str(ruta), encoding="utf-8") as archivo:
            return json.load(archivo)
    except FileNotFoundError:
        return defecto
    except ValueError as error:
        raise Fallo("%s no es JSON válido (%s). Corrígelo o recupéralo antes de seguir." % (ruta, error))


def escribir(ruta, texto):
    """Escritura atómica: nunca deja un archivo a medias si el proceso se corta."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.name + ".tmp%d" % os.getpid())
    temporal.write_text(texto, encoding="utf-8")
    os.replace(str(temporal), str(ruta))


def leer_texto(ruta):
    try:
        return Path(ruta).read_text(encoding="utf-8", errors="replace")
    except (OSError, ValueError):
        return ""


@contextlib.contextmanager
def bloqueo(carpeta):
    """Un candado por carpeta: varias sesiones en paralelo nunca escriben a la vez."""
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / CANDADO
    limite = time.time() + 20
    while True:
        try:
            os.close(os.open(str(ruta), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            try:
                if time.time() - ruta.stat().st_mtime > 60:  # lo dejó un proceso que se cortó
                    ruta.unlink()
                    continue
            except OSError:
                continue
            if time.time() > limite:
                raise Fallo("Otra sesión está escribiendo en %s. Vuelve a intentar en unos segundos; si nadie más "
                            "está trabajando, borra %s." % (carpeta, ruta))
            time.sleep(0.05)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            ruta.unlink()


def raiz_git(inicio):
    for base in [inicio] + list(inicio.parents):
        if (base / ".git").exists():
            return base
    return None


def carpeta_de_agents(proyecto):
    """La carpeta que diga `Carpeta:` en la sección `## Lanzamiento` del AGENTS.md del proyecto, o None."""
    agents = proyecto / "AGENTS.md"
    if not agents.is_file():
        return None
    seccion = re.search(r"^## Lanzamiento[^\n]*\n(.*?)(?=^## |\Z)", leer_texto(agents), re.M | re.S)
    linea = seccion and re.search(r"^[\s*-]*\**Carpeta:?\**:?\s*`?([^`\n]+?)`?\s*$", seccion.group(1), re.M)
    return (proyecto / linea.group(1).strip()) if linea else None


def resolver(args):
    """(proyecto, carpeta) de un comando: --proyecto y --carpeta, o los de la carpeta, o los de la carpeta actual."""
    if getattr(args, "carpeta", None):
        carpeta = Path(os.path.abspath(os.path.expanduser(args.carpeta)))
        datos = leer_json(carpeta / REGISTRO) or {}
        if getattr(args, "proyecto", None):
            proyecto = Path(os.path.abspath(os.path.expanduser(args.proyecto)))
        elif datos.get("proyecto"):
            proyecto = Path(os.path.normpath(str(carpeta / datos["proyecto"])))
        else:
            proyecto = carpeta.parent
        return proyecto, carpeta
    if getattr(args, "proyecto", None):
        proyecto = Path(os.path.abspath(os.path.expanduser(args.proyecto)))
    else:
        actual = Path.cwd()
        if (actual / REGISTRO).is_file():  # se corre desde la carpeta del lanzamiento
            datos = leer_json(actual / REGISTRO) or {}
            return Path(os.path.normpath(str(actual / datos.get("proyecto", "..")))), actual
        proyecto = raiz_git(actual) or actual
    carpeta = carpeta_de_agents(proyecto) or proyecto / CARPETA_DEFECTO
    return proyecto, Path(os.path.abspath(str(carpeta)))


def orden(resto, carpeta):
    """El comando completo para el usuario: empieza con `cd <ruta absoluta> &&` y sirve en cualquier terminal."""
    return "cd %s && python3 -I %s %s --carpeta %s" % (shlex.quote(str(carpeta.parent)), shlex.quote(GUION), resto,
                                                    shlex.quote(str(carpeta)))


def nuevo_registro(proyecto, carpeta):
    return {"formato": FORMATO, "version": VERSION, "creado": ahora(),
            "proyecto": os.path.relpath(str(proyecto), str(carpeta)), "deteccion": None, "encargo": {},
            "supuestos": [], "sesiones": {}, "fuentes": {}, "hallazgos": {}, "filas": {}, "brechas": {}, "visibilidad": {},
            "declaraciones": {}, "publicadas": {}, "tareas": {}, "metricas": {"series": {}, "cargas": []},
            "umbrales": {}, "mediciones": [], "juicios": [], "decisiones": [], "publicaciones": [], "modelos": {}}


def cargar(carpeta, crear_en=None):
    datos = leer_json(carpeta / REGISTRO)
    if datos is None:
        if crear_en is not None:
            return nuevo_registro(crear_en, carpeta)
        raise Fallo("No hay ningún lanzamiento en %s. Empieza con `lanzamiento.py detectar --proyecto <ruta de la "
                    "app>` (crea la carpeta y lee el proyecto)." % carpeta)
    if datos.get("formato", 1) > FORMATO:
        raise Fallo("Esta carpeta la escribió una versión más nueva de hb-launch: actualiza la skill.")
    base = nuevo_registro(Path(carpeta.parent), carpeta)
    for clave, valor in base.items():
        datos.setdefault(clave, valor)
    return datos


def guardar(carpeta, datos):
    escribir(carpeta / REGISTRO, json.dumps(datos, ensure_ascii=False, indent=2) + "\n")


def siguiente_id(diccionario, prefijo):
    usados = [int(m.group(1)) for clave in diccionario for m in [re.match(r"%s-(\d+)$" % prefijo, clave)] if m]
    return "%s-%d" % (prefijo, max(usados or [0]) + 1)


def ids_validos(texto, universo, que):
    ids = [i.strip().upper() for i in re.split(r"[,\s]+", texto or "") if i.strip()]
    faltan = [i for i in ids if i not in universo]
    if faltan:
        raise Fallo("No existen est%s %s: %s" % ("e" if len(faltan) == 1 else "os", que, ", ".join(faltan)))
    return ids


def plantilla(nombre, reemplazos=None):
    texto = leer_texto(PLANTILLAS / nombre)
    for clave, valor in (reemplazos or {}).items():
        texto = texto.replace("{{%s}}" % clave, valor)
    return texto


def copiar_plantilla(carpeta, nombre, destino, reemplazos=None):
    """Copia una plantilla si el archivo todavía no existe; devuelve True si la copió."""
    ruta = carpeta / destino
    if ruta.exists():
        return False
    escribir(ruta, plantilla(nombre, reemplazos))
    return True


def pendientes_en(ruta):
    """Los marcadores `<por completar…>` que quedan en un archivo (o todos los de una carpeta)."""
    ruta = Path(ruta)
    archivos = sorted(ruta.rglob("*.md")) if ruta.is_dir() else [ruta]
    return [(a, n) for a in archivos for n, linea in enumerate(leer_texto(a).splitlines(), 1)
            if MARCA_PENDIENTE.search(linea)]


# ---------------------------------------------------------------------------------------------------------------
# Detección (§ 3): lee el proyecto sin modificarlo

SALTAR_RAIZ = ("launch", "product", "reports", "docs", "fastlane")


def recorrer(proyecto, extensiones=None, nombres=None, profundidad=9):
    """Los archivos del proyecto con esas extensiones o esos nombres, sin las carpetas de build, pruebas,
    dependencias ni las de hb-launch y hb-product."""
    base = len(proyecto.parts)
    for actual, carpetas, archivos in os.walk(str(proyecto)):
        ruta = Path(actual)
        nivel = len(ruta.parts) - base
        carpetas[:] = sorted(c for c in carpetas if not c.startswith(".") and c not in SALTAR
                             and not (nivel == 0 and c in SALTAR_RAIZ) and not c.endswith((".xcassets", ".lproj"))
                             and nivel < profundidad)
        for nombre in sorted(archivos):
            if (extensiones and nombre.endswith(extensiones)) or (nombres and nombre in nombres):
                yield ruta / nombre


def relativo(ruta, proyecto):
    try:
        return str(Path(ruta).relative_to(proyecto))
    except ValueError:
        return str(ruta)


def bloque_llaves(texto, inicio):
    """El contenido entre la llave que abre en `inicio` (o después) y la que la cierra."""
    abre = texto.find("{", inicio)
    if abre < 0:
        return ""
    nivel = 0
    for i in range(abre, len(texto)):
        if texto[i] == "{":
            nivel += 1
        elif texto[i] == "}":
            nivel -= 1
            if nivel == 0:
                return texto[abre + 1:i]
    return texto[abre + 1:]


def leer_toml_catalogo(ruta):
    """El catálogo de versiones de Gradle (libs.versions.toml): {versions, libraries, bundles}, sin dependencias."""
    catalogo = {"versions": {}, "libraries": {}, "bundles": {}}
    seccion = None
    for linea in leer_texto(ruta).splitlines():
        linea = linea.split("#", 1)[0].strip() if not linea.strip().startswith('"') else linea.strip()
        cabecera = re.match(r"^\[(\w+)\]$", linea)
        if cabecera:
            seccion = cabecera.group(1)
            continue
        par = re.match(r'^([\w.-]+)\s*=\s*(.+)$', linea)
        if not par or seccion not in catalogo:
            continue
        clave, valor = par.group(1), par.group(2).strip()
        if seccion == "versions":
            texto = re.match(r'^"([^"]*)"', valor)
            catalogo["versions"][normal(clave)] = texto.group(1) if texto else valor
        elif seccion == "libraries":
            if valor.startswith('"'):
                partes = valor.strip('"').split(":")
                catalogo["libraries"][normal(clave)] = ":".join(partes[:2])
            else:
                modulo = re.search(r'module\s*=\s*"([^"]+)"', valor)
                grupo = re.search(r'group\s*=\s*"([^"]+)"', valor)
                nombre = re.search(r'name\s*=\s*"([^"]+)"', valor)
                if modulo:
                    catalogo["libraries"][normal(clave)] = modulo.group(1)
                elif grupo and nombre:
                    catalogo["libraries"][normal(clave)] = "%s:%s" % (grupo.group(1), nombre.group(1))
        elif seccion == "bundles":
            catalogo["bundles"][normal(clave)] = [normal(a) for a in re.findall(r'"([^"]+)"', valor)]
    return catalogo


def valor_gradle(texto, campo, catalogo, constantes):
    """El valor de un campo de Gradle: literal, una constante del archivo o `libs.versions.<clave>`."""
    patron = r"\b%s\s*(?:=|\()?\s*(?:\"([^\"]+)\"|(\d+)|libs\s*\.\s*versions\s*\.\s*([\w.\s]+?)\s*\.\s*get\(\)|" \
             r"([A-Z][\w.]*))" % campo
    for m in re.finditer(patron, texto, re.S):
        if m.group(1) or m.group(2):
            return m.group(1) or m.group(2)
        if m.group(3):
            return catalogo["versions"].get(normal(re.sub(r"\s+", "", m.group(3))))
        if m.group(4):
            return constantes.get(m.group(4).split(".")[-1])
    return None


DEPENDENCIA = re.compile(r'(?P<conf>"?[A-Za-z]+"?)\s*\(\s*(?:(?:enforced)?[Pp]latform\(\s*)?'
                         r'(?P<ref>libs\s*\.[\w.]+|"[^"]+"|\'[^\']+\')')
DEPENDENCIA_GROOVY = re.compile(r'^\s*(?P<conf>[A-Za-z]+)\s+(?:platform\()?[\'"](?P<ref>[^\'"]+)[\'"]', re.M)
SOLO_BUILD = ("ksp", "kapt", "annotationprocessor", "detektplugins", "lintchecks", "corelibrarydesugaring")


def alcance(conf, tipos_build):
    """Dónde termina una dependencia: publicada, depuracion (otro tipo de build), pruebas o build."""
    c = conf.strip('"').lower()
    if re.match(r"(test|androidtest|testfixtures)", c):
        return "pruebas"
    if c in SOLO_BUILD or c.endswith("compileonly"):
        return "build"
    for sufijo in ("implementation", "api", "runtimeonly"):
        if c.endswith(sufijo):
            prefijo = c[:-len(sufijo)]
            if prefijo in ("", "release"):
                return "publicada"
            otros = [t.lower() for t in tipos_build if t.lower() != "release"]
            if prefijo in otros or any(prefijo.endswith(o) for o in otros):  # debug o freeDebug, de un sabor
                return "depuracion"
            return "publicada"  # release, un sabor (free) o freeRelease: va en alguna versión publicada
    return None


def sdk_de(ecosistema, coordenada):
    for eco, prefijo, ident, nombre, categoria, datos, nota in SDKS:
        if eco != ecosistema:
            continue
        coincide = coordenada.startswith(prefijo) if ecosistema == "maven" else (
            coordenada.startswith(prefijo) if prefijo.endswith("/") else coordenada == prefijo)
        if coincide:
            return {"id": ident, "nombre": nombre, "categoria": categoria, "datos": list(datos), "nota": nota}
    return None


def agregar_sdk(sdks, sdk, coordenada, donde, publicada, config):
    previo = sdks.setdefault(sdk["id"], dict(sdk, coordenadas=[], configs=[], publicada=False, donde=[]))
    if coordenada not in previo["coordenadas"]:
        previo["coordenadas"].append(coordenada)
    if config not in previo["configs"]:
        previo["configs"].append(config)
    if donde not in previo["donde"]:
        previo["donde"].append(donde)
    previo["publicada"] = previo["publicada"] or publicada


def detectar_android(proyecto, sdks, avisos):
    apps, permisos, extras = [], {}, {"queries": False, "enlaces": []}
    catalogos = [leer_toml_catalogo(r) for r in recorrer(proyecto, nombres=("libs.versions.toml",))]
    catalogo = catalogos[0] if catalogos else {"versions": {}, "libraries": {}, "bundles": {}}
    modulos = list(recorrer(proyecto, nombres=("build.gradle", "build.gradle.kts"), profundidad=4))
    tipos_todos = set()
    for build in modulos:
        texto = leer_texto(build)
        aplicado = re.search(r"com\.android\.application|android\.application", re.sub(
            r"[^\n]*apply\s+false[^\n]*", "", texto))
        if not ("applicationId" in texto or (aplicado and re.search(r"\bandroid\s*\{", texto))):
            continue
        constantes = dict(re.findall(r'\b(?:const\s+)?va[lr]\s+([A-Z][A-Z0-9_]*)\s*=\s*"([^"]*)"', texto))
        tipos = ["release", "debug"]
        inicio = re.search(r"\bbuildTypes\s*\{", texto)
        if inicio:
            cuerpo = bloque_llaves(texto, inicio.start())
            for m in re.finditer(r'(?:getByName|create|register|named|maybeCreate)\s*\(\s*"(\w+)"\s*\)|^\s*(\w+)\s*\{',
                                 cuerpo, re.M):
                nombre = m.group(1) or m.group(2)
                if nombre and nombre not in tipos and nombre not in ("initWith", "proguardFiles"):
                    tipos.append(nombre)
        tipos_todos.update(tipos)
        app = {"plataforma": "android", "modulo": relativo(build.parent, proyecto) or ".",
               "id": valor_gradle(texto, "applicationId", catalogo, constantes)
               or valor_gradle(texto, "namespace", catalogo, constantes),
               "version": valor_gradle(texto, "versionName", catalogo, constantes),
               "codigo": valor_gradle(texto, "versionCode", catalogo, constantes),
               "min_sdk": valor_gradle(texto, "minSdk(?:Version)?", catalogo, constantes),
               "target_sdk": valor_gradle(texto, "targetSdk(?:Version)?", catalogo, constantes),
               "tipos_build": tipos}
        apps.append(app)
    for build in modulos:  # las dependencias de la app y de sus módulos de biblioteca
        texto = leer_texto(build)
        if not re.search(r"android|kotlin|java", texto):
            continue
        donde = relativo(build, proyecto)
        encontradas = [(m.group("conf"), m.group("ref")) for m in DEPENDENCIA.finditer(texto)]
        encontradas += [(m.group("conf"), m.group("ref")) for m in DEPENDENCIA_GROOVY.finditer(texto)]
        for conf, ref in encontradas:
            ambito = alcance(conf, tipos_todos or {"release", "debug"})
            if ambito is None:
                continue
            ref = re.sub(r"\s+", "", ref).strip("'\"")
            coordenadas = []
            if ref.startswith("libs.bundles."):
                coordenadas = [catalogo["libraries"].get(a) for a in catalogo["bundles"].get(normal(ref[13:]), [])]
            elif ref.startswith("libs."):
                coordenadas = [catalogo["libraries"].get(normal(ref[5:]))]
            elif ":" in ref:
                coordenadas = [":".join(ref.split(":")[:2])]
            for coordenada in [c for c in coordenadas if c]:
                sdk = sdk_de("maven", coordenada)
                if sdk and ambito in ("publicada", "depuracion"):
                    agregar_sdk(sdks, sdk, coordenada, donde, ambito == "publicada", conf.strip('"'))
    for manifiesto in recorrer(proyecto, nombres=("AndroidManifest.xml",)):
        texto = leer_texto(manifiesto)
        conjunto = manifiesto.parent.name
        publicada = conjunto in ("main", "release") or conjunto not in tipos_todos
        for m in re.finditer(r"<uses-permission(?:-sdk-23)?\b([^>]*)>", texto):
            nombre = re.search(r'android:name\s*=\s*"([^"]+)"', m.group(1))
            if not nombre:
                continue
            quitado = re.search(r'tools:node\s*=\s*"remove"', m.group(1)) is not None
            previo = permisos.setdefault(nombre.group(1), {"nombre": nombre.group(1),
                                                           "corto": nombre.group(1).rsplit(".", 1)[-1],
                                                           "publicada": False, "quitado": False, "donde": []})
            previo["donde"].append(relativo(manifiesto, proyecto))
            previo["quitado"] = previo["quitado"] or quitado  # el remove gana, se lea antes o después
            previo["publicada"] = (previo["publicada"] or publicada) and not previo["quitado"]
        if "<queries" in texto:
            extras["queries"] = True
        for host in re.findall(r'<data[^>]*android:host\s*=\s*"([^"]+)"', texto):
            if host not in extras["enlaces"]:
                extras["enlaces"].append(host)
    if apps and not catalogos and not any(a["version"] for a in apps):
        avisos.append("No se encontró la versión de la app en Gradle: anótala en el encargo si hace falta.")
    return apps, sorted(permisos.values(), key=lambda p: p["corto"]), extras


REGISTRO_RED_COMPLETO = re.compile(r"HttpLoggingInterceptor\.Level\.(BODY|HEADERS)|level\s*=\s*(?:HttpLoggingInterceptor\."
                                   r")?Level\.(BODY|HEADERS)|setLevel\(\s*(?:HttpLoggingInterceptor\.)?Level\.(BODY|"
                                   r"HEADERS)|LogLevel\.(ALL|BODY|HEADERS)")
SOLO_DEPURACION = re.compile(r"BuildConfig\.DEBUG|isDebug|\bDEBUG\b|isDebuggable|Level\.NONE|kDebugMode|__DEV__")
POLITICA_EN_APP = re.compile(r"privacy|privacidad|privacidade|datenschutz|confidentialit|riservatezza")
# Un botón que promete reproducir y la app que abre URLs externas: el texto puede prometer otra cosa
BOTON_REPRODUCIR = re.compile(r'>\s*(Play|Play now|Watch|Watch now|Stream|Reproducir|Ver ahora|Ver película|Mirar)'
                              r'\s*<|"(Play|Play now|Watch now|Reproducir|Ver ahora)"\s*;', re.I)
ABRE_URL = re.compile(r"Intent\.ACTION_VIEW|ACTION_VIEW|LocalUriHandler|openUri\(|CustomTabsIntent|launchUrl\(|"
                      r"UIApplication\.shared\.open|openURL|Linking\.openURL|window\.open\(")
ASSETS_SIMULADOS = re.compile(r"(^|/)src/main/assets/(?:[^/]+/)*[^/]*(mock|fake|stub|fixture|dummy)", re.I)


def archivos_de_assets(proyecto):
    """Los archivos de cada src/main/assets del proyecto, también los de sus carpetas mocks o fixtures (que recorrer()
    salta en el resto del código, pero aquí son justo lo que se busca)."""
    for carpeta in recorrer_carpetas(proyecto, "assets"):
        if carpeta.parent.name != "main":
            continue
        for actual, _, archivos in os.walk(str(carpeta)):
            for nombre in sorted(archivos):
                yield Path(actual) / nombre


def recorrer_carpetas(proyecto, nombre, profundidad=9):
    base = len(proyecto.parts)
    for actual, carpetas, _ in os.walk(str(proyecto)):
        ruta = Path(actual)
        if ruta.name == nombre:
            carpetas[:] = []
            yield ruta
            continue
        carpetas[:] = sorted(c for c in carpetas if not c.startswith(".") and c not in SALTAR
                             and len(ruta.parts) - base < profundidad)


def version_android(target):
    """La versión de Android de un targetSdk (desde la API 33, la versión es la API menos 20)."""
    return target - 20 if target >= 33 else None


def detectar_riesgos_codigo(proyecto, apps):
    """Lo que el código hace en la versión publicada y conviene revisar antes de publicar: [{clave, texto, archivos}]
    (cada uno es una brecha técnica que la 1b cubre con una fila)."""
    riesgos = {}

    def anotar(clave, texto, archivo):
        riesgo = riesgos.setdefault(clave, {"clave": clave, "texto": texto, "archivos": []})
        if archivo not in riesgo["archivos"] and len(riesgo["archivos"]) < 3:
            riesgo["archivos"].append(archivo)
    objetivo = max([int(a["target_sdk"]) for a in apps if a["plataforma"] == "android" and str(
        a.get("target_sdk") or "").isdigit()] or [0])
    abre_url, botones = [], {}
    for ruta in recorrer(proyecto, extensiones=(".kt", ".java", ".dart", ".swift", ".ts", ".js", ".xml", ".strings",
                                                ".arb")):
        rel = relativo(ruta, proyecto)
        if re.search(r"(^|/)(test|androidTest|debug|mock|fake)[A-Za-z]*/", rel):
            continue
        texto = leer_texto(ruta)
        if ruta.suffix != ".xml" and REGISTRO_RED_COMPLETO.search(texto) and not SOLO_DEPURACION.search(texto):
            anotar("registro-red", "el registro de red guarda las peticiones completas (BODY o HEADERS) sin una "
                                   "condición de depuración: en la versión publicada escribe en el log las URL, las "
                                   "cabeceras y los cuerpos; si la clave de la API va en la URL, sale en el log (en la "
                                   "línea de la petición o en la de la respuesta, según el orden de los "
                                   "interceptores)", rel)
        if ruta.suffix != ".xml" and ABRE_URL.search(texto):
            abre_url.append(rel)
        if ruta.suffix == ".xml" and "values" in ruta.parent.name or ruta.suffix in (".strings", ".arb"):
            boton = BOTON_REPRODUCIR.search(texto)
            if boton:
                botones.setdefault((boton.group(1) or boton.group(2)).strip(), rel)
        if ruta.name == "AndroidManifest.xml" and "/main/" in "/" + rel:
            if re.search(r'android:allowBackup\s*=\s*"true"', texto) and not re.search(
                    r"android:(dataExtractionRules|fullBackupContent)", texto):
                anotar("copia-seguridad", "allowBackup=\"true\" sin reglas (dataExtractionRules o "
                                          "fullBackupContent): la copia de seguridad de Android se lleva todo lo que "
                                          "la app guarda; si algo de eso es sensible, exclúyelo con reglas", rel)
            fija = re.search(r'android:screenOrientation\s*=\s*"(portrait|landscape|sensorPortrait|'
                             r'sensorLandscape|userPortrait|userLandscape|reversePortrait|reverseLandscape)"', texto)
            if fija and objetivo >= 36:
                anotar("orientacion-fija", "la app fija la orientación (%s) y apunta a Android %d (targetSdk %d): "
                                           "desde Android 16 (API 36), en pantallas grandes Android ignora esa "
                                           "restricción; prueba la app en tablet y plegable y comprueba en la guía "
                                           "oficial si todavía vale la exclusión temporal" % (
                                               fija.group(1), version_android(objetivo), objetivo), rel)
    for texto_boton, archivo in sorted(botones.items()):
        if abre_url:
            anotar("boton-promete", "un texto de la interfaz dice «%s» y la app abre URLs externas (%s): comprueba a "
                                    "dónde lleva ese botón; si abre una web en vez de hacer lo que dice, el texto "
                                    "promete otra cosa (comportamiento engañoso)" % (texto_boton, abre_url[0]),
                   archivo)
    for ruta in archivos_de_assets(proyecto):
        rel = relativo(ruta, proyecto)
        if ASSETS_SIMULADOS.search(rel):
            anotar("assets-simulados", "src/main/assets trae archivos de respuestas simuladas (en su nombre o en el de su "
                                       "carpeta): van en el paquete de la versión publicada aunque solo se usen en "
                                       "desarrollo (muévelos a src/debug)", rel)
    return sorted(riesgos.values(), key=lambda r: r["clave"])


def detectar_politica_en_app(proyecto):
    """Dónde la app enlaza o nombra su política de privacidad (textos de la interfaz): [rutas]."""
    lugares = []
    for ruta in recorrer(proyecto, extensiones=CODIGO + (".xml", ".strings", ".arb", ".json")):
        if not es_ui(ruta) and ruta.suffix not in (".strings", ".arb"):
            continue
        if POLITICA_EN_APP.search(plano(leer_texto(ruta))):
            lugares.append(relativo(ruta, proyecto))
            if len(lugares) >= 3:
                break
    return lugares


def detectar_ios(proyecto, sdks):
    apps, permisos = [], {}
    privacidad = [relativo(r, proyecto) for r in recorrer(proyecto, extensiones=(".xcprivacy",))]
    for pbx in recorrer(proyecto, nombres=("project.pbxproj",), profundidad=5):
        texto = leer_texto(pbx)
        ids = [i for i in re.findall(r"PRODUCT_BUNDLE_IDENTIFIER\s*=\s*\"?([^\";]+)\"?;", texto)
               if "test" not in i.lower() and "$(" not in i]
        if not ids:
            continue

        def campo(nombre):
            m = re.search(r"%s\s*=\s*\"?([^\";]+)\"?;" % nombre, texto)
            return m.group(1) if m else None
        apps.append({"plataforma": "ios", "modulo": relativo(pbx.parent.parent, proyecto) or ".", "id": ids[0],
                     "version": campo("MARKETING_VERSION"), "codigo": campo("CURRENT_PROJECT_VERSION"),
                     "min_sdk": campo("IPHONEOS_DEPLOYMENT_TARGET"), "target_sdk": None,
                     "tipos_build": sorted(set(re.findall(r"name\s*=\s*(Debug|Release|[A-Z]\w*);", texto)) & {
                         "Debug", "Release", "Staging", "QA"}) or ["Debug", "Release"]})
        for url in re.findall(r"repositoryURL\s*=\s*\"([^\"]+)\"", texto):
            nombre = url.rstrip("/").split("/")[-1].replace(".git", "")
            sdk = sdk_de("pod", nombre)
            if sdk:
                agregar_sdk(sdks, sdk, nombre, relativo(pbx, proyecto), True, "Swift Package")
    if not apps:
        return [], [], privacidad
    for plist in recorrer(proyecto, extensiones=(".plist",), profundidad=6):
        for clave in re.findall(r"<key>(NS\w+UsageDescription)</key>", leer_texto(plist)):
            previo = permisos.setdefault(clave, {"nombre": clave, "corto": clave, "publicada": True, "quitado": False,
                                                 "donde": []})
            previo["donde"].append(relativo(plist, proyecto))
    for podfile in recorrer(proyecto, nombres=("Podfile",), profundidad=4):
        for nombre in re.findall(r"^\s*pod\s+['\"]([^'\"/]+)", leer_texto(podfile), re.M):
            sdk = sdk_de("pod", nombre)
            if sdk:
                agregar_sdk(sdks, sdk, nombre, relativo(podfile, proyecto), True, "pod")
    for resuelto in recorrer(proyecto, nombres=("Package.resolved",), profundidad=6):
        for nombre in re.findall(r'"(?:identity|package)"\s*:\s*"([^"]+)"', leer_texto(resuelto)):
            sdk = sdk_de("pod", nombre)
            if sdk:
                agregar_sdk(sdks, sdk, nombre, relativo(resuelto, proyecto), True, "Swift Package")
    return apps, sorted(permisos.values(), key=lambda p: p["corto"]), privacidad


# Las apps web: (paquete de npm, nombre, cómo arma las páginas por defecto). El orden importa: el primero que coincide.
FRAMEWORKS_WEB = (("next", "Next.js", "ssr"), ("nuxt", "Nuxt", "ssr"), ("astro", "Astro", "ssg"),
                  ("@sveltejs/kit", "SvelteKit", "ssr"), ("gatsby", "Gatsby", "ssg"), ("@remix-run/react", "Remix", "ssr"),
                  ("@react-router/dev", "React Router", "ssr"), ("@angular/core", "Angular", "csr"),
                  ("@ionic/core", "Ionic", "csr"), ("vue", "Vue", "csr"), ("svelte", "Svelte", "csr"),
                  ("solid-js", "Solid", "csr"), ("preact", "Preact", "csr"), ("react-dom", "React", "csr"),
                  ("vite", "Vite", "csr"))
PRERENDER = ("vite-ssg", "vike", "vite-plugin-ssr", "react-snap", "vite-plugin-prerender", "prerender-spa-plugin",
             "@prerenderer/rollup-plugin", "react-static")
# Sitios sin package.json: (archivo que los delata, nombre, render, carpeta de plantillas que tiene que existir)
SITIOS_SIN_NPM = (("hugo.toml", "Hugo", "ssg", None), ("hugo.yaml", "Hugo", "ssg", None),
                  ("_config.yml", "Jekyll", "ssg", None), (".eleventy.js", "Eleventy", "ssg", None),
                  ("eleventy.config.js", "Eleventy", "ssg", None), ("mkdocs.yml", "MkDocs", "ssg", None),
                  ("manage.py", "Django", "ssr", "templates"), ("artisan", "Laravel", "ssr", "resources/views"),
                  ("Gemfile", "Rails", "ssr", "app/views"))
RENDER_WEB = {"ssr": "en el servidor (SSR)", "ssg": "generadas de antemano (SSG)", "csr": "solo en el navegador (CSR)",
              "estatico": "HTML estático"}
MONOREPO = ("pnpm-workspace.yaml", "turbo.json", "nx.json", "lerna.json")


def leer_config(raiz, nombres):
    return "\n".join(leer_texto(raiz / n) for n in nombres if (raiz / n).is_file())


def framework_web(raiz, todas):
    """(framework, render) de una carpeta web, por sus dependencias y su configuración; (None, None) si no hay."""
    for paquete, nombre, render in FRAMEWORKS_WEB:
        if paquete not in todas:
            continue
        if paquete == "next":
            config = leer_config(raiz, ("next.config.js", "next.config.mjs", "next.config.ts"))
            render = "ssg" if re.search(r"output\s*:\s*['\"]export['\"]", config) else "ssr"
        elif paquete == "nuxt":
            config = leer_config(raiz, ("nuxt.config.ts", "nuxt.config.js", "nuxt.config.mjs"))
            render = "csr" if re.search(r"\bssr\s*:\s*false", config) else "ssr"
        elif paquete == "astro":
            config = leer_config(raiz, ("astro.config.mjs", "astro.config.ts", "astro.config.js"))
            render = "ssr" if re.search(r"output\s*:\s*['\"](server|hybrid)['\"]", config) else "ssg"
        elif paquete == "@sveltejs/kit":
            render = "ssg" if "@sveltejs/adapter-static" in todas else "ssr"
        elif paquete == "@angular/core":
            render = "ssr" if any(p in todas for p in ("@angular/ssr", "@nguniversal/express-engine")) else "csr"
        if render == "csr" and any(p in todas for p in PRERENDER):
            render = "ssg"
        return nombre, render
    return None, None


def sitio_sin_npm(raiz):
    """(framework, render) de un sitio sin package.json: Hugo, Jekyll, Eleventy, MkDocs, Django, Laravel o Rails."""
    for archivo, nombre, render, plantillas in SITIOS_SIN_NPM:
        if not (raiz / archivo).is_file():
            continue
        if nombre == "Rails" and not re.search(r"""gem\s+['"]rails['"]""", leer_texto(raiz / archivo)):
            continue
        if plantillas and not any(True for _ in recorrer(raiz, extensiones=(".html", ".erb", ".php", ".jinja",
                                                                             ".j2"), profundidad=6)
                                  if plantillas in relativo(_, raiz).replace("\\", "/")):
            continue
        return nombre, render
    if (raiz / "config.toml").is_file() and re.search(r"(?im)^\s*baseURL\s*=", leer_texto(raiz / "config.toml")):
        return "Hugo", "ssg"
    return None, None


def raices_web(proyecto):
    """Las carpetas que pueden tener una app web: la raíz y las de un monorepo (apps/web, packages/site…)."""
    marcas = ("package.json", "config.toml") + tuple(s[0] for s in SITIOS_SIN_NPM)
    raices = {proyecto}
    for archivo in recorrer(proyecto, nombres=marcas, profundidad=3):
        raices.add(archivo.parent)
    return sorted(raices, key=lambda r: (len(r.parts), str(r)))


def detectar_web(proyecto, sdks):
    """Las apps web del proyecto (la raíz o las carpetas de un monorepo) y si hay React Native.
    Devuelve ([apps web], es React Native). Una web normal cuenta igual que una PWA."""
    apps, react_native = [], False
    for raiz in raices_web(proyecto):
        paquete = raiz / "package.json"
        datos = leer_json(paquete, {}) if paquete.is_file() else {}
        if not isinstance(datos, dict):
            datos = {}
        deps = dict(datos.get("dependencies") or {})
        todas = dict(deps, **(datos.get("devDependencies") or {}))
        es_rn = "react-native" in deps or "expo" in deps
        react_native = react_native or es_rn
        for nombre in deps:
            sdk = sdk_de("npm", nombre)
            if sdk:
                agregar_sdk(sdks, sdk, nombre, relativo(paquete, proyecto), True, "dependencies")
        if es_rn or (raiz != proyecto and raiz.parent != proyecto and not paquete.is_file()
                     and not any((raiz / s[0]).is_file() for s in SITIOS_SIN_NPM)):
            continue
        if "workspaces" in datos or any((raiz / m).is_file() for m in MONOREPO):
            continue  # la raíz de un monorepo: las apps están en sus carpetas
        framework, render = framework_web(raiz, todas)
        sitio = sitio_sin_npm(raiz) if framework in (None, "Vite") else (None, None)
        if sitio[0]:  # Laravel, Rails o Hugo con un package.json solo para los assets (Vite, esbuild, Tailwind)
            framework, render = sitio
        manifiestos = [r for r in recorrer(raiz, nombres=("manifest.webmanifest", "manifest.json",
                                                          "site.webmanifest"), profundidad=4)
                       if "name" in (leer_json(r, {}) if isinstance(leer_json(r, {}), dict) else {})]
        html = [r for r in ("index.html", "public/index.html", "src/index.html") if (raiz / r).is_file()]
        if not (framework or manifiestos or html):
            continue  # un package.json de herramientas o de un backend no es una app web
        if not (manifiestos or html) and (datos.get("peerDependencies") or any(
                k in datos for k in ("exports", "module", "types"))):
            continue  # una librería (packages/ui): se publica para otras apps, no es una web
        if any(a["modulo"] != "." and raiz != proyecto and str(raiz).startswith(str(proyecto / a["modulo"]) + os.sep)
               for a in apps):
            continue  # una carpeta dentro de otra app web ya detectada
        if not framework:
            framework, render = "HTML", "estatico"
        manifiesto = leer_json(manifiestos[0], {}) if manifiestos else {}
        trabajador = any(True for _ in recorrer(raiz, nombres=("sw.js", "service-worker.js", "sw.ts",
                                                               "service-worker.ts"), profundidad=5)) or any(
            d in todas for d in ("next-pwa", "vite-plugin-pwa", "@ducanh2912/next-pwa", "workbox-window",
                                 "@vite-pwa/nuxt", "@angular/service-worker"))
        apps.append({"plataforma": "web", "modulo": relativo(raiz, proyecto) if raiz != proyecto else ".",
                     "id": manifiesto.get("id") or manifiesto.get("start_url") or datos.get("homepage")
                     or datos.get("name") or raiz.name, "version": datos.get("version"), "codigo": None,
                     "min_sdk": None, "target_sdk": None, "tipos_build": [], "pwa": bool(manifiestos),
                     "manifiesto": relativo(manifiestos[0], proyecto) if manifiestos else None,
                     "service_worker": trabajador, "nombre": manifiesto.get("name"),
                     "nombre_corto": manifiesto.get("short_name"), "framework": framework, "render": render,
                     "seo": detectar_seo(raiz, proyecto, todas, framework, manifiesto)})
    return apps, react_native


# ---------------------------------------------------------------------------------------------------------------
# Visibilidad: lo que el código ya hace para que la app se encuentre (SEO en la web; reseñas, enlaces e íconos en
# las apps). Lo que falta lo calcula `calcular_visibilidad`.

SEO_FUENTES = (".html", ".htm", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".vue", ".svelte", ".astro", ".md", ".mdx",
               ".njk", ".liquid", ".erb", ".php", ".hbs", ".ejs", ".pug", ".twig", ".jinja", ".j2")
CONTEXTO_HEAD = re.compile(r"<head[\s>]|<Head[\s>]|<svelte:head|<Helmet|\bmetadata\s*[:=]|generateMetadata|useHead\(|"
                           r"useSeoMeta\(|setTitle\(|updateTag\(|addTag\(|<title[\s>]|\{%-?\s*seo|NextSeo|DefaultSeo|"
                           r"<SEO\b|<Seo\b|<BaseHead|<SEOHead")
SEO_EN_HEAD = {
    "titulo": r"<title[\s>]|setTitle\(|\btitle\s*[:=]|NextSeo|DefaultSeo|\{%-?\s*seo",
    "descripcion": r"name=[\"']description[\"']|name:\s*[\"']description[\"']|\bdescription\s*[:=]|NextSeo|"
                   r"DefaultSeo|\{%-?\s*seo",
    "og": r"og:(title|image|description)|openGraph\s*[:=]|ogTitle|ogImage|NextSeo|DefaultSeo|\{%-?\s*seo",
    "twitter": r"twitter:card|twitter\s*:\s*\{|twitterCard|\{%-?\s*seo",
    "canonical": r"rel=[\"']canonical|canonical\s*[:=]|\{%-?\s*seo",
}
SEO_EN_CODIGO = {
    "hreflang": r"hreflang|hrefLang|\blanguages\s*:\s*\{",
    "jsonld": r"application/ld\+json|[\"']@context[\"']\s*:\s*[\"']https?://schema\.org",
    "lang": r"<html[^>]*\slang\s*=|<Html[^>]*\slang\s*=|htmlAttrs\s*:\s*\{[^}]*\blang",
    "noindex": r"noindex|robots\s*:\s*\{\s*index\s*:\s*false",
    "banner_ios": r"apple-itunes-app|itunes\s*:\s*\{",
    "favicon": r"rel=[\"'](shortcut )?icon[\"']|\bicons\s*:\s*\{",
}
SEO_CLAVES = ("titulo", "descripcion", "og", "twitter", "canonical", "hreflang", "jsonld", "lang", "noindex",
              "banner_ios", "favicon", "robots", "sitemap", "assetlinks", "aasa", "related_applications")
ROBOTS_PAQUETES = ("next-sitemap", "astro-robots-txt", "@nuxtjs/robots", "vite-plugin-robots",
                   "gatsby-plugin-robots-txt", "@nuxtjs/seo")
SITEMAP_PAQUETES = ("next-sitemap", "@astrojs/sitemap", "@nuxtjs/sitemap", "sitemap", "vite-plugin-sitemap",
                    "gatsby-plugin-sitemap", "svelte-sitemap", "nuxt-simple-sitemap", "@nuxtjs/seo",
                    "sitemap-webpack-plugin")
CARPETAS_PUBLICAS = ("public", "static", "src", "assets", "www", "app", "")


def robots_bloquea(texto):
    """True si el robots.txt le cierra todo el sitio a Google: manda el grupo de Googlebot si existe y, si no, el de
    User-agent: *. Cerrar es Disallow: / (o /*) sin un Allow: / que lo abra."""
    grupos, actual = [], None
    for linea in texto.splitlines():
        linea = linea.split("#")[0].strip()
        if ":" not in linea:
            continue
        clave, valor = [p.strip() for p in linea.split(":", 1)]
        clave = clave.lower()
        if clave == "user-agent":
            if actual is None or actual[1]:
                actual = (set(), [])
                grupos.append(actual)
            actual[0].add(valor.lower())
        elif clave in ("allow", "disallow") and actual is not None:
            actual[1].append((clave, valor))

    def cerrado(agente):
        reglas = [r for agentes, propias in grupos if agente in agentes for r in propias]
        return any(c == "disallow" and v in ("/", "/*") for c, v in reglas) and not any(
            c == "allow" and v in ("/", "/$", "/*") for c, v in reglas)

    if any("googlebot" in agentes for agentes, _ in grupos):
        return cerrado("googlebot")
    return cerrado("*")


def detectar_seo(raiz, proyecto, todas, framework, manifiesto):
    """{clave: [dónde]} de lo que una app web ya tiene para los buscadores y para compartir, y si robots bloquea."""
    seo = {clave: [] for clave in SEO_CLAVES}

    def anotar(clave, donde):
        if donde not in seo[clave] and len(seo[clave]) < 3:
            seo[clave].append(donde)
    for ruta in recorrer(raiz, extensiones=SEO_FUENTES, profundidad=8):
        texto = leer_texto(ruta)
        if not texto:
            continue
        rel = relativo(ruta, proyecto)
        if CONTEXTO_HEAD.search(texto):
            for clave, patron in SEO_EN_HEAD.items():
                if re.search(patron, texto):
                    anotar(clave, rel)
        for clave, patron in SEO_EN_CODIGO.items():
            if re.search(patron, texto):
                anotar(clave, rel)
    robots = list(recorrer(raiz, nombres=("robots.txt", "robots.ts", "robots.js"), profundidad=5))
    for ruta in robots:
        anotar("robots", relativo(ruta, proyecto))
    for paquete in ROBOTS_PAQUETES:
        if paquete in todas:
            anotar("robots", "paquete %s" % paquete)
    if framework == "Hugo" and re.search(r"enableRobotsTXT\s*[=:]\s*true", leer_config(raiz, (
            "hugo.toml", "hugo.yaml", "config.toml"))):
        anotar("robots", "Hugo (enableRobotsTXT)")
    seo["robots_bloquea"] = any(robots_bloquea(leer_texto(r)) for r in robots if r.name == "robots.txt")
    for ruta in recorrer(raiz, nombres=("sitemap.xml", "sitemap-index.xml", "sitemap_index.xml", "sitemap.ts",
                                        "sitemap.js"), profundidad=5):
        anotar("sitemap", relativo(ruta, proyecto))
    for paquete in SITEMAP_PAQUETES:
        if paquete in todas:
            anotar("sitemap", "paquete %s" % paquete)
    if framework == "Hugo":
        anotar("sitemap", "Hugo (lo genera solo)")
    if framework == "Jekyll" and "jekyll-sitemap" in leer_config(raiz, ("_config.yml", "Gemfile")):
        anotar("sitemap", "jekyll-sitemap")
    if framework == "Rails" and "sitemap_generator" in leer_config(raiz, ("Gemfile",)):
        anotar("sitemap", "sitemap_generator")
    if framework == "Django" and any("django.contrib.sitemaps" in leer_texto(r)
                                     for r in recorrer(raiz, nombres=("settings.py",), profundidad=4)):
        anotar("sitemap", "django.contrib.sitemaps")
    for carpeta in CARPETAS_PUBLICAS:
        conocidas = raiz / carpeta / ".well-known" if carpeta else raiz / ".well-known"
        if (conocidas / "assetlinks.json").exists():
            anotar("assetlinks", relativo(conocidas / "assetlinks.json", proyecto))
        for nombre in ("apple-app-site-association", "apple-app-site-association.json"):
            if (conocidas / nombre).exists():
                anotar("aasa", relativo(conocidas / nombre, proyecto))
    for ruta in recorrer(raiz, nombres=("favicon.ico", "favicon.svg", "favicon.png", "apple-touch-icon.png",
                                        "icon.png", "icon.svg", "icon.ico"), profundidad=5):
        anotar("favicon", relativo(ruta, proyecto))
    if isinstance(manifiesto, dict) and manifiesto.get("related_applications"):
        anotar("related_applications", "manifiesto web")
    return seo


RESENA_EN_APP = re.compile(r"ReviewManagerFactory|requestReviewFlow|launchReviewFlow|com\.google\.android\.play:review|"
                           r"play[-.]review|SKStoreReviewController|\brequestReview\b|in_app_review|"
                           r"react-native-in-app-review|expo-store-review")


def carpeta_con(proyecto, nombre, profundidad=9):
    """La primera carpeta llamada así (también dentro de .xcassets), o None."""
    base = len(proyecto.parts)
    for actual, carpetas, _ in os.walk(str(proyecto)):
        if nombre in carpetas:
            return relativo(Path(actual) / nombre, proyecto)
        nivel = len(Path(actual).parts) - base
        carpetas[:] = [c for c in carpetas if not c.startswith(".") and c not in SALTAR and nivel < profundidad]
    return None


def detectar_visibilidad_app(proyecto):
    """{clave: [dónde]} de lo que la app móvil ya hace: pedir reseñas dentro de la app, enlaces https (verificados o
    no), Universal Links e íconos."""
    v = {"resenas": [], "enlaces_https": [], "enlaces_verificados": [], "enlaces_universales": [],
         "icono_adaptativo": [], "icono_ios": []}

    def anotar(clave, donde):
        if donde not in v[clave] and len(v[clave]) < 3:
            v[clave].append(donde)
    for ruta in recorrer(proyecto, extensiones=(".kt", ".java", ".swift", ".m", ".dart", ".js", ".jsx", ".ts", ".tsx",
                                                ".kts", ".gradle", ".toml", ".xml", ".entitlements", ".yaml",
                                                "package.json")):
        texto = leer_texto(ruta)
        if not texto:
            continue
        rel = relativo(ruta, proyecto)
        if ruta.suffix != ".xml" and RESENA_EN_APP.search(texto):
            anotar("resenas", rel)
        if ruta.name == "AndroidManifest.xml":
            for apertura, cuerpo in re.findall(r"(<intent-filter[^>]*>)(.*?)</intent-filter>", texto, re.S):
                if re.search(r'android:scheme="https?"', cuerpo):
                    anotar("enlaces_verificados" if 'android:autoVerify="true"' in apertura else "enlaces_https", rel)
        if ruta.suffix == ".entitlements" and "applinks:" in texto:
            anotar("enlaces_universales", rel)
        if ruta.suffix == ".xml" and "<adaptive-icon" in texto:
            anotar("icono_adaptativo", rel)
    icono = carpeta_con(proyecto, "AppIcon.appiconset")
    if icono:
        anotar("icono_ios", icono)
    return v


def detectar_graficos_tienda(proyecto):
    """Las capturas y los gráficos de la ficha guardados en el repo (fastlane): {tienda: {idioma: {…}}}."""
    imagen = (".png", ".jpg", ".jpeg")
    graficos = {}
    android = proyecto / "fastlane" / "metadata" / "android"
    for carpeta in sorted(android.glob("*")) if android.is_dir() else []:
        imagenes = carpeta / "images"
        if not imagenes.is_dir():
            continue
        telefono = imagenes / "phoneScreenshots"
        graficos.setdefault("google-play", {})[carpeta.name] = {
            "capturas": len([a for a in telefono.glob("*") if a.suffix.lower() in imagen]) if telefono.is_dir() else 0,
            "grafico_destacado": any(imagenes.glob("featureGraphic.*")), "icono": any(imagenes.glob("icon.*"))}
    ios = proyecto / "fastlane" / "screenshots"
    for carpeta in sorted(ios.glob("*")) if ios.is_dir() else []:
        if carpeta.is_dir():
            graficos.setdefault("app-store", {})[carpeta.name] = {
                "capturas": len([a for a in carpeta.glob("*") if a.suffix.lower() in imagen])}
    return graficos


def detectar_flutter(proyecto, sdks):
    pubspec = proyecto / "pubspec.yaml"
    if not pubspec.is_file():
        return None
    texto = leer_texto(pubspec)
    cuerpo = re.search(r"^dependencies:\s*\n(.*?)(?=^\S|\Z)", texto, re.M | re.S)
    for nombre in re.findall(r"^\s{2}([a-z_][\w]*)\s*:", cuerpo.group(1) if cuerpo else "", re.M):
        sdk = sdk_de("pub", nombre)
        if sdk:
            agregar_sdk(sdks, sdk, nombre, "pubspec.yaml", True, "dependencies")
    version = re.search(r"^version:\s*([\w.+-]+)", texto, re.M)
    return version.group(1).split("+")[0] if version else None


def servicio_de(texto_plano):
    return [s for s in SERVICIOS if any(k in texto_plano for k in s[2])]


def es_ui(ruta):
    nombre = ruta.name
    return (ruta.suffix in (".xml", ".strings", ".arb") and ("values" in ruta.parent.name or ruta.suffix != ".xml")) \
        or re.search(r"(Screen|View|Page|Component|Activity|Fragment|Dialog|Sheet)\.\w+$", nombre) is not None \
        or "/ui/" in str(ruta).replace("\\", "/")


def detectar_codigo(proyecto):
    """Servicios de terceros, hosts sin identificar, almacenamiento local y menciones en la interfaz."""
    servicios, hosts, almacenamiento, menciones = {}, {}, {}, {}
    for ruta in recorrer(proyecto, extensiones=CODIGO + (".gradle", ".xcconfig", ".env.example")):
        texto = leer_texto(ruta)
        if not texto:
            continue
        rel = relativo(ruta, proyecto)
        bajo = plano(texto)
        for ident, pistas in ATRIBUCION_UI.items():  # el nombre en un texto de la interfaz, sin su dominio
            if es_ui(ruta) and re.search(r"\b(?:%s)\b" % pistas["logo"], bajo):
                menciones.setdefault(ident, []).append(rel)
        for ident, nombre, claves, terminos, atribucion, comercial in SERVICIOS:
            if any(k in bajo for k in claves):
                datos = servicios.setdefault(ident, {"id": ident, "nombre": nombre, "terminos": terminos,
                                                     "atribucion": atribucion, "comercial": comercial,
                                                     "archivos": [], "en_ui": [], "aviso_ui": [], "logo": [],
                                                     "receptor": False})
                if rel not in datos["archivos"] and len(datos["archivos"]) < 8:
                    datos["archivos"].append(rel)
                if es_ui(ruta) and rel not in datos["en_ui"]:
                    datos["en_ui"].append(rel)
                pistas = ATRIBUCION_UI.get(ident)
                if pistas and es_ui(ruta) and re.search(pistas["aviso"], bajo) and len(datos["aviso_ui"]) < 3:
                    datos["aviso_ui"].append(rel)
                # recibe datos de la app si el código llama a uno de sus hosts (no si solo lo nombra o lo atribuye)
                if not es_ui(ruta) and any("." in k and re.search(r"https?://(?:[\w-]+\.)*%s" % re.escape(k), bajo)
                                           for k in claves):
                    datos["receptor"] = True
        if ruta.suffix not in (".json", ".plist", ".strings", ".arb") and not (
                ruta.suffix == ".xml" and "values" in ruta.parent.name):
            for host in re.findall(r"https?://([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})", texto):
                host = host.lower()
                if host in HOSTS_IGNORADOS or any(host.endswith("." + h) for h in HOSTS_IGNORADOS):
                    continue
                if servicio_de(host + "/"):
                    continue
                lugares = hosts.setdefault(host, [])
                if rel not in lugares and len(lugares) < 5:
                    lugares.append(rel)
        if ruta.suffix in (".kt", ".java", ".swift", ".m", ".dart", ".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte"):
            for nombre, patron in ALMACENAMIENTO:
                if re.search(patron, texto):
                    lugares = almacenamiento.setdefault(nombre, [])
                    if rel not in lugares and len(lugares) < 5:
                        lugares.append(rel)
    for ruta in recorrer(proyecto, extensiones=RECURSOS_GRAFICOS):  # los logos que pide una atribución
        rel = relativo(ruta, proyecto)
        if not re.search(r"(drawable|mipmap|assets|images|res|public|static|Assets\.xcassets)", rel):
            continue
        for ident, pistas in ATRIBUCION_UI.items():
            if ident in servicios and re.search(pistas["logo"], ruta.stem.lower()) and \
                    len(servicios[ident]["logo"]) < 3:
                servicios[ident]["logo"].append(rel)
    for ident, rutas in menciones.items():
        if ident in servicios:
            for rel in rutas:
                if rel not in servicios[ident]["en_ui"] and len(servicios[ident]["en_ui"]) < 5:
                    servicios[ident]["en_ui"].append(rel)
    return (sorted(servicios.values(), key=lambda s: s["id"]),
            [{"host": h, "archivos": a} for h, a in sorted(hosts.items())],
            [{"tipo": t, "archivos": a} for t, a in sorted(almacenamiento.items())])


def detectar_idiomas(proyecto):
    idiomas = set()
    for actual, carpetas, _ in os.walk(str(proyecto)):
        carpetas[:] = [c for c in carpetas if not c.startswith(".") and c not in ("node_modules", "build", "Pods",
                                                                                  "DerivedData", ".gradle")]
        for nombre in carpetas:
            m = re.match(r"^values-(?:b\+)?([a-z]{2})(?:[-+]r?([A-Z]{2}|\d{3}))?$", nombre)
            if m and Path(actual).name == "res" and (Path(actual) / nombre / "strings.xml").exists():
                idiomas.add(m.group(1) + ("-" + m.group(2) if m.group(2) else ""))
            m = re.match(r"^([a-z]{2}(?:-[A-Za-z]{2,4})?)\.lproj$", nombre)
            if m:
                idiomas.add(m.group(1))
    return sorted(idiomas)


def idioma_predeterminado(proyecto, idiomas):
    """Android: los recursos de `values/` suelen estar en inglés cuando hay traducciones (values-es, …)."""
    if any(i.split("-")[0] == "en" for i in idiomas):
        return None
    for strings in recorrer(proyecto, nombres=("strings.xml",)):
        if strings.parent.name == "values" and idiomas:
            return "en"
    return None


def detectar_versiones(proyecto):
    versiones = []
    changelog = proyecto / "CHANGELOG.md"
    for m in re.finditer(r"^##\s*\[?(?:Version\s+|v)?(\d+\.\d+(?:\.\d+)?)\]?(?:\s*[-–]\s*(\d{4}-\d{2}-\d{2}))?",
                         leer_texto(changelog), re.M):
        versiones.append({"version": m.group(1), "fecha": m.group(2)})
    etiquetas = []
    if (proyecto / ".git").exists() and shutil.which("git"):
        try:
            salida = subprocess.run(["git", "-C", str(proyecto), "for-each-ref", "--sort=-creatordate",
                                     "--format=%(refname:short) %(creatordate:short)", "refs/tags"],
                                    capture_output=True, text=True, timeout=15).stdout
            etiquetas = [{"tag": p[0], "fecha": p[1]} for p in (l.split() for l in salida.splitlines()) if len(p) == 2]
        except (OSError, subprocess.SubprocessError):
            etiquetas = []
    return versiones, etiquetas[:20]


def detectar_producto(proyecto):
    """La carpeta de hb-product, si existe: el PRD y los documentos legales de la 4b (no importa nada de la skill)."""
    candidata = None
    agents = proyecto / "AGENTS.md"
    if agents.is_file():
        seccion = re.search(r"^## Producto[^\n]*\n(.*?)(?=^## |\Z)", leer_texto(agents), re.M | re.S)
        linea = seccion and re.search(r"^[\s*-]*\**Carpeta:?\**:?\s*`?([^`\n]+?)`?\s*$", seccion.group(1), re.M)
        if linea:
            candidata = proyecto / linea.group(1).strip()
    for ruta in ([candidata] if candidata else []) + [proyecto / "product"]:
        if ruta and (ruta / "producto.json").is_file():
            datos = leer_json(ruta / "producto.json", {}) or {}
            return {"carpeta": relativo(ruta, proyecto), "nombre": datos.get("nombre"),
                    "prd": (ruta / "04-prd.md").is_file(),
                    "estrategia": (ruta / "02-estrategia.md").is_file(),
                    "legal": sorted(relativo(r, proyecto) for r in (ruta / "04-legal").glob("*.md")),
                    "validacion": (ruta / "03-validacion.md").is_file()}
    return None


def detectar_recursos_tienda(proyecto):
    """Los textos de la ficha guardados en el repo (fastlane): {tienda: {idioma: {campo: texto}}}."""
    recursos = {}
    android = proyecto / "fastlane" / "metadata" / "android"
    for carpeta in sorted(android.glob("*")) if android.is_dir() else []:
        campos = {"titulo": "title.txt", "descripcion-corta": "short_description.txt",
                  "descripcion": "full_description.txt"}
        textos = {c: leer_texto(carpeta / a).strip() for c, a in campos.items() if (carpeta / a).is_file()}
        if textos:
            recursos.setdefault("google-play", {})[carpeta.name] = textos
    ios = proyecto / "fastlane" / "metadata"
    for carpeta in sorted(ios.glob("*")) if ios.is_dir() else []:
        if carpeta.name in ("android", "review_information", "trade_representative_contact_information"):
            continue
        campos = {"nombre": "name.txt", "subtitulo": "subtitle.txt", "descripcion": "description.txt",
                  "palabras-clave": "keywords.txt", "texto-promocional": "promotional_text.txt"}
        textos = {c: leer_texto(carpeta / a).strip() for c, a in campos.items() if (carpeta / a).is_file()}
        if textos:
            recursos.setdefault("app-store", {})[carpeta.name] = textos
    return recursos


def detectar_agents(proyecto):
    agents = proyecto / "AGENTS.md"
    if not agents.is_file():
        return None
    texto = leer_texto(agents)
    titulo = re.search(r"^#\s+(.+)$", texto, re.M)
    perfil = re.search(r"^[\s*-]*Perfil:\s*(.+)$", texto, re.M)
    return {"titulo": titulo.group(1).strip() if titulo else None, "perfil": perfil.group(1).strip() if perfil else None,
            "producto": re.search(r"^## Producto\b", texto, re.M) is not None,
            "lanzamiento": re.search(r"^## Lanzamiento\b", texto, re.M) is not None}


def nombre_app(proyecto, apps):
    for strings in recorrer(proyecto, nombres=("strings.xml",)):
        if strings.parent.name == "values":
            m = re.search(r'<string name="app_name"[^>]*>([^<]+)</string>', leer_texto(strings))
            if m:
                return m.group(1).strip()
    for app in apps:
        if app.get("nombre"):
            return app["nombre"]
    for plist in recorrer(proyecto, nombres=("Info.plist",), profundidad=5):
        m = re.search(r"<key>CFBundleDisplayName</key>\s*<string>([^<$]+)</string>", leer_texto(plist))
        if m:
            return m.group(1).strip()
    return None


def detectar(proyecto):
    """La detección completa del proyecto (§ 3 de la especificación)."""
    if not proyecto.is_dir():
        raise Fallo("No existe la carpeta del proyecto: %s" % proyecto)
    sdks, avisos = {}, []
    android, permisos_android, extras = detectar_android(proyecto, sdks, avisos)
    ios, permisos_ios, privacidad_ios = detectar_ios(proyecto, sdks)
    webs, react_native = detectar_web(proyecto, sdks)
    version_flutter = detectar_flutter(proyecto, sdks)
    apps = android + ios + webs
    if version_flutter:
        for app in apps:
            app["version"] = app.get("version") or version_flutter
    servicios, hosts, almacenamiento = detectar_codigo(proyecto)
    versiones, etiquetas = detectar_versiones(proyecto)
    idiomas = detectar_idiomas(proyecto)
    plataformas = sorted({a["plataforma"] for a in apps})
    if not apps:
        avisos.append("No se reconoció ninguna app Android, iOS ni web: revisa --proyecto o anota la plataforma en "
                      "el encargo.")
    if ios and not privacidad_ios:
        avisos.append("La app iOS no tiene PrivacyInfo.xcprivacy (el manifiesto de privacidad que pide Apple).")
    for sdk in sdks.values():
        if sdk["publicada"] and sdk["categoria"] in DESARROLLO:
            avisos.append("%s (%s) va en la versión publicada: %s." % (
                sdk["nombre"], CATEGORIAS_SDK[sdk["categoria"]], sdk["nota"] or "comprueba que no se use en ella"))
    multiplataforma = "flutter" if version_flutter else "react-native" if react_native else None
    return {"fecha": ahora(), "version_skill": VERSION, "plataformas": plataformas, "multiplataforma": multiplataforma,
            "nombre": nombre_app(proyecto, apps) or (detectar_agents(proyecto) or {}).get("titulo") or proyecto.name,
            "agents": detectar_agents(proyecto), "apps": apps,
            "permisos": permisos_android + permisos_ios, "android_extras": extras,
            "privacidad_ios": privacidad_ios,
            "sdks": sorted(sdks.values(), key=lambda s: (not s["publicada"], s["categoria"], s["id"])),
            "servicios": servicios, "hosts": hosts, "almacenamiento": almacenamiento, "idiomas": idiomas,
            "idioma_base": idioma_predeterminado(proyecto, idiomas), "versiones": versiones[:20], "tags": etiquetas, "producto": detectar_producto(proyecto),
            "recursos_tienda": detectar_recursos_tienda(proyecto), "graficos_tienda": detectar_graficos_tienda(proyecto),
            "visibilidad_app": detectar_visibilidad_app(proyecto) if android or ios else {}, "avisos": avisos,
            "riesgos_codigo": detectar_riesgos_codigo(proyecto, apps),
            "politica_en_app": detectar_politica_en_app(proyecto) if android or ios else None}


def huella(deteccion):
    """Lo que importa para una versión nueva: permisos, SDKs y servicios de la versión publicada, y la versión."""
    if not deteccion:
        return {}
    return {"permisos": sorted(p["corto"] for p in deteccion["permisos"] if p["publicada"]),
            "sdks": sorted(s["id"] for s in deteccion["sdks"] if s["publicada"]),
            "servicios": sorted(s["id"] for s in deteccion["servicios"]),
            "hosts": sorted(h["host"] for h in deteccion["hosts"]),
            "version": next((a.get("version") for a in deteccion["apps"] if a.get("version")), None)}


def cambios_desde(base, actual):
    """Lo nuevo y lo que se quitó entre dos huellas."""
    cambios = {}
    for clave in ("permisos", "sdks", "servicios", "hosts"):
        nuevos = sorted(set(actual.get(clave, [])) - set(base.get(clave, [])))
        quitados = sorted(set(base.get(clave, [])) - set(actual.get(clave, [])))
        if nuevos or quitados:
            cambios[clave] = {"nuevos": nuevos, "quitados": quitados}
    return cambios


def json_seguro(ruta):
    try:
        datos = leer_json(ruta, {})
    except Fallo:
        return {}
    return datos if isinstance(datos, dict) else {}


# ---------------------------------------------------------------------------------------------------------------
# El punto de partida, las tiendas, los idiomas y lo que se espera de cada sesión

def tiendas_de(datos):
    elegidas = datos["encargo"].get("tiendas")
    if elegidas:
        return elegidas
    plataformas = (datos.get("deteccion") or {}).get("plataformas") or []
    return [TIENDA_DE_PLATAFORMA[p] for p in plataformas if p in TIENDA_DE_PLATAFORMA]


def idiomas_de(datos):
    return datos["encargo"].get("idiomas") or []


def punto_de(datos):
    """El punto de partida: el que fijó el dueño o el que se deduce del registro."""
    if datos["encargo"].get("punto"):
        return datos["encargo"]["punto"]
    if datos["publicaciones"]:
        ultima = datos["publicaciones"][-1]
        actual = huella(datos.get("deteccion")).get("version")
        if actual and ultima.get("version") and actual != ultima["version"]:
            return "version-nueva"
        return "medicion"
    if datos["publicadas"]:
        return "publicada"
    return "primer-lanzamiento"


def por_publicar(datos):
    """La puerta 2 de este ciclo está en seguir y en este ciclo todavía no se publicó nada."""
    return (cumplido(datos, "P2") and len(datos["publicaciones"]) <= int(datos.get("publicaciones_previas") or 0)
            and punto_de(datos) != "medicion")


def ciclo_pendiente(datos):
    """Hay una versión nueva detectada después de la última publicación y todavía no empezó su ciclo."""
    return (bool(datos["publicaciones"]) and not datos["encargo"].get("punto") and punto_de(datos) == "version-nueva"
            and len(datos["publicaciones"]) > int(datos.get("publicaciones_previas") or 0))


def omitidas(datos):
    return OMITIDAS.get(punto_de(datos), ())


def sdks_publicados(datos, con_datos=False):
    sdks = [s for s in (datos.get("deteccion") or {}).get("sdks", []) if s["publicada"]]
    return [s for s in sdks if s["datos"]] if con_datos else sdks


def datos_esperados(datos):
    """{categoría: [de dónde sale]}: los datos que la app o sus SDKs recogen o envían, según el código."""
    esperados = {}
    deteccion = datos.get("deteccion") or {}
    for sdk in sdks_publicados(datos):
        for dato in sdk["datos"]:
            esperados.setdefault(dato, []).append(sdk["nombre"])
    for permiso in deteccion.get("permisos", []):
        dato = PERMISOS_DATOS.get(permiso["corto"])
        if permiso["publicada"] and dato:
            esperados.setdefault(dato, []).append("el permiso %s" % permiso["corto"])
    return esperados


def nombres_requeridos(datos):
    """Lo que la política de privacidad tiene que nombrar: cada SDK con datos y cada servicio de terceros, con sus
    nombres alternativos; y cada dato esperado. [(clave, texto, alias)]."""
    requeridos = []
    for sdk in sdks_publicados(datos, con_datos=True):
        alias = {sdk["nombre"], sdk["nombre"].split(" (")[0]}
        if sdk["id"].startswith("firebase") or sdk["id"] in ("crashlytics", "fcm", "firestore"):
            alias.add("Firebase")
        if sdk["id"] == "admob":
            alias.update({"AdMob", "Google Mobile Ads"})
        requeridos.append(("sdk:" + sdk["id"], "el SDK %s" % sdk["nombre"], sorted(alias)))
    for servicio in (datos.get("deteccion") or {}).get("servicios", []):
        if servicio.get("receptor") is False:  # solo una fuente de datos que la app atribuye: va en atribuciones
            continue
        corto = servicio["nombre"].split(" (")[0]
        requeridos.append(("servicio:" + servicio["id"], "el servicio %s" % servicio["nombre"],
                           sorted({servicio["nombre"], corto, servicio["id"]})))
    for dato in sorted(datos_esperados(datos)):
        requeridos.append(("dato:" + dato, "el dato «%s»" % DATOS[dato][0], list(DATOS[dato][1])))
    if (datos.get("deteccion") or {}).get("almacenamiento"):
        requeridos.append(("dato:almacenamiento-local", "lo que se guarda en el dispositivo",
                           list(DATOS["almacenamiento-local"][1])))
    return requeridos


# Lo que una política suele afirmar con nombre propio: (clave, patrón en la política, qué es, si el código lo tiene)
PROMESAS_POLITICA = (
    ("base-local", r"base de datos local|local database|\bsqlite\b|\broom\b", "una base de datos local (Room o SQLite)",
     lambda d: any(a["tipo"] in ("Room", "SQLite", "Core Data", "SwiftData", "IndexedDB")
                   for a in d.get("almacenamiento") or [])),
    ("shared-preferences", r"sharedpreferences|shared preferences", "SharedPreferences",
     # DataStore Preferences reemplaza a SharedPreferences: para el usuario es lo mismo (preferencias en el dispositivo)
     lambda d: any(a["tipo"] in ("SharedPreferences", "DataStore") for a in d.get("almacenamiento") or [])),
    ("reglas-copia", r"reglas de (copia de seguridad|backup)|backup rules|dataextractionrules|fullbackupcontent",
     "reglas de copia de seguridad", lambda d: not any(r["clave"] == "copia-seguridad"
                                                       for r in d.get("riesgos_codigo") or [])),
    ("analitica", r"\bfirebase\b|crashlytics|google analytics|\bsentry\b|\bamplitude\b|\bmixpanel\b",
     "un SDK de analítica o de errores", lambda d: any(s_["publicada"] and s_["categoria"] in ("analitica", "errores")
                                                         for s_ in d.get("sdks") or [])),
    ("anuncios-sdk", r"\badmob\b|google mobile ads|meta audience network|applovin|unity ads",
     "un SDK de anuncios", lambda d: any(s_["publicada"] and s_["categoria"] == "anuncios"
                                         for s_ in d.get("sdks") or [])),
)


def de_mas_en_politica(texto, datos):
    """Lo que la política afirma con nombre propio y el código no tiene: [(clave, qué)]."""
    deteccion = datos.get("deteccion") or {}
    bajo = plano(texto)
    return [(clave, que) for clave, patron, que, tiene in PROMESAS_POLITICA
            if re.search(patron, bajo) and not tiene(deteccion)]


RECOGE = re.compile(r"recopil|recolect|recogemos|recoge (?:automaticamente|datos|informacion)|"
                    r"we (?:automatically )?collect|collected automatically|automatically collect")
NIEGA = re.compile(r"\b(no|ni|nunca|ningun\w*|never|not|don'?t|do not|neither|nor)\b")


def politica_dice_que_recoge(texto):
    """La primera frase de la política que dice que la app recoge datos (sin una negación en ella), o None."""
    for frase in re.split(r"(?<=[.;])\s+|\n+", texto or ""):
        bajo = plano(frase)
        if RECOGE.search(bajo) and not NIEGA.search(bajo):
            limpia = re.sub(r"\s+", " ", frase).strip(" #*-")
            return limpia[:140] + ("…" if len(limpia) > 140 else "")
    return None


def faltan_en(texto, requeridos):
    bajo = plano(texto)
    return [(clave, que) for clave, que, alias in requeridos if not any(plano(a) in bajo for a in alias)]


def requiere_cuentas(datos):
    return any(s["categoria"] == "cuentas" for s in sdks_publicados(datos))


def requiere_atribuciones(datos):
    return bool((datos.get("deteccion") or {}).get("servicios"))


# ---------------------------------------------------------------------------------------------------------------
# Brechas: lo que el código hace y la declaración, la política o la ficha no dicen. Cada brecha la cubre una fila de
# la matriz de cumplimiento (1b), con el estado que legal le dé.

def calcular_brechas(datos):
    """[(clave, tipo, tienda, texto)] con lo que hoy no coincide."""
    brechas = []
    deteccion = datos.get("deteccion") or {}
    tiendas = tiendas_de(datos)
    esperados = datos_esperados(datos)
    for tienda in [t for t in tiendas if t in TIENDAS_APP]:
        declaracion = datos["declaraciones"].get(tienda)
        publicada = datos["publicadas"].get(tienda)
        if declaracion:
            for dato, origenes in sorted(esperados.items()):
                if dato not in declaracion.get("datos", []):
                    brechas.append(("no-declarado:%s:%s" % (tienda, dato), "no-declarado", tienda,
                                    "%s: el código recoge o envía «%s» (%s) y la declaración publicada no lo dice" % (
                                        TIENDAS[tienda], DATOS[dato][0], y_lista(origenes))))
        elif publicada:
            brechas.append(("sin-declaracion:%s" % tienda, "sin-declaracion", tienda,
                            "%s: la app está publicada y su declaración de datos no está registrada (`declaracion`)%s"
                            % (TIENDAS[tienda], "; la ficha muestra: «%s»" % publicada["seguridad_datos"]
                               if publicada.get("seguridad_datos") else "")))
        if publicada and not publicada.get("privacidad"):
            brechas.append(("sin-politica:%s" % tienda, "sin-politica", tienda,
                            "%s: la ficha publicada no enlaza una política de privacidad" % TIENDAS[tienda]))
    politica = datos["declaraciones"].get("politica")
    if politica:
        texto = leer_texto(Path(datos["_carpeta"]) / politica["archivo"]) if datos.get("_carpeta") else ""
        for clave, que in faltan_en(texto, nombres_requeridos(datos)):
            brechas.append(("politica:%s" % clave, "politica", None,
                            "la política de privacidad publicada no menciona %s" % que))
        for clave, que in de_mas_en_politica(texto, datos):
            brechas.append(("politica-de-mas:%s" % clave, "politica", None,
                            "la política de privacidad publicada describe %s y el código no lo tiene: la política "
                            "dice lo que la app hace hoy" % que))
        frase = politica_dice_que_recoge(texto)
        for tienda in [t for t in tiendas if t in TIENDAS_APP]:
            declaracion = datos["declaraciones"].get(tienda)
            if frase and declaracion and not declaracion.get("datos"):
                brechas.append(("contradiccion:%s" % tienda, "contradiccion", tienda,
                                "%s: la declaración de datos dice que la app no recoge datos y la política publicada "
                                "dice que sí («%s»): las dos dicen lo mismo, y lo mismo que el código" % (
                                    TIENDAS[tienda], frase)))
    receptores = [x["nombre"] for x in deteccion.get("servicios") or [] if x.get("receptor") is not False]
    for tienda in [t for t in tiendas if t in TIENDAS_APP]:
        declaracion = datos["declaraciones"].get(tienda)
        if receptores and declaracion and not declaracion.get("datos"):
            brechas.append(("receptores:%s" % tienda, "receptores", tienda,
                            "%s: la declaración dice que la app no recoge ni comparte datos y %s recibe en cada "
                            "llamada al menos la IP y lo consultado: decide con la ayuda de Seguridad de los datos "
                            "si eso es efímero (y no se muestra) o se declara, leyendo cuánto lo guarda ese servicio"
                            % (TIENDAS[tienda], y_lista(receptores))))
    if "google-play" in tiendas:
        for permiso in deteccion.get("permisos", []):
            if permiso["publicada"] and permiso["corto"] in PERMISOS_SENSIBLES:
                brechas.append(("permiso-sensible:%s" % permiso["corto"], "permiso-sensible", "google-play",
                                "el permiso %s tiene una política propia en Google Play y puede pedir una declaración "
                                "en la consola" % permiso["corto"]))
    for servicio in deteccion.get("servicios", []):
        if not servicio["atribucion"]:
            continue
        faltan = []
        if servicio["id"] in ATRIBUCION_UI and "aviso_ui" in servicio:
            if not servicio["aviso_ui"]:
                faltan.append("el aviso en los textos de la interfaz")
            if not servicio["logo"]:
                faltan.append("el logo entre los recursos gráficos")
        elif not servicio["en_ui"]:
            faltan.append("la atribución en la interfaz")
        if faltan:
            parcial = servicio.get("en_ui") and servicio["id"] in ATRIBUCION_UI
            brechas.append(("sin-atribucion:%s" % servicio["id"], "sin-atribucion", None,
                            "%sno se encontró %s que pide %s: %s" % (
                                "la interfaz ya nombra a %s (%s), pero " % (servicio["nombre"], ", ".join(
                                    servicio["en_ui"][:2])) if parcial else "", y_lista(faltan), servicio["nombre"],
                                servicio["atribucion"])))
    for sdk in sdks_publicados(datos):
        if sdk["categoria"] in DESARROLLO:
            brechas.append(("desarrollo:%s" % sdk["id"], "desarrollo", None,
                            "%s (%s) va en la versión publicada (está como implementation): %s; si solo se usa "
                            "con una condición de desarrollo, no corre pero va en el paquete: pásalo a "
                            "debugImplementation" % (sdk["nombre"], CATEGORIAS_SDK[sdk["categoria"]],
                                                     sdk["nota"] or "comprueba que no se use en ella")))
    for host in deteccion.get("hosts", []):
        brechas.append(("host:%s" % host["host"], "host", None,
                        "la app llama a %s (%s) y no es un servicio identificado: qué datos recibe y con qué términos"
                        % (host["host"], ", ".join(host["archivos"][:2]))))
    for riesgo in deteccion.get("riesgos_codigo") or []:
        brechas.append(("codigo:%s" % riesgo["clave"], "codigo", None, "%s (%s)" % (riesgo["texto"], ", ".join(
            riesgo["archivos"]))))
    if deteccion.get("politica_en_app") == [] and any(t in tiendas for t in TIENDAS_APP):
        brechas.append(("sin-politica-en-app", "sin-politica-en-app", None,
                        "la app no enlaza su política de privacidad dentro de la app (ningún texto de la interfaz la "
                        "nombra): Google Play la pide en la consola y dentro de la app"))
    for tienda, publicada in sorted(datos.get("publicadas", {}).items()):
        if publicada.get("privacidad") and url_editable(publicada["privacidad"]):
            brechas.append(("politica-editable:%s" % tienda, "politica-editable", tienda,
                            "%s: la ficha enlaza la política en una URL editable o privada (%s), no en una página "
                            "pública de solo lectura" % (TIENDAS[tienda], publicada["privacidad"])))
    if "ios" in deteccion.get("plataformas", []) and not deteccion.get("privacidad_ios"):
        brechas.append(("sin-xcprivacy", "sin-xcprivacy", "app-store",
                        "la app iOS no tiene el manifiesto de privacidad PrivacyInfo.xcprivacy"))
    if punto_de(datos) == "version-nueva":
        for clave, cambio in (deteccion.get("cambios") or {}).items():
            for nuevo in cambio["nuevos"]:
                brechas.append(("nuevo:%s:%s" % (clave, nuevo), "nuevo", None,
                                "nuevo desde la última publicación (%s): %s" % (clave, nuevo)))
    return brechas


def actualizar_brechas(datos, carpeta):
    """Recalcula las brechas y conserva sus IDs; las que ya no aparecen quedan resueltas (no se borran). También
    recalcula las mejoras de visibilidad."""
    actualizar_visibilidad(datos)
    datos["_carpeta"] = str(carpeta)
    actuales = calcular_brechas(datos)
    datos.pop("_carpeta", None)
    vistas = set()
    for clave, tipo, tienda, texto in actuales:
        vistas.add(clave)
        previa = datos["brechas"].get(clave)
        if previa:
            previa.update(texto=texto, abierta=True)
            previa.pop("resuelta", None)
        else:
            numero_ = max([int(b["id"][2:]) for b in datos["brechas"].values()] or [0]) + 1
            datos["brechas"][clave] = {"id": "B-%d" % numero_, "tipo": tipo, "tienda": tienda, "texto": texto,
                                       "abierta": True, "fecha": ahora()}
    for clave, brecha in datos["brechas"].items():
        if clave not in vistas and brecha.get("abierta"):
            brecha.update(abierta=False, resuelta=ahora())


def brechas_abiertas(datos):
    return [b for b in datos["brechas"].values() if b.get("abierta")]


def brechas_sin_fila(datos):
    cubiertas = {b for f in datos["filas"].values() for b in f.get("brechas", [])}
    return [b for b in brechas_abiertas(datos) if b["id"] not in cubiertas]


# ---------------------------------------------------------------------------------------------------------------
# Visibilidad (ASO y SEO): lo que falta para que la app se encuentre, según el estándar vigente. Cada mejora (V-…) se
# decide en la 1a (tarea para hb-implement, la ficha, la consola o descartada con su motivo) y `detectar` comprueba
# que quedó hecha.

TEMAS_VISIBILIDAD = {"indexacion": "Indexación y rastreo", "metadatos": "Título y descripción",
                     "compartir": "Vista previa al compartir", "idiomas": "Idiomas",
                     "datos-estructurados": "Datos estructurados", "enlaces": "Enlaces entre la web y la app",
                     "resenas": "Reseñas dentro de la app", "graficos": "Ícono, capturas y gráficos"}
PRIORIDADES = ("alta", "media", "baja")
DECISIONES_V = {"tarea": "tarea para hb-implement", "ficha": "en la ficha (sesión 2)",
                "consola": "en la consola de la tienda", "descartada": "descartada"}


def base_idioma(idioma):
    return (idioma or "").split("-")[0].split("_")[0].lower()


def calcular_visibilidad(datos):
    """[(clave, tienda, tema, prioridad, texto, propuesta, donde)] con lo que la app no tiene para encontrarse."""
    mejoras = []
    deteccion = datos.get("deteccion") or {}
    tiendas = tiendas_de(datos)
    apps = deteccion.get("apps") or []
    plataformas = {a["plataforma"] for a in apps}
    webs = [a for a in apps if a["plataforma"] == "web"]
    hay_web = bool(webs) or "web" in tiendas

    def mejora(clave, tienda, tema, prioridad, texto, propuesta, donde="codigo"):
        mejoras.append((clave, tienda, tema, prioridad, texto, propuesta, donde))
    if "web" in tiendas:
        for app in webs:
            seo = app.get("seo") or {}
            m = app["modulo"]
            nombre = "la web%s (%s)" % ("" if m == "." else " de %s" % m, app.get("framework") or "HTML")
            if app.get("render") == "csr":
                mejora("web:%s:csr" % m, "web", "indexacion", "alta",
                       "%s arma sus páginas solo en el navegador (CSR): los buscadores pueden no ver el contenido o "
                       "verlo tarde, y las vistas previas al compartir salen vacías" % nombre,
                       "Generar las páginas públicas en el servidor o de antemano (SSR, SSG o prerender) con %s; si la "
                       "web es solo una app detrás de un inicio de sesión, descártalo con ese motivo" % (
                           app.get("framework") or "el framework"))
            if seo.get("robots_bloquea"):
                mejora("web:%s:robots-bloquea" % m, "web", "indexacion", "alta",
                       "el robots.txt de %s le cierra todo el sitio a Google (Disallow: /)" % nombre,
                       "Permitir el rastreo de las páginas públicas y bloquear solo lo privado")
            if seo.get("noindex"):
                mejora("web:%s:noindex" % m, "web", "indexacion", "alta",
                       "%s pone noindex (%s): si llega a la versión publicada, Google no la indexa" % (
                           nombre, ", ".join(seo["noindex"])),
                       "Dejar noindex solo en los entornos de prueba (por variable de entorno) o en páginas privadas")
            for clave, tema, prioridad, que, propuesta in (
                    ("titulo", "metadatos", "alta", "un título (<title>) por página",
                     "Un título único y descriptivo por página, con la búsqueda principal al inicio y la marca al "
                     "final"),
                    ("descripcion", "metadatos", "alta", "una meta description",
                     "Una meta description única por página que resuma el contenido y la propuesta de valor"),
                    ("robots", "indexacion", "media", "robots.txt",
                     "Agregar robots.txt en la raíz del sitio, con la línea Sitemap"),
                    ("sitemap", "indexacion", "media", "un sitemap",
                     "Generar sitemap.xml con las URL canónicas (o el plugin de sitemap del framework) y enviarlo en "
                     "Search Console"),
                    ("canonical", "metadatos", "media", "la URL canónica (rel=canonical)",
                     "Declarar la URL canónica de cada página para evitar duplicados"),
                    ("og", "compartir", "media", "Open Graph (og:title, og:image…)",
                     "Agregar Open Graph con título, descripción, imagen y URL para las vistas previas al compartir"),
                    ("lang", "idiomas", "media", "el idioma de la página (<html lang>)",
                     "Declarar el idioma en <html lang> de cada página"),
                    ("twitter", "compartir", "baja", "la tarjeta de X (twitter:card)",
                     "Agregar twitter:card (summary_large_image) para la vista previa en X"),
                    ("jsonld", "datos-estructurados", "baja", "JSON-LD (datos estructurados)",
                     "Agregar JSON-LD de schema.org (WebSite u Organization, y SoftwareApplication si presenta una "
                     "app) y validarlo con la prueba de resultados enriquecidos"),
                    ("favicon", "graficos", "baja", "favicon",
                     "Agregar el favicon (y apple-touch-icon): Google lo muestra junto al resultado")):
                if not seo.get(clave):
                    mejora("web:%s:sin-%s" % (m, clave), "web", tema, prioridad,
                           "no se encontró %s en %s" % (que, nombre), propuesta)
            if len({base_idioma(i) for i in idiomas_de(datos)}) > 1 and not seo.get("hreflang"):
                mejora("web:%s:sin-hreflang" % m, "web", "idiomas", "media",
                       "%s va en varios idiomas y no declara hreflang" % nombre,
                       "Declarar hreflang en cada versión de idioma (recíproco y con x-default)")
            regiones = sorted(i for i in idiomas_de(datos) if "-" in i and not re.match(r"^[A-Za-z]{2}$",
                                                                                         i.split("-", 1)[1]))
            if len({base_idioma(i) for i in idiomas_de(datos)}) > 1 and regiones:
                mejora("web:%s:hreflang-region" % m, "web", "idiomas", "media",
                       "los idiomas %s no son códigos válidos para hreflang (Google acepta el idioma ISO 639-1 y, si "
                       "hace falta, un país ISO 3166-1 de dos letras)" % ", ".join(regiones),
                       "Usar en hreflang el idioma solo (es) o uno por país (es-MX, es-AR…), más x-default")
            if "ios" in plataformas and not seo.get("banner_ios"):
                mejora("web:%s:sin-banner-ios" % m, "web", "enlaces", "baja",
                       "%s no muestra el Smart App Banner de la app de iOS" % nombre,
                       "Agregar <meta name=\"apple-itunes-app\" content=\"app-id=…\"> en las páginas que llevan a la "
                       "app")
            if "android" in plataformas and app.get("pwa") and not seo.get("related_applications"):
                mejora("web:%s:sin-app-relacionada" % m, "web", "enlaces", "baja",
                       "el manifiesto de %s no enlaza la app de Android (related_applications)" % nombre,
                       "Agregar related_applications con el id de Google Play al manifiesto web")
    visibilidad = deteccion.get("visibilidad_app") or {}
    moviles = [t for t in tiendas if t in TIENDAS_APP and {"google-play": "android", "app-store": "ios"}[t] in
               plataformas]
    if moviles and not visibilidad.get("resenas"):
        apis = y_lista([{"google-play": "In-App Review de Google Play", "app-store": "requestReview de StoreKit"}[t]
                        for t in moviles])
        mejora("app:sin-resenas", moviles[0] if len(moviles) == 1 else None, "resenas", "media",
               "la app no pide reseñas dentro de la app: la nota y la cantidad de reseñas pesan en la ficha",
               "Pedir la reseña con la API de la tienda (%s) después de un momento de éxito que la app pueda ver "
               "(por ejemplo, una acción que el usuario completa), sin incentivos ni preguntas previas" % apis)
    if "google-play" in moviles:
        if visibilidad.get("enlaces_https"):
            mejora("android:enlaces-sin-verificar", "google-play", "enlaces", "media",
                   "la app abre enlaces https sin verificar el dominio (%s): Android muestra el selector o los abre "
                   "en el navegador" % ", ".join(visibilidad["enlaces_https"]),
                   "Agregar android:autoVerify=\"true\" a esos intent-filter y publicar assetlinks.json en el dominio")
        elif hay_web and not visibilidad.get("enlaces_verificados"):
            mejora("android:sin-app-links", "google-play", "enlaces", "baja",
                   "la web y la app no están enlazadas: los enlaces de la web no abren la app (App Links)",
                   "Agregar App Links verificados (intent-filter con autoVerify y assetlinks.json en la web)")
        if not visibilidad.get("icono_adaptativo"):
            mejora("android:sin-icono-adaptativo", "google-play", "graficos", "baja",
                   "la app no tiene ícono adaptativo (adaptive-icon)",
                   "Agregar el ícono adaptativo (capa de fondo y de primer plano) en mipmap-anydpi-v26")
    if "app-store" in moviles:
        if hay_web and not visibilidad.get("enlaces_universales"):
            mejora("ios:sin-universal-links", "app-store", "enlaces", "baja",
                   "la web y la app de iOS no están enlazadas (Universal Links)",
                   "Agregar el entitlement Associated Domains (applinks:) y apple-app-site-association en la web")
        if not visibilidad.get("icono_ios"):
            mejora("ios:sin-icono", "app-store", "graficos", "baja", "no se encontró el AppIcon de la app de iOS",
                   "Agregar el ícono de 1024 × 1024 en Assets.xcassets/AppIcon")
    seo_web = {c: [d for w in webs for d in (w.get("seo") or {}).get(c, [])] for c in ("assetlinks", "aasa")}
    if webs and visibilidad.get("enlaces_verificados") and not seo_web["assetlinks"]:
        mejora("web:sin-assetlinks", "web" if "web" in tiendas else None, "enlaces", "media",
               "la app verifica su dominio (autoVerify) y la web del proyecto no publica .well-known/assetlinks.json",
               "Publicar assetlinks.json con el id y la huella del certificado de firma de Google Play")
    if webs and visibilidad.get("enlaces_universales") and not seo_web["aasa"]:
        mejora("web:sin-aasa", "web" if "web" in tiendas else None, "enlaces", "media",
               "la app de iOS declara Universal Links y la web del proyecto no publica apple-app-site-association",
               "Publicar .well-known/apple-app-site-association con el appID y las rutas")
    idiomas_app = {base_idioma(i) for i in (deteccion.get("idiomas") or []) + [deteccion.get("idioma_base")] if i}
    idiomas_ficha = {base_idioma(i) for i in idiomas_de(datos)}
    faltan = sorted(idiomas_app - idiomas_ficha)
    if idiomas_ficha and faltan and moviles:
        mejora("ficha:idiomas", None, "idiomas", "media",
               "la app está traducida a %s y la ficha no" % ", ".join(faltan),
               "Agregar la ficha en %s (encargo --idiomas): la ficha en el idioma del usuario mejora la conversión"
               % ", ".join(faltan), "ficha")
    for tienda, por_idioma in sorted((deteccion.get("graficos_tienda") or {}).items()):
        if tienda not in moviles:
            continue
        for idioma, graficos in sorted(por_idioma.items()):
            minimo = 4 if tienda == "google-play" else 3
            if graficos.get("capturas", 0) < minimo:
                mejora("ficha:capturas:%s:%s" % (tienda, idioma), tienda, "graficos",
                       "media" if tienda == "google-play" else "baja",
                       "%s %s: %d capturas de teléfono en fastlane" % (TIENDAS[tienda], idioma,
                                                                       graficos.get("capturas", 0)),
                       "Subir al menos %d capturas que cuenten el valor de la app en el orden del guion" % minimo,
                       "ficha")
            if tienda == "google-play" and not graficos.get("grafico_destacado"):
                mejora("ficha:grafico-destacado:%s" % idioma, tienda, "graficos", "alta",
                       "Google Play %s: falta el gráfico destacado (featureGraphic), que la ficha exige" % idioma,
                       "Agregar el gráfico destacado de 1024 × 500", "ficha")
    for tienda in moviles:
        if tienda not in (deteccion.get("graficos_tienda") or {}) and tienda in datos.get("publicadas", {}):
            mejora("ficha:graficos-publicados:%s" % tienda, tienda, "graficos", "media",
                   "%s: el repo no guarda las capturas ni los gráficos (fastlane), así que la detección no los ve" %
                   TIENDAS[tienda],
                   "Revisar a mano la ficha publicada: al menos %d capturas que muestren la app actual (no el splash "
                   "ni una versión vieja)%s; lo que falte va con `visibilidad --nueva`" % (
                       4 if tienda == "google-play" else 3, ", el gráfico destacado y el ícono" if tienda ==
                       "google-play" else " y el ícono"), "ficha")
        publicada = datos.get("publicadas", {}).get(tienda) or {}
        titulo = (publicada.get("titulo") or "").strip()
        if titulo and len(re.findall(r"\w+", titulo)) <= 2 and len(titulo) <= 18:
            mejora("ficha:titulo-solo-nombre:%s" % tienda, tienda, "metadatos", "media",
                   "%s: el título publicado («%s») es solo el nombre y no dice qué hace la app: la búsqueda solo la "
                   "encuentra por su nombre" % (TIENDAS[tienda], titulo),
                   "Sumar al nombre la búsqueda principal (hasta 30 caracteres%s), sin rango ni promoción" % (
                       "; el subtítulo suma otros 30" if tienda == "app-store" else ""), "ficha")
        descripcion = (publicada.get("descripcion") or "").strip()
        if descripcion and (len(descripcion) < 300 or len(re.findall(r"[.!?](\s|$)", descripcion)) < 2):
            mejora("ficha:descripcion-corta:%s" % tienda, tienda, "metadatos", "media",
                   "%s: la descripción publicada tiene %d caracteres: no cuenta el valor ni lleva las palabras "
                   "objetivo" % (TIENDAS[tienda], len(descripcion)),
                   "Escribir la descripción completa (hasta 4000 caracteres), con lo principal y las palabras objetivo "
                   "en las primeras líneas", "ficha")
    return mejoras


def actualizar_visibilidad(datos):
    """Recalcula las mejoras y conserva sus IDs y decisiones; las que ya no aparecen quedan hechas (verificadas)."""
    vistas = set()
    registro = datos.setdefault("visibilidad", {})
    for clave, tienda, tema, prioridad, texto, propuesta, donde in calcular_visibilidad(datos):
        vistas.add(clave)
        previa = registro.get(clave)
        if previa:
            previa.update(texto=texto, prioridad=prioridad, abierta=True)
            if not previa.get("propuesta_corregida"):  # una propuesta corregida a mano no se pisa
                previa["propuesta"] = propuesta
            previa.pop("verificada", None)
        else:
            numero_ = max([int(v["id"][2:]) for v in registro.values()] or [0]) + 1
            registro[clave] = {"id": "V-%d" % numero_, "tienda": tienda, "tema": tema, "prioridad": prioridad,
                               "texto": texto, "propuesta": propuesta, "donde": donde, "abierta": True,
                               "fecha": ahora()}
    for clave, item in registro.items():
        if item.get("manual"):  # la anotó un agente: se cierra con su tarea hecha o al decidirla fuera del código
            decision = item.get("decision") or {}
            tarea = datos.get("tareas", {}).get(decision.get("tarea") or "")
            hecha = bool(tarea and tarea.get("hecha"))
            if item.get("abierta") and hecha:
                item.update(abierta=False, verificada=ahora())
            elif not item.get("abierta") and decision.get("tipo") == "tarea" and not hecha:
                item["abierta"] = True
                item.pop("verificada", None)
        elif clave not in vistas and item.get("abierta"):
            item.update(abierta=False, verificada=ahora())


def visibilidad_abierta(datos, prioridades=PRIORIDADES):
    return sorted([v for v in datos.get("visibilidad", {}).values() if v.get("abierta") and v["prioridad"] in
                   prioridades], key=lambda v: int(v["id"][2:]))


def visibilidad_sin_decidir(datos, prioridades=("alta", "media")):
    return [v for v in visibilidad_abierta(datos, prioridades) if not v.get("decision")]


def visibilidad_pendiente(datos):
    """Las mejoras altas que todavía frenan la puerta 2: sin decidir, o decididas como tarea y abiertas (la tarea
    sin hacer, o hecha y la detección todavía la ve: se decide de nuevo, con otra tarea o con su motivo)."""
    pendientes = []
    for v in visibilidad_abierta(datos, ("alta",)):
        decision = v.get("decision") or {}
        if not decision or decision.get("tipo") == "tarea":
            pendientes.append(v)
    return pendientes


# ---------------------------------------------------------------------------------------------------------------
# Lo que la matriz de cumplimiento (1b) tiene que cubrir, por tienda

def temas_requeridos(datos):
    """[(tienda, tema, elemento o None, por qué)]: las filas que la 1b tiene que tener."""
    requeridos = []
    deteccion = datos.get("deteccion") or {}
    nuevos = deteccion.get("cambios") or {}
    solo_cambios = punto_de(datos) == "version-nueva"
    categorias = {s["categoria"] for s in sdks_publicados(datos)}
    for tienda in tiendas_de(datos):
        if tienda in TIENDAS_APP:
            base = ("datos", "privacidad", "ley") if solo_cambios else (
                "datos", "privacidad", "ley", "cuenta", "clasificacion", "marcas")
            requeridos += [(tienda, tema, None, TEMAS[tema]) for tema in base]
            permisos = [p["corto"] for p in deteccion.get("permisos", []) if p["publicada"]]
            if solo_cambios:
                permisos = [p for p in permisos if p in (nuevos.get("permisos") or {}).get("nuevos", [])]
            requeridos += [(tienda, "permisos", p, "el permiso %s" % p) for p in permisos]
        else:
            requeridos += [(tienda, tema, None, TEMAS[tema]) for tema in (
                ("privacidad", "ley") if solo_cambios else ("privacidad", "ley", "marcas"))]
        if "anuncios" in categorias:
            requeridos.append((tienda, "anuncios", None, "los SDKs de anuncios"))
        if "pagos" in categorias:
            requeridos.append((tienda, "pagos", None, "los SDKs de pagos"))
        for servicio in deteccion.get("servicios", []):
            if not solo_cambios or servicio["id"] in (nuevos.get("servicios") or {}).get("nuevos", []):
                requeridos.append((tienda, "terceros", servicio["id"], servicio["nombre"]))
    return requeridos


def fila_cubre(fila, tienda, tema, elemento):
    if fila["tema"] != tema or (fila.get("tiendas") and tienda not in fila["tiendas"]):
        return False
    if elemento is None:
        return True
    elementos = {normal(e) for e in fila.get("elementos", [])} | {normal(e.rsplit(".", 1)[-1])
                                                                   for e in fila.get("elementos", [])}
    return normal(elemento) in elementos or normal(elemento.rsplit(".", 1)[-1]) in elementos


def temas_sin_fila(datos):
    filas = list(datos["filas"].values())
    return [r for r in temas_requeridos(datos) if not any(fila_cubre(f, r[0], r[1], r[2]) for f in filas)]


def filas_abiertas(datos, estado):
    return [f for f in datos["filas"].values() if f["estado"] == estado and not f.get("resuelta")]


# ---------------------------------------------------------------------------------------------------------------
# La ficha: los textos de cada tienda y cada idioma, contra los límites y las políticas de metadatos

def leer_ficha(ruta):
    """{tienda: {campo: texto}} de ficha/<idioma>.md: secciones `## Google Play`, `## App Store` o `## Web`, y en cada
    una los campos como `### Título`."""
    fichas, tienda, campo = {}, None, None
    for linea in leer_texto(ruta).splitlines():
        h2 = re.match(r"^##\s+(.+?)\s*$", linea)
        h3 = re.match(r"^###\s+(.+?)\s*$", linea)
        if h2:
            nombre = normal(h2.group(1))
            tienda = "google-play" if "googleplay" in nombre else "app-store" if "appstore" in nombre else \
                "web" if nombre.startswith("web") else None
            campo = None
            continue
        if h3 and tienda:
            titulo = normal(re.sub(r"\(.*?\)", "", h3.group(1)))
            campo = TITULOS_CAMPO.get(titulo)
            if campo:
                fichas.setdefault(tienda, {})[campo] = ""
            continue
        if tienda and campo:
            fichas[tienda][campo] += linea + "\n"
    return {t: {c: re.sub(r"<!--.*?-->", "", v, flags=re.S).strip() for c, v in campos.items()}
            for t, campos in fichas.items()}


def largo(campo, texto):
    return len(texto.encode("utf-8")) if campo == "palabras-clave" else len(texto)


def revisar_texto_ficha(tienda, campos, datos):
    """[(nivel, texto)]: error (bloquea la puerta 2) o aviso, de una ficha de una tienda."""
    problemas = []
    obligatorios = OBLIGATORIOS_FICHA[tienda]
    if tienda == "web" and any(a.get("pwa") for a in (datos.get("deteccion") or {}).get("apps", [])):
        obligatorios += ("nombre", "nombre-corto")  # una PWA instalable muestra su nombre y su nombre corto
    for campo, nombre, limite in CAMPOS_FICHA[tienda]:
        texto = campos.get(campo, "")
        if MARCA_PENDIENTE.search(texto):
            problemas.append(("error", "%s está por completar" % nombre))
            continue
        if not texto and campo in obligatorios:
            problemas.append(("error", "falta %s" % nombre))
        elif largo(campo, texto) > limite:
            blando = (tienda, campo) in LIMITE_BLANDO
            problemas.append(("aviso" if blando else "error", "%s tiene %d %s y %s %d" % (
                nombre, largo(campo, texto), "bytes" if campo == "palabras-clave" else "caracteres",
                "Google corta el resultado alrededor de" if blando else "el límite es", limite)))
    visibles = [campos.get(c, "") for c in ("titulo", "nombre", "subtitulo", "descripcion-corta")]
    for campo, nombre in (("titulo", "título"), ("nombre", "nombre")):
        texto = campos.get(campo, "")
        if not texto:
            continue
        if EMOJI.search(texto):
            problemas.append(("error" if tienda == "google-play" else "aviso",
                              "el %s lleva emojis: la política de metadatos no los permite en el nombre" % nombre))
        promocion = re.search(PALABRAS_PROMOCION, plano(texto))
        if promocion:
            problemas.append(("error" if tienda == "google-play" else "aviso",
                              "el %s dice «%s»: la política de metadatos no permite rango, precio ni promoción en el "
                              "nombre" % (nombre, promocion.group(0).strip())))
        nuevo = re.search(PALABRA_NUEVO, plano(texto))
        if nuevo:
            problemas.append(("aviso", "el %s dice «%s»: si anuncia la app («¡nueva!»), la política de metadatos no lo "
                                       "permite; si es parte del nicho («new releases»), está bien" % (
                                           nombre, nuevo.group(0))))
        mayusculas = [p for p in re.findall(r"\b[A-ZÁÉÍÓÚÑ]{4,}\b", texto)]
        if mayusculas:
            problemas.append(("aviso", "el %s lleva palabras en mayúsculas (%s): solo si son parte de la marca" % (
                nombre, ", ".join(mayusculas))))
    corta = campos.get("descripcion-corta") or campos.get("subtitulo") or ""
    if corta and re.search(PALABRAS_PROMOCION, plano(corta)):
        problemas.append(("aviso", "la descripción corta promete rango, precio o promoción: revisa la política de "
                                   "metadatos"))
    descripcion = campos.get("descripcion", "")
    palabras = [p for p in re.findall(r"\w{4,}", plano(descripcion)) if p not in VACIAS]
    if len(palabras) >= 50:
        conteo = {}
        for palabra in palabras:
            conteo[palabra] = conteo.get(palabra, 0) + 1
        repetidas = [p for p, n in conteo.items() if n >= 6 and n / len(palabras) > 0.04]
        if repetidas:
            problemas.append(("aviso", "posible relleno de palabras clave en la descripción: %s (el aviso salta con "
                                       "una palabra 6 veces o más y más del 4 %% de las %d palabras)" % (", ".join(
                                           "%s ×%d" % (p_, conteo[p_]) for p_ in sorted(repetidas)[:5]),
                                           len(palabras))))
    servicios = [s["nombre"].split(" (")[0] for s in (datos.get("deteccion") or {}).get("servicios", [])]
    texto_total = " ".join(visibles + [descripcion])
    ajenas = [m for m in servicios + list(MARCAS_COMUNES) if re.search(r"(?<!\w)%s(?!\w)" % re.escape(m), texto_total)]
    if ajenas and not any(a in plano(texto_total) for a in AVISO_NO_OFICIAL):
        problemas.append(("aviso", "la ficha nombra marcas ajenas (%s) sin aclarar que la app no es oficial ni está "
                                   "afiliada" % ", ".join(sorted(set(ajenas))[:5])))
    capturas = (campos.get("capturas") or "").strip()
    if tienda != "web" and not capturas:
        problemas.append(("error", "falta el guion de capturas"))
    elif tienda == "google-play" and not MARCA_PENDIENTE.search(capturas) and len(
            re.findall(r"(?m)^\s*(?:\d+[.)]|[-*])\s+\S", capturas)) < 4:
        problemas.append(("aviso", "el guion tiene menos de 4 capturas: Google Play pide al menos 4 de 1080 px o más "
                                   "para que la app pueda salir en sus recomendaciones"))
    corta = campos.get("descripcion-corta") or ""
    if tienda == "google-play" and corta and plano(corta) in plano(descripcion):
        problemas.append(("aviso", "la descripción completa repite la descripción corta: la política de metadatos "
                                   "pide no repetirla"))
    return problemas + revisar_palabras(tienda, campos)


def revisar_palabras(tienda, campos):
    """[(nivel, texto)] del ASO o del SEO de una ficha: las palabras objetivo en los campos que más pesan y, en App
    Store, el campo de palabras clave sin bytes desperdiciados."""
    problemas = []
    objetivo = [p.strip() for p in re.split(r"[,\n]", campos.get("objetivo") or "") if p.strip()
                and not MARCA_PENDIENTE.search(p) and not p.strip().startswith("<!--")]
    if MARCA_PENDIENTE.search(campos.get("objetivo") or ""):
        problemas.append(("error", "Palabras objetivo está por completar"))
    elif not objetivo:
        problemas.append(("aviso", "sin «Palabras objetivo» no se comprueba el %s: anota las búsquedas que esta ficha "
                                   "quiere ganar" % ("SEO" if tienda == "web" else "ASO")))
    fuertes = {"google-play": ("titulo", "descripcion-corta"), "app-store": ("nombre", "subtitulo", "palabras-clave"),
               "web": ("titulo", "descripcion")}[tienda]
    texto_fuerte = " ".join(plano(campos.get(c, "")) for c in fuertes)
    palabras_fuertes = set(re.findall(r"\w+", texto_fuerte))
    descripcion = plano(campos.get("descripcion", ""))
    for frase in objetivo:
        palabras = re.findall(r"\w+", plano(frase))
        if re.search(r"\b%s\b" % r"\W+".join(re.escape(p) for p in palabras), texto_fuerte):
            continue
        if all(p in palabras_fuertes for p in palabras):
            if len(palabras) > 1:
                problemas.append(("aviso", "las palabras de «%s» están en %s, pero no juntas: como frase pesa más" % (
                    frase, y_lista([n for c, n, _ in CAMPOS_FICHA[tienda] if c in fuertes], "o"))))
            continue
        if all(re.search(r"\b%s\b" % re.escape(p), descripcion) for p in palabras):
            problemas.append(("aviso", "«%s» solo está en la descripción: pesa más en %s" % (frase, y_lista(
                [n for c, n, _ in CAMPOS_FICHA[tienda] if c in fuertes], "o"))))
        else:
            problemas.append(("aviso", "la palabra objetivo «%s» no aparece en la ficha" % frase))
    clave = campos.get("palabras-clave") or ""
    if tienda == "app-store" and clave and not MARCA_PENDIENTE.search(clave):
        if re.search(r",\s", clave):
            problemas.append(("aviso", "las palabras clave llevan espacios después de las comas: son bytes perdidos"))
        nombre = set(re.findall(r"\w+", plano(campos.get("nombre", "") + " " + campos.get("subtitulo", ""))))
        repetidas = sorted({p for p in re.findall(r"\w+", plano(clave)) if p in nombre})
        if repetidas:
            problemas.append(("aviso", "las palabras clave repiten lo que ya dicen el nombre o el subtítulo (%s): App "
                                       "Store ya las indexa" % ", ".join(repetidas[:6])))
        cortas = sorted({p.strip() for p in clave.split(",") if 0 < len(p.strip()) <= 2})
        if cortas:
            problemas.append(("aviso", "palabras clave de 2 caracteres o menos (%s): Apple pide más largas" %
                              ", ".join(cortas)))
        if re.search(r"\b(app|aplicacion|aplicación|game|juego)\b", plano(clave)):
            problemas.append(("aviso", "las palabras clave llevan «app» o «juego»: no suman búsquedas"))
    return problemas


def revisar_fichas(carpeta, datos):
    """{(tienda, idioma): [(nivel, texto)]} de cada ficha esperada; una ficha que falta es un error."""
    resultado = {}
    for idioma in idiomas_de(datos):
        ruta = carpeta / "ficha" / ("%s.md" % idioma)
        fichas = leer_ficha(ruta) if ruta.is_file() else {}
        for tienda in tiendas_de(datos):
            if not ruta.is_file():
                resultado[(tienda, idioma)] = [("error", "falta ficha/%s.md" % idioma)]
            elif tienda not in fichas:
                resultado[(tienda, idioma)] = [("error", "ficha/%s.md no tiene la sección de %s" % (
                    idioma, TIENDAS[tienda]))]
            else:
                resultado[(tienda, idioma)] = revisar_texto_ficha(tienda, fichas[tienda], datos)
    return resultado


# ---------------------------------------------------------------------------------------------------------------
# Los entregables de la sesión 2: documentos legales y formularios, coherentes con el código

FORMULARIOS = {"google-play": (("seguridad-datos", "Seguridad de los datos", True), ("clasificacion",
                                                                                      "Clasificación del contenido",
                                                                                      False),
                               ("contenido-app", "Contenido de la app (público objetivo, anuncios, acceso)", False)),
               "app-store": (("etiqueta-privacidad", "Etiqueta de privacidad", True),
                             ("clasificacion", "Clasificación por edad", False),
                             ("revision", "Información para la revisión de Apple", False))}


def documentos_esperados(datos):
    """[(ruta relativa, qué es, plantilla, comprueba coherencia)] de la sesión 2."""
    docs = []
    for idioma in idiomas_de(datos):
        docs.append(("ficha/%s.md" % idioma, "la ficha en %s" % idioma, "ficha.md", False))
        docs.append(("legal/privacidad-%s.md" % idioma, "la política de privacidad en %s" % idioma, "privacidad.md",
                     True))
        docs.append(("legal/terminos-%s.md" % idioma, "los términos y condiciones en %s" % idioma, "terminos.md",
                     False))
        if requiere_atribuciones(datos):
            docs.append(("legal/atribuciones-%s.md" % idioma, "el aviso de atribuciones en %s" % idioma,
                         "atribuciones.md", False))
        if requiere_cuentas(datos):
            docs.append(("legal/eliminacion-datos-%s.md" % idioma, "la eliminación de la cuenta y los datos en %s" %
                         idioma, "eliminacion-datos.md", False))
    for tienda in tiendas_de(datos):
        for nombre, que, coherencia in FORMULARIOS.get(tienda, ()):
            docs.append(("formularios/%s/%s.md" % (tienda, nombre), "%s de %s" % (que, TIENDAS[tienda]),
                         "%s-%s.md" % (tienda, nombre), coherencia))
    return docs


def problemas_documentos(carpeta, datos):
    """[(ruta, problema)] de los documentos de la sesión 2: faltan, quedan por completar o no coinciden con el
    código (la política de privacidad y los formularios de datos nombran cada SDK, servicio y dato detectado)."""
    problemas = []
    requeridos = nombres_requeridos(datos)
    datos_req = [r for r in requeridos if r[0].startswith("dato:")]
    for relativa, que, _, coherencia in documentos_esperados(datos):
        ruta = carpeta / relativa
        if not ruta.is_file():
            problemas.append((relativa, "falta %s" % que))
            continue
        if pendientes_en(ruta):
            problemas.append((relativa, "%s tiene %s por completar" % (que, plural(len(pendientes_en(ruta)),
                                                                                    "marcador"))))
        if coherencia:
            texto = leer_texto(ruta)
            for clave, falta in faltan_en(texto, requeridos if relativa.startswith("legal/") else datos_req):
                problemas.append((relativa, "%s no menciona %s" % (que, falta)))
        if relativa.startswith("legal/privacidad-"):
            problemas += [(relativa, "%s no dice %s" % (que, falta)) for falta in faltas_politica(leer_texto(ruta))]
    for relativa in sorted(r for r in (carpeta / "legal").glob("atribuciones-*.md")) if (
            carpeta / "legal").is_dir() else []:
        texto = leer_texto(relativa)
        for servicio in (datos.get("deteccion") or {}).get("servicios", []):
            alias = [servicio["nombre"], servicio["nombre"].split(" (")[0], servicio["id"]]
            if not any(plano(a) in plano(texto) for a in alias):
                problemas.append((relativo(relativa, carpeta), "el aviso de atribuciones no menciona %s" %
                                  servicio["nombre"]))
    return problemas


def faltas_politica(texto):
    """Lo mínimo que una política de privacidad dice siempre: quién responde, cómo contactarlo, los derechos y la
    fecha de la versión."""
    bajo = plano(texto)
    faltas = []
    if not re.search(r"responsable|controller|quienes somos|who we are", bajo):
        faltas.append("quién es el responsable")
    if not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+|https?://", texto):
        faltas.append("un contacto (un correo o una web)")
    if not re.search(r"derech|rights", bajo):
        faltas.append("los derechos de la persona y cómo ejercerlos")
    if not re.search(r"(ultima actualizacion|last updated|vigente desde|effective)[^\n]*\d{4}", bajo):
        faltas.append("la fecha de la versión («Última actualización: AAAA-MM-DD»)")
    return faltas


def tareas_abiertas(datos, urgencia=None):
    return [t for t in datos["tareas"].values() if not t.get("hecha") and (urgencia is None or t["urgencia"] ==
                                                                          urgencia)]


URGENCIA_DE = {"alta": "alta", "media": "media", "baja": "baja"}
# Quién resuelve una fila bloqueante según dónde se corrige: el checklist lo dice para que nadie lo tome por una falla
# de la sesión 2
QUIEN_RESUELVE = {"codigo": "hb-implement", "consola": "el dueño en la consola", "cuenta": "el dueño en su cuenta",
                  "documentos": "la sesión 2 y el dueño, que los publica", "ficha": "la sesión 2 y el dueño, que la "
                                                                                      "publica"}


def tarea_para_aplicar(datos):
    """Con `encargo --aplicar tareas`, la próxima tarea que el orquestador manda a hb-implement (las que bloquean y las
    urgentes primero), una vez aprobado el plan; None si no hay o si el dueño no lo autorizó."""
    if datos["encargo"].get("aplicar") != "tareas" or pausada(datos):
        return None
    if not cumplido(datos, "P1") and punto_de(datos) != "medicion":
        return None
    candidatas = [t for t in tareas_abiertas(datos) if not t.get("no_aplicada")]
    candidatas.sort(key=lambda t: (not t.get("bloquea"), URGENCIAS.index(t["urgencia"]), int(t["id"][2:])))
    return candidatas[0] if candidatas else None


def texto_aplicar(carpeta, proyecto, datos, tarea):
    return ("Usa hb-implement: implementa %s de %s («%s»; motivo: %s). Proyecto: %s. Sigue el AGENTS.md del proyecto, "
            "con sus tests y su DoD; no hagas commit ni push. Al terminar corre `%s`: vuelve a detectar el proyecto y "
            "comprueba que el problema ya no aparece. Si no se pudo, `%s`." % (
                tarea["id"], carpeta / "tareas.md", tarea["texto"], tarea.get("motivo") or "—", proyecto,
                orden("tarea --hecha %s --nota \"<qué cambió>\"" % tarea["id"], carpeta),
                orden("tarea --no-aplicada %s --nota \"<por qué>\"" % tarea["id"], carpeta)))


def items_checklist(carpeta, datos):
    """[(id, texto, estado, automático)] del checklist de la puerta 2. estado: ok, falta o manual."""
    items = []

    def item(ident, texto, ok, automatico=True, detalle=""):
        items.append((ident, texto + (": %s" % detalle if detalle and not ok else ""),
                      "ok" if ok else ("falta" if automatico else "manual"), automatico))
    bloqueantes = filas_abiertas(datos, "bloqueante")
    item("K1", "Sin filas bloqueantes abiertas en la matriz de cumplimiento", not bloqueantes,
         detalle=", ".join("%s (lo resuelve %s)" % (f["id"], QUIEN_RESUELVE.get(f.get("donde"), "la sesión que la "
                                                                                 "corrige")) for f in bloqueantes))
    sin_fila = brechas_sin_fila(datos)
    item("K2", "Cada brecha entre el código, la declaración y la política está cubierta por una fila", not sin_fila,
         detalle=", ".join(b["id"] for b in sin_fila))
    faltan_temas = temas_sin_fila(datos)
    item("K3", "La matriz cubre cada tema de cada tienda", not faltan_temas,
         detalle="; ".join("%s · %s" % (TIENDAS[t], q) for t, _, _, q in faltan_temas[:6]))
    fichas = revisar_fichas(carpeta, datos)
    errores_ficha = ["%s %s: %s" % (TIENDAS[t], i, texto) for (t, i), lista_ in sorted(fichas.items())
                     for nivel, texto in lista_ if nivel == "error"]
    item("K4", "La ficha de cada tienda e idioma cabe en los límites y cumple las políticas de metadatos",
         not errores_ficha, detalle="; ".join(errores_ficha[:6]))
    documentos = problemas_documentos(carpeta, datos)
    item("K5", "Los documentos legales y los formularios existen, están completos y coinciden con el código",
         not documentos, detalle="; ".join(p for _, p in documentos[:6]))
    urgentes = [t for t in tareas_abiertas(datos) if t.get("bloquea")]
    item("K6", "Las tareas de código de los bloqueantes están hechas", not urgentes,
         detalle="%s (las hace hb-implement)" % ", ".join(t["id"] for t in urgentes))
    if not idiomas_de(datos):
        item("K7", "El encargo dice en qué idiomas va la ficha", False)
    visibles = visibilidad_pendiente(datos)
    item("K8", "Las mejoras de visibilidad de prioridad alta (ASO y SEO) están decididas y sus tareas, hechas",
         not visibles, detalle=", ".join(v["id"] for v in visibles))
    adelantadas = [t for t in tareas_abiertas(datos) if t.get("asumida_en")]
    item("K9", "Ningún entregable describe algo que el código todavía no hace", not adelantadas,
         detalle="; ".join("%s describe %s (sin hacer): publícalo con la versión que la trae" % (
             ", ".join(t["asumida_en"]), t["id"]) for t in adelantadas) + " (lo resuelve hb-implement al hacer la "
                                                                        "tarea, no la sesión 2)")
    donde = datos["encargo"].get("documentos_url")
    if not donde or normal(donde) in ("sindefinir", "sindato"):
        donde = "la web que elija el dueño"
    if url_editable(donde):
        item("M1", "Los documentos legales están publicados en una URL pública de solo lectura (%s se puede editar: en "
                   "Google Docs, Archivo › Compartir › Publicar en la Web da una URL /pub; o una página estática), la "
                   "ficha y la app enlazan la política, y el enlace lleva a la política, no a una portada" % donde,
             False, automatico=False)
    else:
        item("M1", "Los documentos legales están publicados en %s, la ficha y la app enlazan la política de privacidad "
                   "y el enlace lleva a la política, no a una portada" % donde, False, automatico=False)
    if "google-play" in tiendas_de(datos) and datos["encargo"].get("cuenta") == "personal" and \
            punto_de(datos) == "primer-lanzamiento":
        item("M2", "Cuenta personal nueva de Google Play: la prueba cerrada antes de producción (los testers y los días "
                   "que pida la política vigente)", False, automatico=False)
    abogado = [f["id"] for f in datos["filas"].values() if f.get("abogado")]
    if abogado:
        item("M3", "Revisión de un abogado antes de publicar: %s" % ", ".join(abogado), False, automatico=False)
    if any(t in tiendas_de(datos) for t in TIENDAS_APP):
        item("M4", "Las capturas siguen el guion de cada ficha", False, automatico=False)
    del_dueno = marcas_del_dueno(carpeta)
    if del_dueno:
        item("M5", "Completa lo que solo sabe el dueño (marcado «<lo completa el dueño…>») en %s" % ", ".join(
            del_dueno), False, automatico=False)
    return items


def marcas_del_dueno(carpeta):
    """Los entregables con datos que solo puede dar el dueño (no bloquean el cierre; el checklist los lista)."""
    archivos = [a for d in ("ficha", "legal", "formularios") if (carpeta / d).is_dir()
                for a in sorted((carpeta / d).rglob("*.md"))]
    return [relativo(a, carpeta) for a in archivos if MARCA_DUENO.search(leer_texto(a))]


def url_editable(url):
    """Una URL donde el documento se puede editar o pide permiso, no una página publicada: la ficha no la acepta."""
    url = (url or "").strip().lower()
    return bool(re.search(r"docs\.google\.com/document/d/[^/]+/(edit|view|preview)|docs\.google\.com/document/d/"
                          r"[^/]+/?(\?|#|$)|drive\.google\.com/(file|open)|dropbox\.com/s|onedrive\.live\.com|"
                          r"1drv\.ms|notion\.so/.*\?pvs=|sharepoint\.com", url))


def checklist_completo(carpeta, datos):
    return all(estado == "ok" for _, _, estado, automatico in items_checklist(carpeta, datos) if automatico)


# ---------------------------------------------------------------------------------------------------------------
# Sesiones, revisiones, puertas y decisiones

def sesion_datos(datos, sesion):
    return datos["sesiones"].get(sesion) or {}


def cerrada(datos, sesion):
    return bool(sesion_datos(datos, sesion).get("cerrada"))


def estado_revision(datos, sesion):
    if sesion in SIN_REVISION:
        return "sin revisión"
    revision = sesion_datos(datos, sesion).get("revision") or {}
    if not cerrada(datos, sesion):
        return revision.get("estado") if revision.get("estado") == "devuelta" else "abierta"
    return revision.get("estado") if revision.get("estado") in ("aprobada", "observada") else "pendiente"


def revisada(datos, sesion):
    return sesion in SIN_REVISION or estado_revision(datos, sesion) in ("aprobada", "observada")


def decision_vigente(datos, puerta, medicion=None):
    for decision in reversed(datos["decisiones"]):
        if decision["puerta"] == puerta and decision.get("vigente") and (puerta != 3 or decision.get(
                "medicion") == medicion):
            return decision
    return None


def puerta_omitida(datos, puerta):
    return puerta in (1, 2) and all(s in omitidas(datos) for s in ETAPA_PUERTA[puerta])


def cumplido(datos, nodo):
    if nodo.startswith("P"):
        puerta = int(nodo[1])
        if puerta_omitida(datos, puerta):
            return True
        decision = decision_vigente(datos, puerta)
        return bool(decision and decision["decision"] == "seguir")
    if nodo in omitidas(datos):
        return True
    return cerrada(datos, nodo) and revisada(datos, nodo)


def disponible(datos, nodo):
    return all(cumplido(datos, previo) for previo in DEPENDE.get(nodo, []))


def pausada(datos):
    for puerta in (1, 2):
        decision = decision_vigente(datos, puerta)
        if decision and decision["decision"] == "pausar":
            return decision
    return None


def medicion_actual(datos):
    return datos["mediciones"][-1] if datos["mediciones"] else None


def fecha_de(texto):
    try:
        return datetime.strptime(str(texto)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def proxima_medicion(datos):
    """La fecha desde la que toca medir, o None si todavía no hay nada publicado que medir."""
    dias = int(datos["encargo"].get("dias_medicion") or DIAS_MEDICION)
    actual = medicion_actual(datos)
    if actual and not decision_vigente(datos, 3, actual["id"]):
        return None  # hay una medición en curso
    if actual:
        return fecha_de(actual["fecha"]) + timedelta(days=dias)
    if datos["publicaciones"]:
        return fecha_de(datos["publicaciones"][-1]["fecha"]) + timedelta(days=dias)
    if punto_de(datos) == "medicion":
        return hoy()
    return None


def medicion_abierta(datos):
    """La sesión 4 está abierta si hay una medición sin cerrar o si ya toca medir."""
    if not cumplido(datos, "0"):
        return False
    actual = medicion_actual(datos)
    if actual and not actual.get("cerrada"):
        return True
    fecha = proxima_medicion(datos)
    return fecha is not None and fecha <= hoy() and (cumplido(datos, "P2") or punto_de(datos) == "medicion" or
                                                    bool(datos["publicaciones"]))


def sesiones_abiertas(datos):
    if pausada(datos):
        return []
    abiertas = [s for s in ORDEN_SESIONES if s != "4" and s not in omitidas(datos) and not cerrada(datos, s)
                and disponible(datos, s)]
    if not abiertas and medicion_abierta(datos) and not revisiones_pendientes(datos):
        abiertas.append("4")
    return abiertas


def revisiones_pendientes(datos):
    return [s for s in ORDEN_SESIONES if s not in SIN_REVISION and s not in omitidas(datos)
            and estado_revision(datos, s) == "pendiente"]


def observadas(datos, sesiones):
    return [s for s in sesiones if estado_revision(datos, s) == "observada"]


def juicio_vigente(datos, puerta, medicion=None):
    for juicio in reversed(datos["juicios"]):
        if juicio["puerta"] == puerta and juicio.get("vigente") and (puerta != 3 or juicio.get("medicion") ==
                                                                    medicion):
            return juicio
    return None


def invalidar_juicios(datos, sesion):
    for puerta, etapa in ETAPA_PUERTA.items():
        if sesion in etapa:
            for juicio in datos["juicios"]:
                if juicio["puerta"] == puerta:
                    juicio["vigente"] = False


def puerta_pendiente(datos):
    """(puerta, medición) que espera al juez o a la decisión, o None."""
    if pausada(datos):
        return None
    for puerta in (1, 2):
        nodo = "P%d" % puerta
        if not puerta_omitida(datos, puerta) and disponible(datos, nodo) and not decision_vigente(datos, puerta):
            return puerta, None
    actual = medicion_actual(datos)
    if actual and actual.get("cerrada") and not decision_vigente(datos, 3, actual["id"]):
        return 3, actual["id"]
    return None


def reciclajes(datos, puerta):
    return [s for d in datos["decisiones"] if d["puerta"] == puerta and d["decision"] == "reciclar"
            for s in d.get("sesiones", [])]


def dependientes(sesion):
    """Las sesiones que dependen de esta (para reabrirlas en un reciclaje)."""
    resultado = []
    for nodo, previos in DEPENDE.items():
        if sesion in previos and not nodo.startswith("P"):
            resultado.append(nodo)
            resultado += dependientes(nodo)
    return resultado


def reabrir_sesiones(datos, sesiones):
    reabiertas = []
    for sesion in list(sesiones) + [d for s in sesiones for d in dependientes(s)]:
        if sesion in reabiertas or not cerrada(datos, sesion):
            continue
        anterior = sesion_datos(datos, sesion)
        nuevo = {"reabierta": ahora(), "reaperturas": int(anterior.get("reaperturas") or 0) + 1}
        if anterior.get("revision"):
            nuevo["revisiones_anteriores"] = list(anterior.get("revisiones_anteriores") or []) + [anterior["revision"]]
        datos["sesiones"][sesion] = nuevo
        invalidar_juicios(datos, sesion)
        reabiertas.append(sesion)
    return sorted(reabiertas, key=ORDEN_SESIONES.index)


def modo_autonomo(datos):
    return datos["encargo"].get("modo") == "autonomo"


# ---------------------------------------------------------------------------------------------------------------
# Lo que le falta a cada sesión para cerrar

CAMPOS_ENCARGO = ("tiendas", "idiomas", "paises", "persona", "metricas", "modo", "publica", "versionar")


def faltas_encargo(datos):
    faltan = [c for c in CAMPOS_ENCARGO if not datos["encargo"].get(c)]
    if any(t in TIENDAS_APP for t in tiendas_de(datos)) and not datos["encargo"].get("cuenta"):
        faltan.append("cuenta")
    if datos["encargo"].get("publica") == "api" and not datos["encargo"].get("comando_publicar"):
        faltan.append("comando_publicar")
    return faltan


def pendientes_sesion(carpeta, datos, sesion):
    """Lo que impide cerrar una sesión (lista de textos)."""
    faltas = []
    if sesion == "0":
        if not datos.get("deteccion"):
            faltas.append("falta la detección (`detectar`)")
        faltas += ["falta el encargo: %s" % c for c in faltas_encargo(datos)]
        return faltas
    if sesion == "4":
        actual = medicion_actual(datos)
        if not actual or actual.get("cerrada"):
            return ["falta la comparación con los umbrales (`medir`)"]
        archivo = carpeta / actual["archivo"]
        faltas += ["%s:%d por completar" % (relativo(a, carpeta), n) for a, n in pendientes_en(archivo)]
        return faltas
    archivo = carpeta / SESION[sesion]["archivo"]
    if sesion == "2":
        faltas += ["%s: %s" % r for r in problemas_documentos(carpeta, datos)]
        fichas = revisar_fichas(carpeta, datos)
        faltas += ["ficha %s %s: %s" % (TIENDAS[t], i, texto) for (t, i), lista_ in sorted(fichas.items())
                   for nivel, texto in lista_ if nivel == "error"]
        sin_motivo = [t["id"] for t in datos["tareas"].values() if not t.get("motivo")]
        faltas += ["la tarea %s no dice su motivo" % t for t in sin_motivo]
        return faltas
    if not archivo.is_file():
        return ["falta %s" % SESION[sesion]["archivo"]]
    faltas += ["%s:%d por completar" % (relativo(a, carpeta), n) for a, n in pendientes_en(archivo)]
    if sesion == "1a":
        if not [f for f in datos["fuentes"].values() if f["sesion"] == "1a"] and \
                any(t in TIENDAS_APP for t in tiendas_de(datos)):
            faltas.append("ninguna fuente de la 1a: la búsqueda en la tienda y los competidores van con `fuente`")
        texto = plano(leer_texto(archivo))
        faltas += ["1-ficha.md no trata el idioma %s" % i for i in idiomas_de(datos) if plano(i) not in texto]
        faltas += ["la mejora %s (%s) no tiene decisión: `visibilidad --id %s --tarea|--ficha|--consola|--descartar "
                   "\"<motivo>\"`" % (v["id"], v["prioridad"], v["id"]) for v in visibilidad_sin_decidir(datos)]
    if sesion == "1b":
        faltas += ["falta la fila de %s · %s" % (TIENDAS[t], q) for t, _, _, q in temas_sin_fila(datos)]
        faltas += ["la brecha %s no la cubre ninguna fila (`cumplimiento --brechas %s`)" % (b["id"], b["id"])
                   for b in brechas_sin_fila(datos)]
    if sesion == "1c":
        if not datos["umbrales"]:
            faltas.append("ningún umbral: la 1c deja al menos uno por métrica clave (`umbral`), del PRD, del encargo, "
                          "de la línea base o, sin datos, como supuesto")
    if sesion == "1d":
        texto = leer_texto(archivo)
        ids = [f["id"] for f in filas_abiertas(datos, "bloqueante")]
        riesgos = [f["id"] for f in filas_abiertas(datos, "riesgo")]
        faltas += ["2-plan.md no menciona %s (%s)" % (i, "bloqueante" if i in ids else "riesgo")
                   for i in ids + riesgos if not re.search(r"\b%s\b" % re.escape(i), texto)]
        posiciones = [m.start() for i in riesgos for m in [re.search(r"\b%s\b" % re.escape(i), texto)] if m]
        tarde = [i for i in ids for m in [re.search(r"\b%s\b" % re.escape(i), texto)]
                 if m and posiciones and m.start() > min(posiciones)]
        if tarde:
            faltas.append("lo que arriesga un strike va primero: %s aparece después de un riesgo" % y_lista(tarde))
        vigentes = [h["id"] for h in datos["hallazgos"].values() if not h.get("obsoleto")]
        faltas += ["2-plan.md no dice qué se hace con el hallazgo %s (o por qué nada)" % i for i in vigentes
                   if not re.search(r"\b%s\b" % re.escape(i), texto)]
    return faltas


# ---------------------------------------------------------------------------------------------------------------
# Los textos para cada chat o subagente

def nombre_rol(rol):
    return ROLES.get(rol, rol)


def modelo_de(datos, nivel):
    return (datos.get("modelos") or {}).get(nivel) or MODELOS[nivel]


def alias_subagente(datos, nivel):
    for palabra in re.split(r"[\s_.-]+", modelo_de(datos, nivel).lower()):
        if palabra in FAMILIAS_CLAUDE:
            return palabra
    return None


INSTRUCCIONES = {
    "0": "Detecta el proyecto (`detectar`) y lee proyecto.md. Abre la ficha pública de cada app (las direcciones de "
         "«Fichas a buscar» de proyecto.md; references/ficha.md · Leer la ficha publicada): si está publicada, "
         "guárdala con curl y regístrala con `tienda --html <archivo>` más lo que la página no trae (descargas, la "
         "sección de seguridad de los datos con `--seguridad-datos`, el enlace a la política), y eso fija el punto de "
         "partida. Lo que salga de la ficha para el encargo (el contacto, la persona, el país) va con `encargo … "
         "--fuente S-…`. Haz al dueño todas las preguntas del encargo en una sola tanda (tiendas y países, cuenta "
         "personal o de empresa, idiomas, objetivo y éxito, dónde se publican los documentos legales y el contacto "
         "público, acceso a las métricas, persona natural o empresa y país, modo, quién publica, si las tareas de "
         "código se aplican con hb-implement (`--aplicar tareas`) o solo se proponen, y si launch/ se versiona). "
         "Registra las respuestas con `encargo`. En el modo autónomo no preguntes: `encargo --modo autonomo "
         "--supuestos` completa lo que falte y lo deja como supuesto.",
    "1a": "Lee la ficha publicada (proyecto.md · Ficha publicada) o arma el borrador desde el código y el PRD. Busca en "
          "cada tienda (y en Google, si va a la web) las palabras clave de cada idioma y anota los competidores que "
          "aparecen, con `fuente --sesion 1a` (varias de una vez con `--lote`). Revisa la visibilidad contra el "
          "estándar vigente: `visibilidad` lista lo que la detección ve (ASO, SEO técnico, reseñas dentro de la app, "
          "enlaces entre la web y la app, gráficos); lo que veas en la ficha publicada y la detección no (capturas "
          "viejas, un título que es solo el nombre) va con `visibilidad --nueva`. Cada mejora alta o media se decide "
          "con `visibilidad --id V-… --tarea|--ficha|--consola|--descartar \"<motivo>\"`, citando la fuente del "
          "estándar. Lo que toca a otra sesión (por ejemplo, marcas ajenas en las capturas, que decide legal) va con "
          "`hallazgo --para 1d`. Escribe 1-ficha.md: la ficha actual o el borrador, las palabras objetivo por idioma, "
          "los competidores de la búsqueda, el guion de las capturas y las mejoras de visibilidad.",
    "1b": "Lee proyecto.md y `cumplimiento --comparar`. Por cada tienda, revisa los permisos, la declaración de datos "
          "(o la etiqueta de Apple) contra el código, los anuncios, los pagos, las APIs y contenidos de terceros "
          "(sus términos, la atribución y el uso comercial), la cuenta, la clasificación y las marcas. Cada política, "
          "ley o término va con `fuente --tipo oficial` y su fecha; cada lectura del código, con `fuente --tipo "
          "codigo --archivo <ruta>` y un resumen que dice qué hace y, si es una acción, a dónde lleva. Cada tema va "
          "con `cumplimiento` (cumple, riesgo con su corrección, o bloqueante con su corrección y su urgencia), y "
          "cada brecha queda cubierta por una fila (`--brechas`). Lo que se corrige en el código va con `--donde "
          "codigo` y queda como tarea para hb-implement. Escribe 1-cumplimiento.md.",
    "1c": "Busca en el código los eventos de analítica que ya existen y las métricas disponibles (CSV de la consola "
          "con `metricas --csv`, o la ficha pública con `metricas --metrica … --origen ficha`). Registra los "
          "umbrales con `umbral`: los del PRD de hb-product si existe; si no, los del encargo, la línea base "
          "(`metricas --linea-base`), el estándar (`--origen estandar`, como los umbrales de Android vitals o de "
          "Core Web Vitals, con su fuente) o, sin datos, como supuesto. Escribe 1-medicion.md con el plan de "
          "medición, también el de la visibilidad (conversión de la ficha o clics e impresiones en Google).",
    "1d": "Lee 1-ficha.md, 1-cumplimiento.md y 1-medicion.md, y lo registrado (`cumplimiento`, `visibilidad`, "
          "`listar hallazgos`), y escribe 2-plan.md en el orden de su plantilla: primero lo bloqueante (cada C-… "
          "bloqueante, con su corrección, su urgencia y quién lo hace), después los riesgos (igual), qué se hace con "
          "cada hallazgo H-…, la ficha y la visibilidad (cada V-… decidido, las altas primero) y al final la "
          "medición. Cita cada fila, mejora y hallazgo por su ID. Si una urgencia de la matriz no se sostiene, "
          "cámbiala con `cumplimiento --id C-… --urgencia … --nota \"<motivo>\"`. Lo que corrijas de otra sesión "
          "(una tarea, la propuesta de una mejora, un texto del borrador de la 1a) va por su comando (`tarea --id`, "
          "`visibilidad --id V-… --propuesta`) y, si es un texto, en el plan: el plan manda sobre los entregables de "
          "la etapa 1.",
    "2": "Los archivos ya existen con su plantilla: léelos y complétalos. Escribe los entregables: ficha/<idioma>.md por idioma (cada tienda en su sección, dentro de los límites, "
         "con las palabras objetivo y el guion de capturas, y lo que la 1a dejó para la ficha; donde 2-plan.md corrige "
         "a 1-ficha.md, manda el plan), legal/ (privacidad, "
         "términos y, si aplica, atribuciones y eliminación de datos, por idioma, en lenguaje claro y coherentes con "
         "el código: cada SDK, servicio y dato de proyecto.md; sin citas ni comentarios: las fuentes van en "
         "legal/notas.md), formularios/<tienda>/ con las respuestas para la consola, y las tareas de código con "
         "`tarea`. Lo que la ficha o un documento promete lo hace el código hoy; si describe una tarea sin hacer, "
         "regístralo con `tarea --id T-… --asumida-en <archivos>`. Lo que solo sabe el dueño va como `<lo completa "
         "el dueño: …>`. Si la 1a no se hizo en este ciclo, decide con `visibilidad` las mejoras altas que liste. Si "
         "existen los documentos de la 4b de hb-product, parte de ellos. Si descubres un error en una sesión ya "
         "aprobada, `reabrir --sesion <s> --motivo \"…\"`. Comprueba con `ficha` y `checklist`.",
    "4": "Carga las métricas del período (`metricas --csv` o `metricas --metrica … --origen ficha|manual`); si todavía "
         "no hay umbrales (el punto medición omite la 1c), regístralos antes con `umbral`, cada uno con su origen. "
         "Corre `medir`. Completa el archivo 4-medicion-<fecha>.md con la lectura de cada umbral (lo que falta queda sin "
         "dato, nunca en contra) y lo que propones: seguir, iterar (tareas, una pasada de la ficha o una idea para "
         "hb-product) o retirar.",
}


CARPETA_SKILL = Path(GUION).parent.parent


def con_rutas(texto):
    """Las referencias de la skill con su ruta absoluta: un subagente no sabe dónde está la carpeta de la skill."""
    texto = re.sub(r"(?<![\w/])references/([\w-]+\.md)", lambda m: str(CARPETA_SKILL / "references" / m.group(1)),
                   texto)
    return re.sub(r"(?<![\w/.])SKILL\.md", str(CARPETA_SKILL / "SKILL.md"), texto)


def hallazgos_para(datos, sesion):
    return [h for h in datos["hallazgos"].values() if h.get("para") == sesion and not h.get("obsoleto")]


def decision_que_reabrio(datos, sesion):
    """El reciclaje más reciente que reabrió esta sesión, elegida o porque depende de una elegida."""
    for decision in reversed(datos["decisiones"]):
        if decision["decision"] == "reciclar":
            if sesion in decision.get("sesiones", []) or any(sesion in dependientes(s) for s in decision.get(
                    "sesiones", [])):
                return decision
    return None


def reservas_para(datos, sesion):
    """Si la puerta anterior siguió con reservas, lo que el juez dejó para la etapa siguiente."""
    puerta = {"2": 1}.get(sesion)
    decision = decision_vigente(datos, puerta) if puerta else None
    juicio = (decision or {}).get("juicio") or {}
    if not decision or decision["decision"] != "seguir" or not juicio.get("texto"):
        return ""
    rubrica = juicio.get("rubrica") or (juicio_vigente(datos, puerta) or {}).get("rubrica") or {}
    con_reservas = [c for c, v in rubrica.items() if v != "cumple"]
    if not con_reservas:
        return ""
    return ("El juez de la puerta %d siguió con reservas en %s. Lo que dejó para esta etapa, resuélvelo o deja escrito "
            "por qué no: %s" % (puerta, ", ".join(con_reservas), juicio["texto"]))


def texto_sesion(carpeta, datos, sesion):
    info = SESION[sesion]
    sesion_d = sesion_datos(datos, sesion)
    roles = " + ".join(nombre_rol(r) for r in info["roles"])
    cabecera = "Usa hb-launch (de SKILL.md bastan las reglas y tu sesión). Eres %s en la sesión %s · %s (lanzamiento " \
               "de «%s», carpeta %s). Lee %s." % (roles, sesion, info["nombre"], (datos.get("deteccion") or {}).get(
                   "nombre") or carpeta.parent.name, carpeta, con_rutas(info["lee"]))
    cierre = "Al terminar: `%s`. Devuelve un resumen corto (qué dejaste y lo que no se pudo); no pegues `siguiente`. " \
             "No hagas commit ni push y no modifiques el código de la app." % orden("cerrar --sesion %s" % sesion,
                                                                                   carpeta)
    if sesion_d.get("correccion"):
        ronda = ((sesion_d.get("revision") or {}).get("rondas") or [{}])[-1]
        pedido = "Reabierta después de aprobada (%s): %s" % (ronda.get("desde") or "otra sesión", ronda.get(
            "observaciones", "")) if ronda.get("resultado") == "reabierta" else \
            "Corrección pedida por el revisor (una sola vuelta): %s" % ronda.get("observaciones", "")
        return "\n".join([cabecera, pedido, "Corrige solo esos puntos, sin rehacer la sesión: abrir de nuevo una fuente ya "
            "citada, leer el código o leer una página para verificar lo observado vale; investigar temas nuevos, no. "
            "Para corregir lo registrado: `fuente --id S-… --resumen \"…\"` (o `--reemplazada-por S-…`), `hallazgo --id "
            "H-… --texto \"…\"` (o `--obsoleto \"<motivo>\"`) y `tarea --id T-… --texto \"…\"`; `listar fuentes|"
            "hallazgos --sesion %s` muestra lo que hay." % sesion, cierre])
    lineas = [cabecera, con_rutas(INSTRUCCIONES[sesion])]
    producto = (datos.get("deteccion") or {}).get("producto") or {}
    if sesion == "1a" and producto.get("estrategia"):
        lineas.append("hb-product ya investigó la distribución: parte de la fila «Canales» de %s (las palabras que el "
                      "rival deja libres y quién sale arriba, por país e idioma) y de la sección «Distribución» de "
                      "%s; vuelve a buscar solo para confirmar que siguen vigentes." % (
                          carpeta.parent / producto["carpeta"] / "02-estrategia.md",
                          carpeta.parent / producto["carpeta"] / "01-investigacion" / "competencia.md"))
    para = hallazgos_para(datos, sesion)
    if para:
        lineas.append("Hallazgos que otras sesiones dejaron para esta: %s." % "; ".join(
            "%s (de la %s): %s" % (h["id"], h["sesion"], h["texto"]) for h in para))
    if sesion_d.get("reaperturas"):
        if sesion_d.get("motivo_reapertura"):
            lineas.append("Reabierta: %s. Corrige eso y lo que dependa de eso; lo demás queda como estaba." %
                          sesion_d["motivo_reapertura"])
        else:
            decision = decision_que_reabrio(datos, sesion)
            if decision:
                directa = sesion in decision.get("sesiones", [])
                lineas.append("Reapertura por el juez de la puerta %d%s: %s Tu entregable ya existe: actualízalo con "
                              "lo que pide el juez para esta sesión y con lo que cambió en las demás; lo que no pide, "
                              "queda como estaba." % (decision["puerta"], "" if directa else " (recicló la %s y esta "
                                                      "depende de ella)" % y_lista(decision.get("sesiones", [])),
                                                      decision.get("resolver", "")))
    reservas = reservas_para(datos, sesion)
    if reservas:
        lineas.append(reservas)
    if modo_autonomo(datos):
        lineas.append("Modo autónomo: no preguntes nada al dueño; lo que falte va como vacío o supuesto.")
    lineas.append(cierre)
    return "\n".join(lineas)


def texto_revision(carpeta, datos, sesion):
    previas = [r for r in ((sesion_datos(datos, sesion).get("revision") or {}).get("rondas") or [])
               if r["resultado"] in ("devuelta", "reabierta")]
    texto = ("Usa hb-launch. Eres el revisor de la sesión %s · %s (carpeta %s). Lee %s y comprueba: (1) cada política, "
             "ley o término citado tiene su fuente oficial y su fecha; (2) nada se inventa: lo que se dice del código "
             "sale de proyecto.md o de una lectura del código que dice a dónde lleva cada acción (una pantalla, una "
             "URL, otra app); (3) el código, los formularios y los documentos dicen lo mismo, y lo que prometen lo hace "
             "el código hoy o su tarea lo registra (`tarea --id T-… --asumida-en`); (4) respeta el encargo. Lee el "
             "entregable (%s) y compáralo con el registro, con estos comandos (cada uno completo; también puedes leer "
             "proyecto.md): %s. Abre una fuente cuando su resumen "
             "no alcanza para sostener lo que dice el entregable. Devuelve por un error de fondo: un dato falso (en "
             "un documento, un formulario o la ficha, también lo que dice que el código hace y todavía no hace), una "
             "fuente que falta, una contradicción (entre la declaración de datos y la política, siempre) o una fila "
             "mal clasificada (un riesgo que ya incumple la política vigente): `%s`. Lo menor (una redacción, un "
             "detalle que no cambia ninguna decisión) pasa al juez como nota: `%s`. Si todo está bien: `%s`. No "
             "edites los entregables ni leas estado.md." % (
                 sesion, SESION[sesion]["nombre"], carpeta, CARPETA_SKILL / "references" / "revision.md",
                 ENTREGABLES_REVISOR.get(sesion, SESION[sesion]["archivo"]),
                 "; ".join("`%s`" % orden(c, carpeta) for c in comandos_revisor(sesion)),
                 orden("revision --sesion %s --resultado devuelta --observaciones \"1) … 2) …\"" % sesion, carpeta),
                 orden("revision --sesion %s --resultado aprobada --observaciones \"…\"" % sesion, carpeta),
                 orden("revision --sesion %s --resultado aprobada" % sesion, carpeta)))
    texto += (" Lo que la sesión tenía que seguir está en %s; las fuentes que cita de otras sesiones se abren con "
              "`listar fuentes --ids S-…`." % (CARPETA_SKILL / SESION[sesion]["lee"].split(" y ")[0]))
    decision = decision_que_reabrio(datos, sesion)
    if decision and sesion_datos(datos, sesion).get("reaperturas"):
        texto += (" Vuelve reciclada por el juez de la puerta %d: comprueba primero que se resolvió lo que pidió («%s»)."
                  % (decision["puerta"], decision.get("resolver", "")))
    if previas:
        texto += (" Segunda vuelta: comprueba punto por punto que se corrigió lo que pidió la ronda anterior («%s»). "
                  "Si algo sigue mal, devolverla otra vez la cierra como observada y las observaciones pasan al juez." %
                  previas[-1]["observaciones"])
    return texto


ENTREGABLES_REVISOR = {"2": "ficha/, legal/ con legal/notas.md y formularios/"}


def comandos_revisor(sesion):
    """Los comandos de solo lectura que le sirven al revisor de cada sesión (escritos completos, uno por uno)."""
    base = ["listar fuentes --sesion %s" % sesion, "listar hallazgos --sesion %s" % sesion,
            "listar tareas --sesion %s" % sesion, "listar revisiones --sesion %s" % sesion]
    return base + {"1a": ["visibilidad"], "1b": ["cumplimiento", "cumplimiento --comparar"], "1c": ["listar umbrales"],
                   "2": ["cumplimiento", "checklist --ver", "ficha"]}.get(sesion, [])


def texto_criterio(clave):
    return dict(RUBRICA_COMUN + sum(RUBRICA_PUERTA.values(), ())).get(clave, clave)


def claves_rubrica(puerta):
    return [c for c, _ in RUBRICA_COMUN] + [c for c, _ in RUBRICA_PUERTA[puerta]]


def texto_juez(carpeta, datos, puerta):
    veredictos = ", ".join(VEREDICTOS[puerta])
    extra = {1: "Lee 2-plan.md y la matriz (`cumplimiento`).",
             2: "Seguir pide el checklist automático completo (viene en `listar juez`).",
             3: "Lee el último 4-medicion-<fecha>.md (`medir` lo muestra): retirar pide los M-… incumplidos con su "
                "evidencia (`--metricas`); lo que no tiene dato nunca cuenta en contra."}[puerta]
    return ("Usa hb-launch. Eres el juez de la puerta %d · %s (carpeta %s). Lee %s · Juez. %s El contexto completo, "
            "de una vez: `%s` (el encargo, la rúbrica, los juicios anteriores de la puerta, las rondas de revisión con "
            "sus observaciones, la matriz, las fuentes citadas con su fecha, los hallazgos y las tareas). "
            "Califica cada criterio (%s) con cumple, reservas o no, y da un veredicto (%s) con su fundamento: `%s`. "
            "Un riesgo nuevo o sin resolver que escribes en el fundamento es una reserva en su criterio, no un cumple "
            "(los riesgos de la matriz con su corrección y su urgencia no lo son)." % (
                puerta, PUERTAS[puerta], carpeta, CARPETA_SKILL / "references" / "revision.md", extra,
                orden("listar juez --puerta %d" % puerta, carpeta), ", ".join(claves_rubrica(puerta)), veredictos,
                orden("juicio --puerta %d --rubrica \"R1=cumple,…\" --veredicto <%s> --texto \"…\"" % (
                    puerta, "|".join(VEREDICTOS[puerta])), carpeta)))


def texto_juicio(juicio):
    nombre = NOMBRE_VEREDICTO[juicio["veredicto"]][0]
    if juicio.get("sesiones"):
        nombre += " " + ", ".join(juicio["sesiones"])
    return nombre


def lineas_juicio(juicio):
    marca = NOMBRE_VEREDICTO[juicio["veredicto"]][2]
    raya = "━" * 72
    lineas = [raya, "%s  PUERTA %d · %s  →  el juez: %s" % (marca, juicio["puerta"], PUERTAS[juicio["puerta"]].upper(),
                                                           texto_juicio(juicio).upper()), raya]
    for clave in claves_rubrica(juicio["puerta"]):
        valor = juicio["rubrica"][clave]
        lineas.append("  %s %s · %s" % ({"cumple": "✔", "reservas": "◐", "no": "✖"}[valor], clave,
                                        texto_criterio(clave)))
    if juicio.get("metricas"):
        lineas.append("Evidencia: %s" % ", ".join(juicio["metricas"]))
    lineas += ["Fundamento: %s" % juicio["texto"], raya]
    return lineas


# ---------------------------------------------------------------------------------------------------------------
# Los archivos que genera el script: proyecto.md, tareas.md, 3-checklist.md y estado.md

def texto_proyecto(datos):
    d = datos.get("deteccion") or {}
    e = datos["encargo"]
    lineas = ["# Proyecto · %s" % (d.get("nombre") or "sin nombre"), "",
              "> Lo genera `lanzamiento.py` en cada comando (no lo edites): la detección del %s y el encargo." % (
                  (d.get("fecha") or "")[:10]), "",
              "- Punto de partida: **%s**%s" % (PUNTOS[punto_de(datos)], "" if e.get("punto") else " (deducido)"),
              "- Plataformas: %s%s" % (", ".join(d.get("plataformas") or []) or "ninguna reconocida",
                                       " (%s)" % d["multiplataforma"] if d.get("multiplataforma") else ""),
              "- Tiendas: %s" % (", ".join(TIENDAS[t] for t in tiendas_de(datos)) or "—"),
              "- Idiomas de la ficha: %s" % (", ".join(idiomas_de(datos)) or "—"),
              "- Idiomas de la app: %s%s" % (", ".join(d.get("idiomas") or []) or "solo el predeterminado",
                                             " y el predeterminado (se supone %s)" % d["idioma_base"]
                                             if d.get("idioma_base") else ""),
              "- AGENTS.md: %s" % ("sí%s" % (" (perfil %s)" % d["agents"]["perfil"] if d["agents"].get("perfil")
                                              else "") if d.get("agents") else "no (se dedujo de los archivos de build)"),
              "- hb-product: %s" % ("%s (PRD: %s; estrategia con los canales: %s; documentos legales: %s)" % (
                  d["producto"]["carpeta"], "sí" if d["producto"]["prd"] else "no",
                  "sí" if d["producto"].get("estrategia") else "no",
                  ", ".join(d["producto"]["legal"]) or "no") if d.get("producto") else "no hay carpeta (se trabaja "
                                                                                       "con el código y la ficha)"),
              "", "## Apps", "", "| Plataforma | Módulo | Id | Versión | Código | Mínimo | Objetivo | Tipos de build |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for app in d.get("apps") or []:
        lineas.append("| %s | `%s` | `%s` | %s | %s | %s | %s | %s |" % (
            app["plataforma"], app["modulo"], app.get("id") or "—", app.get("version") or "—", app.get("codigo") or "—",
            app.get("min_sdk") or "—", app.get("target_sdk") or "—", ", ".join(app.get("tipos_build") or []) or "—"))
    fichas = fichas_a_buscar(datos)
    if fichas:
        lineas += ["", "## Fichas a buscar", ""] + ["- %s: %s%s" % (TIENDAS[t], u, " (registrada)" if t in datos[
            "publicadas"] else "") for t, u in fichas]
    nombres_ficha = (("titulo", "Título"), ("descripcion_corta", "Descripción corta"), ("categoria", "Categoría"),
                     ("clasificacion", "Clasificación"), ("nota", "Nota"), ("resenas", "Valoraciones"),
                     ("descargas", "Descargas"), ("actualizada", "Actualizada"), ("version", "Versión"),
                     ("privacidad", "Política de privacidad"), ("web", "Web"), ("correo", "Correo"),
                     ("seguridad_datos", "Seguridad de los datos"), ("novedades", "Novedades"))
    for tienda, publicada in sorted(datos["publicadas"].items()):
        lineas += ["", "## Ficha publicada en %s%s" % (TIENDAS.get(tienda, tienda), " (%s)" % publicada["fuente"]
                                                       if publicada.get("fuente") else ""), ""]
        lineas += ["- %s: %s" % (n, publicada[c] if publicada.get(c) not in (None, "") else "_sin dato_" if c !=
                                 "privacidad" or "privacidad" not in publicada else "ninguna")
                   for c, n in nombres_ficha]
        if publicada.get("descripcion"):
            lineas.append("- Descripción: %d caracteres" % len(publicada["descripcion"]))
        for idioma, textos in sorted((publicada.get("textos") or {}).items()):
            lineas.append("- En %s: %s" % (idioma, "; ".join("%s «%s»" % (n, textos[c] if c != "descripcion" else
                                                                         "%d caracteres" % len(textos[c]))
                                                            for c, n in (("titulo", "título"), ("descripcion_corta",
                                                                                                "corta"),
                                                                         ("descripcion", "descripción"),
                                                                         ("novedades", "novedades"))
                                                            if textos.get(c)) or "sin textos"))
    lineas += ["", "## Permisos", ""]
    for permiso in d.get("permisos") or []:
        dato = PERMISOS_DATOS.get(permiso["corto"])
        lineas.append("- `%s`%s%s%s" % (permiso["corto"], "" if permiso["publicada"] else " (solo depuración)",
                                         " · quitado con tools:node=\"remove\"" if permiso["quitado"] else "",
                                         " · dato: %s" % DATOS[dato][0] if dato else ""))
    if not d.get("permisos"):
        lineas.append("- Ninguno")
    lineas += ["", "## SDKs", "", "| SDK | Categoría | Versión publicada | Datos | Dónde |", "| --- | --- | --- | --- | --- |"]
    for sdk in d.get("sdks") or []:
        lineas.append("| %s | %s | %s | %s | %s |" % (
            sdk["nombre"], CATEGORIAS_SDK.get(sdk["categoria"], sdk["categoria"]),
            "sí" if sdk["publicada"] else "no (%s)" % ", ".join(sdk["configs"]),
            ", ".join(DATOS[x][0] for x in sdk["datos"]) or "—", ", ".join("`%s`" % x for x in sdk["donde"][:2])))
    lineas += ["", "## Servicios de terceros", ""]
    for servicio in d.get("servicios") or []:
        lineas.append("- **%s** (id `%s`, el `--elemento` de su fila) · términos: %s · en: %s%s%s" % (
            servicio["nombre"], servicio["id"], servicio["terminos"], ", ".join("`%s`" % a for a in servicio["archivos"][:3]),
            " · atribución que piden: %s (en la interfaz: %s)" % (
                servicio["atribucion"], ", ".join("`%s`" % a for a in servicio["en_ui"][:2]) or "no se encontró")
            if servicio["atribucion"] else "", " · uso comercial: %s" % servicio["comercial"]
            if servicio["comercial"] else ""))
        lineas.append("  - %s" % ("solo es la fuente de lo que la app muestra: no recibe nada de la app (va en las "
                                  "atribuciones, no en la política)" if servicio.get("receptor") is False else
                                  "recibe datos de la app: la app llama a sus servidores, así que en cada llamada "
                                  "recibe al menos la IP y lo consultado (la política lo nombra)"))
    for host in d.get("hosts") or []:
        lineas.append("- Host sin identificar: `%s` (en %s)" % (host["host"], ", ".join(
            "`%s`" % a for a in host["archivos"][:2])))
    if not d.get("servicios") and not d.get("hosts"):
        lineas.append("- Ninguno detectado")
    lineas += ["", "## Guarda en el dispositivo", ""]
    lineas += ["- %s (%s)" % (a["tipo"], ", ".join("`%s`" % x for x in a["archivos"][:2]))
               for a in d.get("almacenamiento") or []] or ["- Nada detectado"]
    lineas += ["", "## Datos que el código recoge o envía", ""]
    lineas += ["- %s: %s" % (DATOS[k][0], y_lista(v)) for k, v in sorted(datos_esperados(datos).items())] or [
        "- Ninguno detectado (sin SDKs de datos ni permisos que los pidan)"]
    receptores = [x["nombre"] for x in d.get("servicios") or [] if x.get("receptor") is not False]
    if receptores:
        lineas.append("- Además, en cada llamada a %s salen la IP y lo consultado: qué se declara de eso lo decide "
                      "legal (1b) con la ayuda de la tienda" % y_lista(receptores))
    if d.get("versiones") or d.get("tags"):
        lineas += ["", "## Historial", "", "- Versiones en CHANGELOG.md: %s" % (", ".join(
            "%s%s" % (v["version"], " (%s)" % v["fecha"] if v.get("fecha") else "")
            for v in d.get("versiones", [])[:6]) or "—"), "- Tags de git: %s" % (", ".join(
                "%s (%s)" % (t["tag"], t["fecha"]) for t in d.get("tags", [])[:6]) or "—")]
    lineas += texto_visibilidad(datos)
    if d.get("recursos_tienda"):
        lineas += ["", "## Textos de la tienda en el repo", ""]
        lineas += ["- %s · %s: %s" % (TIENDAS[t], i, ", ".join(sorted(c))) for t, por in d["recursos_tienda"].items()
                   for i, c in por.items()]
    if d.get("cambios"):
        lineas += ["", "## Cambios desde la última publicación", ""]
        lineas += ["- %s: nuevos %s; quitados %s" % (k, ", ".join(v["nuevos"]) or "—", ", ".join(v["quitados"]) or "—")
                   for k, v in d["cambios"].items()]
    lineas += ["", "## Encargo", ""]
    etiquetas = (("objetivo", "Objetivo"), ("exito", "Qué cuenta como éxito"), ("paises", "Países"),
                 ("cuenta", "Cuenta de desarrollador"), ("persona", "Persona"), ("residencia", "País de residencia"),
                 ("documentos_url", "Dónde se publican los documentos"), ("contacto", "Contacto público"),
                 ("metricas", "Acceso a las métricas"), ("modo", "Modo"), ("publica", "Quién publica"),
                 ("pista", "Pista de publicación"), ("aplicar", "Aplicar las tareas con hb-implement"),
                 ("versionar", "launch/ se versiona"),
                 ("dias_medicion", "Días hasta medir"))
    for clave, etiqueta in etiquetas:
        valor = e.get(clave)
        if isinstance(valor, list):
            valor = ", ".join(valor)
        lineas.append("- %s: %s%s" % (etiqueta, valor if valor not in (None, "") else "_sin dato_", " (de %s)" % e[
            "fuentes"][clave] if (e.get("fuentes") or {}).get(clave) else ""))
    if datos["supuestos"]:
        lineas += ["", "## Supuestos sin confirmar", ""]
        lineas += ["- %s = %s: %s" % (s["clave"], s["valor"], s["motivo"]) for s in datos["supuestos"]]
    if d.get("avisos"):
        lineas += ["", "## Avisos de la detección", ""] + ["- %s" % a for a in d["avisos"]]
    abiertas = brechas_abiertas(datos)
    if abiertas:
        lineas += ["", "## Brechas abiertas", ""] + ["- %s · %s" % (b["id"], b["texto"]) for b in abiertas]
    return "\n".join(lineas) + "\n"


NOMBRES_SEO = {"titulo": "título", "descripcion": "meta description", "og": "Open Graph", "twitter": "twitter:card",
               "canonical": "canonical", "hreflang": "hreflang", "jsonld": "JSON-LD", "lang": "<html lang>",
               "robots": "robots.txt", "sitemap": "sitemap", "favicon": "favicon", "banner_ios": "Smart App Banner",
               "assetlinks": "assetlinks.json", "aasa": "apple-app-site-association", "noindex": "noindex"}
NOMBRES_APP = {"resenas": "reseñas dentro de la app", "enlaces_verificados": "App Links verificados",
               "enlaces_https": "enlaces https sin verificar", "enlaces_universales": "Universal Links",
               "icono_adaptativo": "ícono adaptativo", "icono_ios": "AppIcon de iOS"}


def texto_visibilidad(datos):
    """La sección «Visibilidad (ASO y SEO)» de proyecto.md: lo que el código ya tiene y las mejoras V-…."""
    d = datos.get("deteccion") or {}
    lineas = ["", "## Visibilidad (ASO y SEO)", ""]
    for app in [a for a in d.get("apps") or [] if a["plataforma"] == "web"]:
        seo = app.get("seo") or {}
        tiene = [n for c, n in NOMBRES_SEO.items() if c != "noindex" and seo.get(c)]
        falta = [n for c, n in NOMBRES_SEO.items() if c not in ("noindex", "banner_ios", "assetlinks", "aasa")
                 and not seo.get(c)]
        lineas.append("- Web `%s` · %s, páginas %s%s · tiene: %s · no se encontró: %s%s" % (
            app["modulo"], app.get("framework") or "—", RENDER_WEB.get(app.get("render"), "—"),
            " · PWA" if app.get("pwa") else "", ", ".join(tiene) or "nada", ", ".join(falta) or "nada",
            " · ⚠ noindex en %s" % ", ".join(seo["noindex"]) if seo.get("noindex") else ""))
    visibilidad = d.get("visibilidad_app") or {}
    if visibilidad:
        lineas.append("- App · tiene: %s" % (", ".join(n for c, n in NOMBRES_APP.items() if visibilidad.get(c))
                                            or "nada de lo que se revisa"))
    for tienda, por_idioma in sorted((d.get("graficos_tienda") or {}).items()):
        lineas.append("- Gráficos en fastlane · %s: %s" % (TIENDAS[tienda], "; ".join(
            "%s %d capturas%s" % (i, g.get("capturas", 0), "" if tienda != "google-play" else (
                ", gráfico destacado" if g.get("grafico_destacado") else ", sin gráfico destacado"))
            for i, g in sorted(por_idioma.items()))))
    mejoras = visibilidad_abierta(datos)
    if mejoras:
        lineas += ["", "Mejoras (`visibilidad` las lista y las decide; `detectar` comprueba que quedaron hechas):", ""]
        for v in mejoras:
            decision = v.get("decision") or {}
            lineas.append("- %s · %s · %s: %s → %s%s" % (
                v["id"], v["prioridad"], TEMAS_VISIBILIDAD[v["tema"]], v["texto"], v["propuesta"],
                " [%s%s]" % (DECISIONES_V[decision["tipo"]], " " + (decision.get("tarea") or decision.get("motivo")
                                                                    or "")) if decision else " [sin decidir]"))
    if len(lineas) == 3:
        lineas.append("- Nada que revisar todavía")
    return lineas


def fichas_a_buscar(datos):
    """[(tienda, url)]: dónde está la ficha pública de cada app, por su id (la lee el agente, no el script)."""
    fichas = []
    for app in (datos.get("deteccion") or {}).get("apps", []):
        if not app.get("id"):
            continue
        if app["plataforma"] == "android":
            fichas.append(("google-play", "https://play.google.com/store/apps/details?id=%s" % app["id"]))
        elif app["plataforma"] == "ios":
            fichas.append(("app-store", "https://itunes.apple.com/lookup?bundleId=%s" % app["id"]))
    return [f for f in fichas if f[0] in tiendas_de(datos)] or fichas


def texto_tareas(datos):
    lineas = ["# Tareas para hb-implement", "",
              "> Las genera `lanzamiento.py` (no las edites aquí: `tarea --hecha T-…` las marca). Pide cada una a "
              "hb-implement citando su ID: «Implementa T-1 de launch/tareas.md».", ""]
    if not datos["tareas"]:
        lineas.append("Ninguna tarea de código por ahora.")
    orden_ = sorted(datos["tareas"].values(), key=lambda t: (bool(t.get("hecha")), URGENCIAS.index(t["urgencia"]),
                                                             int(t["id"][2:])))
    for tarea in orden_:
        lineas += ["## %s · %s%s" % (tarea["id"], tarea["texto"], " ✔ hecha" if tarea.get("hecha") else ""), "",
                   "- Urgencia: %s%s" % (tarea["urgencia"], " (bloquea la publicación)" if tarea.get("bloquea") else ""),
                   "- Motivo: %s" % (tarea.get("motivo") or "—")]
        if tarea.get("asumida_en") and not tarea.get("hecha"):
            lineas.append("- Ya la describen: %s (se publican con la versión que la trae)" % ", ".join(
                tarea["asumida_en"]))
        if tarea.get("hecha"):
            lineas.append("- Hecha el %s: %s" % (tarea["hecha"][:10], tarea.get("nota") or ""))
        lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"


def texto_checklist(carpeta, datos):
    lineas = ["# Checklist · listo para publicar", "",
              "> Lo genera `lanzamiento.py checklist` (no lo edites). Lo automático lo comprueba el script; lo manual lo "
              "hace el dueño antes de publicar.", ""]
    marcas = {"ok": "[x]", "falta": "[ ]", "manual": "[ ] (manual)"}
    for ident, texto, estado, _ in items_checklist(carpeta, datos):
        lineas.append("- %s %s · %s" % (marcas[estado], ident, texto))
    lineas += ["", "La IA no reemplaza a un abogado: lo marcado para revisión legal se revisa antes de publicar."]
    return "\n".join(lineas) + "\n"


def bloque_estado(datos):
    lineas = []
    for sesion in ORDEN_SESIONES:
        if sesion == "4":
            continue
        if sesion in omitidas(datos):
            estado = "omitida (%s)" % PUNTOS[punto_de(datos)].lower()
        elif cerrada(datos, sesion):
            estado = "cerrada · revisión %s" % estado_revision(datos, sesion) if sesion not in SIN_REVISION else \
                "cerrada"
        elif disponible(datos, sesion):
            estado = "abierta"
        else:
            estado = "esperando"
        lineas.append("- %s · %s: %s" % (sesion, SESION[sesion]["nombre"], estado))
        if sesion in ("1d", "2"):
            puerta = 1 if sesion == "1d" else 2
            decision = decision_vigente(datos, puerta)
            juicio = juicio_vigente(datos, puerta)
            lineas.append("- Puerta %d · %s: %s" % (puerta, PUERTAS[puerta], "omitida" if puerta_omitida(
                datos, puerta) else ("%s (decide %s)" % (decision["decision"], decision["por"]) if decision else
                                     "juicio: %s" % texto_juicio(juicio) if juicio else "pendiente")))
    for publicacion in datos["publicaciones"]:
        lineas.append("- 3 · Publicación: %s en %s, pista %s (%s)" % (publicacion.get("version") or "versión",
                                                                    TIENDAS[publicacion["tienda"]],
                                                                    publicacion["pista"], publicacion["fecha"][:10]))
    for medicion in datos["mediciones"]:
        decision = decision_vigente(datos, 3, medicion["id"])
        lineas.append("- 4 · Medición %s: %s" % (medicion["fecha"][:10], "%s (decide %s)" % (
            decision["decision"], decision["por"]) if decision else "cerrada, esperando al juez" if medicion.get(
                "cerrada") else "abierta"))
    return lineas


def actualizar(carpeta, datos):
    """Guarda el registro y regenera los archivos derivados. Devuelve el texto del paso siguiente."""
    guardar(carpeta, datos)
    if datos.get("deteccion") or datos["encargo"]:
        escribir(carpeta / "proyecto.md", texto_proyecto(datos))
    if datos["tareas"]:
        escribir(carpeta / "tareas.md", texto_tareas(datos))
    if disponible(datos, "2") and not puerta_omitida(datos, 2):
        escribir(carpeta / "3-checklist.md", texto_checklist(carpeta, datos))
    siguiente = "\n".join(lineas_siguiente(carpeta, datos))
    resumen = ["# Estado · %s" % ((datos.get("deteccion") or {}).get("nombre") or carpeta.parent.name), "",
               "> Lo genera `lanzamiento.py` (no lo edites). Traspaso entre sesiones: un chat nuevo empieza con «sigue "
               "hb-launch con %s»." % (carpeta / "estado.md"), "",
               "- Punto de partida: %s · modo %s" % (PUNTOS[punto_de(datos)], datos["encargo"].get("modo", "guiado")),
               "- Matriz: %s · brechas abiertas sin fila: %d · tareas abiertas: %d" % (
                   ", ".join("%d %s" % (len(filas_abiertas(datos, e)), ESTADOS_FILA[e][0]) for e in ESTADOS_FILA),
                   len(brechas_sin_fila(datos)), len(tareas_abiertas(datos))), "", "## Sesiones y puertas", ""]
    resumen += bloque_estado(datos) + ["", "## Siguiente paso", "", siguiente]
    escribir(carpeta / "estado.md", "\n".join(resumen) + "\n")
    return siguiente


def pie(datos, siguiente, avanza=False):
    """El final de la salida de un comando. Los que solo registran (una fuente, una fila, un umbral…) no repiten el
    paso siguiente: dicen cómo verlo. Los que mueven el flujo (cerrar, revisar, decidir…) lo muestran entero en el
    modo guiado; en el autónomo lo pide el orquestador con `siguiente --json`."""
    if avanza and not modo_autonomo(datos):
        print("\n" + siguiente)
    elif avanza:
        print("· El orquestador sigue con `siguiente --json`.")
    elif not modo_autonomo(datos):
        print("· El paso siguiente lo muestra `siguiente`.")


def lineas_siguiente(carpeta, datos):
    if not datos.get("deteccion"):
        return ["Siguiente paso: `%s`." % orden("detectar", carpeta)]
    decision = pausada(datos)
    if decision:
        return ["Pausado en la puerta %d: %s" % (decision["puerta"], decision.get("motivo") or ""),
                "Cuando se resuelva (por ejemplo, hb-implement hizo las tareas), retoma con `%s`." % orden(
                    "decidir --puerta %d --reabrir" % decision["puerta"], carpeta)]
    abiertas = sesiones_abiertas(datos)
    revisiones = revisiones_pendientes(datos)
    aplicar = tarea_para_aplicar(datos)
    proyecto = Path(os.path.normpath(str(Path(carpeta) / datos["proyecto"]))) if datos.get("proyecto") else \
        Path(carpeta).parent
    if abiertas or revisiones:
        lineas = ["Siguiente paso: %s%s." % (
            "%s %s" % ("sesiones" if len(abiertas) > 1 else "sesión", ", ".join(abiertas)) if abiertas else "",
            "%srevisión de %s" % (" y " if abiertas else "", ", ".join(revisiones)) if revisiones else "")]
        if len(abiertas) + len(revisiones) > 1:
            lineas.append("Van en paralelo: un chat (o subagente) por sesión y por revisión.")
        for sesion in abiertas:
            lineas += ["", "── Sesión %s · %s (%s, modelo %s)" % (sesion, SESION[sesion]["nombre"], " + ".join(
                nombre_rol(r) for r in SESION[sesion]["roles"]), modelo_de(datos, SESION[sesion]["modelo"])),
                texto_sesion(carpeta, datos, sesion)]
        for sesion in revisiones:
            lineas += ["", "── Revisión de la %s (revisor, modelo %s)" % (sesion, modelo_de(datos, NIVEL_REVISOR)),
                       texto_revision(carpeta, datos, sesion)]
        if aplicar:
            lineas += ["", "── Aplicar %s con hb-implement (líder técnico, modelo %s)" % (
                aplicar["id"], modelo_de(datos, "alto")), texto_aplicar(carpeta, proyecto, datos, aplicar)]
        return lineas
    if aplicar:
        return ["Siguiente paso: aplicar %s con hb-implement (líder técnico, modelo %s)." % (
            aplicar["id"], modelo_de(datos, "alto")), texto_aplicar(carpeta, proyecto, datos, aplicar)]
    pendiente = puerta_pendiente(datos)
    if pendiente:
        puerta, medicion = pendiente
        juicio = juicio_vigente(datos, puerta, medicion)
        if not juicio:
            return ["Siguiente paso: el juez de la puerta %d (modelo %s)." % (puerta, modelo_de(datos, NIVEL_JUEZ)),
                    texto_juez(carpeta, datos, puerta)]
        lineas = lineas_juicio(juicio)
        if modo_autonomo(datos):
            return lineas + ["Modo autónomo: `%s`." % orden("decidir --puerta %d --juez" % puerta, carpeta)]
        opciones = {"seguir": "--seguir", "reciclar": "--reciclar <sesión>", "pausar": "--pausar",
                    "iterar": "--iterar", "retirar": "--retirar \"<motivo>\""}
        return lineas + ["Decide el dueño: `%s` aplica el veredicto del juez; para decidir distinto: %s, con "
                         "--motivo \"…\"." % (orden("decidir --puerta %d --juez" % puerta, carpeta), ", ".join(
                             opciones[v] for v in VEREDICTOS[puerta]))]
    actual = medicion_actual(datos)
    retiro = actual and decision_vigente(datos, 3, actual["id"])
    if retiro and retiro["decision"] == "retirar":
        if retiro.get("a_confirmar"):
            return ["El juez recomienda retirar la app (%s). Retirarla de la tienda lo hace el dueño: confirma con `%s`"
                    " o reabre la puerta con `%s`." % (retiro.get("motivo", ""), orden(
                        "decidir --puerta 3 --retirar \"<motivo>\"", carpeta), orden("decidir --puerta 3 --reabrir",
                                                                                     carpeta))]
        return ["Decidido: retirar la app (%s). Lo hace el dueño en la consola de cada tienda." % retiro.get("motivo",
                                                                                                           "")]
    if por_publicar(datos):
        return lineas_publicacion(carpeta, datos)
    if ciclo_pendiente(datos):
        return ["Hay una versión nueva (%s) después de la última publicación: empieza su ciclo con `%s` (solo revisa "
                "lo que cambió)." % (huella(datos.get("deteccion")).get("version"), orden("ciclo", carpeta))]
    fecha = proxima_medicion(datos)
    if fecha:
        return ["Siguiente paso: medir desde el %s (`%s`; antes, si el dueño lo pide)." % (
            fecha.isoformat(), orden("medir", carpeta))]
    return ["Sin pasos pendientes."]


def lineas_publicacion(carpeta, datos):
    e = datos["encargo"]
    lineas = ["Listo para publicar: el checklist está en %s y los textos para pegar en la consola, en %s." % (
        carpeta / "3-checklist.md", carpeta / "ficha")]
    if e.get("publica") == "api" and e.get("autoriza_api") == "si" and e.get("comando_publicar"):
        lineas.append("El dueño autorizó la API: corre `%s` (pista %s) y registra `%s`." % (
            e["comando_publicar"], e.get("pista") or "interna", orden(
                "publicar --tienda <tienda> --pista %s" % (e.get("pista") or "interna"), carpeta)))
    else:
        lineas.append("Publicar lo hace el dueño (es irreversible y hacia afuera). Después: `%s`." % orden(
            "publicar --tienda <tienda> --pista <interna|cerrada|abierta|produccion> [--version X.Y.Z]", carpeta))
    return lineas


def alias_paso(datos, tipo, rol, nivel, texto, **extra):
    return dict({"tipo": tipo, "quien": "subagente", "requiere_persona": False, "rol": rol,
                 "rol_nombre": nombre_rol(rol), "nivel": nivel, "modelo": modelo_de(datos, nivel),
                 "esfuerzo": ESFUERZO[nivel], "subagente": {"modelo": alias_subagente(datos, nivel),
                                                            "esfuerzo": ESFUERZO_CLI[ESFUERZO[nivel]]},
                 "texto": texto}, **extra)


def siguiente_json(carpeta, proyecto):
    base = {"formato": 1, "skill": VERSION, "carpeta_skill": str(Path(GUION).parent.parent), "carpeta": str(carpeta),
            "proyecto": str(proyecto), "estado": str(carpeta / "estado.md"), "avisos": []}
    if not (carpeta / REGISTRO).is_file():
        datos = nuevo_registro(proyecto, carpeta)
        paso = alias_paso(datos, "sesion", "jefe-producto", "alto", (
            "Usa hb-launch: <pedido del usuario, tal cual>. Proyecto: %s. Carpeta: %s. Corre `detectar`, lee "
            "proyecto.md y haz todas las preguntas del encargo en una sola tanda. No hagas commit ni push." % (
                proyecto, carpeta)), sesion="0", nombre="Encargo", requiere_persona=True)
        paso["texto_autonomo"] = ("Usa hb-launch en modo autónomo, sin preguntas: <pedido del usuario>. Proyecto: %s. "
                                  "Carpeta: %s. Corre `detectar`, registra lo que diga el pedido con `encargo` y "
                                  "completa el resto con `encargo --modo autonomo --supuestos`; cierra con `cerrar "
                                  "--sesion 0`. No hagas commit ni push." % (proyecto, carpeta))
        return dict(base, tipo="sesion", quien="subagente", requiere_persona=True, titulo="sesión 0 · encargo",
                    motivo="la sesión 0 detecta el proyecto y hace las preguntas del encargo en una sola tanda (en el "
                           "modo autónomo, usa texto_autonomo)", pasos=[paso], en_paralelo=False)
    with bloqueo(carpeta):
        datos = cargar(carpeta)
        actualizar(carpeta, datos)
    base.update(titulo=(datos.get("deteccion") or {}).get("nombre") or proyecto.name, modo=datos["encargo"].get(
        "modo", "guiado"), punto=punto_de(datos), reporte=str(carpeta / REPORTE),
        orquestador={"modelo": modelo_de(datos, "economico"), "esfuerzo": ESFUERZO["economico"]})
    if (datos.get("deteccion") or {}).get("avisos"):
        base["avisos"] = list(datos["deteccion"]["avisos"])
    decision = pausada(datos)
    if decision:
        return dict(base, tipo="fin", quien="nadie", requiere_persona=True, pasos=[], estado_final="pausado",
                    motivo="pausado en la puerta %d: %s. Lo retoma el dueño con decidir --reabrir" % (
                        decision["puerta"], decision.get("motivo") or ""))
    abiertas = sesiones_abiertas(datos)
    revisiones = revisiones_pendientes(datos)
    aplicar = tarea_para_aplicar(datos)
    paso_aplicar = alias_paso(datos, "implementacion", "lider-tecnico", "alto", texto_aplicar(
        carpeta, proyecto, datos, aplicar), tarea=aplicar["id"], nombre="Aplicar %s con hb-implement" % aplicar["id"]
    ) if aplicar else None
    if abiertas or revisiones:
        pasos = [alias_paso(datos, "sesion", SESION[s]["roles"][0], SESION[s]["modelo"], texto_sesion(
            carpeta, datos, s), sesion=s, nombre=SESION[s]["nombre"], roles=list(SESION[s]["roles"]),
            referencia=SESION[s]["lee"], requiere_persona=s == "0" and not modo_autonomo(datos))
            for s in abiertas]
        pasos += [alias_paso(datos, "revision", "revisor", NIVEL_REVISOR, texto_revision(carpeta, datos, s), sesion=s,
                             nombre=SESION[s]["nombre"]) for s in revisiones]
        if paso_aplicar:
            pasos.append(paso_aplicar)
        return dict(base, tipo="sesion", quien="subagente", requiere_persona=any(p["requiere_persona"] for p in pasos),
                    motivo="lanza un subagente por paso, todos en un solo mensaje; espera a que terminen y vuelve a "
                           "pedir el paso", pasos=pasos, en_paralelo=len(pasos) > 1)
    if paso_aplicar:
        return dict(base, tipo="implementacion", quien="subagente", requiere_persona=False, pasos=[paso_aplicar],
                    en_paralelo=False, motivo="el dueño autorizó aplicar las tareas (encargo --aplicar tareas): lanza "
                                              "hb-implement con pasos[0].texto, espera y vuelve a pedir el paso")
    pendiente = puerta_pendiente(datos)
    if pendiente:
        puerta, medicion = pendiente
        juicio = juicio_vigente(datos, puerta, medicion)
        if not juicio:
            paso = alias_paso(datos, "juicio", "juez", NIVEL_JUEZ, texto_juez(carpeta, datos, puerta), puerta=puerta,
                              nombre=PUERTAS[puerta], rubrica=[{"id": c, "texto": texto_criterio(c)}
                                                               for c in claves_rubrica(puerta)])
            return dict(base, tipo="juicio", quien="subagente", requiere_persona=False, pasos=[paso],
                        en_paralelo=False, motivo="puerta %d: lanza al juez con el modelo alto" % puerta)
        texto = "\n".join(lineas_juicio(juicio))
        comando = orden("decidir --puerta %d --juez" % puerta, carpeta)
        if modo_autonomo(datos):
            return dict(base, tipo="decision", quien="orquestador", requiere_persona=False, pasos=[{
                "tipo": "decision", "quien": "orquestador", "requiere_persona": False, "puerta": puerta,
                "veredicto": juicio["veredicto"], "comando": comando, "texto": texto}],
                motivo="modo autónomo: corre pasos[0].comando (aplica el veredicto del juez) y vuelve a pedir el paso")
        return dict(base, tipo="puerta", quien="usuario", requiere_persona=True, donde="terminal", pasos=[{
            "tipo": "puerta", "quien": "usuario", "requiere_persona": True, "puerta": puerta,
            "nombre": PUERTAS[puerta], "veredicto": juicio["veredicto"], "comando": comando, "texto": texto}],
            motivo="puerta %d: la decisión es del dueño; el orquestador nunca corre decidir en el modo guiado" % puerta)
    lineas = lineas_siguiente(carpeta, datos)
    e = datos["encargo"]
    if ciclo_pendiente(datos) and not por_publicar(datos):
        return dict(base, tipo="ciclo", quien="orquestador", requiere_persona=False, pasos=[{
            "tipo": "ciclo", "quien": "orquestador", "comando": orden("ciclo", carpeta)}],
            motivo="hay una versión nueva después de la última publicación: corre pasos[0].comando y vuelve a pedir "
                   "el paso")
    if por_publicar(datos):
        api = e.get("publica") == "api" and e.get("autoriza_api") == "si" and e.get("comando_publicar")
        if api:
            return dict(base, tipo="publicacion", quien="orquestador", requiere_persona=False, pasos=[{
                "tipo": "publicacion", "quien": "orquestador", "comando": e["comando_publicar"],
                "pista": e.get("pista") or "interna", "registrar": orden("publicar --tienda <tienda> --pista %s --por "
                                                                         "api" % (e.get("pista") or "interna"),
                                                                         carpeta)}],
                motivo="el dueño autorizó la API en la sesión 0 y la puerta 2 está aprobada: publica en la pista "
                       "elegida y registra la publicación")
        return dict(base, tipo="fin", quien="usuario", requiere_persona=True, pasos=[],
                    estado_final="listo-para-publicar", checklist=str(carpeta / "3-checklist.md"),
                    motivo="\n".join(lineas))
    actual = medicion_actual(datos)
    retiro = actual and decision_vigente(datos, 3, actual["id"])
    fecha = proxima_medicion(datos)
    if fecha and not (retiro and retiro["decision"] == "retirar"):  # retirar (o confirmarlo) es del dueño: fin
        return dict(base, tipo="espera", quien="nadie", requiere_persona=False, pasos=[], desde=fecha.isoformat(),
                    motivo="la próxima medición toca desde el %s: vuelve a pedir el paso entonces" % fecha.isoformat())
    return dict(base, tipo="fin", quien="nadie", requiere_persona=bool(retiro), pasos=[],
                estado_final="retirar" if retiro and retiro["decision"] == "retirar" else "sin-pasos",
                motivo="\n".join(lineas))


# ---------------------------------------------------------------------------------------------------------------
# Comandos: detección, encargo, tienda publicada y declaración

def abrir(args, crear=False):
    proyecto, carpeta = resolver(args)
    datos = cargar(carpeta, crear_en=proyecto if crear else None)
    return proyecto, carpeta, datos


def redetectar(proyecto, carpeta, datos):
    """Vuelve a leer el proyecto, recalcula las brechas y la visibilidad, y devuelve la detección."""
    deteccion = detectar(proyecto)
    base = datos["publicaciones"][-1].get("huella") if datos["publicaciones"] else None
    if base:
        deteccion["cambios"] = cambios_desde(base, huella(deteccion))
    datos["deteccion"] = deteccion
    datos["proyecto"] = os.path.relpath(str(proyecto), str(carpeta))
    actualizar_brechas(datos, carpeta)
    return deteccion


def cmd_detectar(args):
    proyecto, carpeta, datos = abrir(args, crear=True)
    primera = not datos.get("deteccion")
    anterior = huella(datos.get("deteccion"))
    deteccion = redetectar(proyecto, carpeta, datos)
    siguiente = actualizar(carpeta, datos)
    print("✔ Detección de %s: %s" % (deteccion["nombre"], ", ".join(deteccion["plataformas"]) or "sin plataforma"))
    for app in deteccion["apps"]:
        print("  - %s `%s` · versión %s%s" % (app["plataforma"], app.get("id") or "sin id", app.get("version") or "—",
                                             " · %s, páginas %s%s" % (app["framework"], RENDER_WEB[app["render"]],
                                                                      " (en %s)" % app["modulo"]
                                                                      if app["modulo"] != "." else "")
                                             if app["plataforma"] == "web" else ""))
    publicados = [s["nombre"] for s in deteccion["sdks"] if s["publicada"] and (s["datos"] or s["categoria"] in
                                                                                DESARROLLO)]
    otras = [s["nombre"] for s in deteccion["sdks"] if s["publicada"] and s["nombre"] not in publicados]
    solo_prueba = [s["nombre"] for s in deteccion["sdks"] if not s["publicada"]]
    print("· Permisos de la versión publicada: %s" % (", ".join(p["corto"] for p in deteccion["permisos"]
                                                               if p["publicada"]) or "ninguno"))
    print("· SDKs de la versión publicada con datos o de desarrollo: %s" % (", ".join(publicados) or "ninguno"))
    if otras or solo_prueba:
        print("· Otras bibliotecas: %s%s" % (", ".join(otras) or "—", " · solo depuración: %s" % ", ".join(solo_prueba)
                                             if solo_prueba else ""))
    print("· Servicios de terceros: %s" % (", ".join(s["nombre"] for s in deteccion["servicios"]) or "ninguno"))
    print("· Punto de partida: %s" % PUNTOS[punto_de(datos)])
    mejoras = visibilidad_abierta(datos)
    if mejoras:
        print("· Visibilidad (ASO y SEO): %s (`visibilidad` las lista)" % ", ".join(
            "%d %s" % (n, prioridad) for prioridad in PRIORIDADES
            for n in [len([v for v in mejoras if v["prioridad"] == prioridad])] if n))
    for aviso in deteccion["avisos"]:
        print("⚠ %s" % aviso)
    nuevos = cambios_desde(anterior, huella(deteccion)) if anterior else {}
    if nuevos:
        print("· Cambió desde la detección anterior: %s" % "; ".join(
            "%s +%s -%s" % (k, ",".join(v["nuevos"]) or "∅", ",".join(v["quitados"]) or "∅") for k, v in nuevos.items()))
    print("· %s" % (carpeta / "proyecto.md"))
    pie(datos, siguiente, avanza=primera)


def supuestos_autonomos(datos):
    """En el modo autónomo, lo que el encargo no dice toma un valor razonable y queda como supuesto."""
    deteccion = datos.get("deteccion") or {}
    e = datos["encargo"]
    elegidos = []

    def fijar(clave, valor, motivo):
        if e.get(clave) in (None, "", []):
            e[clave] = valor
            elegidos.append({"clave": clave, "valor": ", ".join(valor) if isinstance(valor, list) else valor,
                             "motivo": motivo, "fecha": ahora()})
    fijar("tiendas", tiendas_de(datos) or ["google-play"], "las tiendas de las plataformas detectadas")
    idiomas = []
    for idioma in (deteccion.get("idiomas") or []) + ([deteccion["idioma_base"]] if deteccion.get("idioma_base")
                                                      else []):
        base_ = idioma.split("-")[0]
        idiomas.append({"es": "es-419", "en": "en-US", "pt": "pt-BR"}.get(idioma, idioma) if "-" not in idioma
                       else idioma)
        if base_ == "en" and "en-US" not in idiomas:
            idiomas.append("en-US")
    fijar("idiomas", sorted(set(idiomas)) or ["es-419"], "los idiomas de la app (sus traducciones y el idioma "
                                                         "predeterminado, que en Android suele ser inglés); sin "
                                                         "traducciones, español latinoamericano")
    fijar("paises", ["todos"], "distribución en todos los países que permite la tienda; legal revisa la ley del país "
                               "de residencia y las de alcance amplio (como el RGPD)")
    if any(t in TIENDAS_APP for t in e["tiendas"]):
        fijar("cuenta", "personal", "la más exigente para un primer lanzamiento (prueba cerrada en Google Play)"
              if punto_de(datos) == "primer-lanzamiento" else "sin dato del dueño: la app ya está publicada, así que "
              "la prueba cerrada de las cuentas personales nuevas no aplica; solo cambia lo que la ficha muestra del "
              "desarrollador")
    fijar("persona", "natural", "sin dato del dueño")
    fijar("residencia", "desconocida", "sin dato del dueño: los documentos dejan el país como vacío a completar")
    fijar("metricas", "ninguno", "sin acceso a la consola: se mide con la ficha pública")
    fijar("publica", "dueno", "publicar es irreversible: lo hace el dueño salvo que autorice una API")
    fijar("versionar", "no", "la estrategia y las métricas pueden ser sensibles en un repo público")
    fijar("aplicar", "no", "hb-launch propone y deja las tareas; aplicarlas en el código con hb-implement lo autoriza "
                           "el dueño (encargo --aplicar tareas)")
    fijar("dias_medicion", DIAS_MEDICION, "un ciclo de 4 semanas después de publicar")
    publicada = next((f["privacidad"] for f in datos["publicadas"].values() if f.get("privacidad")), None)
    if publicada and not url_editable(publicada):
        fijar("documentos_url", publicada, "la política que ya enlaza la ficha publicada")
    fijar("documentos_url", "sin definir", ("la ficha enlaza una URL editable o privada (%s), que no sirve para "
                                            "publicar: " % publicada if publicada else "") +
          "el dueño elige dónde publicarlos antes de lanzar (queda en el checklist)")
    fijar("exito", "lo que fijen los umbrales de la 1c", "sin dato del dueño: el éxito se mide con los umbrales del "
                                                         "PRD, de la línea base o del estándar")
    datos["supuestos"] += elegidos
    return elegidos


def cmd_encargo(args):
    proyecto, carpeta, datos = abrir(args, crear=True)
    e = datos["encargo"]
    cambios = []
    simples = {"objetivo": args.objetivo, "exito": args.exito, "cuenta": args.cuenta, "persona": args.persona,
               "residencia": args.residencia, "documentos_url": args.documentos, "contacto": args.contacto,
               "metricas": args.metricas, "modo": args.modo, "publica": args.publica,
               "comando_publicar": args.comando_publicar, "pista": args.pista, "autoriza_api": args.autoriza_api,
               "versionar": args.versionar, "punto": args.punto, "aplicar": args.aplicar}
    for clave, valor in simples.items():
        if valor is not None:
            e[clave] = valor
            cambios.append(clave)
    for clave, valor in (("tiendas", args.tiendas), ("paises", args.paises), ("idiomas", args.idiomas)):
        if valor is not None:
            elegidos = lista(valor)
            if clave == "tiendas":
                malas = [t for t in elegidos if t not in TIENDAS]
                if malas:
                    raise Fallo("--tiendas lleva %s (no %s)" % (", ".join(TIENDAS), ", ".join(malas)))
            e[clave] = elegidos
            cambios.append(clave)
    if args.dias is not None:
        if args.dias < 1:
            raise Fallo("--dias lleva un número de días mayor que 0")
        e["dias_medicion"] = args.dias
        cambios.append("dias_medicion")
    if args.modelos:
        for parte in lista(args.modelos):
            nivel, _, modelo = parte.partition("=")
            if nivel.strip() not in MODELOS or not modelo.strip():
                raise Fallo("--modelos lleva nivel=modelo con nivel %s" % ", ".join(MODELOS))
            datos["modelos"][nivel.strip()] = modelo.strip()
        cambios.append("modelos")
    if e.get("publica") == "api" and e.get("autoriza_api") == "si" and not e.get("comando_publicar"):
        raise Fallo("Publicar con la API pide --comando-publicar: el comando que sube la versión a la pista elegida")
    if args.fuente:
        fuente = args.fuente.upper()
        if fuente not in datos["fuentes"]:
            raise Fallo("No existe la fuente %s" % args.fuente)
        if not cambios:
            raise Fallo("--fuente acompaña a los campos que salen de ella (por ejemplo, --contacto … --fuente S-1)")
        e.setdefault("fuentes", {}).update({c: fuente for c in cambios})
    for supuesto in datos["supuestos"]:  # lo que el dueño confirma deja de ser supuesto
        if supuesto["clave"] in cambios:
            supuesto["confirmado"] = ahora()
    datos["supuestos"] = [s for s in datos["supuestos"] if not s.get("confirmado")]
    elegidos = supuestos_autonomos(datos) if args.supuestos else []
    if args.supuestos and not modo_autonomo(datos):
        raise Fallo("--supuestos es del modo autónomo: agrega --modo autonomo (en el guiado se pregunta al dueño)")
    actualizar_brechas(datos, carpeta)
    siguiente = actualizar(carpeta, datos)
    print("✔ Encargo: %s" % (", ".join(cambios) or "sin cambios"))
    for supuesto in elegidos:
        print("· Supuesto: %s = %s (%s)" % (supuesto["clave"], supuesto["valor"], supuesto["motivo"]))
    faltan = faltas_encargo(datos)
    if faltan:
        print("· Falta: %s" % ", ".join(faltan))
    recomendados = [c for c in ("objetivo", "exito", "contacto", "documentos_url") if not e.get(c)]
    if recomendados and not modo_autonomo(datos):
        print("· Conviene tener también: %s" % ", ".join(recomendados))
    if e.get("documentos_url") and url_editable(e["documentos_url"]):
        print("⚠ %s se puede editar o es privada: los documentos se publican en una URL pública de solo lectura (en "
              "Google Docs, Archivo › Compartir › Publicar en la Web)." % e["documentos_url"])
    if e.get("versionar") == "no" and "versionar" in cambios + [s_["clave"] for s_ in elegidos]:
        print("· %s" % ignorar_carpeta(carpeta, proyecto))
    pie(datos, siguiente)


TEXTOS_FICHA_PUBLICADA = ("titulo", "descripcion_corta", "descripcion", "novedades")
CAMPOS_TIENDA = ("url", "nota", "resenas", "descargas", "actualizada", "version", "privacidad", "titulo",
                 "descripcion_corta", "descripcion", "categoria", "clasificacion", "web", "correo", "novedades",
                 "seguridad_datos")


def texto_de_html(fragmento):
    """El texto visible de un trozo de HTML, con los saltos de línea de <br> y de los bloques."""
    fragmento = re.sub(r"<br\s*/?>|</(?:div|p|li)>", "\n", fragmento, flags=re.I)
    texto = unescape(re.sub(r"<[^>]+>", " ", fragmento))
    return "\n".join(re.sub(r"[ \t]+", " ", linea).strip() for linea in texto.splitlines() if linea.strip())


def leer_ficha_html(ruta):
    """Lo que una página de ficha guardada (curl) dice de la app: {campo: valor}. Lee los datos estructurados
    (JSON-LD SoftwareApplication), Open Graph y los bloques visibles de Google Play (descripción, descargas, fecha de
    actualización, correo y enlace a la política, en inglés o en español). App Store arma el resto con JavaScript."""
    texto = leer_texto(ruta)
    if not texto:
        raise Fallo("No se pudo leer %s" % ruta)
    campos = {}
    for bloque_ in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', texto, re.S | re.I):
        try:
            datos_ = json.loads(bloque_)
        except ValueError:
            continue
        for d in datos_ if isinstance(datos_, list) else [datos_]:
            if not isinstance(d, dict) or "SoftwareApplication" not in str(d.get("@type")):
                continue
            nota = d.get("aggregateRating") or {}
            autor = d.get("author") or {}
            # En Google Play, la description del JSON-LD es la descripción corta (la larga va en su propio bloque)
            for clave, valor in (("titulo", d.get("name")), ("descripcion_corta", d.get("description")),
                                 ("categoria", d.get("applicationCategory")), ("clasificacion", d.get("contentRating")),
                                 ("nota", nota.get("ratingValue")), ("resenas", nota.get("ratingCount")),
                                 ("web", autor.get("url") if isinstance(autor, dict) else None),
                                 ("autor", autor.get("@type") if isinstance(autor, dict) else None)):
                if valor not in (None, ""):
                    campos.setdefault(clave, unescape(str(valor)).strip())
    for propiedad, clave in (("og:title", "titulo"), ("og:description", "descripcion_corta"), ("og:url", "url")):
        m = re.search(r'<meta[^>]+property="%s"[^>]+content="([^"]*)"' % propiedad, texto, re.I)
        if m and m.group(1).strip():
            campos.setdefault(clave, unescape(m.group(1)).strip())
    if "titulo" in campos:
        campos["titulo"] = re.sub(r"\s*[-–|]\s*(Apps on Google Play|Aplicaciones en Google Play|App Store)\s*$", "",
                                  campos["titulo"])
    larga = re.search(r'data-g-id="description"[^>]*>(.*?)</div>', texto, re.S | re.I)
    if larga and texto_de_html(larga.group(1)):
        campos["descripcion"] = texto_de_html(larga.group(1))
    for bloque_ in re.findall(r'<div[^>]*itemprop="description"[^>]*>(.*?)</div>', texto, re.S | re.I):
        novedades = texto_de_html(bloque_)  # en Google Play, el bloque visible «What's new» / «Novedades»
        if novedades and novedades != campos.get("descripcion"):
            campos["novedades"] = novedades
            break
    visible = unescape(re.sub(r"\s+", " ", re.sub(r"<(script|style)\b.*?</\1>|<[^>]+>", " ", texto, flags=re.S | re.I)))
    descargas = re.search(r"([\d.,]+\s*(?:[KMB]|mil|M)?\+)\s*(?:Downloads|Descargas)", visible, re.I)
    if descargas:
        campos["descargas"] = descargas.group(1).strip()
    fecha = re.search(r"(?:Updated on|Actualizaci[oó]n|Actualizado el)\s+([A-Z][a-z]{2,8}\.? \d{1,2}, \d{4}|"
                      r"\d{1,2} (?:de )?[a-z]{3,10}\.? (?:de )?\d{4})", visible)
    if fecha:
        campos["actualizada"] = fecha.group(1)
    correo = re.search(r"(?:Support email|Correo de (?:ayuda|asistencia|soporte))\s+([\w.+-]+@[\w-]+\.[\w.-]+)",
                       visible, re.I)
    if correo:
        campos["correo"] = correo.group(1)
    # El enlace de la app lleva aria-label «Privacy Policy <url>»; el del pie de página es la política de Google
    privacidad = re.search(r'href="(https?://[^"]+)"[^>]*aria-label="(?:Privacy Policy|Pol[ií]tica de privacidad)',
                           texto, re.I)
    if not privacidad:
        privacidad = next((m for m in re.finditer(
            r'href="(https?://[^"]+)"[^>]*>\s*(?:<[^>]+>\s*)*(?:Privacy Policy|Pol[ií]tica de privacidad)', texto, re.I)
            if "policies.google.com" not in m.group(1)), None)
    if privacidad:
        campos["privacidad"] = unescape(privacidad.group(1))
    return campos


def ignorar_carpeta(carpeta, proyecto):
    """Que git no vea la carpeta del lanzamiento sin tocar el .gitignore del proyecto: un .gitignore propio con `*`."""
    git = shutil.which("git")
    if not raiz_git(carpeta):
        return "%s no está dentro de un repo git: no hace falta ignorarla." % carpeta.name
    if git:
        prueba = subprocess.run([git, "-C", str(proyecto), "check-ignore", "-q", str(carpeta / REGISTRO)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if prueba.returncode == 0:
            return "%s ya está fuera de git." % relativo(carpeta, proyecto)
    propio = carpeta / ".gitignore"
    if not propio.exists():
        escribir(propio, "# Lo crea hb-launch: el lanzamiento no se versiona (encargo --versionar no)\n*\n")
        return "%s no se versiona: creé %s con `*` (el .gitignore del proyecto queda igual)." % (
            relativo(carpeta, proyecto), relativo(propio, proyecto))
    return "%s no se versiona: revisa que %s la ignore entera." % (relativo(carpeta, proyecto),
                                                                     relativo(propio, proyecto))


def cmd_tienda(args):
    proyecto, carpeta, datos = abrir(args)
    if args.tienda not in TIENDAS:
        raise Fallo("--tienda lleva %s" % ", ".join(TIENDAS))
    ficha = datos["publicadas"].setdefault(args.tienda, {})
    destino = ficha  # con --idioma, los textos van a ese idioma (la primera ficha registrada también los da arriba)
    if args.idioma:
        destino = ficha.setdefault("textos", {}).setdefault(args.idioma, {})
    leidos = []
    if args.html:
        ruta = Path(args.html).expanduser()
        if not ruta.is_file():
            raise Fallo("No existe %s: guárdala con curl (references/ficha.md · Leer la ficha publicada)" % ruta)
        for clave, valor in leer_ficha_html(ruta).items():
            if getattr(args, clave, None) is None:
                if clave in TEXTOS_FICHA_PUBLICADA:
                    destino[clave] = valor
                    if destino is not ficha:
                        ficha.setdefault(clave, valor)
                else:
                    ficha[clave] = valor
                leidos.append(clave)
        if not leidos:
            raise Fallo("%s no trae datos estructurados de la ficha: pasa los campos a mano (--titulo, --nota, …)" %
                        ruta)
        if args.url is None and ficha.get("url"):
            args.url = ficha["url"]
    for clave in CAMPOS_TIENDA:
        valor = getattr(args, clave)
        if valor is not None:
            if clave in TEXTOS_FICHA_PUBLICADA and destino is not ficha:
                destino[clave] = valor
                ficha.setdefault(clave, valor)
            else:
                ficha[clave] = valor
    if args.sin_privacidad:
        ficha["privacidad"] = None
    ficha["fecha"] = ahora()
    if args.url:
        previa = [f["id"] for f in datos["fuentes"].values() if f.get("tipo") == "tienda" and f.get("url") == args.url]
        ident = previa[0] if previa else siguiente_id(datos["fuentes"], "S")  # la misma ficha no se duplica
        datos["fuentes"][ident] = {"id": ident, "sesion": "0", "url": args.url, "tipo": "tienda",
                                   "titulo": "Ficha publicada en %s" % TIENDAS[args.tienda], "fecha": hoy().isoformat(),
                                   "resumen": "nota %s, %s descargas, actualizada %s" % (
                                       ficha.get("nota", "—"), ficha.get("descargas", "—"),
                                       ficha.get("actualizada", "—")), "registrada": ahora()}
        ficha["fuente"] = ident
    if args.nota and numero_csv(args.nota) is not None:  # la nota se mide contra un umbral: va como número
        cargar_valor(datos, "nota", numero_csv(args.nota), hoy().isoformat(), "ficha", ficha.get("fuente"))
    actualizar_brechas(datos, carpeta)
    siguiente = actualizar(carpeta, datos)
    print("✔ Ficha publicada en %s registrada · punto de partida: %s" % (TIENDAS[args.tienda],
                                                                        PUNTOS[punto_de(datos)]))
    if leidos:
        print("· Leído de la página%s: %s" % (" (%s)" % args.idioma if args.idioma else "", ", ".join(leidos)))
        faltan_ = [c for c in ("descargas", "actualizada", "privacidad", "correo", "descripcion")
                   if c not in leidos and not ficha.get(c)]
        if faltan_:
            print("· No vino en la página (pásalo a mano si lo ves): %s" % ", ".join(faltan_))
    if ficha.get("autor") == "Person":
        print("· La ficha publica a una persona como autora: en el encargo, --persona natural (con --fuente %s)" %
              ficha.get("fuente", "S-…"))
    if ficha.get("privacidad") and url_editable(ficha["privacidad"]):
        print("⚠ La política de privacidad está en una URL editable o privada: queda como brecha para la 1b.")
    pie(datos, siguiente)


def cmd_declaracion(args):
    proyecto, carpeta, datos = abrir(args)
    if args.politica:
        ruta = Path(args.politica).expanduser()
        if not ruta.is_absolute():  # relativa a la carpeta del lanzamiento o, si no está ahí, al directorio actual
            ruta = carpeta / ruta if (carpeta / ruta).is_file() else Path.cwd() / ruta
        if not ruta.is_file():
            raise Fallo("No existe %s: guarda el texto de la política publicada dentro de la carpeta del lanzamiento, "
                        "en fuentes/ (por ejemplo, fuentes/publicada-privacidad.md; legal/ es solo para lo que se "
                        "publica)" % ruta)
        try:
            relativa = str(ruta.resolve().relative_to(carpeta.resolve()))
        except ValueError:
            raise Fallo("La política publicada se guarda dentro de %s, para que el registro no dependa de otras "
                        "carpetas" % carpeta)
        datos["declaraciones"]["politica"] = {"archivo": relativa, "fuente": args.fuente, "fecha": ahora()}
        print("✔ Política de privacidad publicada: %s" % relativa)
    if args.tienda:
        if args.tienda not in TIENDAS_APP:
            raise Fallo("--tienda lleva %s (la web no tiene declaración de datos)" % ", ".join(TIENDAS_APP))
        if args.datos is None:
            raise Fallo("--datos lleva las categorías declaradas (%s) o «ninguno»" % ", ".join(
                k for k in DATOS if k != "almacenamiento-local"))
        elegidos = [] if normal(args.datos) == "ninguno" else lista(args.datos)
        malas = [d for d in elegidos if d not in DATOS]
        if malas:
            raise Fallo("Categorías que no existen: %s. Las que hay: %s" % (", ".join(malas), ", ".join(DATOS)))
        if args.fuente and args.fuente.upper() not in datos["fuentes"]:
            raise Fallo("No existe la fuente %s" % args.fuente)
        datos["declaraciones"][args.tienda] = {"datos": elegidos, "fuente": args.fuente, "fecha": ahora(),
                                               "comparte": lista(args.comparte)}
        print("✔ Declaración de datos de %s: %s" % (TIENDAS[args.tienda], ", ".join(
            DATOS[d][0] for d in elegidos) or "no recoge datos"))
    if not args.politica and not args.tienda:
        raise Fallo("Lleva --tienda con --datos (la declaración publicada) o --politica (el texto de la política "
                    "publicada)")
    antes = {b["id"] for b in brechas_abiertas(datos)}
    actualizar_brechas(datos, carpeta)
    siguiente = actualizar(carpeta, datos)
    abiertas = brechas_abiertas(datos)
    print("· Brechas abiertas: %d" % len(abiertas))
    for brecha in abiertas:
        if brecha["id"] not in antes:
            print("  + %s · %s" % (brecha["id"], brecha["texto"]))
    cerradas = sorted(antes - {b["id"] for b in abiertas})
    if cerradas:
        print("  − resueltas: %s" % ", ".join(cerradas))
    pie(datos, siguiente)


# ---------------------------------------------------------------------------------------------------------------
# Fuentes, hallazgos, matriz de cumplimiento y tareas

def validar_fuente(datos, f):
    """Comprueba una fuente nueva (un dict con sesion, url, archivo, tipo, titulo, fecha, vigencia, resumen)."""
    if f.get("sesion") not in SESION:
        raise Fallo("--sesion lleva %s" % ", ".join(SESION))
    if f.get("tipo") not in TIPOS_FUENTE:
        raise Fallo("--tipo lleva %s" % ", ".join(sorted(TIPOS_FUENTE)))
    if not (f.get("titulo") or "").strip():
        raise Fallo("Una fuente lleva --titulo")
    if f["tipo"] == "oficial" and not (f.get("fecha") or f.get("vigencia")):
        raise Fallo("Una fuente oficial lleva su fecha (--fecha, la que dice la página: su publicación o su última "
                    "actualización) o, si la página no tiene fecha, --vigencia \"vigente al %s\"" % hoy().isoformat())
    if f.get("fecha") and not re.match(r"^\d{4}(-\d{2}){0,2}$", f["fecha"]):
        raise Fallo("--fecha va como AAAA, AAAA-MM o AAAA-MM-DD")
    if f["tipo"] == "codigo":
        archivo = (f.get("archivo") or "").strip()
        if not archivo or archivo.startswith(("/", "~", "file:")) or re.match(r"^[A-Za-z]:\\", archivo):
            raise Fallo("Una lectura del código va con --archivo y la ruta relativa a la raíz del proyecto "
                        "(app/src/main/…/Archivo.kt[:línea]), sin URL ni ruta absoluta")
        if len((f.get("resumen") or "").strip()) < 15:
            raise Fallo("Una lectura del código lleva --resumen con lo que hace, y si es una acción, a dónde lleva "
                        "(la pantalla, la URL o la app que abre)")
        f["url"] = archivo
    elif not (f.get("url") or "").startswith(("http://", "https://")):
        raise Fallo("--url lleva la dirección de la fuente (http o https); una lectura del código va con --tipo "
                    "codigo y --archivo")
    # Una lectura del código se repite solo si dice lo mismo: el mismo archivo puede sostener temas distintos
    repetida = next((x for x in datos["fuentes"].values() if x["url"] == f["url"] and x["sesion"] == f["sesion"]
                     and not x.get("reemplazada_por") and (f["tipo"] != "codigo" or plano(x.get("resumen", "")) ==
                                                           plano(f.get("resumen") or ""))), None)
    if repetida:
        raise Fallo("Esa fuente ya está registrada en la sesión %s como %s (para corregirla: `fuente --id %s`)" % (
            f["sesion"], repetida["id"], repetida["id"]))


def nueva_fuente(datos, f):
    validar_fuente(datos, f)
    ident = siguiente_id(datos["fuentes"], "S")
    datos["fuentes"][ident] = {"id": ident, "sesion": f["sesion"], "url": f["url"], "tipo": f["tipo"],
                               "titulo": f["titulo"].strip(), "fecha": f.get("fecha"), "vigencia": f.get("vigencia"),
                               "resumen": (f.get("resumen") or "").strip(), "registrada": ahora(), "desde": origen()}
    return ident


def cmd_fuente(args):
    proyecto, carpeta, datos = abrir(args)
    if args.lote:
        ruta = Path(args.lote).expanduser()
        lote = leer_json(ruta) if ruta.is_file() else None
        if not isinstance(lote, list) or not all(isinstance(x, dict) for x in lote):
            raise Fallo("--lote lleva un archivo JSON con una lista de fuentes: [{\"sesion\": \"1a\", \"tipo\": "
                        "\"tienda\", \"url\": \"…\", \"titulo\": \"…\", \"fecha\": \"…\", \"resumen\": \"…\"}, …]")
        nuevas = []
        for numero_, f in enumerate(lote, 1):
            f.setdefault("sesion", args.sesion)
            try:
                nuevas.append(nueva_fuente(datos, f))
            except Fallo as fallo:
                raise Fallo("La fuente %d del lote: %s (no se registró ninguna)" % (numero_, fallo))
        actualizar(carpeta, datos)
        print("✔ %s del lote: %s" % (plural(len(nuevas), "fuente"), ", ".join(nuevas)))
        return
    if args.id:
        fuente = datos["fuentes"].get(args.id.upper())
        if not fuente:
            raise Fallo("No existe la fuente %s" % args.id)
        cambios = []
        if args.reemplazada_por:
            otra = args.reemplazada_por.upper()
            if otra not in datos["fuentes"] or otra == fuente["id"]:
                raise Fallo("--reemplazada-por lleva otra fuente registrada (S-…)")
            fuente["reemplazada_por"] = otra
            cambios.append("reemplazada por %s" % otra)
        if args.archivo is not None:
            if fuente["tipo"] != "codigo":
                raise Fallo("--archivo corrige solo una lectura del código")
            archivo = args.archivo.strip()
            if not archivo or archivo.startswith(("/", "~", "file:")):
                raise Fallo("--archivo lleva la ruta relativa a la raíz del proyecto (app/…/Archivo.kt[:línea])")
            fuente.setdefault("historial", []).append({"campo": "archivo", "antes": fuente.get("url"),
                                                       "fecha": ahora()})
            fuente["url"] = fuente["archivo"] = archivo
            cambios.append("archivo")
        for clave in ("titulo", "resumen", "fecha", "vigencia", "url"):
            valor = getattr(args, clave)
            if valor is not None:
                if clave == "fecha" and not re.match(r"^\d{4}(-\d{2}){0,2}$", valor):
                    raise Fallo("--fecha va como AAAA, AAAA-MM o AAAA-MM-DD")
                fuente.setdefault("historial", []).append({"campo": clave, "antes": fuente.get(clave), "fecha": ahora()})
                fuente[clave] = valor.strip()
                cambios.append(clave)
        if not cambios:
            raise Fallo("Con --id, lleva lo que cambia: --resumen, --titulo, --fecha, --vigencia, --url, --archivo "
                        "o --reemplazada-por S-…")
        actualizar(carpeta, datos)
        print("✔ %s · %s" % (fuente["id"], ", ".join(cambios)))
        return
    f = {"sesion": args.sesion, "url": args.url, "archivo": args.archivo, "tipo": args.tipo, "titulo": args.titulo,
         "fecha": args.fecha, "vigencia": args.vigencia, "resumen": args.resumen}
    if not args.sesion or not args.tipo or not args.titulo:
        raise Fallo("Una fuente nueva lleva --sesion, --tipo y --titulo (y --url, o --archivo si es código)")
    ident = nueva_fuente(datos, f)
    actualizar(carpeta, datos)
    fuente = datos["fuentes"][ident]
    print("✔ %s · %s (%s%s)" % (ident, fuente["titulo"], TIPOS_FUENTE[fuente["tipo"]], ", %s" % (
        fuente["fecha"] or fuente["vigencia"]) if fuente["fecha"] or fuente["vigencia"] else ""))


def cmd_hallazgo(args):
    proyecto, carpeta, datos = abrir(args)
    if args.id:
        hallazgo = datos["hallazgos"].get(args.id.upper())
        if not hallazgo:
            raise Fallo("No existe el hallazgo %s" % args.id)
        if args.obsoleto:
            if len(args.obsoleto.strip()) < 10:
                raise Fallo("--obsoleto lleva el motivo (por ejemplo, «lo corrige H-7» o «la fuente S-12 dice otra "
                            "cosa»)")
            hallazgo["obsoleto"] = args.obsoleto.strip()
        if args.texto:
            hallazgo.setdefault("historial", []).append({"texto": hallazgo["texto"], "fecha": ahora()})
            hallazgo["texto"] = args.texto.strip()
        if args.fuentes:
            hallazgo["fuentes"] = sorted(set(hallazgo["fuentes"] + ids_validos(args.fuentes, datos["fuentes"],
                                                                               "fuentes")))
        if args.para:
            hallazgo["para"] = args.para
        if args.respuesta:
            hallazgo.setdefault("respuestas", []).append({"texto": args.respuesta.strip(), "fecha": ahora(),
                                                          "desde": origen()})
        if not (args.obsoleto or args.texto or args.fuentes or args.para or args.respuesta):
            raise Fallo("Con --id, lleva lo que cambia: --texto, --fuentes, --para, --respuesta \"<qué se hizo>\" u "
                        "--obsoleto \"<motivo>\"")
        actualizar(carpeta, datos)
        print("✔ %s · %s" % (hallazgo["id"], "obsoleto: %s" % hallazgo["obsoleto"] if hallazgo.get("obsoleto")
                               else hallazgo["texto"]))
        return
    if args.sesion not in SESION or not args.texto:
        raise Fallo("Un hallazgo nuevo lleva --sesion (%s), --texto y --fuentes" % ", ".join(SESION))
    fuentes = ids_validos(args.fuentes, datos["fuentes"], "fuentes")
    if not fuentes:
        raise Fallo("Un hallazgo lleva al menos una fuente (--fuentes S-…)")
    if args.para and args.para not in SESION:
        raise Fallo("--para lleva la sesión que debe resolverlo (%s)" % ", ".join(SESION))
    ident = siguiente_id(datos["hallazgos"], "H")
    datos["hallazgos"][ident] = {"id": ident, "sesion": args.sesion, "texto": args.texto.strip(), "fuentes": fuentes,
                                 "fecha": ahora()}
    if args.para:
        datos["hallazgos"][ident]["para"] = args.para
    actualizar(carpeta, datos)
    print("✔ %s · %s%s" % (ident, args.texto.strip(), " (para la %s)" % args.para if args.para else ""))


def tarea_de_fila(datos, fila):
    """Una fila de riesgo o bloqueante que se corrige en el código lleva su tarea para hb-implement: la crea (y
    devuelve su id) o pone al día si bloquea la que ya tenía."""
    if fila.get("donde") != "codigo" or fila["estado"] not in ("riesgo", "bloqueante"):
        return None
    previa = datos["tareas"].get(fila.get("tarea") or "")
    if previa:
        previa["bloquea"] = fila["estado"] == "bloqueante"
        return None
    fila["tarea"] = crear_tarea(datos, fila["correccion"], "%s · %s" % (fila["id"], TEMAS[fila["tema"]]),
                                fila["urgencia"] or "media", fila["estado"] == "bloqueante")
    return fila["tarea"]


def crear_tarea(datos, texto, motivo, urgencia, bloquea):
    ident = siguiente_id(datos["tareas"], "T")
    datos["tareas"][ident] = {"id": ident, "texto": texto, "motivo": motivo, "urgencia": urgencia,
                              "bloquea": bool(bloquea), "fecha": ahora()}
    abiertas = [s for s in sesiones_abiertas(datos) if s in SESION]
    if len(abiertas) == 1:  # con sesiones en paralelo no se sabe cuál la pidió: la dice su motivo
        datos["tareas"][ident]["sesion"] = abiertas[0]
    return ident


def resumen_matriz(datos):
    """Los conteos de la matriz, listos para pegar en 1-cumplimiento.md."""
    cuenta = {}
    for fila in datos["filas"].values():
        cuenta[fila["estado"]] = cuenta.get(fila["estado"], 0) + 1
    partes = ["%d %s" % (cuenta[e], ESTADOS_FILA[e][0]) for e in ESTADOS_FILA if cuenta.get(e)]
    tareas = sorted({f["tarea"] for f in datos["filas"].values() if f.get("tarea")}, key=lambda t: int(t[2:]))
    return "%d filas: %s%s" % (len(datos["filas"]), ", ".join(partes), " · %s: %s" % (
        plural(len(tareas), "tarea"), ", ".join(tareas)) if tareas else "")


def lineas_fila(datos, fila):
    """Una fila de la matriz con el resumen de sus fuentes: para leerla sin listar toda la matriz."""
    lineas = ["%s · %s · %s · %s: %s%s" % (
        fila["id"], ", ".join(TIENDAS[t] for t in fila["tiendas"]) or "todas", TEMAS[fila["tema"]],
        ", ".join(fila["elementos"]) or "—", ESTADOS_FILA[fila["estado"]][0].upper(),
        " · urgencia %s" % fila["urgencia"] if fila.get("urgencia") else "")]
    for clave, nombre in (("correccion", "Corrección"), ("donde", "Dónde"), ("tarea", "Tarea"), ("nota", "Nota")):
        if fila.get(clave):
            lineas.append("  %s: %s" % (nombre, fila[clave]))
    if fila.get("brechas"):
        por_id = {b["id"]: b for b in datos["brechas"].values()}
        lineas.append("  Brechas: %s" % "; ".join("%s · %s" % (b, (por_id.get(b) or {}).get("texto", ""))
                                                    for b in fila["brechas"]))
    for ident in fila["fuentes"]:
        f = datos["fuentes"].get(ident) or {}
        lineas.append("  %s · %s%s · %s · %s" % (ident, f.get("tipo", "?"), " · %s" % (f.get("fecha") or f.get(
            "vigencia")) if f.get("fecha") or f.get("vigencia") else "", f.get("titulo", ""), f.get("resumen", "")))
    for previo in fila.get("historial") or []:
        lineas.append("  antes (%s): %s" % (previo.get("fecha", "")[:10], ", ".join(
            "%s=%s" % (k, v) for k, v in previo.items() if k != "fecha" and v)))
    return lineas


def imprimir_matriz(datos):
    if not datos["filas"]:
        print("La matriz está vacía.")
    for fila in sorted(datos["filas"].values(), key=lambda f: int(f["id"][2:])):
        print("%s · %s · %s · %s: %s%s%s · fuentes %s%s%s" % (
            fila["id"], ", ".join(TIENDAS[t] for t in fila["tiendas"]) or "todas", TEMAS[fila["tema"]],
            ", ".join(fila["elementos"]) or "—", ESTADOS_FILA[fila["estado"]][0].upper(),
            " · %s (urgencia %s)" % (fila["correccion"], fila.get("urgencia")) if fila.get("correccion") else "",
            " · revisar con un abogado" if fila.get("abogado") else "", ", ".join(fila["fuentes"]),
            " · brechas %s" % ", ".join(fila["brechas"]) if fila.get("brechas") else "",
            " · tarea %s" % fila["tarea"] if fila.get("tarea") else ""))
    if datos["filas"]:
        print("Resumen: %s" % resumen_matriz(datos))
    sin_fila = brechas_sin_fila(datos)
    if sin_fila:
        print("\nBrechas sin fila:")
        for brecha in sin_fila:
            print("  %s · %s" % (brecha["id"], brecha["texto"]))
    faltan = temas_sin_fila(datos)
    if faltan:
        print("\nTemas sin fila:")
        for tienda, tema, elemento, que in faltan:
            print("  %s · %s%s" % (TIENDAS[tienda], TEMAS[tema], " · %s" % elemento if elemento else ""))


def cmd_cumplimiento(args):
    proyecto, carpeta, datos = abrir(args)
    if args.comparar:
        actualizar_brechas(datos, carpeta)
        actualizar(carpeta, datos)
        abiertas = brechas_abiertas(datos)
        print("Comparación entre el código, la declaración de datos, la política de privacidad y la ficha:")
        if not abiertas:
            print("✔ Sin brechas.")
        for brecha in abiertas:
            print("  %s · %s" % (brecha["id"], brecha["texto"]))
        esperados = datos_esperados(datos)
        print("\nDatos que el código recoge o envía: %s" % ("; ".join(
            "%s (%s)" % (DATOS[k][0], y_lista(v)) for k, v in sorted(esperados.items())) or "ninguno detectado"))
        servicios = (datos.get("deteccion") or {}).get("servicios", [])
        receptores = [x["nombre"] for x in servicios if x.get("receptor") is not False]
        fuentes_ = [x["nombre"] for x in servicios if x.get("receptor") is False]
        if receptores:
            print("Servicios que reciben datos en cada llamada (al menos la IP y lo consultado): %s. Lo que se "
                  "declara de eso lo decide legal, con la ayuda de la tienda (references/cumplimiento.md)." %
                  y_lista(receptores))
        if fuentes_:
            print("Solo fuentes de lo que la app muestra (no reciben nada): %s." % y_lista(fuentes_))
        return
    if args.id:
        fila = datos["filas"].get(args.id.upper())
        if not fila:
            raise Fallo("No existe la fila %s" % args.id)
        cambia = [c for c in ("estado", "correccion", "urgencia", "donde", "nota", "fuentes", "brechas", "abogado",
                              "elemento", "tienda", "tema") if getattr(args, c)]
        if not cambia:  # sin cambios: muestra la fila
            print("\n".join(lineas_fila(datos, fila)))
            return
        previo = {"fecha": ahora()}
        if args.estado:
            previo["estado"] = fila["estado"]
            if args.estado in ("cumple", "no-aplica") and fila["estado"] in ("riesgo", "bloqueante"):
                fila["resuelta"] = ahora()
            else:
                fila.pop("resuelta", None)
            fila["estado"] = args.estado
        for clave in ("correccion", "urgencia", "donde", "nota"):
            if getattr(args, clave):
                if fila.get(clave) and fila[clave] != getattr(args, clave):
                    previo[clave] = fila[clave]
                fila[clave] = getattr(args, clave)
        if args.elemento:
            previo["elementos"] = ", ".join(fila["elementos"])
            fila["elementos"] = lista(args.elemento)
        if args.tienda:
            tiendas_ = lista(args.tienda)
            if any(t not in TIENDAS for t in tiendas_):
                raise Fallo("--tienda lleva %s" % ", ".join(TIENDAS))
            previo["tiendas"] = ", ".join(fila["tiendas"])
            fila["tiendas"] = tiendas_
        if args.tema:
            previo["tema"] = fila["tema"]
            fila["tema"] = args.tema
        if len(previo) > 1:
            fila.setdefault("historial", []).append(previo)
        if args.fuentes:
            fila["fuentes"] = sorted(set(fila["fuentes"] + ids_validos(args.fuentes, datos["fuentes"], "fuentes")))
        if args.brechas:
            fila["brechas"] = sorted(set(fila.get("brechas", []) + ids_validos(
                args.brechas, {b["id"] for b in datos["brechas"].values()}, "brechas")))
            avisar_resueltas(datos, args.brechas)
        if args.abogado:
            fila["abogado"] = True
        validar_fila(fila, datos)
        nueva = tarea_de_fila(datos, fila)
        tarea_fila = datos["tareas"].get(fila.get("tarea") or "")
        if args.urgencia and tarea_fila and not tarea_fila.get("hecha") and tarea_fila["urgencia"] != args.urgencia:
            tarea_fila["urgencia"] = args.urgencia
            cambia.append("urgencia de %s" % tarea_fila["id"])
        for sesion in ("1b", "2"):
            invalidar_juicios(datos, sesion)
        siguiente = actualizar(carpeta, datos)
        print("✔ %s · %s%s · cambió: %s%s%s" % (
            fila["id"], ESTADOS_FILA[fila["estado"]][0], " · urgencia %s" % fila["urgencia"] if fila.get("urgencia")
            else "", ", ".join(cambia), " (lo anterior queda en el historial: `cumplimiento --id %s`)" % fila["id"]
            if len(previo) > 1 else "", " · tarea %s para hb-implement" % nueva if nueva else ""))
        pie(datos, siguiente)
        return
    if not args.tema:
        imprimir_matriz(datos)
        return
    tiendas = lista(args.tienda) if args.tienda else []
    malas = [t for t in tiendas if t not in TIENDAS]
    if malas:
        raise Fallo("--tienda lleva %s" % ", ".join(TIENDAS))
    fila = {"id": siguiente_id(datos["filas"], "C"), "tiendas": tiendas, "tema": args.tema,
            "elementos": lista(args.elemento), "estado": args.estado or "", "correccion": args.correccion,
            "urgencia": args.urgencia, "donde": args.donde, "nota": args.nota,
            "fuentes": ids_validos(args.fuentes, datos["fuentes"], "fuentes") if args.fuentes else [],
            "brechas": ids_validos(args.brechas, {b["id"] for b in datos["brechas"].values()}, "brechas")
            if args.brechas else [], "abogado": bool(args.abogado), "fecha": ahora(), "desde": origen()}
    validar_fila(fila, datos)
    if args.brechas:
        avisar_resueltas(datos, args.brechas)
    datos["filas"][fila["id"]] = fila
    tarea = tarea_de_fila(datos, fila)
    siguiente = actualizar(carpeta, datos)
    print("✔ %s · %s · %s: %s%s" % (fila["id"], TEMAS[fila["tema"]], ", ".join(fila["elementos"]) or "—",
                                    ESTADOS_FILA[fila["estado"]][0], " · tarea %s para hb-implement" % tarea
                                    if tarea else ""))
    pie(datos, siguiente)


def avisar_resueltas(datos, texto):
    abiertas = {b["id"] for b in brechas_abiertas(datos)}
    resueltas = [b for b in lista(texto.upper()) if b not in abiertas]
    if resueltas:
        print("⚠ %s ya %s resuelta%s: la detección no la ve y no hace falta cubrirla (si la citas, queda como "
              "historial)." % (
            ", ".join(resueltas), "está" if len(resueltas) == 1 else "están", "" if len(resueltas) == 1 else "s"))


def validar_fila(fila, datos):
    if fila["estado"] not in ESTADOS_FILA:
        raise Fallo("--estado lleva %s" % ", ".join(ESTADOS_FILA))
    if not fila["fuentes"]:
        raise Fallo("Cada fila cita su fuente (--fuentes S-…): la política, la ley o los términos con su fecha, o la "
                    "lectura del código")
    tipos = {datos["fuentes"][f]["tipo"] for f in fila["fuentes"]}
    if fila["tema"] != "tecnico" and fila["estado"] != "no-aplica" and "oficial" not in tipos:
        raise Fallo("La fila de %s cita al menos una fuente oficial (la política de la tienda, la ley o los términos "
                    "del tercero, con su fecha): las de %s no lo son" % (TEMAS[fila["tema"]], ", ".join(fila["fuentes"])))
    if fila["estado"] in ("riesgo", "bloqueante") and len((fila.get("correccion") or "").strip()) < 10:
        raise Fallo("Un %s lleva --correccion: qué hacer para cumplir" % fila["estado"])
    if fila["estado"] == "bloqueante" and not fila.get("urgencia"):
        raise Fallo("Un bloqueante lleva --urgencia (%s)" % ", ".join(URGENCIAS))
    if fila["estado"] == "riesgo" and not fila.get("urgencia"):
        fila["urgencia"] = "media"
    if fila["estado"] in ("riesgo", "bloqueante") and not fila.get("donde"):
        raise Fallo("Un %s lleva --donde: dónde se corrige (%s)" % (fila["estado"], ", ".join(DONDE)))


def verificar_tarea(datos, tarea):
    """Lo que la detección todavía ve de lo que pidió la tarea: mejoras V-… y brechas B-… abiertas."""
    quedan = [v["id"] for v in datos.get("visibilidad", {}).values()
              if (v.get("decision") or {}).get("tarea") == tarea["id"] and v.get("abierta")]
    abiertas = {b["id"] for b in brechas_abiertas(datos)}
    for fila in datos["filas"].values():
        if fila.get("tarea") == tarea["id"]:
            quedan += [b for b in fila.get("brechas", []) if b in abiertas]
    return quedan


def motivo_valido(datos, texto):
    """El motivo de una tarea: la fila C-…, la brecha B-…, la mejora V-… o el hallazgo H-… que la pide (si empieza
    con un ID, el ID tiene que existir) o, si no viene de ninguno, el pedido en palabras."""
    motivo = (texto or "").strip()
    m = re.match(r"^([CBVHcbvh])-(\d+)\b", motivo)
    if m:
        ident = "%s-%s" % (m.group(1).upper(), m.group(2))
        universo = {"C": datos["filas"], "B": datos["brechas"], "V": datos.get("visibilidad", {}),
                    "H": datos["hallazgos"]}[ident[0]]
        if ident not in {x.get("id") for x in universo.values()}:
            raise Fallo("No existe %s: el motivo de una tarea es la fila C-…, la brecha B-…, la mejora V-… o el "
                        "hallazgo H-… que la pide" % ident)
        return ident + motivo[len(m.group(0)):]
    if len(motivo) < 5:
        raise Fallo("--motivo lleva el ID que pide la tarea (C-…, B-…, V-… o H-…) o, si no viene de ninguno, el "
                    "pedido en palabras")
    return motivo


def cmd_tarea(args):
    proyecto, carpeta, datos = abrir(args)
    aviso = ""
    if args.hecha or args.no_aplicada:
        ident = (args.hecha or args.no_aplicada).upper()
        tarea = datos["tareas"].get(ident)
        if not tarea:
            raise Fallo("No existe la tarea %s" % ident)
        if args.no_aplicada:
            if len((args.nota or "").strip()) < 5:
                raise Fallo("--no-aplicada lleva --nota con el motivo: queda para el dueño o para otra pasada")
            tarea.update(no_aplicada=args.nota.strip(), fecha_no_aplicada=ahora())
            mensaje = "%s queda sin aplicar: %s" % (ident, args.nota.strip())
        else:
            tarea.update(hecha=ahora(), nota=args.nota or "")
            tarea.pop("no_aplicada", None)
            mensaje = "%s hecha" % ident
            if proyecto.is_dir() and datos.get("deteccion"):
                antes = {s_["id"] for s_ in datos["deteccion"].get("sdks", []) if s_["publicada"]}
                permisos_antes = {p_["corto"] for p_ in datos["deteccion"].get("permisos", []) if p_["publicada"]}
                redetectar(proyecto, carpeta, datos)  # verificar: la detección ya no ve el problema
                quedan = verificar_tarea(datos, tarea)
                tarea["verificacion"] = {"fecha": ahora(), "quedan": quedan}
                aviso = ("⚠ La detección todavía ve %s: revisa el cambio o explica en la nota por qué queda así." %
                         ", ".join(quedan)) if quedan else "✔ Verificada: la detección ya no ve lo que pidió la tarea."
                nuevos = [s_["nombre"] for s_ in datos["deteccion"].get("sdks", []) if s_["publicada"] and
                          s_["id"] not in antes] + [p_["corto"] for p_ in datos["deteccion"].get("permisos", [])
                                                     if p_["publicada"] and p_["corto"] not in permisos_antes]
                if nuevos:
                    tarea["verificacion"]["nuevos"] = nuevos
                    aviso += ("\n⚠ La tarea agregó %s a la versión publicada: revisa la declaración de datos, la "
                              "política y la matriz (`cumplimiento --comparar`) antes de publicar." % ", ".join(nuevos))
    elif args.id:
        ident = args.id.upper()
        tarea = datos["tareas"].get(ident)
        if not tarea:
            raise Fallo("No existe la tarea %s" % ident)
        cambios = []
        for clave in ("texto", "motivo"):
            valor = getattr(args, clave)
            if valor and clave == "motivo":
                valor = motivo_valido(datos, valor)
            if valor:
                tarea.setdefault("historial", []).append({"campo": clave, "antes": tarea.get(clave), "fecha": ahora()})
                tarea[clave] = valor.strip()
                cambios.append(clave)
        if args.urgencia_nueva:
            tarea["urgencia"] = args.urgencia_nueva
            cambios.append("urgencia")
        if args.asumida_en:
            archivos = lista(args.asumida_en)
            faltan = [a for a in archivos if not (carpeta / a).is_file()]
            if faltan:
                raise Fallo("--asumida-en lleva archivos de la carpeta del lanzamiento (legal/…, ficha/…): no existen "
                            "%s" % ", ".join(faltan))
            tarea["asumida_en"] = sorted(set(tarea.get("asumida_en", []) + archivos))
            cambios.append("asumida en %s" % ", ".join(tarea["asumida_en"]))
        if not cambios:
            raise Fallo("Con --id, lleva lo que cambia: --texto, --motivo, --urgencia o --asumida-en <archivos>")
        mensaje = "%s · %s" % (ident, ", ".join(cambios))
    else:
        if not args.texto or not args.motivo:
            raise Fallo("Una tarea lleva --texto (qué cambiar en el código) y --motivo (la fila C-…, la brecha B-…, "
                        "la mejora V-… o el hallazgo H-… que la pide)")
        ident = crear_tarea(datos, args.texto, motivo_valido(datos, args.motivo), args.urgencia_nueva or "media",
                            args.bloquea)
        mensaje = "%s · %s" % (ident, args.texto)
    siguiente = actualizar(carpeta, datos)
    print("✔ %s · %s" % (mensaje, carpeta / "tareas.md"))
    if aviso:
        print(aviso)
    pie(datos, siguiente)


def imprimir_visibilidad(datos):
    registro = sorted(datos.get("visibilidad", {}).values(), key=lambda v: int(v["id"][2:]))
    abiertas = [v for v in registro if v.get("abierta")]
    if not abiertas:
        print("Sin mejoras de visibilidad pendientes según la detección.")
    for v in abiertas:
        decision = v.get("decision") or {}
        print("%s · %s · %s · %s: %s → %s%s" % (
            v["id"], v["prioridad"], TIENDAS.get(v.get("tienda"), "todas"), TEMAS_VISIBILIDAD[v["tema"]], v["texto"],
            v["propuesta"], " [%s]" % " ".join(x for x in (DECISIONES_V[decision["tipo"]], decision.get("tarea") or
                                                           decision.get("motivo") or decision.get("nota")) if x)
            if decision else " [sin decidir]"))
    hechas = [v["id"] for v in registro if v.get("verificada")]
    if hechas:
        print("Hechas y verificadas por la detección: %s" % ", ".join(hechas))


def cmd_visibilidad(args):
    proyecto, carpeta, datos = abrir(args)
    if not datos.get("deteccion"):
        raise Fallo("Primero `detectar`: la visibilidad se calcula desde el proyecto")
    actualizar_visibilidad(datos)
    if args.nueva:
        if not args.tema or args.tema not in TEMAS_VISIBILIDAD or not args.prioridad or not args.propuesta:
            raise Fallo("Una mejora nueva lleva --nueva \"<qué falta>\", --tema (%s), --prioridad (%s) y --propuesta "
                        "(qué hacer)" % (", ".join(TEMAS_VISIBILIDAD), ", ".join(PRIORIDADES)))
        if args.tienda and args.tienda not in TIENDAS:
            raise Fallo("--tienda lleva %s" % ", ".join(TIENDAS))
        registro = datos["visibilidad"]
        numero_ = max([int(v["id"][2:]) for v in registro.values()] or [0]) + 1
        clave = "manual:%d" % numero_
        registro[clave] = {"id": "V-%d" % numero_, "tienda": args.tienda, "tema": args.tema,
                           "prioridad": args.prioridad, "texto": args.nueva.strip(), "propuesta": args.propuesta.strip(),
                           "donde": "ficha", "abierta": True, "manual": True, "fecha": ahora(), "desde": origen()}
        if args.fuentes:
            registro[clave]["fuentes"] = ids_validos(args.fuentes, datos["fuentes"], "fuentes")
        if not any((args.tarea, args.ficha, args.consola, args.descartar)):
            actualizar(carpeta, datos)
            print("✔ %s · %s · %s: %s (decídela con `visibilidad --id %s …`)" % (
                registro[clave]["id"], args.prioridad, TEMAS_VISIBILIDAD[args.tema], args.nueva.strip(),
                registro[clave]["id"]))
            return
        print("✔ %s · %s · %s: %s" % (registro[clave]["id"], args.prioridad, TEMAS_VISIBILIDAD[args.tema],
                                       args.nueva.strip()))
        args.id, args.propuesta = registro[clave]["id"], None  # y se decide en la misma llamada
    if not args.id:
        actualizar(carpeta, datos)
        imprimir_visibilidad(datos)
        return
    item = next((v for v in datos["visibilidad"].values() if v["id"] == args.id.upper()), None)
    if not item:
        raise Fallo("No existe la mejora %s" % args.id)
    if args.propuesta and not any((args.tarea, args.ficha, args.consola, args.descartar)):
        item.setdefault("historial", []).append({"propuesta": item.get("propuesta"), "fecha": ahora()})
        item["propuesta"] = args.propuesta.strip()
        item["propuesta_corregida"] = True
        actualizar(carpeta, datos)
        print("✔ %s · propuesta corregida (la anterior queda en el historial)" % item["id"])
        return
    if not item.get("abierta"):
        raise Fallo("%s ya no aparece en la detección: está hecha" % item["id"])
    elegidas = [x for x in (args.tarea, args.ficha, args.consola, args.descartar) if x]
    if len(elegidas) != 1:
        raise Fallo("Una decisión por mejora: --tarea, --ficha, --consola o --descartar \"<motivo>\"")
    if args.tarea:
        previa = (item.get("decision") or {}).get("tarea")
        ident = previa if previa in datos["tareas"] and not datos["tareas"][previa].get("hecha") and not \
            datos["tareas"][previa].get("no_aplicada") else crear_tarea(
            datos, args.texto or item["propuesta"], "%s · %s" % (item["id"], TEMAS_VISIBILIDAD[item["tema"]]),
            URGENCIA_DE[item["prioridad"]], False)
        decision = {"tipo": "tarea", "tarea": ident}
    elif args.descartar:
        if len(args.descartar.strip()) < 10:
            raise Fallo("--descartar lleva el motivo: por qué esta mejora no aplica a esta app")
        decision = {"tipo": "descartada", "motivo": args.descartar.strip()}
    else:
        decision = {"tipo": "ficha" if args.ficha else "consola", "nota": args.nota or ""}
    decision["fecha"] = ahora()
    if args.fuentes:
        decision["fuentes"] = ids_validos(args.fuentes, datos["fuentes"], "fuentes")
    item["decision"] = decision
    for sesion in ("1a", "2"):
        invalidar_juicios(datos, sesion)
    siguiente = actualizar(carpeta, datos)
    print("✔ %s · %s%s" % (item["id"], DECISIONES_V[decision["tipo"]], " (%s)" % decision["tarea"]
                           if decision["tipo"] == "tarea" else ""))
    pie(datos, siguiente)


def cmd_ficha(args):
    proyecto, carpeta, datos = abrir(args)
    resultado = revisar_fichas(carpeta, datos)
    if not resultado:
        raise Fallo("El encargo no tiene idiomas ni tiendas: `encargo --idiomas … --tiendas …`")
    errores = 0
    for (tienda, idioma), problemas in sorted(resultado.items()):
        if args.idioma and idioma != args.idioma:
            continue
        ruta = carpeta / "ficha" / ("%s.md" % idioma)
        campos = leer_ficha(ruta).get(tienda, {}) if ruta.is_file() else {}
        print("%s · %s" % (TIENDAS[tienda], idioma))
        for campo, nombre, limite in CAMPOS_FICHA[tienda]:
            if campo in campos:
                print("  %s: %d/%d" % (nombre, largo(campo, campos[campo]), limite))
        for nivel, texto in problemas:
            errores += nivel == "error"
            print("  %s %s" % ("✖" if nivel == "error" else "⚠", texto))
        if not problemas:
            print("  ✔ dentro de los límites y sin problemas de política")
    if errores:
        raise SystemExit(1)


# ---------------------------------------------------------------------------------------------------------------
# Métricas, umbrales y la medición

FORMATOS_FECHA = ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d", "%b %d, %Y", "%d %b %Y", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y",
                  "%Y-%m")


def fecha_csv(texto):
    texto = str(texto).strip()
    for formato in FORMATOS_FECHA:
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue
    return None


def numero_csv(texto, tasa=False):
    texto = str(texto).strip().replace("\u00a0", "").replace(" ", "")
    if texto in ("", "-", "—", "N/A", "n/a"):
        return None
    porcentaje = texto.endswith("%")
    texto = texto.rstrip("%").lstrip("$€£")
    if "," in texto and "." in texto:
        texto = texto.replace(",", "") if texto.rfind(".") > texto.rfind(",") else texto.replace(".", "").replace(",",
                                                                                                                   ".")
    elif "," in texto:
        texto = texto.replace(",", "") if re.match(r"^-?\d{1,3}(,\d{3})+$", texto) else texto.replace(",", ".")
    try:
        valor = float(texto)
    except ValueError:
        return None
    return valor / 100 if porcentaje or (tasa and valor > 1) else valor


def valor_de(metrica, valor):
    """El valor de una métrica como se lee: una tasa en porcentaje (0,0109 → 1,09 %), lo demás como número."""
    if valor is None or not es_tasa(metrica):
        return numero(valor)
    return "%s %%" % numero(valor * 100)


def es_tasa(metrica):
    """Las métricas que se promedian son tasas (35 → 0,35), salvo la posición media en Google (8,3 es 8,3)."""
    return METRICAS[metrica][1] == "promedio" and metrica != "posicion"


def leer_csv_metricas(ruta):
    """{métrica: {fecha: valor}} y las columnas reconocidas, de un CSV de Play Console, App Store Connect u otro."""
    crudo = Path(ruta).read_bytes()
    if crudo[:2] in (b"\xff\xfe", b"\xfe\xff"):
        texto = crudo.decode("utf-16")
    else:
        texto = crudo.decode("utf-8-sig", errors="replace")
    muestra = texto[:4096]
    separador = max((",", ";", "\t"), key=muestra.count)
    filas = [f for f in csv.reader(io.StringIO(texto), delimiter=separador) if any(c.strip() for c in f)]
    if not filas:
        raise Fallo("%s está vacío" % ruta)
    cabecera = [normal(c) for c in filas[0]]
    columna_fecha = next((i for i, c in enumerate(cabecera) if c in ("date", "fecha", "dia", "day", "periodo",
                                                                     "period", "month", "mes")), None)
    if columna_fecha is None:
        raise Fallo("%s no tiene una columna de fecha (Date o Fecha)" % ruta)
    columnas, usadas = {}, set()
    for exacto in (True, False):
        for metrica, (_, _, alias) in METRICAS.items():
            if metrica in columnas:
                continue
            for nombre in alias:
                indice = next((i for i, c in enumerate(cabecera) if i not in usadas and i != columna_fecha and (
                    c == nombre if exacto else nombre in c)), None)
                if indice is not None:
                    columnas[metrica] = indice
                    usadas.add(indice)
                    break
    if not columnas:
        raise Fallo("%s no tiene ninguna columna conocida. Reconoce: %s" % (ruta, ", ".join(
            METRICAS[m][0] for m in METRICAS)))
    series = {m: {} for m in columnas}
    conteo = {m: {} for m in columnas}
    for fila in filas[1:]:
        if columna_fecha >= len(fila):
            continue
        fecha = fecha_csv(fila[columna_fecha])
        if not fecha:
            continue
        for metrica, indice in columnas.items():
            if indice >= len(fila):
                continue
            valor = numero_csv(fila[indice], tasa=es_tasa(metrica))
            if valor is None:
                continue
            clave = fecha.isoformat()
            series[metrica][clave] = series[metrica].get(clave, 0.0) + valor
            conteo[metrica][clave] = conteo[metrica].get(clave, 0) + 1
    for metrica in series:  # varias filas del mismo día (por país o por versión): las notas y las tasas se promedian
        if metrica == "nota" or METRICAS[metrica][1] == "promedio":
            for clave in series[metrica]:
                series[metrica][clave] /= conteo[metrica][clave]
    return series, {m: filas[0][i] for m, i in columnas.items()}


def cargar_valor(datos, metrica, valor, fecha, origen_, fuente, carga=None):
    datos["metricas"]["series"].setdefault(metrica, {})[fecha] = {"valor": valor, "origen": origen_,
                                                                  "fuente": fuente, "carga": carga}


def agregado(datos, metrica, desde, hasta):
    """(valor, días con dato, orígenes) de una métrica en el período, según cómo se agrega."""
    serie = datos["metricas"]["series"].get(metrica) or {}
    puntos = sorted((f, d) for f, d in serie.items() if desde.isoformat() <= f <= hasta.isoformat())
    if not puntos:
        return None, 0, []
    valores = [d["valor"] for _, d in puntos]
    forma = METRICAS[metrica][1]
    valor = sum(valores) if forma == "suma" else valores[-1] if forma == "ultimo" else sum(valores) / len(valores)
    return valor, len(puntos), sorted({d["origen"] for _, d in puntos})


def cmd_metricas(args):
    proyecto, carpeta, datos = abrir(args)
    if args.csv:
        ruta = Path(args.csv).expanduser()
        if not ruta.is_file():
            raise Fallo("No existe %s" % ruta)
        series, columnas = leer_csv_metricas(ruta)
        carga = "D-%d" % (len(datos["metricas"]["cargas"]) + 1)
        for metrica, serie in series.items():
            for fecha, valor in serie.items():
                cargar_valor(datos, metrica, valor, fecha, args.origen or "csv", None, carga)
        datos["metricas"]["cargas"].append({"id": carga, "archivo": ruta.name, "fecha": ahora(),
                                            "columnas": columnas, "dias": sorted({f for s in series.values()
                                                                                  for f in s})[:1] + sorted(
                                                {f for s in series.values() for f in s})[-1:]})
        actualizar(carpeta, datos)
        print("✔ %s · %s: %s" % (carga, ruta.name, "; ".join("%s ← «%s» (%d días)" % (
            METRICAS[m][0], columnas[m], len(series[m])) for m in series)))
        return
    if args.metrica and args.linea_base:
        raise Fallo("--linea-base no lleva --metrica: guarda la línea base de todo lo cargado")
    if args.metrica:
        if args.metrica not in METRICAS:
            raise Fallo("--metrica lleva %s" % ", ".join(METRICAS))
        if args.valor is None:
            raise Fallo("--metrica lleva --valor")
        if args.origen in (None, "csv", "api"):
            raise Fallo("Un dato suelto va con --origen ficha (la ficha pública) o manual (lo da el dueño)")
        if args.origen == "ficha" and not args.fuente:
            raise Fallo("Un dato de la ficha pública cita su fuente (--fuente S-…, la ficha registrada con `tienda`)")
        fecha = fecha_csv(args.fecha) if args.fecha else hoy()
        if not fecha:
            raise Fallo("--fecha va como AAAA-MM-DD")
        valor = numero_csv(args.valor, tasa=es_tasa(args.metrica))
        if valor is None:
            raise Fallo("--valor no es un número: %s" % args.valor)
        cargar_valor(datos, args.metrica, valor, fecha.isoformat(), args.origen, args.fuente)
        actualizar(carpeta, datos)
        print("✔ %s = %s (%s, %s)" % (METRICAS[args.metrica][0], valor_de(args.metrica, valor), fecha.isoformat(),
                                      ORIGENES_DATO[args.origen]))
        return
    dias = args.dias or int(datos["encargo"].get("dias_medicion") or DIAS_MEDICION)
    series = datos["metricas"]["series"]
    if not series:
        print("%sSin métricas cargadas. Con acceso a la consola: `metricas --csv <archivo>`; sin acceso, lo que muestra "
              "la ficha pública: `metricas --metrica nota --valor 4.3 --origen ficha --fuente S-…`." % (
            "No hay nada que guardar como línea base: " if args.linea_base else ""))
        return
    ultima = max(fecha_de(f) for s in series.values() for f in s)
    desde = ultima - timedelta(days=dias - 1)
    print("%s de los %d días hasta el %s:" % ("Línea base" if args.linea_base else "Métricas", dias, ultima))
    for metrica in METRICAS:
        if metrica in series:
            valor, n, origenes = agregado(datos, metrica, desde, ultima)
            print("  %s: %s (%s, %s, %s)" % (METRICAS[metrica][0], valor_de(metrica, valor), METRICAS[metrica][1],
                                            plural(n, "día"), ", ".join(ORIGENES_DATO[o] for o in origenes) or "—"))
    if args.linea_base:
        datos["metricas"]["linea_base"] = {"fecha": ahora(), "desde": desde.isoformat(), "hasta": ultima.isoformat(),
                                           "valores": {m: agregado(datos, m, desde, ultima)[0] for m in series}}
        actualizar(carpeta, datos)
        print("✔ Línea base guardada: los umbrales con --origen linea-base parten de estos valores.")


def cmd_umbral(args):
    proyecto, carpeta, datos = abrir(args)
    if args.quitar:
        if args.quitar.upper() not in datos["umbrales"]:
            raise Fallo("No existe el umbral %s" % args.quitar)
        datos["umbrales"][args.quitar.upper()]["quitado"] = ahora()
        siguiente = actualizar(carpeta, datos)
        print("✔ %s quitado (queda en el historial)" % args.quitar.upper())
        pie(datos, siguiente)
        return
    if args.metrica not in METRICAS:
        raise Fallo("--metrica lleva %s" % ", ".join(METRICAS))
    if (args.minimo is None) == (args.maximo is None):
        raise Fallo("Un umbral lleva --minimo o --maximo (uno de los dos)")
    if not args.origen or len((args.texto or "").strip()) < 5:
        raise Fallo("Un umbral lleva --origen (%s) y --texto (de dónde sale el valor)" % ", ".join(ORIGENES_UMBRAL))
    tasa = es_tasa(args.metrica)
    minimo = numero_csv(args.minimo, tasa) if args.minimo is not None else None
    maximo = numero_csv(args.maximo, tasa) if args.maximo is not None else None
    if (args.minimo is not None and minimo is None) or (args.maximo is not None and maximo is None):
        raise Fallo("El valor del umbral no es un número")
    ident = siguiente_id(datos["umbrales"], "U")
    datos["umbrales"][ident] = {"id": ident, "metrica": args.metrica, "minimo": minimo, "maximo": maximo,
                                "origen": args.origen, "texto": args.texto.strip(), "dias": args.dias,
                                "fecha": ahora()}
    siguiente = actualizar(carpeta, datos)
    print("✔ %s · %s %s %s (%s)" % (ident, METRICAS[args.metrica][0], "≥" if minimo is not None else "≤",
                                    valor_de(args.metrica, minimo if minimo is not None else maximo),
                                    ORIGENES_UMBRAL[args.origen]))
    pie(datos, siguiente)


def umbrales_vigentes(datos):
    return [u for u in datos["umbrales"].values() if not u.get("quitado")]


def bloque(texto, nombre, contenido):
    """Reemplaza (o agrega al final) el bloque entre <!-- hb-launch:nombre --> y <!-- /hb-launch:nombre -->."""
    abre, cierra = "<!-- hb-launch:%s -->" % nombre, "<!-- /hb-launch:%s -->" % nombre
    nuevo = "%s\n%s\n%s" % (abre, contenido.rstrip(), cierra)
    if abre in texto and cierra in texto:
        return texto[:texto.index(abre)] + nuevo + texto[texto.index(cierra) + len(cierra):]
    return texto.rstrip() + "\n\n" + nuevo + "\n"


def cmd_medir(args):
    proyecto, carpeta, datos = abrir(args)
    if not cumplido(datos, "0"):
        raise Fallo("Antes va la sesión 0 (el encargo).")
    actual = medicion_actual(datos)
    if actual and actual.get("cerrada") and not decision_vigente(datos, 3, actual["id"]):
        raise Fallo("La medición %s está cerrada y espera la decisión de la puerta 3: decídela antes de medir de nuevo."
                    % actual["fecha"][:10])
    umbrales = umbrales_vigentes(datos)
    if not umbrales:
        raise Fallo("No hay umbrales: la sesión 1c los registra con `umbral` (del PRD, del encargo, de la línea base "
                    "o como supuesto).")
    reusar = actual if actual and not actual.get("cerrada") else None
    hasta = fecha_csv(args.hasta) if args.hasta else hoy()
    if not hasta:
        raise Fallo("--hasta va como AAAA-MM-DD")
    filas = []
    base = sum(len(m["filas"]) for m in datos["mediciones"] if m is not reusar)
    for numero_, umbral in enumerate(umbrales, base + 1):
        dias = args.dias or umbral.get("dias") or int(datos["encargo"].get("dias_medicion") or DIAS_MEDICION)
        desde = hasta - timedelta(days=dias - 1)
        valor, n, origenes = agregado(datos, umbral["metrica"], desde, hasta)
        if n == 0:
            estado = "sin-dato"
        else:
            cumple = (umbral["minimo"] is None or valor >= umbral["minimo"]) and (
                umbral["maximo"] is None or valor <= umbral["maximo"])
            estado = "cumple" if cumple else "incumple"
        filas.append({"id": "M-%d" % numero_, "umbral": umbral["id"], "metrica": umbral["metrica"], "valor": valor,
                      "dias_con_dato": n, "desde": desde.isoformat(), "hasta": hasta.isoformat(),
                      "origenes": origenes, "estado": estado})
    if reusar:
        reusar.update(filas=filas, recalculada=ahora())
        medicion = reusar
    else:
        fecha = hoy().isoformat()
        repetidas = [m for m in datos["mediciones"] if m["fecha"][:10] == fecha]
        sufijo = "" if not repetidas else "-%d" % (len(repetidas) + 1)
        medicion = {"id": "4-%s%s" % (fecha, sufijo), "fecha": ahora(), "archivo": "4-medicion-%s%s.md" % (
            fecha, sufijo), "filas": filas}
        datos["mediciones"].append(medicion)
    datos["sesiones"]["4"] = {"medicion": medicion["id"]}
    ruta = carpeta / medicion["archivo"]
    texto = leer_texto(ruta) if ruta.is_file() else plantilla("4-medicion.md", {"fecha": medicion["fecha"][:10]})
    tabla = ["| ID | Umbral | Métrica | Valor | Umbral | Días con dato | Origen | Estado |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for fila in filas:
        umbral = datos["umbrales"][fila["umbral"]]
        tabla.append("| %s | %s | %s | %s | %s %s | %d | %s | %s |" % (
            fila["id"], umbral["id"], METRICAS[fila["metrica"]][0], valor_de(fila["metrica"], fila["valor"]),
            "≥" if umbral["minimo"] is not None else "≤", valor_de(fila["metrica"], umbral["minimo"] if umbral[
                "minimo"] is not None else umbral["maximo"]),
            fila["dias_con_dato"], ", ".join(ORIGENES_DATO[o] for o in fila["origenes"]) or "—",
            {"cumple": "✔ cumple", "incumple": "✖ incumple", "sin-dato": "sin dato"}[fila["estado"]]))
    escribir(ruta, bloque(texto, "medicion", "\n".join(tabla)))
    siguiente = actualizar(carpeta, datos)
    print("✔ Medición %s: %s" % (medicion["id"], ", ".join("%s %s" % (f["id"], f["estado"]) for f in filas)))
    print("· %s" % ruta)
    pie(datos, siguiente, avanza=True)


# ---------------------------------------------------------------------------------------------------------------
# Cerrar, revisar, juzgar y decidir

def plantillas_de_sesion(carpeta, datos):
    """Copia las plantillas de las sesiones disponibles que todavía no tienen su archivo."""
    nombres = {"1a": "1-ficha.md", "1b": "1-cumplimiento.md", "1c": "1-medicion.md", "1d": "2-plan.md"}
    for sesion, nombre in nombres.items():
        if sesion not in omitidas(datos):
            copiar_plantilla(carpeta, nombre, nombre, {"nombre": (datos.get("deteccion") or {}).get("nombre") or ""})
    if "2" in omitidas(datos) or not disponible(datos, "2"):
        return
    for relativa, _, nombre, _ in documentos_esperados(datos):
        if relativa.startswith("ficha/"):
            ruta = carpeta / relativa
            if not ruta.exists():
                escribir(ruta, ficha_inicial(datos, relativa[6:-3]))
        else:
            idioma = relativa[len("legal/") + len(nombre) - 2:-3] if relativa.startswith("legal/") else ""
            ingles = nombre[:-3] + ".en.md"  # los documentos en inglés parten de su plantilla en inglés
            if base_idioma(idioma) == "en" and (PLANTILLAS / ingles).is_file():
                nombre = ingles
            copiar_plantilla(carpeta, nombre, relativa, {"nombre": (datos.get("deteccion") or {}).get("nombre") or "",
                                                         "idioma": idioma})


def ficha_inicial(datos, idioma):
    """ficha/<idioma>.md con una sección por tienda; los textos que ya hay en el repo (fastlane) se copian."""
    recursos = (datos.get("deteccion") or {}).get("recursos_tienda") or {}
    lineas = ["# Ficha · %s" % idioma, "",
              "> Los textos van tal cual se pegan en la consola. `lanzamiento.py ficha` comprueba los límites y las "
              "políticas de metadatos.", ""]
    for tienda in tiendas_de(datos):
        lineas += ["## %s" % TIENDAS[tienda], ""]
        actuales = (recursos.get(tienda) or {}).get(idioma) or {}
        for campo, nombre, limite in CAMPOS_FICHA[tienda]:
            unidad = "bytes" if campo == "palabras-clave" else "caracteres"
            vacio = "<por completar: hasta %d %s>" % (limite, unidad) if campo in OBLIGATORIOS_FICHA[tienda] else \
                "<!-- opcional: hasta %d %s; si no aplica, déjalo vacío -->" % (limite, unidad)
            lineas += ["### %s" % nombre, "", actuales.get(campo) or vacio, ""]
        lineas += ["### Palabras objetivo", "", "<por completar: las búsquedas que esta ficha quiere ganar, separadas "
                                                "por comas (no se pegan en la consola)>", ""]
        if tienda != "web":
            lineas += ["### Guion de capturas", "", "<por completar: cada captura con su pantalla y su texto>", ""]
    return "\n".join(lineas)


def cmd_cerrar(args):
    proyecto, carpeta, datos = abrir(args)
    sesion = args.sesion
    if sesion not in SESION:
        raise Fallo("No existe la sesión '%s'. Las que hay: %s" % (sesion, ", ".join(SESION)))
    if sesion in omitidas(datos):
        raise Fallo("La sesión %s no se hace en este punto de partida (%s)." % (sesion, PUNTOS[punto_de(datos)]))
    if sesion != "4" and not disponible(datos, sesion):
        raise Fallo("La sesión %s todavía no se puede cerrar: antes va %s." % (sesion, y_lista(
            p for p in DEPENDE[sesion] if not cumplido(datos, p))))
    if sesion != "4" and cerrada(datos, sesion):
        raise Fallo("La sesión %s ya está cerrada." % sesion)
    faltas = pendientes_sesion(carpeta, datos, sesion)
    if faltas:
        raise Fallo("La sesión %s no cierra todavía:\n  - %s" % (sesion, "\n  - ".join(faltas)))
    sesion_d = datos["sesiones"].setdefault(sesion, {})
    sesion_d["cerrada"] = ahora()
    if sesion_d.pop("correccion", None):
        sesion_d.setdefault("revision", {})["estado"] = "pendiente"
    if sesion == "4":
        medicion_actual(datos)["cerrada"] = ahora()
    invalidar_juicios(datos, sesion)
    plantillas_de_sesion(carpeta, datos)
    siguiente = actualizar(carpeta, datos)
    print("✔ Sesión %s · %s cerrada%s" % (sesion, SESION[sesion]["nombre"], "" if sesion in SIN_REVISION
                                          else ": la revisa el revisor"))
    pie(datos, siguiente, avanza=True)


def cmd_revision(args):
    proyecto, carpeta, datos = abrir(args)
    sesion = args.sesion
    if sesion not in SESION or sesion in SIN_REVISION:
        raise Fallo("Pasan por el revisor las sesiones %s." % ", ".join(s for s in ORDEN_SESIONES
                                                                        if s not in SIN_REVISION))
    if estado_revision(datos, sesion) != "pendiente":
        raise Fallo("La sesión %s no tiene una revisión pendiente (%s)." % (sesion, estado_revision(datos, sesion)))
    observaciones = (args.observaciones or "").strip()
    if args.resultado == "devuelta" and len(observaciones) < 10:
        raise Fallo("Una revisión devuelta lleva --observaciones: qué corregir, punto por punto")
    if args.resultado == "aprobada":
        problemas = []
        if sesion == "1b":
            problemas += ["falta la fila de %s · %s" % (TIENDAS[t], q) for t, _, _, q in temas_sin_fila(datos)]
            problemas += ["la brecha %s no tiene fila" % b["id"] for b in brechas_sin_fila(datos)]
        if sesion == "2":
            problemas += ["%s: %s" % p for p in problemas_documentos(carpeta, datos)]
        if problemas:
            raise Fallo("No se puede aprobar la sesión %s (devuélvela con esto):\n  - %s" % (
                sesion, "\n  - ".join(problemas)))
    sesion_d = datos["sesiones"].setdefault(sesion, {})
    revision = sesion_d.setdefault("revision", {"rondas": []})
    revision.setdefault("rondas", []).append({"fecha": ahora(), "desde": origen(), "resultado": args.resultado,
                                              "observaciones": observaciones})
    devueltas = sum(1 for r in revision["rondas"] if r["resultado"] == "devuelta")
    if args.resultado == "aprobada":
        revision["estado"] = "aprobada"
        mensaje = "aprobada"
    elif devueltas == 1:
        revision["estado"] = "devuelta"
        sesion_d.pop("cerrada", None)
        sesion_d["correccion"] = ahora()
        mensaje = "devuelta: el autor corrige una vez y vuelve a cerrar"
    else:
        revision["estado"] = "observada"
        mensaje = "devuelta por segunda vez: la sesión cierra igual y las observaciones pasan al juez"
    invalidar_juicios(datos, sesion)
    siguiente = actualizar(carpeta, datos)
    n = contar_observaciones(observaciones)
    print("✔ Revisión de la sesión %s · %s: %s (ronda %d%s)" % (
        sesion, SESION[sesion]["nombre"], mensaje, len(revision["rondas"]), ", %d %s" % (
            n, "observación guardada" if n == 1 else "observaciones guardadas") if observaciones else ""))
    pie(datos, siguiente, avanza=True)


def leer_rubrica(texto, puerta):
    rubrica = {}
    for parte in lista(texto):
        clave, _, valor = parte.partition("=")
        clave, valor = clave.strip().upper(), normal(valor)
        if valor not in VALORES_RUBRICA:
            raise Fallo("--rubrica: %s lleva cumple, reservas o no" % clave)
        rubrica[clave] = valor
    esperadas = claves_rubrica(puerta)
    faltan = [c for c in esperadas if c not in rubrica]
    sobran = [c for c in rubrica if c not in esperadas]
    if faltan or sobran:
        raise Fallo("--rubrica de la puerta %d lleva %s%s%s" % (puerta, ", ".join(esperadas), "; faltan: %s" % ", ".join(
            faltan) if faltan else "", "; no son de esta puerta: %s" % ", ".join(sobran) if sobran else ""))
    return rubrica


def validar_juicio(carpeta, datos, puerta, rubrica, veredicto, sesiones, metricas):
    problemas = []
    no_cumple = [c for c, v in rubrica.items() if v == "no"]
    reservas = [c for c, v in rubrica.items() if v == "reservas"]
    hechas = [s for p in range(1, puerta + 1) for s in ETAPA_PUERTA[p]]
    if rubrica["R4"] == "cumple" and observadas(datos, hechas):
        problemas.append("R4 «cumple» contradice las revisiones: %s cerró con observaciones sin resolver (va como "
                         "reservas)" % ", ".join(observadas(datos, hechas)))
    if veredicto not in VEREDICTOS[puerta]:
        problemas.append("en la puerta %d el veredicto es %s" % (puerta, ", ".join(VEREDICTOS[puerta])))
        return problemas  # las reglas de iterar y retirar leen la medición, que las puertas 1 y 2 no tienen
    if veredicto == "seguir":
        if no_cumple:
            problemas.append("seguir pide la rúbrica cumplida, aunque sea con reservas: %s no cumple" % y_lista(
                no_cumple))
        if puerta == 1 and (temas_sin_fila(datos) or brechas_sin_fila(datos)):
            problemas.append("seguir pide la matriz completa: faltan filas de temas o de brechas (`cumplimiento`)")
        if puerta == 1 and "1a" not in omitidas(datos) and visibilidad_sin_decidir(datos):
            problemas.append("seguir pide cada mejora de visibilidad alta o media decidida: %s (`visibilidad`)" %
                             ", ".join(v["id"] for v in visibilidad_sin_decidir(datos)))
        if puerta == 2 and not checklist_completo(carpeta, datos):
            problemas.append("seguir pide el checklist automático completo (`checklist`): si faltan tareas de código, "
                             "pausa hasta que hb-implement las haga; si faltan textos o documentos, recicla la 2")
        if puerta == 3:
            incumplidas = [f["id"] for f in medicion_actual(datos)["filas"] if f["estado"] == "incumple"]
            if incumplidas:
                problemas.append("seguir con umbrales incumplidos (%s) no se sigue de la medición: itera o, con su "
                                 "evidencia, retira" % ", ".join(incumplidas))
    if veredicto == "reciclar":
        if not sesiones:
            problemas.append("reciclar lleva --sesion: las de esta etapa que se reabren (%s)" % ", ".join(
                s for s in ETAPA_PUERTA[puerta] if s not in omitidas(datos)))
        ajenas = [s for s in sesiones if s not in ETAPA_PUERTA[puerta] or s in omitidas(datos)]
        if ajenas:
            problemas.append("solo se reciclan sesiones de esta etapa: %s no" % y_lista(ajenas))
        repetidas = [s for s in sesiones if s in reciclajes(datos, puerta)]
        if repetidas:
            problemas.append("%s ya se recicló en esta puerta: ahora se decide con lo que hay" % y_lista(repetidas))
        if not no_cumple and not reservas:
            problemas.append("reciclar pide algún criterio con reservas o sin cumplir")
    elif sesiones:
        problemas.append("--sesion va solo con reciclar")
    if veredicto == "pausar" and not no_cumple and not reservas and (puerta != 2 or checklist_completo(carpeta, datos)):
        problemas.append("pausar es para lo que no se puede completar ahora: con la rúbrica cumplida, el veredicto es "
                         "seguir")
    if veredicto == "iterar":
        incumplidas = [f for f in medicion_actual(datos)["filas"] if f["estado"] == "incumple"]
        if not incumplidas and not no_cumple and not reservas:
            problemas.append("iterar pide un umbral incumplido o un criterio con reservas: con todo cumplido, el "
                             "veredicto es seguir")
    if veredicto == "retirar":
        filas = {f["id"]: f for f in medicion_actual(datos)["filas"]}
        if not metricas:
            problemas.append("retirar lleva --metricas con los M-… incumplidos que lo sostienen: la falta de datos "
                             "nunca es motivo")
        for ident in metricas:
            fila = filas.get(ident)
            if not fila:
                problemas.append("%s no es de la medición actual" % ident)
            elif fila["estado"] != "incumple":
                problemas.append("%s está %s: solo un umbral incumplido sostiene un retiro" % (ident, fila["estado"]))
            elif datos["umbrales"][fila["umbral"]]["origen"] == "supuesto":
                problemas.append("%s mide contra un umbral supuesto (%s): un retiro pide un umbral del PRD, del encargo, "
                                 "de la línea base o del estándar" % (ident, fila["umbral"]))
    elif metricas:
        problemas.append("--metricas va solo con retirar")
    return problemas


def cmd_juicio(args):
    proyecto, carpeta, datos = abrir(args)
    puerta = args.puerta
    pendiente = puerta_pendiente(datos)
    if not pendiente or pendiente[0] != puerta:
        raise Fallo("La puerta %d no espera un juicio ahora%s." % (puerta, " (la que espera es la %d)" % pendiente[0]
                                                                   if pendiente else ""))
    if len((args.texto or "").strip()) < 20:
        raise Fallo("--texto lleva el fundamento: qué pesa, qué riesgos quedan y, si recicla o itera, qué hacer")
    rubrica = leer_rubrica(args.rubrica, puerta)
    sesiones = list(dict.fromkeys(s.strip() for v in args.sesion or [] for s in v.split(",") if s.strip()))
    metricas = [m.strip().upper() for m in lista(args.metricas)]
    problemas = validar_juicio(carpeta, datos, puerta, rubrica, args.veredicto, sesiones, metricas)
    if problemas:
        raise Fallo("El juicio de la puerta %d no se registra:\n  - %s" % (puerta, "\n  - ".join(problemas)))
    for previo in datos["juicios"]:
        if previo["puerta"] == puerta and previo.get("medicion") == pendiente[1]:
            previo["vigente"] = False
    juicio = {"puerta": puerta, "medicion": pendiente[1], "fecha": ahora(), "desde": origen(), "vigente": True,
              "rubrica": rubrica, "veredicto": args.veredicto, "sesiones": sesiones, "metricas": metricas,
              "texto": args.texto.strip(), "version": VERSION}
    datos["juicios"].append(juicio)
    siguiente = actualizar(carpeta, datos)
    print("✔ Juicio de la puerta %d · %s: %s" % (puerta, PUERTAS[puerta], texto_juicio(juicio)))
    pie(datos, siguiente, avanza=True)


def cmd_decidir(args):
    proyecto, carpeta, datos = abrir(args)
    puerta = args.puerta
    elegidas = [args.juez, args.seguir, bool(args.reciclar), args.pausar, args.iterar, args.retirar is not None,
                args.reabrir]
    if sum(1 for e in elegidas if e) != 1:
        raise Fallo("Elige una decisión: --juez, --seguir, --reciclar <sesión>, --pausar, --iterar, --retirar "
                    "\"<motivo>\" o --reabrir.")
    if args.reabrir:
        previa = next((d for d in reversed(datos["decisiones"]) if d["puerta"] == puerta and d.get("vigente")), None)
        if not previa:
            raise Fallo("La puerta %d no tiene ninguna decisión vigente que reabrir." % puerta)
        previa["vigente"] = False
        if puerta == 1:
            for posterior in datos["decisiones"]:
                if posterior["puerta"] == 2:
                    posterior["vigente"] = False
        for juicio in datos["juicios"]:
            if juicio["puerta"] == puerta and juicio.get("medicion") == previa.get("medicion") and previa[
                    "decision"] == "pausar":
                juicio["vigente"] = False  # una pausa se retoma con un juicio nuevo, con lo que cambió
        siguiente = actualizar(carpeta, datos)
        print("✔ Puerta %d reabierta." % puerta)
        if previa["decision"] == "pausar":
            print("· Si el juicio de la pausa dejó arreglos para una sesión, reábrela con ellos: `reabrir --sesion 2 "
                  "--motivo \"<lo que pidió el juez>\"`; si no, el juez juzga otra vez con lo que cambió.")
        pie(datos, siguiente, avanza=True)
        return
    actual = medicion_actual(datos)
    previa = decision_vigente(datos, 3, actual["id"]) if puerta == 3 and actual else None
    confirma = puerta == 3 and args.retirar is not None and previa and previa.get("a_confirmar")
    pendiente = puerta_pendiente(datos)
    if not confirma and (not pendiente or pendiente[0] != puerta):
        raise Fallo("La puerta %d no espera una decisión ahora." % puerta)
    medicion = pendiente[1] if pendiente else actual["id"]
    juicio = juicio_vigente(datos, puerta, medicion)
    if not juicio:
        raise Fallo("Falta el juicio de la puerta %d: nadie decide una puerta sin él." % puerta)
    if modo_autonomo(datos) and not args.juez and not confirma:
        raise Fallo("Modo autónomo: las puertas las decide el juez (`decidir --puerta %d --juez`). Para decidir el "
                    "dueño, primero `encargo --modo guiado`." % puerta)
    motivo_dueno = (args.motivo or "").strip()
    if args.juez:
        tomada, sesiones = juicio["veredicto"], list(juicio.get("sesiones") or [])
    else:
        sesiones = list(dict.fromkeys(s.strip() for v in args.reciclar or [] for s in v.split(",") if s.strip()))
        tomada = "seguir" if args.seguir else "reciclar" if sesiones else "pausar" if args.pausar else \
            "iterar" if args.iterar else "retirar"
        if tomada not in VEREDICTOS[puerta]:
            raise Fallo("En la puerta %d se decide %s." % (puerta, ", ".join(VEREDICTOS[puerta])))
        ajenas = [s for s in sesiones if s not in ETAPA_PUERTA[puerta] or s in omitidas(datos)]
        if ajenas:
            raise Fallo("--reciclar lleva sesiones de esta etapa: %s no." % y_lista(ajenas))
    contra = not args.juez and (tomada != juicio["veredicto"] or set(sesiones) != set(juicio.get("sesiones") or []))
    if contra and len(motivo_dueno) < 10:
        raise Fallo("El juez dice %s. Para decidir distinto, agrega --motivo \"<por qué>\" (al menos 10 caracteres)." %
                    texto_juicio(juicio).lower())
    if confirma:
        previa["vigente"] = False
    decision = {"puerta": puerta, "medicion": medicion, "fecha": ahora(), "desde": origen(), "vigente": True,
                "decision": tomada, "por": "juez" if args.juez else "dueño", "contra_juez": contra,
                "juicio": {k: juicio.get(k) for k in ("fecha", "veredicto", "sesiones", "metricas", "texto")},
                "version": VERSION}
    if motivo_dueno:
        decision["motivo_decision"] = motivo_dueno
    if tomada in ("pausar", "retirar", "iterar"):
        decision["motivo"] = (args.retirar or "").strip() or motivo_dueno or juicio["texto"]
    if tomada == "retirar" and args.juez and modo_autonomo(datos):
        decision["a_confirmar"] = True  # retirar una app publicada lo confirma el dueño
    for previa_ in datos["decisiones"]:
        if previa_["puerta"] == puerta and previa_.get("medicion") == medicion and previa_ is not decision:
            previa_["vigente"] = False
    datos["decisiones"].append(decision)
    reabiertas = []
    if tomada == "reciclar":
        # Se aplica al reabrir las sesiones: al cerrarlas de nuevo, la puerta espera un juicio nuevo
        decision.update(sesiones=sesiones, resolver=juicio["texto"], vigente=False)
        reabiertas = reabrir_sesiones(datos, sesiones)
    if tomada == "seguir" and puerta == 1:
        plantillas_de_sesion(carpeta, datos)
    siguiente = actualizar(carpeta, datos)
    print("✔ Puerta %d · %s: %s (decide %s%s)%s" % (
        puerta, PUERTAS[puerta], tomada + (" " + ", ".join(sesiones) if sesiones else ""),
        "el juez" if args.juez else "el dueño", ", contra el juez" if contra else "",
        " · a confirmar por el dueño" if decision.get("a_confirmar") else ""))
    if reabiertas:
        print("· Se reabren: %s" % ", ".join(reabiertas))
    escribir_reporte(carpeta, datos)
    pie(datos, siguiente, avanza=True)


def cmd_reabrir(args):
    proyecto, carpeta, datos = abrir(args)
    sesion = args.sesion
    if sesion not in SESION or sesion in ("0", "4"):
        raise Fallo("Se reabren las sesiones %s (la 0 se corrige con `encargo`; la 4, con `medir`)" % ", ".join(
            s for s in ORDEN_SESIONES if s not in ("0", "4")))
    if not cerrada(datos, sesion):
        raise Fallo("La sesión %s no está cerrada: corrígela en su propio paso" % sesion)
    motivo = (args.motivo or "").strip()
    if len(motivo) < 15:
        raise Fallo("--motivo lleva qué está mal y dónde (por ejemplo, «1-ficha.md dice que el botón abre la "
                    "plataforma; la lectura S-60 muestra que abre la página de TMDB»)")
    sesion_d = datos["sesiones"][sesion]
    sesion_d.pop("cerrada", None)
    sesion_d["correccion"] = ahora()
    revision = sesion_d.setdefault("revision", {"rondas": []})
    revision.setdefault("rondas", []).append({"fecha": ahora(), "desde": args.desde or origen(),
                                              "resultado": "reabierta", "observaciones": motivo})
    revision["estado"] = "devuelta"
    invalidar_juicios(datos, sesion)
    siguiente = actualizar(carpeta, datos)
    print("✔ Sesión %s · %s reabierta para corregir: %s" % (sesion, SESION[sesion]["nombre"], motivo))
    print("· Las demás sesiones quedan como están; el juez de su puerta vuelve a calificar.")
    pie(datos, siguiente, avanza=True)


def fuentes_citadas(carpeta, datos):
    """Los S-… que cita el registro (filas, visibilidad, umbrales, hallazgos) o cualquier entregable de la carpeta."""
    ids = {i for f in datos["filas"].values() for i in f["fuentes"]}
    ids |= {i for v in datos.get("visibilidad", {}).values() for i in (v.get("decision") or {}).get("fuentes", [])}
    ids |= {i for h in datos["hallazgos"].values() for i in h.get("fuentes", [])}
    textos = [u.get("texto", "") for u in umbrales_vigentes(datos)] + [u.get("fuente") or "" for u in
                                                                         umbrales_vigentes(datos)]
    textos += [f.get("nota") or "" for f in datos["filas"].values()] + [f.get("correccion") or "" for f in
                                                                         datos["filas"].values()]
    for ruta in sorted(carpeta.rglob("*.md")):
        if ruta.name not in ("estado.md", "proyecto.md", "tareas.md") and "fuentes" not in ruta.relative_to(
                carpeta).parts[:1]:
            textos.append(leer_texto(ruta))
    for texto in textos:
        ids |= {"S-%s" % n for n in re.findall(r"\bS-(\d+)\b", texto)}
    return {i for i in ids if i in datos["fuentes"]}


def sesiones_de_tarea(datos, tarea):
    """Las sesiones a las que toca una tarea: la que la pidió (por su motivo) y las que la describen."""
    sesiones = set()
    motivo = (tarea.get("motivo") or "").upper()
    if motivo.startswith(("C-", "B-")):
        sesiones.add("1b")
    elif motivo.startswith("V-"):
        sesiones.add("1a")
    elif motivo.startswith("H-"):
        hallazgo = datos["hallazgos"].get(motivo.split(" ")[0]) or {}
        sesiones.update(x for x in (hallazgo.get("sesion"), hallazgo.get("para")) if x)
    if tarea.get("asumida_en"):
        sesiones.add("2")
    if tarea.get("sesion"):
        sesiones.add(tarea["sesion"])
    return sesiones


def contar_observaciones(texto):
    """Cuántos puntos trae un texto de observaciones: la secuencia 1), 2), 3)… o a), b), c)… (solo la que sigue en
    orden, así un «(S-31)» o un «28)» del medio no cuentan); sin numerar, 1."""
    mejor = 1
    for patron, primero in ((r"(?:^|[\s(])(\d+)\)", 1), (r"(?:^|[\s(])([a-z])\)", "a")):
        marcas = re.findall(patron, texto or "")
        esperado, n = primero, 0
        for marca in marcas:
            actual = int(marca) if primero == 1 else marca
            if actual == esperado:
                n += 1
                esperado = esperado + 1 if primero == 1 else chr(ord(esperado) + 1)
        mejor = max(mejor, n)
    return mejor


def cmd_listar(args):
    proyecto, carpeta, datos = abrir(args)
    que = args.que

    def de_sesion(registro):
        return not args.sesion or registro.get("sesion") == args.sesion

    def vacio(filas, que_):
        if not filas and not args.json:
            print("(sin %s%s)" % (que_, " de la sesión %s" % args.sesion if args.sesion else ""))
        return not filas
    if que == "fuentes":
        ids = set(lista((args.ids or "").upper()))
        filas = [f for f in sorted(datos["fuentes"].values(), key=lambda x: int(x["id"][2:])) if de_sesion(f)
                 and (not ids or f["id"] in ids) and (not args.tipo or f["tipo"] == args.tipo)]
        if args.json:
            print(json.dumps(filas, ensure_ascii=False))
            return
        vacio(filas, "fuentes")
        for f in filas:
            print("%s · %s · %s%s · %s · %s%s%s" % (
                f["id"], f["sesion"], f["tipo"], " · %s" % (f.get("fecha") or f.get("vigencia")) if f.get("fecha") or
                f.get("vigencia") else "", f["titulo"], f["url"], " · %s" % f["resumen"] if f.get("resumen") else "",
                " · REEMPLAZADA por %s" % f["reemplazada_por"] if f.get("reemplazada_por") else ""))
    elif que == "hallazgos":
        filas = [h for h in sorted(datos["hallazgos"].values(), key=lambda x: int(x["id"][2:])) if de_sesion(h)
                 or (args.sesion and h.get("para") == args.sesion)]
        if args.json:
            print(json.dumps(filas, ensure_ascii=False))
            return
        vacio(filas, "hallazgos")
        for h in filas:
            print("%s · %s%s · %s · fuentes %s%s" % (h["id"], h["sesion"], " → %s" % h["para"] if h.get("para") else "",
                                                    h["texto"], ", ".join(h["fuentes"]), " · OBSOLETO: %s" %
                                                    h["obsoleto"] if h.get("obsoleto") else ""))
            for respuesta in h.get("respuestas") or []:
                print("  respuesta (%s): %s" % (respuesta["fecha"][:10], respuesta["texto"]))
    elif que == "tareas":
        filas = [t for t in sorted(datos["tareas"].values(), key=lambda x: int(x["id"][2:]))
                 if not args.sesion or args.sesion in sesiones_de_tarea(datos, t)]
        if args.json:
            print(json.dumps(filas, ensure_ascii=False))
            return
        vacio(filas, "tareas")
        for t in filas:
            print("%s · %s%s · %s · %s · motivo: %s%s" % (
                t["id"], t["urgencia"], " · bloquea" if t.get("bloquea") else "", "hecha" if t.get("hecha") else
                "sin aplicar: %s" % t["no_aplicada"] if t.get("no_aplicada") else "abierta", t["texto"],
                t.get("motivo") or "—", " · asumida en %s" % ", ".join(t["asumida_en"]) if t.get("asumida_en")
                else ""))
    elif que == "revisiones":
        sesiones = [args.sesion] if args.sesion else [s for s in ORDEN_SESIONES if s not in SIN_REVISION]
        salida = {s: {"estado": estado_revision(datos, s), "rondas": (sesion_datos(datos, s).get("revision") or {}).get(
            "rondas") or []} for s in sesiones if s in SESION}
        if args.json:
            print(json.dumps(salida, ensure_ascii=False))
            return
        for s, revision in salida.items():
            estado, rondas = revision["estado"], revision["rondas"]
            if estado == "abierta":
                estado = "sin cerrar"
            elif estado == "devuelta":
                estado = "reabierta para corregir lo de la ronda %d (devuelta)" % len(rondas)
            elif estado == "pendiente":
                estado = ("cerrada otra vez: espera la ronda %d" % (len(rondas) + 1) if rondas
                          else "cerrada: espera su primera revisión")
            print("%s · %s: %s" % (s, SESION[s]["nombre"], estado))
            for ronda in revision["rondas"]:
                print("  %s · %s%s" % (ronda["fecha"][:16], ronda["resultado"], ": %s" % ronda["observaciones"]
                                       if ronda.get("observaciones") else ""))
    elif que == "umbrales":
        vacio(umbrales_vigentes(datos), "umbrales")
        for u in umbrales_vigentes(datos):
            print("%s · %s %s %s · %s · %s" % (u["id"], METRICAS[u["metrica"]][0], "≥" if u["minimo"] is not None
                                               else "≤", valor_de(u["metrica"], u["minimo"] if u["minimo"] is not None
                                                                  else u["maximo"]), ORIGENES_UMBRAL[u["origen"]],
                                               u["texto"]))
    elif que == "supuestos":
        vacio(datos["supuestos"], "supuestos")
        for supuesto in datos["supuestos"]:
            print("%s = %s: %s" % (supuesto["clave"], supuesto["valor"], supuesto["motivo"]))
    elif que == "brechas":
        vacio([b for b in datos["brechas"].values() if b.get("abierta") or args.todas], "brechas abiertas")
        for b in sorted(datos["brechas"].values(), key=lambda x: int(x["id"][2:])):
            if b.get("abierta") or args.todas:
                print("%s · %s%s" % (b["id"], b["texto"], "" if b.get("abierta") else " (resuelta)"))
    elif que == "juez":
        puerta = args.puerta or (puerta_pendiente(datos) or (None,))[0]
        if puerta not in PUERTAS:
            raise Fallo("listar juez lleva --puerta 1, 2 o 3")
        e = datos["encargo"]
        print("Encargo: %s" % " · ".join("%s %s" % (n, v) for n, v in (
            ("tiendas", ", ".join(tiendas_de(datos))), ("países", e.get("paises")),
            ("idiomas", ", ".join(idiomas_de(datos))), ("modo", e.get("modo")), ("cuenta", e.get("cuenta")),
            ("persona", e.get("persona")), ("residencia", e.get("residencia")), ("objetivo", e.get("objetivo")),
            ("éxito", e.get("exito")), ("aplicar", e.get("aplicar") or "no")) if v))
        print("\nPuerta %d · %s · rúbrica:" % (puerta, PUERTAS[puerta]))
        for clave in claves_rubrica(puerta):
            print("  %s · %s" % (clave, texto_criterio(clave)))
        anteriores = [j for j in datos["juicios"] if j["puerta"] == puerta]
        if not anteriores:
            print("\nJuicios anteriores de esta puerta: ninguno")
        if anteriores:
            print("\nJuicios anteriores de esta puerta (comprueba que se resolvió lo que pidieron):")
            for j in anteriores:
                decidido = next((d for d in reversed(datos["decisiones"]) if d["puerta"] == puerta and (
                    d.get("juicio") or {}).get("fecha") == j.get("fecha")), None)
                print("  %s · %s%s%s: %s" % (j.get("fecha", "")[:16], texto_juicio(j), " (vigente)" if j.get("vigente")
                                             else "", " · decidido: %s" % decidido["decision"] if decidido else "",
                                             j["texto"]))
        print("\nRevisiones (con sus observaciones):")
        for s in ETAPA_PUERTA[puerta]:
            if s in SIN_REVISION or s in omitidas(datos):
                continue
            rondas = (sesion_datos(datos, s).get("revision") or {}).get("rondas") or []
            print("  %s · %s: %s" % (s, SESION[s]["nombre"], estado_revision(datos, s)))
            for ronda in rondas:
                print("    %s%s" % (ronda["resultado"], ": %s" % ronda["observaciones"] if ronda.get("observaciones")
                                    else ""))
        if puerta in (1, 2):
            print("\nMatriz de cumplimiento:")
            imprimir_matriz(datos)
            vigentes = [h for h in datos["hallazgos"].values() if not h.get("obsoleto")]
            if vigentes:
                print("\nHallazgos:")
                for h in sorted(vigentes, key=lambda x: int(x["id"][2:])):
                    print("  %s · %s%s · %s" % (h["id"], h["sesion"], " → %s" % h["para"] if h.get("para") else "",
                                               h["texto"]))
            print("\nVisibilidad:")
            imprimir_visibilidad(datos)
            print("\nTareas:")
            for t in sorted(datos["tareas"].values(), key=lambda x: int(x["id"][2:])):
                print("  %s · %s%s · %s · %s%s" % (t["id"], t["urgencia"], " · bloquea" if t.get("bloquea") else "",
                                                  "hecha" if t.get("hecha") else "abierta", t["texto"],
                                                  " · asumida en %s" % ", ".join(t["asumida_en"])
                                                  if t.get("asumida_en") else ""))
            citadas = sorted(fuentes_citadas(carpeta, datos), key=lambda x: int(x[2:]))
            oficiales = [datos["fuentes"][i] for i in citadas if i in datos["fuentes"] and datos["fuentes"][i]["tipo"]
                         in ("oficial", "terceros") and not datos["fuentes"][i].get("reemplazada_por")]
            if oficiales:
                print("\nFuentes oficiales citadas en el registro o en los entregables (una vigencia «vigente al …» "
                      "cuenta como su fecha):")
                for f in oficiales:
                    print("  %s · %s · %s · %s" % (f["id"], f.get("fecha") or f.get("vigencia") or "SIN FECHA",
                                                  f["titulo"], f.get("resumen", "")))
            notas = carpeta / "legal" / "notas.md"
            if puerta == 2 and notas.is_file():
                print("\nNotas de legal (%s):\n%s" % (notas, leer_texto(notas).strip()))
        if puerta == 2:
            print("\nChecklist:")
            for ident, texto, estado, _ in items_checklist(carpeta, datos):
                print("  %s %s · %s" % ({"ok": "✔", "falta": "✖", "manual": "◻"}[estado], ident, texto))
        if datos["supuestos"]:
            print("\nSupuestos sin confirmar: %s" % "; ".join("%s = %s (%s)" % (x["clave"], x["valor"], x["motivo"])
                                                              for x in datos["supuestos"]))


def cmd_checklist(args):
    proyecto, carpeta, datos = abrir(args)
    if not args.ver:
        actualizar(carpeta, datos)
    items = items_checklist(carpeta, datos)
    if not args.ver:
        escribir(carpeta / "3-checklist.md", texto_checklist(carpeta, datos))
    for ident, texto, estado, _ in items:
        print("%s %s · %s" % ({"ok": "✔", "falta": "✖", "manual": "◻"}[estado], ident, texto))
    if not args.ver:
        print("· %s" % (carpeta / "3-checklist.md"))
    if not args.ver and not checklist_completo(carpeta, datos):  # --ver solo lee: no es un error
        raise SystemExit(1)


def cmd_publicar(args):
    proyecto, carpeta, datos = abrir(args)
    if args.tienda not in tiendas_de(datos):
        raise Fallo("--tienda lleva una tienda del encargo: %s" % ", ".join(tiendas_de(datos)))
    if not cumplido(datos, "P2"):
        raise Fallo("Publicar pide la puerta 2 (listo para publicar) decidida en seguir.")
    fecha = fecha_csv(args.fecha) if args.fecha else hoy()
    if not fecha:
        raise Fallo("--fecha va como AAAA-MM-DD")
    version = args.version or huella(datos.get("deteccion")).get("version")
    datos["publicaciones"].append({"tienda": args.tienda, "pista": args.pista, "version": version,
                                   "fecha": fecha.isoformat(), "por": args.por, "registrada": ahora(),
                                   "huella": huella(datos.get("deteccion"))})
    siguiente = actualizar(carpeta, datos)
    print("✔ Publicada %s en %s, pista %s (%s)" % (version or "la versión", TIENDAS[args.tienda], args.pista,
                                                   fecha.isoformat()))
    pie(datos, siguiente, avanza=True)


def cmd_ciclo(args):
    proyecto, carpeta, datos = abrir(args)
    if not datos["publicaciones"] and not datos["mediciones"]:
        raise Fallo("Un ciclo nuevo empieza después de publicar o de medir: ahora sigue el ciclo actual.")
    datos.setdefault("ciclos", []).append({"cerrado": ahora(), "sesiones": datos["sesiones"],
                                           "juicios": [j for j in datos["juicios"] if j["puerta"] in (1, 2)],
                                           "decisiones": [d for d in datos["decisiones"] if d["puerta"] in (1, 2)]})
    datos["sesiones"] = {"0": datos["sesiones"].get("0") or {"cerrada": ahora()}}
    for registro in datos["juicios"] + datos["decisiones"]:
        if registro["puerta"] in (1, 2):
            registro["vigente"] = False
    datos["encargo"].pop("punto", None)
    datos["publicaciones_previas"] = len(datos["publicaciones"])
    actualizar_brechas(datos, carpeta)
    plantillas_de_sesion(carpeta, datos)
    siguiente = actualizar(carpeta, datos)
    print("✔ Ciclo nuevo · punto de partida: %s. La matriz, las fuentes, las tareas y las métricas se conservan." %
          PUNTOS[punto_de(datos)])
    pie(datos, siguiente, avanza=True)


def cmd_siguiente(args):
    if args.json:
        try:
            proyecto, carpeta = resolver(args)  # lee el registro: un error también sale como JSON
            print(json.dumps(siguiente_json(carpeta, proyecto), ensure_ascii=False))
        except Fallo as fallo:
            print(json.dumps({"formato": 1, "skill": VERSION, "tipo": "error", "quien": "usuario",
                              "requiere_persona": True, "motivo": str(fallo), "pasos": []}, ensure_ascii=False))
            raise SystemExit(1)
        return
    proyecto, carpeta = resolver(args)
    if not (carpeta / REGISTRO).is_file():
        print("No hay ningún lanzamiento en %s.\nSiguiente paso: `%s`." % (carpeta, orden(
            "detectar --proyecto %s" % shlex.quote(str(proyecto)), carpeta)))
        return
    with bloqueo(carpeta):
        datos = cargar(carpeta)
        print(actualizar(carpeta, datos))


def cmd_estado(args):
    proyecto, carpeta, datos = abrir(args)
    actualizar(carpeta, datos)
    print(leer_texto(carpeta / "estado.md"))


# ---------------------------------------------------------------------------------------------------------------
# El reporte HTML (un solo archivo, sin red)

ESTILO = """
:root{color-scheme:light dark;--fondo:#f4f3ef;--tarjeta:#fcfcfb;--borde:#dcdad3;--texto:#0b0b0b;--texto-2:#52514e;
--suave:#ecebe6;--serie:#2a78d6;--pista:#e3e1da;--bien:#0a7d0a;--bien-f:#e3f4e3;--aviso:#8a5a00;--aviso-f:#fdf1d6;
--mal:#b42b2b;--mal-f:#fbe5e5;--neutro:#52514e;--neutro-f:#ecebe6;--enlace:#1f5fae}
@media (prefers-color-scheme:dark){:root{--fondo:#121211;--tarjeta:#1a1a19;--borde:#383835;--texto:#f0efec;
--texto-2:#c3c2b7;--suave:#242422;--serie:#3987e5;--pista:#383835;--bien:#5fd35f;--bien-f:#16301a;--aviso:#fab219;
--aviso-f:#33280f;--mal:#f08080;--mal-f:#3a1a1a;--neutro:#c3c2b7;--neutro-f:#2a2a28;--enlace:#7fb2f0}}
*{box-sizing:border-box}
body{margin:0;background:var(--fondo);color:var(--texto);font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,
sans-serif}
main{max-width:980px;margin:0 auto;padding:24px 16px 48px;overflow-wrap:break-word}
h1{font-size:1.7rem;line-height:1.2;margin:0 0 4px}
h2{font-size:1.15rem;margin:0 0 12px}
p{margin:0 0 8px}
a{color:var(--enlace)}
.sub{color:var(--texto-2);margin:0 0 20px}
.tarjeta{background:var(--tarjeta);border:1px solid var(--borde);border-radius:12px;padding:18px 20px;margin:0 0 16px}
.cifras{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:14px}
.cifra{background:var(--suave);border-radius:10px;padding:10px 12px}
.cifra b{display:block;font-size:1.35rem;line-height:1.2}
.cifra span{color:var(--texto-2);font-size:.85rem}
.chip{display:inline-block;max-width:100%;border-radius:999px;padding:2px 10px;font-size:.85rem;font-weight:600;
white-space:normal;overflow-wrap:anywhere}
.bien{color:var(--bien);background:var(--bien-f)}.aviso{color:var(--aviso);background:var(--aviso-f)}
.mal{color:var(--mal);background:var(--mal-f)}.neutro{color:var(--neutro);background:var(--neutro-f)}
.nota{color:var(--texto-2);font-size:.9rem}
.tabla{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:.92rem}
th,td{text-align:left;padding:8px 10px;border-top:1px solid var(--borde);vertical-align:top}
th{color:var(--texto-2);font-weight:600;border-top:0}
code{font:13px ui-monospace,SFMono-Regular,Menlo,monospace;overflow-wrap:anywhere}
ul{margin:4px 0 8px;padding-left:20px}
details{margin-top:6px}
summary{cursor:pointer;color:var(--texto-2);font-size:.9rem}
.barra{display:block;width:100%;max-width:220px;height:10px}
.veredicto{border:2px solid var(--borde);border-left-width:12px;border-radius:12px;padding:18px 20px;margin:0 0 16px}
.veredicto.mal{border-color:var(--mal);background:var(--mal-f);color:var(--texto)}
.veredicto.aviso{border-color:var(--aviso);background:var(--aviso-f);color:var(--texto)}
.veredicto.bien{border-color:var(--bien);background:var(--bien-f);color:var(--texto)}
.veredicto.neutro{background:var(--suave);color:var(--texto)}
.veredicto .titulo{font-size:1.5rem;font-weight:800;line-height:1.2;margin:0 0 6px}
footer{color:var(--texto-2);font-size:.85rem;margin-top:24px}
@media (max-width:640px){h1{font-size:1.4rem}.tarjeta{padding:14px}}
"""


def chip(texto, tono):
    return '<span class="chip %s">%s</span>' % (tono, escape(texto))


def tarjeta(titulo, cuerpo):
    return '<section class="tarjeta"><h2>%s</h2>%s</section>' % (escape(titulo), cuerpo)


def tabla_html(cabeceras, filas):
    if not filas:
        return '<p class="nota">Nada por ahora.</p>'
    return '<div class="tabla"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (
        "".join("<th>%s</th>" % escape(c) for c in cabeceras),
        "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in fila) for fila in filas))


def barra(valor, maximo):
    ancho = 100.0 * min(valor, maximo) / maximo if maximo else 0
    color = "var(--mal)" if valor > maximo else "var(--serie)"
    return ('<svg class="barra" viewBox="0 0 100 10" preserveAspectRatio="none" role="img" aria-label="%d de %d">'
            '<rect width="100" height="10" rx="2" fill="var(--pista)"/><rect width="%.1f" height="10" rx="2" '
            'fill="%s"/></svg>' % (valor, maximo, ancho, color))


def estado_general(carpeta, datos):
    """(título, tono, explicación) del estado del lanzamiento para la cabecera del reporte."""
    decision = pausada(datos)
    if decision:
        return "Pausado", "neutro", decision.get("motivo") or ""
    actual = medicion_actual(datos)
    medido = actual and decision_vigente(datos, 3, actual["id"])
    if medido:
        tonos = {"seguir": "bien", "iterar": "aviso", "retirar": "mal"}
        return ("Medición: %s" % NOMBRE_VEREDICTO[medido["decision"]][0], tonos[medido["decision"]],
                medido.get("motivo") or medido["juicio"]["texto"])
    if datos["publicaciones"]:
        ultima = datos["publicaciones"][-1]
        return "Publicada", "bien", "%s en %s, pista %s, el %s" % (ultima.get("version") or "La versión",
                                                                    TIENDAS[ultima["tienda"]], ultima["pista"],
                                                                    ultima["fecha"])
    if cumplido(datos, "P2") and not puerta_omitida(datos, 2):
        return "Listo para publicar", "bien", "El checklist automático está completo y el juez aprobó la puerta 2."
    bloqueantes = filas_abiertas(datos, "bloqueante")
    if bloqueantes:
        return "Con bloqueantes", "mal", "%s antes de publicar: %s." % (
            plural(len(bloqueantes), "bloqueante"), ", ".join(f["id"] for f in bloqueantes))
    return "En curso", "neutro", " ".join(lineas_siguiente(carpeta, datos)[:1])


def html_reporte(carpeta, datos):
    d = datos.get("deteccion") or {}
    titulo, tono, explicacion = estado_general(carpeta, datos)
    partes = ['<h1>%s</h1><p class="sub">%s · %s · reporte del %s</p>' % (
        escape(d.get("nombre") or carpeta.parent.name), escape(PUNTOS[punto_de(datos)]),
        escape(", ".join(TIENDAS[t] for t in tiendas_de(datos)) or "sin tiendas"), escape(ahora()[:10])),
        '<div class="veredicto %s"><p class="titulo">%s</p><p>%s</p></div>' % (tono, escape(titulo),
                                                                              escape(llano(explicacion)))]
    cifras = (("Bloqueantes", len(filas_abiertas(datos, "bloqueante"))), ("Riesgos", len(filas_abiertas(datos,
                                                                                                         "riesgo"))),
              ("Brechas sin fila", len(brechas_sin_fila(datos))), ("Tareas abiertas", len(tareas_abiertas(datos))),
              ("Fuentes", len(datos["fuentes"])))
    partes.append(tarjeta("Resumen", '<div class="cifras">%s</div>' % "".join(
        '<div class="cifra"><b>%d</b><span>%s</span></div>' % (n, escape(t)) for t, n in cifras)))
    apps = [[escape(a["plataforma"]), "<code>%s</code>" % escape(a.get("id") or "—"), escape(a.get("version") or "—"),
             escape(", ".join(a.get("tipos_build") or []) or "—")] for a in d.get("apps") or []]
    sdks = [[escape(s["nombre"]), escape(CATEGORIAS_SDK.get(s["categoria"], s["categoria"])),
             chip("sí", "aviso" if s["categoria"] in DESARROLLO else "neutro") if s["publicada"] else chip(
                 "solo depuración", "bien"), escape(", ".join(DATOS[x][0] for x in s["datos"]) or "—")]
            for s in d.get("sdks") or []]
    servicios = "".join("<li><b>%s</b> · <a href=\"%s\" rel=\"noopener noreferrer\">términos</a>%s</li>" % (
        escape(s["nombre"]), escape(s["terminos"], quote=True), escape(" · atribución: %s" % s["atribucion"])
        if s["atribucion"] else "") for s in d.get("servicios") or [])
    partes.append(tarjeta("El proyecto", tabla_html(("Plataforma", "Id", "Versión", "Tipos de build"), apps) +
                          "<h2>SDKs</h2>" + tabla_html(("SDK", "Categoría", "En la versión publicada", "Datos"), sdks) +
                          ("<h2>Servicios de terceros</h2><ul>%s</ul>" % servicios if servicios else "")))
    filas = []
    for fila in sorted(datos["filas"].values(), key=lambda f: (["bloqueante", "riesgo", "cumple", "no-aplica"].index(
            fila_estado(f)), int(f["id"][2:]))):
        nombre, tono_ = ESTADOS_FILA[fila["estado"]]
        filas.append([escape(fila["id"]), escape(", ".join(TIENDAS[t] for t in fila["tiendas"]) or "todas"),
                      escape(TEMAS[fila["tema"]]), escape(", ".join(fila["elementos"]) or "—"), chip(nombre, tono_),
                      escape(fila.get("correccion") or "—") + (" " + chip("revisar con un abogado", "aviso")
                                                               if fila.get("abogado") else ""),
                      escape(", ".join(fila["fuentes"]))])
    partes.append(tarjeta("Cumplimiento", tabla_html(("ID", "Tiendas", "Tema", "Elemento", "Estado", "Corrección",
                                                      "Fuentes"), filas)))
    brechas = [[escape(b["id"]), escape(b["texto"]), chip("abierta", "aviso") if b.get("abierta") else chip(
        "resuelta", "bien")] for b in datos["brechas"].values()]
    partes.append(tarjeta("Brechas entre el código, la declaración y la política", tabla_html(
        ("ID", "Brecha", "Estado"), brechas)))
    mejoras = []
    for v in sorted(datos.get("visibilidad", {}).values(), key=lambda v: int(v["id"][2:])):
        decision = v.get("decision") or {}
        estado = chip("hecha", "bien") if v.get("verificada") else chip(
            DECISIONES_V[decision["tipo"]] + (" " + decision["tarea"] if decision.get("tarea") else ""),
            "neutro" if decision["tipo"] == "descartada" else "aviso") if decision else chip("sin decidir", "mal")
        mejoras.append([escape(v["id"]), escape(v["prioridad"]), escape(TEMAS_VISIBILIDAD[v["tema"]]),
                        escape(v["texto"]), escape(v["propuesta"]), estado])
    if mejoras:
        partes.append(tarjeta("Visibilidad (ASO y SEO)", tabla_html(
            ("ID", "Prioridad", "Tema", "Qué falta", "Propuesta", "Estado"), mejoras)))
    if disponible(datos, "2") and not puerta_omitida(datos, 2):
        fichas = []
        for (tienda, idioma), problemas in sorted(revisar_fichas(carpeta, datos).items()):
            ruta = carpeta / "ficha" / ("%s.md" % idioma)
            campos = leer_ficha(ruta).get(tienda, {}) if ruta.is_file() else {}
            for campo, nombre, limite in CAMPOS_FICHA[tienda]:
                if campo in campos:
                    fichas.append([escape("%s · %s" % (TIENDAS[tienda], idioma)), escape(nombre),
                                   "%s %d/%d" % (barra(largo(campo, campos[campo]), limite),
                                                 largo(campo, campos[campo]), limite)])
            for nivel, texto in problemas:
                fichas.append([escape("%s · %s" % (TIENDAS[tienda], idioma)), chip(nivel, "mal" if nivel == "error"
                                                                                   else "aviso"), escape(texto)])
        partes.append(tarjeta("Ficha", tabla_html(("Tienda e idioma", "Campo", "Largo"), fichas)))
        items = [[escape(i), chip({"ok": "listo", "falta": "falta", "manual": "lo hace el dueño"}[e],
                                  {"ok": "bien", "falta": "mal", "manual": "neutro"}[e]), escape(t)]
                 for i, t, e, _ in items_checklist(carpeta, datos)]
        partes.append(tarjeta("Checklist", tabla_html(("ID", "Estado", "Qué"), items)))
    tareas = [[escape(t["id"]), escape(t["texto"]), escape(t["urgencia"]), escape(t.get("motivo") or ""),
               chip("hecha", "bien") if t.get("hecha") else chip("abierta", "aviso")]
              for t in sorted(datos["tareas"].values(), key=lambda t: int(t["id"][2:]))]
    partes.append(tarjeta("Tareas para hb-implement", tabla_html(("ID", "Tarea", "Urgencia", "Motivo", "Estado"),
                                                                 tareas)))
    umbrales = [[escape(u["id"]), escape(METRICAS[u["metrica"]][0]), escape("%s %s" % (
        "≥" if u["minimo"] is not None else "≤", valor_de(u["metrica"], u["minimo"] if u["minimo"] is not None
                                                           else u["maximo"]))),
        escape(ORIGENES_UMBRAL[u["origen"]]), escape(u["texto"])] for u in umbrales_vigentes(datos)]
    medicion = medicion_actual(datos)
    medidas = [[escape(f["id"]), escape(METRICAS[f["metrica"]][0]), escape(numero(f["valor"])),
                chip({"cumple": "cumple", "incumple": "incumple", "sin-dato": "sin dato"}[f["estado"]],
                     {"cumple": "bien", "incumple": "mal", "sin-dato": "neutro"}[f["estado"]]),
                escape("%s a %s" % (f["desde"], f["hasta"]))] for f in (medicion or {}).get("filas", [])]
    partes.append(tarjeta("Medición", "<h2>Umbrales</h2>" + tabla_html(("ID", "Métrica", "Umbral", "Origen", "Por qué"),
                                                                       umbrales) +
                          ("<h2>Última medición (%s)</h2>" % escape(medicion["fecha"][:10]) + tabla_html(
                              ("ID", "Métrica", "Valor", "Estado", "Período"), medidas) if medicion else "")))
    juicios = [[escape("Puerta %d · %s" % (j["puerta"], PUERTAS[j["puerta"]])), escape(j["fecha"][:10]),
                chip(texto_juicio(j), NOMBRE_VEREDICTO[j["veredicto"]][1]), escape(j["texto"])]
               for j in datos["juicios"] if j.get("vigente")]
    partes.append(tarjeta("Puertas", tabla_html(("Puerta", "Fecha", "Juez", "Fundamento"), juicios)))
    if datos["supuestos"]:
        partes.append(tarjeta("Supuestos sin confirmar", "<ul>%s</ul>" % "".join(
            "<li><b>%s</b> = %s: %s</li>" % (escape(s["clave"]), escape(str(s["valor"])), escape(s["motivo"]))
            for s in datos["supuestos"])))
    partes.append(tarjeta("Glosario", "<details><summary>Qué significa cada término</summary><ul>%s</ul></details>" %
                          "".join("<li><b>%s:</b> %s</li>" % (escape(t), escape(x)) for t, x in GLOSARIO)))
    partes.append("<footer>Generado por hb-launch %s. La IA no reemplaza a un abogado: lo marcado para revisión legal "
                  "se revisa antes de publicar. Se regenera al decidir cada puerta; a mano, con "
                  "<code>lanzamiento.py reporte</code>.</footer>" % VERSION)
    return ("<!doctype html>\n<html lang=\"es\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
            "content=\"width=device-width, initial-scale=1\">\n<title>%s · lanzamiento</title>\n<style>%s</style>\n"
            "</head>\n<body>\n<main>\n%s\n</main>\n</body>\n</html>\n" % (
                escape(d.get("nombre") or carpeta.parent.name), ESTILO, "\n".join(partes)))


def fila_estado(fila):
    return fila["estado"] if fila["estado"] in ("bloqueante", "riesgo", "cumple", "no-aplica") else "cumple"


def llano(texto):
    texto = re.sub(r"\s*\(`[^`]*`\)", "", str(texto))
    return re.sub(r"`([^`]*)`", r"\1", texto)


GLOSARIO = (
    ("Punto de partida", "Primer lanzamiento, app publicada, versión nueva o medición: decide qué sesiones se hacen."),
    ("Brecha", "Algo que el código hace y la declaración de datos, la política de privacidad o la ficha no dicen (o al "
               "revés). Cada una queda cubierta por una fila de la matriz."),
    ("Matriz de cumplimiento", "Una fila por tema y tienda: cumple, riesgo (con su corrección) o bloqueante (con su "
                               "corrección y su urgencia), citando la política oficial con su fecha."),
    ("Bloqueante", "Lo que puede provocar el rechazo, la suspensión de la app o un reclamo legal: va primero."),
    ("Revisor", "Comprueba cada sesión: fuentes oficiales, nada inventado y coherencia entre el código, los formularios "
                "y los documentos."),
    ("Juez", "Califica cada puerta con una rúbrica y da un veredicto; en el modo autónomo, su veredicto se aplica."),
    ("Umbral", "El valor mínimo o máximo de una métrica que se compara después del lanzamiento. Sin dato no cuenta en "
               "contra."),
    ("Retirar", "Solo con umbrales incumplidos y su evidencia; retirar la app de la tienda lo hace el dueño."),
    ("Visibilidad", "Lo que ayuda a que la app se encuentre: el ASO en las tiendas (palabras, capturas, reseñas) y el "
                    "SEO en la web (indexación, títulos, datos estructurados). Cada mejora V-… se decide y `detectar` "
                    "comprueba que quedó hecha."),
)


def escribir_reporte(carpeta, datos):
    try:
        escribir(carpeta / REPORTE, html_reporte(carpeta, datos))
        print("· Reporte: %s" % (carpeta / REPORTE))
    except Exception as error:  # el reporte nunca deshace una decisión ya registrada
        print("⚠ No se pudo generar el reporte (%s: %s); `reporte` lo reintenta." % (type(error).__name__, error))


def cmd_reporte(args):
    proyecto, carpeta, datos = abrir(args)
    escribir(carpeta / REPORTE, html_reporte(carpeta, datos))
    print("✔ Reporte: %s" % (carpeta / REPORTE))
    print("Siguiente paso: ábrelo en el navegador (un solo archivo, sin red).")


# ---------------------------------------------------------------------------------------------------------------
# La línea de comandos

def parser():
    principal = argparse.ArgumentParser(prog="lanzamiento.py", description=__doc__.split("\n\n")[0],
                                        formatter_class=argparse.RawDescriptionHelpFormatter)
    principal.add_argument("--carpeta", dest="carpeta_global", help="también vale antes del comando")
    principal.add_argument("--proyecto", dest="proyecto_global", help="también vale antes del comando")
    subs = principal.add_subparsers(dest="comando", required=True)

    def comando(nombre, funcion, ayuda):
        sub = subs.add_parser(nombre, help=ayuda, description=ayuda)
        sub.add_argument("--carpeta", help="la carpeta del lanzamiento (por defecto, <proyecto>/launch o la línea "
                                           "`Carpeta:` de `## Lanzamiento` en AGENTS.md)")
        sub.add_argument("--proyecto", help="la raíz del proyecto de la app (por defecto, la raíz git de la carpeta "
                                            "actual)")
        sub.set_defaults(funcion=funcion)
        return sub

    comando("detectar", cmd_detectar, "Lee el proyecto (sin modificarlo) y escribe proyecto.md")

    sub = comando("encargo", cmd_encargo, "Registra el encargo del dueño (sesión 0)")
    sub.add_argument("--tiendas", help=", ".join(TIENDAS))
    sub.add_argument("--paises", help="códigos de país separados por comas, o «todos»")
    sub.add_argument("--idiomas", help="los idiomas de la ficha: es-419,en-US,…")
    sub.add_argument("--cuenta", choices=sorted(CUENTAS), help="la cuenta de desarrollador")
    sub.add_argument("--persona", choices=sorted(PERSONAS))
    sub.add_argument("--residencia", help="país de residencia del dueño")
    sub.add_argument("--objetivo", help="el objetivo de la app")
    sub.add_argument("--exito", help="qué cuenta como éxito")
    sub.add_argument("--documentos", help="dónde se publican los documentos legales (una URL o «sin definir»)")
    sub.add_argument("--contacto", help="el contacto público de la ficha (correo o web de soporte)")
    sub.add_argument("--metricas", choices=sorted(ACCESOS), help="el acceso a las métricas")
    sub.add_argument("--modo", choices=MODOS)
    sub.add_argument("--publica", choices=sorted(PUBLICA), help="quién publica")
    sub.add_argument("--comando-publicar", dest="comando_publicar", help="con --publica api: el comando que publica")
    sub.add_argument("--pista", choices=PISTAS, help="la pista donde publica la API (por defecto, interna)")
    sub.add_argument("--autoriza-api", dest="autoriza_api", choices=("si", "no"),
                     help="si la puerta 2 aprobada autoriza a publicar con la API")
    sub.add_argument("--versionar", choices=("si", "no"), help="si la carpeta del lanzamiento se versiona en git")
    sub.add_argument("--punto", choices=sorted(PUNTOS), help="corrige el punto de partida deducido")
    sub.add_argument("--aplicar", choices=("no", "tareas"), help="tareas: el orquestador manda cada tarea de código a "
                                                                 "hb-implement (sin commit) y la verifica con la "
                                                                 "detección; no: solo propone (por defecto)")
    sub.add_argument("--dias", type=int, help="días entre la publicación y la medición (por defecto %d)" %
                     DIAS_MEDICION)
    sub.add_argument("--modelos", help="nivel=modelo,…: alto, intermedio y economico")
    sub.add_argument("--supuestos", action="store_true", help="modo autónomo: completa lo que falta y lo deja como "
                                                              "supuesto")
    sub.add_argument("--fuente", help="S-…: de dónde salen los campos de este comando (por ejemplo, la ficha "
                                      "publicada)")

    sub = comando("tienda", cmd_tienda, "Registra la ficha publicada en una tienda (lo que muestra su página pública)")
    sub.add_argument("--tienda", required=True, help=", ".join(TIENDAS))
    sub.add_argument("--url")
    sub.add_argument("--titulo")
    sub.add_argument("--nota", help="la nota media que muestra la ficha")
    sub.add_argument("--resenas", help="cuántas valoraciones muestra")
    sub.add_argument("--descargas", help="las descargas que muestra (como «10 k+»)")
    sub.add_argument("--actualizada", help="la fecha de actualización que muestra")
    sub.add_argument("--version", help="la versión publicada, si la muestra")
    sub.add_argument("--privacidad", help="el enlace a la política de privacidad de la ficha")
    sub.add_argument("--descripcion-corta", dest="descripcion_corta", help="la descripción corta (o el subtítulo)")
    sub.add_argument("--descripcion", help="la descripción completa")
    sub.add_argument("--categoria")
    sub.add_argument("--clasificacion", help="la clasificación por edad que muestra")
    sub.add_argument("--web", help="la web del desarrollador")
    sub.add_argument("--correo", help="el correo de contacto que muestra")
    sub.add_argument("--novedades", help="el texto de «Novedades» de la última versión")
    sub.add_argument("--seguridad-datos", dest="seguridad_datos",
                     help="el resumen de la sección de seguridad de los datos (Google Play) o de la etiqueta de "
                          "privacidad (App Store), tal como la muestra")
    sub.add_argument("--idioma", help="el idioma de la página (es-419, en-US…): sus textos quedan por idioma")
    sub.add_argument("--html", help="la página de la ficha guardada con curl: lee sus datos estructurados (JSON-LD) "
                                    "y Open Graph; los campos que pases a mano mandan")
    sub.add_argument("--sin-privacidad", dest="sin_privacidad", action="store_true",
                     help="la ficha no enlaza ninguna política de privacidad")

    sub = comando("declaracion", cmd_declaracion, "Registra la declaración de datos publicada o la política publicada")
    sub.add_argument("--tienda", help=", ".join(TIENDAS_APP))
    sub.add_argument("--datos", help="categorías declaradas (%s) o «ninguno»" % ", ".join(DATOS))
    sub.add_argument("--comparte", help="categorías que declara compartir con terceros")
    sub.add_argument("--politica", help="el texto de la política publicada, guardado dentro de la carpeta")
    sub.add_argument("--fuente", help="S-…: la fuente de lo leído")

    sub = comando("fuente", cmd_fuente, "Registra una fuente (una política, una ley, unos términos, una búsqueda, una "
                                         "lectura del código), varias de un lote, o corrige una")
    sub.add_argument("--sesion", help=", ".join(SESION))
    sub.add_argument("--url", help="la dirección (http o https)")
    sub.add_argument("--archivo", help="con --tipo codigo: la ruta relativa a la raíz del proyecto[:línea]")
    sub.add_argument("--tipo", choices=sorted(TIPOS_FUENTE))
    sub.add_argument("--titulo")
    sub.add_argument("--fecha", help="AAAA, AAAA-MM o AAAA-MM-DD: la que dice la página (publicación o última "
                                     "actualización)")
    sub.add_argument("--vigencia", help="si la página no tiene fecha: «vigente al AAAA-MM-DD» (hoy)")
    sub.add_argument("--resumen", help="qué dice, en 3 líneas como máximo y con sus condiciones")
    sub.add_argument("--id", help="S-…: corrige esa fuente (--resumen, --titulo, --fecha, --vigencia, --url)")
    sub.add_argument("--reemplazada-por", dest="reemplazada_por", help="con --id: la fuente S-… que la reemplaza")
    sub.add_argument("--lote", help="un archivo JSON con una lista de fuentes (las mismas claves; sesion por defecto, "
                                    "la de --sesion)")

    sub = comando("hallazgo", cmd_hallazgo, "Registra un hallazgo con sus fuentes, o corrige uno")
    sub.add_argument("--sesion", help=", ".join(SESION))
    sub.add_argument("--texto")
    sub.add_argument("--fuentes", help="S-…,S-…")
    sub.add_argument("--para", help="la sesión que debe resolverlo (por ejemplo, 1d)")
    sub.add_argument("--id", help="H-…: corrige ese hallazgo (--texto, --fuentes, --para)")
    sub.add_argument("--obsoleto", metavar="MOTIVO", help="con --id: ya no vale, con su motivo")
    sub.add_argument("--respuesta", help="con --id: lo que otra sesión hizo con él (por ejemplo, «lo cubre C-14»); el "
                                         "hallazgo sigue vigente")

    sub = comando("cumplimiento", cmd_cumplimiento, "La matriz de cumplimiento: sin opciones la lista (con sus "
                                                    "fuentes); agrega o actualiza una fila, o compara el código con "
                                                    "la declaración y la política (--comparar)")
    sub.add_argument("--comparar", action="store_true", help="recalcula y muestra las brechas")
    sub.add_argument("--id", help="C-…: actualiza esa fila (cualquier campo; la nota nueva reemplaza a la anterior, "
                     "que queda en el historial) o, sin nada más, la muestra con sus fuentes")
    sub.add_argument("--tienda", help="una o varias tiendas (por defecto, todas las del encargo)")
    sub.add_argument("--tema", choices=sorted(TEMAS))
    sub.add_argument("--elemento", help="lo que revisa: un permiso, un SDK, un servicio (tmdb), …; varios con comas")
    sub.add_argument("--estado", choices=sorted(ESTADOS_FILA))
    sub.add_argument("--correccion", help="riesgo o bloqueante: qué hacer para cumplir")
    sub.add_argument("--urgencia", choices=URGENCIAS)
    sub.add_argument("--donde", choices=sorted(DONDE), help="dónde se corrige; codigo crea la tarea para hb-implement")
    sub.add_argument("--fuentes", help="S-…: la política, la ley o los términos (con su fecha)")
    sub.add_argument("--brechas", help="B-…: las brechas que cubre esta fila")
    sub.add_argument("--abogado", action="store_true", help="revisión de un abogado recomendada antes de publicar")
    sub.add_argument("--nota")

    sub = comando("tarea", cmd_tarea, "Registra una tarea de código para hb-implement, la corrige o la marca hecha")
    sub.add_argument("--texto")
    sub.add_argument("--motivo", help="la fila C-…, la brecha B-…, la mejora V-… o el hallazgo H-… que la pide (si "
                                           "empieza con un ID, tiene que existir) o, si no viene de ninguno, el pedido")
    sub.add_argument("--urgencia", dest="urgencia_nueva", choices=URGENCIAS, help="por defecto, media")
    sub.add_argument("--id", help="T-…: corrige esa tarea (--texto, --motivo, --urgencia, --asumida-en)")
    sub.add_argument("--asumida-en", dest="asumida_en", help="con --id: los entregables que ya describen lo que hace "
                                                             "la tarea (legal/privacidad-es-419.md,…): se publican "
                                                             "con la versión que la trae")
    sub.add_argument("--bloquea", action="store_true", help="bloquea la publicación")
    sub.add_argument("--hecha", help="T-…: la marca hecha y la verifica con una detección nueva")
    sub.add_argument("--no-aplicada", dest="no_aplicada", help="T-…: hb-implement no pudo aplicarla (con --nota)")
    sub.add_argument("--nota", help="con --hecha: qué cambió (el commit o el PR); con --no-aplicada: por qué")

    sub = comando("visibilidad", cmd_visibilidad, "Lista las mejoras de visibilidad (ASO y SEO), decide una o anota una "
                                                  "que la detección no ve")
    sub.add_argument("--id", help="V-…: la mejora que se decide")
    sub.add_argument("--nueva", metavar="QUÉ_FALTA", help="anota una mejora que la detección no ve (por ejemplo, en la "
                                                         "ficha publicada), con --tema, --prioridad y --propuesta")
    sub.add_argument("--tema", choices=sorted(TEMAS_VISIBILIDAD))
    sub.add_argument("--prioridad", choices=PRIORIDADES)
    sub.add_argument("--propuesta", help="con --nueva: qué hacer; con --id y nada más: corrige la propuesta")
    sub.add_argument("--tienda", help="con --nueva: %s (por defecto, todas)" % ", ".join(TIENDAS))
    sub.add_argument("--tarea", action="store_true", help="crea la tarea para hb-implement")
    sub.add_argument("--ficha", action="store_true", help="se resuelve en la ficha (sesión 2)")
    sub.add_argument("--consola", action="store_true", help="se resuelve en la consola de la tienda o en Search "
                                                            "Console")
    sub.add_argument("--descartar", metavar="MOTIVO", help="no aplica a esta app, con su motivo")
    sub.add_argument("--texto", help="con --tarea: el texto de la tarea (por defecto, la propuesta)")
    sub.add_argument("--fuentes", help="S-…: el estándar o la guía que la sostiene")
    sub.add_argument("--nota")

    sub = comando("ficha", cmd_ficha, "Comprueba los textos de ficha/<idioma>.md: límites y políticas de metadatos")
    sub.add_argument("--idioma")

    sub = comando("metricas", cmd_metricas, "Carga métricas (CSV o un dato suelto) o muestra la línea base")
    sub.add_argument("--csv", help="un CSV exportado de Play Console, App Store Connect u otra consola")
    sub.add_argument("--metrica", help=", ".join(METRICAS))
    sub.add_argument("--valor")
    sub.add_argument("--fecha", help="AAAA-MM-DD (por defecto, hoy)")
    sub.add_argument("--origen", choices=sorted(ORIGENES_DATO))
    sub.add_argument("--fuente", help="S-…: de dónde sale el dato suelto")
    sub.add_argument("--linea-base", dest="linea_base", action="store_true", help="guarda la línea base")
    sub.add_argument("--dias", type=int, help="el período en días (por defecto, el del encargo)")

    sub = comando("umbral", cmd_umbral, "Registra un umbral de una métrica (o lo quita)")
    sub.add_argument("--metrica", help=", ".join(METRICAS))
    sub.add_argument("--minimo", help="el valor mínimo: un número (100) o, en una tasa, un porcentaje (20%% o 0.2)")
    sub.add_argument("--maximo", help="el valor máximo, igual que --minimo (una tasa de cierres: 1.09%%)")
    sub.add_argument("--origen", choices=sorted(ORIGENES_UMBRAL))
    sub.add_argument("--texto", help="de dónde sale el valor; con --origen estandar, cita la fuente ya registrada "
                                     "(S-…)")
    sub.add_argument("--dias", type=int, help="el período que se mide (por defecto, el del encargo)")
    sub.add_argument("--quitar", help="U-…")

    sub = comando("medir", cmd_medir, "Compara las métricas con los umbrales y abre la sesión 4")
    sub.add_argument("--dias", type=int, help="el período (por defecto, el de cada umbral o el del encargo)")
    sub.add_argument("--hasta", help="AAAA-MM-DD: el último día del período (por defecto, hoy)")

    sub = comando("cerrar", cmd_cerrar, "Cierra una sesión si su entregable está completo")
    sub.add_argument("--sesion", required=True, help=", ".join(SESION))

    sub = comando("revision", cmd_revision, "Registra la revisión de una sesión cerrada (el revisor)")
    sub.add_argument("--sesion", required=True, help=", ".join(s for s in ORDEN_SESIONES if s not in SIN_REVISION))
    sub.add_argument("--resultado", required=True, choices=("aprobada", "devuelta"))
    sub.add_argument("--observaciones")

    sub = comando("juicio", cmd_juicio, "Registra el juicio de una puerta (el juez)")
    sub.add_argument("--puerta", required=True, type=int, choices=(1, 2, 3))
    sub.add_argument("--rubrica", required=True, help="R1=cumple,R2=reservas,…,P1-4=no")
    sub.add_argument("--veredicto", required=True, choices=sorted(NOMBRE_VEREDICTO))
    sub.add_argument("--sesion", nargs="+", metavar="SESIÓN", help="con reciclar: las sesiones a reabrir")
    sub.add_argument("--metricas", help="con retirar: los M-… incumplidos que lo sostienen")
    sub.add_argument("--texto", required=True, help="el fundamento")

    sub = comando("decidir", cmd_decidir, "Registra la decisión de una puerta (el dueño, o --juez)")
    sub.add_argument("--puerta", required=True, type=int, choices=(1, 2, 3))
    sub.add_argument("--juez", action="store_true", help="aplica el veredicto del juez")
    sub.add_argument("--seguir", action="store_true")
    sub.add_argument("--reciclar", metavar="SESIÓN", nargs="+")
    sub.add_argument("--pausar", action="store_true")
    sub.add_argument("--iterar", action="store_true")
    sub.add_argument("--retirar", metavar="MOTIVO")
    sub.add_argument("--reabrir", action="store_true", help="deshace la decisión vigente de la puerta")
    sub.add_argument("--motivo", help="por qué el dueño decide distinto del juez")

    sub = comando("checklist", cmd_checklist, "Escribe 3-checklist.md y dice si está listo para publicar")
    sub.add_argument("--ver", action="store_true", help="solo muestra el checklist, sin escribir nada")

    sub = comando("listar", cmd_listar, "Muestra lo registrado, sin cambiar nada (para revisores y jueces)")
    sub.add_argument("que", choices=("fuentes", "hallazgos", "tareas", "revisiones", "umbrales", "supuestos",
                                     "brechas", "juez"))
    sub.add_argument("--sesion", help="solo los de esa sesión (fuentes, hallazgos, tareas, revisiones)")
    sub.add_argument("--ids", help="con fuentes: solo esas (S-3,S-44)")
    sub.add_argument("--tipo", choices=sorted(TIPOS_FUENTE), help="con fuentes: solo las de ese tipo")
    sub.add_argument("--puerta", type=int, choices=(1, 2, 3), help="con juez: la puerta (por defecto, la pendiente)")
    sub.add_argument("--todas", action="store_true", help="con brechas: también las resueltas")
    sub.add_argument("--json", action="store_true", help="la lista en JSON (fuentes, hallazgos, tareas, revisiones)")

    sub = comando("reabrir", cmd_reabrir, "Reabre una sesión ya cerrada y aprobada para corregir un error que se "
                                          "descubrió después (solo esa sesión)")
    sub.add_argument("--sesion", required=True, help="1a, 1b, 1c, 1d o 2")
    sub.add_argument("--motivo", required=True, help="qué está mal, dónde y con qué fuente")
    sub.add_argument("--desde", help="quién lo pide (por ejemplo, «revisión de la 2»)")

    sub = comando("publicar", cmd_publicar, "Registra una publicación (la hace el dueño o la API autorizada)")
    sub.add_argument("--tienda", required=True)
    sub.add_argument("--pista", required=True, choices=PISTAS)
    sub.add_argument("--version")
    sub.add_argument("--fecha", help="AAAA-MM-DD (por defecto, hoy)")
    sub.add_argument("--por", choices=("dueno", "api"), default="dueno")

    comando("ciclo", cmd_ciclo, "Empieza un ciclo nuevo (una versión nueva o una pasada de la ficha) y conserva lo "
                                "aprendido")

    sub = comando("siguiente", cmd_siguiente, "El paso siguiente, con el texto para cada chat o subagente")
    sub.add_argument("--json", action="store_true", help="el paso en una línea de JSON (modo orquestado)")
    comando("estado", cmd_estado, "Resumen del lanzamiento y el paso siguiente")
    comando("reporte", cmd_reporte, "Genera reporte.html (un solo archivo, sin red)")
    return principal


def main(argv=None):
    args = parser().parse_args(argv)
    for clave in ("carpeta", "proyecto"):  # --carpeta y --proyecto valen antes o después del comando
        if getattr(args, clave, None) is None and getattr(args, clave + "_global", None):
            setattr(args, clave, getattr(args, clave + "_global"))
    try:
        if args.comando == "siguiente":
            args.funcion(args)
        else:
            proyecto, carpeta = resolver(args)
            with bloqueo(carpeta):
                args.funcion(args)
    except Fallo as fallo:
        print("✖ %s" % fallo, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
