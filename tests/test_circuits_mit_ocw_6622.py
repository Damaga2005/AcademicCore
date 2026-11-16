# SPDX-License-Identifier: MIT
"""MIT OCW 6.622 Power Electronics (primavera 2023), problem sets 0-2 y sus soluciones oficiales.

Fuente: https://ocw.mit.edu/courses/6-622-power-electronics-spring-2023/ (CC BY-NC-SA 4.0).
Copias locales (no versionadas): ``Downloads/Circuits_Lab_Ejercicios/6-622-*`` (``mit6_622_s23_ps0{0,1,2}[_sol].pdf``).

Alcance y limites (AGENTS.md):
- Se codifican los problemas cuyo enunciado es autocontenido y la solucion impresa da cifras: PS0.1 (descarga de
  condensador con diodo), PS1.2 (motor de induccion en regimen permanente), PS2.1 (boost con resistencia de fuente),
  PS2.5 (buck-boost invertido, frontera CCM/DCM) y PS2.3 (SEPIC, razon de conversion).
- Los problemas que remiten a «KPVS Problem x.y» (libro, no incluido en OCW) o a figuras de nucleos/transformadores
  no se reproducen: PS1.1, PS1.3, PS1.4, PS2.3-5.18 salvo (e), PS2.4 (5.22), PS3.x, PS4.x. Las soluciones manuscritas
  (assessments, PS5-PS10 en gran parte) estan escaneadas y NO se han examinado aqui.
- Oraculos propios: sympy/fracciones exactas/mpmath, no el mismo algoritmo del motor.
"""

from __future__ import annotations

import cmath
import math
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import convertidores as C
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits.fasores import solve_fasorial
from academic_core.domain.circuits.units import parse_quantity as q

INVENTARIO = {
    "PS0.1": "probado (RLC con diodo: raices, t1, Imax, energia, escalado)",
    "PS1.1": "no reproducible: KPVS 3.1", "PS1.2": "probado (fasores, fp, condensador)",
    "PS1.3": "no reproducible: KPVS 3.16", "PS1.4": "no reproducible: KPVS 3.17",
    "PS2.1": "probado (boost con Rin, dos soluciones de D)", "PS2.2": "fuera de alcance: cualitativo (implementacion de interruptor)",
    "PS2.3": "parcial: solo razon Vo/Vg = -D/(1-D) del SEPIC", "PS2.4": "no reproducible: KPVS 5.22 (datos del libro)",
    "PS2.5": "probado (buck-boost invertido, D critico)",
    "PS3-PS4": "no reproducible: nucleos y transformadores con figuras/KPVS",
    "PS5-PS10, Assessments": "no examinado: soluciones manuscritas escaneadas",
}


def _c(nombre, *comps):
    c = Circuit(nombre)
    for ref, t, x, pins in comps:
        c.add(Component(ref, t, q(x) if x is not None else None, pins))
    return c


# ---------------- PS0.1 ----------------
L, CC, R = 11e-6, 180e-6, 85e-3


def test_ps0_1_raices_instante_de_diodo_corriente_maxima_y_energia():
    w0 = 1 / math.sqrt(L * CC)
    t1 = math.pi / (2 * w0)
    assert abs(t1 * 1e6 - 69.9) < 0.05                                       # impreso: 69,9 us
    # etapa 2: RLC paralelo, s^2 + s/RC + 1/LC = 0
    import academic_core.domain.circuits.mathlab as ML                      # las raices las resuelve el MOTOR (Math Lab ``resolver``); t1, Q y las energias son aritmetica de datos
    r = ML.calcular(ML.Peticion("resolver", "x^2+x/(0.085*0.00018)+1/(0.000011*0.00018)=0"))   # R = 85 mohm, C = 180 uF, L = 11 uH
    assert r.sello.verdict == "verificado"
    from academic_core.domain.circuits.mathlab import mvexpr as mx
    s2, s1 = sorted(mx.valor_real(mx.parse(t.replace("·", "*")), {}) for t in r.exacto)
    assert abs(s1 + 8954) < 2 and abs(s2 + 56406) < 6                        # impresos: -8954, -56406
    assert 0.33 < R * math.sqrt(CC / L) < 0.35 and abs(R * math.sqrt(CC / L) - 0.34) < 0.01   # impreso Q = 0,34
    for vx, imax in ((900.0, 3640.0), (450.0, 1820.0)):                      # 1/2 C V^2 = 1/2 L Imax^2
        assert abs(vx * math.sqrt(CC / L) - imax) / imax < 2e-3
    assert abs(0.5 * CC * 900 ** 2 - 72.9) < 0.05                            # impreso: 72,9 J


