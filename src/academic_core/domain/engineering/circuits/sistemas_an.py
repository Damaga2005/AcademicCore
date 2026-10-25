# SPDX-License-Identifier: MIT
"""PLL, convertidores y muestreo (CI-AN-50/52/54/55/56).

* ``calc_pll``                 AN-50: PLL de segundo orden con filtro de retardo, rangos y respuesta temporal.
* ``calc_dac``                 AN-52: DAC R-2R y ponderado, con errores por tolerancia (superposición exacta).
* ``calc_inl_dnl``             AN-54: INL/DNL, códigos perdidos y monotonicidad desde una tabla.
* ``calc_antialias``           AN-55: frecuencia de plegado, alias y orden del filtro antialiasing.
* ``calc_interruptor_sh``      AN-56: error por R_on, droop, tiempo de adquisición, inyección de carga y feedthrough.
"""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit
from academic_core.domain.engineering.circuits import _mnaut as M
from academic_core.domain.engineering.circuits.calc_dispositivos import _num, _q
from academic_core.domain.engineering.circuits.calculadoras import CALC, Calculadora, _res, registra
from academic_core.domain.engineering.circuits.canonicos import gauss
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, Traza, con_precision
from academic_core.domain.engineering.circuits.etapas import _cerca, _dec
from academic_core.domain.engineering.math.trig import decimal_atan2, decimal_pi, decimal_sin, decimal_sqrt

D0 = Decimal(0)


# ---------------------------------------------------------------------------
# AN-50: PLL
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-pll", "analogico", "PLL de segundo orden con filtro de retardo RC",
    (("Kd", "V/rad"), ("Ko", "rad/s/V"), ("tau", "s"), ("N", "1"), ("theta_max", "rad")),
    ("Kv", "wn", "fn", "zeta", "hold", "sobreimpulso", "t_establecimiento"),
    "K_v = K_dK_o; F = 1/(1+sτ): ω_n = √(K_v/(Nτ)), ζ = ½·√(N/(K_vτ)); hold = K_vθ_max; M_p = e^{−πζ/√(1−ζ²)}",
    "detector sinusoidal (θ_max = π/2) y lazo lineal para señales pequeñas; sin retardos adicionales",
    "integración RK4 del lazo (lineal y con detector sen θ_e): sobreimpulso medido y frontera del rango de enganche", "AN"))


