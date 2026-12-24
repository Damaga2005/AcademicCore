# SPDX-License-Identifier: MIT
"""Recortadores y sujetadores con diodos (CI-DEV-18).

* ``calc_recortador``: característica de transferencia ``v_o(v_i)`` por tramos con los
  umbrales ``V_ref ± V_γ``, la forma de onda de una senoide y la fracción de periodo
  recortada.
* ``calc_sujetador``: nivel de continua que adquiere la señal en régimen permanente
  (``C`` serie + diodo a una referencia).

Segundo camino: el circuito se resuelve en cada punto con el enumerador de estados del
motor (``solve_piecewise``, exacto) y el sujetador se simula en el tiempo muestra a
muestra con la carga del condensador. Modelos del diodo: ideal, ``V_γ`` y ``V_γ + r_d``.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.calc_dispositivos import _q
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo, solve_piecewise
from academic_core.domain.circuits.math.trig import decimal_pi, decimal_sin
from academic_core.domain.circuits.units import Quantity, parse_unit

_TIPOS = ("positivo", "negativo", "doble")


def _frac(d: Decimal) -> Fraction:
    return Fraction(d)


def _v(valor: Decimal) -> Quantity:
    return Quantity(valor, parse_unit("V"))


def _r(valor: Decimal) -> Quantity:
    return Quantity(valor, parse_unit("ohm"))


def _modelo(ref: str, vg: Decimal, rd: Decimal) -> ModeloDiodo:
    if vg == 0 and rd == 0:
        return ModeloDiodo(ref, "IDEAL", Fraction(0), Fraction(0))
    if rd == 0:
        return ModeloDiodo(ref, "VGAMMA", _frac(vg), Fraction(0))
    return ModeloDiodo(ref, "VGAMMA_RS", _frac(vg), _frac(rd))


def _circuito(tipo: str, vin: Decimal, vref: Decimal, vref_neg: Decimal, r: Decimal) -> Circuit:
    c = Circuit("recortador")
    c.add(Component("V1", "V", _v(vin), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", _r(r), {"1": "in", "2": "out"}))
    if tipo in ("positivo", "doble"):
        c.add(Component("V2", "V", _v(vref), {"+": "p", "-": "0"}))
        c.add(Component("D1", "D", None, {"A": "out", "K": "p"}))
    if tipo in ("negativo", "doble"):
        c.add(Component("V3", "V", _v(vref_neg), {"+": "n", "-": "0"}))
        c.add(Component("D2", "D", None, {"A": "n", "K": "out"}))
    return c


registra(Calculadora(
    "CI-CALC-recortador", "dispositivos", "Recortador con diodos: transferencia y forma de onda",
    (("tipo", "txt"), ("Vref", "V"), ("Vref_neg", "V"), ("Vgamma", "V"), ("R", "ohm"),
     ("rd", "ohm"), ("Vp", "V")),
    ("umbral_pos", "umbral_neg", "tramos", "Vo_max", "Vo_min", "fraccion_recortada"),
    "diodo con V_γ (+ r_d); recortador positivo: conduce con v_o > V_ref + V_γ",
    "carga abierta; diodos con modelo a tramos",
    "enumeración exacta de estados del motor (solve_piecewise) en cada punto", "DE"))


def _transferencia(vin: Decimal, lp, ln, r: Decimal, rd: Decimal) -> Decimal:
    """``v_o`` para un ``v_i``; ``lp``/``ln`` son los umbrales (``None`` si no hay diodo)."""
    k = rd / (r + rd) if (r + rd) != 0 else Decimal(0)
    if lp is not None and vin > lp:
        return lp + (vin - lp) * k
    if ln is not None and vin < ln:
        return ln + (vin - ln) * k
    return vin


def _fraccion(a: Decimal) -> Decimal:
    """Fracción de periodo con ``sin φ > a`` (a = umbral/Vp)."""
    from academic_core.domain.circuits.math.trig import decimal_atan2, decimal_sqrt
    if a >= 1:
        return Decimal(0)
    if a <= -1:
        return Decimal(1)
    asin = decimal_atan2(a, decimal_sqrt(1 - a * a))
    return (decimal_pi() - 2 * asin) / (2 * decimal_pi())


def calc_recortador(tipo: str, vref: str = "0 V", vgamma: str = "0.7 V", r: str = "1 kohm",
                    rd: str = "0 ohm", vin: list | None = None, vp: str | None = None,
                    vref_neg: str | None = None):
    """Umbrales, tramos y valores de ``v_o``; con ``vp``, picos y fracción recortada."""
    calc = CALC["CI-CALC-recortador"]
    tp = tipo.strip().lower()
    if tp not in _TIPOS:
        raise EntradaInvalida("tipo: positivo, negativo o doble")
    Vr = _q(vref, "V", "Vref")
    Vn = _q(vref_neg, "V", "Vref_neg") if vref_neg is not None else Vr
    if tp == "doble" and vref_neg is None:
        raise EntradaInvalida("el recortador doble necesita Vref_neg")
    Vg = _q(vgamma, "V", "Vγ")
    R = _q(r, "ohm", "R")
    Rd = _q(rd, "ohm", "rd")
    if Vg < 0 or R <= 0 or Rd < 0:
        raise EntradaInvalida("Vγ ≥ 0, R > 0 y rd ≥ 0")
    puntos = [_q(v, "V", "vin") for v in (vin or [])]
    Vp = _q(vp, "V", "Vp") if vp is not None else None
    if Vp is not None and Vp <= 0:
        raise EntradaInvalida("Vp > 0")
    tr = Traza()
    with con_precision():
        lp = Vr + Vg if tp in ("positivo", "doble") else None
        ln = Vn - Vg if tp in ("negativo", "doble") else None
        if lp is not None and ln is not None and lp <= ln:
            raise EntradaInvalida("los umbrales se cruzan: el recortador doble no deja ventana")
        tramos = []
        if ln is not None:
            tramos.append(("D2 conduce", None, ln))
        tramos.append(("ambos cortados: v_o = v_i", ln, lp))
        if lp is not None:
            tramos.append(("D1 conduce", lp, None))
        valores = [(v, _transferencia(v, lp, ln, R, Rd)) for v in puntos]
        tr.anade("umbrales", "conduce D1 si v_o > V_ref + V_γ; conduce D2 si v_o < V_ref,neg − V_γ",
                 despues="; ".join(f"umbral {n} = {u} V" if u is not None else f"sin umbral {n}: falta ese diodo" for n, u in (("positivo", lp), ("negativo", ln))),
                 motivo="el diodo no conduce hasta que su tensión directa alcanza V_γ: el "
                        "nivel de recorte es la referencia más (o menos) esa caída")
        tr.anade("tramos", "función de transferencia por tramos",
                 despues="; ".join(f"{n}: " + (f"de {a} V a {b} V" if None not in (a, b) else f"desde {a} V" if a is not None
                                               else f"hasta {b} V" if b is not None else "siempre") for n, a, b in tramos),
                 motivo="en cada tramo el circuito es lineal: pendiente 1 si cortados y "
                        "r_d/(R+r_d) si conduce")
        picos = None
        if Vp is not None:
            vmax = _transferencia(Vp, lp, ln, R, Rd)
            vmin = _transferencia(-Vp, lp, ln, R, Rd)
            frac = Decimal(0)
            if lp is not None:
                frac += _fraccion(lp / Vp)
            if ln is not None:
                frac += _fraccion(ln / Vp * -1)        # sin φ < ln/Vp ⇔ sin(−φ) > −ln/Vp
            picos = {"Vo_max": vmax, "Vo_min": vmin, "fraccion_recortada": frac}
            tr.anade("onda", "senoide de pico V_p", despues=f"v_o entre {vmin} y {vmax} V; "
                     f"recortada el {frac * 100} % del periodo",
                     motivo="solo se recorta la parte de la senoide que supera el umbral")
    # segundo camino: el enumerador de estados del motor, exacto, en cada punto
    ok, det = True, "solve_piecewise coincide en todos los puntos"
    with con_precision():
        sonda = list(puntos)
        for umbral in (lp, ln):
            if umbral is not None:
                sonda += [umbral - Decimal("0.01"), umbral + Decimal("0.01")]
        if Vp is not None:
            sonda += [Vp, -Vp]
        for v in sonda:
            c = _circuito(tp, v, Vr, Vn, R)
            modelos = {}
            if tp in ("positivo", "doble"):
                modelos["D1"] = _modelo("D1", Vg, Rd)
            if tp in ("negativo", "doble"):
                modelos["D2"] = _modelo("D2", Vg, Rd)
            try:
                sol = solve_piecewise(c, modelos).solucion
                motor = sol.tension("out")
            except Exception as exc:                 # el motor no resolvió: no se esconde
                ok, det = False, f"solve_piecewise falló en v_i = {v}: {exc}"
                break
            esperado = _transferencia(v, lp, ln, R, Rd)
            if abs(Decimal(motor.numerator) / Decimal(motor.denominator) - esperado) > Decimal("1e-30"):
                ok, det = False, f"DIFIERE en v_i = {v}: motor {motor} frente a {esperado}"
                break
        if ok and picos is not None:
            n = 2000
            s = Decimal(0)
            for k in range(n):
                x = Vp * decimal_sin(2 * decimal_pi() * (Decimal(2 * k + 1) / (2 * n)))
                if (lp is not None and x > lp) or (ln is not None and x < ln):
                    s += 1
            if abs(s / n - picos["fraccion_recortada"]) > Decimal("2e-3"):
                ok, det = False, f"DIFIERE: fracción por muestreo {s / n}"
    return _res(calc, "v_o = v_i en la ventana; V_ref ± V_γ fuera",
                {"umbral_pos": lp, "umbral_neg": ln, "tramos": tramos, "valores": valores,
                 **(picos or {})},
                f"{tp}, Vref={vref}, Vγ={vgamma}, R={r}", tr, ok, det, "V",
                hipotesis=("carga abierta", "modelo de diodo a tramos"))


# ---------------------------------------------------------------------------
# Sujetador (clamper)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-sujetador", "dispositivos", "Sujetador de nivel con diodo y condensador",
    (("tipo", "txt"), ("Vp", "V"), ("Vgamma", "V"), ("Vref", "V")),
    ("Vc", "nivel", "Vo_max", "Vo_min", "desplazamiento"),
    "negativo: v_o,mín = V_ref − V_γ; positivo: v_o,máx = V_ref + V_γ",
    "régimen permanente; C grande, diodo con V_γ, sin carga",
    "simulación temporal muestra a muestra y estado del diodo con solve_piecewise", "DE"))


def calc_sujetador(tipo: str, vp: str, vgamma: str = "0.7 V", vref: str = "0 V"):
    """Tensión del condensador y excursión de salida en régimen permanente."""
    calc = CALC["CI-CALC-sujetador"]
    tp = tipo.strip().lower()
    if tp not in ("positivo", "negativo"):
        raise EntradaInvalida("tipo: positivo o negativo")
    Vp = _q(vp, "V", "Vp")
    Vg = _q(vgamma, "V", "Vγ")
    Vr = _q(vref, "V", "Vref")
    if Vp <= 0 or Vg < 0:
        raise EntradaInvalida("Vp > 0 y Vγ ≥ 0")
    tr = Traza()
    with con_precision():
        if tp == "negativo":
            nivel = Vr - Vg                       # el mínimo de v_o queda aquí
            vc = nivel + Vp
            vmax, vmin = vc + Vp, nivel
        else:
            nivel = Vr + Vg                       # el máximo de v_o queda aquí
            vc = nivel - Vp
            vmax, vmin = nivel, vc - Vp
        tr.anade("sujeta", "el diodo conduce en el pico y carga C hasta fijar ese pico",
                 despues=f"nivel fijado = {nivel} V, V_C = {vc} V",
                 motivo="C se carga a través del diodo en cada pico hasta que el diodo ya "
                        "no conduce: la señal queda desplazada, sin cambiar su forma")
        tr.anade("salida", "v_o = v_i + V_C", despues=f"v_o entre {vmin} y {vmax} V",
                 motivo="la excursión pico a pico se conserva (2V_p); solo cambia el nivel medio")
    ok, det = _sujetador_vs_motor(tp, Vp, Vg, Vr, vc, nivel)
    return _res(calc, "V_C = nivel − V_p (positivo) | nivel + V_p (negativo)",
                {"Vc": vc, "nivel": nivel, "Vo_max": vmax, "Vo_min": vmin,
                 "desplazamiento": vc, "media": vc},
                f"{tp}, Vp={vp}, Vγ={vgamma}, Vref={vref}", tr, ok, det, "V",
                hipotesis=("régimen permanente", "C grande", "sin carga"))


def _sujetador_vs_motor(tp, Vp, Vg, Vr, vc, nivel) -> tuple:
    with con_precision():
        # (1) simulación: C se carga cuando el diodo conduce; se parte de C descargado
        n, periodos = 400, 3
        dos_pi = 2 * decimal_pi()
        # La señal es periódica: sen(2πk/n) solo toma n valores distintos y se recorren
        # 3 periodos, así que se tabula una vez en vez de repetir 1200 senos a 50 cifras.
        senos = [decimal_sin(dos_pi * (Decimal(k) / n)) for k in range(n)]
        carga = Decimal(0)
        minimo = maximo = None
        for k in range(periodos * n):
            x = Vp * senos[k % n]
            salida = x + carga
            if tp == "negativo" and salida < nivel:
                carga += nivel - salida
                salida = nivel
            elif tp == "positivo" and salida > nivel:
                carga -= salida - nivel
                salida = nivel
            if k >= (periodos - 1) * n:
                minimo = salida if minimo is None else min(minimo, salida)
                maximo = salida if maximo is None else max(maximo, salida)
        ok = abs(carga - vc) <= Decimal("1e-20")
        # (2) estado del diodo en cada pico con el condensador como fuente de valor V_C
        for vin in (-Vp, Vp):
            c = Circuit("sujetador")
            c.add(Component("V1", "V", _v(vin), {"+": "in", "-": "0"}))
            c.add(Component("V4", "V", _v(vc), {"+": "out", "-": "in"}))
            c.add(Component("V2", "V", _v(Vr), {"+": "r", "-": "0"}))
            c.add(Component("R2", "R", _r(Decimal("1e-3")), {"1": "out", "2": "m"}))
            if tp == "negativo":
                c.add(Component("D1", "D", None, {"A": "r", "K": "m"}))
            else:
                c.add(Component("D1", "D", None, {"A": "m", "K": "r"}))
            try:
                sol = solve_piecewise(c, {"D1": _modelo("D1", Vg, Decimal(0))})
                est = sol.estados["D1"]
            except Exception as exc:
                return False, f"solve_piecewise no resolvió el sujetador: {exc}"
            pico_que_sujeta = (vin == -Vp) == (tp == "negativo")
            if pico_que_sujeta:
                # en el pico sujetado la corriente es nula: ON o OFF dan la misma salida
                v_out = vin + vc
                ok = ok and abs(v_out - nivel) <= Decimal("1e-20")
            else:
                ok = ok and est == "OFF"
    return ok, ("la simulación temporal y el estado del diodo en los picos coinciden" if ok else
                "DIFIERE: la simulación no converge al nivel esperado")


__all__ = ["calc_recortador", "calc_sujetador"]