def test_ps0_1_el_motor_da_las_mismas_raices_en_la_etapa_de_diodo_conduciendo():
    """Etapa 2: R||L||C con i_L(t1) = Vx sqrt(C/L), v_C(t1) = 0. Los polos del motor son los de la solucion."""
    imax = 900.0 * math.sqrt(CC / L)
    c = _c("rlc", ("R1", "R", f"{R} ohm", {"1": "n", "2": "0"}), ("L1", "L", f"{L} H", {"1": "n", "2": "0"}),
           ("C1", "C", f"{CC} F", {"1": "n", "2": "0"}))
    inf = LC.resolver_laplace(c, "n", {"C1": F(0), "L1": F(imax).limit_denominator(10 ** 6)})
    sp = pytest.importorskip("sympy")
    s = sp.Symbol("s")
    polos = sorted(float(sp.re(r)) for r in sp.Poly(sp.sympify(inf.polos, locals={"s": s}), s).nroots(n=30))   # `polos` es el denominador
    assert abs(polos[0] + 56406) < 6 and abs(polos[1] + 8954) < 2


def test_ps0_1_escalado_lineal_de_la_corriente_con_vx():
    """c) Sistema lineal por tramos: i_coil escala con Vx y t1 no cambia (solucion: 1820 A, 69,9 us para 450 V)."""
    w0 = 1 / math.sqrt(L * CC)
    for vx in (900.0, 450.0, 123.0):
        assert abs(vx / (w0 * L) - vx * math.sqrt(CC / L)) < 1e-9 * vx
    assert abs(450 * math.sqrt(CC / L) - 1820) < 3


# ---------------- PS1.2 ----------------
RS, LLS, LM, LLR, RR, RX = 0.08, 1e-3, 40e-3, 1e-3, 0.1, 33.0
W = 377.0


def _motor(extra=()):
    comps = [("V1", "V", "170 V", {"+": "a", "-": "0"}), ("R1", "R", f"{RS} ohm", {"1": "a", "2": "b"}),
             ("L1", "L", f"{LLS} H", {"1": "b", "2": "n"}), ("L2", "L", f"{LM} H", {"1": "n", "2": "0"}),
             ("L3", "L", f"{LLR} H", {"1": "n", "2": "p"}), ("R2", "R", f"{RR} ohm", {"1": "p", "2": "r"}),
             ("R3", "R", f"{RX} ohm", {"1": "r", "2": "0"})]
    return _c("motor", *comps, *extra)


def test_ps1_2_impedancia_corriente_y_factor_de_potencia():
    zr = RR + RX
    z = RS + 1j * W * LLS + (1j * W * LM) * (1j * W * LLR + zr) / (1j * W * (LM + LLR) + zr)   # oraculo cmath
    assert abs(z - (5.72 + 12.82j)) < 0.01 and abs(abs(z) - 14.04) < 0.01
    assert abs(math.degrees(cmath.phase(z)) - 65.96) < 0.02
    i = 170 / z
    assert abs(abs(i) - 12.11) < 0.01 and abs(math.cos(cmath.phase(i)) - 0.407) < 0.001
    f = f"{W / (2 * math.pi):.12f} Hz"
    inf = solve_fasorial(_motor(), f)
    mod, fase = inf.corrientes["R1"]
    assert abs(float(mod) - 12.11) < 0.01
    assert abs(float(fase) + 1.151) < 5e-4                                    # impreso: 12,11 cos(377t - 1,151) A (rad)
    assert inf.sello is not None


def test_ps1_2_condensador_de_correccion_a_fp_unidad():
    z = RS + 1j * W * LLS + (1j * W * LM) * (1j * W * LLR + RR + RX) / (1j * W * (LM + LLR) + RR + RX)
    y = 1 / z
    c_exacta = -y.imag / W                                                   # B_C = -Im(Y): fp = 1 en la linea
    assert abs(c_exacta * 1e6 - 172) < 1.0                                    # impreso: 172 uF
    # la solucion usa el equivalente paralelo R||X; ambas vias dan el mismo C
    x = 15.38
    assert abs(1 / (W * x) * 1e6 - 172) < 0.5
    f = f"{W / (2 * math.pi):.12f} Hz"
    inf = solve_fasorial(_motor((("C1", "C", f"{c_exacta:.12e} F", {"1": "a", "2": "0"}),)), f)
    mod_r1, fase_r1 = inf.corrientes["R1"]
    # con el condensador de linea, la corriente de la fuente es la de R1 + la de C1: fp = 1 <=> I_fuente en fase con V
    iv = inf.corrientes.get("V1")
    assert iv is not None, "el informe no trae la corriente de V1"
    assert min(abs(float(iv[1])), abs(abs(float(iv[1])) - math.pi)) < 1e-6   # fase en rad: 0 o pi segun el sentido de V1


# ---------------- PS2.1 ----------------
def test_ps2_1_boost_con_resistencia_de_fuente_dos_duty_ratio():
    """5 V, Rin = 0,2 ohm, Rout = 5 ohm, Vout = 12 V: D = 0,733 o 0,85 (impreso). Oraculo: cuadratica exacta."""
    sp = pytest.importorskip("sympy")
    d = sp.symbols("d")
    vin, rin, ro, vo = sp.Integer(5), sp.Rational(1, 5), sp.Integer(5), sp.Integer(12)
    # vc = Vin - Rin*Iin, Iin = Iout/(1-D), vo = vc/(1-D), Iout = vo/Ro
    ec = sp.Eq(vo * (1 - d), vin - rin * (vo / ro) / (1 - d))
    sols = sorted(float(s) for s in sp.solve(ec, d))
    assert abs(sols[0] - 0.733) < 5e-4 and abs(sols[1] - 0.85) < 5e-4
    for D in sols:                                                              # el motor, con el boost ideal alimentado por vc
        vc = 5 - 0.2 * (12 / 5) / (1 - D)
        r = C.calc_dcdc("boost", f"{vc:.12f} V", "100 kHz", "1 mH", "1 mF", "5 ohm", f"{D:.12f}")
        assert abs(float(r.valor["Vo"]) - 12) < 1e-6 and r.sello.veredicto == "verificado"
    # sin resistencia de fuente: D = 1 - Vin/Vout = 7/12, unica (limite Rin -> 0 de la solucion)
    r0 = C.calc_dcdc("boost", "5 V", "100 kHz", "1 mH", "1 mF", "5 ohm", vo="12 V")
    assert abs(float(r0.valor["D"]) - (1 - 5 / 12)) < 1e-12


# ---------------- PS2.3 / PS2.5 ----------------
@pytest.mark.parametrize("d", ["0.2", "0.5", "0.8"])
def test_ps2_3e_razon_de_conversion_del_sepic(d):
    """Vo/Vg = -D/(1-D) (solucion, 2.3e): el motor da el modulo D/(1-D)."""
    r = C.calc_dcdc("sepic", "48 V", "500 kHz", "9 uH", "100 uF", "8 ohm", d, l2="9 uH", c1="10 uF")
    assert abs(float(r.valor["M"]) - float(d) / (1 - float(d))) < 1e-9


def test_ps2_5_buck_boost_invertido_nunca_entra_en_dcm():
    """V1 = 48 V, L = 9 uH, R = 8 ohm, f = 500 kHz: D_crit = 1 - sqrt(2L/(RT)) = -0,0606 < 0 (impreso) -> siempre CCM."""
    dcrit = 1 - math.sqrt(2 * 9e-6 * 500e3 / 8)
    assert abs(dcrit + 0.0606) < 5e-4
    for d in ("0.01", "0.05", "0.5", "0.9"):
        r = C.calc_dcdc("buckboost", "48 V", "500 kHz", "9 uH", "100 uF", "8 ohm", d)
        assert r.valor["modo"] == "CCM" and r.valor["modo_sim"] == "CCM"
        assert abs(float(r.valor["M"]) - float(d) / (1 - float(d))) < 1e-9     # V2/V1 = D/(1-D), positivo con esa referencia
        assert float(r.valor["Kcrit"]) < float(r.valor["K"])                    # K = 2L/(RT) = 1,125 > (1-D)^2
    # y para un L mas pequeno que cumpla 2L/(RT) < 1 el motor SI da DCM a D pequeno (el criterio no es trivial)
    r = C.calc_dcdc("buckboost", "48 V", "500 kHz", "1 uH", "100 uF", "8 ohm", "0.1")
    assert r.valor["modo"] == "DCM"


# ---------------- PS6.4 y PS8.1 (ampliacion) ----------------
@pytest.mark.parametrize("f,impreso", [(50.0, 0.80), (60.0, 0.66)])
def test_ps6_4_energia_minima_del_microinversor_solo_aritmetica(f, impreso):
    """Sin motor: P = 250 W al grid con fp = 1 -> la energia pico a pico del almacenamiento es P/(2 pi f). Impresos 0,80 J y 0,66 J."""
    assert abs(250 / (2 * math.pi * f) - impreso) < 0.006


def test_ps8_1_buck_boost_invertido_relacion_y_gvd_desde_el_modelo_promediado_impreso():
    """Solucion impresa: diL/dt = [V1 d - Vc (1-d)]/L, dVc/dt = [iL (1-d) - Vc/R]/C; Vc/V1 = D/(1-D).

    Oraculo sympy: linealizo ese modelo en D = 0,4 y comparo Gvd(s) con ``calc_gvd`` del motor (misma topologia).
    """
    sp = pytest.importorskip("sympy")
    L, Cc, R, V1, D = sp.Rational(10, 10 ** 6), sp.Rational(100, 10 ** 6), sp.Integer(5), sp.Integer(12), sp.Rational(2, 5)
    s = sp.symbols("s")
    il, vc, d = sp.symbols("il vc d")
    f1 = (V1 * d - vc * (1 - d)) / L
    f2 = (il * (1 - d) - vc / R) / Cc
    ss = sp.solve([f1.subs(d, D), f2.subs(d, D)], [il, vc], dict=True)[0]
    assert ss[vc] / V1 == D / (1 - D) * 1 or ss[vc] == V1 * D / (1 - D)             # impreso: Vc/V1 = D/(1-D)
    A = sp.Matrix([[sp.diff(f1, il), sp.diff(f1, vc)], [sp.diff(f2, il), sp.diff(f2, vc)]]).subs({il: ss[il], vc: ss[vc], d: D})
    B = sp.Matrix([sp.diff(f1, d), sp.diff(f2, d)]).subs({il: ss[il], vc: ss[vc], d: D})
    g = sp.simplify((sp.Matrix([[0, 1]]) * (s * sp.eye(2) - A).inv() * B)[0])
    num, den = sp.fraction(sp.together(g))
    gdc = float(g.subs(s, 0))
    r = C.calc_gvd("buckboost", "12 V", "0.4", "10 uH", "100 uF", "5 ohm")
    assert abs(float(r.valor["gananciaDC"]) - gdc) < 1e-9 * abs(gdc)                 # 33,33 V
    # los polos del linealizado (sympy) son los del denominador del motor 1 + a1 s + a2 s^2
    a1, a2 = (float(x) for x in r.valor["den"][1:3])
    polos_motor = sorted(float(sp.re(p)) for p in sp.Poly(a2 * s ** 2 + a1 * s + 1, s).nroots())
    polos_sympy = sorted(float(sp.re(p)) for p in sp.Poly(sp.fraction(sp.together(g))[1], s).nroots())
    assert polos_motor == pytest.approx(polos_sympy, rel=1e-9)
    assert abs(float(r.valor["cero"]) - float(sp.solve(num, s)[0])) < 1e-6 * abs(float(r.valor["cero"]))   # cero en el SPD


# ---------------- PS4.1, PS4.2, PS9.1 (ampliacion 2) ----------------
@pytest.mark.parametrize("v1,vc_impreso", [(100.0, 11.1), (50.0, 12.5)])
def test_ps4_1_forward_relacion_y_tension_de_reposicion(v1, vc_impreso):
    """KPVS 7.1: N = 2, V2 = 5 V: D = N V2/V1, Vc = N V2 V1/(V1 - N V2) (impresos 11,1 V y 12,5 V). Motor: relacion del forward."""
    n, v2 = 2.0, 5.0
    d = n * v2 / v1
    vc = n * v2 * v1 / (v1 - n * v2)
    assert abs(vc - vc_impreso) < 0.05
    # volt-segundos del primario con la reposicion: V1 D = Vc (1 - D)
    assert abs(v1 * d - vc * (1 - d)) < 1e-9
    # el motor (forward de tres devanados, otra topologia de reset) reproduce la relacion V2 = D V1/N, no el Vc
    r = C.calc_aislado("forward", f"{v1} V", "2", "1", f"{d}", "100 kHz", "100 uF", "1 ohm", l="100 uH", n3="2")
    assert abs(float(r.valor["Vo"]) - v2) < 1e-9 and r.sello.veredicto == "verificado"


def test_ps4_2_sepic_aislado_parametro_de_esfuerzo_arithmetica():
    """KPVS 7.24(c): esfuerzo = P/(D(1-D)): D = 5/6 -> 7,2 P; D = 1/2 -> 4 P (impresos). Solo aritmetica, sin motor."""
    assert abs(1 / ((5 / 6) * (1 / 6)) - 7.2) < 1e-12
    assert abs(1 / (0.5 * 0.5) - 4) < 1e-12
    # 5 V desde 1 V no aislado: |V2|/V1 = D/(1-D) -> D = 5/6 (el motor reproduce la relacion)
    r = C.calc_dcdc("buckboost", "1 V", "500 kHz", "9 uH", "100 uF", "8 ohm", f"{5 / 6:.15f}")
    assert abs(float(r.valor["M"]) - 5) < 1e-9


def test_ps9_1_rampa_de_compensacion_en_modo_corriente_de_pico():
    """Buck CCM, Vout = 10 V, L = 6,8 uH, 15 V < Vin < 30 V: Mc > (2 Vout - Vin)/(2 L) = 368 kA/s (impreso)."""
    L, vout = 6.8e-6, 10.0
    mc = (2 * vout - 15.0) / (2 * L)
    assert abs(mc / 1e3 - 368) < 1                                              # kA/s
    # oraculo independiente: iterar el mapa de diferencias I_{n+1} = -(M2 - Mc)/(M1 + Mc) I_n y ver contraccion
    def razon(vin, mcv):
        m1, m2 = (vin - vout) / L, vout / L
        return abs((m2 - mcv) / (m1 + mcv))

    assert razon(15.0, 0.99 * mc) > 1 > razon(15.0, 1.01 * mc)                  # la rampa impresa es el borde en Vin = 15 V
    assert abs(razon(20.0, 0.0) - 1) < 1e-12                                    # Vin = 2 Vout: borde sin rampa
    assert razon(21.0, 0.0) < 1 and razon(30.0, 0.0) < 1                        # Vin > 2 Vout: estable sin rampa (impreso)


