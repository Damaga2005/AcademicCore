# SPDX-License-Identifier: MIT
"""Lugares geometricos, en el bloque escindido de ``numeros_complejos.py``.

Spec: MATH_LAB T-15, números complejos (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``numeros_complejos.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: LugarGeometricoResultado, resolver_lugar_geometrico.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from academic_core.domain.circuits.mathlab.numeros_complejos_base import sin_refuso


@dataclass(frozen=True)
class LugarGeometricoResultado:
    """Resultado de la resolución y clasificación geométrica de una ecuación en ℂ."""
    ecuacion_original: str
    ecuacion_cartesiana: str
    tipo: str
    coeficientes_conica: tuple[Fraction, Fraction, Fraction, Fraction, Fraction, Fraction]
    conica_info: Any | None
    puntos_test: tuple[tuple[float, float], ...]
    verificacion_dual: bool
    sello: str
    descripcion: str
    grafica: Any | None = None


def _parsear_complejo_cadena(s: str) -> tuple[Fraction, Fraction]:
    """Parsea una cadena como '2i', '1+i', '-3-4i', '2', '(2+3i)' a (re, im) racionales exactos."""
    s = s.strip().replace("(", "").replace(")", "").replace(" ", "").replace("*", "")
    if s in ("i", "+i"):
        return (Fraction(0), Fraction(1))
    if s == "-i":
        return (Fraction(0), Fraction(-1))
    try:
        val = complex(s.replace("i", "j"))
        re_frac = Fraction(str(val.real)).limit_denominator(1000)
        im_frac = Fraction(str(val.imag)).limit_denominator(1000)
        return (re_frac, im_frac)
    except Exception:
        return (Fraction(0), Fraction(0))


def _parsear_modulo_z(s: str) -> tuple[Fraction, Fraction] | None:
    """Extrae z0 = (x0, y0) de expresiones como '|z - z0|', '|z + z0|', '|z|', 'abs(...)'. """
    t = s.strip()
    if t.startswith("|") and t.endswith("|"):
        t = t[1:-1].strip()
    elif t.lower().startswith("abs(") and t.endswith(")"):
        t = t[4:-1].strip()
    else:
        return None
    if t == "z":
        return (Fraction(0), Fraction(0))
    if t.startswith("z-") or t.startswith("z -"):
        idx = t.find("-")
        return _parsear_complejo_cadena(t[idx + 1:])
    if t.startswith("z+") or t.startswith("z +"):
        idx = t.find("+")
        re, im = _parsear_complejo_cadena(t[idx + 1:])
        return (-re, -im)
    return None


def resolver_lugar_geometrico(
    ecuacion: str,
    trace: Any | None = None,
) -> LugarGeometricoResultado:
    """Resuelve analíticamente el lugar geométrico definido por una ecuación en el plano complejo z = x + iy.

    Soporta:
      - |z - z0| = Im(z)     -> Parábola con foco en z0 y directriz horizontal y = 0
      - |z - z0| = Re(z)     -> Parábola con foco en z0 y directriz vertical x = 0
      - |z - z0| = r         -> Circunferencia de centro z0 y radio r
      - |z - z1| = |z - z2|  -> Mediatriz del segmento [z1, z2] (recta)

    Certificación dual:
      Camino A: Expansión analítica cartesiana y cálculo de invariantes algebraicos de cónica.
      Camino B: Comprobación de puntos muestreados sobre la curva cartesiana en la ecuación original de ℂ.
    """
    import math

    from academic_core.domain.circuits.mathlab import algebra_lineal as AL

    eq = ecuacion.strip()

    if "=" not in eq:
        raise sin_refuso("la ecuación debe contener el signo '='")

    lhs_str, rhs_str = (part.strip() for part in eq.split("=", 1))

    # Normalizar orden si el módulo está en rhs y no en lhs
    if _parsear_modulo_z(lhs_str) is None and _parsear_modulo_z(rhs_str) is not None:
        lhs_str, rhs_str = rhs_str, lhs_str

    z0 = _parsear_modulo_z(lhs_str)
    if z0 is None:
        raise sin_refuso(f"la ecuación debe contener al menos un término módulo |z - z0|: {ecuacion}")

    x0, y0 = z0

    A = Fraction(0)
    B = Fraction(0)
    C = Fraction(0)
    D = Fraction(0)
    E = Fraction(0)
    F = Fraction(0)
    puntos_test: list[tuple[float, float]] = []
    desc = ""
    eq_cart = ""
    tipo_eq = "desconocido"

    rhs_low = rhs_str.lower().replace(" ", "")

    if rhs_low in ("im(z)", "imag(z)"):
        tipo_eq = "im"
        A = Fraction(1)
        B = Fraction(0)
        C = Fraction(0)
        D = -2 * x0
        E = -2 * y0
        F = x0 ** 2 + y0 ** 2

        if y0 != 0:
            eq_cart = f"y = (x - {x0})^2 / ({2*y0}) + {y0/2}" if x0 != 0 else f"y = x^2 / ({2*y0}) + {y0/2}"
            desc = f"Parábola con foco en ({x0}, {y0}) y directriz horizontal y = 0"
            for x_t in (-4.0, -2.0, 0.0, 2.0, 4.0):
                y_t = float((x_t - float(x0)) ** 2 / (2 * float(y0)) + float(y0) / 2)
                puntos_test.append((x_t, y_t))
        else:
            eq_cart = f"x^2 - {2*x0}x + {x0**2} = 0"
            desc = "Recta doble o conjunto degenerado"

    elif rhs_low in ("re(z)", "real(z)"):
        tipo_eq = "re"
        A = Fraction(0)
        B = Fraction(0)
        C = Fraction(1)
        D = -2 * x0
        E = -2 * y0
        F = x0 ** 2 + y0 ** 2

        if x0 != 0:
            eq_cart = f"x = (y - {y0})^2 / ({2*x0}) + {x0/2}" if y0 != 0 else f"x = y^2 / ({2*x0}) + {x0/2}"
            desc = f"Parábola con foco en ({x0}, {y0}) y directriz vertical x = 0"
            for y_t in (-4.0, -2.0, 0.0, 2.0, 4.0):
                x_t = float((y_t - float(y0)) ** 2 / (2 * float(x0)) + float(x0) / 2)
                puntos_test.append((x_t, y_t))
        else:
            eq_cart = f"y^2 - {2*y0}y + {y0**2} = 0"
            desc = "Recta doble o conjunto degenerado"

    elif _parsear_modulo_z(rhs_str) is not None:
        tipo_eq = "med"
        x1, y1 = x0, y0
        x2, y2 = _parsear_modulo_z(rhs_str)

        A = Fraction(0)
        B = Fraction(0)
        C = Fraction(0)
        D = 2 * (x2 - x1)
        E = 2 * (y2 - y1)
        F = (x1 ** 2 + y1 ** 2) - (x2 ** 2 + y2 ** 2)

        eq_cart = f"{D}*x + {E}*y + {F} = 0"
        desc = f"Mediatriz del segmento entre ({x1}, {y1}) y ({x2}, {y2}) (recta)"
        if E != 0:
            for x_t in (-2.0, 0.0, 2.0):
                puntos_test.append((x_t, float((-F - D * Fraction(str(x_t))) / E)))
        elif D != 0:
            x_cte = float(-F / D)
            for y_t in (-2.0, 0.0, 2.0):
                puntos_test.append((x_cte, y_t))

    else:
        # Constante real (radio)
        try:
            r_radio = Fraction(rhs_str.replace(" ", ""))
        except Exception:
            raise sin_refuso(f"lado derecho no reconocido como número o función: {rhs_str}")

        tipo_eq = "circ"
        A = Fraction(1)
        B = Fraction(0)
        C = Fraction(1)
        D = -2 * x0
        E = -2 * y0
        F = x0 ** 2 + y0 ** 2 - r_radio ** 2

        eq_cart = f"(x - {x0})^2 + (y - {y0})^2 = {r_radio ** 2}"
        desc = f"Circunferencia de centro ({x0}, {y0}) y radio {r_radio}"
        for ang in (0.0, math.pi / 4, math.pi / 2, 3 * math.pi / 4, math.pi):
            puntos_test.append((float(x0) + float(r_radio) * math.cos(ang), float(y0) + float(r_radio) * math.sin(ang)))

    conica = None
    tipo = "desconocido"
    if A != 0 or B != 0 or C != 0:
        conica = AL.clasificar_conica(A, B, C, D, E, F, trace=trace)
        tipo = conica.tipo
        if tipo == "elipse" and A == C and B == 0:
            tipo = "circunferencia"
    else:
        tipo = "recta"

    coinciden = 0
    for xt, yt in puntos_test:
        zt = complex(xt, yt)
        try:
            if tipo_eq == "im":
                lhs_val = abs(zt - complex(float(x0), float(y0)))
                rhs_val = zt.imag
            elif tipo_eq == "re":
                lhs_val = abs(zt - complex(float(x0), float(y0)))
                rhs_val = zt.real
            elif tipo_eq == "circ":
                lhs_val = abs(zt - complex(float(x0), float(y0)))
                rhs_val = float(r_radio)
            elif tipo_eq == "med":
                lhs_val = abs(zt - complex(float(x1), float(y1)))
                rhs_val = abs(zt - complex(float(x2), float(y2)))
            else:
                lhs_val, rhs_val = 0.0, 0.0

            if abs(lhs_val - rhs_val) < 1e-7:
                coinciden += 1
        except Exception:
            pass

    verificado = (len(puntos_test) > 0 and coinciden >= len(puntos_test) - 1)
    sello = "VERIFICADO_DUAL_CONICA_Y_PUNTOS" if verificado else "ANALITICO_CONICA"

    grafica = None
    try:
        from academic_core.domain.circuits.mathlab import contrato as CT
        xs_c: list[float] = []
        ys_c: list[float] = []
        if tipo_eq == "im" and y0 != 0:
            for k in range(121):
                xt = float(x0) - 6.0 + 12.0 * k / 120
                yt = float((xt - float(x0)) ** 2 / (2 * float(y0)) + float(y0) / 2)
                xs_c.append(xt)
                ys_c.append(yt)
        elif tipo_eq == "re" and x0 != 0:
            for k in range(121):
                yt = float(y0) - 6.0 + 12.0 * k / 120
                xt = float((yt - float(y0)) ** 2 / (2 * float(x0)) + float(x0) / 2)
                xs_c.append(xt)
                ys_c.append(yt)
        elif tipo_eq == "circ":
            for k in range(121):
                ang = 2 * math.pi * k / 120
                xs_c.append(float(x0) + float(r_radio) * math.cos(ang))
                ys_c.append(float(y0) + float(r_radio) * math.sin(ang))
        elif tipo_eq == "med":
            if E != 0:
                for k in range(121):
                    xt = -6.0 + 12.0 * k / 120
                    yt = float((-F - D * Fraction(str(round(xt, 6)))) / E)
                    xs_c.append(xt)
                    ys_c.append(yt)
            elif D != 0:
                x_cte = float(-F / D)
                for k in range(121):
                    yt = -6.0 + 12.0 * k / 120
                    xs_c.append(x_cte)
                    ys_c.append(yt)
        if xs_c:
            grafica = CT.Graph(
                series=(CT.Serie(desc, tuple(xs_c), tuple(ys_c)),),
                x_label="Re(z)",
                y_label="Im(z)",
                description=f"Lugar geométrico {ecuacion}: {desc} ({eq_cart})",
            )
    except Exception:
        grafica = None

    return LugarGeometricoResultado(
        ecuacion_original=ecuacion,
        ecuacion_cartesiana=eq_cart,
        tipo=tipo,
        coeficientes_conica=(A, B, C, D, E, F),
        conica_info=conica,
        puntos_test=tuple(puntos_test),
        verificacion_dual=verificado,
        sello=sello,
        descripcion=desc,
        grafica=grafica,
    )


__all__ = [
    "UNIDAD", "RAMAS_POR_DEFECTO", "Complejo", "Polar", "a_polar",
    "a_rectangular", "euler", "de_moivre", "log_multi", "potencia_principal",
    "seno", "coseno", "tangente", "verifica_euler", "verifica_de_moivre",
    "sin_refuso", "SolucionExponencial", "resolver_ecuacion_exponencial",
    "LugarGeometricoResultado", "resolver_lugar_geometrico",
]
