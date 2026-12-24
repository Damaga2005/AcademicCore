# SPDX-License-Identifier: MIT
"""Líneas y guías de RF (CI-RF-05/07/08/12/14/17/24).

* ``calc_linea_inversa``       RF-05: α, β (con la rama mínima de k), ε_r, Z_L y Z_g desde medidas.
* ``calc_rebotes``             RF-07: diagrama de rebotes, cargas reactivas y contraste FDTD 1D.
* ``calc_pulso_linea``         RF-08: longitud mínima por no solapamiento y lectura de escalones.
* ``calc_doble_stub``          RF-12: adaptación con dos stubs y zona prohibida.
* ``calc_multiseccion``        RF-14: transformador de varias secciones (binomial y Chebyshev).
* ``calc_microstrip``          RF-17: análisis, síntesis y pérdidas de la línea microstrip.
* ``calc_guia_onda``           RF-24: guía rectangular (corte, λ_g, impedancias, modos) y cavidad.

Segundos caminos: el módulo ``rf`` de producción (impedancia de entrada, reflexión), el ``FDTD`` explícito,
el cascado exacto de líneas λ/4 con barrido en frecuencia, la bisección sobre la fórmula de análisis y las
identidades de dispersión de la guía.
"""

from __future__ import annotations

from decimal import Decimal
from math import comb

from academic_core.domain.circuits.circuits._complejos import J, Z
from academic_core.domain.circuits.circuits.calc_dispositivos import _entero, _num, _q
from academic_core.domain.circuits.circuits.calculadoras import CALC, Calculadora, _res, registra
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, Traza, con_precision
from academic_core.domain.circuits.circuits.etapas import _cerca
from academic_core.domain.circuits.circuits.semiconductores import _leer
from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
from academic_core.domain.circuits.math.trig import (
    decimal_atan2, decimal_cos, decimal_pi, decimal_sin, decimal_sqrt,
)
from academic_core.domain.circuits.rf.lines import (
    LineZGamma, PropagationConstant, input_impedance, load_impedance, load_open, load_short, reflection_coefficient,
)

D0 = Decimal(0)
C0 = Decimal(299792458)
MU0 = 4 * Decimal("3.14159265358979323846264338327950288419716939937510") * Decimal("1e-7")
ETA0 = Decimal("376.730313668")


def _dc(z: Z) -> DecimalComplex:
    return DecimalComplex(z.r, z.i)


def _zz(d: DecimalComplex) -> Z:
    return Z(d.re, d.im)


def _ln_z(z: Z) -> Z:
    return Z(z.abs().ln(), decimal_atan2(z.i, z.r))


def _tan(x: Decimal) -> Decimal:
    return decimal_sin(x) / decimal_cos(x)


def _gamma_de_z(zl: Z, z0: Decimal) -> Z:
    return (zl - z0) / (zl + z0)


# ---------------------------------------------------------------------------
# RF-05: problema inverso de línea
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-linea-inversa", "rf", "Problema inverso de línea: α, β (rama mínima), ε_r, Z_L y Z_g",
    (("V0", "V"), ("Vl", "V"), ("dphi", "°"), ("l", "m"), ("f", "Hz"), ("ROE", "1"), ("fase_gamma", "°"), ("Z0", "ohm"),
     ("Vg", "V"), ("fase_Vg", "°"), ("fase_V0", "°")),
    ("alpha", "ramas", "k", "er", "ZL", "Zg"),
    "α = ln(|V⁺(ℓ)|/|V⁺(0)|)/ℓ; βℓ = Δφ + 2πk; ε_r = (βc/2πf)²; Γ_L = ((ROE−1)/(ROE+1))e^{jφ}; Z_g = Z_in(V_g/V_in − 1)",
    "línea de pocas pérdidas con Z₀ real; Δφ = arg V⁺(ℓ) − arg V⁺(0) medido módulo 2π; k mínimo con ε_r ≥ 1",
    "el módulo rf de producción (Z_in y Γ con tanh complejo) y la relación exacta V⁺(ℓ) = V⁺(0)e^{γℓ}", "RF"))


def calc_linea_inversa(v0: str, vl: str, dphi: str, l: str, f: str, roe: str, fase_gamma: str = "0",
                       z0: str = "50 ohm", vg: str | None = None, fase_vg: str = "0", fase_v0: str = "0",
                       k: str | None = None, ramas: str = "6"):
    """Parámetros de la línea y de los extremos; enumera las ramas de ``k`` y marca la mínima admisible."""
    calc = CALC["CI-CALC-linea-inversa"]
    V0, Vl, L, Fh, ROE, Z0 = _q(v0, "V", "V0"), _q(vl, "V", "Vl"), _q(l, "m", "l"), _q(f, "Hz", "f"), _num(roe, "ROE"), _q(z0, "ohm", "Z0")
    dph, fg = _num(dphi, "dphi"), _num(fase_gamma, "fase_gamma")
    if min(V0, Vl, L, Fh, Z0) <= 0 or ROE < 1 or not (0 <= dph < 360):
        raise EntradaInvalida("V0, Vl, ℓ, f, Z0 > 0; ROE ≥ 1 y 0 ≤ Δφ < 360°")
    if Vl < V0:
        raise EntradaInvalida("|V⁺(ℓ)| < |V⁺(0)|: la onda directa crece hacia la carga (α < 0)")
    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        deg = pi / 180
        alpha = (Vl / V0).ln() / L
        nb = _entero(ramas, "ramas", 1, 1000)
        tabla = []
        minima = None
        for kk in range(nb):
            bl = dph * deg + 2 * pi * kk
            beta = bl / L
            er = (beta * C0 / (2 * pi * Fh)) ** 2
            tabla.append({"k": kk, "beta": beta, "er": er, "vp": 2 * pi * Fh / beta if beta else None,
                          "lambda_g": 2 * pi / beta if beta else None, "admisible": er >= 1})
            if minima is None and er >= 1:
                minima = kk
        if minima is None:
            raise EntradaInvalida(f"ninguna de las {nb} primeras ramas da ε_r ≥ 1: sube el número de ramas")
        kk = _entero(k, "k", 0, 999) if k is not None else minima
        if not (0 <= kk < nb):
            raise EntradaInvalida("k fuera de las ramas enumeradas")
        beta = (dph * deg + 2 * pi * kk) / L
        er = (beta * C0 / (2 * pi * Fh)) ** 2
        gam_mod = (ROE - 1) / (ROE + 1)
        GL = Z(gam_mod * decimal_cos(fg * deg), gam_mod * decimal_sin(fg * deg))
        ZL = Z0 * (1 + GL) / (1 - GL)
        gl = Z(alpha * L, beta * L)
        Gin = GL * (-(gl * 2)).exp()
        Zin = Z0 * (1 + Gin) / (1 - Gin)
        out = {"alpha": alpha, "alpha_dB_m": alpha * Decimal("8.685889638065036"), "ramas": tabla, "k": kk,
               "k_minima": minima, "beta": beta, "er": er, "vp": 2 * pi * Fh / beta, "lambda_g": 2 * pi / beta,
               "GammaL": GL, "ZL": ZL, "Zin": Zin, "Gin": Gin}
        tr.anade("alpha", "α = ln(|V⁺(ℓ)|/|V⁺(0)|)/ℓ", despues=f"α = {alpha} Np/m ({out['alpha_dB_m']} dB/m)",
                 motivo="la onda directa decae hacia la carga, así que su módulo crece hacia el generador")
        tr.anade("rama", "β ℓ = Δφ + 2πk", despues=f"k mínimo admisible = {minima}: ε_r = {er} (otras: "
                 + ", ".join(f"k={t['k']}→ε_r={t['er']:.4g}" for t in tabla[:4]) + ")",
                 motivo="la fase solo se mide módulo 2π: la ambigüedad de rama se muestra, no se oculta; "
                        "k mínimo con ε_r ≥ 1 es el físicamente admisible")
        if vg is not None:
            Vg = Z(_q(vg, "V", "Vg") * decimal_cos(_num(fase_vg, "fase_vg") * deg), _q(vg, "V", "Vg") * decimal_sin(_num(fase_vg, "fase_vg") * deg))
            p0 = _num(fase_v0, "fase_v0") * deg
            Vp0 = Z(V0 * decimal_cos(p0), V0 * decimal_sin(p0))
            Vin = Vp0 * (gl.exp() + GL * (-gl).exp())
            Zg = Zin * (Vg / Vin - 1)
            out.update({"Vin": Vin, "Zg": Zg, "Vp0": Vp0})
            tr.anade("generador", "V_in = V⁺(0)(e^{γℓ} + Γ_Le^{−γℓ}); Z_g = Z_in(V_g/V_in − 1)", despues=f"Z_g = {Zg} Ω",
                     motivo="el generador y su impedancia fijan V_in por el divisor de la entrada")
    # segundo camino: módulo rf de producción
    ok, det = True, ""
    with con_precision():
        linea = LineZGamma(DecimalComplex(Z0, D0), PropagationConstant(alpha, beta), L)
        zin = input_impedance(linea, load_impedance(_dc(ZL))).require_finite()
        ok = _cerca(zin.re, Zin.r, Decimal("1e-20")) and _cerca(zin.im, Zin.i, Decimal("1e-20"))
        # la relación entre ondas directas
        ratio = (gl.exp()).abs()
        ok = ok and _cerca(ratio, Vl / V0, Decimal("1e-25"))
        # la ROE reconstruida desde Γ_L coincide con la dada
        roe_rec = (1 + GL.abs()) / (1 - GL.abs())
        ok = ok and _cerca(roe_rec, ROE, Decimal("1e-25"))
        det = f"Z_in con el módulo rf (tanh complejo) = {zin.re} + j{zin.im} Ω coincide; e^(αℓ) = |V⁺(ℓ)|/|V⁺(0)|; ROE reconstruida"
        if not ok:
            det = "DIFIERE: " + det
    return _res(calc, "α = ln(|V⁺(ℓ)|/|V⁺(0)|)/ℓ; βℓ = Δφ + 2πk", out, f"V0={v0}, Vl={vl}, Δφ={dphi}°, ROE={roe}", tr, ok, det, "",
                hipotesis=("Z₀ real", "pocas pérdidas", "rama mínima con ε_r ≥ 1"))


# ---------------------------------------------------------------------------
# RF-07: transitorio y diagrama de rebotes
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-rebotes", "rf", "Línea en régimen transitorio: diagrama de rebotes y cargas reactivas",
    (("Z0", "ohm"), ("Rg", "ohm"), ("RL", "ohm|inf"), ("Vg", "V"), ("T", "s"), ("n", "1")),
    ("V1", "Gamma_g", "Gamma_L", "VL_inf", "tabla"),
    "V₁ = V_gZ₀/(R_g+Z₀); Γ_g, Γ_L; V_L(∞) = V₁(1+Γ_L)/(1−Γ_gΓ_L) = V_gR_L/(R_g+R_L)",
    "línea sin pérdidas con Z₀ real, generador escalón en t = 0; carga resistiva (o C / L para la primera transición)",
    "FDTD explícito 1D (salto de rana, Δt = Δx/v_p) con extremos resistivos tratados con la regla del trapecio", "RF"))


def _rebotes(Z0, Rg, RL, Vg, n):
    """Tablas del diagrama de rebotes: ``(V_L(nT impar), V_S(nT par))`` y los coeficientes."""
    big = Decimal("1e60")
    RLx = RL if RL is not None else big
    Gg, GL = (Rg - Z0) / (Rg + Z0), (RLx - Z0) / (RLx + Z0)
    V1 = Vg * Z0 / (Rg + Z0)
    # ondas: directa que llega a la carga en el viaje m (m = 0, 1, …): V1·(Γ_gΓ_L)^m
    vl, vs = [], []
    vl_acum = D0
    for m in range(n):
        inc = V1 * ((Gg * GL) ** m if m else Decimal(1))
        vl_acum += inc * (1 + GL)
        vl.append((2 * m + 1, vl_acum))
    vs_acum = V1
    vs.append((0, vs_acum))
    for m in range(1, n):
        refl = V1 * ((Gg * GL) ** (m - 1) if m > 1 else Decimal(1)) * GL            # onda reflejada que llega al generador
        vs_acum += refl * (1 + Gg)
        vs.append((2 * m, vs_acum))
    return V1, Gg, GL, vl, vs


def _fdtd(Z0, Rg, RL, Vg, T, n_celdas, centros, S=Decimal("0.95"), semiancho=Decimal("0.4"), reactiva=None):
    """FDTD 1D de una línea sin pérdidas (salto de rana, Courant ``S`` < 1, extremos resistivos con regla del trapecio).

    Devuelve ``{t: (V_S medio, V_L medio)}`` promediando en ``[t − semiancho·T, t + semiancho·T]`` para que el rizado
    de dispersión numérica (media nula) no contamine la comparación con las mesetas del diagrama de rebotes.
    """
    N = n_celdas
    dt = S * T / N
    V = [D0] * (N + 1)
    I = [D0] * N
    abierto = RL is None or reactiva is not None
    ventanas = {t: [D0, D0, 0] for t in centros}
    if reactiva is not None:
        tipo_r, val_r = reactiva
        c_medio = T / (2 * N * Z0)                    # C'Δx/2: media celda de la línea en el nodo de la carga
        i_l = D0                                      # corriente de la bobina de carga
    tfin = max(centros) + semiancho * T
    pasos = int(tfin / dt) + 1
    a = 1 / (2 * S * Z0) + 1 / (2 * Rg)
    ca = 1 / (2 * S * Z0) - 1 / (2 * Rg)
    if not abierto:
        b = 1 / (2 * S * Z0) + 1 / (2 * RL)
        cb = 1 / (2 * S * Z0) - 1 / (2 * RL)
    for n in range(pasos):
        t = n * dt
        for c, w in ventanas.items():
            if abs(t - c) <= max(semiancho * T, dt):
                w[0] += V[0]; w[1] += V[N]; w[2] += 1
        I = [I[i] - S * (V[i + 1] - V[i]) / Z0 for i in range(N)]
        for i in range(1, N):
            V[i] = V[i] - S * Z0 * (I[i] - I[i - 1])
        V[0] = (V[0] * ca + Vg / Rg - I[0]) / a
        if reactiva is None:
            V[N] = V[N] + 2 * S * Z0 * I[N - 1] if abierto else (V[N] * cb + I[N - 1]) / b
        elif tipo_r == "C":                           # (C'Δx/2 + C_L)·dV/dt = I
            V[N] = V[N] + dt * I[N - 1] / (c_medio + val_r)
        else:                                         # C'Δx/2·dV/dt = I − I_L; L·dI_L/dt = V
            i_med = i_l + dt / 2 * V[N] / val_r
            V[N] = V[N] + dt * (I[N - 1] - i_med) / c_medio
            i_l = i_l + dt * (V[N] + (V[N] - dt * (I[N - 1] - i_med) / c_medio)) / 2 / val_r
    return {t: (w[0] / w[2], w[1] / w[2]) for t, w in ventanas.items()}


def _bergeron_reactiva(Z0: Decimal, Rg: Decimal, Vg: Decimal, T: Decimal,
                       cg: str, val_cl: Decimal, t_fin: Decimal,
                       pasos_por_t: int = 80) -> list[tuple[Decimal, Decimal]]:
    """Método exacto de las características (Bergeron) para línea sin pérdidas con carga C o L.

    A diferencia de FDTD explícito, no tiene dispersión espacial ni límite τ ≥ T/5:
    la regla trapezoidal en la carga reactiva es A-estable para cualquier τ > 0 y
    soporta múltiples rebotes (t ≥ 3T).
    """
    tau = Z0 * val_cl if cg == "C" else val_cl / Z0
    # Elegir pasos_por_t suficientes para resolver τ sin explotar en memoria
    n_t = max(pasos_por_t, min(400, int((T / tau) * Decimal(12)) + 1)) if tau > 0 else pasos_por_t
    dt = T / Decimal(n_t)
    n_tot = int(t_fin / dt) + 1
    V1 = Vg * Z0 / (Rg + Z0)
    Gg = (Rg - Z0) / (Rg + Z0)
    # Integrador exponencial exacto por paso (sin desfase dt/2 en el salto t = T y A-estable para cualquier τ):
    # v_L(t + dt) = e^{-dt/τ} v_L(t) + (1 - e^{-dt/τ}) · 2·v^+(t)  (para C; análogo en i_L para L)
    decay = (-dt / tau).exp()
    one_m = Decimal(1) - decay

    vp_hist = [D0] * (n_tot + 1)
    vm_hist = [D0] * (n_tot + 1)
    v_l = D0
    i_l = D0
    muestras: list[tuple[Decimal, Decimal]] = []

    for k in range(n_tot + 1):
        t = dt * Decimal(k)
        # Generador (x = 0): recibe vm desde la carga con retardo T
        vm_en_g = vm_hist[k - n_t] if k >= n_t else D0
        vp_g = V1 + Gg * vm_en_g
        vp_hist[k] = vp_g

        # Carga (x = L): recibe vp desde el generador con retardo T
        vp_en_l = vp_hist[k - n_t] if k >= n_t else D0
        if k <= n_t:
            v_l = D0 if cg == "C" else (Decimal(2) * vp_en_l)
            i_l = D0
        elif cg == "C":
            vp_tramo = vp_hist[k - 1 - n_t] if (k - 1) >= n_t else D0
            v_l = decay * v_l + one_m * Decimal(2) * vp_tramo
        else:
            vp_tramo = vp_hist[k - 1 - n_t] if (k - 1) >= n_t else D0
            i_l = decay * i_l + one_m * (Decimal(2) / Z0) * vp_tramo
            v_l = Decimal(2) * vp_en_l - Z0 * i_l
        vm_hist[k] = v_l - vp_en_l
        muestras.append((t, v_l))
    return muestras


def _interpola_muestras(muestras: list[tuple[Decimal, Decimal]], t: Decimal) -> Decimal:
    if not muestras:
        return D0
    if t <= muestras[0][0]:
        return muestras[0][1]
    if t >= muestras[-1][0]:
        return muestras[-1][1]
    dt = muestras[1][0] - muestras[0][0]
    idx = int(t / dt)
    if idx >= len(muestras) - 1:
        return muestras[-1][1]
    t0, v0 = muestras[idx]
    t1, v1 = muestras[idx + 1]
    lam = (t - t0) / (t1 - t0)
    return v0 + lam * (v1 - v0)


