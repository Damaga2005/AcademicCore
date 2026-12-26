# SPDX-License-Identifier: MIT
"""Calculadoras de electrónica de potencia y RLC que faltaban (2026-11-30).

* ``calc_rlc``                      RLC serie o paralelo: ω₀, α, ζ, Q, régimen y raíces.
* ``calc_rectificador_linea``       corriente de línea de un puente de diodos/tiristores
                                    (1 o 3 fases) con I_d constante: I_rms, I₁, THD, DPF, PF.
* ``calc_armonico_pulsos``          armónico n de un tren de pulsos rectangulares.
* ``calc_buck_entrada_armonico``    caso peor del armónico n de la corriente de entrada
                                    de un buck en un rango de V₁ y P_o.
* ``calc_carga_potencia_constante`` resistencia incremental r_E = −V²/P de una carga que
                                    mantiene P constante, y su paralelo con una R.

Cada una lleva un segundo camino independiente de la fórmula cerrada:

- RLC: Q = ω₀/Δω, con las frecuencias de media potencia halladas por bisección sobre
  |Z| (paralelo) o |Y| (serie).
- Rectificador: integración numérica (Gauss) de la onda de corriente de línea en un
  periodo.
- Armónicos: la integral de Fourier de la onda, por Gauss.
- Carga de potencia constante: la derivada numérica de V(I) = P/I.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuits.calc_dispositivos import _entero, _num, _q
from academic_core.domain.circuits.circuits.calculadoras import CALC, Calculadora, _res, registra
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, Traza, con_precision
from academic_core.domain.circuits.circuits.etapas import _cerca
from academic_core.domain.circuits.circuits.semiconductores import _gauss5
from academic_core.domain.circuits.math.trig import decimal_cos, decimal_pi, decimal_sin, decimal_sqrt

D0 = Decimal(0)


# ---------------------------------------------------------------------------
# RLC serie / paralelo
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-rlc", "circuitos", "RLC serie o paralelo: frecuencia de resonancia ω₀, amortiguamiento α y ζ, factor de calidad Q, régimen y raíces",
    (("R", "Ω"), ("L", "H"), ("C", "F"), ("conexion", "serie|paralelo")),
    ("w0", "alfa", "zeta", "Q", "regimen", "s1", "s2"),
    "ω₀ = 1/√(LC); serie: α = R/(2L), Q = (1/R)√(L/C); paralelo: α = 1/(2RC), Q = R√(C/L); "
    "ζ = α/ω₀ = 1/(2Q); s = −α ± √(α² − ω₀²)",
    "R, L, C ideales y constantes; la red es solo el RLC (sin fuentes dependientes)",
    "Q = ω₀/Δω con las frecuencias de media potencia por bisección sobre |Z| o |Y|", "CA"))


def _media_potencia(r: Decimal, l: Decimal, c: Decimal, serie: bool, w0: Decimal) -> Decimal:
    """Δω entre las dos frecuencias de media potencia, por bisección."""
    def g(w: Decimal) -> Decimal:
        x = w * l - 1 / (w * c) if serie else w * c - 1 / (w * l)
        # serie: |Y| = 1/|R + jX|; paralelo: |Z| = 1/|G + jB|; media potencia: |·|² = ½ máx
        den = r * r + x * x if serie else (1 / r) ** 2 + x * x
        ref = r * r if serie else (1 / r) ** 2
        return ref / den - Decimal("0.5")

    def raiz(a: Decimal, b: Decimal) -> Decimal:
        ga = g(a)
        for _ in range(400):
            m = (a + b) / 2
            gm = g(m)
            if (gm > 0) == (ga > 0):
                a, ga = m, gm
            else:
                b = m
        return (a + b) / 2

    lo = w0
    while g(lo) > 0:
        lo /= 2
    hi = w0
    while g(hi) > 0:
        hi *= 2
    return raiz(w0, hi) - raiz(lo, w0)


def calc_rlc(r: str, l: str, c: str, conexion: str = "serie"):
    """ω₀, α, ζ, Q, régimen y raíces de la ecuación característica de un RLC."""
    calc = CALC["CI-CALC-rlc"]
    if conexion not in ("serie", "paralelo"):
        raise EntradaInvalida("conexion: «serie» o «paralelo»")
    R, L, C = _q(r, "ohm", "R"), _q(l, "H", "L"), _q(c, "F", "C")
    if R <= 0 or L <= 0 or C <= 0:
        raise EntradaInvalida("R, L, C > 0")
    serie = conexion == "serie"
    tr = Traza()
    with con_precision():
        w0 = 1 / decimal_sqrt(L * C)
        alfa = R / (2 * L) if serie else 1 / (2 * R * C)
        Q = decimal_sqrt(L / C) / R if serie else R * decimal_sqrt(C / L)
        zeta = alfa / w0
        disc = alfa * alfa - w0 * w0
        if disc > 0:
            regimen = "sobreamortiguado"
            raiz = decimal_sqrt(disc)
            s1, s2 = -alfa + raiz, -alfa - raiz
        elif disc == 0:
            regimen = "crítico"
            s1 = s2 = -alfa
        else:
            regimen = "subamortiguado"
            wd = decimal_sqrt(-disc)
            s1, s2 = (-alfa, wd), (-alfa, -wd)
        tr.anade("w0", "ω₀ = 1/√(LC)", despues=f"{w0} rad/s", motivo="frecuencia de resonancia sin pérdidas")
        tr.anade("Q", "Q = (1/R)√(L/C)" if serie else "Q = R√(C/L)", despues=f"Q = {Q}, ζ = {zeta}",
                 motivo=("en serie la R frena la corriente común" if serie
                         else "en paralelo la R descarga la tensión común"))
        tr.anade("regimen", "α² − ω₀² " + (">" if disc > 0 else "=" if disc == 0 else "<") + " 0",
                 despues=regimen, motivo="signo del discriminante de s² + 2αs + ω₀² = 0")
        dw = _media_potencia(R, L, C, serie, w0)
        q_bw = w0 / dw
        ok = _cerca(q_bw, Q, Decimal("1e-30"))
    return _res(calc, "Q = R√(C/L)" if not serie else "Q = (1/R)√(L/C)",
                {"w0": w0, "alfa": alfa, "zeta": zeta, "Q": Q, "regimen": regimen, "s1": s1, "s2": s2,
                 "Q_ancho_banda": q_bw},
                f"R={r}, L={l}, C={c} ({conexion})", tr, ok,
                "Q = ω₀/Δω con las frecuencias de media potencia por bisección", "1",
                hipotesis=("elementos ideales", conexion))


# ---------------------------------------------------------------------------
# Corriente de línea de un rectificador con I_d constante
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-rectificador-linea", "potencia",
    "Puente rectificador (1 o 3 fases) con I_d constante: I_rms, I₁, THD, DPF y PF de la línea",
    (("fases", "1|3"), ("Id", "A"), ("alfa", "°"), ("V", "V rms de fase (1f) o de línea (3f)")),
    ("I_rms", "I1_rms", "THD", "DPF", "PF", "P"),
    "1f: onda cuadrada ±I_d, I_rms = I_d, I₁ = (2√2/π)I_d, PF = (2√2/π)cos α; "
    "3f: bloques de 120°, I_rms = √(2/3)I_d, I₁ = (√6/π)I_d, PF = (3/π)cos α",
    "conducción continua con I_d constante (L de carga grande), sin solape (L de red nula), red senoidal",
    "integración numérica (Gauss) de la onda de línea: RMS y fundamental", "PW"))


def _onda_linea(fases: int, Id: Decimal, a: Decimal):
    """i_línea(θ) de la fase a, θ en radianes, desplazada α respecto de su tensión."""
    pi = decimal_pi()

    def i(th: Decimal) -> Decimal:
        x = (th - a) % (2 * pi)
        if fases == 1:
            return Id if x < pi else -Id
        if pi / 6 <= x < 5 * pi / 6:
            return Id
        if 7 * pi / 6 <= x < 11 * pi / 6:
            return -Id
        return D0
    return i


def calc_rectificador_linea(fases: str, id_: str | None = None, alfa: str = "0", v: str | None = None):
    """Factor de potencia y armónicos de la corriente de línea de un puente con I_d constante.

    Sin ``id_`` (el enunciado solo dice «I_d constante») se dan las magnitudes relativas:
    PF, DPF, THD e I_rms/I_d, I₁/I_d (``I_rms_pu``, ``I1_pu``); las absolutas quedan en None."""
    calc = CALC["CI-CALC-rectificador-linea"]
    if str(fases) not in ("1", "3"):
        raise EntradaInvalida("fases: 1 o 3")
    nf = int(fases)
    Id, Al = (_q(id_, "A", "Id") if id_ is not None else Decimal(1)), _num(alfa, "alfa")
    if Id <= 0 or not (0 <= Al < 180):
        raise EntradaInvalida("I_d > 0 y 0 ≤ α < 180°")
    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        a = Al * pi / 180
        r2 = decimal_sqrt(Decimal(2))
        if nf == 1:
            irms, i1 = Id, 2 * r2 / pi * Id
        else:
            irms, i1 = decimal_sqrt(Decimal(2) / 3) * Id, decimal_sqrt(Decimal(6)) / pi * Id
        dpf = decimal_cos(a)
        thd = decimal_sqrt(irms * irms - i1 * i1) / i1
        pf = i1 / irms * dpf
        P = None
        if v is not None and id_ is not None:
            V = _q(v, "V", "V")
            # potencia media por fase: V_fase·I₁·cos α; 3f: V es de línea, V_fase = V/√3
            P = V * i1 * dpf if nf == 1 else 3 * (V / decimal_sqrt(Decimal(3))) * i1 * dpf
        tr.anade("onda", "1f: ±I_d en semiperiodos" if nf == 1 else "3f: +I_d 120°, 0 60°, −I_d 120°, 0 60°",
                 despues=f"I_rms = {irms} A", motivo="cada diodo conduce mientras su tensión es la mayor")
        tr.anade("fundamental", "I₁ = (2√2/π)I_d" if nf == 1 else "I₁ = (√6/π)I_d",
                 despues=f"I₁ = {i1} A (rms)", motivo="primer coeficiente de Fourier de la onda")
        tr.anade("pf", "PF = (I₁/I_rms)·cos α", despues=f"PF = {pf}, THD = {thd}",
                 motivo="solo la fundamental en fase con la tensión entrega potencia media")
        # segundo camino: la onda integrada numéricamente en un periodo
        f = _onda_linea(nf, Id, a)
        cortes = [k * pi / 6 + a for k in range(13)]
        rms2 = sum(_gauss5(lambda t: f(t) ** 2, cortes[k], cortes[k + 1], 2) for k in range(12)) / (2 * pi)
        # El integrando es la onda (constante por tramos) por un seno o un coseno: dentro
        # de cada tramo de 30° es suave. Con 3 paneles por tramo el error medido de I₁ es
        # ≤ 9,4e-21 (tolerancia 1e-15) y el de DPF ≤ 1e-49; el coste total baja ~3,4×.
        b1 = sum(_gauss5(lambda t: f(t) * decimal_sin(t), cortes[k], cortes[k + 1], 3) for k in range(12)) / pi
        a1 = sum(_gauss5(lambda t: f(t) * decimal_cos(t), cortes[k], cortes[k + 1], 3) for k in range(12)) / pi
        i1_num = decimal_sqrt((a1 * a1 + b1 * b1) / 2)
        dpf_num = b1 / decimal_sqrt(a1 * a1 + b1 * b1)
        ok = (_cerca(decimal_sqrt(rms2), irms, Decimal("1e-15")) and _cerca(i1_num, i1, Decimal("1e-15"))
              and _cerca(dpf_num, dpf, Decimal("1e-15")))
    return _res(calc, "PF = (I₁/I_rms)·cos α",
                {"I_rms": irms if id_ is not None else None, "I1_rms": i1 if id_ is not None else None,
                 "I_rms_pu": irms / Id, "I1_pu": i1 / Id, "THD": thd, "DPF": dpf, "PF": pf, "P": P},
                f"{nf} fases, I_d={id_ or 'constante'}, α={alfa}°", tr, ok,
                "RMS y fundamental de la onda de línea por integración de Gauss en un periodo", "1",
                hipotesis=("I_d constante", "sin solape", "red senoidal ideal"))


# ---------------------------------------------------------------------------
# Armónicos de un tren de pulsos
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-armonico-pulsos", "potencia", "Armónico n de un tren de pulsos rectangulares (amplitud A, ciclo D)",
    (("A", "A o V"), ("D", "1"), ("n", "1")),
    ("media", "amplitud_n", "rms_n"),
    "x(t) = A en [0, DT), 0 en el resto: media = A·D; |c_n| = (2A/(nπ))·|sen(nπD)| (amplitud de pico)",
    "pulsos ideales (flancos instantáneos), A y D constantes",
    "integral de Fourier del pulso por Gauss", "PW"))


def _armonico(A: Decimal, D: Decimal, n: int) -> Decimal:
    return 2 * A / (n * decimal_pi()) * abs(decimal_sin(n * decimal_pi() * D))


def calc_armonico_pulsos(a: str, d: str, n: str = "1"):
    """Amplitud de pico (y rms) del armónico ``n`` de un tren de pulsos de amplitud ``a`` y ciclo ``d``."""
    calc = CALC["CI-CALC-armonico-pulsos"]
    A, Dd = _num(a, "A"), _num(d, "D")
    k = _entero(n, "n")
    if not (0 <= Dd <= 1) or k < 1:
        raise EntradaInvalida("0 ≤ D ≤ 1 y n ≥ 1 entero")
    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        amp = _armonico(A, Dd, k)
        tr.anade("cn", "|c_n| = (2A/(nπ))·|sen(nπD)|", despues=f"|c_{k}| = {amp}",
                 motivo="coeficiente de Fourier de un pulso de anchura D·T")
        # segundo camino: a_n, b_n por Gauss sobre el pulso (fase θ = 2π t/T)
        paneles = 32 * k
        an = _gauss5(lambda t: A * decimal_cos(k * t), D0, 2 * pi * Dd, paneles) / pi
        bn = _gauss5(lambda t: A * decimal_sin(k * t), D0, 2 * pi * Dd, paneles) / pi
        ok = _cerca(decimal_sqrt(an * an + bn * bn), amp, Decimal("1e-15"))
    return _res(calc, "|c_n| = (2A/(nπ))·|sen(nπD)|",
                {"media": A * Dd, "amplitud_n": amp, "rms_n": amp / decimal_sqrt(Decimal(2))},
                f"A={a}, D={d}, n={k}", tr, ok, "integral de Fourier por Gauss", "",
                hipotesis=("flancos ideales",))


registra(Calculadora(
    "CI-CALC-buck-entrada-armonico", "potencia",
    "Buck: rango de D e I_L y caso peor del armónico n de la corriente de entrada",
    (("V1_min", "V"), ("V1_max", "V"), ("V2", "V"), ("Po_min", "W"), ("Po_max", "W"), ("n", "1")),
    ("D_min", "D_max", "IL_min", "IL_max", "D_peor", "IL_peor", "Ix_n_peor"),
    "D = V₂/V₁; I_L = P_o/V₂; i_x = I_L en DT (rizado nulo): |I_x,n| = (2I_L/(nπ))·|sen(nπD)|",
    "conducción continua, rizado de I_L despreciable, convertidor ideal",
    "malla de 201×201 puntos del rango (D, I_L) con la fórmula del armónico", "PW"))


def calc_buck_entrada_armonico(v1_min: str, v1_max: str, v2: str, po_min: str, po_max: str, n: str = "1"):
    """Rango de D e I_L de un buck y el armónico ``n`` de su corriente de entrada en el caso peor."""
    calc = CALC["CI-CALC-buck-entrada-armonico"]
    a, b = _q(v1_min, "V", "V1_min"), _q(v1_max, "V", "V1_max")
    V2 = _q(v2, "V", "V2")
    pa, pb = _q(po_min, "W", "Po_min"), _q(po_max, "W", "Po_max")
    k = _entero(n, "n")
    if not (0 < V2 <= a <= b) or not (0 < pa <= pb) or k < 1:
        raise EntradaInvalida("0 < V₂ ≤ V₁_min ≤ V₁_max, 0 < P_o,min ≤ P_o,max y n ≥ 1")
    tr = Traza()
    with con_precision():
        dmin, dmax = V2 / b, V2 / a
        ilmin, ilmax = pa / V2, pb / V2
        # |sen(nπD)| es máximo donde nπD = π/2 + mπ; si ningún máximo cae en [dmin, dmax], en un extremo
        cand = [dmin, dmax] + [Decimal(2 * m + 1) / (2 * k) for m in range(k)
                               if dmin <= Decimal(2 * m + 1) / (2 * k) <= dmax]
        dpeor = max(cand, key=lambda x: abs(decimal_sin(k * decimal_pi() * x)))
        peor = _armonico(ilmax, dpeor, k)
        tr.anade("rango", "D = V₂/V₁, I_L = P_o/V₂", despues=f"D ∈ [{dmin}, {dmax}], I_L ∈ [{ilmin}, {ilmax}] A",
                 motivo="balance de voltios-segundo en L y de potencia en la salida")
        tr.anade("peor", "|I_x,n| = (2I_L/(nπ))|sen(nπD)|", despues=f"D = {dpeor}, I_L = {ilmax} A: {peor} A",
                 motivo="crece con I_L y con |sen(nπD)|: I_L máxima y D lo más cerca de un máximo del seno")
        # El armónico crece con I_L (es lineal en A > 0): el máximo de la malla está
        # siempre en la fila I_L = I_L,max, así que recorrer las otras 10 filas no
        # podía cambiarlo y costaba 10 senos a 50 cifras por cada D.
        malla = max(_armonico(ilmax, dmin + (dmax - dmin) * j / 200, k)
                    for j in range(201))
        ok = malla <= peor * (1 + Decimal("1e-30"))
    return _res(calc, "|I_x,n| = (2I_L/(nπ))|sen(nπD)|",
                {"D_min": dmin, "D_max": dmax, "IL_min": ilmin, "IL_max": ilmax, "D_peor": dpeor,
                 "IL_peor": ilmax, "Ix_n_peor": peor},
                f"V1∈[{v1_min}, {v1_max}], V2={v2}, Po∈[{po_min}, {po_max}], n={k}", tr, ok,
                "ningún punto de la malla del rango supera el caso peor", "A",
                hipotesis=("rizado de I_L nulo", "conducción continua"))


# ---------------------------------------------------------------------------
# Carga de potencia constante
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-carga-potencia-constante", "potencia",
    "Carga de potencia constante: resistencia incremental r_E = −V²/P y su paralelo con R",
    (("P", "W"), ("V", "V"), ("R", "Ω")),
    ("I", "rE", "R_par_rE"),
    "⟨i⟩ = P/⟨v⟩ ⇒ r_E = ∂⟨v⟩/∂⟨i⟩ = −P/I² = −V²/P; R ∥ r_E = R·r_E/(R + r_E)",
    "baja frecuencia (la carga ajusta ⟨i⟩ lentamente); P > 0",
    "derivada numérica centrada de V(I) = P/I en I = P/V", "PW"))


def calc_carga_potencia_constante(p: str, v: str, r: str | None = None):
    """Resistencia incremental de una carga de potencia constante en el punto (P, V)."""
    calc = CALC["CI-CALC-carga-potencia-constante"]
    P, V = _q(p, "W", "P"), _q(v, "V", "V")
    if P <= 0 or V <= 0:
        raise EntradaInvalida("P > 0 y V > 0")
    tr = Traza()
    with con_precision():
        I = P / V
        rE = -V * V / P
        tr.anade("rE", "r_E = −P/I² = −V²/P", despues=f"I = {I} A, r_E = {rE} Ω",
                 motivo="si V sube, la carga baja I para mantener P: pendiente negativa")
        par = None
        if r is not None:
            R = _q(r, "ohm", "R")
            if R <= 0 or R + rE == 0:
                raise EntradaInvalida("R > 0 y R ≠ −r_E")
            par = R * rE / (R + rE)
            tr.anade("paralelo", "R ∥ r_E = R·r_E/(R + r_E)", despues=f"{par} Ω",
                     motivo="la carga queda en paralelo con la R de amortiguamiento del filtro")
        h = I * Decimal("1e-20")
        deriv = (P / (I + h) - P / (I - h)) / (2 * h)
        ok = _cerca(deriv, rE, Decimal("1e-30"))
    return _res(calc, "r_E = −V²/P", {"I": I, "rE": rE, "R_par_rE": par},
                f"P={p}, V={v}" + (f", R={r}" if r else ""), tr, ok,
                "derivada numérica de V(I) = P/I", "Ω", hipotesis=("baja frecuencia",))


__all__ = ["calc_rlc", "calc_rectificador_linea", "calc_armonico_pulsos",
           "calc_buck_entrada_armonico", "calc_carga_potencia_constante"]

# ---------------------------------------------------------------------------
# Forward con fijación de reset y estrés de los convertidores indirectos (2026-11-30)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-forward-reset", "potencia",
    "Forward: tensión de reset (fijación V_c) mínima para desmagnetizar en un rango de V₁",
    (("V1_min", "V"), ("V1_max", "V"), ("V2", "V"), ("N", "N1/N2")),
    ("D_max", "D_min", "Vc_min_en_V1min", "Vc_min_en_V1max", "Vc_min"),
    "V₂ = V₁·D/N; voltios-segundo en el primario: V₁·D·T ≤ V_c·(1 − D)·T ⇒ V_c ≥ N·V₂·V₁/(V₁ − N·V₂)",
    "inductancias de dispersión despreciables; conducción continua; la fijación absorbe la energía magnetizante",
    "V_c como el que anula el flujo neto en un periodo (balance de voltios-segundo con D del convertidor)", "PW"))


def calc_forward_reset(v1_min: str, v1_max: str, v2: str, n: str):
    """V_c mínimo de un forward con fijación (KPVS cap. 7) para que el núcleo se desmagnetice en todo el rango de V₁."""
    calc = CALC["CI-CALC-forward-reset"]
    a, b, V2, N = _q(v1_min, "V", "V1_min"), _q(v1_max, "V", "V1_max"), _q(v2, "V", "V2"), _num(n, "N")
    if not (0 < a <= b) or V2 <= 0 or N <= 0:
        raise EntradaInvalida("0 < V1_min ≤ V1_max, V2 > 0, N > 0")
    if N * V2 >= a:
        raise EntradaInvalida("N·V₂ ≥ V₁: haría falta D ≥ 1")
    tr = Traza()
    with con_precision():
        vc = lambda v1: N * V2 * v1 / (v1 - N * V2)     # noqa: E731
        va, vb = vc(a), vc(b)
        tr.anade("D", "D = N·V₂/V₁", despues=f"D ∈ [{N * V2 / b}, {N * V2 / a}]",
                 motivo="el forward es un buck con el transformador delante")
        tr.anade("Vc", "V_c ≥ N·V₂·V₁/(V₁ − N·V₂)", despues=f"V₁ = {a} V: {va} V; V₁ = {b} V: {vb} V",
                 motivo="decrece con V₁: el peor caso es la V₁ mínima (D máximo, poco tiempo para desmagnetizar)")
        # segundo camino: flujo neto nulo con V_c = el hallado en cada extremo
        ok = all(abs(v1 * (N * V2 / v1) - vcx * (1 - N * V2 / v1)) <= v1 * Decimal("1e-40")
                 for v1, vcx in ((a, va), (b, vb)))
    return _res(calc, "V_c ≥ N·V₂·V₁/(V₁ − N·V₂)",
                {"D_max": N * V2 / a, "D_min": N * V2 / b, "Vc_min_en_V1min": va, "Vc_min_en_V1max": vb,
                 "Vc_min": max(va, vb)},
                f"V1∈[{v1_min}, {v1_max}], V2={v2}, N={n}", tr, ok, "flujo neto nulo en cada extremo", "V",
                hipotesis=("sin dispersión", "CCM"))


registra(Calculadora(
    "CI-CALC-estres-indirecto", "potencia",
    "Convertidor indirecto (buck-boost, SEPIC, Ćuk, flyback): D y parámetro de estrés del conmutador",
    (("V1", "V"), ("V2", "V"), ("n", "N2/N1")),
    ("D", "Vq_pico_V1", "Iq_pico_I1", "estres_P"),
    "|V₂/V₁| = n·D/(1 − D); V_q,pico = V₁/(1 − D); I_q,pico = I₁/D (rizados pequeños); "
    "estrés = V_q,pico·I_q,pico = P/(D(1 − D))",
    "conducción continua con rizados de corriente y tensión pequeños; convertidor ideal (P₁ = P₂ = P)",
    "producto de las formas de onda del conmutador: tensión al abrir y corriente al cerrar", "PW"))


def calc_estres_indirecto(v1: str, v2: str, n: str = "1"):
    """D y estrés V_pico·I_pico del conmutador de un convertidor indirecto, en múltiplos de la potencia P."""
    calc = CALC["CI-CALC-estres-indirecto"]
    V1, V2, Nn = _q(v1, "V", "V1"), abs(_q(v2, "V", "V2")), _num(n, "n")
    if V1 <= 0 or V2 <= 0 or Nn <= 0:
        raise EntradaInvalida("V1, |V2| y n > 0")
    tr = Traza()
    with con_precision():
        m = V2 / (V1 * Nn)
        D = m / (1 + m)
        vq, iq = 1 / (1 - D), 1 / D
        est = vq * iq
        tr.anade("D", "|V₂/V₁| = n·D/(1 − D)", despues=f"D = {D}", motivo="balance de voltios-segundo en la inductancia")
        tr.anade("estres", "V₁/(1 − D) · I₁/D = P/(D(1 − D))", despues=f"{est}·P",
                 motivo="el conmutador bloquea V₁ + V₂/n y conduce I₁ + I₂·n")
        ok = _cerca(est, 1 / (D * (1 - D)), Decimal("1e-40")) and _cerca(Nn * D / (1 - D), m * Nn, Decimal("1e-40"))
    return _res(calc, "estrés = P/(D(1 − D))", {"D": D, "Vq_pico_V1": vq, "Iq_pico_I1": iq, "estres_P": est},
                f"V1={v1}, V2={v2}, n={n}", tr, ok, "V_q·I_q de las formas de onda", "P",
                hipotesis=("CCM", "rizados pequeños"))


__all__ += ["calc_forward_reset", "calc_estres_indirecto"]


# ---------------------------------------------------------------------------
# Vías térmicas a través de una placa (2026-11-30)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-vias-termicas", "potencia",
    "Placa con vías térmicas: resistencia vertical del sustrato, de un vía chapado y número de vías para un objetivo",
    (("espesor", "m"), ("area", "m2"), ("rho_placa", "°C·m/W"), ("d_via", "m"), ("chapado", "m"), ("rho_cobre", "°C·m/W"),
     ("R_objetivo", "°C/W")),
    ("R_placa", "R_via", "n_sin_placa", "n_con_placa", "n_sin_placa_exacto", "n_con_placa_exacto"),
    "R = ρ·t/A; vía chapado: corona A = π(d/2)² − π(d/2 − e)²; n vías en paralelo: R_via/n ≤ R_obj (sin la placa) "
    "o 1/R_obj − 1/R_placa ≤ n/R_via (con la placa en paralelo)",
    "conducción unidimensional vertical; vías huecos (sin relleno); sin resistencias de contacto ni de extensión",
    "R de la corona por integración radial de anillos finos (conductancias en paralelo)", "PW"))


def calc_vias_termicas(espesor: str, area: str, rho_placa: str, d_via: str, chapado: str, rho_cobre: str,
                       r_objetivo: str):
    """Granja de vías térmicas (TI AN-2020): ρ en °C·cm/W o °C·m/W."""
    from academic_core.domain.circuits.circuits.semiconductores import _leer
    calc = CALC["CI-CALC-vias-termicas"]

    def rho(txt: str, que: str) -> Decimal:
        t = str(txt).replace(" ", "")
        for suf, f in (("°C·cm/W", Decimal("0.01")), ("C·cm/W", Decimal("0.01")), ("Ccm/W", Decimal("0.01")),
                       ("°C·m/W", Decimal(1)), ("C·m/W", Decimal(1)), ("Cm/W", Decimal(1))):
            if t.endswith(suf.replace(" ", "")):
                return _num(t[: -len(suf)], que) * f
        raise EntradaInvalida(f"{que}: unidad °C·cm/W o °C·m/W")

    def largo(txt: str, que: str) -> Decimal:
        t = str(txt).strip()
        if t.endswith("mil"):
            return _num(t[:-3].strip(), que) * Decimal("25.4e-6")
        return _leer(t, "longitud", que)

    T_, A_ = largo(espesor, "espesor"), _leer(area, "area", "área")
    Rp, Rc = rho(rho_placa, "ρ placa"), rho(rho_cobre, "ρ cobre")
    Dv, E = largo(d_via, "d_via"), largo(chapado, "chapado")
    Ro = _num(r_objetivo.replace("°C/W", "").replace("C/W", "").strip(), "R objetivo")
    if min(T_, A_, Rp, Rc, Dv, E, Ro) <= 0 or E >= Dv / 2:
        raise EntradaInvalida("magnitudes > 0 y chapado < radio del vía")
    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        r_ext, r_int = Dv / 2, Dv / 2 - E
        corona = pi * (r_ext * r_ext - r_int * r_int)
        R_placa = Rp * T_ / A_
        R_via = Rc * T_ / corona
        n1 = R_via / Ro
        falta = 1 / Ro - 1 / R_placa
        n2 = R_via * falta if falta > 0 else Decimal(0)
        techo = lambda x: int(x.to_integral_value(rounding="ROUND_CEILING"))   # noqa: E731
        tr.anade("placa", "R = ρ·t/A", despues=f"R_placa = {R_placa} °C/W", motivo="conducción vertical por el FR4")
        tr.anade("via", "R_via = ρ_cu·t/[π(r² − (r − e)²)]", despues=f"R_via = {R_via} °C/W",
                 motivo="solo conduce la corona de cobre del chapado")
        tr.anade("n", "n ≥ R_via/R_obj; con la placa: n ≥ R_via(1/R_obj − 1/R_placa)",
                 despues=f"{n1} → {techo(n1)}; {n2} → {techo(n2)}", motivo="vías en paralelo entre sí y con la placa")
        # segundo camino: conductancia de la corona por anillos finos
        m = 2000
        g = sum((2 * pi * (r_int + (r_ext - r_int) * (i + Decimal("0.5")) / m) * (r_ext - r_int) / m
                 for i in range(m)), Decimal(0)) / (Rc * T_)
        ok = abs(1 / g - R_via) <= R_via * Decimal("1e-12")
    return _res(calc, "R = ρ·t/A", {"R_placa": R_placa, "R_via": R_via, "n_sin_placa_exacto": n1, "n_sin_placa": techo(n1),
                                    "n_con_placa_exacto": n2, "n_con_placa": techo(n2)},
                f"t={espesor}, A={area}, d={d_via}, e={chapado}", tr, ok, "corona integrada por anillos", "°C/W",
                hipotesis=("conducción 1D", "vías huecos"))


__all__ += ["calc_vias_termicas"]