# ---------------- PS3 (ferrita y diseño del inductor del boost; KPVS 18.8) ----------------
def test_ps3_2_a_boost_12_a_36_v_100_w_corrientes_del_inductor_contra_el_motor():
    """D = 2/3, f = 500 kHz, L = 3 uH, 100 W: IL = 8,33 A, iL,pp = 5,33 A, iL,max = 11 A, IL,rms = 8,47 A (impresos)."""
    import math as m
    from academic_core.domain.circuits.circuits import convertidores as CV
    d = 1 - 12 / 36
    ipp = 12 * d / (3e-6 * 500e3)
    il = 100 / 12
    assert abs(ipp - 5.33) < 5e-3 and abs(il - 8.33) < 5e-3 and abs(il + ipp / 2 - 11) < 1e-2
    assert abs(m.sqrt(il ** 2 + ipp ** 2 / 12) - 8.47) < 5e-3
    r = CV.calc_dcdc("boost", "12 V", "500 kHz", "3 uH", "100 uF", "12.96 ohm", f"{d:.12f}")
    assert r.valor["modo"] == "CCM" and r.valor["modo_sim"] == "CCM"
    assert abs(float(r.valor["Vo"]) - 36) < 1e-6
    assert abs(float(r.valor["IL"]) - il) < 1e-3 and abs(float(r.valor["dIL"]) - ipp) < 1e-3
    assert abs(float(r.valor["dIL_sim"]) - ipp) < 1e-3                              # la simulacion del motor, segundo camino


def test_ps3_2_b_c_diseno_del_inductor_flujo_densidad_de_corriente_y_perdidas():
    """RM10 (Ac = 86,6 mm2), N = 2, AWG11 (2,31 mm; 5,03 ohm/km), L = 3 uH: Bpk = 0,19 T, J = 263 A/cm2, Pwire = 37,6 mW."""
    import math as m
    L_, imax, ipp, ac, n = 3e-6, 11.0, 5.333333, 86.6e-6, 2
    assert abs(L_ * imax / (n * ac) - 0.19) < 5e-3                                  # Bpk impreso 0,19 T
    assert abs(L_ * (ipp / 2) / (n * ac) - 46.2e-3) < 5e-4                          # Bac,pk impreso 46,2 mT
    area = m.pi * 2.31e-3 ** 2 / 4
    assert abs(imax / (area * 1e4) - 263) < 3                                       # A/cm2
    assert abs(n * 2.31 ** 2 * m.pi / 4 / 50.6 - 0.17) < 5e-3                       # 17 % de la ventana
    rw = 104e-6 * 5.04
    assert abs(rw - 0.524e-3) < 1e-6
    irms = m.sqrt((100 / 12) ** 2 + ipp ** 2 / 12)
    assert abs(irms ** 2 * rw - 37.6e-3) < 0.2e-3
    assert abs(110e-6 / 86.6e-6 - 1.27) < 5e-3 and abs(110e-6 / 121e-6 - 0.909) < 1e-3   # N minimo por nucleo (Bsat = 0,3 T)


def test_ps3_1_e_entrehierro_inductancia_corriente_de_saturacion_y_energia():
    """N = 10, AL = 2,8 uH/turn2, entrehierro 250 um sobre 100 mm2: L = 42,8 uH, IS = 8,18 A, energia x6,6 (impresos)."""
    import math as m
    mu0, n, al, a1, lg = 4e-7 * m.pi, 10, 2.8e-6, 100.3e-6, 250e-6
    rgap = lg / (mu0 * a1)
    assert abs(rgap - 19.83e5) / 19.83e5 < 5e-3
    ln = n * n / (rgap + 1 / al)
    assert abs(ln - 42.8e-6) / 42.8e-6 < 5e-3
    is_ungapped = 12.4 / n                                                           # (N I)max = 12,4 A.turn
    assert abs(is_ungapped - 1.24) < 1e-12
    # Bsat no impreso: se deduce de (N I)max = 12,4 A.turn -> Bsat = 12,4 AL/A1 = 0,35 T; IS = A1 Bsat (Rgap + 1/AL)/N
    is_gapped = a1 * (12.4 * al / a1) * (rgap + 1 / al) / n
    assert abs(is_gapped - 8.18) < 0.1
    e_g, e_u = 0.5 * ln * 8.18 ** 2, 0.5 * n * n * al * 1.24 ** 2
    assert abs(e_g - 1.43e-3) < 0.03e-3 and abs(e_u - 0.22e-3) < 0.01e-3
    assert abs(e_g / e_u - 6.6) < 0.2