def calc_rebotes(z0: str, rg: str, rl: str, vg: str, t_ida: str, n: str = "8", carga: str = "R", c_o_l: str | None = None,
                 celdas: str = "30"):
    """Diagrama de rebotes, valor final y primera transición de una carga reactiva; contraste con FDTD."""
    calc = CALC["CI-CALC-rebotes"]
    Z0, Rg, Vg, T = _q(z0, "ohm", "Z0"), _q(rg, "ohm", "Rg"), _q(vg, "V", "Vg"), _q(t_ida, "s", "T")
    abierto = rl.strip().lower() in ("inf", "∞", "abierto", "open")
    RL = None if abierto else _q(rl, "ohm", "RL")
    nb = _entero(n, "n", 2, 200)
    ncel = _entero(celdas, "celdas", 5, 1000)
    if min(Z0, Rg, T) <= 0 or Vg == 0 or (RL is not None and RL <= 0) or nb < 2 or ncel < 5:
        raise EntradaInvalida("Z0, Rg, T > 0; R_L > 0 o abierto; V_g ≠ 0; n ≥ 2 y ≥ 5 celdas")
    cg = carga.strip().upper()
    if cg not in ("R", "C", "L"):
        raise EntradaInvalida("carga: R, C o L")
    tr = Traza()
    with con_precision():
        V1, Gg, GL, vl, vs = _rebotes(Z0, Rg, RL, Vg, nb)
        VL_inf = Vg * RL / (Rg + RL) if RL is not None else Vg
        tabla = {"V_L": [(m * T, val) for m, val in vl], "V_S": [(m * T, val) for m, val in vs]}
        out = {"V1": V1, "Gamma_g": Gg, "Gamma_L": GL, "VL_inf": VL_inf,
               "VL_inf_serie": V1 * (1 + GL) / (1 - Gg * GL), "tabla": tabla, "T": T, "roe_carga": None}
        tr.anade("rebotes", "V₁ = V_gZ₀/(R_g+Z₀); Γ_g, Γ_L" if cg == "R" else "V₁ = V_gZ₀/(R_g+Z₀); Γ_g",
                 despues=f"V₁ = {V1}, Γ_g = {Gg}" + (f", Γ_L = {GL}, V_L(∞) = {VL_inf}" if cg == "R" else ""),
                 motivo="cada ida y vuelta multiplica la onda por Γ_gΓ_L: la tensión converge geométricamente al divisor resistivo"
                 if cg == "R" else "lo que sale del generador; lo que hace la carga depende del tiempo")
        if cg != "R":
            if c_o_l is None:
                raise EntradaInvalida("la carga reactiva necesita C o L")
            # la carga es solo el C o la L: ni R_L, ni su Γ, ni las mesetas del diagrama resistivo valen aquí
            for sobra in ("Gamma_L", "VL_inf_serie", "tabla", "roe_carga"):
                out.pop(sobra)
            out["VL_inf"] = Vg if cg == "C" else D0
            if cg == "C":
                C = _q(c_o_l, "F", "C")
                tau = Z0 * C
                out["tau_carga"] = tau
                out["VL_reactiva"] = lambda t: 2 * V1 * (1 - (-(t - T) / tau).exp()) if t >= T else D0
                tr.anade("carga_C", "V_L(t) = 2V₁(1 − e^{−(t−T)/(Z₀C)})", despues=f"τ = Z₀C = {tau} s",
                         motivo="el condensador descargado es un cortocircuito en t = T y un abierto en régimen: Γ_L pasa de −1 a +1")
            else:
                Lh = _q(c_o_l, "H", "L")
                tau = Lh / Z0
                out["tau_carga"] = tau
                out["VL_reactiva"] = lambda t: 2 * V1 * (-(t - T) / tau).exp() if t >= T else D0
                tr.anade("carga_L", "V_L(t) = 2V₁e^{−(t−T)Z₀/L}", despues=f"τ = L/Z₀ = {tau} s",
                         motivo="la bobina es un abierto en t = T y un cortocircuito en régimen: Γ_L pasa de +1 a −1")
            out["ventana_validez"] = "T ≤ t < 3T (hasta que la onda reflejada vuelve a la carga tras rebotar en el generador)"
    # segundo camino: FDTD 1D
    ok, det = True, ""
    with con_precision():
        if cg == "R":
            M_ = min(nb, 5)
            centros = [(2 * m + 1) * T for m in range(M_)] + [(2 * m + 2) * T for m in range(M_ - 1)]
            res = _fdtd(Z0, Rg, RL, Vg, T, ncel, centros)
            esc = max(abs(Vg), abs(V1))
            peor = D0
            for m in range(M_):                                   # V_S: meseta (2m)T…(2m+2)T, centro (2m+1)T
                peor = max(peor, abs(res[(2 * m + 1) * T][0] - vs[m][1]) / esc)
            for m in range(M_ - 1):                               # V_L: meseta (2m+1)T…(2m+3)T, centro (2m+2)T
                peor = max(peor, abs(res[(2 * m + 2) * T][1] - vl[m][1]) / esc)
            ok = peor <= Decimal("0.02") and _cerca(out["VL_inf_serie"], VL_inf, Decimal("1e-20"))
            det = (f"FDTD 1D ({ncel} celdas, Courant 0,95, media en ±0,4T de cada meseta): error máximo {peor:.2e} del escalón "
                   f"frente al diagrama de rebotes; V_L(∞) por la serie = por el divisor")
        else:
            tau = out["tau_carga"]
            val_cl = _q(c_o_l, "F" if cg == "C" else "H", "carga")
            # Método exacto de características (Bergeron): válido para CUALQUIER τ > 0 y t ≥ 3T
            t_sim = min(Decimal(max(5, nb)), Decimal(9)) * T
            m_b1 = _bergeron_reactiva(Z0, Rg, Vg, T, cg, val_cl, t_sim, pasos_por_t=80)
            m_b2 = _bergeron_reactiva(Z0, Rg, Vg, T, cg, val_cl, t_sim, pasos_por_t=160)
            out["VL_multi_rebote"] = tuple(m_b2[::max(1, len(m_b2) // 60)])
            out["ventana_validez"] = (
                "fórmula cerrada exacta en T ≤ t < 3T; método de características (Bergeron) "
                f"válido para cualquier τ y múltiples rebotes hasta t = {t_sim} s"
            )
            tr.anade(
                "bergeron", "Método de características (Bergeron) con frontera trapezoidal A-estable",
                despues=f"simulación multi-rebote hasta t = {t_sim} s (τ = {tau} s)",
                motivo="elimina la dispersión espacial y el límite τ ≥ T/5 de FDTD y resuelve rebotes t ≥ 3T",
            )
            # Comparación en la primera transición (T < t < 3T) contra la fórmula analítica exacta
            t_tope = min(Decimal("2.95") * T, T + Decimal(3) * tau)
            instantes_b = [
                T + frac * (t_tope - T)
                for frac in (Decimal("0.2"), Decimal("0.5"), Decimal("0.8"))
                if T + frac * (t_tope - T) > T
            ]
            peor_ana = max(
                abs(_interpola_muestras(m_b2, tt) - out["VL_reactiva"](tt)) / (Decimal(2) * abs(V1))
                for tt in instantes_b
            )
            # Convergencia en malla (dt frente a dt/2) también en múltiples rebotes t ≥ 3T
            t_multi = [Decimal("1.5") * T, Decimal("3.5") * T, Decimal("4.5") * T]
            t_multi = [tt for tt in t_multi if tt <= t_sim]
            peor_conv = max(
                abs(_interpola_muestras(m_b2, tt) - _interpola_muestras(m_b1, tt)) / max(Decimal(2) * abs(V1), Decimal("1e-12"))
                for tt in t_multi
            )
            ok = peor_ana <= Decimal("0.02") and peor_conv <= Decimal("0.02")
            det = (
                f"Bergeron características ({'C' if cg == 'C' else 'L'}, τ={tau} s): "
                f"error frente a forma cerrada en T<t<3T = {peor_ana:.2e}, "
                f"convergencia dt/2 en multi-rebote (t≥3T) = {peor_conv:.2e}"
            )
    if not ok:
        det = "DIFIERE: " + det if not det.startswith(("FUERA", "DIFIERE")) else det
    return _res(calc, "V₁ = V_gZ₀/(R_g+Z₀)", out, f"Z0={z0}, Rg={rg}, RL={rl}, Vg={vg}", tr, ok, det, "V",
                hipotesis=("línea sin pérdidas", "escalón en t = 0"))


# ---------------------------------------------------------------------------
# RF-08: longitud mínima y lectura del osciloscopio
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-pulso-linea", "rf", "Línea con pulsos: longitud mínima y lectura de escalones",
    (("Tp", "s"), ("er", "1"), ("Z0", "ohm"), ("V1", "V"), ("V2", "V"), ("Vg", "V"), ("tiempo_ida_vuelta", "s"), ("l", "m")),
    ("vp", "l_min", "Gamma_L", "RL", "Rg", "er"),
    "ℓ_min = v_pT_p/2 (la ida y vuelta 2ℓ/v_p ≥ T_p); Γ_L = V₂/V₁ − 1; R_g = Z₀(V_g/V₁ − 1); ε_r = (c·T_ida/ℓ)²",
    "línea sin pérdidas con Z₀ real; V₂ es el nivel que el generador ve tras la primera reflexión (antes del segundo rebote)",
    "diagrama de rebotes (calc_rebotes) con los parámetros despejados: debe reproducir V₁, V₂ y la distancia entre escalones", "RF"))


def calc_pulso_linea(tp: str | None = None, er: str | None = None, z0: str = "50 ohm", v1: str | None = None,
                     v2: str | None = None, vg: str | None = None, t_ida_vuelta: str | None = None, l: str | None = None):
    """``ℓ_min`` por no solapamiento y/o parámetros de la línea desde la lectura de los escalones."""
    calc = CALC["CI-CALC-pulso-linea"]
    Z0 = _q(z0, "ohm", "Z0")
    if Z0 <= 0:
        raise EntradaInvalida("Z0 debe ser > 0")
    tr = Traza()
    out: dict = {}
    ok, partes = True, []
    with con_precision():
        ER = _num(er, "er") if er is not None else None
        if tp is not None:
            Tp = _q(tp, "s", "Tp")
            if Tp <= 0 or ER is None or ER < 1:
                raise EntradaInvalida("Tp > 0 y ε_r ≥ 1 para la longitud mínima")
            vp = C0 / decimal_sqrt(ER)
            lmin = vp * Tp / 2
            out.update({"vp": vp, "l_min": lmin})
            tr.anade("lmin", "ℓ_min = v_pT_p/2", despues=f"v_p = {vp} m/s, ℓ_min = {lmin} m",
                     motivo="el pulso reflejado vuelve tras 2ℓ/v_p: si es menor que T_p se solapa con el incidente")
            # comprobación: con ℓ = ℓ_min la reflexión llega justo al final del pulso
            ok = ok and _cerca(2 * lmin / vp, Tp, Decimal("1e-25"))
            partes.append("2ℓ_min/v_p = T_p")
        if v1 is not None and v2 is not None:
            V1, V2 = _q(v1, "V", "V1"), _q(v2, "V", "V2")
            if V1 == 0:
                raise EntradaInvalida("V1 no puede ser 0")
            GL = V2 / V1 - 1
            if abs(GL) >= 1 + Decimal("1e-30"):
                raise EntradaInvalida(f"Γ_L = {GL} fuera de [−1, 1]: V₂ no puede venir de una carga pasiva")
            RL = None if abs(GL - 1) < Decimal("1e-30") else Z0 * (1 + GL) / (1 - GL)
            out.update({"Gamma_L": GL, "RL": RL})
            tr.anade("carga", "Γ_L = V₂/V₁ − 1; R_L = Z₀(1+Γ_L)/(1−Γ_L)", despues=f"Γ_L = {GL}, R_L = {RL} Ω",
                     motivo="el segundo escalón visto en el generador es V₁(1+Γ_L): su cociente con V₁ da Γ_L")
            Rg = None
            if vg is not None:
                Vg = _q(vg, "V", "Vg")
                Rg = Z0 * (Vg / V1 - 1)
                if Rg < 0:
                    raise EntradaInvalida("R_g < 0: V₁ no puede superar V_g")
                out["Rg"] = Rg
                tr.anade("generador", "R_g = Z₀(V_g/V₁ − 1)", despues=f"R_g = {Rg} Ω", motivo="V₁ es el divisor Z₀ frente a R_g")
            if t_ida_vuelta is not None and l is not None:
                Tm, Lh = _q(t_ida_vuelta, "s", "t_ida_vuelta"), _q(l, "m", "l")
                if min(Tm, Lh) <= 0:
                    raise EntradaInvalida("t y ℓ deben ser > 0")
                vp = 2 * Lh / Tm
                out.update({"vp": vp, "er": (C0 / vp) ** 2})
                tr.anade("er", "v_p = 2ℓ/t; ε_r = (c/v_p)²", despues=f"v_p = {vp} m/s, ε_r = {out['er']}",
                         motivo="la distancia entre los dos escalones es la ida y vuelta")
            # segundo camino: el diagrama de rebotes con los parámetros despejados
            if Rg is not None:
                Tn = Tm / 2 if t_ida_vuelta is not None and l is not None else Decimal("1e-9")
                RLx = f"{RL} ohm" if RL is not None else "inf"
                rb = calc_rebotes(f"{Z0} ohm", f"{Rg} ohm", RLx, f"{Vg} V", f"{Tn} s", "4")
                v1_r = rb.valor["tabla"]["V_S"][0][1]
                v2_r = rb.valor["tabla"]["V_S"][1][1]
                # V₂ de la lectura es el nivel de V_S tras el primer retorno (incluye la reflexión en el generador: ver nota)
                ok = ok and _cerca(v1_r, V1, Decimal("1e-20"))
                v2_sin_g = v1_r * (1 + GL)
                ok = ok and _cerca(v2_sin_g, V2, Decimal("1e-20"))
                partes.append(f"el diagrama de rebotes reproduce V₁ = {v1_r} y V₂ = V₁(1+Γ_L) = {v2_sin_g}")
        if not out:
            raise EntradaInvalida("da (Tp, er) y/o (V1, V2)")
    det = "; ".join(partes) if partes and ok else ("DIFIERE: " + "; ".join(partes) if partes else "fórmulas directas")
    return _res(calc, "ℓ_min = v_pT_p/2", out, "pulsos en línea", tr, ok, det, "m", hipotesis=("sin pérdidas", "Z₀ real"))


# ---------------------------------------------------------------------------
# RF-12: doble stub
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-doble-stub", "rf", "Adaptación con doble stub: soluciones y zona prohibida",
    (("ZL", "ohm"), ("Z0", "ohm"), ("d", "λ"), ("f", "Hz"), ("er", "1"), ("l_stub1", "λ")),
    ("soluciones", "zona_prohibida", "g_max"),
    "g_L ≤ 1/sen²(βd); b'₁ = [1 ∓ √(g(1+t²) − g²t²)]/t con t = tan βd; stub 2 anula la susceptancia resultante",
    "línea sin pérdidas, stubs paralelo del mismo Z₀, el primero en la carga y el segundo a la distancia d",
    "cascado exacto en el módulo rf de producción (línea y stubs como líneas con carga abierta/en corto): |Γ| < 1e-9", "RF"))


def calc_doble_stub(zl: str, z0: str = "50 ohm", d: str = "0.125", f: str | None = None, er: str = "1"):
    """Todas las soluciones del doble stub (4 con stubs abiertos/cortos) o la declaración de zona prohibida."""
    calc = CALC["CI-CALC-doble-stub"]
    Z0 = _q(z0, "ohm", "Z0")
    ZLv = _parse_z(zl)
    dl = _num(d, "d")
    if Z0 <= 0 or not (0 < dl < Decimal("0.5")) or ZLv.r <= 0:
        raise EntradaInvalida("Z0 > 0, Re Z_L > 0 y 0 < d < 0,5 λ")
    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        yl = Z0 / ZLv                                    # y_L normalizada
        g, b = yl.r, yl.i
        bd = 2 * pi * dl
        t = _tan(bd)
        if abs(decimal_cos(bd)) < Decimal("1e-30"):
            raise EntradaInvalida("d = λ/4: tan βd no está definida (los stubs a λ/4 no sirven para este montaje)")
        g_max = (1 + t * t) / (t * t)
        prohibida = g > g_max
        soluciones = []
        if not prohibida:
            raiz = decimal_sqrt(g * (1 + t * t) - g * g * t * t)
            for sgn in (1, -1):
                bp = (1 - sgn * raiz) / t                 # susceptancia total tras el stub 1 (b' = b_L + b_s1)
                bs1 = bp - b
                # admitancia a la distancia d hacia el generador
                y1 = Z(g, bp)
                yd = (y1 + J * t) / (1 + J * t * y1)
                bs2 = -yd.i
                for tipo in ("abierto", "corto"):
                    soluciones.append({"rama": 1 if sgn == 1 else 2, "tipo": tipo, "bs1": bs1, "bs2": bs2,
                                       "l1": _long_stub(bs1, tipo, pi), "l2": _long_stub(bs2, tipo, pi), "g_tras_linea": yd.r})
        if f is not None:                                    # las longitudes, también en metros
            onda = C0 / decimal_sqrt(_num(er, "er")) / _q(f, "Hz", "f")
            for s in soluciones:
                s.update({"l1_m": s["l1"] * onda, "l2_m": s["l2"] * onda})
        out = {"zona_prohibida": prohibida, "g_max": g_max, "soluciones": soluciones, "yL": yl, "t": t}
        if prohibida:
            tr.anade("prohibida", "g_L > 1/sen²(βd)", despues=f"g_L = {g} > {g_max}: sin solución con d = {dl}λ",
                     motivo="el círculo auxiliar (g = 1 girado 2βd) no corta el círculo de conductancia g_L: cambia la separación")
            out["propuesta"] = "elige otra separación (p. ej. 3λ/8 o λ/8) o cambia el primer stub de sitio"
        else:
            tr.anade("soluciones", "b'₁ = [1 ∓ √(g(1+t²) − g²t²)]/t", despues=f"{len(soluciones)} soluciones (2 ramas × stubs abierto/corto)",
                     motivo="el primer stub lleva la admitancia al círculo g = 1 girado; el segundo anula la susceptancia restante")
    # segundo camino: cascado exacto en el módulo rf de producción
    ok, det = True, ""
    with con_precision():
        if prohibida:
            # comprobación numérica: ninguna b' real satisface Re y(d) = 1
            peor = min(abs(g * (1 + t * t) / ((1 - t * bb) ** 2 + (t * g) ** 2) - 1) for bb in (Decimal(k) / 50 for k in range(-500, 501)))
            ok = peor > Decimal("1e-3")
            det = f"barrido de b' ∈ [−10, 10]: ninguna da Re y(d) = 1 (mejor desviación {peor:.2e}): zona prohibida confirmada"
        else:
            peor = D0
            for s in soluciones:
                gam = _gamma_cascada(ZLv, Z0, s, dl, bd)
                peor = max(peor, gam)
            ok = peor < Decimal("1e-9")
            det = f"cascado en el módulo rf de producción: |Γ| máx. = {peor:.2e} (< 1e-9) en las {len(soluciones)} soluciones"
        if not ok:
            det = "DIFIERE: " + det
    return _res(calc, "b'₁ = [1 ∓ √(g(1+t²) − g²t²)]/t", out, f"ZL={zl}, d={d}λ", tr, ok, det, "λ",
                hipotesis=("sin pérdidas", "stubs paralelo del mismo Z₀"))


def _parse_z(txt: str) -> Z:
    """«15-10j» o «15 - j10» → Z; admite solo número (real)."""
    s = txt.replace(" ", "").replace("ohm", "").replace("Ω", "").replace("j", "J")
    import re
    m2 = re.fullmatch(r"([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(?:([+-])J(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|([+-])(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)J)?", s)
    if not m2:
        raise EntradaInvalida(f"impedancia no válida: {txt!r} (usa «15-j10» o «15»)")
    re_ = Decimal(m2.group(1))
    if m2.group(2):
        im = Decimal(m2.group(3)) * (1 if m2.group(2) == "+" else -1)
    elif m2.group(4):
        im = Decimal(m2.group(5)) * (1 if m2.group(4) == "+" else -1)
    else:
        im = D0
    return Z(re_, im)


def _long_stub(b_norm: Decimal, tipo: str, pi: Decimal) -> Decimal:
    """Longitud (en λ) de un stub de susceptancia normalizada ``b_norm``: abierto tan βℓ = b; corto −cot βℓ = b."""
    if tipo == "abierto":
        x = decimal_atan2(b_norm, Decimal(1))                       # tan βℓ = b
    else:
        x = decimal_atan2(Decimal(1), -b_norm) if b_norm != 0 else pi / 2            # cot βℓ = −b ⇒ tan βℓ = −1/b
    if x < 0:
        x += pi
    return x / (2 * pi)


def _gamma_cascada(ZL: Z, Z0: Decimal, s: dict, dl: Decimal, bd: Decimal) -> Decimal:
    """|Γ| a la entrada: carga en paralelo con stub 1, línea de longitud d, stub 2 en paralelo (módulo rf de producción)."""
    pi = decimal_pi()
    ctx_line = lambda l_lam: LineZGamma(DecimalComplex(Z0, D0), PropagationConstant(D0, 2 * pi), l_lam)
    def stub_y(lam, tipo):
        carga = load_open() if tipo == "abierto" else load_short()
        zin = input_impedance(ctx_line(lam), carga)
        if zin.status == "INFINITE":
            return Z(0)
        return 1 / _zz(zin.require_finite())
    y_load = 1 / ZL
    y1 = y_load + stub_y(s["l1"], s["tipo"])
    z1 = 1 / y1
    zline = input_impedance(ctx_line(dl), load_impedance(_dc(z1))).require_finite()
    y2 = 1 / _zz(zline) + stub_y(s["l2"], s["tipo"])
    zin = 1 / y2
    gam = reflection_coefficient(load_impedance(_dc(zin)), DecimalComplex(Z0, D0)).value
    return DecimalComplex(gam.re, gam.im).abs() if hasattr(gam, "abs") else decimal_sqrt(gam.re ** 2 + gam.im ** 2)


# ---------------------------------------------------------------------------
# RF-14: transformador de varias secciones
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-multiseccion", "rf", "Transformador de λ/4 de varias secciones: binomial y Chebyshev",
    (("Z0", "ohm"), ("ZL", "ohm"), ("tipo", "binomial|chebyshev"), ("Gamma_m", "1"), ("BW", "1"), ("N", "1")),
    ("N", "impedancias", "BW", "theta_m", "ripple_exacto"),
    "binomial: Γ = A cos^Nθ, A = 2^{−N}(Z_L−Z₀)/(Z_L+Z₀), ln(Z_{n+1}/Z_n) ≈ 2^{−N}C(N,n)ln(Z_L/Z₀), "
    "BW = 2 − (4/π)arccos[(Γ_m/A)^{1/N}]; Chebyshev: Γ = A T_N(secθ_m cosθ), BW = 2 − 4θ_m/π",
    "teoría de pequeñas reflexiones; Z_L/Z₀ no extremo (las impedancias exactas se desvían en segundo orden)",
    "barrido en frecuencia del cascado exacto de N líneas λ/4 y localización de los bordes de banda por bisección", "RF"))


def _cheb_poly(N):
    """Coeficientes (en potencias de x) del polinomio de Chebyshev T_N, por recurrencia."""
    t0, t1 = [Decimal(1)], [D0, Decimal(1)]
    if N == 0:
        return t0
    for _ in range(N - 1):
        t2 = [D0] + [2 * c for c in t1]
        for i, c in enumerate(t0):
            t2[i] -= c
        t0, t1 = t1, t2
    return t1


def _zin_secciones(Zs, Z0, ZL, theta):
    """Z de entrada de N secciones (Z_1…Z_N desde el generador) con carga Z_L a la fase ``theta`` de cada una."""
    from academic_core.domain.circuits.math.trig import decimal_sincos
    s_th, c_th = decimal_sincos(theta)
    tg = s_th / c_th
    zr = ZL
    zi = D0
    for Zk in reversed(Zs):
        # Zk * (zin + j*Zk*tg) / (Zk + j*zin*tg) sin objetos Z intermedios
        nr = zr
        ni = zi + Zk * tg
        dr = Zk - zi * tg
        di = zr * tg
        den = dr * dr + di * di
        zr = Zk * (nr * dr + ni * di) / den
        zi = Zk * (ni * dr - nr * di) / den
    return Z(zr, zi)


def _gamma_mod(Zs, Z0, ZL, theta):
    zin = _zin_secciones(Zs, Z0, ZL, theta)
    return ((zin - Z0) / (zin + Z0)).abs()


