# SPDX-License-Identifier: MIT
"""Pruebas de dominio de las capacidades añadidas el 2026-11-30.

Módulos: ``calc_potencia_conmutada`` (RLC, rectificador, armónicos, buck, carga de P constante),
``magneticos.calc_nucleo`` y ``transitorio_metricas`` (extremo y balance de energía).

Oráculos independientes de las fórmulas del motor:
- numpy: raíces del polinomio característico y FFT de la onda muestreada;
- formas cerradas de un RC de primer orden;
- energía integrada numéricamente con scipy sobre la solución exacta de un RLC.
Cubren casos normales, fronteras (régimen crítico, D en un máximo del seno, entrehierro nulo), entradas
inválidas y los rechazos declarados (fuentes en el balance, último tramo que no decae).
No prueban: otros tipos de rectificador (con solape, 12 pulsos), núcleos con varios caminos ni extremos
más estrechos que la rejilla de muestreo.
"""
from __future__ import annotations

import math
import time
from fractions import Fraction as Fr

import numpy as np
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import calc_potencia_conmutada as PC
from academic_core.domain.circuits.circuits import magneticos as MG
from academic_core.domain.circuits.circuits import transitorio_metricas as TM
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo, solve_con_diodos, solve_transitorio
from academic_core.domain.circuits.units import parse_quantity as q


# ------------------------------------------------------------------ RLC
@pytest.mark.parametrize(("r", "R", "con"), [("10 ohm", 10.0, "serie"), ("200 ohm", 200.0, "serie"),
                                             ("2 kohm", 2000.0, "paralelo"), ("20 ohm", 20.0, "paralelo")])
def test_rlc_raices_contra_numpy(r, R, con):
    L, C = 1e-3, 1e-6
    res = PC.calc_rlc(r, "1 mH", "1 uF", con)
    assert res.sello.veredicto == "verificado"
    coef = [1, R / L, 1 / (L * C)] if con == "serie" else [1, 1 / (R * C), 1 / (L * C)]
    raices = sorted(np.roots(coef), key=lambda z: (z.real, z.imag))
    s1, s2 = res.valor["s1"], res.valor["s2"]
    motor = [complex(float(x[0]), float(x[1])) if isinstance(x, tuple) else complex(float(x)) for x in (s1, s2)]
    motor = sorted(motor, key=lambda z: (z.real, z.imag))
    for a, b in zip(motor, raices):
        assert a == pytest.approx(b, rel=1e-9)


def test_rlc_critico_y_q_un_medio():
    # serie: crítico si R = 2·√(L/C) = 2·√(1e-3/1e-6) = 63,245… Ω; con L/C = 4 queda R = 4 exacto
    res = PC.calc_rlc("4 ohm", "4 H", "1 F", "serie")
    assert res.valor["regimen"] == "crítico"
    assert float(res.valor["Q"]) == pytest.approx(0.5, abs=1e-30)
    assert float(res.valor["zeta"]) == pytest.approx(1.0, abs=1e-30)


@pytest.mark.parametrize("malo", [("0 ohm", "1 H", "1 F", "serie"), ("1 ohm", "-1 H", "1 F", "serie"),
                                  ("1 ohm", "1 H", "1 F", "mixto")])
def test_rlc_rechaza(malo):
    with pytest.raises(EntradaInvalida):
        PC.calc_rlc(*malo)


# ------------------------------------------------------------------ rectificador
def _onda(fases, alfa_g, n=36000):
    th = np.arange(n) * 2 * np.pi / n
    x = (th - np.radians(alfa_g)) % (2 * np.pi)
    if fases == 1:
        return np.where(x < np.pi, 1.0, -1.0), th
    i = np.zeros(n)
    i[(x >= np.pi / 6) & (x < 5 * np.pi / 6)] = 1.0
    i[(x >= 7 * np.pi / 6) & (x < 11 * np.pi / 6)] = -1.0
    return i, th


@pytest.mark.parametrize(("fases", "alfa"), [(1, 0), (3, 0), (3, 30), (1, 75)])
def test_rectificador_contra_fft(fases, alfa):
    res = PC.calc_rectificador_linea(str(fases), "1 A", str(alfa), v="230 V")
    i, th = _onda(fases, alfa)
    c1 = 2 * np.mean(i * np.exp(-1j * th))              # fasor de pico de la fundamental
    i1 = abs(c1) / math.sqrt(2)
    irms = math.sqrt(np.mean(i ** 2))
    dpf = math.cos(np.angle(c1 * 1j))                   # referencia: tensión sen(θ) = Im(e^{jθ})
    assert float(res.valor["I1_rms"]) == pytest.approx(i1, rel=1e-4)
    assert float(res.valor["I_rms"]) == pytest.approx(irms, rel=1e-4)
    assert float(res.valor["DPF"]) == pytest.approx(dpf, abs=1e-4)
    assert float(res.valor["PF"]) == pytest.approx(i1 / irms * dpf, abs=1e-4)
    assert res.valor["P"] is not None


def test_rectificador_sin_id_no_da_absolutos():
    res = PC.calc_rectificador_linea("3")
    assert res.valor["I_rms"] is None and res.valor["P"] is None
    assert float(res.valor["PF"]) == pytest.approx(3 / math.pi, abs=1e-30)


@pytest.mark.parametrize("malo", [("2", "1 A"), ("3", "0 A"), ("3", "1 A", "180")])
def test_rectificador_rechaza(malo):
    with pytest.raises(EntradaInvalida):
        PC.calc_rectificador_linea(*malo)


