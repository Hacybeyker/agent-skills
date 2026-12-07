# Pantalla · {{nombre}}

> Describe el diseño objetivo, no el código actual: lo que hoy hace el código («Hoy el código…») va en el texto de la tarea.

## Objetivo

<por completar: qué viene a hacer el usuario y cómo se sabe que lo logró>

## Celular

<por completar: de arriba abajo, cada bloque con su componente como `componente: <slug>` (minúsculas, sin tildes y con guiones, por ejemplo `componente: boton-principal`; lo que sigue al slug no cuenta), a 375 px de ancho y sin desplazamiento horizontal>

## Tablet y escritorio

<por completar: qué cambia con más ancho (columnas, paneles, lo que pasa al costado) y el largo de línea del texto>

## Estados

<por completar: vacío, cargando y error de la pantalla entera>

## Contenido y jerarquía

<por completar: qué se lee primero, segundo y tercero, y por qué>

## Criterios de aceptación

<por completar: verificables en la auditoría, por ejemplo «la acción principal se ve sin desplazar a 375 px» o «el estado vacío ofrece la acción para empezar»>

## Tareas

Las registra `diseno.py tarea --texto "…" --pantalla {{nombre}}` y las muestra tareas.md: aquí no se copian los T-…. `cerrar --sesion 3` las busca en el registro. Lo que tiene su propia tarea de componente no se reimplementa en la de esta pantalla.
