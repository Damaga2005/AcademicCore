# SPDX-License-Identifier: MIT
"""DL-10: formatos de intercambio del laboratorio digital (sin Qt).

- :mod:`.pla`: PLA de Espresso (``.i``/``.o``/``.ilb``/``.ob``/``.type``, cubos), según
  espresso(5), versión 2.3.
- :mod:`.blif`: Berkeley Logic Interchange Format (``.model``, ``.names``, ``.latch``,
  ``.subckt``, ``.exdc``), según la especificación de Berkeley de 2005.
- :mod:`.tabla_csv`: tabla de verdad en CSV (la que escribe ``TruthTable.to_csv``).

Todo texto de entrada es no fiable: se valida con límites (tamaño, líneas, entradas,
cubos, profundidad de jerarquía) y, ante algo que no se entiende o no se admite, se falla
cerrado con un error que dice qué y dónde (nunca se adivina).
"""
