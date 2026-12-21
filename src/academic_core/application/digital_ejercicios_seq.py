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
from academic_core.domain.digital.mensajes import Compuesto as _Compuesto
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import AcademicCoreError, ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "app.ejercicios_seq.w.descendente": "descendente",
    "app.ejercicios_seq.w.ascendente": "ascendente",
    "app.ejercicios_seq.w.con": "con",
    "app.ejercicios_seq.w.sin": "sin",
    "app.ejercicios_seq.hace_pero_incumple": "Hace lo que se pide, pero incumple: {lista}.",
    "app.ejercicios_seq.ademas_incumple": " Además incumple: {lista}.",
    "app.ejercicios_seq.ya_estado_inicial": "ya en el estado inicial",
    "app.ejercicios_seq.tras_flancos": "tras {k} {flancos}",
    "app.ejercicios_seq.flanco": "flanco",
    "app.ejercicios_seq.flancos": "flancos",
    "app.ejercicios_seq.prueba_secuencia": "Prueba la secuencia de entradas {seq}.",
    "app.ejercicios_seq.contador_sincrono_modulo_m": "Contador síncrono módulo M",
    "app.ejercicios_seq.no_puede_corregir": "No se puede corregir: {motivo}",
    "app.ejercicios_seq.diseno_no_puede_leer": "el diseño no se puede leer ({name})",
    "app.ejercicios_seq.biestables_solo_admiten": "biestables {v}; solo se admiten {v2}",
    "app.ejercicios_seq.biestables_como_mucho": "{n} biestables; como mucho {max_biestables}",
    "app.ejercicios_seq.puertas_como_mucho": "{n} puertas; como mucho {max_puertas}",
    "app.ejercicios_seq.puertas_solo_admiten": "puertas {v}; solo se admiten {v2}",
    "app.ejercicios_seq.comportamiento_pedido_revisa_restricciones": "El comportamiento es el pedido; revisa las "
                                                                     "restricciones.",
    "app.ejercicios_seq.cuenta_biestables_puertas_circuito": "Cuenta los biestables y las puertas del circuito (los "
                                                             "biestables no son puertas) frente a los límites del "
                                                             "enunciado.",
    "app.ejercicios_seq.correcto_comporta_como_fsm": "Correcto: se comporta como la FSM del enunciado con cualquier "
                                                     "secuencia de entradas.",
    "app.ejercicios_seq.incorrecto_circuito_distingue_fsm": "Incorrecto: el circuito se distingue de la FSM {cuando}",
    "app.ejercicios_seq.secuencia": " con la secuencia {v}.",
    "app.ejercicios_seq.primera_diferencia_aparece_desde": "La primera diferencia aparece {cuando} desde el estado "
                                                           "inicial.",
    "app.ejercicios_seq.mira_salida_primeros_estados": "Mira la salida de los primeros estados.",
    "app.ejercicios_seq.salidas_esperadas_paso_paso": "Salidas esperadas paso a paso: {v}; las de tu circuito: {v2}.",
    "app.ejercicios_seq.circuito_no_puede_leer": "el circuito no se puede leer ({name})",
    "app.ejercicios_seq.disena_contador_sincrono_modulo": "Diseña un contador síncrono {v} módulo {modulo} con "
                                                          "biestables {ff} y reloj «CLK». Las salidas {v2} dan la "
                                                          "cuenta en binario (empieza en 0{v3}).",
    "app.ejercicios_seq.disena_detector_secuencia_solapamiento": "Diseña un detector {v} de la secuencia {patron} "
                                                                 "({v2} solapamiento) con biestables D, entrada X, "
                                                                 "salida Y y reloj «CLK». Y = 1 cuando se acaba de "
                                                                 "recibir la secuencia.",
    "app.ejercicios_seq.como_mucho_biestables": " Como mucho {bits} biestables.",
    "app.ejercicios_seq.solucion_generada_no_pasa": "la solución generada no pasa el corrector ({mensaje})",
    # añadidas con el convertidor (DL-13 corte 21)
    "app.ejercicios_seq.b2.plantilla": "plantilla {plantilla}: {v}",
    "app.ejercicios_seq.b2.nivel_1_2_3": "nivel 1, 2 o 3",
    "app.ejercicios_seq.b2.semilla_entero_texto": "la semilla es un entero o un texto",
    "app.ejercicios_seq.b2.despues_pasa": " y después pasa a {v}",
}
registrar(TEXTOS)

PLANTILLAS = {"contador": _m("app.ejercicios_seq.contador_sincrono_modulo_m"),
              "detector": "Detector de secuencia"}
NIVELES = (1, 2, 3)
_EDITOR = {"D": "DFF", "T": "TFF", "JK": "JKFF", "SR": "SRFF"}