def calc_pll(kd: str, ko: str, tau: str, n: str = "1", theta_max: str = "1.5707963267948966", simula: bool = True,
             detector: str = "triangular"):
    """Parámetros del lazo, sobreimpulso y rango de enganche, contrastados con la simulación del lazo."""
    calc = CALC["CI-CALC-pll"]
    Kd, Ko, Tau = _num(kd.replace("V/rad", "").strip(), "Kd"), _num(ko.replace("rad/s/V", "").strip(), "Ko"), _q(tau, "s", "tau")
    N, Th = _num(n, "N"), _num(theta_max, "theta_max")
    if min(Kd, Ko, Tau, N, Th) <= 0:
        raise EntradaInvalida("Kd, Ko, τ, N y θ_max deben ser > 0")
    pi = decimal_pi()
    det_ = detector.strip().lower()
    if det_ not in ("triangular", "senoidal"):
        raise EntradaInvalida("detector: triangular (XOR/PFD, lineal hasta θ_max) o senoidal (multiplicador)")
    tr = Traza()
    with con_precision():
        Kv = Kd * Ko
        wn = decimal_sqrt(Kv / (N * Tau))
        zeta = decimal_sqrt(N / (Kv * Tau)) / 2
        fn = wn / (2 * pi)
        hold = Kv * Th if det_ == "triangular" else Kv        # senoidal: V_d = K_d·sen θ_e ⇒ máximo K_d, no K_dθ_max
        if zeta < 1:
            mp = (-pi * zeta / decimal_sqrt(1 - zeta * zeta)).exp()
            ts = 4 / (zeta * wn)
        else:
            mp, ts = D0, None
        t_lock = 2 * pi / wn
        out = {"detector": det_, "Kv": Kv, "wn": wn, "fn": fn, "zeta": zeta, "hold": hold, "hold_Hz": hold / (2 * pi), "sobreimpulso": mp,
               "t_establecimiento": ts, "t_lock": t_lock}
        tr.anade("lazo", "ω_n = √(K_v/(Nτ)); ζ = ½√(N/(K_vτ))", despues=f"K_v = {Kv}, ω_n = {wn} rad/s ({fn} Hz), ζ = {zeta}",
                 motivo="el filtro RC de primer orden convierte el lazo en un sistema de segundo orden")
        tr.anade("rangos", "hold = K_v·θ_max", despues=f"{hold} rad/s ({hold / (2 * pi)} Hz); captura menor",
                 motivo="el enganche se pierde cuando el error de fase estático supera θ_max")
    ok, det = True, ""
    if simula:
        with con_precision():
            pasos_por_ciclo = 400
            h = (2 * pi / wn) / pasos_por_ciclo
            # (1) paso de fase pequeño en el lazo lineal: sobreimpulso
            def paso_lineal(T_fin):
                vf, th, t = D0, D0, D0
                th_in = Decimal("0.01")
                mx = D0
                n_pasos = int(T_fin / h)
                f = lambda vf_, th_: ((Kd * (th_in - th_ / N) - vf_) / Tau, Ko * vf_)
                for _ in range(n_pasos):
                    k1 = f(vf, th); k2 = f(vf + h / 2 * k1[0], th + h / 2 * k1[1])
                    k3 = f(vf + h / 2 * k2[0], th + h / 2 * k2[1]); k4 = f(vf + h * k3[0], th + h * k3[1])
                    vf += h / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]); th += h / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
                    mx = max(mx, th / N)
                return mx / th_in - 1
            if zeta < 1:
                mp_sim = paso_lineal(6 * 2 * pi / wn)
                err = abs(mp_sim - mp)
                ok = ok and err <= Decimal("1e-4")
                det = f"RK4 del lazo lineal: sobreimpulso {mp_sim} frente a {mp}"
                out["sobreimpulso_sim"] = mp_sim
            # (2) rango de enganche con detector sinusoidal: rampa lenta de frecuencia (adiabática) hasta frac·hold
            def pd(x):
                """Característica del detector: senoidal, o lineal con pliegue triangular hasta ±θ_max."""
                if det_ == "senoidal":
                    return decimal_sin(x)
                # reducción a [−π, π] y pliegue: lineal hasta θ_max y simétrica fuera
                y = x - 2 * pi * (x / (2 * pi)).to_integral_value(rounding="ROUND_HALF_EVEN")
                if abs(y) <= Th:
                    return y
                return (pi - abs(y)) * (1 if y > 0 else -1) if Th == pi / 2 else Th * (1 if y > 0 else -1)
            def tracks(frac, periodos=120):
                dw_final = frac * hold
                vf, th, th_i = D0, D0, D0
                n_pasos = int(periodos * 2 * pi / wn / h)
                for k in range(n_pasos):
                    th_i += dw_final * Decimal(k) / n_pasos * h           # θ_i = ∫Δω dt con Δω creciente
                    g = lambda vf_, th_: ((Kd * pd(th_i - th_ / N) - vf_) / Tau, Ko * vf_)
                    k1 = g(vf, th); k2 = g(vf + h / 2 * k1[0], th + h / 2 * k1[1])
                    k3 = g(vf + h / 2 * k2[0], th + h / 2 * k2[1]); k4 = g(vf + h * k3[0], th + h * k3[1])
                    vf += h / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]); th += h / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
                return abs(th_i - th / N) < (Th if det_ == "triangular" else pi / 2) * Decimal("1.0001") + Decimal("0.01")
            try:
                dentro, fuera = tracks(Decimal("0.9")), tracks(Decimal("1.2"))
                ok = ok and dentro and not fuera
                det += f"; rampa lenta de frecuencia: sigue a 0,9·hold ({dentro}) y se desengancha a 1,2·hold ({not fuera})"
                out["engancha_0.9"], out["engancha_1.2"] = dentro, not fuera
            except Exception as exc:
                ok = False
                det += f"; la simulación del rango falló: {exc}"
        if not ok:
            det = "DIFIERE: " + det
    else:
        det = "sin simulación (simula=False): fórmulas directas"
    return _res(calc, "ω_n = √(K_v/(Nτ)); ζ = ½√(N/(K_vτ))", out, f"Kd={kd}, Ko={ko}, τ={tau}, N={n}", tr, ok, det, "rad/s",
                hipotesis=("lazo lineal para señales pequeñas", "detector sinusoidal"))


