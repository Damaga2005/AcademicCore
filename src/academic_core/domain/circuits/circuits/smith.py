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

from academic_core.domain.engineering.math.trig import make_context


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
    from academic_core.domain.engineering.math.decimal_complex import (
        DecimalComplex,
    )
    from academic_core.domain.engineering.rf.smith import rotate_along_line
    if pasos < 2:
        raise ValueError("la trayectoria necesita al menos dos puntos")
    ctx = make_context()
    total = Decimal(str(beta_l))
    # La linea es sin perdidas: su constante de propagacion es j*beta ✓, y el
    # giro de Gamma es -2*beta*l ✓ (el motor lo hace con el mismo mapa ✓).
    puntos = []
    for indice in range(pasos):
        fraccion = total * Decimal(indice) / Decimal(pasos - 1)
        beta_i = fraccion * Decimal("3.14159265358979323846264338327950288") / Decimal(180)
        gamma = rotate_along_line(gamma_carga,
                                  DecimalComplex(Decimal(0), beta_i),
                                  Decimal(1), ctx)
        puntos.append(PuntoTrayectoria(gamma.re, gamma.im, fraccion))
    return tuple(puntos)

def gamma_admisible(z, z0):
    """El coeficiente de reflexion de **admitancia** (la carta en Y ✓).

    Es el motor de RF el que lo calcula (``rf.smith.y_to_gamma`` ✓, con su
    criterio certificado ✓) aplicado a la admitancia normalizada ``y = 1/z`` ✓.
    """
    from academic_core.domain.engineering.math.decimal_complex import (
        DecimalComplex,
    )
    from academic_core.domain.engineering.rf.smith import normalize, y_to_gamma
    z_norm = normalize(z, z0)
    if z_norm.is_zero_exact():
        raise ValueError("Z = 0 no tiene admancia finita")
    y_norm = DecimalComplex.one() / z_norm
    return y_to_gamma(y_norm)
