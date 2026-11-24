# SPDX-License-Identifier: MIT
"""CI-13 ola 4: preguntas de respuesta cerrada (§15.1, §15.4.2).

- ``seleccion-metodo``: el alumno elige un método entre los **ofrecidos**; se
  acepta cualquiera del conjunto de métodos válidos que declara el ejercicio
  (no hay uno único, §15.4.2). La **razón** se elige de una lista cerrada y
  **nunca puntúa**: solo da una nota de retroalimentación («esa razón no
  respalda ese método»). Una justificación libre no se admite como razón.
- ``verdadero-falso-justificado``: afirmación con su valor de verdad y una
  razón de una lista cerrada («banco de razonamientos»). 40 % el valor y 60 %
  la razón, y la razón solo puntúa si el valor es el correcto (una razón que
  respalda el valor contrario no es una razón de este).

Lo que **no** se hace: decidir qué métodos son válidos para un circuito
concreto (los declara el autor del ejercicio; no se contrastan con el motor
ni con el catálogo de §4) ni calificar texto libre.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.exercises.respuesta import RespuestaIlegible
from academic_core.domain.circuits.exercises.tipos import (
    Resultado, _Invalido, _norm_texto, _sobran,
)

#: Métodos reconocidos (id canónico → sinónimos ya normalizados por `_norm_texto`).
METODOS = {
    "nodos": ("nodos", "nodal", "analisis nodal", "analisis de nodos", "metodo de nodos",
              "metodo de los nodos", "tensiones de nodo", "tensiones de nodo",
              "analisis nodal"),
    "mallas": ("mallas", "analisis de mallas", "metodo de mallas", "metodo de las mallas",
               "corrientes de malla"),
    "thevenin": ("thevenin", "teorema de thevenin", "equivalente thevenin",
                 "equivalente de thevenin"),
    "norton": ("norton", "teorema de norton", "equivalente norton", "equivalente de norton"),
    "superposicion": ("superposicion", "principio de superposicion", "teorema de superposicion"),
    "divisor-tension": ("divisor de tension", "divisor tension", "divisor de voltaje"),
    "divisor-corriente": ("divisor de corriente", "divisor corriente"),
    "transformacion-fuentes": ("transformacion de fuentes", "transformacion de fuente",
                               "transformacion fuentes"),
    "serie-paralelo": ("serie paralelo", "reduccion serie paralelo", "asociacion serie paralelo",
                       "reduccion serie/paralelo", "resistencia equivalente"),
}
_ALIAS = {}
for _id, _sin in METODOS.items():
    for _s in (_id, *_sin):
        _ALIAS[_norm_texto(_s)] = _id
del _id, _sin, _s

_ID_RAZON = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")
_CLAVE = re.compile(r"^\s*([A-Za-zÀ-ÿ]+)\s*[:=]\s*(.*?)\s*$", re.S)
_SEP = re.compile(r"[;\n]")

PESO_VALOR = Fraction(2, 5)
PESO_RAZON = Fraction(3, 5)


def lee_campos(texto, primaria: set, segunda: set, donde: str) -> tuple:
    """``(primero, segundo)`` de «clave: valor; clave: valor» o posicional.

    ``primaria``/``segunda``: claves aceptadas (ya normalizadas) para cada
    campo. Lo que no se reconoce o se repite se rehúsa. ``segundo`` puede ser
    ``None`` (no se dio)."""
    if not isinstance(texto, str) or not texto.strip():
        raise RespuestaIlegible("respuesta vacía")
    if len(texto) > 200:
        raise RespuestaIlegible("respuesta demasiado larga")
    dados = {}
    sueltos = []
    for trozo in _SEP.split(texto):
        if not trozo.strip():
            continue
        m = _CLAVE.match(trozo)
        if m and _norm_texto(m.group(1)) in primaria | segunda:
            campo = 0 if _norm_texto(m.group(1)) in primaria else 1
            if campo in dados:
                raise RespuestaIlegible(f"{donde}: el campo {m.group(1)!r} aparece dos veces")
            dados[campo] = m.group(2)
        elif m:
            raise RespuestaIlegible(f"clave desconocida {m.group(1)!r}")
        else:
            sueltos.append(trozo.strip())
    for s in sueltos:
        campo = next((c for c in (0, 1) if c not in dados), None)
        if campo is None:
            raise RespuestaIlegible("sobra texto en la respuesta")
        dados[campo] = s
    if 0 not in dados or not dados[0]:
        raise RespuestaIlegible(f"falta {donde}")
    return dados[0], dados.get(1) or None


def _razones_cargadas(o: dict, donde: str) -> dict:
    crudas = o.get("razones")
    if not isinstance(crudas, dict) or len(crudas) < 2:
        raise _Invalido(f"{donde}: hacen falta al menos 2 razones (lista cerrada)")
    out = {}
    vistos = set()
    for rid, txt in crudas.items():
        if not _ID_RAZON.match(rid):
            raise _Invalido(f"{donde}: id de razón inválido {rid!r}")
        if not isinstance(txt, str) or not txt.strip():
            raise _Invalido(f"{donde}: la razón {rid!r} no tiene texto")
        clave = _norm_texto(txt)
        if clave in vistos or _norm_texto(rid) in vistos:
            raise _Invalido(f"{donde}: razón repetida {rid!r}")
        vistos.update({clave, _norm_texto(rid)})
        out[rid] = txt.strip()
    return out


def _lee_razon(dada: str | None, razones: dict) -> tuple:
    """``(id | None, nota | None)``. Una razón que no es de la lista no se
    adivina: no es un error de la respuesta entera (el valor o el método se
    califican igual), pero no puede puntuar."""
    if dada is None:
        return None, None
    k = _norm_texto(dada)
    for rid, txt in razones.items():
        if k in (_norm_texto(rid), _norm_texto(txt)):
            return rid, None
    return None, f"razón {dada!r} no es de la lista: no se puede valorar"


# ---------------------------------------------------------------------------
# seleccion-metodo
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ObjetivoMetodo:
    id: str
    puntos: Decimal
    pista: str
    ofrecidos: tuple
    validos: frozenset
    razones: dict            # id → texto
    soporta: dict            # método → frozenset de ids de razón
    tipo: str = "seleccion-metodo"

    def corrige(self, texto, _env) -> Resultado:
        esp = ", ".join(sorted(self.validos))
        try:
            m_txt, r_txt = lee_campos(texto, {"metodo", "elegido"},
                                      {"razon", "porque", "justificacion"}, "el método")
            metodo = _ALIAS.get(_norm_texto(m_txt))
            if metodo is None:
                raise RespuestaIlegible(f"método desconocido {m_txt!r}")
            if metodo not in self.ofrecidos:
                raise RespuestaIlegible(f"«{m_txt}» no es una de las opciones")
            razon, aviso = _lee_razon(r_txt, self.razones)
        except RespuestaIlegible as e:
            return Resultado("ilegible", Fraction(0), (str(e),), esp)
        ok = metodo in self.validos
        notas = [aviso] if aviso else []
        if razon is not None:
            if razon in self.soporta.get(metodo, frozenset()):
                notas.append("la razón elegida respalda ese método (no puntúa)")
            else:
                notas.append("la razón elegida no respalda ese método (no puntúa)")
        elif not aviso:
            notas.append("sin razón: la razón no puntúa")
        if not ok:
            notas.insert(0, f"«{metodo}» no es adecuado aquí")
        return Resultado("correcto" if ok else "incorrecto", Fraction(int(ok)), tuple(notas), esp)


def _carga_metodo(o: dict, base: dict, donde: str) -> ObjetivoMetodo:
    _sobran(o, {"id", "tipo", "puntos", "pista", "ofrecidos", "validos", "razones", "soporta"}, donde)
    for campo in ("ofrecidos", "validos"):
        v = o.get(campo)
        if not isinstance(v, list) or not v or any(m not in METODOS for m in v) \
                or len(set(v)) != len(v):
            raise _Invalido(f"{donde}: {campo} debe ser una lista de métodos distintos de "
                            f"{sorted(METODOS)}")
    ofrecidos, validos = tuple(o["ofrecidos"]), frozenset(o["validos"])
    if not validos <= set(ofrecidos):
        raise _Invalido(f"{donde}: hay métodos válidos que no se ofrecen")
    if validos == set(ofrecidos):
        raise _Invalido(f"{donde}: todos los métodos ofrecidos son válidos; no hay nada que elegir")
    razones = _razones_cargadas(o, donde)
    soporta = {}
    for metodo, ids in (o.get("soporta") or {}).items():
        if metodo not in ofrecidos or not isinstance(ids, list) \
                or any(i not in razones for i in ids):
            raise _Invalido(f"{donde}: soporta[{metodo!r}] inválido")
        soporta[metodo] = frozenset(ids)
    return ObjetivoMetodo(base["id"], base["puntos"], base["pista"], ofrecidos, validos,
                          razones, soporta)


# ---------------------------------------------------------------------------
# verdadero-falso-justificado
# ---------------------------------------------------------------------------

_VERDAD = {"verdadero": True, "v": True, "true": True, "cierto": True,
           "falso": False, "f": False, "false": False}


@dataclass(frozen=True)
class ObjetivoVF:
    id: str
    puntos: Decimal
    pista: str
    afirmacion: str
    verdadera: bool
    razones: dict
    validas: frozenset
    tipo: str = "verdadero-falso-justificado"

    def corrige(self, texto, _env) -> Resultado:
        esp = f"{'verdadero' if self.verdadera else 'falso'}; " + ", ".join(sorted(self.validas))
        try:
            v_txt, r_txt = lee_campos(texto, {"valor", "respuesta", "afirmacion"},
                                      {"razon", "porque", "justificacion"}, "el valor")
            valor = _VERDAD.get(_norm_texto(v_txt))
            if valor is None:
                raise RespuestaIlegible(f"valor {v_txt!r}: se espera verdadero o falso")
            razon, aviso = _lee_razon(r_txt, self.razones)
        except RespuestaIlegible as e:
            return Resultado("ilegible", Fraction(0), (str(e),), esp)
        notas = [aviso] if aviso else []
        frac = Fraction(0)
        if valor == self.verdadera:
            frac += PESO_VALOR
            if razon is None:
                if not aviso:
                    notas.append("falta la razón")
            elif razon in self.validas:
                frac += PESO_RAZON
            else:
                notas.append("la razón no justifica la afirmación")
        else:
            notas.append("el valor de verdad es el contrario")
            if r_txt is not None:
                notas.append("la razón no se puntúa si el valor es incorrecto")
        estado = "correcto" if frac == 1 else "incorrecto" if frac == 0 else "parcial"
        return Resultado(estado, frac, tuple(notas), esp)


def _carga_vf(o: dict, base: dict, donde: str) -> ObjetivoVF:
    _sobran(o, {"id", "tipo", "puntos", "pista", "afirmacion", "verdadera", "razones",
                "validas"}, donde)
    if not isinstance(o.get("afirmacion"), str) or not o["afirmacion"].strip():
        raise _Invalido(f"{donde}: falta la afirmación")
    if not isinstance(o.get("verdadera"), bool):
        raise _Invalido(f"{donde}: verdadera debe ser true/false")
    razones = _razones_cargadas(o, donde)
    v = o.get("validas")
    if not isinstance(v, list) or not v or any(r not in razones for r in v) \
            or len(set(v)) != len(v):
        raise _Invalido(f"{donde}: validas debe ser una lista de razones de la lista")
    if len(v) == len(razones):
        raise _Invalido(f"{donde}: todas las razones son válidas; no hay nada que elegir")
    return ObjetivoVF(base["id"], base["puntos"], base["pista"], o["afirmacion"].strip(),
                      o["verdadera"], razones, frozenset(v))
