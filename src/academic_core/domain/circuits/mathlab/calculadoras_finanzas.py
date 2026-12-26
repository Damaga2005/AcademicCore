# SPDX-License-Identifier: MIT
"""ML-21: matemáticas financieras (§8.2 P).

Operación ``finanzas`` (contrato §5.9) con ``calculo``:
interes, tiempo, van, tir, anualidad, bono, futuro, payoff, crr,
black_scholes, vol_implicita, montecarlo, markowitz, frontera, sharpe_var.

Spec: MATH_LAB ML-21 (`docs/labs/MATH_LAB.md`).
Incluye: Operaciones registradas en el contrato: finanzas.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import finanzas as F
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


def _ok(peticion, trace, exacto, metodo, detalle="", aproximado=None, grafica=None,
        avisos=()):
    return _finalizar(peticion, trace, exacto, aproximado=aproximado,
                      sello=V.Seal(V.VERIFIED, metodo, detalle), grafica=grafica,
                      avisos=tuple(avisos))


_con_discrepancia = con_discrepancia


def _serie(nombre, xs, ys) -> C.Serie:
    return C.Serie(nombre, tuple(xs), tuple(ys), ())


def _grafica(series, xl, yl, desc):
    series = tuple(s for s in series if s.ys)
    return C.Graph(series=series, x_label=xl, y_label=yl, description=desc) if series else None


@_con_discrepancia
def _dinero(x: float) -> str:
    """Seis cifras se comen los céntimos de una cantidad grande y escriben «1e+06»."""
    return f"{x:.6g}" if abs(x) < 1e4 else f"{x:.2f}"


def _finanzas(peticion: C.Peticion) -> C.Resultado:
    e = _dict(peticion, "finanzas")
    calculo = str(e.get("calculo", "interes"))
    trace = Trace()

    if calculo == "interes":
        r = F.interes(e.get("C0", 1000), e.get("r", "0.05"), e.get("t", 10),
                      e.get("modo", "compuesto"), e.get("m", 1), trace)
        return _ok(peticion, trace, f"C = {_dinero(r['C'])}; TAE = {r['TAE'] * 100:.6g} %; Intereses = {r['C'] - float(Fraction(str(e.get('C0', 1000)))):.2f}",
                   "interés", f"TAE = {r['TAE'] * 100:.6g} %")
    if calculo == "tiempo":
        r = F.despejar_tiempo(e.get("C0", 1000), e.get("C", 2000),
                              e.get("r", "0.05"), e.get("modo", "compuesto"),
                              e.get("m", 1), trace)
        return _ok(peticion, trace, f"t = {r['t']:.6g}",
                   "despeje con ln", f"t = {r['t']:.6g}")
    if calculo == "tae":
        r = F.interes(1, e.get("r", "0.05"), 1, "compuesto", e.get("m", 12), trace)
        return _ok(peticion, trace, f"TAE = {r['TAE'] * 100:.6g} %", "un año de capitalización", f"1 € se hace {r['C']:.10g} € en un año")
    if calculo == "van":
        r = F.van(e.get("flujos", []), e.get("r", "0.05"), trace)
        return _ok(peticion, trace, f"VAN = {_dinero(r['VAN'])}",
                   "VAN por línea temporal", f"VAN = {_dinero(r['VAN'])}")
    if calculo == "tir":
        r = F.tir(e.get("flujos", []), trace)
        return _ok(peticion, trace, f"TIR = {r['TIR']:.6g}; En tanto por ciento = {r['TIR'] * 100:.6g} %",
                   "TIR por bisección", "VAN(TIR) = 0")
    if calculo == "anualidad":
        m = int(e.get("m") or 1)                             # con m pagos al año, r es el nominal anual y n los años
        if m < 1:
            raise C.error("BAD_INPUT", "los pagos al año tienen que ser 1 o más")
        r = F.anualidad(e.get("A", 10000), str(Fraction(str(e.get("r", "0.05"))) / m), str(Fraction(str(e.get("n", 10))) * m), trace)
        return _ok(peticion, trace,
                   f"cuota = {r['cuota']:.2f}; intereses = {r['intereses']:.2f}; Total pagado = {r['total']:.2f}",
                   "amortización", f"total {_dinero(r['total'])}")
    if calculo == "bono":
        r = F.bono(e.get("flujos", []), e.get("y", "0.05"), trace)
        return _ok(peticion, trace,
                   f"P = {_dinero(r['P'])}; D = {r['duracion']:.6g}",
                   "bono", f"D = {r['duracion']:.6g}")
    if calculo == "futuro":
        r = F.futuro(e.get("S0", 100), e.get("r", "0.05"), e.get("T", 1),
                     trace)
        return _ok(peticion, trace, f"F = {_dinero(r['F'])}",
                   "futuro por arbitraje", f"F = S₀·e^rT = {_dinero(r['F'])}")
    if calculo == "payoff":
        r = F.payoff(e.get("S", 100), e.get("K", 100), e.get("tipo", "call"),
                     trace)
        return _ok(peticion, trace, f"payoff = {_dinero(r['payoff'])}",
                   "payoff europeo", "")
    if calculo == "crr":
        r = F.crr(e.get("S0", 100), e.get("K", 100), e.get("r", "0.05"),
                  e.get("sigma", "0.2"), e.get("T", 1), e.get("n", 100),
                  e.get("tipo", "call"), bool(e.get("americana", False)),
                  trace)
        return _ok(peticion, trace, f"precio = {r['precio']:.6g}",
                   "árbol CRR", f"q = {r['q']:.6g} sin arbitraje")
    if calculo == "black_scholes":
        r = F.black_scholes(e.get("S0", 100), e.get("K", 100),
                            e.get("r", "0.05"), e.get("sigma", "0.2"),
                            e.get("T", 1), e.get("tipo", "call"), trace,
                            q=e.get("q", 0), dividendos=e.get("dividendos"))
        return _ok(peticion, trace,
                   f"C = {r['precio']:.6g}; Δ = {r['delta']:.6g}",
                   "Black-Scholes", "paridad put-call comprobada")
    if calculo == "vol_implicita":
        r = F.vol_implicita(e.get("precio", 10), e.get("S0", 100),
                            e.get("K", 100), e.get("r", "0.05"),
                            e.get("T", 1), e.get("tipo", "call"), trace)
        return _ok(peticion, trace, f"σ = {r['sigma']:.6g}",
                   "volatilidad implícita", "Newton sobre vega > 0")
    if calculo == "montecarlo":
        r = F.montecarlo_opcion(e.get("S0", 100), e.get("K", 100),
                                e.get("r", "0.05"), e.get("sigma", "0.2"),
                                e.get("T", 1), int(e.get("N", 20000)),
                                int(e.get("semilla", 7)),
                                e.get("tipo", "call"), trace)
        bs = F.black_scholes(e.get("S0", 100), e.get("K", 100),
                             e.get("r", "0.05"), e.get("sigma", "0.2"),
                             e.get("T", 1), e.get("tipo", "call"), Trace())
        g = _grafica([], "", "", "")
        det = f"{r['precio']:.6g} ± {r['error']:.3g} (exacto {bs['precio']:.6g})"
        if abs(r["precio"] - bs["precio"]) > 3 * r["error"] + 1e-9:
            return _finalizar(peticion, trace, det, aproximado=r["precio"],
                              sello=V.Seal(V.DISCREPANT, "MC fuera del exacto",
                                           det), grafica=g)
        return _ok(peticion, trace, det, "Monte Carlo sembrado",
                   "cae en el intervalo exacto", grafica=g)
    if calculo == "markowitz":
        if e.get("cortos", True) is False:
            r = F.markowitz_sin_cortos(e.get("mu", []), e.get("Sigma", []), e.get("m"), trace)
            pesos = ", ".join(str(w) for w in r["w"])
            return _ok(peticion, trace,
                       f"w = ({pesos}); μₚ = {float(r['mu_p']):.6g}; "
                       f"σₚ² = {float(r['var_p']):.6g}",
                       "Markowitz sin cortos (KKT con w ≥ 0)",
                       "w ≥ 0, wᵀ1 = 1 y multiplicadores ≥ 0, exacto en ℚ")
        r = F.markowitz(e.get("mu", []), e.get("Sigma", []), e.get("m"),
                        trace)
        return _ok(peticion, trace,
                   f"μₚ = {float(r['mu_p']):.6g}; σₚ² = {float(r['var_p']):.6g}",
                   "Markowitz (KKT lineal)", "wᵀ1 = 1; 2Σw = λ1 + μμᵀ")
    if calculo == "frontera":
        r = F.frontera_eficiente(e.get("mu", []), e.get("Sigma", []),
                                 int(e.get("puntos", 15)), trace)
        pts = r["frontera"]
        g = _grafica([_serie("frontera eficiente",
                             [float(math.sqrt(v)) for _, v in pts],
                             [float(m) for m, _ in pts])],
                     "σₚ", "μₚ", "frontera eficiente (σ frente a μ)")
        return _ok(peticion, trace,
                   f"{len(pts)} puntos; μ de {float(pts[0][0]):.4g} a "
                   f"{float(pts[-1][0]):.4g}",
                   "frontera por barrido de m", "σ² monótona creciente", grafica=g)
    if calculo == "sharpe_var":
        r = F.sharpe_var(e.get("mu", 0), e.get("var", 1), e.get("rf", 0),
                         e.get("alpha", "0.05"), trace)
        return _ok(peticion, trace,
                   f"Sharpe = {r['sharpe']:.6g}; VaR = {r['VaR']:.6g}",
                   "Sharpe y VaR", f"VaR = {r['VaR']:.6g}")
    raise C.error("BAD_INPUT", f"cálculo desconocido: {calculo}")


C.registrar("finanzas", _finanzas)
