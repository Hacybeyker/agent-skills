# 2 · Tokens · {{nombre}}

> Autor: diseñador de sistemas. Los tokens viven en `tokens/*.tokens.json` (DTCG 2025.10) y los temas en `tokens/design.resolver.json`. La traducción está en `tokens/generated/` y nunca se edita: se cambia el token y se vuelve a traducir.

## Origen

<por completar: la dirección elegida en la puerta 1, lo que vino de `tokens --semilla` y lo que cambió respecto de la dirección, con su motivo>

## Escalas

<por completar: la escala tipográfica (base, razón y los nombres de cada tamaño) y la de espaciado (base y los pasos que se usan), con la salida de `diseno.py escala`; si difiere de la dirección, el motivo>

## Claro y oscuro

<por completar: qué cambia en el tema oscuro y por qué (superficies, colores saturados, sombras), y que los dos tienen los mismos nombres>

## Pares de contraste

<por completar: los pares extra registrados con `tokens --par` (solo registra un par de tokens que ya existen, no crea tokens), con el componente que los usa. Las cifras de contraste las da `diseno.py tokens`: no las copies>

## Integración en el stack

<por completar: por cada stack del brief, el archivo generado, dónde va en el proyecto, cómo elige el tema la app y qué parte del código actual reemplaza, según el AGENTS.md del proyecto y su perfil hb-stack-* (sin perfil, el stack real). En Compose, el paquete (`--paquete`), la tabla token → rol de Material 3 en claro y en oscuro con TODOS los roles del `ColorScheme` (ninguno con el valor por defecto) y cómo se conectan la tipografía, el espaciado y las formas que el proyecto ya tiene. Cada archivo del proyecto que toca la integración va con su ruta relativa entre acentos graves (`ruta/Archivo.kt`): pasan a la tarea de integración. Y el contrato que usan las demás tareas: de dónde se leen los tokens y cómo se sabe si el movimiento está reducido en cada plataforma (la función o el valor que lo expone)>

## Pendientes

<por completar: lo que queda para la tarea de integración, o «ninguno». La sesión 3 no edita los tokens: un token que le falte va como hallazgo (`hallazgo --sesion-afectada 2`) y se agrega en `tokens/*.tokens.json` solo si la 2 se recicla o se reabre>