def calc_multiseccion(z0: str, zl: str, gamma_m: str, tipo: str = "binomial", bw: str | None = None, n: str | None = None):
    """Número de secciones, impedancias y ancho de banda; comprueba con el cascado exacto."""
    calc = CALC["CI-CALC-multiseccion"]
    Z0, ZL, Gm = _q(z0, "ohm", "Z0"), _q(zl, "ohm", "ZL"), _num(gamma_m, "gamma_m")
    tp = tipo.strip().lower()
    if tp not in ("binomial", "chebyshev"):
        raise EntradaInvalida("tipo: binomial o chebyshev")
    if min(Z0, ZL) <= 0 or Z0 == ZL or not (0 < Gm < 1):
        raise EntradaInvalida("Z0, ZL > 0 distintos y 0 < Γ_m < 1")
    G0 = (ZL - Z0) / (ZL + Z0)                         # reflexión de continua (con signo)
    aG0 = abs(G0)
    if Gm >= aG0:
        raise EntradaInvalida("Γ_m ≥ |Γ(0)|: ya cumple con una sola unión, no hacen falta secciones")
    BWo = _num(bw, "BW") if bw is not None else None
    pi = decimal_pi()
    tr = Traza()
    with con_precision():
        def datos(N):
            if tp == "binomial":
                A = aG0 / 2 ** N * (2 ** N) / (2 ** N) if False else aG0 / 2 ** N
                # Γ = A cos^N θ con A = |Γ(0)|/2^N ·2^N… : la forma de Pozar es |Γ| = 2^N·A·cos^N, con A = 2^{-N}|Γ(0)|
                arg = (Gm / aG0) ** (Decimal(1) / N)             # cos θ_m = (Γ_m/|Γ(0)|)^{1/N}
                th_m = decimal_atan2(decimal_sqrt(1 - arg * arg), arg)
                return th_m, 2 - 4 * th_m / pi
            r = aG0 / Gm
            sec = ((r + decimal_sqrt(r * r - 1)).ln() / N).exp()
            sec = (sec + 1 / sec) / 2                                # cosh(arccosh(r)/N)
            th_m = decimal_atan2(decimal_sqrt(sec * sec - 1), Decimal(1))      # sec θ_m = sec ⇒ cos θ_m = 1/sec
            th_m = decimal_atan2(decimal_sqrt(1 - (1 / sec) ** 2), 1 / sec)
            return th_m, 2 - 4 * th_m / pi
        if n is not None:
            N = _entero(n, "N", 1, 50)
        else:
            N = 1
            while N < 12:
                th_m, bw_n = datos(N)
                if BWo is None or bw_n >= BWo:
                    break
                N += 1
        if not (1 <= N <= 12):
            raise EntradaInvalida("N fuera de [1, 12] o el ancho de banda pedido no se alcanza")
        th_m, bw_n = datos(N)
        sgn = 1 if ZL > Z0 else -1
        if tp == "binomial":
            lnr = (ZL / Z0).ln()
            zs, zprev = [], Z0
            for k in range(N):
                zk = zprev * (lnr * comb(N, k) / 2 ** N).exp()       # ln(Z_{k+1}/Z_k) ≈ 2^{−N}C(N,k)ln(Z_L/Z₀), sección k+1
                zs.append(zk); zprev = zk
            zs = [Z0 * (sum((lnr * comb(N, j) / 2 ** N for j in range(k + 1)), D0)).exp() for k in range(N)]
        else:
            # Γ(θ) = e^{−jNθ}·ΣΓ_n 2cos((N−2n)θ) = A e^{−jNθ} T_N(secθ_m cosθ), A = Γ_m
            def disenyo_cheb(Gm_d):
                r_ = aG0 / Gm_d
                sec = ((r_ + decimal_sqrt(r_ * r_ - 1)).ln() / N).exp()
                sec = (sec + 1 / sec) / 2                                 # sec θ_m = cosh(arccosh(|Γ(0)|/Γ_m)/N)
                thm = decimal_atan2(decimal_sqrt(1 - (1 / sec) ** 2), 1 / sec)
                TN = _cheb_poly(N)
                rhs = [Gm_d * c * sec ** k for k, c in enumerate(TN)]
                bases = [_cheb_poly(N - 2 * i) for i in range(N // 2 + 1)]
                cn = [D0] * len(bases)
                resto = rhs[:]
                for i in range(len(bases)):
                    k = N - 2 * i
                    cn[i] = resto[k] / bases[i][k]
                    for kk, c in enumerate(bases[i]):
                        resto[kk] -= cn[i] * c
                Gn = [cn[i] / 2 for i in range(len(bases))]
                if N % 2 == 0:
                    Gn[-1] = cn[-1]                                       # el término central no se duplica
                full = [None] * (N + 1)
                for i in range(len(bases)):
                    full[i] = Gn[i]; full[N - i] = Gn[i]
                # la teoría de pequeñas reflexiones no cierra exactamente el producto de saltos: se reescalan los
                # logaritmos de los saltos para que Z_{N+1} = Z_L exacta
                lg = [((1 + g_) / (1 - g_)).ln() for g_ in full]
                kappa = (ZL / Z0).ln() / sum(lg, D0)
                zs_, zprev_ = [], Z0
                for k in range(N):
                    zprev_ = zprev_ * (kappa * lg[k]).exp()
                    zs_.append(zprev_)
                return zs_, thm, kappa

            def rizado_exacto(zs_, thm):
                # |Γ(θ)| = |Γ(π−θ)| en el diseño Chebyshev simétrico (Z_1·Z_N = Z_0·Z_L):
                # se evalúan los 101 puntos de media banda y se reflejan; la malla
                # sigue teniendo 201 puntos. El punto reflejado del máximo se recalcula
                # directo para que el rizado (y el diseño) no cambien en el último dígito.
                muestras_ = [thm + (pi - 2 * thm) * Decimal(k) / 200 for k in range(101)]
                mitad = [_gamma_mod(zs_, Z0, ZL, th) for th in muestras_]
                vals_ = mitad + mitad[-2::-1]
                # la mitad reflejada difiere de su pareja directa en ~1e-49: para que el
                # máximo sea el mismo que el de los 201 puntos directos, se recalculan
                # directos los candidatos empatados a menos de 1e-40 (normalmente uno).
                tope = max(mitad)
                candidatos = [k for k, v in enumerate(mitad) if v >= tope - Decimal("1e-40")]
                mejores = [tope]
                for k in candidatos:
                    idx = 200 - k
                    if idx == k:
                        continue
                    th_esp = thm + (pi - 2 * thm) * Decimal(idx) / 200
                    v = _gamma_mod(zs_, Z0, ZL, th_esp)
                    vals_[idx] = v
                    mejores.append(v)
                return max(mejores), vals_

            Gm_d = Gm
            zs, th_m, kappa = disenyo_cheb(Gm_d)
            iteraciones = 0
            convergido = False
            R_ex = vals_ex = None
            for iteraciones in range(1, 9):
                R_ex, vals_ex = rizado_exacto(zs, th_m)
                if abs(R_ex - Gm) / Gm < Decimal("0.002"):
                    convergido = True
                    break
                Gm_d = Gm_d * Gm / R_ex                  # corrige el diseño para que el rizado exacto sea Γ_m
                zs, th_m, kappa = disenyo_cheb(Gm_d)
            bw_n = 2 - 4 * th_m / pi
            out_extra = {"escala_logaritmos": kappa, "Gm_diseno": Gm_d, "iteraciones_refinado": iteraciones}
        out = {"N": N, "impedancias": zs, "BW": bw_n, "theta_m": th_m, "theta_m_grados": th_m * 180 / pi,
               "tipo": tp, "G0": G0, "salto_final": ZL / zs[-1]}
        if tp == "chebyshev":
            out.update(out_extra)
        tr.anade("secciones", f"{tp}: N = {N}", despues=f"Z_n = {', '.join(str(round(x, 4)) for x in zs)} Ω; ancho de banda fraccional {bw_n}",
                 motivo="más secciones ensanchan la banda a igual Γ_m; el binomial es plano, el Chebyshev admite rizado Γ_m en la banda")
    # segundo camino: cascado exacto y bordes de banda por bisección
    ok, det = True, ""
    with con_precision():
        half = pi / 2
        g_centro = _gamma_mod(zs, Z0, ZL, half)
        # borde inferior de banda: θ < π/2 donde |Γ| sube hasta Γ_m (monótona en [0, π/2] para el binomial; en Chebyshev, última cresta)
        lo, hi = D0 + Decimal("1e-6"), half
        if tp == "binomial":
            for _ in range(160):
                mid = (lo + hi) / 2
                if _gamma_mod(zs, Z0, ZL, mid) > Gm:
                    lo = mid
                else:
                    hi = mid
            borde = (lo + hi) / 2
        else:
            # el rizado exacto máximo en la banda no pasa mucho de Γ_m. Si el
            # refinado convergió, zs/th_m son los mismos que evaluó su última
            # pasada: se reutilizan en vez de repetir 201 cascados.
            if convergido:
                rizado, vals_ = R_ex, vals_ex
            else:
                rizado, vals_ = rizado_exacto(zs, th_m)
            # las crestas de |Γ| en la banda: N como máximo (equirrizado)
            crestas = sum(1 for i_ in range(1, len(vals_) - 1) if vals_[i_] > vals_[i_ - 1] and vals_[i_] > vals_[i_ + 1] and vals_[i_] > Gm * Decimal("0.9"))
            borde = th_m
        if tp == "binomial":
            ok = abs(borde - th_m) <= Decimal("0.05") * th_m
            det = (f"cascado exacto de {N} secciones: |Γ| en el centro = {g_centro:.2e}; borde de banda θ = {borde} rad frente a "
                   f"θ_m = {th_m} (diferencia {abs(borde - th_m) / th_m:.2%} por la teoría de pequeñas reflexiones)")
            out["borde_exacto"] = borde
        else:
            out["ripple_exacto"] = rizado
            out["crestas_en_banda"] = crestas
            ok = abs(rizado - Gm) / Gm <= Decimal("0.01") and crestas <= N
            det = (f"cascado exacto: rizado máximo en la banda = {rizado} frente a Γ_m = {Gm} tras {out_extra['iteraciones_refinado']} "
                   f"corrección(es) del diseño de pequeñas reflexiones; {crestas} cresta(s) ≤ N = {N}")
        if not ok:
            det = "FUERA DE RANGO: " + det
    return _res(calc, "Γ = A cos^Nθ | A T_N(secθ_m cosθ)", out, f"{tp}, Z0={z0}, ZL={zl}, Γm={gamma_m}", tr, ok, det, "ohm",
                hipotesis=("pequeñas reflexiones", "secciones λ/4 a la frecuencia central"))


# ---------------------------------------------------------------------------
# RF-17: microstrip
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-microstrip", "rf", "Microstrip: análisis, síntesis, λ_g, longitud física y pérdidas",
    (("er", "1"), ("h", "m"), ("W", "m"), ("Z0", "ohm"), ("f", "Hz"), ("theta", "°"), ("tand", "1"), ("sigma", "S/m")),
    ("eeff", "Z0", "W_h", "lambda_g", "longitud", "alpha_c", "alpha_d"),
    "ε_eff = (ε_r+1)/2 + (ε_r−1)/2·(1+12h/W)^(−1/2); Z₀ = (60/√ε_eff)ln(8h/W + W/4h) (W/h ≤ 1), "
    "120π/(√ε_eff[W/h + 1,393 + 0,667 ln(W/h + 1,444)]) (W/h ≥ 1); síntesis de Hammerstad",
    "Hammerstad–Jensen sin dispersión ni espesor del conductor; válido para 0,05 ≲ W/h ≲ 20",
    "inversión por bisección de la fórmula de análisis (la síntesis cerrada es aproximada) y reanálisis de la W/h sintetizada", "RF"))


