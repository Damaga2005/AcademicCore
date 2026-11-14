# SPDX-License-Identifier: MIT
"""Plantilla ``gum-propagacion``: R = V/I con incertidumbre expandida (§15.3).

Se eligen V e I en valores «bonitos» y sus incertidumbres típicas (≈ 1–3 %);
se pide u_c por propagación (ley de propagación de GUM con coeficientes de
sensibilidad) y U = k·u_c con k = 2, **presentada** según el Anexo C. El nivel
sube la correlación relativa de las incertidumbres. Segundo camino: los
coeficientes de sensibilidad por **diferencias finitas centrales** en ``float``
(no las derivadas analíticas de la clave) y la presentación recomputada con
``Decimal``.
"""

from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal, localcontext

from academic_core.domain.circuits.exercises.templates import Plantilla, registra

VS = [Decimal(x) for x in ("5.00", "10.0", "12.0", "3.30", "24.0")]
IS = [Decimal(x) for x in ("2.00", "5.00", "10.0", "20.0", "1.00")]
REL = {1: ["0.01"], 2: ["0.01", "0.02"], 3: ["0.01", "0.02", "0.03"],
       4: ["0.005", "0.02", "0.05"], 5: ["0.002", "0.03", "0.08"]}


def _presenta(valor: Decimal, u: Decimal):
    with localcontext() as ctx:
        ctx.prec = 40
        return _presenta_(valor, u)


def _presenta_(valor: Decimal, u: Decimal):
    """Anexo C: U con 2 cifras si la primera es 1 o 2, si no con 1; valor al mismo decimal."""
    exp = u.adjusted()
    primera = int(f"{u:e}"[0])
    cifras = 2 if primera in (1, 2) else 1
    paso = Decimal(1).scaleb(exp - cifras + 1)
    ur = u.quantize(paso, rounding=ROUND_HALF_UP)
    if ur.adjusted() != exp:                  # el redondeo subió de orden (9,96 → 10)
        return _presenta_(valor, ur)
    vr = valor.quantize(paso, rounding=ROUND_HALF_UP)
    return vr, ur


def _genera(rng, nivel, trampas):
    with localcontext() as ctx:
        ctx.prec = 40
        return _genera_(rng, nivel, trampas)


def _genera_(rng, nivel, trampas):
    from academic_core.domain.circuits.exercises.tipos import presentacion
    for _ in range(100):
        v, i = rng.choice(VS), rng.choice(IS)
        uv = (v * Decimal(rng.choice(REL[nivel]))).quantize(Decimal("0.0001"))
        ui = (i * Decimal(rng.choice(REL[nivel]))).quantize(Decimal("0.0001"))
        r = v / i
        uc = ((uv / i) ** 2 + (v * ui / (i * i)) ** 2).sqrt()
        vr, ur = _presenta(r, 2 * uc)
        # el redondeo que sube de orden (9,96 → 10) puede romper la regla de cifras: se vuelve a sortear
        if not presentacion(str(vr), str(ur)):
            break
    else:                                                    # pragma: no cover
        raise ValueError("sin presentación válida")
    return {"enunciado": "Se mide una tensión V e intensidad I (incertidumbres típicas uV y uI, "
                         "no correlacionadas). Calcula R = V/I con su incertidumbre expandida "
                         "(k = 2), bien presentada.",
            "datos": {"V": f"{v} V", "I": f"{i} A", "uV": f"{uv} V", "uI": f"{ui} A"},
            "objetivos": [
                {"id": "r", "magnitud": "R", "unidad": "ohm", "puntos": 2, "formula": "R = V/I"},
                {"id": "uc", "magnitud": "uc", "unidad": "ohm", "puntos": 4, "arrastre": True,
                 "formula": "uc = sqrt((uV/I)*(uV/I)+(V*uI/(I*I))*(V*uI/(I*I)))", "tol": "1%",
                 "pista": "u_c² = (∂R/∂V·uV)² + (∂R/∂I·uI)²."},
                {"id": "res", "tipo": "incertidumbre", "puntos": 4, "unidad": "ohm",
                 "esperado": f"{vr} ohm", "U": f"{ur} ohm", "k": "2", "tol": "5%",
                 "exige_presentacion": True,
                 "pista": "U = k·u_c; 2 cifras si la primera es 1 o 2; el valor al mismo decimal."}],
            "dificultad": nivel, "bloque": "CI-SM-GUM"}


def _verifica(ej, crudo):
    v, i, uv, ui = (float(ej.datos[k].to_base()) for k in ("V", "I", "uV", "uI"))
    f = lambda a, b: a / b                                    # noqa: E731
    h = 1e-6
    cv = (f(v * (1 + h), i) - f(v * (1 - h), i)) / (2 * v * h)        # ∂R/∂V
    ci = (f(v, i * (1 + h)) - f(v, i * (1 - h))) / (2 * i * h)        # ∂R/∂I
    uc = math.hypot(cv * uv, ci * ui)
    ref_uc = float(ej.objetivo("uc").referencia)
    assert abs(ref_uc - uc) <= 1e-6 * uc, f"u_c: clave {ref_uc}, diferencias finitas {uc}"
    res = ej.objetivo("res")
    from academic_core.domain.circuits.exercises.tipos import presentacion
    txt_v = crudo["objetivos"][2]["esperado"].split()[0]
    txt_u = crudo["objetivos"][2]["U"].split()[0]
    assert presentacion(txt_v, txt_u) == [], f"presentación Anexo C: {presentacion(txt_v, txt_u)}"
    medio = 0.5 * 10 ** -len(txt_u.partition(".")[2])        # media unidad del último decimal
    assert abs(float(res.u) - 2 * uc) <= medio * 1.0000001, "U presentada: más de medio decimal de 2·u_c"
    assert abs(float(res.valor) - v / i) <= medio * 1.0000001, "valor central: más de medio decimal"


registra(Plantilla("gum-propagacion", 1, (), _genera, _verifica,
                   "incertidumbres relativas de V e I (1 % en el nivel 1; de 0,2 a 8 % en el 5)"))
