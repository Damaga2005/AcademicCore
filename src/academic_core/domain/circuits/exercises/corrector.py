# SPDX-License-Identifier: MIT
"""Corrector numérico determinista (§15.4.1, §15.4.5, §5.6, §10.24).

Para cada objetivo, en orden:

1. Se lee la respuesta (`respuesta.lee`); lo ilegible no puntúa y se dice.
2. **Unidad**: otra unidad de la misma dimensión se convierte y se anota
   (mA donde se pedía A); sin unidad se supone la pedida y se anota; otra
   dimensión se rechaza con el mensaje «has dado una tensión; se pedía una
   corriente». En fase, ``rad`` se pasa a grados y se anota.
3. **Cifras** (si el objetivo las pide): menos de las pedidas no puntúa.
4. **Valor** con la tolerancia del objetivo (la fase, módulo 360°). Con
   ``signo_libre`` se admite el signo contrario y se anota.
5. Si no coincide: **datos de respaldo** del enunciado (§5.6.1; crédito
   completo) y **arrastre** (§15.4.1.5): se reevalúa la fórmula del paso con
   los valores que el alumno dio en los pasos anteriores; si su respuesta
   coincide con ese valor, «método correcto, valor arrastrado» con
   ``credito_arrastre`` de los puntos.
6. Si nada coincide: **errores típicos** por patrón (catálogo genérico y los
   del ejercicio). Explican; no dan puntos. Uno que no se distingue del valor
   correcto con la tolerancia del objetivo no se informa.

El LLM nunca entra aquí: es aritmética `Decimal` y comparación.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.equations import EquationError, evaluate
from academic_core.domain.circuits.exercises import mistakes as M
from academic_core.domain.circuits.exercises import tipos as T
from academic_core.domain.circuits.exercises.ejercicio import (
    Ejercicio, Objetivo, _quantity_de, canonico,
)
from academic_core.domain.circuits.exercises.respuesta import (
    RespuestaIlegible, lee,
)
from academic_core.domain.circuits.math.trig import decimal_pi
from academic_core.domain.circuits.units import (
    DIM_NAMES, DIMENSIONLESS, UnitError, parse_unit,
)

VERSION = "ci13-corrector/1"
MODOS = ("estudio", "examen")

#: Estados de un paso.
CORRECTO, ARRASTRADO, RESPALDO = "correcto", "arrastrado", "respaldo"
INCORRECTO, SIN_RESPUESTA, ILEGIBLE = "incorrecto", "sin_respuesta", "ilegible"
DIMENSION, CIFRAS = "dimension", "cifras_insuficientes"

_ARTICULO = {
    "voltage": "una tensión", "current": "una corriente", "resistance": "una resistencia",
    "admittance": "una admitancia", "power": "una potencia", "capacitance": "una capacidad",
    "inductance": "una inductancia", "frequency": "una frecuencia", "time": "un tiempo",
    "charge": "una carga", "energy": "una energía", "length": "una longitud",
    "mass": "una masa", "force": "una fuerza", "temperature": "una temperatura",
    "dimensionless": "un número sin unidad",
}


def _que_es(dim: tuple) -> str:
    return _ARTICULO.get(DIM_NAMES.get(dim, ""), "una magnitud de otra dimensión")


class RespuestasInvalidas(ValueError):
    pass


@dataclass(frozen=True)
class PasoCorregido:
    id: str
    magnitud: str
    esperado: str
    dado: str | None
    ok: bool
    estado: str
    puntos: Decimal
    maximo: Decimal
    notas: tuple = ()
    errores: tuple = ()      # ids de errores típicos que coinciden
    contraejemplo: object = None   # tipos.Contraejemplo si el corrector lo halló (§15.4.3.4)

    def a_dict(self) -> dict:
        return {"id": self.id, "magnitud": self.magnitud, "esperado": self.esperado,
                "dado": self.dado, "ok": self.ok, "estado": self.estado,
                "puntos": str(self.puntos), "maximo": str(self.maximo),
                "nota": "; ".join(self.notas), "errores": list(self.errores),
                "contraejemplo": (dict(vars(self.contraejemplo))
                                  if self.contraejemplo is not None else None)}


@dataclass(frozen=True)
class Correccion:
    veredicto: str           # correcto | parcial | incorrecto
    puntos: Decimal
    total: Decimal
    por_paso: tuple
    errores_tipicos: tuple   # mensajes, en orden de paso
    pistas: tuple
    arrastre: bool           # algún paso puntuó por arrastre
    digest: str
    modo: str
    revision: tuple = ()     # pasos que no se pudieron decidir (sin puntos, para revisión)

    def a_dict(self) -> dict:
        """La salida de §15.4.5."""
        return {"veredicto": self.veredicto, "puntos": f"{self.puntos} / {self.total}",
                "por_paso": [p.a_dict() for p in self.por_paso],
                "errores_tipicos": list(self.errores_tipicos), "pistas": list(self.pistas),
                "arrastre": self.arrastre, "digest": self.digest,
                "pendiente_revision": list(self.revision)}


def _valor_del_alumno(o: Objetivo, r):
    """(valor en la base del objetivo | None, notas, estado si falla)."""
    notas = []
    if o.especial == "dB":
        if r.especial == "dB":
            return r.valor, notas, None
        if r.sin_unidad:
            return r.valor, ["sin unidad; se supone dB"], None
        return None, [f"has dado {_que_es_r(r)}; se pedía una ganancia en dB"], DIMENSION
    if o.especial == "deg":
        if r.especial == "deg":
            return r.valor, notas, None
        if r.especial == "rad":
            return (r.valor * 180 / decimal_pi(),
                    ["fase dada en rad; convertida a grados"], None)
        if r.sin_unidad:
            return r.valor, ["sin unidad; se suponen grados"], None
        return None, [f"has dado {_que_es_r(r)}; se pedía una fase en grados"], DIMENSION
    if r.especial in ("dB", "deg"):
        return None, [f"has dado {_que_es_r(r)}; se pedía {_que_es(o.dimension)}"], DIMENSION
    if r.unidad is None:
        if o.dimension == DIMENSIONLESS:
            return r.valor, notas, None
        u = parse_unit(o.unidad)
        if r.prefijo:
            base = parse_unit(u.base)
            return r.valor, [f"prefijo sin unidad; se supone {base.display}"], None
        return r.valor * u.factor, [f"sin unidad; se supone {u.display}"], None
    if r.unidad.dimension != o.dimension:
        return None, [f"has dado {_que_es(r.unidad.dimension)}; se pedía {_que_es(o.dimension)}"], \
            DIMENSION
    if o.unidad != "1":
        pedida = parse_unit(o.unidad)
        if (r.unidad.prefix, r.unidad.base) != (pedida.prefix, pedida.base):
            notas.append(f"unidad convertida: {r.unidad.display} → {pedida.display}")
    return r.a_base(), notas, None


def _que_es_r(r) -> str:
    if r.especial == "dB":
        return "un valor en dB"
    if r.especial in ("deg", "rad"):
        return "un ángulo"
    if r.unidad is None:
        return "un número sin unidad"
    return _que_es(r.unidad.dimension)


def _acepta(o: Objetivo, dado: Decimal, esperado: Decimal) -> bool:
    return o.tolerancia.acepta(dado, esperado, ciclica=o.ciclica)


def _reevalua(o: Objetivo, env: dict):
    try:
        q = evaluate(o.formula, env)
    except (EquationError, UnitError, ArithmeticError):
        return None
    if q.dimension != o.dimension:
        return None
    return q.to_base()


def corrige(ej: Ejercicio, respuestas: dict, *, modo: str = "estudio") -> Correccion:
    """Corrige ``respuestas`` ({id de objetivo: texto}) contra ``ej``."""
    if modo not in MODOS:
        raise RespuestasInvalidas(f"modo desconocido {modo!r}")
    if not isinstance(respuestas, dict):
        raise RespuestasInvalidas("las respuestas deben ser un objeto {id: texto}")
    ids = {o.id for o in ej.objetivos}
    extra = set(respuestas) - ids
    if extra:
        raise RespuestasInvalidas(f"respuestas a objetivos que no existen: {sorted(extra)}")
    for k, v in respuestas.items():
        if v is not None and not isinstance(v, str):
            raise RespuestasInvalidas(f"la respuesta de {k!r} debe ser texto")

    env_ref = dict(ej.datos)
    env_alu = dict(ej.datos)
    alumno_difiere: set = set()   # magnitudes donde el valor del alumno no es el de referencia
    pasos = []
    mensajes = []
    pistas = []
    hubo_arrastre = False
    revision = []
    for o in ej.objetivos:
        if not isinstance(o, Objetivo):
            texto = respuestas.get(o.id)
            if texto is None or not texto.strip():
                res = T.Resultado(SIN_RESPUESTA, Fraction(0), (), "")
                esperado = o.corrige("", env_ref).esperado
            else:
                res = o.corrige(texto, env_ref)
                esperado = res.esperado
            puntos = o.puntos * Decimal(res.fraccion.numerator) / Decimal(res.fraccion.denominator)
            if res.estado == T.NO_VERIFICADO:
                revision.append(o.id)
            if modo == "estudio" and res.estado != CORRECTO and o.pista:
                pistas.append(f"{o.id}: {o.pista}")
            pasos.append(PasoCorregido(o.id, o.tipo, esperado, texto, puntos > 0, res.estado,
                                       puntos, o.puntos, res.notas, (),
                                       getattr(res, "contraejemplo", None)))
            continue
        q_ref = _quantity_de(o.referencia, o.unidad if o.especial is None else "1", o.especial)
        texto = respuestas.get(o.id)
        esperado = o.muestra(o.referencia)
        valor = None
        notas: list = []
        errores: list = []
        estado = None
        puntos = Decimal(0)
        if texto is None or not texto.strip():
            estado = SIN_RESPUESTA
        else:
            try:
                r = lee(texto)
            except RespuestaIlegible as e:
                estado, notas = ILEGIBLE, [str(e)]
            else:
                valor, notas, estado = _valor_del_alumno(o, r)
                if estado is None and o.cifras is not None and r.cifras < o.cifras:
                    notas.append(f"das {r.cifras} cifras significativas; se piden {o.cifras}")
                    estado = CIFRAS

        if estado is None:
            if _acepta(o, valor, o.referencia):
                estado, puntos = CORRECTO, o.puntos
            elif o.signo_libre and _acepta(o, -valor, o.referencia):
                estado, puntos = CORRECTO, o.puntos
                notas.append("signo contrario al de la referencia (se admite)")
        if estado is None and o.oficial is not None and _acepta(o, valor, o.oficial):
            notas.append("coincide con la solución oficial, que tiene una errata: "
                         + o.causa_erratum)
        if estado is None and o.respaldo:
            env_r = dict(env_ref)
            env_r.update(o.respaldo)
            v_r = _reevalua(o, env_r)
            if v_r is not None and _acepta(o, valor, v_r):
                estado, puntos = RESPALDO, o.puntos
                notas.append("correcto con los datos de respaldo del enunciado")
        if estado is None and o.arrastre and o.formula is not None and (
                alumno_difiere & set(o.formula.variables)):
            v_a = _reevalua(o, env_alu)
            if v_a is not None and _acepta(o, valor, v_a):
                estado, puntos = ARRASTRADO, o.puntos * ej.credito_arrastre
                hubo_arrastre = True
                usados = sorted(alumno_difiere & set(o.formula.variables))
                notas.append("método correcto, valor arrastrado de " + ", ".join(usados))
        if estado is None:
            estado = INCORRECTO
            for e in M.para(o.tipo_magnitud):
                v_e = M.aplica(e, o.referencia)
                if not _acepta(o, v_e, o.referencia) and _acepta(o, valor, v_e):
                    errores.append(e.id)
                    mensajes.append(f"{o.id}: {e.mensaje}")
            for e in ej.errores:
                if e.objetivo == o.id and not _acepta(o, e.valor, o.referencia) \
                        and _acepta(o, valor, e.valor):
                    errores.append(e.id)
                    mensajes.append(f"{o.id}: {e.mensaje}")
            if len(errores) > 1:
                notas.append("el valor coincide con varios errores típicos; no se sabe cuál")
        if modo == "estudio" and estado != CORRECTO and o.pista:
            pistas.append(f"{o.id}: {o.pista}")   # en examen, ninguna (§10.24)

        # Lo que entra en los pasos siguientes.
        env_ref[o.magnitud] = q_ref
        if valor is not None and estado != DIMENSION:
            env_alu[o.magnitud] = _quantity_de(valor, o.unidad if o.especial is None else "1",
                                               o.especial)
            if not _acepta(o, valor, o.referencia):
                alumno_difiere.add(o.magnitud)
        else:
            env_alu[o.magnitud] = q_ref
        pasos.append(PasoCorregido(o.id, o.magnitud, esperado, texto, puntos > 0, estado,
                                   puntos, o.puntos, tuple(notas), tuple(errores)))

    total = ej.puntos
    obtenidos = sum((p.puntos for p in pasos), Decimal(0))
    # Veredicto por puntos: «correcto» es tener todos (un paso arrastrado con
    # crédito completo tras un signo admitido cuenta), «incorrecto» ninguno.
    if obtenidos == total:
        veredicto = "correcto"
    elif obtenidos == 0:
        veredicto = "incorrecto"
    else:
        veredicto = "parcial"
    digest = "sha256:" + hashlib.sha256(canonico({
        "ejercicio": ej.digest, "respuestas": respuestas, "modo": modo,
        "version": VERSION, "catalogo": M.VERSION}).encode()).hexdigest()
    return Correccion(veredicto, obtenidos, total, tuple(pasos), tuple(mensajes),
                      tuple(pistas), hubo_arrastre, digest, modo, tuple(revision))