# ---------------------------------------------------------------------------
# AN-52: DAC
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-dac", "analogico", "DAC R-2R y ponderado: salida, LSB y errores por tolerancia",
    (("tipo", "r2r|ponderado"), ("N", "bits"), ("D", "código"), ("Vref", "V"), ("tol", "lista de desviaciones")),
    ("Vo", "LSB", "Vfs", "INL_max", "DNL_max", "pesos"),
    "V_o = −V_ref·D/2^N (R-2R inversor); ponderado: V_o = −V_refΣ b_k·2^k/2^N·(R_f/R_{N−1}…)",
    "interruptores ideales; escalera sin carga (buffer de ganancia −1); linealidad por superposición exacta",
    "nodal exacto en Fraction del ladder con las resistencias desviadas y recuento de INL/DNL con los 2^N códigos", "AN"))


def _escalera_pesos(N, R, desv):
    """Peso exacto de cada bit en la salida de la escalera R-2R en vacío (Fraction).

    Nudos 0…N−1 (0 = LSB). Rama serie R entre k y k+1; pata 2R de cada nudo hasta el interruptor; terminación 2R
    en el nudo 0 a masa. ``desv``: dict de desviaciones relativas por resistencia.
    """
    F = Fraction
    R = F(R)
    pesos = []
    for bit in range(N):
        A = [[F(0)] * N for _ in range(N)]
        b = [F(0)] * N
        for k in range(N):
            g_leg = 1 / (2 * R * (1 + F(desv.get(("leg", k), 0))))
            A[k][k] += g_leg
            if k == bit:
                b[k] += g_leg                                       # el bit en 1 conecta la pata a V_ref = 1
            if k + 1 < N:
                g = 1 / (R * (1 + F(desv.get(("ser", k), 0))))
                A[k][k] += g; A[k + 1][k + 1] += g; A[k][k + 1] -= g; A[k + 1][k] -= g
        A[0][0] += 1 / (2 * R * (1 + F(desv.get(("term", 0), 0))))  # terminación del LSB
        pesos.append(gauss(A, b)[N - 1])
    return pesos


def _pesos_ponderado(N, R, Rf, desv):
    """Peso de cada bit del DAC de resistencias ponderadas: R_f/R_k con R_k = R·2^(N−1−k)·(1+δ_k)."""
    F = Fraction
    return [F(Rf) / (F(R) * 2 ** (N - 1 - k) * (1 + F(desv.get(("w", k), 0)))) for k in range(N)]


