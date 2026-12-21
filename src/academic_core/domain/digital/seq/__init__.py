# SPDX-License-Identifier: MIT
"""DL-8: lógica secuencial síncrona (DIGITAL_DESIGN_LAB.md §8).

Dominio puro, al lado del motor certificado (``domain/circuits`` no se toca):

- ``biestables``: tablas características y de excitación (D, T, JK, SR) y latches.
- ``fsm``: máquinas de Moore y Mealy, buena forma, simulación, minimización (particiones y
  tabla de implicación), equivalencia con contraejemplo mínimo, composición en serie.
- ``sintesis``: asignación de estados, ecuaciones de excitación por Quine-McCluskey y
  comprobación por simulación de las ecuaciones.
- ``circuito``: circuitos con registros descritos por ecuaciones; análisis circuito → FSM.
- ``bloques``: registros de desplazamiento, contadores, Johnson, anillo, LFSR.
- ``temporizacion``: periodo mínimo, setup/hold, entradas y salidas, desfase de reloj.
"""
