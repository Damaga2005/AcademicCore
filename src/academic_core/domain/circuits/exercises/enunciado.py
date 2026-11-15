# SPDX-License-Identifier: MIT
"""CI-13 (cierre): asistente de enunciado en texto (§15.7).

«Este es el enunciado: ¿qué datos y qué se pide?». Lee un enunciado en español y propone un
**borrador** que la persona confirma; **no** genera la solución (§16.5: el modelo de lenguaje y
las heurísticas nunca ponen la clave). Todo es determinista y por expresiones regulares:

- ``analiza(texto)`` → ``Borrador``: los **datos** que se reconocen con nombre y valor
  (``R1 = 4,7 kΩ``, ``R1 de 4,7 kΩ``, ``V_s vale 12 V``, ``C: 100 nF``), lo que **se pide**
  (nombres ``V_o``, ``I1``… o palabras: «la potencia en R2») con la unidad **sugerida**, los
  **conflictos** (un mismo nombre con dos valores distintos: no se elige uno) y los **avisos**
  (valores sin nombre, lo que no se pudo leer).
- ``construye(borrador, id, objetivos)`` → ejercicio B.2 (``dict``), validado con ``carga``.
  Cada objetivo **debe traer** su ``formula`` o su ``esperado`` escritos por quien confirma: sin
  ellos se rehúsa («el asistente no inventa la solución»). Un borrador con conflictos se rehúsa
  hasta que se resuelvan pasando ``datos=`` corregidos.

No hace: leer esquemas dibujados, ni enunciados con tablas, ni inferir fórmulas, ni entender
enunciados que dan los datos solo en prosa («el doble de R1»). Eso queda como límite declarado.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from academic_core.domain.circuits.exercises.ejercicio import EjercicioInvalido, carga
from academic_core.domain.circuits.units import UnitError, parse_quantity

MAX_TEXTO = 20000
_MAX_DATOS = 64

# símbolo de un dato: una letra, o letras con índice/mayúscula/subrayado/dígito (R1, V_s, Vcc, RL)
_SIMBOLO = r"[A-Za-zβΩΔ](?:_?[A-Za-z0-9]{1,5}|_\{[A-Za-z0-9]{1,6}\})?"
_NUM = r"[+-]?\d+(?:[.,]\d+)?(?:\s*[×x·*]\s*10\^?\(?[+-]?\d+\)?)?"
_UNIDAD = r"[A-Za-zµμΩ°]{1,6}"
_QTY = rf"{_NUM}\s*{_UNIDAD}"
_DATO = re.compile(
    rf"(?<!\w)({_SIMBOLO})\s*(?:=|:|vale|valen|es de|son de|de)\s*({_QTY})(?!\w)")
_SIN_NOMBRE = re.compile(rf"(?<![\w.,])({_QTY})(?!\w)")
_MINUSCULAS_OK = {"tau", "beta", "gamma", "omega", "fc", "fs", "vcc", "vdd", "vss"}
_VERBOS = re.compile(
    r"\b(?:calcula(?:r)?|hall[ae](?:r)?|determina(?:r)?|obt[eé]n(?:er)?|encuentra|encontrar|"
    r"se\s+pide|pide|dise[ñn]a(?:r)?|dimensiona(?:r)?)\b", re.I)

_UNIDAD_DE = {"V": "V", "I": "A", "P": "W", "R": "ohm", "Z": "ohm", "f": "Hz", "F": "Hz",
              "C": "F", "L": "H", "T": "s", "t": "s", "A": "1", "G": "1", "Q": "1", "D": "1",
              "β": "1", "W": "W", "E": "J", "Q_": "1"}
_PALABRAS = (("potencia", "P", "W"), ("corriente", "I", "A"), ("intensidad", "I", "A"),
             ("tensi[oó]n", "V", "V"), ("voltaje", "V", "V"), ("frecuencia", "f", "Hz"),
             ("resistencia", "R", "ohm"), ("impedancia", "Z", "ohm"),
             ("ganancia", "A", "1"), ("capacidad", "C", "F"), ("inductancia", "L", "H"),
             ("constante de tiempo", "tau", "s"), ("tiempo", "t", "s"))
_NO_PIDE = {"el", "la", "los", "las", "un", "una", "de", "del", "en", "y", "e", "o", "que",
            "valor", "valores", "circuito", "apartado"}


@dataclass(frozen=True)
class Dato:
    nombre: str
    texto: str        # «4.7 kΩ», listo para ``datos`` de B.2
    fragmento: str    # lo que se leyó, tal cual


@dataclass(frozen=True)
class Peticion:
    magnitud: str
    unidad: str | None      # sugerida (no es lo que dice el enunciado)
    fragmento: str
    descriptiva: bool       # True si salió de una palabra («la potencia») y no de un símbolo


@dataclass(frozen=True)
class Borrador:
    texto: str
    datos: tuple
    pide: tuple
    conflictos: tuple       # ((nombre, (texto1, texto2, …)), …)
    avisos: tuple

    @property
    def listo(self) -> bool:
        return bool(self.datos) and bool(self.pide) and not self.conflictos


class EnunciadoInvalido(ValueError):
    pass


def _normaliza_valor(txt: str) -> str:
    t = txt.strip().replace("μ", "µ")
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"(\d),(\d)", r"\1.\2", t)
    return t


def _lee_valor(txt: str):
    try:
        parse_quantity(_normaliza_valor(txt))
        return _normaliza_valor(txt)
    except (UnitError, ValueError):
        return None


def _es_palabra(nombre: str) -> bool:
    """Una palabra en minúsculas de 3 letras o más (salvo símbolos conocidos) no es un símbolo."""
    return (len(nombre) > 2 and nombre.isalpha() and nombre.islower()
            and nombre not in _MINUSCULAS_OK)


def _unidad_sugerida(nombre: str):
    base = nombre.split("_")[0]
    for k in (base, base[:1]):
        if k in _UNIDAD_DE:
            return _UNIDAD_DE[k]
    return None


def analiza(texto: str) -> Borrador:
    if not isinstance(texto, str) or not texto.strip():
        raise EnunciadoInvalido("el enunciado está vacío")
    if len(texto) > MAX_TEXTO:
        raise EnunciadoInvalido(f"el enunciado pasa de {MAX_TEXTO} caracteres")
    avisos: list = []
    vistos: dict = {}
    leidos: set = set()
    for m in _DATO.finditer(texto):
        nombre, qty = m.group(1), m.group(2)
        if _es_palabra(nombre):
            continue          # «fuente de 10 V»: «fuente» es una palabra, no un símbolo
        valor = _lee_valor(qty)
        if valor is None:
            avisos.append(f"no se pudo leer «{m.group(0).strip()}» como magnitud con unidad")
            continue
        leidos.add((m.start(2), m.end(2)))
        vistos.setdefault(nombre, []).append((valor, m.group(0).strip()))
    datos, conflictos = [], []
    for nombre, lst in vistos.items():
        distintos = []
        for v, _f in lst:
            if v not in distintos:
                distintos.append(v)
        if len(distintos) > 1:
            conflictos.append((nombre, tuple(distintos)))
        else:
            datos.append(Dato(nombre, distintos[0], lst[0][1]))
    if len(datos) > _MAX_DATOS:
        raise EnunciadoInvalido(f"más de {_MAX_DATOS} datos")
    # valores con unidad que ningún nombre reclama
    for m in _SIN_NOMBRE.finditer(texto):
        if any(a <= m.start(1) < b for a, b in leidos):
            continue
        if _lee_valor(m.group(1)) is not None:
            avisos.append(f"valor sin nombre: «{m.group(1).strip()}» (¿cómo se llama?)")
    # lo que se pide: tras un verbo, hasta el final de la frase
    pide, vistos_p = [], set()
    for frase in re.split(r"[.?!\n]", texto):
        v = _VERBOS.search(frase)
        if not v:
            continue
        resto = frase[v.end():]
        for s in re.finditer(rf"(?<!\w)({_SIMBOLO})(?!\w)", resto):
            nom = s.group(1)
            if nom.lower() in _NO_PIDE or _es_palabra(nom) or (len(nom) == 2 and nom.islower()
                                                              and nom not in _MINUSCULAS_OK):
                continue
            if nom in vistos_p or nom in vistos:
                continue
            vistos_p.add(nom)
            pide.append(Peticion(nom, _unidad_sugerida(nom), nom, False))
        for pal, sim, uni in _PALABRAS:
            mm = re.search(rf"\b{pal}\b(?:\s+\w+){{0,3}}?\s+(?:en|de|sobre|por)\s+({_SIMBOLO})\b",
                           resto, re.I)
            if mm:
                nom = f"{sim}_{mm.group(1)}"
                if nom not in vistos_p:
                    vistos_p.add(nom)
                    pide.append(Peticion(nom, uni, mm.group(0).strip(), True))
    return Borrador(texto, tuple(datos), tuple(pide), tuple(conflictos), tuple(avisos))


def construye(borrador: Borrador, id: str, objetivos: list, *, datos: dict | None = None,
              bloque: str | None = None) -> dict:
    """Ejercicio B.2 a partir del borrador confirmado. ``objetivos`` los escribe quien confirma
    (cada uno con ``formula`` o ``esperado``); ``datos`` reemplaza los leídos (así se resuelven
    los conflictos). Pasa por ``carga``: lo que no valide se rehúsa."""
    if not isinstance(borrador, Borrador):
        raise EnunciadoInvalido("falta el borrador")
    if borrador.conflictos and datos is None:
        raise EnunciadoInvalido(
            "hay datos con dos valores distintos (" + ", ".join(n for n, _ in borrador.conflictos)
            + "): resuélvelos pasando `datos`")
    base = dict(datos) if datos is not None else {d.nombre: d.texto for d in borrador.datos}
    for n, _v in borrador.conflictos:
        if n not in base:
            raise EnunciadoInvalido(f"el dato en conflicto {n!r} no está resuelto en `datos`")
    if not isinstance(objetivos, list) or not objetivos:
        raise EnunciadoInvalido("hacen falta objetivos")
    for o in objetivos:
        if not isinstance(o, dict) or not (o.get("formula") or o.get("esperado")
                                           or o.get("tipo", "numerico") != "numerico"):
            raise EnunciadoInvalido(
                f"el objetivo {o.get('id') if isinstance(o, dict) else o!r} no trae `formula` ni "
                "`esperado`: el asistente no inventa la solución")
    crudo = {"format": "circuits-exercise/1", "id": id, "enunciado": borrador.texto.strip(),
             "origen": "enunciado en texto (asistente; datos confirmados por quien importa)",
             "datos": base, "objetivos": objetivos}
    if bloque:
        crudo["bloque"] = bloque
    try:
        carga(crudo)
    except EjercicioInvalido as e:
        raise EnunciadoInvalido(f"el ejercicio resultante no valida: {e}") from None
    return crudo