def _ilegible(ej: EjercicioSeq, motivo: str, canon) -> CorreccionSeq:
    return CorreccionSeq("ilegible", None, None, None, (), 0, 0,
                         (_m("app.ejercicios_seq.no_puede_corregir", motivo=_v(motivo)),), motivo,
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
        return _ilegible(ej, _m("app.ejercicios_seq.diseno_no_puede_leer", name=_v(type(e).__name__)), None)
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
        inc.append(_m("app.ejercicios_seq.biestables_solo_admiten", v=_v(', '.join(tipos_ff)),
                      v2=_v(', '.join(r.biestables))))
    if r.max_biestables is not None and len(ffs) > r.max_biestables:
        inc.append(_m("app.ejercicios_seq.biestables_como_mucho", n=_v(len(ffs)), max_biestables=_v(r.max_biestables)))
    if r.max_puertas is not None and len(puertas) > r.max_puertas:
        inc.append(_m("app.ejercicios_seq.puertas_como_mucho", n=_v(len(puertas)), max_puertas=_v(r.max_puertas)))
    if r.tipos is not None:
        malos = sorted({els[g]["type"] for g in puertas} - set(r.tipos))
        if malos:
            inc.append(_m("app.ejercicios_seq.puertas_solo_admiten", v=_v(', '.join(malos)), v2=_v(', '.join(r.tipos))))
    if cx is None:
        seq = esp = dado = None
        if inc:
            veredicto = "incumple"
            mensaje = _m("app.ejercicios_seq.hace_pero_incumple", lista=_Compuesto(inc, "; "))
            pistas = (_m("app.ejercicios_seq.comportamiento_pedido_revisa_restricciones"),
                      _junto(inc[0], "."),
                      (_m("app.ejercicios_seq.cuenta_biestables_puertas_circuito")))
        else:
            veredicto, pistas = "correcto", ()
            mensaje = (_m("app.ejercicios_seq.correcto_comporta_como_fsm"))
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
        cuando = (_m("app.ejercicios_seq.ya_estado_inicial") if k == 0 else
                  _m("app.ejercicios_seq.tras_flancos", k=_v(k),
                     flancos=_m("app.ejercicios_seq.flancos" if k > 1 else "app.ejercicios_seq.flanco")))
        mensaje = _junto(_m("app.ejercicios_seq.incorrecto_circuito_distingue_fsm", cuando=_v(cuando)),
                         _m("app.ejercicios_seq.secuencia", v=_v(' '.join(seq))) if k else ".")
        if inc:
            mensaje = _junto(mensaje, _m("app.ejercicios_seq.ademas_incumple", lista=_Compuesto(inc, "; ")))
        pistas = (_m("app.ejercicios_seq.primera_diferencia_aparece_desde", cuando=_v(cuando)),
                  (_m("app.ejercicios_seq.prueba_secuencia", seq=" ".join(seq))
                   if m.entradas and k else _m("app.ejercicios_seq.mira_salida_primeros_estados")),
                  (_m("app.ejercicios_seq.salidas_esperadas_paso_paso", v=_v(' '.join(esp)), v2=_v(' '.join(dado)))))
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
        return _ilegible(ej, _m("app.ejercicios_seq.circuito_no_puede_leer", name=_v(type(e).__name__)), None)
    return corregir(ej, doc)


# -- generador -------------------------------------------------------------------------------

def _gbad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_GENERATOR: {msg}"), msg)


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
        raise _gbad(_m("app.ejercicios_seq.b2.plantilla", plantilla=_campo(plantilla, repr),
                       v=_v(', '.join(PLANTILLAS))))
    if nivel not in NIVELES:
        raise _gbad(_m("app.ejercicios_seq.b2.nivel_1_2_3"))
    if isinstance(semilla, bool) or not isinstance(semilla, (int, str)):
        raise _gbad(_m("app.ejercicios_seq.b2.semilla_entero_texto"))
    rng = random.Random(f"{ESQUEMA}|{plantilla}|{nivel}|{semilla}")
    if plantilla == "contador":
        modulo = rng.randint(*{1: (3, 5), 2: (5, 8), 3: (6, 12)}[nivel])
        sentido = "desc" if nivel == 3 and rng.random() < 0.5 else "asc"
        ff = {1: "D", 2: "T", 3: "JK"}[nivel]
        m = fsm_contador(modulo, sentido)
        texto = (_m("app.ejercicios_seq.disena_contador_sincrono_modulo",
                    v=_m("app.ejercicios_seq.w.descendente") if sentido == 'desc' else _m("app.ejercicios_seq.w.ascendente"),
                    modulo=_v(modulo), ff=_v(ff), v2=_v(', '.join(m.salidas)),
                    v3=_v('' if sentido == 'asc' else _m("app.ejercicios_seq.b2.despues_pasa", v=_v(modulo - 1)))))
    else:
        n = {1: 2, 2: 3, 3: 4}[nivel]
        patron = "".join(rng.choice("01") for _ in range(n))
        while len(set(patron)) == 1:
            patron = "".join(rng.choice("01") for _ in range(n))
        tipo = "moore" if nivel == 1 else rng.choice(("moore", "mealy"))
        solap = True if nivel < 3 else rng.random() < 0.5
        ff = "D"
        m = detector_secuencia(patron, solap, tipo)
        texto = (_m("app.ejercicios_seq.disena_detector_secuencia_solapamiento", v=_v(tipo.capitalize()),
                    patron=_v(patron), v2=_m("app.ejercicios_seq.w.con") if solap else _m("app.ejercicios_seq.w.sin")))
    bits = max(1, (len(m.estados) - 1).bit_length())
    s = S.sintetizar(m, "binario", ff)
    d = circuito_dibujado(s, f"solucion-{plantilla}")
    crudo = {"esquema": ESQUEMA, "id": f"gen:{plantilla}:{nivel}:{semilla}",
             "enunciado": _junto(texto, _m("app.ejercicios_seq.como_mucho_biestables",
                                           bits=_v(bits))), "fsm": a_texto(m),
             "restricciones": {"biestables": [_EDITOR[ff]], "max_biestables": bits},
             "bloque": plantilla,
             "solucion": {"ecuaciones": {f: S.ecuacion_texto(e) for f, e in s.ecuaciones.items()},
                          "codigos": dict(s.codigos), "pasos": list(s.pasos),
                          "diseno": json.loads(d.to_json())}}
    r = corregir(cargar(crudo), d)
    if r.veredicto != "correcto":                       # falla cerrado
        raise _gbad(_m("app.ejercicios_seq.solucion_generada_no_pasa", mensaje=_v(r.mensaje)))
    return crudo
