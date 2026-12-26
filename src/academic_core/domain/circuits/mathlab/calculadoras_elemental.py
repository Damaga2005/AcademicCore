# SPDX-License-Identifier: MIT
"""Auditoría 2026-10-17: calculadoras elementales de §8.2 que faltaban.

Operaciones ``triangulo``, ``porcentajes``, ``impuestos`` y
``transformacion_grafica`` (ver :mod:`elemental`).

Spec: MATH_LAB §8.2 (`docs/labs/MATH_LAB.md`).
Incluye: Operaciones registradas en el contrato: triangulo, porcentajes, impuestos, transformacion_grafica.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import elemental as EL
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _finalizar,
    con_discrepancia,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _dict(peticion: C.Peticion, que: str) -> dict:
    e = peticion.entrada
    if not isinstance(e, dict):
        raise C.error("BAD_INPUT", f"se espera un diccionario para «{que}»")
    return e


def _ok(peticion, trace, exacto, metodo, detalle="", aproximado=None, grafica=None, avisos=()):
    return _finalizar(peticion, trace, exacto, aproximado=aproximado,
                      sello=V.Seal(V.VERIFIED, metodo, detalle), grafica=grafica,
                      avisos=tuple(avisos))


@con_discrepancia
def _triangulo(peticion: C.Peticion) -> C.Resultado:
    """``{"a": 5, "b": 7, "C": 60}`` (lados a, b, c; ángulos A, B, C en grados)."""
    e = _dict(peticion, "triangulo")
    trace = Trace()
    if e.get("calculo") == "razones":                          # {"calculo": "razones", "dato": "sen x", "vale": "3/5", "cuadrante": 2, "pide": "cos x, tan x"}
        from academic_core.domain.circuits.mathlab import razones_trigonometricas as RT

        pide = [q.strip() for q in str(e.get("pide") or "").split(",") if q.strip()]
        out = RT.razones(str(e.get("dato") or ""), e.get("vale"), e.get("cuadrante"), pide, trace)
        return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.VERIFIED, "cada razón, medida en el ángulo", ""))
    sols = EL.triangulo(e, trace)

    primero = str(e.get("pide") or "")

    def txt(t):
        if primero in ("a", "b", "c"):
            return "; ".join([f"{primero} = {t[primero]:.6g}", ", ".join(f"{k} = {t[k]:.6g}" for k in "abc" if k != primero),
                              ", ".join(f"{k} = {t[k]:.6g}°" for k in "ABC"), f"área = {t['area']:.6g}"])
        if primero == "área":
            return (f"área = {t['area']:.6g}; a = {t['a']:.6g}, b = {t['b']:.6g}, c = {t['c']:.6g}; A = {t['A']:.6g}°, "
                    f"B = {t['B']:.6g}°, C = {t['C']:.6g}°")
        return (f"a = {t['a']:.6g}, b = {t['b']:.6g}, c = {t['c']:.6g}; A = {t['A']:.6g}°, "
                f"B = {t['B']:.6g}°, C = {t['C']:.6g}°; área = {t['area']:.6g}")
    texto = " | ".join(f"triángulo {i + 1}: {txt(t)}" for i, t in enumerate(sols)) \
        if len(sols) > 1 else txt(sols[0])
    avisos = ("caso ambiguo: dos triángulos cumplen los datos",) if len(sols) > 1 else (f"Es un triángulo {_clase(sols[0], e)}",)
    return _ok(peticion, trace, texto, "teoremas del seno y del coseno",
               "suma de ángulos, seno, coseno y Herón comprobados",
               aproximado=sols[0]["area"], avisos=avisos)


def _clase(t: dict, dados: dict) -> str:
    """«rectángulo y escaleno»: con los tres lados dados se mira en exacto; si no, por los ángulos medidos."""
    from fractions import Fraction

    try:
        lados = sorted(Fraction(str(dados[k])) for k in "abc")
        falta = lados[0] ** 2 + lados[1] ** 2 - lados[2] ** 2
        iguales = 4 - len(set(lados))
    except (KeyError, ValueError, ZeroDivisionError):
        lados = sorted(t[k] for k in "abc")
        falta = 90 - max(t[k] for k in "ABC")
        falta = 0 if abs(falta) < 1e-9 else falta
        iguales = 3 if lados[2] - lados[0] < 1e-9 * lados[2] else 2 if min(lados[1] - lados[0], lados[2] - lados[1]) < 1e-9 * lados[2] else 1
    return ("rectángulo" if falta == 0 else "acutángulo" if falta > 0 else "obtusángulo") + {1: " y escaleno", 2: " e isósceles", 3: " y equilátero"}[iguales]


@con_discrepancia
def _porcentajes(peticion: C.Peticion) -> C.Resultado:
    """``{"calculo": "regla_tres", "a": 3, "b": 12, "c": 5, "tipo": "directa"}``,
    ``{"calculo": "variacion", "inicial": 80, "final": 100}`` o
    ``{"calculo": "encadenadas", "porcentajes": [20, -20]}``."""
    e = _dict(peticion, "porcentajes")
    calculo = str(e.get("calculo", "variacion"))
    trace = Trace()
    if calculo == "regla_tres":
        x = EL.regla_de_tres(e["a"], e["b"], e["c"], str(e.get("tipo", "directa")), trace)
        return _ok(peticion, trace, f"x = {x}", f"regla de tres {e.get('tipo', 'directa')}",
                   "proporción conservada", aproximado=float(x))
    if calculo == "parte":                                  # {"calculo": "parte", "parte": 20, "total": 80}
        p = EL.regla_de_tres(e["total"], 100, e["parte"], "directa", trace)
        return _ok(peticion, trace, f"{p} %", "la parte entre el total, por 100", "proporción conservada", aproximado=float(p))
    if calculo == "reparto":                                # {"calculo": "reparto", "total": 1000, "partes": [2, 3, 5], "inverso": false}
        rs = EL.reparto(e["total"], list(e["partes"]), bool(e.get("inverso")), trace)
        return _finalizar(peticion, trace, {f"Al {p}" if len(set(map(str, e["partes"]))) == len(rs) else f"Trozo {i}": str(r) for i, (p, r) in enumerate(zip(e["partes"], rs, strict=True), 1)}, aproximado=None,
                          sello=V.Seal(V.VERIFIED, "los trozos suman el total y guardan la proporción", ""))
    if calculo == "variacion":
        p = EL.variacion_porcentual(e["inicial"], e["final"], trace)
        return _ok(peticion, trace, f"{p} %", "variación porcentual",
                   "reconstruye el valor final", aproximado=float(p))
    if calculo == "crecimiento":                               # {"calculo": "crecimiento", "inicial": 1000, "factor": 2, "cada": 3, "tiempo": 12}
        from academic_core.domain.circuits.mathlab import crecimiento_por_factor as CF

        out = CF.calcula(e.get("inicial"), e.get("factor"), e.get("cada") or 1, e.get("tiempo"), e.get("final"), trace)
        return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.VERIFIED, "al deshacer la cuenta sale el dato", ""))
    if calculo == "enfriamiento":                              # {"calculo": "enfriamiento", "inicial": 90, "ambiente": 20, "momento": 10, "temperatura": 60, "tiempo": 20}
        from academic_core.domain.circuits.mathlab import enfriamiento_de_newton as EN

        out = EN.calcula(e.get("inicial"), e.get("ambiente"), trace, e.get("momento"), e.get("temperatura"), e.get("k"), e.get("tiempo"), e.get("final"))
        return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.VERIFIED, "integrando la ecuación paso a paso", ""))
    if calculo == "precio":                                    # {"calculo": "precio", "precio": 50, "porcentajes": [10, -10], "antes": false}
        from academic_core.domain.circuits.mathlab import precios_con_porcentajes as PP

        out = PP.calcula(e.get("precio"), e.get("porcentajes"), bool(e.get("antes")), trace, str(e.get("que") or "precio"))
        return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.VERIFIED, "al deshacer la cuenta sale el dato", ""))
    if calculo == "encadenadas":
        p = EL.encadenadas(e["porcentajes"], trace)
        return _ok(peticion, trace, f"variación total {p} %", "producto de factores",
                   "paso a paso sobre 100", aproximado=float(p))
    raise C.error("BAD_INPUT", f"cálculo desconocido: {calculo}")


@con_discrepancia
def _impuestos(peticion: C.Peticion) -> C.Resultado:
    """``{"base": 30000, "tramos": [[12450, 19], [20200, 24], [35200, 30], [null, 37]]}``."""
    e = _dict(peticion, "impuestos")
    trace = Trace()
    r = EL.impuestos(e["base"], e["tramos"], trace)
    texto = (f"cuota = {r['cuota']} ({float(r['cuota']):.2f}); tipo medio "
             f"{float(r['tipo_medio']):.4g} %; tipo marginal {r['tipo_marginal']} %")
    return _ok(peticion, trace, texto, "tramos marginales y cuota acumulada",
               f"un tipo único del {r['tipo_marginal']} % daría {float(r['tipo_unico_erroneo']):.2f}",
               aproximado=float(r["cuota"]))


@con_discrepancia
def _transformacion_grafica(peticion: C.Peticion) -> C.Resultado:
    """``{"f": "x^2", "a": -2, "b": 1, "c": 3, "d": 1}`` → g(x) = a·f(b·(x − c)) + d."""
    e = _dict(peticion, "transformacion_grafica")
    trace = Trace()
    var = str(e.get("var", "x"))
    r = EL.transformacion_grafica(e["f"], e.get("a", 1), e.get("b", 1), e.get("c", 0),
                                  e.get("d", 0), var, trace)
    xs = [-4 + 8 * k / 160 for k in range(161)]
    series = []
    for nombre, ex in (("f", r["f_expr"]), ("g", r["g_expr"])):
        pts = [(x, mvexpr_evaluacion_especiales.valor_real(ex, {var: x})) for x in xs]
        pts = [(x, y) for x, y in pts if y is not None]
        series.append(C.Serie(nombre, tuple(x for x, _ in pts), tuple(y for _, y in pts), ()))
    g = C.Graph(series=tuple(series), x_label=var, y_label="y",
                description="f y su transformada g")
    return _ok(peticion, trace, f"g({var}) = {r['g']}; " + "; ".join(r["pasos"]),
               "transformación paso a paso", "puntos de f llevados sobre g", grafica=g)


C.registrar("triangulo", _triangulo)
C.registrar("porcentajes", _porcentajes)
C.registrar("impuestos", _impuestos)
C.registrar("transformacion_grafica", _transformacion_grafica)