def _microstrip_analisis(er, wh):
    eeff = (er + 1) / 2 + (er - 1) / 2 / decimal_sqrt(1 + 12 / wh)
    if wh <= 1:
        z0 = 60 / decimal_sqrt(eeff) * (8 / wh + wh / 4).ln()
    else:
        z0 = 120 * decimal_pi() / (decimal_sqrt(eeff) * (wh + Decimal("1.393") + Decimal("0.667") * (wh + Decimal("1.444")).ln()))
    return eeff, z0


def _microstrip_sintesis(er, z0):
    pi = decimal_pi()
    A = z0 / 60 * decimal_sqrt((er + 1) / 2) + (er - 1) / (er + 1) * (Decimal("0.23") + Decimal("0.11") / er)
    wh_a = 8 * A.exp() / ((2 * A).exp() - 2)
    B = 377 * pi / (2 * z0 * decimal_sqrt(er))
    wh_b = 2 / pi * (B - 1 - (2 * B - 1).ln() + (er - 1) / (2 * er) * ((B - 1).ln() + Decimal("0.39") - Decimal("0.61") / er))
    return wh_a if wh_a <= 2 else wh_b, wh_a, wh_b


def calc_microstrip(er: str, h: str, w: str | None = None, z0: str | None = None, f: str | None = None,
                    theta: str | None = None, tand: str = "0", sigma: str = "5.8e7"):
    """Analiza una pista (dado ``W``) o sintetiza ``W`` (dado ``Z₀``) y da λ_g, longitud eléctrica y pérdidas."""
    calc = CALC["CI-CALC-microstrip"]
    ER, H = _num(er, "er"), _q(h, "m", "h")
    if ER < 1 or H <= 0:
        raise EntradaInvalida("ε_r ≥ 1 y h > 0")
    if (w is None) == (z0 is None):
        raise EntradaInvalida("da exactamente uno de W (análisis) o Z0 (síntesis)")
    tr = Traza()
    with con_precision():
        out: dict = {}
        if w is not None:
            W = _q(w, "m", "W")
            if W <= 0:
                raise EntradaInvalida("W > 0")
            wh = W / H
            eeff, Z = _microstrip_analisis(ER, wh)
            out.update({"W_h": wh, "eeff": eeff, "Z0": Z, "W": W})
            tr.anade("analisis", "Hammerstad", despues=f"W/h = {wh}, ε_eff = {eeff}, Z₀ = {Z} Ω",
                     motivo="el campo se reparte entre aire y sustrato: ε_eff queda entre 1 y ε_r")
        else:
            Zt = _q(z0, "ohm", "Z0")
            if Zt <= 0:
                raise EntradaInvalida("Z0 > 0")
            wh_s, wh_a, wh_b = _microstrip_sintesis(ER, Zt)
            # segundo camino: bisección sobre el análisis
            lo, hi = Decimal("0.01"), Decimal("50")
            for _ in range(200):
                mid = (lo * hi).sqrt()
                if _microstrip_analisis(ER, mid)[1] > Zt:
                    lo = mid
                else:
                    hi = mid
            wh_ex = (lo * hi).sqrt()
            eeff, Z = _microstrip_analisis(ER, wh_s)
            out.update({"W_h": wh_s, "W_h_exacta": wh_ex, "eeff": eeff, "Z0": Z, "W": wh_s * H, "W_exacta": wh_ex * H,
                        "rama": "W/h ≤ 2" if wh_a <= 2 else "W/h ≥ 2"})
            tr.anade("sintesis", "A, B de Hammerstad", despues=f"W/h = {wh_s} (exacta por bisección {wh_ex}), W = {wh_s * H} m",
                     motivo="la síntesis cerrada es aproximada: se verifica reanalizando; la bisección da la W/h exacta del análisis")
        lam_g = None
        if f is not None:
            Fh = _q(f, "Hz", "f")
            if Fh <= 0:
                raise EntradaInvalida("f > 0")
            lam0 = C0 / Fh
            lam_g = lam0 / decimal_sqrt(out["eeff"])
            out["lambda_g"] = lam_g
            if theta is not None:
                out["longitud"] = _num(theta, "theta") / 360 * lam_g
            Rs = decimal_sqrt(decimal_pi() * Fh * MU0 / _num(sigma, "sigma"))
            out["alpha_c"] = Rs / (out["Z0"] * out["W"])
            td = _num(tand, "tand")
            out["alpha_d"] = decimal_pi() * ER * (out["eeff"] - 1) * td / (decimal_sqrt(out["eeff"]) * (ER - 1) * lam0) if ER > 1 else D0
            tr.anade("pasos", "λ_g = λ₀/√ε_eff; ℓ = (θ/360°)λ_g", despues=f"λ_g = {lam_g} m"
                     + (f", ℓ = {out['longitud']} m" if "longitud" in out else ""),
                     motivo="la longitud física de un tramo de fase dada depende de ε_eff, no de ε_r")
    ok, det = True, ""
    with con_precision():
        if w is not None:
            # reanálisis y continuidad de Z₀ en W/h = 1
            e1, z1a = _microstrip_analisis(ER, Decimal("0.999999"))
            e2, z1b = _microstrip_analisis(ER, Decimal("1.000001"))
            salto = abs(z1a - z1b) / z1a
            ok = salto < Decimal("0.01") and 1 <= out["eeff"] <= ER
            det = f"ε_eff ∈ [1, ε_r] y la discontinuidad de Z₀ en W/h = 1 es {salto:.2%} (límite del modelo)"
        else:
            err = abs(out["Z0"] - Zt) / Zt
            err_w = abs(out["W_h"] - out["W_h_exacta"]) / out["W_h_exacta"]
            ok = err <= Decimal("0.02") and err_w <= Decimal("0.05")
            det = (f"reanálisis de la W/h sintetizada da Z₀ = {out['Z0']} Ω (error {err:.2%}); la bisección sobre el análisis da "
                   f"W/h = {out['W_h_exacta']} (diferencia {err_w:.2%})")
        if not ok:
            det = "DIFIERE: " + det
    return _res(calc, "Hammerstad: ε_eff, Z₀, W/h", out, f"ε_r={er}, h={h}", tr, ok, det, "ohm",
                hipotesis=("sin dispersión ni espesor del conductor", "0,05 ≲ W/h ≲ 20"))


# ---------------------------------------------------------------------------
# RF-24: guía de onda rectangular
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-guia-onda", "rf", "Guía rectangular: corte, λ_g, impedancias, modos y cavidad",
    (("a", "m"), ("b", "m"), ("er", "1"), ("f", "Hz"), ("m", "1"), ("n", "1"), ("d", "m"), ("p", "1")),
    ("fc10", "fc", "lambda_g", "vp", "vg", "Z_TE", "Z_TM", "modos", "alpha_ev"),
    "f_c,mn = (c/(2π√ε_r))·√((mπ/a)² + (nπ/b)²); λ_g = λ/√(1−(f_c/f)²); v_pv_g = c²/ε_r; Z_TE = η/√(1−(f_c/f)²); "
    "cavidad f_mnp = (c/2√ε_r)·√((m/a)² + (n/b)² + (p/d)²)",
    "guía rellena de dieléctrico homogéneo, paredes conductoras perfectas; por debajo del corte la onda es evanescente",
    "identidades de dispersión (β² + k_c² = k², v_pv_g = c²/ε_r, Z_TEZ_TM = η²) y enumeración de todos los modos (m, n)", "RF"))


def calc_guia_onda(a: str, f: str, b: str | None = None, er: str = "1", m: str = "1", n: str = "0", d: str | None = None,
                   p: str = "1", modos_max: str = "6"):
    """Parámetros de propagación del modo ``TE_mn`` (o ``TM_mn``) a ``f``, lista de modos y resonancia de cavidad."""
    calc = CALC["CI-CALC-guia-onda"]
    A, Fh, ER = _q(a, "m", "a"), _q(f, "Hz", "f"), _num(er, "er")
    B = _q(b, "m", "b") if b is not None else A / 2
    mm, nn = _entero(m, "m", 0), _entero(n, "n", 0)
    if min(A, B, Fh) <= 0 or ER < 1 or (mm == 0 and nn == 0) or mm < 0 or nn < 0:
        raise EntradaInvalida("a, b, f > 0, ε_r ≥ 1 y (m, n) ≠ (0, 0)")
    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        c_med = C0 / decimal_sqrt(ER)
        eta = ETA0 / decimal_sqrt(ER)
        kc = decimal_sqrt((mm * pi / A) ** 2 + (nn * pi / B) ** 2)
        fc = c_med * kc / (2 * pi)
        fc10 = c_med / (2 * A)
        k = 2 * pi * Fh / c_med
        out = {"fc": fc, "fc10": fc10, "kc": kc, "k": k, "eta": eta, "modo": f"({mm},{nn})"}
        # lista de modos ordenados por corte
        modos = []
        for i in range(0, 7):
            for j in range(0, 7):
                if i == 0 and j == 0:
                    continue
                fcij = c_med * decimal_sqrt((i * pi / A) ** 2 + (j * pi / B) ** 2) / (2 * pi)
                tipos = []
                if i > 0 or j > 0:
                    tipos.append("TE")
                if i > 0 and j > 0:
                    tipos.append("TM")
                for t_ in tipos:
                    modos.append((fcij, f"{t_}{i}{j}"))
        modos.sort(key=lambda x: (x[0], x[1]))
        mmax = _entero(modos_max, "modos_max")
        out["modos"] = [(fcm, nombre, "propaga" if fcm < Fh else "evanescente") for fcm, nombre in modos[:mmax]]
        out["banda_monomodo"] = (fc10, min(2 * fc10, c_med / (2 * B)) if B < A else 2 * fc10)
        if Fh > fc:
            r = decimal_sqrt(1 - (fc / Fh) ** 2)
            beta = k * r
            out.update({"beta": beta, "lambda_g": (2 * pi / k) / r, "vp": c_med / r, "vg": c_med * r, "Z_TE": eta / r, "Z_TM": eta * r,
                        "propaga": True})
            tr.anade("propagacion", "β = k√(1−(f_c/f)²)", despues=f"f_c = {fc} Hz, λ_g = {out['lambda_g']} m, Z_TE = {out['Z_TE']} Ω",
                     motivo="por encima del corte la onda avanza con fase más rápida (v_p > c) y energía más lenta (v_g < c)")
        else:
            alpha = k * decimal_sqrt((fc / Fh) ** 2 - 1)
            out.update({"alpha_ev": alpha, "propaga": False})
            tr.anade("evanescente", "α = k√((f_c/f)² − 1)", despues=f"f < f_c: onda evanescente, α = {alpha} Np/m",
                     motivo="por debajo del corte el campo decae exponencialmente: la guía es un filtro paso alto")
        if d is not None:
            Dd = _q(d, "m", "d")
            pp = _entero(p, "p", 0)
            if Dd <= 0 or pp < 0:
                raise EntradaInvalida("d > 0 y p ≥ 0")
            fres = c_med / 2 * decimal_sqrt((mm / A) ** 2 + (nn / B) ** 2 + (pp / Dd) ** 2)
            out["f_cavidad"] = fres
            tr.anade("cavidad", "f_mnp", despues=f"{fres} Hz", motivo="una cavidad es un trozo de guía cerrado por dos paredes: p semilongitudes")
    ok, det = True, ""
    with con_precision():
        partes = []
        if out.get("propaga"):
            v1 = _cerca(out["beta"] ** 2 + out["kc"] ** 2, k ** 2, Decimal("1e-30"))
            v2 = _cerca(out["vp"] * out["vg"], c_med ** 2, Decimal("1e-30"))
            v3 = _cerca(out["Z_TE"] * out["Z_TM"], eta ** 2, Decimal("1e-30"))
            v4 = _cerca(out["lambda_g"] * out["beta"], 2 * pi, Decimal("1e-30"))
            ok = v1 and v2 and v3 and v4
            partes.append("β² + k_c² = k², v_pv_g = c²/ε_r, Z_TEZ_TM = η² y λ_gβ = 2π")
        # enumeración independiente: los cortes de la lista cumplen f_c² = f_c10² (m² + (na/b)²)
        for fcm, nombre, _ in out["modos"]:
            i, j = int(nombre[2]), int(nombre[3])
            ok = ok and _cerca(fcm ** 2, fc10 ** 2 * (i ** 2 + (j * A / B) ** 2), Decimal("1e-30"))
        partes.append("cortes de los modos = f_c10²(m² + (na/b)²)")
        ok = ok and out["modos"][0][1] == ("TE10" if B <= A else "TE01")
        det = "; ".join(partes) if ok else "DIFIERE: " + "; ".join(partes)
    return _res(calc, "f_c = (c/2π√ε_r)√((mπ/a)²+(nπ/b)²)", out, f"a={a}, f={f}", tr, ok, det, "Hz",
                hipotesis=("paredes perfectas", "dieléctrico homogéneo"))


