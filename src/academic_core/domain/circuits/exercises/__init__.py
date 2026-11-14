# SPDX-License-Identifier: MIT
"""CI-13, primer trozo: ejercicios de circuitos y su corrección numérica (§15).

- `respuesta`: lector de la respuesta del alumno (§15.4.1.1: prefijos,
  unidades, ``×10^n``, ``E``, código RKM ``4k7`` y coma decimal).
- `tolerancias`: tolerancia por tipo de magnitud (§15.4.1.3) y su lectura.
- `mistakes`: catálogo de errores típicos (§15.4.5), datos con la causa.
- `ejercicio`: el subconjunto de ``circuits-exercise/1`` (Anexo B.2) que este
  trozo admite, validado al cargar y con su solución de referencia encadenada.
- `corrector`: corrección determinista por pasos con crédito parcial,
  arrastre de errores (§15.4.1.5), datos de respaldo (§5.6.1) y salida
  §15.4.5.

Fuera (no se pretende): generador y plantillas (§15.3), los
tipos de pregunta ``circuito``, ``grafica`` y demás (la ola 2 añadió, en `tipos`,
``expresion``, ``incertidumbre``, ``valores-normalizados`` y ``region-de-trabajo``;
la ola 3, en `circuito`, la red corregida por comportamiento de §15.4.3, sin
transitorio ni esquema como entrega; la ola 4, en `discretos` y `transferencia`,
``seleccion-metodo``, ``verdadero-falso-justificado`` y ``funcion-transferencia``) y la conexión con la
maestría (§15.6). El modelo de lenguaje nunca califica (§15.4).
"""

from academic_core.domain.circuits.exercises.corrector import (  # noqa: F401
    Correccion, PasoCorregido, corrige,
)
from academic_core.domain.circuits.exercises.ejercicio import (  # noqa: F401
    Ejercicio, EjercicioInvalido, Objetivo, carga,
)