@pytest.mark.perf
def test_el_rectificador_linea_baja_de_50_ms():
    """F13 (§19.3): los coeficientes de Fourier de la onda de línea se integraban
    con 16 paneles de Gauss por tramo de 30°. El integrando es la onda (constante
    por tramos) por un seno o un coseno, así que 3 paneles dejan el error medido de
    I₁ en 9,4e-21 (tolerancia 1e-15) y de DPF en 1e-49, y cuestan ~3,4× menos. En
    esta máquina (2026-12-04, 1,5–2× más lenta que la pasada de referencia) pasó de
    ~113 a ~31 ms; en la referencia la entrada era de 71 ms. Se toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        PC.calc_rectificador_linea("3", "1 A", "30", v="230 V")
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor


# ------------------------------------------------------------------ armónicos y buck
@pytest.mark.parametrize(("d", "n"), [("0.5", 1), ("0.25", 1), ("0.3", 3), ("0.5", 2), ("1", 1), ("0", 1)])
def test_armonico_contra_fft(d, n):
    N = 100000
    x = np.zeros(N)
    x[: int(round(float(d) * N))] = 7.0
    c = 2 * abs(np.fft.rfft(x)[n]) / N
    res = PC.calc_armonico_pulsos("7", d, str(n))
    assert res.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-armonico-pulsos
    assert float(res.valor["amplitud_n"]) == pytest.approx(c, abs=1e-3)
    assert float(res.valor["media"]) == pytest.approx(7 * float(d), abs=1e-30)


def test_buck_caso_peor_dentro_del_rango_y_en_extremo():
    # n = 2: |sen(2πD)| es máximo en D = 0,25 (dentro de [0,2; 0,4]) y en D = 0,75
    r = PC.calc_buck_entrada_armonico("25 V", "50 V", "10 V", "10 W", "20 W", "2")
    assert float(r.valor["D_peor"]) == pytest.approx(0.25, abs=1e-30)
    assert r.sello.veredicto == "verificado"
    # n = 1 con D ∈ [0,2; 0,25]: el máximo de sen(πD) está fuera; gana el extremo D = 0,25
    r = PC.calc_buck_entrada_armonico("40 V", "50 V", "10 V", "10 W", "20 W", "1")
    assert float(r.valor["D_peor"]) == pytest.approx(0.25, abs=1e-30)


def test_buck_rechaza_v2_mayor_que_v1():
    with pytest.raises(EntradaInvalida):
        PC.calc_buck_entrada_armonico("5 V", "6 V", "10 V", "1 W", "2 W")


# ------------------------------------------------------------------ carga de potencia constante
def test_carga_potencia_constante_pendiente_por_diferencias():
    r = PC.calc_carga_potencia_constante("50 W", "12 V")
    I = 50 / 12
    h = 1e-6
    assert float(r.valor["rE"]) == pytest.approx((50 / (I + h) - 50 / (I - h)) / (2 * h), rel=1e-6)
    with pytest.raises(EntradaInvalida):
        PC.calc_carga_potencia_constante("50 W", "10 V", "2 ohm")      # R = −r_E: paralelo infinito
    with pytest.raises(EntradaInvalida):
        PC.calc_carga_potencia_constante("-1 W", "10 V")


# ------------------------------------------------------------------ núcleo
def test_nucleo_sin_entrehierro_y_entrehierro_nulo_coinciden():
    a = MG.calc_nucleo("100 mm", "100 mm2", "2000", "0.3 T", "5")
    b = MG.calc_nucleo("100 mm", "100 mm2", "2000", "0.3 T", "5", lg="0 m")
    assert a.valor["L"] == b.valor["L"] and a.valor["ganancia_energia"] == 1
    mu = 4e-7 * math.pi * 2000
    assert float(a.valor["AL"]) == pytest.approx(mu * 100e-6 / 0.1, rel=1e-12)


def test_nucleo_entrehierro_domina():
    # con μr enorme la reluctancia es la del entrehierro: L → μ₀N²A/lg
    r = MG.calc_nucleo("50 mm", "1 cm2", "1e9", "0.4 T", "100", lg="1 mm")
    assert float(r.valor["L"]) == pytest.approx(4e-7 * math.pi * 100 ** 2 * 1e-4 / 1e-3, rel=1e-6)


@pytest.mark.parametrize("extra", [dict(ag="10 mm2", dg="3 mm"), dict(lg="-1 mm"), dict(n="0")])
def test_nucleo_rechaza(extra):
    base = dict(le="10 mm", ae="10 mm2", mur="100", bsat="0.3 T")
    base.update(extra)
    with pytest.raises(EntradaInvalida):
        MG.calc_nucleo(**base)


# ------------------------------------------------------------------ métricas de transitorio
def _rc(con_fuente: bool):
    c = Circuit("rc")
    c.add(Component("C1", "C", q("1 uF"), {"1": "a", "2": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    if con_fuente:
        c.add(Component("V1", "V", q("5 V"), {"+": "b", "-": "0"}))
    else:
        c.add(Component("R2", "R", q("1 kohm"), {"1": "b", "2": "0"}))
    return c


def test_balance_rc_descarga_es_la_energia_inicial():
    c = _rc(False)
    sol = solve_transitorio([Tramo(c, Fr(0), None)], "C1", EstadoInicial("valor", Fr(10)))
    b = TM.balance_energia(c, sol)
    assert b.disipada == Fr(1, 2) * Fr(1, 10 ** 6) * 100                    # ½·C·V0²
    e = TM.extremo(sol, "max")
    assert float(e.valor) == pytest.approx(10.0) and e.en_frontera and float(e.t) == 0


def test_balance_rechaza_fuentes():
    c = _rc(True)
    sol = solve_transitorio([Tramo(c, Fr(0), None)], "C1", EstadoInicial("valor", Fr(0)))
    with pytest.raises(EntradaInvalida, match="fuentes"):
        TM.balance_energia(c, sol)


def test_lc_sin_perdidas_no_tiene_extremo_ni_balance():
    c = Circuit("lc")
    c.add(Component("C1", "C", q("1 uF"), {"1": "n", "2": "0"}))
    c.add(Component("L1", "L", q("1 mH"), {"1": "n", "2": "0"}))
    sol = solve_con_diodos([Tramo(c, Fr(0), None)], "L1", {}, EstadoInicial("valores", valores={"C1": Fr(1), "L1": Fr(0)}))
    with pytest.raises(EntradaInvalida, match="no decae"):
        TM.extremo(sol)
    with pytest.raises(EntradaInvalida, match="no decae"):
        TM.balance_energia(c, sol)


def test_rlc_con_diodo_energia_contra_integral_numerica():
    """Oráculo: ∫ v²/R dt con la solución cerrada de cada etapa (LC y luego RLC paralelo), por scipy."""
    from scipy.integrate import quad
    L, C, R, V0 = 1e-3, 1e-6, 5.0, 10.0
    c = Circuit("rlcd")
    c.add(Component("C1", "C", q("1 uF"), {"1": "n", "2": "0"}))
    c.add(Component("L1", "L", q("1 mH"), {"1": "n", "2": "0"}))
    c.add(Component("D1", "D", None, {"A": "0", "K": "m"}))
    c.add(Component("R1", "R", q("5 ohm"), {"1": "m", "2": "n"}))
    mod = {"D1": ModeloDiodo("D1", "IDEAL", Fr(0), Fr(0))}
    sol = solve_con_diodos([Tramo(c, Fr(0), None)], "L1", mod, EstadoInicial("valores", valores={"C1": Fr(10), "L1": Fr(0)}))
    b = TM.balance_energia(c, sol, mod)
    # etapa 2 (desde v = 0, i_L = V0·√(C/L)): RLC paralelo; v(t) por la EDO lineal resuelta con matrices
    i0 = V0 * math.sqrt(C / L)
    A = np.array([[-1 / (R * C), -1 / C], [1 / L, 0.0]])
    w, P = np.linalg.eig(A)
    k = np.linalg.solve(P, np.array([0.0, i0]))
    v = lambda t: float(np.real(P[0] @ (k * np.exp(w * t))))
    e_num, _ = quad(lambda t: v(t) ** 2 / R, 0, 0.05, limit=400)
    assert float(b.disipada) == pytest.approx(e_num, rel=1e-6)
    assert float(b.disipada) == pytest.approx(0.5 * C * V0 ** 2, rel=1e-12)
    pico = TM.extremo(sol, "abs")
    assert float(pico.valor) == pytest.approx(i0, rel=1e-9)


# ------------------------------------------------------------------ tanda 2 (6.012)
from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as FIS  # noqa: E402
from academic_core.domain.circuits.circuits import dispositivos_ext as DX  # noqa: E402
from academic_core.domain.circuits.circuits.barrido_dc import excursion_salida  # noqa: E402
from academic_core.domain.circuits.circuits.respuesta_frecuencia import constantes_tiempo_circuito_abierto  # noqa: E402


def _fuente_comun(gm="2 mS", ro="10 kohm"):
    c = Circuit("fc")
    c.add(Component("V1", "V", q("1 V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "s", "2": "g"}))
    c.add(Component("C1", "C", q("1 pF"), {"1": "g", "2": "0"}))          # Cgs
    c.add(Component("C2", "C", q("0.5 pF"), {"1": "g", "2": "d"}))        # Cgd
    c.add(Component("G1", "G", q(gm), {"+": "0", "-": "d"}, {"cp": "g", "cn": "0"}))     # inversora: gm·vgs sale de d
    c.add(Component("R2", "R", q(ro), {"1": "d", "2": "0"}))
    c.add(Component("C3", "C", q("2 pF"), {"1": "d", "2": "0"}))          # carga
    return c


def test_tca_fuente_comun_contra_formulas_de_libro():
    """R_gs = Rs; R_gd = Rs + R_L′ + gm·Rs·R_L′; R_L = R_L′ (forma cerrada del método, Sedra–Smith)."""
    r = constantes_tiempo_circuito_abierto(_fuente_comun())
    rs, rl, gm = 1e3, 1e4, 2e-3
    assert float(r.resistencias["C1"]) == pytest.approx(rs, rel=1e-12)
    assert float(r.resistencias["C2"]) == pytest.approx(rs + rl + gm * rs * rl, rel=1e-12)
    assert float(r.resistencias["C3"]) == pytest.approx(rl, rel=1e-12)
    assert r.sello.startswith("R por 1 A")


def test_tca_es_cota_del_corte_exacto_en_un_polo_dominante():
    """Con un único C la estimación es exacta: f_H = 1/(2πRC) coincide con el −3 dB de solve_ac."""
    c = Circuit("rc")
    c.add(Component("V1", "V", q("0 V"), {"+": "a", "-": "0"}, {"ac_mag": q("1 V")}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    c.add(Component("C1", "C", q("1 nF"), {"1": "b", "2": "0"}))
    r = constantes_tiempo_circuito_abierto(c)
    assert float(r.f_h) == pytest.approx(1 / (2 * math.pi * 1e3 * 1e-9), rel=1e-12)


def test_tca_rechaza_no_lineales_bobinas_y_nudos_flotantes():
    c = _fuente_comun()
    c.add(Component("L1", "L", q("1 uH"), {"1": "d", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="bobinas"):
        constantes_tiempo_circuito_abierto(c)
    c = Circuit("flota")
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}))
    c.add(Component("C1", "C", q("1 pF"), {"1": "a", "2": "x"}))
    c.add(Component("C2", "C", q("1 pF"), {"1": "x", "2": "0"}))
    with pytest.raises(EntradaInvalida):
        constantes_tiempo_circuito_abierto(c)


def _inversor_cmos():
    from academic_core.domain.circuits.circuits.mos_componente import componente_mos
    c = Circuit("inv")
    c.add(Component("V1", "V", q("5 V"), {"+": "dd", "-": "0"}))
    c.add(Component("V2", "V", q("2.5 V"), {"+": "i", "-": "0"}))
    c.add(componente_mos("M1", "o", "i", "0", vt="1 V", mu_cox="100 uA/V2", w="2 um", l="1 um", lam="0.05"))
    c.add(componente_mos("M2", "o", "i", "dd", polaridad="PMOS", vt="-1 V", mu_cox="100 uA/V2", w="2 um", l="1 um",
                         lam="0.05"))
    # carga simétrica (Thevenin de 2,5 V): fija la salida sin romper la simetría del inversor equilibrado
    c.add(Component("R1", "R", q("100 kohm"), {"1": "o", "2": "dd"}))
    c.add(Component("R2", "R", q("100 kohm"), {"1": "o", "2": "0"}))
    return c


def test_excursion_inversor_simetrico_contra_condicion_de_triodo():
    """Bordes: el nMOS entra en triodo cuando V_out = V_in − V_T (con V_DS = V_out); se comprueba esa igualdad
    en el borde inferior y la simetría del inversor equilibrado."""
    r = excursion_salida(_inversor_cmos(), "V2", "o", ["M1", "M2"], desde="1.5", hasta="3.5")
    assert (r.limita_min, r.limita_max) == ("M1", "M2")
    vin_bajo = r.entrada_min if r.limita_min == "M1" else r.entrada_max
    assert float(r.v_min) == pytest.approx(float(vin_bajo) - 1.0, abs=1e-6)
    assert float(r.v_min + r.v_max) == pytest.approx(5.0, abs=1e-6)


def test_excursion_rechaza_reposo_fuera_y_sin_salida_de_saturacion():
    with pytest.raises(EntradaInvalida, match="reposo"):
        excursion_salida(_inversor_cmos(), "V2", "o", ["M1"], desde="3", hasta="4")
    with pytest.raises(EntradaInvalida, match="amplía"):
        excursion_salida(_inversor_cmos(), "V2", "o", ["M1", "M2"], desde="2.499", hasta="2.501")


def test_subumbral_geometria_igual_a_i0_dado():
    a = DX.calc_mos_subumbral(None, "0.2 V", "0.5 V", "1.4", "0.026 V", w="5 um", l="0.5 um", mu="400 cm2/Vs",
                              cox="8e-7 F/cm2", vdd="1.8 V")
    i0 = 5 / 0.5 * 400e-4 * 8e-3 * 0.4 * 0.026 ** 2
    assert float(a.valor["I0"]) == pytest.approx(i0, rel=1e-12)
    b = DX.calc_mos_subumbral(f"{i0!r} A", "0.2 V", "0.5 V", "1.4", "0.026 V")
    assert float(a.valor["ID"]) == pytest.approx(float(b.valor["ID"]), rel=1e-12)
    assert float(a.valor["P"]) == pytest.approx(float(a.valor["ID"]) * 1.8, rel=1e-12)
    with pytest.raises(EntradaInvalida):
        DX.calc_mos_subumbral("1e-9 A", "0 V", "0.5 V", w="1 um", l="1 um", mu="1 cm2/Vs", cox="1e-7 F/cm2")
    with pytest.raises(EntradaInvalida):
        DX.calc_mos_subumbral(None, "0 V", "0.5 V", "1", w="1 um", l="1 um", mu="1 cm2/Vs", cox="1e-7 F/cm2")


def test_bjt_base_corta_kT_frente_a_60mv_y_rediseno():
    kw = dict(vbe="0.6 V", vbc="0 V", ni="1e10 cm-3")
    a = FIS.calc_bjt_base_corta("1e18 cm-3", "1e17 cm-3", "1e16 cm-3", "0.5 um", "0.2 um", "20 cm2/s", "5 cm2/s", **kw)
    b = FIS.calc_bjt_base_corta("1e18 cm-3", "1e17 cm-3", "1e16 cm-3", "0.5 um", "0.2 um", "20 cm2/s", "5 cm2/s",
                                regla_60mv=True, **kw)
    assert float(a.valor["n_B0"]) / float(b.valor["n_B0"]) == pytest.approx(math.exp(24) / 1e10, rel=1e-9)
    assert float(a.valor["n_BW"]) == 0.0                                   # v_BC = 0: sin exceso en el colector
    assert float(a.valor["beta_F"]) == pytest.approx((20 * 1e18 * 0.5) / (5 * 1e17 * 0.2), rel=1e-12)
    c = FIS.calc_bjt_base_corta("1e18 cm-3", "1e17 cm-3", "1e16 cm-3", "0.5 um", "0.2 um", "20 cm2/s", "5 cm2/s",
                                beta_objetivo="200", **kw)
    nuevo = FIS.calc_bjt_base_corta(f"{float(c.valor['NDE_para_beta']) / 1e6!r} cm-3", "1e17 cm-3", "1e16 cm-3",
                                    "0.5 um", "0.2 um", "20 cm2/s", "5 cm2/s", **kw)
    assert float(nuevo.valor["beta_F"]) == pytest.approx(200, rel=1e-9)
    with pytest.raises(EntradaInvalida):
        FIS.calc_bjt_base_corta("0 cm-3", "1e17 cm-3", "1e16 cm-3", "1 um", "1 um", "1 cm2/s", "1 cm2/s")


# ------------------------------------------------------------------ pila de concentración
from academic_core.domain.circuits.circuits.tecnologia import calc_nernst, calc_pila_concentracion  # noqa: E402


@pytest.mark.parametrize(("ca", "cc", "va", "vc"), [("0.1", "0.5", None, None), ("0.1", "0.5", "1 L", "3 L"),
                                                   ("0.8", "0.2", "2 L", "0.5 L")])
def test_pila_concentracion_conserva_masa_y_anula_e(ca, cc, va, vc):
    r = calc_pila_concentracion(ca, cc, "2", v_anodo=va, v_catodo=vc)
    assert r.sello.veredicto == "verificado"
    Va = float(va.split()[0]) if va else 1.0
    Vc = float(vc.split()[0]) if vc else 1.0
    ceq, xi = float(r.valor["c_equilibrio"]), float(r.valor["avance_mol"])
    assert ceq * (Va + Vc) == pytest.approx(float(ca) * Va + float(cc) * Vc, rel=1e-12)   # moles de M^{n+} totales
    assert ceq == pytest.approx(float(cc) - xi / Vc, rel=1e-12)
    # el potencial inicial es el de calc_nernst con E° = 0 y Q = c_a/c_c
    e = calc_nernst(e0="0 V", n="2", q=str(float(ca) / float(cc)))
    assert float(r.valor["E_inicial"]) == pytest.approx(float(e.valor["E"]), rel=1e-12)


def test_pila_concentracion_rechaza():
    with pytest.raises(EntradaInvalida):
        calc_pila_concentracion("0", "0.5")
    with pytest.raises(EntradaInvalida):
        calc_pila_concentracion("0.1", "0.5", v_anodo="1 L")


# ------------------------------------------------------------------ RF: medio con ε complejo y onda plana
from academic_core.domain.circuits.circuits import rf_lineas as RFL  # noqa: E402


@pytest.mark.parametrize(("er", "fac"), [("4", "1"), ("9", "1+0.01j"), ("2.25", "1-0.3j"), ("80", "1-5j")])
def test_propagacion_contra_numpy(er, fac):
    r = RFL.calc_propagacion_medio("2.4 GHz", er, fac)
    k = 2 * math.pi * 2.4e9 / 299792458 * np.sqrt(complex(float(er)) * complex(fac.replace(" ", "")))
    assert float(r.valor["beta"]) == pytest.approx(k.real, rel=1e-12)
    assert float(r.valor["alfa"]) == pytest.approx(-k.imag, rel=1e-12, abs=1e-15)
    assert r.valor["activo"] == (k.imag > 0)
    assert r.sello.veredicto == "verificado"


def test_propagacion_rechaza():
    with pytest.raises(EntradaInvalida):
        RFL.calc_propagacion_medio("0 Hz", "4")
    with pytest.raises(EntradaInvalida):
        RFL.calc_propagacion_medio("1 GHz", "4", "-1+0.1j")


def test_onda_plana_evanescente_y_te():
    r = RFL.calc_onda_plana({"x": "-0.3j", "z": "-0.4j"}, campo="E", componentes="y")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-onda-plana
    assert float(r.valor["k0"]) == pytest.approx(0.5) and r.valor["tipo"] == "TE"
    r = RFL.calc_onda_plana({"z": "-j"}, eps_r="4", campo="H", componentes="xz")
    assert float(r.valor["omega"]) == pytest.approx(299792458 / 2, rel=1e-12)
    assert r.valor["tipo"].startswith("ni TE")
    with pytest.raises(EntradaInvalida, match="real positivo"):
        RFL.calc_onda_plana({"z": "-0.5"})                       # solo decae: k₀² < 0


# ------------------------------------------------------------------ forward y estrés
def test_forward_reset_es_monotono_y_rechaza_d_mayor_que_uno():
    r = PC.calc_forward_reset("40 V", "400 V", "12 V", "1")
    assert float(r.valor["Vc_min"]) == pytest.approx(12 * 40 / (40 - 12), rel=1e-12)
    assert float(r.valor["Vc_min_en_V1max"]) < float(r.valor["Vc_min_en_V1min"])
    with pytest.raises(EntradaInvalida):
        PC.calc_forward_reset("10 V", "20 V", "6 V", "2")       # N·V2 = 12 > 10


@pytest.mark.parametrize(("v1", "v2", "n"), [("12 V", "60 V", "1"), ("12 V", "60 V", "5"), ("48 V", "-5 V", "0.1")])
def test_estres_indirecto_contra_ondas(v1, v2, n):
    r = PC.calc_estres_indirecto(v1, v2, n)
    V1, V2, N = float(v1.split()[0]), abs(float(v2.split()[0])), float(n)
    D = float(r.valor["D"])
    assert N * D / (1 - D) == pytest.approx(V2 / V1, rel=1e-12)
    # ondas: el conmutador bloquea V1 + V2/n y conduce I1 + n·I2, con I1·V1 = I2·V2 = P
    vq = V1 + V2 / N
    iq_por_p = 1 / V1 + N / V2
    assert float(r.valor["estres_P"]) == pytest.approx(vq * iq_por_p, rel=1e-12)


# ------------------------------------------------------------------ ecuación diferencial del circuito
from academic_core.domain.circuits.circuits import mna_simbolico as MSB  # noqa: E402


def test_edo_paso_alto_tiene_derivada_de_la_entrada():
    c = Circuit("cr")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("C1", "C", q("1 F"), {"1": "a", "2": "o"}))
    c.add(Component("R1", "R", q("1 ohm"), {"1": "o", "2": "0"}))
    e = MSB.ecuacion_diferencial_mna(c, "a", "o", "0", {"C1": "C", "R1": "R"})
    assert e.estado == "SOLVED" and list(e.entrada) == [1]           # x' = y/(RC) + y'
    v = {"C": Fr(2), "R": Fr(3)}
    assert e.entrada[1].evalua(v) == 1
    assert e.salida[0].evalua(v) == Fr(1, 6) and e.salida[1].evalua(v) == 1


def test_edo_numerica_rc_y_fuera_de_alcance():
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "o"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
    e = MSB.ecuacion_diferencial_mna(c, "a", "o", "0")
    assert e.salida[1].evalua({}) == Fr(1, 1000) and e.salida[0].evalua({}) == 1
    assert MSB.ecuacion_diferencial_mna(c, "a", "nada", "0") is None


# ------------------------------------------------------------------ plasma, profundidad y frontera
def test_plasma_por_encima_de_fp_se_propaga_y_por_debajo_decae():
    r = RFL.calc_plasma("1e12", "1 MHz")                   # f_p ≈ 8,98 MHz
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-plasma
    assert float(r.valor["fp"]) == pytest.approx(8.978e6, rel=1e-3) and r.valor["delta"] is not None
    r2 = RFL.calc_plasma("1e12", "20 MHz")
    assert r2.valor["delta"] is None and float(r2.valor["k"]) > 0
    # oráculo: k² = (ω² − ω_p²)/c² con numpy
    w, wp = 2 * math.pi * 20e6, float(r2.valor["wp"])
    assert float(r2.valor["k"]) == pytest.approx(math.sqrt(w * w - wp * wp) / 299792458, rel=1e-6)


def test_frecuencia_profundidad_buen_conductor_coincide_y_limite():
    r = RFL.calc_frecuencia_profundidad("5.8e7", "1e-5")      # cobre, δ = 10 µm: buen conductor de sobra
    assert float(r.valor["w"]) == pytest.approx(float(r.valor["w_buen_conductor"]), rel=1e-9)
    with pytest.raises(EntradaInvalida, match="δ_min"):
        RFL.calc_frecuencia_profundidad("1e-3", "1e-3")       # δ demasiado pequeño para σ tan baja


def test_frontera_dielectrica_simetrias():
    a = RFL.calc_frontera_dielectrica("2.25", "1")
    b = RFL.calc_frontera_dielectrica("1", "2.25")
    assert float(a.valor["r"]) == pytest.approx(-float(b.valor["r"]), rel=1e-12)
    assert float(a.valor["brewster_grados"]) + float(b.valor["brewster_grados"]) == pytest.approx(90, rel=1e-12)
    assert RFL.calc_frontera_dielectrica("1", "4", mu2_r="2").valor["brewster_grados"] is None


# ------------------------------------------------------------------ VCO LC
def test_vco_lc_escalado_y_rechazo():
    from academic_core.domain.circuits.circuits.rf_sistemas import calc_vco_lc
    base = dict(f0="5 GHz", offset="1 MHz", vs="0.5 V", ql="10", qc="40", a="3")
    a = calc_vco_lc(ruido_dbc="-100", **base)
    b = calc_vco_lc(ruido_dbc="-110", **base)
    # 10 dB más exigente ⇒ G_TK ×10, L ÷10, C ×10, I_tail ×10; la ganancia de lazo no cambia
    for k_, f in (("GTK_min", 10), ("C_min", 10), ("Itail", 10), ("L_max", Fr(1, 10))):
        assert float(b.valor[k_]) == pytest.approx(float(a.valor[k_]) * float(f), rel=1e-12)
    assert float(b.valor["ganancia_lazo"]) == pytest.approx(float(a.valor["ganancia_lazo"]), rel=1e-12)
    assert float(a.valor["Q"]) == pytest.approx(8.0, rel=1e-12)
    with pytest.raises(EntradaInvalida):
        calc_vco_lc(ruido_dbc="-100", **dict(base, vs="0 V"))


# ------------------------------------------------------------------ diagramas DT y rango de estabilidad
from academic_core.domain.circuits.circuits.sfg_discreto import rango_estabilidad_dt, transferencia_sfg  # noqa: E402


def test_sfg_acumulador_y_rango_de_primer_orden():
    # y[n] = a·y[n−1] + x[n]: H = 1/(1 − aR); estable si |a| < 1
    h = transferencia_sfg([("X", "Y", "1"), ("Y", "Y", "a*R")], "X", "Y")
    assert h.evalua({"a": Fr(1, 2), "R": Fr(1, 3)}) == 1 / (1 - Fr(1, 6))
    r = rango_estabilidad_dt(h, parametro="a")
    assert r.texto == "-1 < a < 1"


def test_sfg_segundo_orden_par_complejo():
    # D(z) = z² − z + K: polos complejos con |z|² = K ⇒ estable si 0 < K < 1
    h = transferencia_sfg([("X", "Y", "1"), ("Y", "Y", "R - K*R*R")], "X", "Y")
    r = rango_estabilidad_dt(h)
    assert r.texto == "0 < K < 1"


def test_sfg_rechaza_fuera_de_alcance():
    with pytest.raises(EntradaInvalida, match="orden 3"):
        rango_estabilidad_dt(transferencia_sfg([("X", "Y", "1"), ("Y", "Y", "K*R*R*R")], "X", "Y"))
    with pytest.raises(EntradaInvalida, match="más símbolos"):
        rango_estabilidad_dt(transferencia_sfg([("X", "Y", "1"), ("Y", "Y", "K*a*R")], "X", "Y"))
    with pytest.raises(EntradaInvalida, match="no polinómica"):
        transferencia_sfg([("X", "Y", "1/R")], "X", "Y")


# ------------------------------------------------------------------ circuito magnético literal
from academic_core.domain.circuits.circuits import magnetico_literal as MAG  # noqa: E402


def test_magnetico_inductancia_contra_suma_de_reluctancias():
    L = MAG.inductancia_literal([("l1", "A", "mu"), ("g", "A", "mu0"), ("l2", "B", "mu")], "N")
    v = {"l1": Fr(3), "l2": Fr(2), "g": Fr(1, 100), "A": Fr(1, 10), "B": Fr(1, 20), "mu": Fr(500), "mu0": Fr(1), "N": Fr(10)}
    R = v["l1"] / (v["mu"] * v["A"]) + v["g"] / (v["mu0"] * v["A"]) + v["l2"] / (v["mu"] * v["B"])
    assert L.evalua(v) == v["N"] ** 2 / R


def test_magnetico_derivada_contra_diferencias_centradas():
    L = MAG.inductancia_literal([("l", "A", "mu"), ("g", "A", "mu0")], "N")
    dL = MAG.deriva(L, "g")
    v = {"l": Fr(1, 5), "A": Fr(1, 1000), "mu": Fr(2000), "mu0": Fr(1), "N": Fr(50), "g": Fr(1, 1000)}
    h = Fr(1, 10 ** 12)
    dif = (L.evalua({**v, "g": v["g"] + h}) - L.evalua({**v, "g": v["g"] - h})) / (2 * h)
    assert float(dL.evalua(v)) == pytest.approx(float(dif), rel=1e-9)


def test_magnetico_sustitucion_y_rechazos():
    r = MAG.sustituye(MAG.razon("x*x"), "x", MAG.razon("a + 1", "b"))
    assert r.evalua({"a": Fr(2), "b": Fr(5)}) == Fr(9, 25)
    with pytest.raises(EntradaInvalida):
        MAG.inductancia_literal([], "N")
    with pytest.raises(EntradaInvalida, match="nula"):
        MAG.inductancia_literal([("l", "A", "mu")], "N", limites={"mu": "inf"})


def test_nucleo_ideal_suma_de_voltios_por_espira_nula_y_rechazo():
    r = MAG.devanados_nucleo_ideal({"a": "Na", "b": "Nb"}, {"a": "Va"}, ("b", "R"))
    v = {"Na": Fr(10), "Nb": Fr(5), "Va": Fr(20), "R": Fr(2)}
    assert v["Va"] / v["Na"] + r["tension"].evalua(v) / v["Nb"] == 0       # Σ v_k/N_k = 0
    assert r["amplitud_corriente"].evalua(v) == Fr(5)                      # |v|/R = 10/2
    with pytest.raises(EntradaInvalida):
        MAG.devanados_nucleo_ideal({"a": "Na", "b": "Nb"}, {"a": "Va", "b": "Vb"}, ("b", "R"))


# ------------------------------------------------------------------ diodo a tramos polarizado
def test_diodo_tramos_en_equilibrio_vab_cero_y_boltzmann():
    perfil = "-2e-6:-1e23;-1e-6:-1e23;1e-6:1e23;2e-6:1e23"
    # con kT/q: el salto en la zona neutra es (kT/q)·ln 2 exacto
    r = FIS.calc_diodo_tramos_polarizado(perfil, "-0.5 um", "0.5 um", ni="1e16", eps_s="1e-10", vt="0.025 V")
    assert float(r.valor["dphi_qn_p"]) == pytest.approx(0.025 * math.log(2), rel=1e-15)
    # perfil abrupto simétrico: sin zona neutra variable, el salto neutro es 0
    r2 = FIS.calc_diodo_tramos_polarizado("-1e-6:-1e22;0:-1e22;0.000000001:1e22;1e-6:1e22", "-0.1 um", "0.1 um",
                                          ni="1e16", eps_s="1e-10")
    assert float(r2.valor["dphi_qn_p"]) == 0 and float(r2.valor["dphi_qn_n"]) == 0
    with pytest.raises(EntradaInvalida):
        FIS.calc_diodo_tramos_polarizado("-1e-6:1e22;1e-6:1e22", "-0.1 um", "0.1 um", ni="1e16")


@pytest.mark.perf
def test_el_diodo_tramos_polarizado_baja_de_50_ms():
    """F13 (§19.3): el segundo camino del salto en la zona neutra muestreaba 4 000 puntos
    de d ln|N| con dos logaritmos de 50 cifras cada uno (8 000 por llamada). En cada tramo
    del perfil N es lineal, así que ln|N| es una primitiva exacta y la suma telescopa a
    ln|N(XP)| − ln|N(x0)| sea cual sea el muestreo: los puntos intermedios se cancelaban
    entre sí y no añadían precisión. Se recorre cada tramo del perfil (la misma integral
    exacta) y quedan dos logaritmos por tramo. En esta máquina (2026-12-05, 1,5–2× más lenta que la
    pasada de referencia) la peor llamada pasó de 112 a ~6 ms. Se toma el mejor de 3.
    """
    perfil = "-2e-6:-1e23;-1e-6:-1e23;1e-6:1e23;2e-6:1e23"
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        FIS.calc_diodo_tramos_polarizado(perfil, "-0.5 um", "0.5 um", ni="1e16", eps_s="1e-10",
                                         regla_60mv=True)
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor


# ------------------------------------------------------------------ recurrencias con condiciones iniciales
from academic_core.domain.circuits.circuits.sfg_discreto import recurrencia_cerrada  # noqa: E402


def test_recurrencia_fibonacci_desplazada_y_raiz_doble():
    # y[n] − y[n−1] − 2y[n−2] = 0: raíces 2 y −1
    r = recurrencia_cerrada(["1", "-1", "-2"], "0", {0: "2", 1: "1"})
    assert [r.valor(n) for n in range(6)] == [2, 1, 5, 7, 17, 31]
    # raíz doble 1/2 con segundo miembro: 4y[n] − 4y[n−1] + y[n−2] = 3 ⇒ particular 3
    r2 = recurrencia_cerrada(["4", "-4", "1"], "3", {0: "0", 1: "1"})
    assert any(k == 1 for _c, _r, k in r2.modos) and r2.constante == 3


def test_recurrencia_rechazos():
    with pytest.raises(EntradaInvalida, match="no racionales"):
        recurrencia_cerrada(["1", "-1", "-1"], "0", {0: "0", 1: "1"})     # Fibonacci: raíces irracionales
    with pytest.raises(EntradaInvalida, match="condiciones"):
        recurrencia_cerrada(["1", "-1"], "0", {0: "1", 1: "2"})
    with pytest.raises(EntradaInvalida, match="r = 1"):
        recurrencia_cerrada(["1", "-1"], "1", {0: "1"})


# ------------------------------------------------------------------ valores inicial y final
def test_valores_inicial_final_casos_limite():
    from academic_core.domain.circuits.circuits.laplace_valores import valores_inicial_final as V
    r = V([("s+2", "s+1", "0")])                     # impropia: impulso en t = 0
    assert r.inicial is None and r.final == 0
    r = V([("1", "s-1", "0")])                       # polo en Re s > 0
    assert r.final is None and "crece" in r.motivo_final
    r = V([("3", "s*(s+2)", "0")])                   # escalón 3/2 en el límite
    assert (r.inicial, r.final) == (0, Fraction(3, 2))
    with pytest.raises(EntradaInvalida):
        V([("1", "s", "-1")])
    with pytest.raises(EntradaInvalida):
        V([("1", "x+1", "0")])


from fractions import Fraction  # noqa: E402


def test_despeja_bloque_rechazos():
    from academic_core.domain.circuits.circuits.magnetico_literal import razon
    from academic_core.domain.circuits.circuits.sfg_discreto import despeja_bloque, transferencia_sfg
    h = transferencia_sfg([("X", "Y", "G*G")], "X", "Y")                    # G² no es lineal-fraccional
    with pytest.raises(EntradaInvalida, match="grado"):
        despeja_bloque(h, "G", {}, razon("4"))
    h2 = transferencia_sfg([("X", "Y", "k")], "X", "Y")
    with pytest.raises(EntradaInvalida, match="ningún"):
        despeja_bloque(h2, "G", {}, razon("3"))


def test_vco_tanque_serie_q_efectivo():
    from academic_core.domain.circuits.circuits.rf_sistemas import calc_vco_lc
    base = dict(f0="2 GHz", ruido_dbc="-100", offset="1 MHz", vs="0.5 V", ql="10", qc="30", a="3")
    r = calc_vco_lc(**base, q_fijo="60", c_fijo_sobre_cv="3")
    # Q_ef = (1 + m)/(1/Q_C + m/Q_CV) con m = 3, Q_C = 60, Q_CV = 30
    assert float(r.valor["Q_cap"]) == pytest.approx(4 / (1 / 60 + 3 / 30), rel=1e-12)
    assert float(r.valor["C_min"]) == pytest.approx(float(r.valor["C_serie"]) * 4 / 3, rel=1e-12)
    with pytest.raises(EntradaInvalida):
        calc_vco_lc(**base, q_fijo="60")


# ------------------------------------------------------------------ promediado literal
from academic_core.domain.circuits.circuits.promediado_literal import regimen_promediado  # noqa: E402


def _conv(tipo: str, on: bool):
    c = Circuit(f"{tipo}-{on}")
    c.add(Component("V1", "V", q("1 V"), {"+": "i", "-": "0"}))
    if tipo == "buck":            # S de i a x; diodo de 0 a x; L de x a o
        c.add(Component("V2", "V", q("0 V"), {"+": "i", "-": "x"} if on else {"+": "x", "-": "0"}))
        c.add(Component("L1", "L", q("1 H"), {"1": "x", "2": "o"}))
    else:                         # boost: L de i a x; S de x a 0; diodo de x a o
        c.add(Component("L1", "L", q("1 H"), {"1": "i", "2": "x"}))
        c.add(Component("V2", "V", q("0 V"), {"+": "x", "-": "0"} if on else {"+": "x", "-": "o"}))
    c.add(Component("C1", "C", q("1 F"), {"1": "o", "2": "0"}))
    c.add(Component("R1", "R", q("1 ohm"), {"1": "o", "2": "0"}))
    return c


@pytest.mark.parametrize(("tipo", "oficial"), [("buck", lambda D: D), ("boost", lambda D: 1 / (1 - D))])
def test_promediado_buck_y_boost(tipo, oficial):
    r = regimen_promediado(_conv(tipo, True), _conv(tipo, False), {"V1": "V1", "R1": "R"})
    for D_ in (Fr(1, 4), Fr(3, 5)):
        assert r["v_C1"].evalua({"D": D_, "V1": Fr(1), "R": Fr(5)}) == oficial(D_)


def test_promediado_rechaza_estados_distintos():
    with pytest.raises(EntradaInvalida):
        regimen_promediado(_conv("buck", True), Circuit("vacio"))


def test_fuerza_electrostatica_contra_diferencias_de_coenergia():
    C = MAG.razon("e*A", "x")
    f = MAG.fuerza_electrostatica_literal(C, "x")
    v = {"e": Fr(2), "A": Fr(3), "x": Fr(1, 10), "V": Fr(5)}
    h = Fr(1, 10 ** 10)
    co = lambda xx: C.evalua({**v, "x": xx}) * v["V"] ** 2 / 2          # noqa: E731
    assert float(f.evalua(v)) == pytest.approx(float((co(v["x"] + h) - co(v["x"] - h)) / (2 * h)), rel=1e-9)


def test_vias_termicas_unidades_y_rechazo():
    a = PC.calc_vias_termicas("1.6 mm", "1 cm2", "435 °C·cm/W", "0.3 mm", "35 um", "0.25 °C·cm/W", "25")
    assert a.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-vias-termicas
    b = PC.calc_vias_termicas("1.6 mm", "1 cm2", "4.35 °C·m/W", "300 um", "35 um", "0.0025 °C·m/W", "25")
    assert float(a.valor["R_via"]) == pytest.approx(float(b.valor["R_via"]), rel=1e-12)
    with pytest.raises(EntradaInvalida):
        PC.calc_vias_termicas("1.6 mm", "1 cm2", "435 °C·cm/W", "0.05 mm", "35 um", "0.25 °C·cm/W", "25")


@pytest.mark.perf
def test_el_buck_entrada_armonico_baja_de_50_ms():
    """F13 (§19.3): la malla del caso peor solo necesita la fila I_L = I_L,max.

    El armónico es lineal en I_L, así que las otras 10 filas no podían cambiar el
    máximo y costaban 10 senos a 50 cifras por cada D. El 2026-12-02, con la malla
    completa (11x201), esta entrada tardaba 73 ms en el equipo de referencia; ahora
    17,4 ms con el medidor de F13. Se toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        PC.calc_buck_entrada_armonico("25 V", "50 V", "10 V", "10 W", "20 W", "2")
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor
