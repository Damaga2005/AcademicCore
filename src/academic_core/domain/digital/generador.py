# SPDX-License-Identifier: MIT
"""DL-12 §15.4: generador **sembrado y reproducible** de ejercicios «circuito digital» con
solución conocida.

``generar(plantilla, semilla, nivel)`` devuelve un ejercicio ``digital-exercise/1``
(``ejercicios.cargar`` lo valida) con la clave ``solucion``. La misma terna (plantilla,
semilla, nivel) da siempre el mismo ejercicio (``random.Random`` con una semilla de texto,
determinista entre ejecuciones y plataformas).

Plantillas:

- ``reducir_sop`` / ``reducir_pos``: escribe la suma de productos (producto de sumas)
  **mínima** de una función dada por Σm (o ΠM) con indiferentes. Solución: el mínimo
  certificado de Quine-McCluskey y sus pasos.
- ``solo_nand`` / ``solo_nor``: dibuja la función solo con NAND (NOR) y como mucho tantas
  puertas como la síntesis desde el mínimo (``synth.sintetizar``). Solución: esa red.
- ``implementar``: dibuja la función con cualquier puerta, con como mucho las puertas de la
  realización a dos niveles del mínimo (NOT incluidas).

Dificultad (``nivel``): 1, tres variables; 2, cuatro variables; 3, cuatro variables con
indiferentes. Las funciones generadas dependen de todas sus variables y su mínimo tiene al
menos dos términos (si no, se sortea otra con el mismo generador).

**Comprobación al generar** (falla cerrado): la solución pasa por el corrector
(``ejercicios.corregir``) y tiene que salir ``correcto``; si no, el ejercicio no se entrega
(``ValidationError``). Así un ejercicio generado nunca tiene una solución que el propio
corrector rechace.

Lo que no hace: ejercicios secuenciales (contador módulo M, FSM: el corrector es
combinacional), más de una salida, ni adaptar la dificultad a los fallos del alumno.
"""

from __future__ import annotations

import random

from academic_core.domain.digital import ejercicios as E
from academic_core.domain.digital.boolean.canonical import (
    pi_texto,
    sigma_a_pi,
    sigma_texto,
)
from academic_core.domain.digital.boolean.expr import to_text
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.generador.implementar_solo_nand": "Implementar solo con NAND",
    "dd.generador.implementar_solo_nor": "Implementar solo con NOR",
    "dd.generador.implementar_pocas_puertas": "Implementar con pocas puertas",
    "dd.generador.no_ha_encontrado_funcion": "no se ha encontrado una función adecuada",
    "dd.generador.plantilla": "plantilla {plantilla}: {v}",
    "dd.generador.nivel_1_2_3": "nivel 1, 2 o 3",
    "dd.generador.semilla_entero_texto": "la semilla es un entero o un texto",
    "dd.generador.escribe_minimo_literales_igualdad": "Escribe {v} de {funcion} (mínimo en literales y, a igualdad, en "
                                                      "términos).",
    "dd.generador.solo_puertas_nand": "solo con puertas NAND",
    "dd.generador.solo_puertas_nor": "solo con puertas NOR",
    "dd.generador.puertas_quieras": "con las puertas que quieras",
    "dd.generador.dibuja_circuito_como_mucho": "Dibuja un circuito para {funcion}, {tipos} y como mucho {limite} "
                                               "puertas (las NOT cuentan). Llama a las entradas {v}.",
    "dd.generador.solucion_generada_no_pasa": "la solución generada no pasa el corrector ({mensaje})",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.generador.a.suma_productos_minima": "la suma de productos mínima",
    "dd.generador.a.producto_sumas_minimo": "el producto de sumas mínimo",
}
registrar(TEXTOS)

PLANTILLAS = {
    "reducir_sop": "Suma de productos mínima",
    "reducir_pos": "Producto de sumas mínimo",
    "solo_nand": _m("dd.generador.implementar_solo_nand"),
    "solo_nor": _m("dd.generador.implementar_solo_nor"),
    "implementar": _m("dd.generador.implementar_pocas_puertas"),
}
NIVELES = {1: (3, 0), 2: (4, 0), 3: (4, 3)}      # nivel → (variables, indiferentes como mucho)
_NOMBRES = "ABCD"
MAX_SORTEOS = 200


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_GENERATOR: {msg}"), msg)