def calc_dac(tipo: str, n_bits: str, vref: str, codigo: str | None = None, r: str = "10 kohm", rf: str | None = None,
             desviaciones: dict | None = None, tol: str | None = None, semilla: str = "1"):
    """Salida ideal y, con tolerancias, pesos reales, INL y DNL; ``tol`` busca esquinas aleatorias sembradas."""
    calc = CALC["CI-CALC-dac"]
    tp = tipo.strip().lower()
    if tp not in ("r2r", "ponderado"):
        raise EntradaInvalida("tipo: r2r o ponderado")
    N = int(_num(n_bits, "N"))
    Vref, R = _q(vref, "V", "Vref"), _q(r, "ohm", "R")
    if not (1 <= N <= 12) or min(Vref, R) <= 0:
        raise EntradaInvalida("1 ≤ N ≤ 12, Vref > 0 y R > 0")
    Rf = _q(rf, "ohm", "Rf") if rf else R / 2             # R_f = R/2 da los pesos binarios 2^(k−N)
    D = int(_num(codigo, "código")) if codigo is not None else None
    if D is not None and not (0 <= D < 2 ** N):
        raise EntradaInvalida(f"el código debe estar en [0, {2 ** N - 1}]")
    desv = {k: Fraction(Decimal(str(v))) for k, v in (desviaciones or {}).items()}
    tr = Traza()
    with con_precision():
        LSB = Vref / 2 ** N
        out: dict = {"LSB": LSB, "Vfs": Vref * (2 ** N - 1) / 2 ** N}
        ganancia = Fraction(1) if tp == "r2r" else Fraction(2 * Rf) / Fraction(R)       # escala del ponderado respecto de binario
        w_ideal = [Fraction(1, 2 ** (N - k)) * ganancia for k in range(N)]
        real = _escalera_pesos(N, R, desv) if tp == "r2r" else _pesos_ponderado(N, R, Rf, desv)
        if D is not None:
            vo_ideal = -Vref * D / 2 ** N * _dec(ganancia)
            out["Vo"] = vo_ideal
            out["Vo_magnitud"] = -vo_ideal
            tr.anade("salida", "V_o = −V_ref·D/2^N", despues=f"D = {D}: V_o = {vo_ideal} V (LSB = {LSB} V)",
                     motivo="cada bit aporta V_ref/2^(N−k) a la salida")
        vals = [sum((real[b_] for b_ in range(N) if (c >> b_) & 1), Fraction(0)) for c in range(2 ** N)]
        lsb_real = (vals[-1] - vals[0]) / (2 ** N - 1)
        inl = [(vals[c] - vals[0]) / lsb_real - c for c in range(2 ** N)]
        dnl = [(vals[c + 1] - vals[c]) / lsb_real - 1 for c in range(2 ** N - 1)]
        out.update({"pesos": [_dec(x) for x in real], "INL_max": _dec(max(abs(x) for x in inl)),
                    "DNL_max": _dec(max(abs(x) for x in dnl)), "monotono": all(x > -1 for x in dnl)})
        if D is not None and desv:
            out["Vo_real"] = -Vref * _dec(vals[D])
            out["error_codigo_LSB"] = (_dec(vals[D]) - _dec(Fraction(D, 2 ** N) * ganancia)) * 2 ** N
        if tol is not None:
            T = Fraction(Decimal(tol))
            if not (0 < T < 1):
                raise EntradaInvalida("0 < tol < 1")
            import random
            rnd = random.Random(int(_num(semilla, "semilla")))
            claves = ([("ser", k) for k in range(N - 1)] + [("leg", k) for k in range(N)] + [("term", 0)]) if tp == "r2r" \
                else [("w", k) for k in range(N)]
            peor_inl = peor_dnl = Fraction(0)
            for _ in range(400):
                d = {k: T * rnd.choice((-1, 1)) for k in claves}
                wr = _escalera_pesos(N, R, d) if tp == "r2r" else _pesos_ponderado(N, R, Rf, d)
                vv = [sum((wr[b_] for b_ in range(N) if (c >> b_) & 1), Fraction(0)) for c in range(2 ** N)]
                lsb_ = (vv[-1] - vv[0]) / (2 ** N - 1)
                peor_inl = max(peor_inl, max(abs((vv[c] - vv[0]) / lsb_ - c) for c in range(2 ** N)))
                peor_dnl = max(peor_dnl, max(abs((vv[c + 1] - vv[c]) / lsb_ - 1) for c in range(2 ** N - 1)))
            out["INL_peor_esquina_hallada"], out["DNL_peor_esquina_hallada"] = _dec(peor_inl), _dec(peor_dnl)
            out["nota_peor_caso"] = "cota INFERIOR del peor caso (400 esquinas aleatorias sembradas); el exacto pide 2^(#R) casos"
    # segundo camino
    ok, det = True, ""
    with con_precision():
        if tp == "r2r" and not desv:
            ok = all(_cerca(_dec(real[b_]), _dec(w_ideal[b_]), Decimal("1e-30")) for b_ in range(N))
            det = "el nodal exacto de la escalera sin tolerancias da los pesos binarios 2^(k−N)"
        elif tp == "r2r":
            ok = _verifica_escalera(N, R, desv, real)
            det = "la escalera desviada coincide con el análisis por Thévenin en cascada (independiente del nodal)"
        else:
            ok = all(_cerca(_dec(real[b_]), _dec(w_ideal[b_]) / (1 + _dec(desv.get(("w", b_), 0))), Decimal("1e-25"))
                     for b_ in range(N))
            det = "pesos del DAC ponderado = (2R_f/R)·2^(k−N)/(1+δ_k)"
        if D is not None and not desv:
            det += f"; V_o = {out['Vo']} V"
        if not ok:
            det = "DIFIERE: " + det
    return _res(calc, "V_o = −V_ref·D/2^N", out, f"{tp}, N={N}, Vref={vref}", tr, ok, det, "V",
                hipotesis=("interruptores ideales", "escalera en vacío"))