# ---------------- PS7 (rectificadores trifasico y monofasico; inversor trifasico con tercer armonico) ----------------
def test_ps7_1_factor_de_potencia_del_puente_trifasico_y_monofasico_por_integracion_numerica():
    """Corriente de linea ideal (Id constante): PF3 = 3/pi = 0,955 y PF1 = 2 sqrt(2)/pi = 0,900 (impresos). Oraculo: cuadratura numpy."""
    import math as m
    import numpy as np
    n = 400000
    th = (np.arange(n) + 0.5) * 2 * m.pi / n
    vs = np.sin(th)
    # trifasico: la fase conduce +Id en (pi/6, 5pi/6) y -Id en (7pi/6, 11pi/6)
    i3 = np.where((th > m.pi / 6) & (th < 5 * m.pi / 6), 1.0, 0.0) - np.where((th > 7 * m.pi / 6) & (th < 11 * m.pi / 6), 1.0, 0.0)
    pf3 = np.mean(vs * i3) / (np.sqrt(np.mean(vs ** 2)) * np.sqrt(np.mean(i3 ** 2)))
    assert abs(pf3 - 0.955) < 5e-4 and abs(pf3 - 3 / m.pi) < 1e-5
    i1 = np.where(th < m.pi, 1.0, -1.0)
    pf1 = np.mean(np.abs(vs) * 1.0) / (np.sqrt(np.mean(vs ** 2)) * 1.0)                # |vs| * Id en regimen
    assert abs(pf1 - 0.900) < 5e-4 and abs(np.mean(vs * i1) / np.sqrt(np.mean(vs ** 2)) - 2 * m.sqrt(2) / m.pi) < 1e-5
    assert pf3 > pf1                                                                     # impreso: el trifasico tiene mayor PF


def test_ps7_4_inversor_trifasico_con_tercer_armonico_tension_de_linea_y_frontera_de_distorsion():
    """d1 = 1/2 + (m/2) sin t + (m/12) sin 3t: el tercer armonico se cancela en la tension de linea (v = m sqrt3/2 Vdc sin(t + pi/6)...)
    y d1 <= 1 hasta m = 2/sqrt(3) (cos t + cos 3t/2 = 0 en t = pi/3)."""
    import math as m
    import numpy as np
    th = np.linspace(0, 2 * m.pi, 200001)
    def d(fase, mm):
        return 0.5 + mm / 2 * np.sin(th + fase) + mm / 12 * np.sin(3 * th)
    def var(fase, mm, vdc=1.0):
        return (d(fase, mm) - 0.5) * vdc
    mm = 0.9
    vab, vbc, vca = var(0, mm) - var(-2 * m.pi / 3, mm), var(-2 * m.pi / 3, mm) - var(2 * m.pi / 3, mm), var(2 * m.pi / 3, mm) - var(0, mm)
    k = mm * m.sqrt(3) / 2
    assert np.max(np.abs(vab - k * np.sin(th + m.pi / 6))) < 1e-12
    assert np.max(np.abs(vbc - k * np.sin(th - m.pi / 2))) < 1e-12                     # impreso: sin(wt - pi/2)
    assert np.max(np.abs(vca - k * np.sin(th + 5 * m.pi / 6))) < 1e-12                 # impreso: sin(wt + 5pi/6)
    crit = 2 / m.sqrt(3)
    assert abs(np.max(d(0, crit)) - 1.0) < 1e-9 and np.max(d(0, crit)) <= 1 + 1e-12
    assert np.max(d(0, crit * 1.01)) > 1 and np.max(d(0, crit * 0.99)) < 1
    assert np.max(np.abs(2 * np.cos(m.pi / 3) + np.cos(m.pi))) < 1e-12                # extremo en t = pi/3