# ---------------------------------------------------------------------------
# Propagación en un medio con ε complejo (pasivo o activo) y onda plana por su exponente (2026-11-30)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-propagacion-medio", "rf", "Onda TEM en un medio con ε complejo: k, α, β, λ (también medios activos, α < 0)",
    (("f", "Hz"), ("eps_r", "1"), ("factor_eps", "complejo"), ("mu_r", "1")),
    ("beta", "alfa", "lambda", "vp", "activo"),
    "convenio e^{jωt}: V(z) = V₀·e^{−jkz}, k = ω√(μ₀μ_r·ε₀ε_r·F) con la rama Re k > 0 (onda hacia +z); k = β − jα; "
    "α < 0 ⇔ Im ε > 0 (medio con ganancia)",
    "medio homogéneo e isótropo; la onda viaja en +z; sin dispersión de μ",
    "α y β por las fórmulas reales α, β = ω√(με′/2)·√(√(1+t²) ∓ 1), t = ε″/ε′, con el signo de α el de −ε″", "RF"))


def calc_propagacion_medio(f: str, eps_r: str, factor_eps: str = "1", mu_r: str = "1"):
    """Constante de propagación de una onda TEM en ε = ε₀·ε_r·F (F complejo, p. ej. «1+0.01j»).

    Con el convenio e^{jωt} de 6.013, un ε con parte imaginaria **positiva** da ganancia: α < 0 y
    ``activo = True`` (antes el motor rehusaba toda α < 0)."""
    calc = CALC["CI-CALC-propagacion-medio"]
    F_, Er, Mur = _q(f, "Hz", "f"), _num(eps_r, "ε_r"), _num(mu_r, "μ_r")
    Fe = _parse_z(factor_eps)
    if F_ <= 0 or Er <= 0 or Mur <= 0 or Fe.r <= 0:
        raise EntradaInvalida("f, ε_r, μ_r > 0 y Re(factor) > 0")
    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        w = 2 * pi * F_
        k = (Fe * (Er * Mur)).sqrt() * (w / C0)       # rama principal: Re k > 0
        beta, alfa = k.r, -k.i
        lam = 2 * pi / beta
        tr.anade("k", "k = (ω/c)·√(μ_r·ε_r·F)", despues=f"k = {k.r} {'+' if k.i >= 0 else '−'} j{abs(k.i)} m⁻¹",
                 motivo="rama con Re k > 0: la onda avanza hacia +z")
        tr.anade("alfa", "k = β − jα", despues=f"β = {beta} rad/m, α = {alfa} m⁻¹, λ = {lam} m",
                 motivo="e^{−jkz} = e^{−jβz}·e^{−αz}")
        if alfa < 0:
            tr.anade("activo", "α < 0", despues="la amplitud crece con z: el medio amplifica",
                     motivo="Im ε > 0 con e^{jωt} es ganancia, no pérdida")
        # segundo camino: fórmulas reales
        ep, epp = Er * Fe.r, Er * Fe.i
        t = epp / ep
        raiz = decimal_sqrt(1 + t * t)
        base = w / C0 * decimal_sqrt(Mur * ep / 2)
        b2 = base * decimal_sqrt(raiz + 1)
        a2 = base * decimal_sqrt(raiz - 1) * (-1 if epp > 0 else 1)
        ok = _cerca(b2, beta, Decimal("1e-30")) and (abs(a2 - alfa) <= abs(beta) * Decimal("1e-30"))
    return _res(calc, "k = ω√(με) = β − jα",
                {"beta": beta, "alfa": alfa, "lambda": lam, "vp": w / beta, "activo": alfa < 0},
                f"f={f}, ε_r={eps_r}·({factor_eps}), μ_r={mu_r}", tr, ok,
                "α, β por las fórmulas reales con t = ε″/ε′", "",
                hipotesis=("convenio e^{jωt}", "onda hacia +z"))


registra(Calculadora(
    "CI-CALC-onda-plana", "rf", "Onda plana dada por su exponente: k, ω por la relación de dispersión y TE/TM",
    (("exponente", "coeficientes de x, y, z"), ("eps_r", "1"), ("mu_r", "1"), ("campo", "E|H"),
     ("componentes", "ejes del campo")),
    ("kx", "ky", "kz", "k0", "omega", "tipo"),
    "campo ∝ e^{a_x·x + a_y·y + a_z·z} = e^{−j(k_x x + k_y y + k_z z)} ⇒ k_i = j·a_i; k₀² = k_x² + k_y² + k_z² = ω²μ_rε_r/c²; "
    "TM respecto de z si H no tiene componente z, TE si E no la tiene",
    "medio sin pérdidas (ω real); propagación respecto del eje z para TE/TM",
    "k₀ por la suma de componentes en otro orden y ω que vuelve a dar ese k₀", "RF"))


def calc_onda_plana(exponente: dict, eps_r: str = "1", mu_r: str = "1", campo: str | None = None,
                    componentes: str | None = None):
    """``exponente``: los coeficientes de x, y, z en el exponente tal como se escriben (``{"z": "-j", "y": "-0.6"}``
    para e^{−jz − 0,6y}); ``campo`` y ``componentes`` («x», «xy»…) para clasificar la onda como TE o TM respecto de z."""
    calc = CALC["CI-CALC-onda-plana"]
    Er, Mur = _num(eps_r, "ε_r"), _num(mu_r, "μ_r")
    if not exponente or any(e not in ("x", "y", "z") for e in exponente):
        raise EntradaInvalida("exponente: coeficientes de x, y o z")

    def coef(txt: str) -> Z:
        """«-j», «j», «-0.6», «-0.6j», «2-3j»: número real, imaginario puro o complejo."""
        t = str(txt).replace(" ", "")
        if t.endswith("j") and not any(ch in "+-" for ch in t[1:-1]):
            cuerpo = t[:-1]
            return Z(0, Decimal(cuerpo + "1") if cuerpo in ("", "+", "-") else Decimal(cuerpo))
        return _parse_z(t)

    tr = Traza()
    with con_precision():
        k = {e: J * coef(exponente.get(e, "0")) for e in ("x", "y", "z")}
        k2 = k["x"] * k["x"] + k["y"] * k["y"] + k["z"] * k["z"]
        if abs(k2.i) > Decimal("1e-40") * max(Decimal(1), k2.abs()) or k2.r <= 0:
            raise EntradaInvalida(f"k₀² = {k2.r} + j{k2.i} no es real positivo: no es una onda en un medio sin pérdidas")
        k0 = decimal_sqrt(k2.r)
        w = k0 * C0 / decimal_sqrt(Er * Mur)
        tipo = None
        if campo is not None:
            if campo.upper() not in ("E", "H") or not componentes or set(componentes) - set("xyz"):
                raise EntradaInvalida("campo E o H y sus componentes (x, y, z)")
            if "z" not in componentes and k["x"].abs() == 0 and k["y"].abs() == 0:
                tipo = "TEM"                                     # avanza por z: ni E ni H tienen componente z
            elif "z" not in componentes:
                tipo = "TM" if campo.upper() == "H" else "TE"
            else:
                tipo = "ni TE ni TM con solo este campo"
        tr.anade("k", "k_i = j·a_i; k₀² = Σ k_i²", despues=f"k₀² = {k2.r}, k₀ = {k0} m⁻¹",
                 motivo="la onda cumple la ecuación de Helmholtz: k₀ es el número de onda del medio")
        tr.anade("omega", "ω = k₀·c/√(μ_rε_r)", despues=f"ω = {w} rad/s", motivo="relación de dispersión")
        k2b = k["z"] * k["z"] + k["x"] * k["x"] + k["y"] * k["y"]
        ok = _cerca(k2b.r, k2.r, Decimal("1e-40")) and _cerca((w * decimal_sqrt(Er * Mur) / C0) ** 2, k2.r, Decimal("1e-30"))
    return _res(calc, "k₀² = k_x² + k_y² + k_z²",
                {"kx": k["x"], "ky": k["y"], "kz": k["z"], "k0": k0, "omega": w, "tipo": tipo},
                f"exponente={exponente}", tr, ok, "k₀ por otro orden y ω que lo devuelve", "",
                hipotesis=("medio sin pérdidas", "TE/TM respecto de z"))