def _verifica_escalera(N, R, desv, pesos):
    """Thévenin en cascada: para cada bit, la tensión en la salida por reducción de la escalera desde el LSB hasta el MSB."""
    F = Fraction
    for bit in range(N):
        # equivalente Thévenin visto en el nudo k hacia el LSB (V_th, R_th)
        vth, rth = F(0), None
        for k in range(N):
            rleg = 2 * F(R) * (1 + F(desv.get(("leg", k), 0)))
            vleg = F(1) if k == bit else F(0)
            if k == 0:
                rt = 2 * F(R) * (1 + F(desv.get(("term", 0), 0)))
                # nudo 0: terminación a masa en paralelo con la pata (V_leg, R_leg)
                g1, g2 = 1 / rt, 1 / rleg
                vth = (vleg * g2) / (g1 + g2)
                rth = 1 / (g1 + g2)
            else:
                # añade la serie R(k−1→k) al equivalente anterior y pone en paralelo la pata del nudo k
                rs = F(R) * (1 + F(desv.get(("ser", k - 1), 0)))
                rprev = rth + rs
                g1, g2 = 1 / rprev, 1 / rleg
                vth = (vth * g1 + vleg * g2) / (g1 + g2)
                rth = 1 / (g1 + g2)
        if vth != pesos[bit]:
            return False
    return True


# ---------------------------------------------------------------------------
# AN-54: INL/DNL desde tabla
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-inl-dnl", "analogico", "INL/DNL desde una tabla de códigos",
    (("tipo", "dac|adc"), ("tabla", "lista"), ("ajuste", "extremos|minimos_cuadrados"), ("Vfs", "V")),
    ("INL_max", "DNL_max", "monotono", "codigos_perdidos", "LSB"),
    "DNL_k = (V_{k+1} − V_k)/LSB − 1; INL_k = (V_k − V_k,recta)/LSB; ADC: transiciones T_k, ancho W_k = T_{k+1} − T_k, "
    "código perdido si W_k = 0",
    "recta de referencia por extremos o por mínimos cuadrados; sin errores de offset/ganancia incluidos si se ajustan",
    "identidad INL_k = Σ_{j<k} DNL_j (ajuste por extremos) y recuento directo con Fraction", "AN"))


def calc_inl_dnl(tipo: str, tabla: list, ajuste: str = "extremos", n_bits: str | None = None, vfs: str | None = None):
    """INL y DNL máximos, monotonicidad y códigos perdidos a partir de salidas (DAC) o transiciones (ADC)."""
    calc = CALC["CI-CALC-inl-dnl"]
    tp = tipo.strip().lower()
    aj = ajuste.strip().lower()
    if tp not in ("dac", "adc") or aj not in ("extremos", "minimos_cuadrados"):
        raise EntradaInvalida("tipo: dac|adc; ajuste: extremos|minimos_cuadrados")
    vals = [_num(str(x), "tabla") for x in tabla]
    if len(vals) < 4:
        raise EntradaInvalida("la tabla necesita al menos 4 puntos")
    tr = Traza()
    with con_precision():
        n = len(vals)
        codigos = list(range(n))
        if aj == "extremos":
            lsb = (vals[-1] - vals[0]) / (n - 1)
            recta = [vals[0] + lsb * c for c in codigos]
        else:
            mx, my = Decimal(sum(codigos)) / n, sum(vals, D0) / n
            sxx = sum((Decimal(c) - mx) ** 2 for c in codigos)
            lsb = sum(((Decimal(c) - mx) * (v_ - my) for c, v_ in zip(codigos, vals)), D0) / sxx
            recta = [my + lsb * (Decimal(c) - mx) for c in codigos]
        if lsb <= 0:
            raise EntradaInvalida("LSB ≤ 0: la tabla no crece")
        inl = [(vals[c] - recta[c]) / lsb for c in codigos]
        dnl = [(vals[c + 1] - vals[c]) / lsb - 1 for c in range(n - 1)]
        perdidos = [c for c, d in enumerate(dnl) if d <= Decimal("-0.999999999")] if tp == "adc" else []
        no_monotono = [c for c, d in enumerate(dnl) if d < -1]
        out = {"LSB": lsb, "INL": inl, "DNL": dnl, "INL_max": max(abs(x) for x in inl), "DNL_max": max(abs(x) for x in dnl),
               "INL_pos": max(inl), "INL_neg": min(inl), "monotono": not no_monotono and all(d > -1 for d in dnl) if tp == "dac"
               else all(vals[c + 1] >= vals[c] for c in range(n - 1)),
               "codigos_perdidos": perdidos, "no_monotonos": no_monotono}
        tr.anade("lsb", f"recta de {aj}", despues=f"LSB = {lsb}", motivo="la pendiente de la recta define el LSB real")
        tr.anade("errores", "DNL_k, INL_k", despues=f"DNL_max = {out['DNL_max']}, INL_max = {out['INL_max']}, perdidos = {perdidos}",
                 motivo="DNL < −1 en un DAC indica no monotonicidad; en un ADC, DNL = −1 es un código perdido")
    ok, det = True, ""
    with con_precision():
        if aj == "extremos":
            acumulada = D0
            peor = D0
            for c in range(n):
                peor = max(peor, abs(acumulada - inl[c]))
                if c < n - 1:
                    acumulada += dnl[c]
            ok = peor <= Decimal("1e-20")
            det = f"INL_k = Σ_(j<k) DNL_j (identidad del ajuste por extremos, desviación {peor:.1e}); INL(0) = INL(n−1) = 0"
            ok = ok and abs(inl[0]) <= Decimal("1e-25") and abs(inl[-1]) <= Decimal("1e-25")
        else:
            # la recta de mínimos cuadrados deja residuos de suma cero y ortogonales a los códigos
            s0 = abs(sum(inl, D0)); s1 = abs(sum((x * c for x, c in zip(inl, codigos)), D0))
            ok = s0 <= Decimal("1e-20") * n and s1 <= Decimal("1e-18") * n * n
            det = f"residuos del ajuste de mínimos cuadrados con suma {s0:.1e} y momento {s1:.1e}"
        # recuento directo en Fraction
        f = [Fraction(v_) for v_ in vals]
        if aj == "extremos":
            lsb_f = (f[-1] - f[0]) / (n - 1)
            ok = ok and all(_cerca(_dec((f[c + 1] - f[c]) / lsb_f - 1), dnl[c], Decimal("1e-30")) for c in range(n - 1))
        if not ok:
            det = "DIFIERE: " + det
    return _res(calc, "DNL_k = ΔV_k/LSB − 1", out, f"{tp}, {n} puntos", tr, ok, det, "LSB",
                hipotesis=("recta de referencia por " + aj,))


