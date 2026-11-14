# SPDX-License-Identifier: MIT
"""CI-13 ola 6: generador sembrado de ejercicios (§15.3).

``genera(plantilla, semilla, nivel, trampas)`` devuelve un ejercicio
``circuits-exercise/1`` **reproducible** (misma plantilla + versión + semilla +
nivel + trampas → mismo ejercicio y mismo digest), construido **hacia atrás**
(se eligen la relación, ζ o los quiebros y se buscan valores de la serie E) y
**verificado por un segundo camino** distinto del que escribe la clave:

- la clave se escribe como fórmulas del lenguaje cerrado de `equations`
  (`carga` ya contrasta fórmula y valor literal cuando hay los dos);
- la verificación recalcula con otra cosa (el MNA exacto del laboratorio, un
  Runge-Kutta en ``Fraction``, ``cmath``, un Durand-Kerner propio, el motor de
  diodos a tramos) y la generación **falla** si discrepa: nunca entrega un
  ejercicio cuya clave no haya contrastado.

Dificultad en 5 niveles medidos por parámetros que la plantilla declara (no
es una medida de «dificultad real»: no se ha validado con alumnos). Las
**trampas** son opcionales y etiquetadas. ``genera_nuevo`` evita repetir los
digests que se le pasan (§15.3.6); guardarlos es del servicio.

Plantillas hechas: ver ``PLANTILLAS``. Del spec quedan sin hacer las demás de
la tabla de §15.3 (ver el gate).
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.exercises.ejercicio import (
    Ejercicio, EjercicioInvalido, carga,
)

NIVELES = (1, 2, 3, 4, 5)


class GeneradorError(ValueError):
    """Plantilla, nivel o trampa desconocidos, o clave no contrastada."""


@dataclass(frozen=True)
class Plantilla:
    id: str
    version: int
    trampas: tuple
    genera: object        # (rng, nivel, trampas) -> dict B.2 (sin id/semilla)
    verifica: object      # (Ejercicio, dict) -> None; lanza AssertionError si discrepa
    parametros: str       # qué mide el nivel (documentación honesta)


@dataclass(frozen=True)
class Generado:
    plantilla: str
    version: int
    semilla: str
    nivel: int
    trampas: tuple
    crudo: dict
    ejercicio: Ejercicio
    digest: str


PLANTILLAS: dict = {}


def registra(p: Plantilla) -> None:
    if p.id in PLANTILLAS:
        raise GeneradorError(f"plantilla repetida {p.id!r}")
    PLANTILLAS[p.id] = p


def _rng(p: Plantilla, semilla: str, nivel: int, trampas: tuple) -> random.Random:
    h = hashlib.sha256(f"{p.id}/{p.version}/{semilla}/{nivel}/{','.join(trampas)}".encode()).digest()
    return random.Random(int.from_bytes(h, "big"))


def genera(plantilla: str, semilla, nivel: int = 1, trampas=()) -> Generado:
    if plantilla not in PLANTILLAS:
        raise GeneradorError(f"plantilla {plantilla!r} desconocida (hay {sorted(PLANTILLAS)})")
    p = PLANTILLAS[plantilla]
    if nivel not in NIVELES:
        raise GeneradorError(f"nivel {nivel!r}: de 1 a 5")
    trampas = tuple(sorted(set(trampas)))
    if set(trampas) - set(p.trampas):
        raise GeneradorError(f"trampas desconocidas {sorted(set(trampas) - set(p.trampas))}; "
                             f"la plantilla tiene {list(p.trampas)}")
    semilla = str(semilla)
    crudo = p.genera(_rng(p, semilla, nivel, trampas), nivel, trampas)
    crudo.update({"format": "circuits-exercise/1", "id": f"{p.id}/{semilla}/n{nivel}",
                  "semilla": f"{p.id}@{p.version}:{semilla}"})
    try:
        ej = carga(crudo)
    except EjercicioInvalido as e:
        raise GeneradorError(f"{p.id}: la plantilla generó un ejercicio inválido: {e}") from None
    try:
        p.verifica(ej, crudo)
    except AssertionError as e:
        raise GeneradorError(f"{p.id}: segundo camino discrepa: {e}") from None
    return Generado(p.id, p.version, semilla, nivel, trampas, crudo, ej, ej.digest)


def genera_nuevo(plantilla: str, semilla_base, entregados, nivel: int = 1, trampas=(),
                 max_intentos: int = 200) -> Generado:
    """El primer ejercicio de ``semilla_base``, ``semilla_base+1``… cuyo digest
    no está en ``entregados`` (§15.3.6). Falla si se agota el espacio probado."""
    for k in range(max_intentos):
        g = genera(plantilla, f"{semilla_base}.{k}", nivel, trampas)
        if g.digest not in entregados:
            return g
    raise GeneradorError(f"{plantilla}: {max_intentos} intentos sin un ejercicio nuevo")


# ---------------------------------------------------------------------------
# utilidades de las plantillas
# ---------------------------------------------------------------------------

_PREF = (("M", 6), ("k", 3), ("", 0), ("m", -3), ("u", -6), ("n", -9))


def texto(valor, unidad: str) -> str:
    """``Fraction``/``Decimal`` exacto → «4.7 kohm»; el prefijo deja la mantisa en [1, 1000)."""
    v = Fraction(valor)
    if v == 0:
        return f"0 {unidad}"
    a = abs(v)
    for pref, e in _PREF:
        if a >= Fraction(10) ** e:
            m = v / Fraction(10) ** e
            break
    else:
        pref, e = "n", -9
        m = v / Fraction(10) ** e
    d = Decimal(m.numerator) / Decimal(m.denominator)
    if Fraction(d) != m:
        raise GeneradorError(f"{valor} no es decimal exacto con prefijo")
    s = format(d.normalize(), "f")
    return f"{s} {pref}{unidad}"


def e12(rng, dec_min: int, dec_max: int) -> Fraction:
    """Un valor E12 de 10·10^dec_min … 82·10^dec_max."""
    from academic_core.domain.circuits.circuits.sintesis import SERIES_E
    return Fraction(rng.choice(SERIES_E["E12"])) * Fraction(10) ** rng.randint(dec_min, dec_max)


def a_e12(x) -> Fraction:
    from academic_core.domain.circuits.circuits.sintesis import valor_e
    return valor_e(Fraction(x), "E12")


def dec(x) -> Decimal:
    """``Fraction`` → ``Decimal`` exacto (o falla: el netlist no puede llevar un periódico)."""
    f = Fraction(x)
    d = Decimal(f.numerator) / Decimal(f.denominator)
    if Fraction(d) != f:
        raise GeneradorError(f"{x} no es decimal exacto")
    return d


def cerca(ref: Decimal, exacto: Fraction, tol=Fraction(1, 10 ** 20)) -> bool:
    return abs(Fraction(ref) - exacto) <= tol * abs(exacto)


def importa_plantillas() -> None:
    from academic_core.domain.circuits.exercises.templates import (  # noqa: F401
        bjt_polarizacion, bode_sintesis, buck_ccm, ce_pequena_senal, diodo_estados,
        divisor_cargado, filtro_sk, gum_propagacion, linea_zin, mos_polarizacion, opamp_ganancia,
        rc_conmutacion, rlc_segundo_orden, routh_estabilidad, smith_adaptacion, thevenin_n_nodos,
    )


importa_plantillas()
