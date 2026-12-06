# SPDX-License-Identifier: MIT
"""DL-12 §15.3–§15.4: ejercicios **secuenciales** «circuito digital» (sin Qt).

Esquema ``digital-seq-exercise/1`` (un ``dict``)::

    {"esquema": "digital-seq-exercise/1", "id": "...", "enunciado": "...",
     "fsm": "tipo: moore\\nentradas: X\\nsalidas: Y\\ninicial: S0\\nS0 | S0 S1 | 0\\n...",
     "restricciones": {"biestables": ["DFF"], "max_biestables": 2, "max_puertas": 9,
                       "tipos": ["AND", "OR", "NOT"]},
     "bloque": "contador" | "detector", "fuente": {...}, "solucion": {...}}

La FSM es el texto de ``domain/digital/seq/texto`` (DL-8). Sus entradas van en orden
alfabético (es el orden en que el esquema se lee) y ninguna se llama ``CLK``.

**Corrección**: el circuito del editor tiene una entrada ``CLK`` que hace de reloj de todos
los biestables (mismo flanco), una entrada por entrada de la FSM y una salida por salida
(``Y`` u ``out_Y``). Su FSM se obtiene **simulándolo** en el motor ampliado código a código
(``digital_seq.fsm_de_esquema``, DL-8b) y se compara con la del enunciado con
``fsm.distinguir``, que devuelve la secuencia de entradas **más corta** que las distingue y
comprueba su propia respuesta (falla cerrado). Veredictos como en el combinacional:
``correcto``; ``incorrecto`` (hay una secuencia que los distingue: es el contraejemplo, con
las salidas esperadas y las del circuito paso a paso); ``incumple`` (el comportamiento es
el pedido y alguna restricción no); ``ilegible`` (el esquema no se puede convertir en una
FSM síncrona: sin reloj, latches, X, nombres que no casan…).

Restricciones: ``biestables`` (tipos permitidos: DFF, TFF, JKFF, SRFF), ``max_biestables``,
``max_puertas`` (puertas combinacionales, NOT incluidas; los biestables no cuentan) y
``tipos`` de puerta.

Generador (``generar``): ``contador`` (contador síncrono módulo M, salidas = cuenta en
binario) y ``detector`` (detector de secuencia Moore o Mealy, con o sin solapamiento). La
solución es la síntesis de DL-8 (``sintesis.sintetizar``, código binario) dibujada como
circuito (``digital_seq.circuito_dibujado``) y **pasa por este corrector** antes de
entregarse (falla cerrado).

Lo que no hace: retardos, asíncronas (PRE/CLR) usadas, latches, varios relojes, ni
comprobar la codificación de estados (solo el comportamiento desde el inicial).
"""

from __future__ import annotations

import json
import random

from academic_core.domain.digital.ejercicios_seq import (  # noqa: F401  (reexportados)
    _CLAVES,
    _CLAVES_R,
    ESQUEMA,
    TIPOS_BIESTABLE,
    CorreccionSeq,
    EjercicioSeq,
    RestriccionesSeq,
    _bad,
    _entero,
    _lista,
    _sha,
    cargar,
)
from academic_core.errors import AcademicCoreError, ValidationError

PLANTILLAS = {"contador": "Contador síncrono módulo M",
              "detector": "Detector de secuencia"}
NIVELES = (1, 2, 3)
_EDITOR = {"D": "DFF", "T": "TFF", "JK": "JKFF", "SR": "SRFF"}


def _ilegible(ej: EjercicioSeq, motivo: str, canon) -> CorreccionSeq:
    return CorreccionSeq("ilegible", None, None, None, (), 0, 0,
                         (f"No se puede corregir: {motivo}",), motivo,
                         _sha([ej.digest, canon, "ilegible", motivo]), ej.id)


def _traza(m, seq, nombres_salida, mapa_salida=None, mealy: bool = False) -> tuple[str, ...]:
    """Salidas paso a paso: Moore, la del estado de partida y la de cada estado al que se
    llega; Mealy (o ``mealy``: las dos máquinas son de tipos distintos y se comparan como
    Mealy, igual que en ``distinguir_esquema``), la de cada paso."""
    from academic_core.domain.digital.seq.fsm import simular
    pasos, fin = simular(m, seq)

    def fmt(s: str) -> str:
        if mapa_salida is None:
            return s
        return "".join(s[mapa_salida[y]] for y in nombres_salida)
    if m.tipo == "moore":
        cola = () if mealy else (fmt(m.salida[fin]),)
        return tuple(fmt(m.salida[p.estado]) for p in pasos) + cola
    return tuple(fmt(p.salida) for p in pasos)