# ---------------------------------------------------------------------------
# AN-55: muestreo y anti-alias
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-antialias", "analogico", "Muestreo y filtro antialiasing (Butterworth)",
    (("fs", "Hz"), ("fB", "Hz"), ("Ap", "dB"), ("As", "dB"), ("f_tono", "Hz")),
    ("f_plegado", "f_alias", "n", "atenuacion_fB", "atenuacion_fs_fB"),
    "f_plegado = f_s/2; f_alias = |f − k·f_s|; n = ⌈log((10^{A_s/10}−1)/(10^{A_p/10}−1))/(2 log((f_s−f_B)/f_B))⌉",
    "Butterworth; la banda de interés llega hasta f_B y lo que cae en (f_s − f_B) aliasa dentro de ella",
    "módulo del Butterworth con el orden calculado en f_B y f_s−f_B, y comprobación de que n−1 no basta", "AN"))


def calc_antialias(fs: str, fb: str, as_db: str, ap_db: str = "3.0103", f_tono: str | None = None):
    """Orden mínimo del filtro y alias de un tono; ``A_p`` es la atenuación tolerada en ``f_B``."""
    calc = CALC["CI-CALC-antialias"]
    Fs, Fb = _q(fs, "Hz", "fs"), _q(fb, "Hz", "fB")
    As_, Ap = _num(as_db, "As"), _num(ap_db, "Ap")
    if min(Fs, Fb, As_, Ap) <= 0 or Fb >= Fs / 2:
        raise EntradaInvalida("fs, fB, As, Ap > 0 y f_B < f_s/2 (Nyquist)")
    if As_ <= Ap:
        raise EntradaInvalida("A_s debe ser mayor que A_p")
    tr = Traza()
    with con_precision():
        f_ali = Fs - Fb
        n_real = (((Decimal(10) ** (As_ / 10) - 1) / (Decimal(10) ** (Ap / 10) - 1)).log10()) / (2 * (f_ali / Fb).log10())
        n = int(n_real.to_integral_value(rounding="ROUND_CEILING"))
        n = max(n, 1)
        # f_c que cumple A_p en f_B con ese orden (Butterworth): |H|² = 1/(1+(f/f_c)^2n)
        fc = Fb / (Decimal(10) ** (Ap / 10) - 1) ** (1 / (2 * Decimal(n)))
        H = lambda f_: 10 * (1 + (f_ / fc) ** (2 * n)).log10()
        out = {"f_plegado": Fs / 2, "n": n, "n_real": n_real, "fc": fc, "atenuacion_fB": H(Fb), "atenuacion_fs_fB": H(f_ali),
               "f_alias_banda": f_ali}
        if f_tono is not None:
            Ft = _q(f_tono, "Hz", "f_tono")
            k = (Ft / Fs).to_integral_value(rounding="ROUND_HALF_EVEN")
            out["f_alias"] = abs(Ft - k * Fs)
            out["aliasa"] = Ft > Fs / 2
        tr.anade("orden", "n = ⌈log(…)/(2 log((f_s−f_B)/f_B))⌉", despues=f"n = {n} (real {n_real}), f_c = {fc} Hz",
                 motivo="hay que atenuar A_s dB lo que aliasa dentro de la banda sin pasarse de A_p en f_B")
    ok, det = True, ""
    with con_precision():
        # comprobación: n cumple y n−1 no (con la misma f_c recalculada para n−1)
        cumple = H(f_ali) >= As_ - Decimal("1e-9") and H(Fb) <= Ap + Decimal("1e-9")
        if n > 1:
            fc1 = Fb / (Decimal(10) ** (Ap / 10) - 1) ** (1 / (2 * Decimal(n - 1)))
            H1 = lambda f_: 10 * (1 + (f_ / fc1) ** (2 * (n - 1))).log10()
            no_basta = H1(f_ali) < As_
        else:
            no_basta = True
        ok = cumple and no_basta
        det = (f"n = {n} da {H(f_ali)} dB en f_s−f_B (≥ {As_}) y {H(Fb)} dB en f_B (≤ {Ap}); n−1 "
               f"{'no basta' if no_basta else 'BASTARÍA'}")
        if not ok:
            det = "DIFIERE: " + det
    return _res(calc, "n = ⌈log((10^(As/10)−1)/(10^(Ap/10)−1))/(2 log((fs−fB)/fB))⌉", out, f"fs={fs}, fB={fb}", tr, ok, det, "",
                hipotesis=("Butterworth", "alias en f_s − f_B"))