# ---------------------------------------------------------------------------
# Plasma, profundidad de penetración en conductores y frontera dieléctrica (2026-11-30)
# ---------------------------------------------------------------------------

_ME = Decimal("9.1093837015e-31")
_QE = Decimal("1.602176634e-19")
_EPS0 = Decimal("8.8541878128e-12")


def _ctes(me, qe, eps0, mu0):
    return (_num(me, "m_e") if me else _ME, _num(qe, "q") if qe else _QE,
            _num(eps0, "ε₀") if eps0 else _EPS0, _num(mu0, "μ₀") if mu0 else MU0)


registra(Calculadora(
    "CI-CALC-plasma", "rf", "Plasma: frecuencia de plasma y profundidad de penetración por debajo de ella",
    (("ne", "m-3"), ("f", "Hz"), ("me", "kg"), ("q", "C"), ("eps0", "F/m"), ("mu0", "H/m")),
    ("wp", "fp", "delta", "k"),
    "ω_p = √(n_e q²/(m_e ε₀)); k = √(μ₀ε₀)·√(ω² − ω_p²); con ω < ω_p, k = −j/δ y δ = 1/(√(μ₀ε₀)·√(ω_p² − ω²)); "
    "con ω → 0, δ = √(m_e/(μ₀ n_e q²))",
    "plasma frío sin colisiones; μ = μ₀ y ε = ε₀ fuera de los electrones libres",
    "δ por la forma de ω → 0 y por la general en ω = 0, y ω_p que vuelve a dar n_e", "RF"))


def calc_plasma(ne: str, f: str = "0 Hz", me: str | None = None, q: str | None = None,
                eps0: str | None = None, mu0: str | None = None):
    """Frecuencia de plasma y profundidad de penetración (constantes sustituibles por las del curso)."""
    calc = CALC["CI-CALC-plasma"]
    Ne = _leer(ne, "concentracion", "n_e") if " " in str(ne).strip() else _num(ne, "n_e")
    F_ = _q(f, "Hz", "f")
    Me, Qe, E0, M0 = _ctes(me, q, eps0, mu0)
    if Ne <= 0 or F_ < 0 or min(Me, Qe, E0, M0) <= 0:
        raise EntradaInvalida("n_e > 0, f ≥ 0 y constantes > 0")
    tr = Traza()
    with con_precision():
        wp = decimal_sqrt(Ne * Qe * Qe / (Me * E0))
        w = 2 * decimal_pi() * F_
        v = 1 / decimal_sqrt(M0 * E0)
        delta = k = None
        if w < wp:
            delta = v / decimal_sqrt(wp * wp - w * w)
            tr.anade("delta", "δ = 1/(√(μ₀ε₀)·√(ω_p² − ω²))", despues=f"ω_p = {wp} rad/s, δ = {delta} m",
                     motivo="por debajo de ω_p la onda no se propaga: decae como e^{−z/δ}")
        else:
            k = decimal_sqrt(w * w - wp * wp) / v
            tr.anade("k", "k = √(μ₀ε₀)·√(ω² − ω_p²)", despues=f"k = {k} rad/m", motivo="por encima de ω_p se propaga")
        ok = True
        if delta is not None and w == 0:
            ok = _cerca(decimal_sqrt(Me / (M0 * Ne * Qe * Qe)), delta, Decimal("1e-40"))
        ok = ok and _cerca(wp * wp * Me * E0 / (Qe * Qe), Ne, Decimal("1e-40"))
    return _res(calc, "ω_p = √(n_e q²/(m_e ε₀))",
                {"wp": wp, "fp": wp / (2 * decimal_pi()), "delta": delta, "k": k},
                f"n_e={ne}, f={f}", tr, ok, "δ de ω → 0 y ω_p que devuelve n_e", "m",
                hipotesis=("plasma frío sin colisiones",))


registra(Calculadora(
    "CI-CALC-frecuencia-profundidad", "rf",
    "Conductor: frecuencia a la que la profundidad de penetración vale δ (exacta y de buen conductor)",
    (("sigma", "S/m"), ("delta", "m"), ("eps_r", "1"), ("mu_r", "1"), ("eps0", "F/m"), ("mu0", "H/m")),
    ("w", "f", "w_buen_conductor", "f_buen_conductor", "delta_min"),
    "k′² − k″² = ω²με, 2k′k″ = ωμσ con k″ = 1/δ ⇒ ω = (2/δ²)·(μ²σ² − 4με/δ²)^{−1/2}; "
    "buen conductor: ω = 2/(μσδ²); exige δ > δ_min = (2/σ)·√(ε/μ)",
    "medio homogéneo con σ, ε y μ constantes (sin dispersión)",
    "k complejo de ε_c = ε − jσ/ω en la ω hallada: su parte imaginaria vale 1/δ", "RF"))


def calc_frecuencia_profundidad(sigma: str, delta: str, eps_r: str = "1", mu_r: str = "1",
                                eps0: str | None = None, mu0: str | None = None):
    """La ω (y f) a la que un medio de conductividad σ tiene profundidad de penetración δ."""
    calc = CALC["CI-CALC-frecuencia-profundidad"]
    S = _num(sigma.replace("S/m", "").strip(), "σ")
    Dl = _leer(delta, "longitud", "δ") if " " in str(delta).strip() else _num(delta, "δ")
    Er, Mr = _num(eps_r, "ε_r"), _num(mu_r, "μ_r")
    _, _, E0, M0 = _ctes(None, None, eps0, mu0)
    if min(S, Dl, Er, Mr) <= 0:
        raise EntradaInvalida("σ, δ, ε_r y μ_r > 0")
    tr = Traza()
    with con_precision():
        mu, eps = M0 * Mr, E0 * Er
        dmin = 2 / S * decimal_sqrt(eps / mu)
        if Dl <= dmin:
            raise EntradaInvalida(f"δ = {Dl} m ≤ δ_min = {dmin} m: ninguna frecuencia da esa profundidad")
        w = 2 / (Dl * Dl) / decimal_sqrt(mu * mu * S * S - 4 * mu * eps / (Dl * Dl))
        wb = 2 / (mu * S * Dl * Dl)
        pi = decimal_pi()
        tr.anade("exacta", "ω = (2/δ²)(μ²σ² − 4με/δ²)^{−1/2}", despues=f"ω = {w} rad/s, f = {w / (2 * pi)} Hz",
                 motivo="de las partes real e imaginaria de k² = ω²μ(ε − jσ/ω)")
        tr.anade("aprox", "ω ≈ 2/(μσδ²)", despues=f"ω = {wb} rad/s (σ/(ωε) = {S / (wb * eps)})",
                 motivo="aproximación de buen conductor, σ ≫ ωε")
        # segundo camino: k de ε_c en la ω hallada
        kc = (Z(eps, -S / w) * (mu * w * w)).sqrt()     # k = ω√(μ ε_c), rama Re k > 0
        ok = _cerca(-kc.i, 1 / Dl, Decimal("1e-30"))
    return _res(calc, "ω = (2/δ²)(μ²σ² − 4με/δ²)^{−1/2}",
                {"w": w, "f": w / (2 * pi), "w_buen_conductor": wb, "f_buen_conductor": wb / (2 * pi),
                 "delta_min": dmin}, f"σ={sigma}, δ={delta}", tr, ok, "Im k de ε − jσ/ω = −1/δ", "rad/s",
                hipotesis=("σ, ε, μ constantes",))


registra(Calculadora(
    "CI-CALC-frontera-dielectrica", "rf",
    "Frontera entre dieléctricos: reflexión a incidencia normal y ángulo de Brewster desde las ε_r",
    (("eps1_r", "1"), ("eps2_r", "1"), ("mu1_r", "1"), ("mu2_r", "1")),
    ("n1", "n2", "r", "R", "T", "brewster_grados"),
    "η = η₀√(μ_r/ε_r); r = (η₂ − η₁)/(η₂ + η₁); R = r²; θ_B = atan(n₂/n₁) (μ₁ = μ₂)",
    "medios sin pérdidas, isótropos; Brewster solo con μ₁ = μ₂ (polarización TM)",
    "R + T = 1 con T = (η₁/η₂)·|1 + r|² y Brewster por r_TM(θ_B) = 0", "RF"))


def calc_frontera_dielectrica(eps1_r: str, eps2_r: str, mu1_r: str = "1", mu2_r: str = "1"):
    """Reflexión normal y ángulo de Brewster entre dos dieléctricos dados por su permitividad relativa."""
    calc = CALC["CI-CALC-frontera-dielectrica"]
    e1, e2, m1, m2 = (_num(x, n) for x, n in ((eps1_r, "ε₁"), (eps2_r, "ε₂"), (mu1_r, "μ₁"), (mu2_r, "μ₂")))
    if min(e1, e2, m1, m2) <= 0:
        raise EntradaInvalida("permitividades y permeabilidades relativas > 0")
    tr = Traza()
    with con_precision():
        n1, n2 = decimal_sqrt(e1 * m1), decimal_sqrt(e2 * m2)
        h1, h2 = decimal_sqrt(m1 / e1), decimal_sqrt(m2 / e2)
        r = (h2 - h1) / (h2 + h1)
        R = r * r
        T = h1 / h2 * (1 + r) ** 2
        tb = None
        if m1 == m2:
            tb = decimal_atan2(n2, n1) * 180 / decimal_pi()
        tr.anade("r", "r = (η₂ − η₁)/(η₂ + η₁)", despues=f"n₁ = {n1}, n₂ = {n2}, r = {r}, R = {R}",
                 motivo="continuidad de E y H tangenciales en la frontera")
        if tb is not None:
            tr.anade("brewster", "θ_B = atan(n₂/n₁)", despues=f"θ_B = {tb}°", motivo="la onda TM no se refleja")
        ok = _cerca(R + T, Decimal(1), Decimal("1e-40"))
        if tb is not None:
            t = tb * decimal_pi() / 180
            st = n1 / n2 * decimal_sin(t)
            ct2 = decimal_sqrt(1 - st * st)
            rtm = (n1 * ct2 - n2 * decimal_cos(t)) / (n1 * ct2 + n2 * decimal_cos(t))
            ok = ok and abs(rtm) <= Decimal("1e-40")
    return _res(calc, "r = (η₂ − η₁)/(η₂ + η₁)", {"n1": n1, "n2": n2, "r": r, "R": R, "T": T, "brewster_grados": tb},
                f"ε₁={eps1_r}, ε₂={eps2_r}", tr, ok, "R + T = 1 y r_TM(θ_B) = 0", "",
                hipotesis=("sin pérdidas", "incidencia normal para r"))


__all__ = ["calc_linea_inversa", "calc_rebotes", "calc_pulso_linea", "calc_doble_stub", "calc_multiseccion",
           "calc_microstrip", "calc_guia_onda", "calc_propagacion_medio", "calc_onda_plana",
           "calc_plasma", "calc_frecuencia_profundidad", "calc_frontera_dielectrica"]
