# SPDX-License-Identifier: MIT
"""CI-7: los parámetros S de un circuito de dos puertas (§17.5).

Para cada frecuencia del barrido:

1. **Camino principal**: la matriz ABCD del circuito (`ac.twoport.abcd_parameters`,
   puerta 2 en abierto y en cortocircuito) y su conversión a S con la
   referencia `Z0` (`rf.sparams.abcd_to_s`, ondas de potencia de Kurokawa).
   Si la ABCD no se puede medir (una impedancia serie pura: con la puerta 2
   en abierto la corriente de prueba no tiene retorno) pero Y sí, S sale de
   Y y el punto queda **sin segundo camino** (``UNVERIFIED``).
2. **Segundo camino**, independiente: la matriz Z (solo excitaciones en
   abierto, `ac.twoport.z_parameters`) y `S = (Z − Z0·I)·(Z + Z0·I)⁻¹` escrita
   aquí; si Z no es finita (p. ej. una impedancia serie pura), la matriz Y
   (solo cortocircuitos) y `S = (I − Z0·Y)·(I + Z0·Y)⁻¹`. Si ninguna de las dos
   existe, el punto queda **sin verificar** y se dice.

Con `Z0` real. Un punto cuya ABCD no es finita (red degenerada a esa
frecuencia) no se inventa: se lista en ``puntos_fallidos`` con el motivo.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.ac.impedance import PortDefinition
from academic_core.domain.engineering.ac.twoport import (
    TwoPortCategory,
    TwoPortError,
    abcd_parameters,
    y_parameters,
    z_parameters,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.control.errors import ControlError
from academic_core.domain.engineering.math import DecimalComplex, make_context
from academic_core.domain.engineering.rf.networks import make_abcd
from academic_core.domain.engineering.rf.sparams import abcd_to_s

#: Tope de frecuencias por barrido (cada punto son cuatro resoluciones del MNA).
MAX_FRECUENCIAS = 200

#: Desviación relativa máxima entre los dos caminos.
TOLERANCIA = Decimal("1e-20")

_FINITAS = (TwoPortCategory.FINITE, TwoPortCategory.ZERO)


@dataclass(frozen=True)
class PuntoS:
    """S a una frecuencia, con el resultado del segundo camino."""

    frecuencia: Decimal
    s11: DecimalComplex
    s12: DecimalComplex
    s21: DecimalComplex
    s22: DecimalComplex
    segundo: str                   # «Z», «Y» o «» (sin segundo camino)
    desviacion: Decimal | None     # máx |S_ABCD − S_segundo| / máx(|S|, 1)


@dataclass(frozen=True)
class ParametrosS:
    """El barrido de S con su verificación."""

    z0: Decimal
    puntos: tuple                  # (PuntoS, ...)
    puntos_fallidos: tuple         # ((frecuencia, motivo), ...)
    reciproca: bool                # S12 = S21 en todos los puntos (a la tolerancia)
    avisos: tuple = ()
    status: str = "SOLVED"         # SOLVED | UNVERIFIED | UNSUPPORTED
    convencion: str = (
        "S con referencia Z0 real en las dos puertas (ondas de potencia de "
        "Kurokawa); puerta 1 = entrada, puerta 2 = salida; I entrando en "
        "cada puerta")


def _dc(valor) -> DecimalComplex:
    """El fasor del motor (exacto o decimal) como ``DecimalComplex``."""
    if isinstance(valor, DecimalComplex):
        return valor
    re, im = valor.re, valor.im
    ctx = make_context()
    return DecimalComplex(ctx.divide(Decimal(re.numerator), Decimal(re.denominator)),
                          ctx.divide(Decimal(im.numerator), Decimal(im.denominator)))


def _matriz(params):
    entradas = (params.a11, params.a12, params.a21, params.a22)
    if any(e.category not in _FINITAS for e in entradas):
        motivo = "; ".join(sorted({e.diagnostic for e in entradas
                                   if e.category not in _FINITAS}))
        return None, motivo or "alguna entrada no es finita"
    return tuple(_dc(e.value) for e in entradas), ""


def _inversa2(m11, m12, m21, m22):
    det = m11 * m22 - m12 * m21
    if det.is_zero_exact():
        return None
    return m22 / det, -m12 / det, -m21 / det, m11 / det


def _producto2(a, b):
    return (a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3],
            a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3])


def _s_desde_z(z, z0: DecimalComplex):
    """S = (Z − Z0·I)·(Z + Z0·I)⁻¹."""
    inv = _inversa2(z[0] + z0, z[1], z[2], z[3] + z0)
    if inv is None:
        return None
    return _producto2((z[0] - z0, z[1], z[2], z[3] - z0), inv)


def _s_desde_y(y, z0: DecimalComplex):
    """S = (I − Z0·Y)·(I + Z0·Y)⁻¹."""
    uno = DecimalComplex.one()
    zy = tuple(z0 * v for v in y)
    inv = _inversa2(uno + zy[0], zy[1], zy[2], uno + zy[3])
    if inv is None:
        return None
    return _producto2((uno - zy[0], -zy[1], -zy[2], uno - zy[3]), inv)


def _modulo(c: DecimalComplex) -> Decimal:
    return c.squared_modulus().sqrt()


def parametros_s(circuito, puerta1: tuple, puerta2: tuple, frecuencias,
                 z0=Decimal(50)) -> ParametrosS:
    """S(f) del circuito entre ``puerta1 = (nudo+, nudo−)`` y ``puerta2``."""
    z0 = Decimal(str(z0)) if not isinstance(z0, Decimal) else z0
    if not z0.is_finite() or z0 <= 0:
        raise EntradaInvalida(f"Z0 tiene que ser real y positiva, y es {z0}")
    frecuencias = tuple(Decimal(str(f)) for f in frecuencias)
    if not frecuencias or len(frecuencias) > MAX_FRECUENCIAS:
        raise EntradaInvalida(f"de 1 a {MAX_FRECUENCIAS} frecuencias")
    if any(not f.is_finite() or f <= 0 for f in frecuencias):
        raise EntradaInvalida("las frecuencias tienen que ser positivas")
    try:
        p1, p2 = PortDefinition(*puerta1), PortDefinition(*puerta2)
    except Exception as exc:  # noqa: BLE001 — el motivo lo da el motor
        raise EntradaInvalida(f"puertas mal definidas: {exc}") from exc
    z0c = DecimalComplex(z0, Decimal(0))
    puntos, fallidos, desde_y = [], [], []
    for f in frecuencias:
        texto_f = f"{f} Hz"
        try:
            abcd, motivo = _matriz(abcd_parameters(circuito, p1, p2, texto_f))
        except TwoPortError as exc:
            raise EntradaInvalida(str(exc)) from exc
        if abcd is None:
            # p. ej. una impedancia serie pura: con la puerta 2 en abierto la
            # corriente de prueba no tiene retorno. Si Y existe, S sale de Y,
            # pero entonces no queda un segundo camino independiente.
            y, _ = _matriz(y_parameters(circuito, p1, p2, texto_f))
            s_y = _s_desde_y(y, z0c) if y is not None else None
            if s_y is None:
                fallidos.append((f, f"ni ABCD ni Y son finitas: {motivo}"))
            else:
                puntos.append(PuntoS(f, *s_y, segundo="", desviacion=None))
                desde_y.append(f)
            continue
        try:
            s = abcd_to_s(make_abcd(*abcd), z0c)
        except ControlError as exc:
            fallidos.append((f, f"ABCD → S: {exc}"))
            continue
        principal = (s.s11, s.s12, s.s21, s.s22)
        segundo, otra = "", None
        z, _ = _matriz(z_parameters(circuito, p1, p2, texto_f))
        if z is not None:
            otra, segundo = _s_desde_z(z, z0c), "Z"
        if otra is None:
            y, _ = _matriz(y_parameters(circuito, p1, p2, texto_f))
            if y is not None:
                otra, segundo = _s_desde_y(y, z0c), "Y"
        desviacion = None
        if otra is not None:
            escala = max([Decimal(1)] + [_modulo(v) for v in principal])
            desviacion = max(_modulo(a - b) for a, b in zip(principal, otra)) / escala
        else:
            segundo = ""
        puntos.append(PuntoS(f, *principal, segundo=segundo, desviacion=desviacion))
    if not puntos:
        return ParametrosS(z0, (), tuple(fallidos), False,
                           avisos=("ningún punto tiene S finita",), status="UNSUPPORTED")
    reciproca = all(_modulo(p.s12 - p.s21) <= TOLERANCIA * max(Decimal(1), _modulo(p.s21))
                    for p in puntos)
    sin_segundo = [p.frecuencia for p in puntos if p.desviacion is None]
    malos = [p.frecuencia for p in puntos
             if p.desviacion is not None and p.desviacion > TOLERANCIA]
    avisos = []
    if desde_y:
        avisos.append(f"{len(desde_y)} punto(s) con la ABCD no medible: S sale de la "
                      "matriz Y y no tiene segundo camino independiente")
    if len(sin_segundo) > len(desde_y):
        avisos.append(f"{len(sin_segundo) - len(desde_y)} punto(s) sin segundo camino: "
                      "ni Z ni Y son finitas")
    if malos:
        avisos.append(f"{len(malos)} punto(s) donde los dos caminos difieren más de {TOLERANCIA}")
    if fallidos:
        avisos.append(f"{len(fallidos)} frecuencia(s) sin S finita (ver puntos_fallidos)")
    status = "SOLVED" if not (sin_segundo or malos) else "UNVERIFIED"
    return ParametrosS(z0, tuple(puntos), tuple(fallidos), reciproca,
                       avisos=tuple(avisos), status=status)