def corregir(ej: EjercicioSeq, diseno) -> CorreccionSeq:
    """Corrige un ``DigitalDesign`` (o su JSON) contra la FSM del enunciado."""
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.application.digital_seq import distinguir_esquema, fsm_de_esquema
    from academic_core.domain.digital.drc import secuenciales
    from academic_core.domain.digital.ejercicios import TIPOS_PUERTA
    try:
        d = diseno if isinstance(diseno, DigitalDesign) else DigitalDesign.from_json(diseno)
        els, wires = d.datos_planos()
    except ValidationError as e:
        return _ilegible(ej, str(e).split(": ", 1)[-1], None)
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        return _ilegible(ej, f"el diseño no se puede leer ({type(e).__name__})", None)
    canon = _sha([els, sorted(tuple(w) for w in wires)])
    m = ej.fsm
    try:
        cx = distinguir_esquema(d, m)
        c = fsm_de_esquema(d) if cx is not None else None
    except AcademicCoreError as e:
        # ValidationError del lector, o DomainError del motor (p. ej. INVALID_CYCLE: un
        # bucle combinacional que oscila): ilegible, nunca una excepción ni «correcto»
        return _ilegible(ej, str(e).split(": ", 1)[-1], canon)
    ffs = secuenciales(els)
    puertas = [k for k, e in els.items() if e.get("type") in TIPOS_PUERTA]
    r = ej.restricciones
    inc = []
    tipos_ff = sorted({els[f]["type"] for f in ffs})
    if r.biestables is not None and set(tipos_ff) - set(r.biestables):
        inc.append(f"biestables {', '.join(tipos_ff)}; solo se admiten "
                   f"{', '.join(r.biestables)}")
    if r.max_biestables is not None and len(ffs) > r.max_biestables:
        inc.append(f"{len(ffs)} biestables; como mucho {r.max_biestables}")
    if r.max_puertas is not None and len(puertas) > r.max_puertas:
        inc.append(f"{len(puertas)} puertas; como mucho {r.max_puertas}")
    if r.tipos is not None:
        malos = sorted({els[g]["type"] for g in puertas} - set(r.tipos))
        if malos:
            inc.append(f"puertas {', '.join(malos)}; solo se admiten {', '.join(r.tipos)}")
    if cx is None:
        seq = esp = dado = None
        if inc:
            veredicto = "incumple"
            mensaje = "Hace lo que se pide, pero incumple: " + "; ".join(inc) + "."
            pistas = ("El comportamiento es el pedido; revisa las restricciones.",
                      inc[0] + ".",
                      ("Cuenta los biestables y las puertas del circuito (los biestables "
                       "no son puertas) frente a los límites del enunciado."))
        else:
            veredicto, pistas = "correcto", ()
            mensaje = ("Correcto: se comporta como la FSM del enunciado con cualquier "
                       "secuencia de entradas.")
    else:
        nombres = list(m.salidas)
        mapa = {y: list(c.salidas).index(f"out_{y}" if f"out_{y}" in c.salidas else y)
                for y in nombres}
        seq = tuple(m.texto_comb(x) for x in cx) if m.entradas else tuple("·" for _ in cx)
        mixta = m.tipo != c.tipo
        esp = _traza(m, cx, nombres, mealy=mixta)
        dado = _traza(c, cx, nombres, mapa, mealy=mixta)
        k = len(cx)
        veredicto = "incorrecto"
        cuando = "ya en el estado inicial" if k == 0 else f"tras {k} flanco{'s' if k > 1 else ''}"
        mensaje = f"Incorrecto: el circuito se distingue de la FSM {cuando}" + (
            f" con la secuencia {' '.join(seq)}." if k else ".")
        if inc:
            mensaje += " Además incumple: " + "; ".join(inc) + "."
        pistas = (f"La primera diferencia aparece {cuando} desde el estado inicial.",
                  ("Prueba la secuencia de entradas " + " ".join(seq) + "."
                   if m.entradas and k else "Mira la salida de los primeros estados."),
                  (f"Salidas esperadas paso a paso: {' '.join(esp)}; las de tu circuito: "
                   f"{' '.join(dado)}."))
    return CorreccionSeq(veredicto, seq, esp, dado, tuple(inc), len(ffs), len(puertas),
                         pistas, mensaje,
                         _sha([ej.digest, canon, veredicto, list(cx) if cx else None]), ej.id)


