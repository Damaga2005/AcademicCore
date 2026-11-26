# SPDX-License-Identifier: MIT
"""CI-16 D10: código que **no es del producto** y solo usan las pruebas.

Aquí están los dos motores de ciclo límite con op-amp real (CI-AN-36 y CI-AN-37:
`ciclo_limite_opamp` y `ciclo_limite_real`). Usan numpy, que §19.3 (D10) solo admite como
oráculo opcional de prueba, y ningún módulo de la aplicación los importaba: por decisión del
usuario (2026-11-25) salen de `src/` y no entran en la rueda ni en el ejecutable. Sus pruebas
siguen igual; si un día la aplicación los necesita, hay que reescribirlos sin numpy.
"""