# ---------------------------------------------------------------------------
# AN-56: interruptores, multiplexores y S&H
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-interruptor-sh", "analogico", "Interruptor analógico y S&H: R_on, droop, adquisición, inyección y feedthrough",
    (("Ron", "ohm"), ("Rcarga", "ohm"), ("Rs", "ohm"), ("Ch", "F"), ("Ileak", "A"), ("N", "bits"), ("Vfs", "V"), ("Qinj", "C"),
     ("Coff", "F"), ("f", "Hz")),
    ("error_Ron", "droop", "t_adquisicion", "dV_inyeccion", "feedthrough_dB"),
    "error R_on: V_o = V_i·R_L/(R_on+R_L); droop = I_leak/C_h; t_adq = (R_s+R_on)C_h·ln(V_fs/(LSB/2)); ΔV = Q_inj/C_h; "
    "feedthrough = C_off/(C_off + C_h)",
    "interruptor lineal con R_on constante; fuga constante; inyección de carga independiente de la señal",
    "MNA de producción (divisor y CA para el feedthrough) e integración RK4 de la adquisición", "AN"))


def calc_interruptor_sh(ron: str, rcarga: str, ch: str | None = None, rs: str = "0 ohm", ileak: str = "0 A",
                        n_bits: str = "12", vfs: str = "5 V", t_hold: str | None = None, qinj: str | None = None,
                        coff: str | None = None, f: str | None = None):
    """Errores del interruptor y de la célula de muestreo y retención."""
    calc = CALC["CI-CALC-interruptor-sh"]
    Ron, RL, Rs = _q(ron, "ohm", "Ron"), _q(rcarga, "ohm", "Rcarga"), _q(rs, "ohm", "Rs")
    if min(Ron, RL) <= 0 or Rs < 0:
        raise EntradaInvalida("Ron, Rcarga > 0 y Rs ≥ 0")
    tr = Traza()
    out: dict = {}
    ok, partes = True, []
    with con_precision():
        # divisor R_on – R_carga
        out["ganancia_Ron"] = RL / (Ron + RL)
        out["error_Ron"] = -Ron / (Ron + RL)
        out["Ron_max_para_LSB"] = None
        nb = int(_num(n_bits, "N"))
        Vfs = _q(vfs, "V", "Vfs")
        if nb < 1 or Vfs <= 0:
            raise EntradaInvalida("N ≥ 1 y Vfs > 0")
        lsb = Vfs / 2 ** nb
        out["LSB"] = lsb
        out["Ron_max_para_LSB"] = RL * (lsb / 2) / (Vfs - lsb / 2)          # error ≤ LSB/2 a plena escala
        tr.anade("Ron", "V_o = V_i·R_L/(R_on+R_L)", despues=f"error relativo {out['error_Ron']}; R_on máx. para ½LSB: {out['Ron_max_para_LSB']} Ω",
                 motivo="la resistencia del canal y la carga forman un divisor")
        c = Circuit("sw")
        M.add(c, "V", "VI", 1, {"+": "i", "-": "0"})
        M.add(c, "R", "RON", Ron, {"1": "i", "2": "o"})
        M.add(c, "R", "RL", RL, {"1": "o", "2": "0"})
        v, _ = M.dc(c)
        ok = ok and _cerca(v["o"], out["ganancia_Ron"], Decimal("1e-20"))
        partes.append(f"MNA del divisor: {v['o']}")
        if ch is not None:
            Ch, Il = _q(ch, "F", "Ch"), _q(ileak, "A", "Ileak")
            if Ch <= 0 or Il < 0:
                raise EntradaInvalida("Ch > 0 e Ileak ≥ 0")
            out["droop"] = Il / Ch
            tau = (Rs + Ron) * Ch
            out["tau_adquisicion"] = tau
            out["t_adquisicion"] = tau * (Vfs / (lsb / 2)).ln()
            tr.anade("adq", "t_adq = (R_s+R_on)C_h·ln(V_fs/(LSB/2))", despues=f"τ = {tau} s, t_adq = {out['t_adquisicion']} s",
                     motivo="el condensador debe cargarse hasta medio LSB del escalón de plena escala")
            if t_hold is not None:
                th = _q(t_hold, "s", "t_hold")
                out["error_hold"] = Il * th / Ch
            if qinj is not None:
                out["dV_inyeccion"] = _q(qinj, "C", "Qinj") / Ch
            # segundo camino: RK4 de la carga y búsqueda del instante en que el error cae por debajo de ½LSB
            h = tau / 400
            x, t = D0, D0
            dxdt = lambda xx: (Vfs - xx) / tau
            while Vfs - x > lsb / 2:
                k1 = dxdt(x); k2 = dxdt(x + h / 2 * k1); k3 = dxdt(x + h / 2 * k2); k4 = dxdt(x + h * k3)
                x += h / 6 * (k1 + 2 * k2 + 2 * k3 + k4); t += h
                if t > tau * 60:
                    break
            ok = ok and abs(t - out["t_adquisicion"]) <= h * 2
            partes.append(f"RK4 de la carga: t = {t} s (paso {h:.1e})")
            if coff is not None and f is not None:
                Coff, ff = _q(coff, "F", "Coff"), _q(f, "Hz", "f")
                if min(Coff, ff) <= 0:
                    raise EntradaInvalida("Coff y f deben ser > 0")
                out["feedthrough"] = Coff / (Coff + Ch)
                out["feedthrough_dB"] = 20 * out["feedthrough"].log10()
                cc = Circuit("ft")
                M.add(cc, "V", "VI", 1, {"+": "i", "-": "0"})
                M.add(cc, "C", "CO", Coff, {"1": "i", "2": "h"})
                M.add(cc, "C", "CH", Ch, {"1": "h", "2": "0"})
                M.add(cc, "R", "RF", Decimal("1e15"), {"1": "h", "2": "0"})            # camino de continua para el MNA
                vm = M.ac_mag(cc, ff, "h")
                ok = ok and abs(vm - out["feedthrough"]) / out["feedthrough"] <= Decimal("1e-6")
                partes.append(f"MNA de CA del divisor capacitivo: |V_h| = {vm}")
    det = "; ".join(partes) if ok else "DIFIERE: " + "; ".join(partes)
    return _res(calc, "t_adq = (R_s+R_on)C_h ln(V_fs/(LSB/2))", out, "S&H", tr, ok, det, "s",
                hipotesis=("R_on constante", "fuga constante"))


__all__ = ["calc_pll", "calc_dac", "calc_inl_dnl", "calc_antialias", "calc_interruptor_sh"]