def corregir_banco(crudo: dict, circuito: dict) -> CorreccionSeq:
    """Corrector del banco general (``domain.correction``): ``circuito`` es
    ``{elements, wires}`` como en el combinacional. Un diseño que no se lee da ``ilegible``."""
    from academic_core.application.digital_design import SCHEMA, SCHEMA_V2
    from academic_core.domain.digital import esquema as E
    ej = cargar(crudo)
    try:
        wires = [list(w) for w in circuito["wires"]]
        doc = json.dumps({"schema": SCHEMA_V2 if E.usa_v2(circuito["elements"], wires)
                          else SCHEMA, "name": "entrega", "elements": circuito["elements"],
                          "wires": wires})
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        return _ilegible(ej, f"el circuito no se puede leer ({type(e).__name__})", None)
    return corregir(ej, doc)


# -- generador -------------------------------------------------------------------------------

def _gbad(msg: str) -> ValidationError:
    return ValidationError(f"INVALID_GENERATOR: {msg}")


def generar(plantilla: str, semilla, nivel: int = 1) -> dict:
    """Ejercicio ``digital-seq-exercise/1`` con ``solucion`` (verificada con el corrector).

    - ``contador``: nivel 1, M ∈ 3–5 con biestables D; 2, M ∈ 5–8 con T; 3, M ∈ 6–12 con JK
      y cuenta descendente en la mitad de las semillas.
    - ``detector``: nivel 1, patrón de 2 bits, Moore; 2, 3 bits, Moore o Mealy; 3, 4 bits,
      Moore o Mealy, con o sin solapamiento. Biestables D.
    """
    from academic_core.application.digital_seq import circuito_dibujado
    from academic_core.domain.digital.seq import sintesis as S
    from academic_core.domain.digital.seq.bloques import fsm_contador
    from academic_core.domain.digital.seq.plantillas import detector_secuencia
    from academic_core.domain.digital.seq.texto import a_texto
    if plantilla not in PLANTILLAS:
        raise _gbad(f"plantilla {plantilla!r}: {', '.join(PLANTILLAS)}")
    if nivel not in NIVELES:
        raise _gbad("nivel 1, 2 o 3")
    if isinstance(semilla, bool) or not isinstance(semilla, (int, str)):
        raise _gbad("la semilla es un entero o un texto")
    rng = random.Random(f"{ESQUEMA}|{plantilla}|{nivel}|{semilla}")
    if plantilla == "contador":
        modulo = rng.randint(*{1: (3, 5), 2: (5, 8), 3: (6, 12)}[nivel])
        sentido = "desc" if nivel == 3 and rng.random() < 0.5 else "asc"
        ff = {1: "D", 2: "T", 3: "JK"}[nivel]
        m = fsm_contador(modulo, sentido)
        texto = (f"Diseña un contador síncrono {'descendente' if sentido == 'desc' else 'ascendente'} "
                 f"módulo {modulo} con biestables {ff} y reloj «CLK». Las salidas "
                 f"{', '.join(m.salidas)} dan la cuenta en binario (empieza en 0"
                 f"{'' if sentido == 'asc' else f' y después pasa a {modulo - 1}'}).")
    else:
        n = {1: 2, 2: 3, 3: 4}[nivel]
        patron = "".join(rng.choice("01") for _ in range(n))
        while len(set(patron)) == 1:
            patron = "".join(rng.choice("01") for _ in range(n))
        tipo = "moore" if nivel == 1 else rng.choice(("moore", "mealy"))
        solap = True if nivel < 3 else rng.random() < 0.5
        ff = "D"
        m = detector_secuencia(patron, solap, tipo)
        texto = (f"Diseña un detector {tipo.capitalize()} de la secuencia {patron} "
                 f"({'con' if solap else 'sin'} solapamiento) con biestables D, entrada X, "
                 f"salida Y y reloj «CLK». Y = 1 cuando se acaba de recibir la secuencia.")
    bits = max(1, (len(m.estados) - 1).bit_length())
    s = S.sintetizar(m, "binario", ff)
    d = circuito_dibujado(s, f"solucion-{plantilla}")
    crudo = {"esquema": ESQUEMA, "id": f"gen:{plantilla}:{nivel}:{semilla}",
             "enunciado": texto + f" Como mucho {bits} biestables.", "fsm": a_texto(m),
             "restricciones": {"biestables": [_EDITOR[ff]], "max_biestables": bits},
             "bloque": plantilla,
             "solucion": {"ecuaciones": {f: S.ecuacion_texto(e) for f, e in s.ecuaciones.items()},
                          "codigos": dict(s.codigos), "pasos": list(s.pasos),
                          "diseno": json.loads(d.to_json())}}
    r = corregir(cargar(crudo), d)
    if r.veredicto != "correcto":                       # falla cerrado
        raise _gbad(f"la solución generada no pasa el corrector ({r.mensaje})")
    return crudo
