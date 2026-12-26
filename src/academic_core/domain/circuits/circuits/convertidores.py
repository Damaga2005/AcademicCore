# SPDX-License-Identifier: MIT
"""Convertidores de potencia (CI-PW-05/06/07/08/09/10/11/12/14).

* ``calc_dcdc``              buck, boost, buck-boost, Ćuk y SEPIC: CCM/DCM, rizados, componentes y pérdidas.
* ``calc_regulador_lineal``  PW-10: disipación, rendimiento, dropout y temperatura de unión.
* ``calc_aislado``           PW-11/12: flyback, forward, push-pull y puentes.
* ``calc_gvd``               PW-14: modelo promediado y pequeña señal.

Segundo camino común: la **solución periódica exacta** del circuito conmutado. Cada intervalo es
lineal, así que se compone la aplicación afín ``x(T) = P·x₀ + q`` con exponenciales de matriz
(``control.discrete.matrix_exponential``) y se resuelve ``x₀ = (I − P)⁻¹ q``; en DCM se halla el
instante en que ``i_L`` se anula y la tensión inicial por bisección. No usa el balance
voltios-segundo, así que es independiente del método del que salen las fórmulas.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.calc_dispositivos import _num, _q
from academic_core.domain.circuits.circuits.calculadoras import CALC, Calculadora, _res, registra
from academic_core.domain.circuits.circuits.canonicos import gauss
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, Traza, con_precision
from academic_core.domain.circuits.circuits.etapas import _cerca, _dec
from academic_core.domain.circuits.control.discrete import matrix_exponential
from academic_core.domain.circuits.math.trig import decimal_sqrt

D0 = Decimal(0)


# ---------------------------------------------------------------------------
# Motor de la solución periódica (afín por tramos)
# ---------------------------------------------------------------------------

def _mapa(A, b, tau):
    """``x(τ) = Φ·x₀ + γ`` y ``∫x = Ψ·x₀ + ψ`` para ``ẋ = A·x + b`` (exponencial aumentada)."""
    n = len(A)
    N = 2 * n + 1
    big = [[D0] * N for _ in range(N)]
    for i in range(n):
        for j in range(n):
            big[i][j] = A[i][j]
        big[i][2 * n] = b[i]
        big[n + i][i] = Decimal(1)
    E = matrix_exponential(big, tau)
    phi = [[E[i][j] for j in range(n)] for i in range(n)]
    gam = [E[i][2 * n] for i in range(n)]
    psi_m = [[E[n + i][j] for j in range(n)] for i in range(n)]
    psi_v = [E[n + i][2 * n] for i in range(n)]
    return phi, gam, psi_m, psi_v


def _aplica(m, x):
    phi, gam, pm, pv = m
    n = len(x)
    xn = [sum((phi[i][j] * x[j] for j in range(n)), D0) + gam[i] for i in range(n)]
    ix = [sum((pm[i][j] * x[j] for j in range(n)), D0) + pv[i] for i in range(n)]
    return xn, ix


def _componer(mapas):
    """Mapa afín del periodo: devuelve ``(P, q, [(Φ_k acumulado…)])`` para resolver el régimen periódico."""
    n = len(mapas[0][0])
    P = [[Decimal(int(i == j)) for j in range(n)] for i in range(n)]
    q = [D0] * n
    for phi, gam, _, _ in mapas:
        P = [[sum((phi[i][k] * P[k][j] for k in range(n)), D0) for j in range(n)] for i in range(n)]
        q = [sum((phi[i][k] * q[k] for k in range(n)), D0) + gam[i] for i in range(n)]
    return P, q


def _periodico(modos):
    """Régimen permanente ``x₀`` del ciclo definido por ``[(A, b, τ), …]`` (todo CCM)."""
    mapas = [_mapa(A, b, tau) for A, b, tau in modos]
    n = len(modos[0][0])
    P, q = _componer(mapas)
    M = [[Fraction(int(i == j)) - Fraction(P[i][j]) for j in range(n)] for i in range(n)]
    x0 = [_dec(v) for v in gauss(M, [Fraction(v) for v in q])]
    return x0, mapas


def _modos_ccm(top, p, D, T):
    """``[(A, b, τ)]`` de los dos intervalos de cada topología; ``p`` trae los parásitos.

    ``ESR``: la del condensador de salida (el estado es la tensión de su parte ideal). ``RD``: resistencia en serie
    con el diodo, o la del MOSFET que lo sustituye en un rectificador síncrono. Sin ellas valen cero.
    """
    L, C, R = p["L"], p["C"], p["R"]
    RL, Ron, VF, Vg = p["RL"], p["Ron"], p["VF"], p["Vg"]
    z = D0
    if top == "flyback":
        a = p["a"]                       # N1/N2
        carga = -1 / (R * C)
        on = [[z, z], [z, carga]]
        off = [[z, -a / L], [a / C, carga]]
        return [(on, [Vg / L, z], D * T), (off, [z, z], (1 - D) * T)]
    if top in ("buck", "boost", "buckboost"):
        esr, rd = p.get("ESR", z), p.get("RD", z)
        g = R / (R + esr)                        # v_o = g·(v_C + ESR·i), con i lo que llega al nodo de salida
        carga = -1 / ((R + esr) * C)
        on_b = [Vg / L, z]
        off = [[-(RL + rd + g * esr) / L, -g / L], [g / C, carga]]
        off_b = [((Vg if top == "boost" else z) - VF) / L, z]
        if top == "buck":
            on = [[-(RL + Ron + g * esr) / L, -g / L], [g / C, carga]]
        else:
            on = [[-(RL + Ron) / L, z], [z, carga]]
        return [(on, on_b, D * T), (off, off_b, (1 - D) * T)]
    L2, C1, Co = p["L2"], p["C1"], p["C"]
    L1 = L
    if top == "cuk":
        on = [[z, z, z, z], [z, z, 1 / L2, -1 / L2], [z, -1 / C1, z, z], [z, 1 / Co, z, -1 / (R * Co)]]
        off = [[z, z, -1 / L1, z], [z, z, z, -1 / L2], [1 / C1, z, z, z], [z, 1 / Co, z, -1 / (R * Co)]]
    else:
        on = [[z, z, z, z], [z, z, 1 / L2, z], [z, -1 / C1, z, z], [z, z, z, -1 / (R * Co)]]
        off = [[z, z, -1 / L1, -1 / L1], [z, z, z, -1 / L2], [1 / C1, z, z, z], [1 / Co, 1 / Co, z, -1 / (R * Co)]]
    b = [Vg / L1, z, z, z]
    return [(on, b, D * T), (off, [Vg / L1, z, z, z] if top else b, (1 - D) * T)]


def _muestras(modos, x0, n_por_tramo=200):
    """Trayectoria muestreada (para extremos de v_C) a partir de ``x0`` con pasos iguales por tramo."""
    pts = [list(x0)]
    x = list(x0)
    for A, b, tau in modos:
        m = _mapa(A, b, tau / n_por_tramo)
        for _ in range(n_por_tramo):
            x, _ = _aplica(m, x)
            pts.append(list(x))
    return pts


def _dcm_buck_boost(top, p, D, T):
    """Régimen periódico en DCM (tres tramos); devuelve ``(x0, D2, medias, tramos)`` o ``None`` si no es DCM."""
    L, C, R = p["L"], p["C"], p["R"]
    on, off = _modos_ccm(top, p, D, T)[0:2]
    A3 = [[D0, D0], [D0, -1 / ((R + p.get("ESR", D0)) * C)]]

    def ciclo(vc0):
        x = [D0, vc0]
        m1 = _mapa(on[0], on[1], on[2])
        x1, i1 = _aplica(m1, x)
        # tramo 2: instante en que i_L se anula (decrece de forma monótona)
        Af, bf = off[0], off[1]
        if _aplica(_mapa(Af, bf, off[2]), x1)[0][0] > 0:
            return None
        # raíz de i_L(t) = 0 en [0, T_off]: Newton con salvaguarda de bisección (i_L decrece)
        lo, hi = D0, off[2]
        t2 = hi / 2
        for _ in range(80):
            xt, _ = _aplica(_mapa(Af, bf, t2), x1)
            if xt[0] > 0:
                lo = t2
            else:
                hi = t2
            der = sum((Af[0][j] * xt[j] for j in range(2)), D0) + bf[0]
            nuevo = t2 - xt[0] / der if der != 0 else (lo + hi) / 2
            if not (lo < nuevo < hi):
                nuevo = (lo + hi) / 2
            if abs(nuevo - t2) <= Decimal("1e-40") * off[2]:
                t2 = nuevo
                break
            t2 = nuevo
        lo = hi = t2
        t2 = (lo + hi) / 2
        m2 = _mapa(Af, bf, t2)
        x2, i2 = _aplica(m2, x1)
        x2[0] = D0
        t3 = T - on[2] - t2
        m3 = _mapa(A3, [D0, D0], t3)
        x3, i3 = _aplica(m3, x2)
        return x3, (x, m1, x1, m2, x2, m3, t2, t3, [i1, i2, i3])

    def g(v):
        r = ciclo(v)
        return None if r is None else r[0][1] - v

    # g decrece con vc0; si i_L no llega a 0 (r None), vc0 es demasiado pequeña (g > 0)
    lo, hi = D0, max(p["Vg"], Decimal(1))
    glo = Decimal(1)
    ghi = g(hi)
    while ghi is None or ghi > 0:
        lo, glo = hi, Decimal(1) if ghi is None else ghi
        hi *= 2
        ghi = g(hi)
        if hi > p["Vg"] * 10**6:
            return None
    glo_v = g(lo)
    glo = Decimal(1) if glo_v is None else glo_v
    lado = 0
    for _ in range(60):
        # si el extremo inferior no tiene valor (None), se biseca
        mid = (lo + hi) / 2 if (glo_v is None) else (lo * ghi - hi * glo) / (ghi - glo)
        gm = g(mid)
        if gm is None or gm > 0:
            lo, glo_v, glo = mid, gm, (Decimal(1) if gm is None else gm)
            if lado == -1 and gm is not None:
                ghi /= 2
            lado = -1
        else:
            hi, ghi = mid, gm
            if lado == 1:
                glo /= 2
            lado = 1
        if hi - lo <= Decimal("1e-30") * hi:
            break
    vc0 = (lo + hi) / 2
    res = ciclo(vc0)
    if res is None:
        return None
    return res[1], res[1][6]


def _simula(top, p, D, T):
    """Régimen periódico exacto: ``{modo, vo_medio, iL_medio, iL_min, iL_max, vC_rizado, ...}``."""
    modos = _modos_ccm(top, p, D, T)
    x0, mapas = _periodico(modos)
    n = len(x0)
    # ¿Sigue positiva la corriente de la bobina al final del intervalo de apagado? (si no, DCM)
    x = list(x0); il_fin_on = None
    for k, m in enumerate(mapas):
        x, _ = _aplica(m, x)
        if k == 0:
            il_fin_on = x[0]
    # corriente monótona en cada tramo: basta con los extremos. En Ćuk y SEPIC el diodo lleva i_L1 + i_L2: una de las
    # dos puede cambiar de signo sin que deje de conducir.
    ccm = x0[0] + x0[1] >= 0 if n > 2 else x0[0] >= 0 and il_fin_on >= 0
    if ccm or n > 2:
        pts = _muestras(modos, x0)
        idx = 3 if n == 4 else 1
        vcs = [pt[idx] for pt in pts]
        il = [pt[0] for pt in pts]
        T_ = sum((t for _, _, t in modos), D0)
        ints = D0
        x = list(x0)
        ints_v = [D0] * n
        for m in mapas:
            x, ix = _aplica(m, x)
            ints_v = [a + b for a, b in zip(ints_v, ix)]
        medias = [v / T_ for v in ints_v]
        return {"modo": "CCM" if ccm else "DCM", "x0": x0, "medias": medias, "vC_min": min(vcs), "vC_max": max(vcs),
                "iL_min": min(il), "iL_max": max(il), "iL_inicio": x0[0], "iL_fin_on": il_fin_on,
                "estado_final": x}
    r = _dcm_buck_boost(top, p, D, T)
    if r is None:
        raise EntradaInvalida("la solución periódica no existe (¿parámetros fuera de rango?)")
    (x, m1, x1, m2, x2, m3, t2, t3, ints), _ = r
    T_ = T
    medias = [sum((i[k] for i in ints), D0) / T_ for k in range(2)]
    # extremos de v_C por muestreo de los tres tramos
    pts = [x[1]]
    xs = list(x)
    tramos = [(_modos_ccm(top, p, D, T)[0][0], _modos_ccm(top, p, D, T)[0][1], D * T),
              (_modos_ccm(top, p, D, T)[1][0], _modos_ccm(top, p, D, T)[1][1], t2),
              ([[D0, D0], [D0, -1 / (p["R"] * p["C"])]], [D0, D0], t3)]
    for A, b, tau in tramos:
        mm = _mapa(A, b, tau / 100)
        for _ in range(100):
            xs, _ = _aplica(mm, xs)
            pts.append(xs[1])
    return {"modo": "DCM", "x0": x, "medias": medias, "vC_min": min(pts), "vC_max": max(pts),
            "iL_min": D0, "iL_max": x1[0], "D2": t2 / T, "D3": t3 / T, "iL_inicio": D0}


# ---------------------------------------------------------------------------
# PW-05 … PW-09: convertidores DC-DC
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-dcdc", "potencia", "Convertidor DC-DC: M, rizados, CCM/DCM, componentes y pérdidas",
    (("topologia", "buck|boost|buckboost|cuk|sepic"), ("Vg", "V"), ("D", "1"), ("Vo", "V"), ("f", "Hz"),
     ("L", "H"), ("C", "F"), ("R", "ohm"), ("RL", "ohm"), ("Ron", "ohm"), ("VF", "V")),
    ("M", "D", "Vo", "IL", "dIL", "dVC", "K", "Kcrit", "modo", "eta"),
    "balance voltios-segundo: M_buck = D, M_boost = 1/(1−D), M_bb = −D/(1−D); K = 2L/(RT); "
    "DCM: buck 2/(1+√(1+4K/D²)), boost (1+√(1+4D²/K))/2, buck-boost D/√K",
    "componentes ideales salvo los parásitos declarados (incl. ESR como parámetro, ripio serie); el método "
    "voltios-segundo supone rizado pequeño",
    "régimen periódico exacto del circuito conmutado (exponencial de matriz por tramos; DCM por bisección)", "PW"))

_TOPOS = ("buck", "boost", "buckboost", "cuk", "sepic")


def _m_ideal(top, D):
    return {"buck": D, "boost": 1 / (1 - D), "buckboost": D / (1 - D), "cuk": D / (1 - D),
            "sepic": D / (1 - D)}[top]


def _kcrit(top, D):
    return {"buck": 1 - D, "boost": D * (1 - D) ** 2, "buckboost": (1 - D) ** 2, "flyback": (1 - D) ** 2}.get(top)


def calc_dcdc(topologia: str, vg: str, f: str, l: str, c: str, r: str | None, d: str | None = None,
              vo: str | None = None, rl: str = "0 ohm", ron: str = "0 ohm", vf: str = "0 V",
              l2: str | None = None, c1: str | None = None, delta_il: str | None = None,
              delta_vc: str | None = None, *, po: str | None = None, esr: str = "0 ohm"):
    """Todo lo de un convertidor sin aislamiento a partir de ``D`` (o de ``V_o`` objetivo).

    La carga se da como ``r`` o, como en muchos enunciados, por la potencia de salida ``po``
    (con ``vo``): el motor toma ``R = V_o²/P_o`` (2026-11-29). Salidas añadidas: ``rizado_rel``
    = ΔI_L/(2·⟨I_L⟩), pendientes de la corriente de la bobina ``m1`` (interruptor cerrado) y
    ``m2`` (abierto), y ``Mc_min`` = (m2 − m1)/2, la rampa de compensación mínima del control
    por corriente de pico (buck, boost y buckboost en CCM).
    """
    calc = CALC["CI-CALC-dcdc"]
    top = topologia.strip().lower()
    if top not in _TOPOS:
        raise EntradaInvalida("topología: buck, boost, buckboost, cuk o sepic")
    if (d is None) == (vo is None):
        raise EntradaInvalida("da exactamente uno de D o Vo")
    if (r is None) == (po is None):
        raise EntradaInvalida("da exactamente uno de R o Po")
    if r is None:
        if vo is None:
            raise EntradaInvalida("con Po hace falta Vo para la carga R = Vo²/Po")
        with con_precision():
            r = f"{_q(vo, 'V', 'Vo') ** 2 / _q(po, 'W', 'Po')} ohm"
    Vg, F, L, C, R = _q(vg, "V", "Vg"), _q(f, "Hz", "f"), _q(l, "H", "L"), _q(c, "F", "C"), _q(r, "ohm", "R")
    RL, Ron, VF = _q(rl, "ohm", "RL"), _q(ron, "ohm", "Ron"), _q(vf, "V", "VF")
    ESR = _q(esr, "ohm", "ESR")
    if min(Vg, F, L, C, R) <= 0 or min(RL, Ron, VF, ESR) < 0:
        raise EntradaInvalida("Vg, f, L, C, R > 0 y parásitos ≥ 0")
    if VF >= Vg:
        raise EntradaInvalida("la caída del diodo VF tiene que ser menor que Vg")
    cuarto = top in ("cuk", "sepic")
    if cuarto:
        if l2 is None or c1 is None:
            raise EntradaInvalida(f"{top} necesita l2 y c1")
        if RL or Ron or VF:
            raise EntradaInvalida(f"{top}: los parásitos no están modelados (solo ideal)")
        L2, C1 = _q(l2, "H", "L2"), _q(c1, "F", "C1")
        if min(L2, C1) <= 0:
            raise EntradaInvalida("L2 y C1 deben ser > 0")
    tr = Traza()
    with con_precision():
        T = 1 / F
        if d is not None:
            D = _num(d, "D")
        else:
            Vo_t = _q(vo, "V", "Vo")
            if Vo_t <= 0:
                raise EntradaInvalida("Vo debe darse en valor absoluto y > 0")
            D = {"buck": Vo_t / Vg, "boost": 1 - Vg / Vo_t, "buckboost": Vo_t / (Vg + Vo_t),
                 "cuk": Vo_t / (Vg + Vo_t), "sepic": Vo_t / (Vg + Vo_t)}[top]
            if top in ("buck", "boost", "buckboost") and 0 < D < 1 and 2 * L / (R * T) < _kcrit(top, D):
                # esa V_o cae en DCM: el D que la da sale de despejar M(D, K)
                m = Vo_t / Vg
                q = m * m / (1 - m) if top == "buck" else m * (m - 1) if top == "boost" else m * m
                D = decimal_sqrt(2 * L / (R * T) * q)
        if not (0 < D < 1):
            raise EntradaInvalida(f"D = {D} fuera de (0, 1): ese V_o no se alcanza con esta topología")
        M = _m_ideal(top, D)
        Vo = M * Vg
        Io = Vo / R
        # corriente de la bobina y rizados (CCM ideal)
        if top == "buck":
            IL, dIL = Io, (Vg - Vo) * D * T / L
            dVC = dIL * T / (8 * C)
        elif top == "boost":
            IL, dIL = Io / (1 - D), Vg * D * T / L
            dVC = Io * D * T / C
        elif top == "buckboost":
            IL, dIL = Io / (1 - D), Vg * D * T / L
            dVC = Io * D * T / C
        else:
            IL, dIL = Io * M, Vg * D * T / L
            dVC = (Io * D * T / C) if top == "sepic" else (Vg * D * T / L2) * T / (8 * C)
        K = 2 * L / (R * T)
        Kc = _kcrit(top, D)
        modo_f = None if Kc is None else ("CCM" if K > Kc else "DCM")
        extra = {}
        if cuarto:
            extra = {"IL2": Io, "dIL2": Vg * D * T / L2, "dVC1": Io * D * T / C1, "VC1": Vg + Vo if top == "cuk" else Vg}
            _il1 = Io * M
            _modo_l1 = "CCM" if _il1 >= dIL / 2 else "DCM"
            _modo_l2 = "CCM" if Io >= extra["dIL2"] / 2 else "DCM"
            modo_f = "CCM" if (_modo_l1 == "CCM" and _modo_l2 == "CCM") else "DCM"
            extra.update({"K_L2": 2 * L2 / (R * T), "Kcrit_L2": 1 - D,
                          "modo_L1": _modo_l1, "modo_L2": _modo_l2})
        # DCM: M, D2
        Mdcm = D2 = None
        if modo_f == "DCM" and cuarto:
            tr.anade("modo_cuarto", "frontera CCM de Ćuk/SEPIC (L1 y L2)",
                     despues=f"modo_L1={extra['modo_L1']}, modo_L2={extra['modo_L2']}",
                     motivo="alguna bobina se anula antes de acabar el ciclo: la M de CCM no vale y "
                            "esta calculadora no da la ganancia DCM de cuarto orden (declara el hueco)")
        if modo_f == "DCM" and not cuarto:
            if top == "buck":
                Mdcm = 2 / (1 + decimal_sqrt(1 + 4 * K / (D * D)))
                D2 = D * (1 / Mdcm - 1)
            elif top == "boost":
                Mdcm = (1 + decimal_sqrt(1 + 4 * D * D / K)) / 2
                D2 = D / (Mdcm - 1)
            else:
                Mdcm = D / decimal_sqrt(K)
                D2 = D / Mdcm
            Vo = Mdcm * Vg
            Io = Vo / R
            # con la corriente anulándose, el rizado es el pico: v_L·D·T/L con la V_o de verdad
            dIL = ((Vg - Vo) if top == "buck" else Vg) * D * T / L
            IL = dIL * (D + D2) / 2
            sube = D + D2 if top == "buck" else D2                 # lo que dura la corriente que carga el condensador
            dVC = (dIL - Io) ** 2 / dIL * sube * T / (2 * C)
        # selección de componentes (a partir de objetivos de rizado)
        sel = {}
        if delta_il is not None and top in ("buck", "boost", "buckboost"):
            dI = _q(delta_il, "A", "delta_il")
            if dI <= 0:
                raise EntradaInvalida("delta_il debe ser > 0")
            num = (Vg - Vo) * D if top == "buck" else Vg * D
            sel["L_min"] = num * T / dI
        if delta_vc is not None:
            dV = _q(delta_vc, "V", "delta_vc")
            if dV <= 0:
                raise EntradaInvalida("delta_vc debe ser > 0")
            sel["C_min"] = C * dVC / dV
        # escalón de corriente en el condensador: es el que hace caer tensión en su resistencia serie
        dic_pp = {"buck": dIL, "boost": IL, "buckboost": IL}.get(top)
        if modo_f == "DCM":
            dic_pp = dIL
        if top == "sepic":
            dic_pp = Io + extra["dIL2"] / 2
        elif top == "cuk":
            dic_pp = extra["dIL2"]
        dVC_esr = dic_pp * ESR
        dVC_total = dVC + dVC_esr
        if top in ("buck", "cuk") and modo_f != "DCM":        # en los demás la corriente del condensador no es triangular
            sel["IC_rms_triangular"] = (extra["dIL2"] if top == "cuk" else dIL) / (2 * decimal_sqrt(Decimal(3)))
        sel["IL_max"] = dIL if modo_f == "DCM" else IL + dIL / 2
        sel["IL_min"] = D0 if modo_f == "DCM" else IL - dIL / 2
        tr.anade("M", f"M({top}) por voltios-segundo", despues=f"D = {D}, M = {M}, V_o = {M * Vg} V",
                 motivo="en régimen permanente la tensión media en la bobina es cero: ∫v_L dt = 0 por periodo")
        tr.anade("rizado", "ΔI_L, ΔV_C", despues=f"<I_L> = {IL} A, ΔI_L = {dIL} A, ΔV_C = {dVC} V, ΔV_ESR = {dVC_esr} V",
                 motivo="la bobina se carga con la tensión del intervalo de conducción")
        if Kc is not None:
            tr.anade("modo", "K = 2L/(RT) frente a K_crit", despues=f"K = {K}, K_crit = {Kc} → {modo_f}",
                     motivo="si la corriente de la bobina se anula antes de acabar el ciclo, la fórmula ideal ya no vale")
    # pérdidas aproximadas (CCM) y segundo camino
    p = {"Vg": Vg, "L": L, "C": C, "R": R, "RL": RL, "Ron": Ron, "VF": VF}
    if cuarto:
        p.update({"L2": L2, "C1": C1})
    ok, det = True, ""
    eta_f = eta_s = Msim = None
    with con_precision():
        try:
            sim = _simula(top, p, D, T)
        except EntradaInvalida as exc:
            return _res(calc, "M(D)", {"M": M, "D": D, "Vo": Vo}, f"{top}", tr, False,
                        f"el régimen periódico exacto no existe: {exc}", "V")
        ccm_sim = sim["modo"] == "CCM"
        idx = 3 if cuarto else 1
        vo_sim = sim["medias"][idx]
        Msim = vo_sim / Vg
        Mref = Mdcm if (modo_f == "DCM" and Mdcm is not None) else M
        ripple_rel = (sim["vC_max"] - sim["vC_min"]) / vo_sim if vo_sim != 0 else Decimal(1)
        tol = 3 * ripple_rel + Decimal("1e-9")
        con_parasitos = (RL > 0 or Ron > 0 or VF > 0)
        partes = []
        if cuarto:
            ok = ccm_sim and modo_f == "CCM"
            partes.append("CCM confirmado por la simulación" if ccm_sim else "la simulación sale en DCM: fuera del alcance de esta fórmula")
            if modo_f == "DCM":
                partes.append("frontera L1/L2 en DCM: M de CCM no válida (declarado, sin fórmula cerrada)")
        else:
            coincide_modo = (modo_f == sim["modo"]) or con_parasitos or abs(K - Kc) <= Decimal("1e-6") * Kc
            ok = coincide_modo
            partes.append(f"modo {sim['modo']} en la simulación" + ("" if coincide_modo else f" ≠ {modo_f} de K"))
        err = abs(Msim - Mref) / Mref
        if not con_parasitos:
            ok = ok and err <= tol
            partes.append(f"M simulada {Msim} frente a {Mref} (error {err:.3e} ≤ {tol:.3e} = 3·rizado relativo)")
        else:
            # con parásitos, la fórmula ideal no es exacta: se informa y se compara el rendimiento
            pin = Vg * sim["medias"][0] if not cuarto else None
            if top == "boost" and modo_f == "CCM":
                M_loss = M / (1 + RL / ((1 - D) ** 2 * R))
                eta_f = (Vo * Vo / R) / (Vo * Vo / R + RL * IL * IL + Ron * IL * IL * D + VF * Io)
                eta_s = (vo_sim ** 2 / R) / (Vg * sim["medias"][0]) if sim["modo"] == "CCM" else None
            elif top in ("buck", "buckboost", "boost") and modo_f == "CCM" and sim["modo"] == "CCM":
                pil = sim["medias"][0]
                eta_s = (vo_sim ** 2 / R) / (Vg * (pil if top == "buck" else pil * D))
                eta_f = None
            partes.append(f"M simulada con parásitos {Msim} (ideal {Mref}): el método ideal ya no es exacto")
            if eta_f is not None and eta_s is not None:
                ok = ok and abs(eta_f - eta_s) / eta_s <= Decimal("0.03")
                partes.append(f"η fórmula {eta_f} frente a η simulada {eta_s}")
        det = "; ".join(partes) if ok else "DIFIERE: " + "; ".join(partes)
        rizado_il_sim = sim["iL_max"] - sim["iL_min"] if sim["modo"] == "CCM" else sim["iL_max"]
    return _res(calc, "M(D)",
                {"topologia": top, "D": D, "M": Mdcm if Mdcm else M, "Vo": Vo, "Io": Io, "IL": IL, "dIL": dIL,
                 "dVC": dVC, "dVC_esr": dVC_esr, "dVC_total": dVC_total, "K": K, "Kcrit": Kc,
                 "modo": modo_f or ("CCM" if ccm_sim else "DCM"), "D2": D2,
                 "M_sim": Msim, "modo_sim": sim["modo"], "dIL_sim": rizado_il_sim, "dVC_sim": sim["vC_max"] - sim["vC_min"],
                 "eta_formula": eta_f, "eta_sim": eta_s, "seleccion": sel, **_pendientes(top, D, T, dIL, IL, D2),
                 **extra},
                f"{top}, Vg={vg}, f={f}, L={l}, C={c}, R={r}", tr, ok, det, "V",
                hipotesis=("rizado pequeño en el método voltios-segundo",
                           "condensador sin ESR" if ESR == 0 else
                           "ripio serie del condensador: ΔV_ESR = Δi_C·ESR con Δi_C declarado por topología"))


def _pendientes(top: str, D, T, dIL, IL, D2=None) -> dict:
    """Rizado relativo y pendientes de i_L en cada subintervalo; Mc mínima del control por pico (CCM)."""
    out = {"rizado_rel": dIL / (2 * IL) if IL else None}
    if top in ("buck", "boost", "buckboost") and 0 < D < 1:
        m1, m2 = dIL / (D * T), dIL / ((1 - D if D2 is None else D2) * T)
        out.update({"m1": m1, "m2": m2, "Mc_min": (m2 - m1) / 2 if D2 is None else None})
    return out


# ---------------------------------------------------------------------------
# PW-10: regulador lineal
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-regulador-lineal", "potencia", "Regulador lineal: disipación, rendimiento y temperatura de unión",
    (("Vin", "V"), ("Vo", "V"), ("Io", "A"), ("Iq", "A"), ("Vdo", "V"), ("theta_ja", "K/W"), ("Ta", "°C"),
     ("Tjmax", "°C")),
    ("Pd", "eta", "Tj", "Io_max_termica", "dropout_ok"),
    "P_d = (V_in − V_o)·I_o + V_in·I_q; η = V_o·I_o/(V_in·(I_o + I_q)); T_j = T_a + θ_ja·P_d",
    "regulador serie ideal con corriente de reposo constante; θ_ja constante",
    "balance de potencia y búsqueda por bisección de la I_o que alcanza T_j,max", "PW"))


def calc_regulador_lineal(vin: str, vo: str, io: str, iq: str = "0 A", vdo: str | None = None,
                          theta_ja: str | None = None, ta: str = "25", tjmax: str = "125"):
    """Potencia disipada, rendimiento y límite térmico de un regulador lineal."""
    calc = CALC["CI-CALC-regulador-lineal"]
    Vin, Vo, Io, Iq = _q(vin, "V", "Vin"), _q(vo, "V", "Vo"), _q(io, "A", "Io"), _q(iq, "A", "Iq")
    if min(Vin, Vo, Io) <= 0 or Iq < 0:
        raise EntradaInvalida("Vin, Vo, Io > 0 y Iq ≥ 0")
    if Vin <= Vo:
        raise EntradaInvalida("V_in ≤ V_o: un regulador lineal solo reduce la tensión")
    Vdo = _q(vdo, "V", "Vdo") if vdo is not None else None
    tr = Traza()
    with con_precision():
        Pd = (Vin - Vo) * Io + Vin * Iq
        Pin, Po = Vin * (Io + Iq), Vo * Io
        eta = Po / Pin
        dropout_ok = True if Vdo is None else Vin - Vo >= Vdo
        Tj = imax = None
        if theta_ja is not None:
            th, Ta, Tjm = _num(theta_ja, "theta_ja"), _num(ta, "Ta"), _num(tjmax, "Tjmax")
            if th <= 0 or Tjm <= Ta:
                raise EntradaInvalida("θ_ja > 0 y T_j,max > T_a")
            Tj = Ta + th * Pd
            imax = ((Tjm - Ta) / th - Vin * Iq) / (Vin - Vo)
        tr.anade("potencia", "P_d = (V_in − V_o)·I_o + V_in·I_q", despues=f"P_d = {Pd} W, η = {eta}",
                 motivo="toda la caída de tensión sobre el paso se convierte en calor")
        if Tj is not None:
            tr.anade("termico", "T_j = T_a + θ_ja·P_d", despues=f"T_j = {Tj} °C, I_o,máx = {imax} A",
                     motivo="la unión no debe superar T_j,max: eso limita la corriente")
    ok = True
    with con_precision():
        ok = _cerca(Pin, Po + Pd, Decimal("1e-40"))
        det = "P_in = P_o + P_d"
        if Tj is not None:
            lo, hi = D0, Decimal(1000)
            for _ in range(200):
                mid = (lo + hi) / 2
                if Ta + th * ((Vin - Vo) * mid + Vin * Iq) < Tjm:
                    lo = mid
                else:
                    hi = mid
            ok = ok and abs(lo - imax) <= Decimal("1e-30") * max(Decimal(1), imax)
            det += "; bisección de I_o,máx coincide"
        if Vdo is not None and not dropout_ok:
            ok, det = False, f"FUERA DE RANGO: V_in − V_o = {Vin - Vo} V < dropout {Vdo} V; " + det
    return _res(calc, "P_d = (V_in − V_o)·I_o + V_in·I_q",
                {"Pd": Pd, "Pin": Pin, "Po": Po, "eta": eta, "eta_ideal": Vo / Vin, "Tj": Tj,
                 "Io_max_termica": imax, "dropout_ok": dropout_ok},
                f"Vin={vin}, Vo={vo}, Io={io}", tr, ok, det, "W", hipotesis=("regulador serie", "I_q constante"))


# ---------------------------------------------------------------------------
# PW-11 / PW-12: convertidores aislados
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-aislado", "potencia", "Convertidores aislados: flyback, forward, push-pull y puentes",
    (("topologia", "flyback|forward|pushpull|medio_puente|puente"), ("Vg", "V"), ("N1", "1"), ("N2", "1"),
     ("D", "1"), ("f", "Hz"), ("Lm", "H"), ("L", "H"), ("C", "F"), ("R", "ohm")),
    ("Vo", "modo", "Ipk", "Vds_max", "Dmax", "dB"),
    "flyback CCM V_o = V_g(N₂/N₁)D/(1−D), DCM V_o = V_gD√(RT/2L_m) (de ½·L_m·I_pk²·f = V_o²/R); forward V_o = V_g(N₂/N₁)D; "
    "push-pull/puente 2D·V_g·N₂/N₁; medio puente D·V_g·N₂/N₁",
    "transformador ideal sin dispersión; interruptores y diodos ideales",
    "régimen periódico exacto (flyback con L_m referida; los demás como buck equivalente a la frecuencia efectiva)", "PW"))


def calc_aislado(topologia: str, vg: str, n1: str, n2: str, d: str, f: str, c: str, r: str,
                 lm: str | None = None, l: str | None = None, n3: str | None = None,
                 ae: str | None = None):
    """Tensión de salida, picos y tensión del interruptor de convertidores con transformador."""
    calc = CALC["CI-CALC-aislado"]
    top = topologia.strip().lower()
    if top not in ("flyback", "forward", "pushpull", "medio_puente", "puente"):
        raise EntradaInvalida("topología: flyback, forward, pushpull, medio_puente o puente")
    Vg, N1, N2, D = _q(vg, "V", "Vg"), _num(n1, "N1"), _num(n2, "N2"), _num(d, "D")
    F, C, R = _q(f, "Hz", "f"), _q(c, "F", "C"), _q(r, "ohm", "R")
    if min(Vg, N1, N2, F, C, R) <= 0 or not (0 < D < 1):
        raise EntradaInvalida("Vg, N1, N2, f, C, R > 0 y 0 < D < 1")
    tr = Traza()
    out: dict = {}
    with con_precision():
        T = 1 / F
        n = N2 / N1
        if top == "flyback":
            if lm is None:
                raise EntradaInvalida("el flyback necesita Lm")
            Lm = _q(lm, "H", "Lm")
            if Lm <= 0:
                raise EntradaInvalida("Lm > 0")
            a = N1 / N2
            Kr = 2 * Lm / (R * a * a * T)
            Kc = (1 - D) ** 2
            modo = "CCM" if Kr > Kc else "DCM"
            if modo == "CCM":
                Vo = Vg * n * D / (1 - D)
                Io = Vo / R
                IL = Io * a / (1 - D)
                dIL = Vg * D * T / Lm
                Ipk = IL + dIL / 2
            else:
                Vo = Vg * D * decimal_sqrt(R * T / (2 * Lm))   # balance de energía: ½·L_m·I_pk²·f = V_o²/R (sin factor de espiras)
                Io = Vo / R
                Ipk = Vg * D * T / Lm
            out.update({"modo": modo, "K": Kr, "Kcrit": Kc, "Ipk": Ipk, "Vds_max": Vg + Vo * a,
                        "energia_ciclo": Lm * Ipk * Ipk / 2})
            tr.anade("flyback", "V_o por voltios-segundo en L_m", despues=f"{modo}: V_o = {Vo} V, I_pk = {Ipk} A",
                     motivo="el flyback almacena energía en L_m durante el encendido y la cede al secundario al apagar")
        else:
            if l is None:
                raise EntradaInvalida(f"{top} necesita L (bobina de salida)")
            L = _q(l, "H", "L")
            if L <= 0:
                raise EntradaInvalida("L > 0")
            if top == "forward":
                if n3 is None:
                    raise EntradaInvalida("el forward necesita N3 (desmagnetización)")
                N3 = _num(n3, "N3")
                dmax = 1 / (1 + N1 / N3)
                out["Dmax"] = dmax
                if D > dmax:
                    raise EntradaInvalida(f"D = {D} > D_max = {dmax}: el núcleo no se desmagnetiza (satura)")
                vg_e, d_e, f_e = Vg * n, D, F
                Vo_form = Vg * n * D
            elif top == "pushpull":
                if D >= Decimal("0.5"):
                    raise EntradaInvalida("push-pull: D < 0,5 por semiperiodo (si no se solapan los interruptores)")
                vg_e, d_e, f_e = Vg * n, 2 * D, 2 * F
                Vo_form = 2 * D * Vg * n
            elif top == "puente":
                if D >= Decimal("0.5"):
                    raise EntradaInvalida("puente completo: D < 0,5 por semiperiodo")
                vg_e, d_e, f_e = Vg * n, 2 * D, 2 * F
                Vo_form = 2 * D * Vg * n
            else:
                if D >= Decimal("0.5"):
                    raise EntradaInvalida("medio puente: D < 0,5 por semiperiodo")
                vg_e, d_e, f_e = Vg * n / 2, 2 * D, 2 * F
                Vo_form = D * Vg * n
            eq = calc_dcdc("buck", f"{vg_e} V", f"{f_e} Hz", f"{L} H", f"{C} F", f"{R} ohm", d=str(d_e))
            Vo, Io = eq.valor["Vo"], eq.valor["Io"]
            out.update({"modo": eq.valor["modo"], "dIL": eq.valor["dIL"], "dVC": eq.valor["dVC"],
                        "Vo_formula": Vo_form, "buck_equivalente": eq.valor["M_sim"]})
            # Vds,max y flujo
            if top == "forward":
                out["Vds_max"] = Vg * (1 + N1 / N3)
            elif top in ("pushpull",):
                out["Vds_max"] = 2 * Vg
            else:
                out["Vds_max"] = Vg
            if ae is not None:
                from academic_core.domain.circuits.circuits.semiconductores import _leer
                Ae = _leer(ae, "area", "Ae")
                out["dB"] = Vg * D * T / (N1 * Ae) if top != "pushpull" and top != "puente" and top != "medio_puente" \
                    else Vg * D * T / (N1 * Ae) * 2
            out["desequilibrio_flujo"] = ("el balance de flujo exige iguales voltios-segundo en cada semiperiodo; "
                                          "una asimetría ΔD acumula ΔB_dc = V_g·ΔD·T/(N₁·A_e) por ciclo sin "
                                          "condensador de bloqueo ni control en modo corriente"
                                          if top in ("pushpull", "puente", "medio_puente") else "")
            tr.anade(top, "equivalente buck a la frecuencia efectiva", despues=f"V_o = {Vo} V, modo {out['modo']}",
                     motivo="el filtro de salida ve una onda rectificada de tensión V_g·n y ciclo efectivo")
        out["Vo"], out["Io"] = Vo, Io
    # segundo camino
    ok, det = True, ""
    with con_precision():
        if top == "flyback":
            p = {"Vg": Vg, "L": Lm, "C": C, "R": R, "RL": D0, "Ron": D0, "VF": D0, "a": N1 / N2}
            sim = _simula("flyback", p, D, T)
            vo_sim = sim["medias"][1]
            rizado = (sim["vC_max"] - sim["vC_min"]) / vo_sim
            err = abs(vo_sim - Vo) / Vo
            ok = (sim["modo"] == out["modo"]) and err <= 3 * rizado + Decimal("1e-9")
            det = f"régimen periódico exacto: {sim['modo']}, V_o = {vo_sim} V (error {err:.3e}, rizado {rizado:.3e})"
            if out["modo"] == "DCM":
                pot = out["energia_ciclo"] * F
                ok = ok and abs(pot - Vo * Vo / R) / (Vo * Vo / R) <= 3 * rizado + Decimal("1e-9")
                det += f"; ½·L_m·I_pk²·f = {pot} W frente a V_o²/R = {Vo * Vo / R} W"
            out["Vo_sim"] = vo_sim
        else:
            err = abs(out["buck_equivalente"] * vg_e - Vo_form) / Vo_form
            ok = err <= Decimal("0.01")
            det = f"buck equivalente en régimen periódico exacto: V_o = {out['buck_equivalente'] * vg_e} V (error {err:.3e})"
            if out["modo"] == "DCM":
                ok, det = False, "FUERA DE RANGO: el filtro de salida está en DCM; la fórmula 2D·V_g·N₂/N₁ ya no vale"
    return _res(calc, "V_o por voltios-segundo", out, f"{top}, Vg={vg}, N1:N2={n1}:{n2}, D={d}", tr, ok, det, "V",
                hipotesis=("transformador ideal", "interruptores ideales"))


# ---------------------------------------------------------------------------
# PW-14: modelo promediado y pequeña señal
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-gvd", "potencia", "Modelo promediado y pequeña señal G_vd(s)",
    (("topologia", "buck|boost|buckboost"), ("Vg", "V"), ("D", "1"), ("L", "H"), ("C", "F"), ("R", "ohm")),
    ("Gvd", "w0", "Q", "cero_RHP", "gananciaDC"),
    "A = D·A₁ + (1−D)·A₂; X = −A⁻¹BU; B_d = (A₁−A₂)X + (B₁−B₂)U; G_vd = [0 1](sI−A)⁻¹B_d",
    "componentes ideales, CCM, rizado pequeño (promediado de primer orden)",
    "ganancia en continua frente a ∂V_o/∂D del régimen periódico exacto; coincidencia exacta con las fórmulas cerradas", "PW"))


def calc_gvd(topologia: str, vg: str, d: str, l: str, c: str, r: str):
    """``G_vd(s)`` del convertidor ideal por promediado en el espacio de estados."""
    calc = CALC["CI-CALC-gvd"]
    top = topologia.strip().lower()
    if top not in ("buck", "boost", "buckboost"):
        raise EntradaInvalida("topología: buck, boost o buckboost")
    Vg, Dd, L, C, R = _q(vg, "V", "Vg"), _num(d, "D"), _q(l, "H", "L"), _q(c, "F", "C"), _q(r, "ohm", "R")
    if min(Vg, L, C, R) <= 0 or not (0 < Dd < 1):
        raise EntradaInvalida("Vg, L, C, R > 0 y 0 < D < 1")
    tr = Traza()
    F = Fraction
    Lf, Cf, Rf, Df, Vgf = F(L), F(C), F(R), F(Dd), F(Vg)
    z = F(0)
    carga = -1 / (Rf * Cf)
    if top == "buck":
        A1 = [[z, -1 / Lf], [1 / Cf, carga]]; A2 = A1
        b1 = [Vgf / Lf, z]; b2 = [z, z]
    elif top == "boost":
        A1 = [[z, z], [z, carga]]; A2 = [[z, -1 / Lf], [1 / Cf, carga]]
        b1 = [Vgf / Lf, z]; b2 = [Vgf / Lf, z]
    else:
        A1 = [[z, z], [z, carga]]; A2 = [[z, -1 / Lf], [1 / Cf, carga]]
        b1 = [Vgf / Lf, z]; b2 = [z, z]
    Am = [[Df * A1[i][j] + (1 - Df) * A2[i][j] for j in range(2)] for i in range(2)]
    Bm = [Df * b1[i] + (1 - Df) * b2[i] for i in range(2)]
    X = gauss([[-Am[i][j] for j in range(2)] for i in range(2)], Bm)
    Bd = [sum(((A1[i][j] - A2[i][j]) * X[j] for j in range(2)), z) + (b1[i] - b2[i]) for i in range(2)]
    trA, detA = Am[0][0] + Am[1][1], Am[0][0] * Am[1][1] - Am[0][1] * Am[1][0]
    # G(s) = (A21·Bd1 + (s − A11)·Bd2) / (s² − trA·s + detA)
    num = [Am[1][0] * Bd[0] - Am[0][0] * Bd[1], Bd[1]]          # c0 + c1·s
    den = [detA, -trA, F(1)]
    g0 = num[0] / den[0]
    # normalizada a 1 + a1 s + a2 s²
    nn = [num[0] / den[0], num[1] / den[0]]
    dn = [F(1), den[1] / den[0], den[2] / den[0]]
    w0 = decimal_sqrt(_dec(detA))
    Q = w0 / _dec(-trA)
    cero = None if nn[1] == 0 else _dec(-nn[0] / nn[1])
    with con_precision():
        tr.anade("promediado", "A = D·A₁ + (1−D)·A₂", despues="X = (" + "; ".join(str(_dec(v)) for v in X) + ")",
                 motivo="el punto de trabajo anula la derivada media de los estados")
        tr.anade("gvd", "G_vd(s) = c(sI−A)⁻¹B_d", despues=f"G_vd(0) = {_dec(g0)}, ω₀ = {w0}, Q = {Q}"
                 + (f", cero en s = {cero}" if cero else ""),
                 motivo="la perturbación del ciclo entra por (A₁−A₂)X + (B₁−B₂)U")
    # segundo camino 1: coincidencia exacta con las fórmulas cerradas del spec
    ok, partes = True, []
    k = F(1) - Df
    if top == "buck":
        cerr = ([Vgf], [F(1), Lf / Rf, Lf * Cf]); gdc = Vgf
    else:
        sg = 1 if top == "boost" else 1
        gdc = Vgf / k ** 2
        zw = k ** 2 * Rf / Lf if top == "boost" else k ** 2 * Rf / (Df * Lf)
        cerr = None
    if top == "buck":
        ok = (nn[0] == Vgf and nn[1] == 0 and dn == [F(1), Lf / Rf, Lf * Cf])
    else:
        ok = (nn[0] == gdc and nn[1] == -gdc / zw and dn == [F(1), Lf / (k ** 2 * Rf), Lf * Cf / k ** 2])
    partes.append("coincide exactamente con la fórmula cerrada del spec" if ok else "DIFIERE de la fórmula cerrada")
    # segundo camino 2: ∂V_o/∂D del régimen periódico exacto (hay rizado: tolerancia de rizado)
    with con_precision():
        p = {"Vg": Vg, "L": L, "C": C, "R": R, "RL": D0, "Ron": D0, "VF": D0}
        T = min(1 / Decimal("100000"), L / (50 * R), R * C / 50)      # lejos de DCM con cualquier L y carga
        h = Decimal("1e-4")
        sp, sm = _simula(top, p, Dd + h, T), _simula(top, p, Dd - h, T)
        deriv = (sp["medias"][1] - sm["medias"][1]) / (2 * h)
        ripple = (sp["vC_max"] - sp["vC_min"]) / sp["medias"][1]
        err = abs(deriv - _dec(g0)) / abs(_dec(g0))
        ok2 = err <= 3 * ripple + Decimal("1e-6")
        partes.append(f"∂V_o/∂D exacta = {deriv} frente a G_vd(0) = {_dec(g0)} (error {err:.3e})")
        ok = ok and ok2
    det = "; ".join(partes) if ok else "DIFIERE: " + "; ".join(partes)
    return _res(calc, "G_vd(s) = c(sI−A)⁻¹B_d",
                {"num": [_dec(v) for v in nn], "den": [_dec(v) for v in dn], "gananciaDC": _dec(g0), "w0": w0,
                 "Q": Q, "cero_RHP": cero if (cero is not None and cero > 0) else None, "cero": cero,
                 "X": [_dec(v) for v in X], "Vo": _dec(X[1]), "IL": _dec(X[0])},
                f"{top}, Vg={vg}, D={d}, L={l}, C={c}, R={r}", tr, ok, det, "V/1",
                hipotesis=("CCM", "rizado pequeño"))


__all__ = ["calc_dcdc", "calc_regulador_lineal", "calc_aislado", "calc_gvd"]
