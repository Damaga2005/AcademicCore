# SPDX-License-Identifier: MIT
"""CI-7: la trayectoria en la carta de Smith (§17.5).

Cuando la carga se mueve a lo largo de una **línea sin pérdidas**, su
coeficiente de reflexión ``Γ`` **rota** sobre el círculo de ROE ✓ (constante
``|Γ|`` ✓).  El motor de RF lo resuelve con el mismo mapa que el resto ✓
(``rf.smith.rotate_along_line`` ✓): aquí solo se le da la longitud eléctrica
``βl`` y se devuelven los puntos ✓.

Con la longitud eléctrica en grados ✓: el giro es ``−2·βl`` ✓.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.math.trig import make_context


@dataclass(frozen=True)
class PuntoTrayectoria:
    """Un punto de la trayectoria: la parte real y la imaginaria ✓."""

    re: Decimal
    im: Decimal
    longitud: Decimal = Decimal(0)   # la longitud eléctrica, en grados ✓


def trayectoria_smith(gamma_carga, beta_l: Decimal, pasos: int = 24) -> tuple:
    """Los puntos de la trayectoria de la carga al moverse en la línea ✓.

    ``beta_l`` es la longitud eléctrica en **grados** ✓; la carga se mueve de
    0 a ese punto ✓, que es lo que se ve en la carta cuando la longitud se
    barre ✓.
    """
    from academic_core.domain.circuits.math.decimal_complex import (
        DecimalComplex,
    )
    from academic_core.domain.circuits.rf.smith import rotate_along_line
    if pasos < 2:
        raise ValueError("la trayectoria necesita al menos dos puntos")
    ctx = make_context()
    total = Decimal(str(beta_l))
    pi = Decimal("3.14159265358979323846264338327950288")

    def fraccion_de(indice: int) -> Decimal:
        return total * Decimal(indice) / Decimal(pasos - 1)

    def directo(fraccion: Decimal) -> DecimalComplex:
        # La linea es sin perdidas: su constante de propagacion es j*beta ✓, y el
        # giro de Gamma es -2*beta*l ✓ (el motor lo hace con el mismo mapa ✓).
        beta_i = fraccion * pi / Decimal(180)
        return rotate_along_line(gamma_carga, DecimalComplex(Decimal(0), beta_i),
                                 Decimal(1), ctx)

    # CI-16 F11: evaluar `rotate_along_line` en cada punto cuesta un cos y un sin en
    # Decimal (~85 µs): 10 000 puntos tardaban ~0,85 s. Entre dos puntos el giro es
    # siempre el mismo, así que se multiplica por ese giro (una multiplicación compleja)
    # y se vuelve a la evaluación directa cada `_RESINCRONIZA` puntos y en el último,
    # para que el error de redondeo no se acumule. El primer punto, los resincronizados
    # y el último son los mismos `Decimal` que antes; los demás difieren en las últimas
    # cifras (medido el 2026-11-24 contra la evaluación directa: < 1,1e-23, también con
    # βl = 10⁶ grados; pruebas en `test_circuits_ci16_smith_trayectoria.py`).
    giro = rotate_along_line(DecimalComplex(Decimal(1), Decimal(0)),
                             DecimalComplex(Decimal(0), fraccion_de(1) * pi / Decimal(180)),
                             Decimal(1), ctx)
    gr, gi = giro.re, giro.im
    mul, suma, resta = ctx.multiply, ctx.add, ctx.subtract
    puntos = []
    re = im = Decimal(0)
    for indice in range(pasos):
        fraccion = fraccion_de(indice)
        if indice % _RESINCRONIZA == 0 or indice == pasos - 1:
            gamma = directo(fraccion)
            re, im = gamma.re, gamma.im
        else:
            re, im = resta(mul(re, gr), mul(im, gi)), suma(mul(re, gi), mul(im, gr))
        puntos.append(PuntoTrayectoria(re, im, fraccion))
    return tuple(puntos)


_RESINCRONIZA = 256

def gamma_admisible(z, z0):
    """El coeficiente de reflexion de **admitancia** (la carta en Y ✓).

    Es el motor de RF el que lo calcula (``rf.smith.y_to_gamma`` ✓, con su
    criterio certificado ✓) aplicado a la admitancia normalizada ``y = 1/z`` ✓.
    """
    from academic_core.domain.circuits.math.decimal_complex import (
        DecimalComplex,
    )
    from academic_core.domain.circuits.rf.smith import normalize, y_to_gamma
    z_norm = normalize(z, z0)
    if z_norm.is_zero_exact():
        raise ValueError("Z = 0 no tiene admancia finita")
    y_norm = DecimalComplex.one() / z_norm
    return y_to_gamma(y_norm)