def _sortear(rng: random.Random, n: int, max_dc: int):
    from academic_core.domain.digital.boolean.qm import quine_mccluskey
    filas = 1 << n
    for _ in range(MAX_SORTEOS):
        unos = sorted(rng.sample(range(filas), rng.randint(2, filas - 2)))
        resto = [f for f in range(filas) if f not in unos]
        dc = sorted(rng.sample(resto, rng.randint(1, min(max_dc, len(resto) - 1)))) \
            if max_dc else []
        q = quine_mccluskey(n, unos, dc, nombres=tuple(_NOMBRES[:n]))
        sol = q.minima
        usadas = {v for imp in sol.implicantes for v, _neg in imp.literales_de(
            tuple(_NOMBRES[:n]), "sop")}
        if q.certificado and len(sol.implicantes) >= 2 and len(usadas) == n:
            return tuple(unos), tuple(dc)
    raise _bad(_m("dd.generador.no_ha_encontrado_funcion"))   # pragma: no cover


def generar(plantilla: str, semilla, nivel: int = 1) -> dict:
    """Ejercicio ``digital-exercise/1`` con ``solucion`` (verificada con el corrector)."""
    from academic_core.domain.digital.boolean.qm import quine_mccluskey
    from academic_core.domain.digital.boolean.synth import sintetizar

    if plantilla not in PLANTILLAS:
        raise _bad(_m("dd.generador.plantilla", plantilla=_campo(plantilla, repr), v=_v(', '.join(PLANTILLAS))))
    if nivel not in NIVELES:
        raise _bad(_m("dd.generador.nivel_1_2_3"))
    if isinstance(semilla, bool) or not isinstance(semilla, (int, str)):
        raise _bad(_m("dd.generador.semilla_entero_texto"))
    rng = random.Random(f"digital-exercise/1|{plantilla}|{nivel}|{semilla}")
    n, max_dc = NIVELES[nivel]
    nombres = tuple(_NOMBRES[:n])
    unos, dc = _sortear(rng, n, max_dc)
    funcion = f"F({', '.join(nombres)}) = " + (
        pi_texto(sigma_a_pi(unos, n, dc), dc) if plantilla == "reducir_pos"
        else sigma_texto(unos, dc))
    base = {"esquema": E.ESQUEMA, "id": f"gen:{plantilla}:{nivel}:{semilla}",
            "variables": list(nombres),
            "salidas": [{"nombre": "F", "unos": list(unos), "indiferentes": list(dc)}],
            "bloque": plantilla}
    if plantilla in ("reducir_sop", "reducir_pos"):
        forma = plantilla.removeprefix("reducir_")
        q = quine_mccluskey(n, unos, dc, nombres=nombres, forma=forma)
        texto = to_text(q.minima.expr, "ascii")
        crudo = {**base, "entrega": "expresion",
                 "enunciado": (_m("dd.generador.escribe_minimo_literales_igualdad",
                                  v=_v(_m("dd.generador.a.suma_productos_minima") if forma == 'sop'
                                       else _m("dd.generador.a.producto_sumas_minimo")),
                                  funcion=_v(funcion))),
                 "restricciones": {"forma": f"{forma}_minima"},
                 "solucion": {"expresion": texto, "pasos": list(q.pasos),
                              "literales": q.minima.coste.literales,
                              "terminos": q.minima.coste.terminos,
                              "soluciones": len(q.soluciones)}}
        entrega = texto
    else:
        objetivo = {"solo_nand": "nand", "solo_nor": "nor", "implementar": "and_or"}[plantilla]
        s = sintetizar(nombres, unos, dc, objetivo=objetivo, not_gratis=False)
        elements, wires = s.red.a_elementos()
        (_nombre, ultima), = s.red.salidas
        elements = {**elements, "F": {"type": "OUTPUT", "x": 0, "y": 0}}
        wires = [*wires, (ultima, "F", 0)]
        limite = s.informe.puertas
        restr = {"max_puertas": limite}
        tipos = {"solo_nand": _m("dd.generador.solo_puertas_nand"), "solo_nor": _m("dd.generador.solo_puertas_nor"),
                 "implementar": _m("dd.generador.puertas_quieras")}[plantilla]
        if plantilla != "implementar":
            restr["tipos"] = ["NAND" if objetivo == "nand" else "NOR"]
        crudo = {**base, "entrega": "circuito",
                 "enunciado": (_m("dd.generador.dibuja_circuito_como_mucho", funcion=_v(funcion), tipos=_v(tipos),
                                  limite=_v(limite), v=_v(', '.join(nombres)))),
                 "restricciones": restr,
                 "solucion": {"expresion": to_text(s.solucion.expr, "ascii"),
                              "puertas": limite,
                              "circuito": {"elements": elements,
                                           "wires": [list(w) for w in wires]},
                              "pasos": [p.descripcion for p in s.pasos]}}
        entrega = (elements, wires)
    ej = E.cargar(crudo)
    r = E.corregir(ej, entrega)
    if r.veredicto != "correcto":                  # pragma: no cover - falla cerrado
        raise _bad(_m("dd.generador.solucion_generada_no_pasa", mensaje=_v(r.mensaje)))
    return crudo
