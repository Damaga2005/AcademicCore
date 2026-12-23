# SPDX-License-Identifier: MIT
"""El laboratorio de circuitos electrónicos.

Por ahora, **CI-0**: los cimientos de los que dependen todas las fases
siguientes. Cuatro piezas y ninguna calculadora todavía:

- :mod:`.contrato` — el contrato común de toda calculadora (§14.1): entrada
  con unidades y validación estricta, convención declarada, resultado con
  pasos y motivo, exactitud sin ``float``, segundo camino y rango de validez.
- :mod:`.invariantes` — las nueve invariantes físicas de §20.2, ejecutables
  y con la condición de *no comprobado* explícita.
- :mod:`.canonicos` — el banco de circuitos con solución conocida de §20.4,
  resuelto con un resolutor propio para que la referencia no dependa del
  código que se está probando.
- :mod:`.ecuaciones` — el catálogo de ecuaciones con unidades y validez
  (Anexo A): cada ley es un dato que se autovalida al arrancar (dimensión y
  valor en puntos de prueba); lo no evaluable lleva motivo y responsable.
- :mod:`.pasos`, :mod:`.perfil`, :mod:`.selector`, :mod:`.solver` —
  CI-1 (§4): tubería clasificar→verificar en DC (nodos, mallas
  fundamentales, MNA, serie/paralelo, superposición, Thevenin/Norton,
  Millman) con justificación de método, hipótesis y segundo camino.

La fase CI-R renombrará ``domain/circuits`` a ``domain/circuits``; este
paquete viaja con ella sin más cambios.
"""

from academic_core.domain.circuits.circuits import (
    bode, cableado, calc_ac, calc_analogico, calc_dc, calc_dispositivos, calc_opamp,
    calc_tiempo, calc_unidades, calculadoras, canonicos, contrato,
    convenciones_ac, convertidores_datos,
    dibujo, diagrama_bloques, ecuaciones, editor, etapas, examenes, fasores,
    filtros_certificado, grafo_simbolico,
    grafo_solver, grafo_transformado,
    invariantes, laplace, latex_pasos, limites_dispositivos,
    pasos, perfil, pll_sintesis, potencia_avanzada, reciprocidad, rf_dispersion,
    salidas, sc_no_ideal, schematic, selector, simulacion, sintesis, solver,
    spice, tramos, tramos_fet, transitorio, trazabilidad_metrologica,
)

__all__ = ["contrato", "invariantes", "canonicos", "ecuaciones", "pasos",
           "perfil", "selector", "solver", "tramos", "transitorio",
           "laplace", "fasores", "bode", "cableado", "sintesis", "examenes",
           "schematic", "spice", "simulacion", "calculadoras",
           "calc_dc", "calc_tiempo", "calc_opamp", "calc_ac",
           "calc_unidades", "calc_dispositivos", "calc_analogico",
           "editor", "dibujo", "diagrama_bloques", "salidas",
           "grafo_simbolico", "grafo_solver", "grafo_transformado"]
