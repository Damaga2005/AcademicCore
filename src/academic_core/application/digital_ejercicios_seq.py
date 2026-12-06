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

import hashlib
import json
import random
from collections.abc import Mapping
from dataclasses import dataclass, field

from academic_core.errors import AcademicCoreError, ValidationError

ESQUEMA = "digital-seq-exercise/1"
TIPOS_BIESTABLE = ("DFF", "TFF", "JKFF", "SRFF")
_CLAVES = {"esquema", "id", "enunciado", "fsm", "restricciones", "fuente", "bloque",
           "solucion"}
_CLAVES_R = {"biestables", "max_biestables", "max_puertas", "tipos"}
PLANTILLAS = {"contador": "Contador síncrono módulo M",
              "detector": "Detector de secuencia"}
NIVELES = (1, 2, 3)
_EDITOR = {"D": "DFF", "T": "TFF", "JK": "JKFF", "SR": "SRFF"}


def _bad(msg: str) -> ValidationError:
    return ValidationError(f"INVALID_EXERCISE: {msg}")


def _sha(partes) -> str:
    return hashlib.sha256(json.dumps(partes, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class RestriccionesSeq:
    biestables: tuple[str, ...] | None = None
    max_biestables: int | None = None
    max_puertas: int | None = None
    tipos: tuple[str, ...] | None = None


@dataclass(frozen=True)
class EjercicioSeq:
    id: str
    enunciado: str
    fsm_texto: str
    restricciones: RestriccionesSeq
    crudo: dict = field(compare=False, repr=False)
    entrega: str = "circuito"

    @property
    def fsm(self):
        from academic_core.domain.digital.seq.texto import desde_texto
        return desde_texto(self.fsm_texto)

    @property
    def digest(self) -> str:
        return _sha([ESQUEMA, self.id, self.fsm_texto, self.restricciones.__dict__])


@dataclass(frozen=True)
class CorreccionSeq:
    veredicto: str
    secuencia: tuple[str, ...] | None          # combinaciones de entrada del contraejemplo
    esperado: tuple[str, ...] | None           # salidas paso a paso según el enunciado
    dado: tuple[str, ...] | None               # … y según el circuito
    incumplimientos: tuple[str, ...]
    biestables: int
    puertas: int
    pistas: tuple[str, ...]
    mensaje: str
    digest: str
    ejercicio: str

    @property
    def funcion_correcta(self):
        return None if self.veredicto == "ilegible" else self.secuencia is None

    def a_dict(self) -> dict:
        return {"veredicto": self.veredicto, "funcion_correcta": self.funcion_correcta,
                "contraejemplo": None if self.secuencia is None else {
                    "secuencia": list(self.secuencia), "esperado": list(self.esperado),
                    "dado": list(self.dado)},
                "incumplimientos": list(self.incumplimientos),
                "medidas": {"biestables": self.biestables, "puertas": self.puertas},
                "pistas": list(self.pistas), "mensaje": self.mensaje,
                "digest": self.digest, "ejercicio": self.ejercicio}


def _lista(r, k, validos):
    v = r.get(k)
    if v is None:
        return None
    if not isinstance(v, (list, tuple)) or not v or any(t not in validos for t in v):
        raise _bad(f"{k}: una lista no vacía de {', '.join(validos)}")
    return tuple(sorted(set(v), key=validos.index))


def _entero(v, k):
    if isinstance(v, bool) or not isinstance(v, int) or v < 1:
        raise _bad(f"{k}: un entero ≥ 1")
    return v


def cargar(crudo: Mapping) -> EjercicioSeq:
    from academic_core.domain.digital.ejercicios import TIPOS_PUERTA
    from academic_core.domain.digital.seq.texto import a_texto, desde_texto
    if not isinstance(crudo, Mapping):
        raise _bad("se esperaba un objeto")
    if crudo.get("esquema") != ESQUEMA:
        raise _bad(f"esquema {crudo.get('esquema')!r} desconocido (se espera {ESQUEMA})")
    sobran = set(crudo) - _CLAVES
    if sobran:
        raise _bad(f"claves desconocidas: {', '.join(sorted(sobran))}")
    id_ = crudo.get("id")
    if not isinstance(id_, str) or not id_.strip() or len(id_) > 200:
        raise _bad("falta el id (texto de 1 a 200 caracteres)")
    enunciado = crudo.get("enunciado", "")
    if not isinstance(enunciado, str) or len(enunciado) > 20_000:
        raise _bad("el enunciado tiene que ser texto (máximo 20 000 caracteres)")
    if not isinstance(crudo.get("fsm"), str):
        raise _bad("fsm: el texto de la máquina de estados")
    try:
        m = desde_texto(crudo["fsm"])
    except ValidationError as e:
        raise _bad(f"fsm: {str(e).split(': ', 1)[-1]}") from e
    if list(m.entradas) != sorted(m.entradas) or "CLK" in m.entradas or "CLK" in m.salidas:
        raise _bad("fsm: entradas en orden alfabético y ningún nombre «CLK»")
    if not m.salidas:
        raise _bad("fsm: al menos una salida")
    r = crudo.get("restricciones", {}) or {}
    if not isinstance(r, Mapping) or set(r) - _CLAVES_R:
        raise _bad(f"restricciones: solo {', '.join(sorted(_CLAVES_R))}")
    restr = RestriccionesSeq(
        _lista(r, "biestables", TIPOS_BIESTABLE),
        None if r.get("max_biestables") is None else _entero(r["max_biestables"],
                                                             "max_biestables"),
        None if r.get("max_puertas") is None else _entero(r["max_puertas"], "max_puertas"),
        _lista(r, "tipos", TIPOS_PUERTA))
    return EjercicioSeq(id_.strip(), enunciado, a_texto(m), restr, dict(crudo))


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
