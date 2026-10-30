"""CI-7 (ola 12): las asintotas del Bode, desde el circuito.

El Bode del §17.5 se pide "con **asintotas superpuestas**" ✓.  Para dibujarlas
hace falta la forma factorizada de ``H(s)`` (las esquinas y la ganancia ✓), y
esa forma se construye aqui **encadenando motores que ya existen** ✓:

1. el **puente** circuito -> H(s) de control (``circuits.control_bridge`` ✓),
2. los **polos y ceros** de esa TF (``control.tf_to_zpk`` ✓),
3. la forma de Bode (``circuits.bode.FormaBode`` ✓) y sus asintotas
   (``circuits.bode.magnitud_asintotica`` ✓).

No se escribe ningun motor nuevo ✓: se conectan los que ya estan certificados ✓.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction


@dataclass(frozen=True)
class Asintota:
    """Una asintota de la magnitud: su pendiente en dB/decada y su arranque ✓."""

    pendiente: int          # dB por decada ✓
    intercepto: Decimal     # el valor en dB al_break de la recta ✓
    w_inicio: Decimal = Decimal(0)   # la frecuencia donde empieza ✓


@dataclass(frozen=True)
class ResultadoAsintotas:
    """Las asintotas de la magnitud de un circuito ✓."""

    asintotas: tuple = ()
    esquinas: tuple = ()        # las frecuencias de las esquinas ✓
    ganancia_db: Decimal = Decimal(0)
    detalle: str = ""
    status: str = "SOLVED"


def _frac_to_decimal(valor: Fraction) -> Decimal:
    return Decimal(valor.numerator) / Decimal(valor.denominator)


def forma_bode_de_circuito(circuito, entrada: str, salida: str, comun: str,
                           simbolos: dict | None = None):
    """La forma de Bode de un circuito: sus esquinas y su ganancia ✓.

    Devuelve ``(FormaBode, esquinas)`` ✓; lo que no se puede formar se declara
    con una excepcion ✓.
    """
    from academic_core.domain.engineering.control.tf import tf_to_zpk
    from academic_core.domain.engineering.circuits.bode import Esquina, FormaBode
    from academic_core.domain.engineering.circuits.control_bridge import (
        circuito_a_transferencia,
    )
    informe = circuito_a_transferencia(circuito, entrada, salida, comun,
                                      simodos=simbolos)
    if informe.estado != "SOLVED" or informe.loop is None:
        raise ValueError(informe.detail or informe.comprobacion or
                         "el puente no pudo formar la funcion de transferencia")
    zpk = tf_to_zpk(informe.loop)
    esquinas = []
    integradores = 0
    for polo in zpk.poles:
        if polo.im == 0 and polo.re == 0:
            integradores += 1
            continue
        esquinas.append(Esquina(w=Fraction(abs(polo.re)), orden=1, cero=False))
    for cero in zpk.zeros:
        if cero.im == 0 and cero.re == 0:
            continue
        esquinas.append(Esquina(w=Fraction(abs(cero.re)), orden=1, cero=True))
    # La ganancia: el cociente de los coeficientes principales ✓ (el limite
    # de alta frecuencia ✓), con los integradores aparte ✓.
    num = informe.loop.num.coeffs
    den = informe.loop.den.coeffs
    if not num or not den:
        raise ValueError("la transferencia no tiene coeficientes")
    k = Fraction(num[0]) / Fraction(den[0])
    if k == 0:
        raise ValueError("la ganancia de alta frecuencia es nula")
    forma = FormaBode(k=k, esquinas=tuple(esquinas), integradores=integradores)
    return forma, tuple(esquinas)


def asintotas_de_circuito(circuito, entrada: str, salida: str, comun: str,
                          simbolos: dict | None = None,
                          w_min: Decimal = Decimal("0.01"),
                          w_max: Decimal = Decimal("1000"),
                          pasos: int = 80) -> ResultadoAsintotas:
    """Las asintotas de la magnitud del circuito, listas para dibujar ✓.

    Se muestrea la asintota porinence de esquinas (``magnitud_asintotica`` ✓) y
    se arma la recta de cada tramo (pendiente constante y el punto donde
    empieza ✓) ✓.
    """
    forma, esquinas = forma_bode_de_circuito(circuito, entrada, salida, comun,
                                             simbolos)
    from academic_core.domain.engineering.circuits.bode import (
        magnitud_asintotica,
    )
    # El rango de frecuencias cubre las esquinas ✓: de una decada antes de la
    # primera a una despues de la ultima ✓ (si no, las pendientes de los
    # tramos no se ven ✓).
    if esquinas:
        w_min = min(e.w for e in esquinas) / 100
        w_max = max(e.w for e in esquinas) * 100
    else:
        w_min = Decimal("0.01")
        w_max = Decimal("1000")
    w_min = _frac_to_decimal(w_min)
    w_max = _frac_to_decimal(w_max)
    frecuencias = [w_min * (w_max / w_min) ** (Decimal(i) / Decimal(pasos - 1))
                    for i in range(pasos)]
    puntos = [(w, magnitud_asintotica(forma, w)) for w in frecuencias]
    rectas = []
    for (w0, v0), (w1, v1) in zip(puntos, puntos[1:]):
        if w1 <= w0:
            continue
        # La pendiente en dB por decada ✓: multiplo de 20 ✓ (un polo, un cero
        # o un par ✓), redondeado al multiplo mas cercano ✓.
        por_decada = (v1 - v0) / ((w1 / w0).ln() / Decimal(10).ln())
        pendiente = int(round(por_decada / 20) * 20)
        rectas.append(Asintota(pendiente, v0, w0))
    esquinas_w = tuple(_frac_to_decimal(e.w) for e in esquinas)
    return ResultadoAsintotas(
        asintotas=tuple(rectas),
        esquinas=esquinas_w,
        ganancia_db=magnitud_asintotica(forma, Fraction(1)),
        detalle=f"{len(esquinas)} esquinas",
    )
