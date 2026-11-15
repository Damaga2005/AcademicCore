# SPDX-License-Identifier: MIT
"""MIT OCW 6.013 (primavera 2009): ampliacion con PS3, PS4-P3 y Quiz 1/2 (soluciones impresas).

Fuente: https://ocw.mit.edu/courses/6-013-electromagnetics-and-applications-spring-2009/ (CC BY-NC-SA 4.0).
PDF no versionados: ver docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md (huellas SHA-256 y como bajarlos).

Revision uno a uno de los PDF «sin usar» de 6.013 (AGENTS.md: inventario antes de afirmar cobertura):
- sol_pset02: fasores y ondas planas, sin circuitos -> NO sirve (fuera del motor).
- sol_pset03: P3.1 (fuerza en condensador), P3.2 (Io: tension y fuerza), P3.4 (inductor con entrehierro) -> probados
  contra derivadas simbolicas (sympy) y aritmetica; P3.3 (radio ciclotron) -> aritmetica; electromecanica, no motor MNA.
- sol_pset04: P3 (condensador con perdidas = dos pares RC en serie) -> probado con el MOTOR MNA (DC y transitorio).
  P1/P2/P4/P5/P6 (iman, reluctancia, transistor, presion de radiacion, Laplace): no probados (campos o figuras).
- sol_pset05 (polarizacion/Brewster), sol_pset09 (reflexion/refraccion de ondas), sol_pset11 (antenas), sol_pset12 (laser/
  acustica): ondas y optica, sin circuito -> NO sirven; solo se comprobo con grep que no hay circuitos.
- sol_quiz01: P4 (inductor toroidal con nucleo parcial) probado; P1-P3 son ondas/fuerzas: no probados.
- sol_quiz02: P2 (linea con perdidas/ganancia) y P3 (ondas TM) probados con aritmetica; P1 (respuesta al escalon, lee la
  figura del enunciado) no probado; P4 ya estaba en test_circuits_mit_ocw_6013.py.
Limites: los datos salen del enunciado y de la solucion impresa; estos tests prueban que los numeros impresos son coherentes
con oraculos independientes, no que el motor cubra electromecanica ni optica.
"""

from __future__ import annotations

import cmath
import math
from decimal import Decimal as D

import mpmath as mp
import pytest
import sympy as sp

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.mna.result import SolveStatus
from academic_core.domain.circuits.mna.solver import solve_linear_dc
from academic_core.domain.circuits.mna.transient import (
    TransientConfig, TransientStatus, solve_transient,
)
from academic_core.domain.circuits.rf import lines as L
from academic_core.domain.circuits.units import parse_quantity as q

INVENTARIO = {
    "PS2": "no sirve: fasores/ondas planas", "PS3.1(a)(b)": "probado (sympy)", "PS3.1(c)": "probado (aritmetica impresa)",
    "PS3.2": "probado (aritmetica)", "PS3.3": "probado (no relativista y relativista)", "PS3.4(a)-(c),(e)": "probado (sympy)",
    "PS4.3(a)(b)": "probado con el motor MNA", "PS4.3(c)": "probado (aritmetica)", "PS4.3(d)": "probado con transitorio MNA",
    "PS4 resto": "no probado", "PS5/PS9/PS11/PS12": "no sirven: ondas/optica/antenas/laser",
    "Quiz1 P4": "probado", "Quiz1 P1-P3": "no probado", "Quiz2 P2,P3": "probado", "Quiz2 P1": "no probado: figura",
}

MU0 = 4e-7 * math.pi
EPS0 = 8.854187817e-12


# --------------------------------------------------------------------------- #
# PS4 P3: condensador con perdidas = dos pares RC en serie, sigma_a = 10 sigma_b (Ra = 1, Rb = 10, Ca = Cb = 1)
# --------------------------------------------------------------------------- #

def _rc_serie(con_fuente: bool, ra="1 ohm", rb="10 ohm", ics=None, condensadores=True):
    c = Circuit("ps4p3")
    ics = ics or {}

    def add(ref, tipo, valor, pines):
        p = {"ic": q(ics[ref])} if ref in ics else {}
        c.add(Component(ref, tipo, q(valor), pines, p))
    if con_fuente:
        add("V1", "V", "1000 V", {"+": "t", "-": "0"})
    add("R1", "R", ra, {"1": "t", "2": "m"})
    add("R2", "R", rb, {"1": "m", "2": "0"})
    if condensadores:
        add("C1", "C", "1 F", {"1": "t", "2": "m"})
        add("C2", "C", "1 F", {"1": "m", "2": "0"})
    return c


def _v(res, nodo):
    return next(n.voltage for n in res.node_voltages if n.node == nodo).to_base()


def test_ps4_3_b_tension_en_el_punto_medio_en_continua():
    """Impreso: Vm = V Rb/(Ra+Rb) = 1000/1,1 = 909 V (en continua los condensadores son circuito abierto).
    El solver DC del motor NO admite C (falla cerrado: UNSUPPORTED); se resuelve el circuito equivalente sin C."""
    res = solve_linear_dc(_rc_serie(True, condensadores=False))
    assert res.status == SolveStatus.SOLVED, res.diagnostics
    assert abs(_v(res, "m") - D(10000) / D(11)) < D("1e-9")
    assert abs(float(_v(res, "m")) - 909.09) < 0.01          # impreso: ≈ 909 V


def test_ps4_3_b_el_solver_dc_rechaza_condensadores_fail_closed():
    res = solve_linear_dc(_rc_serie(True))
    assert res.status == SolveStatus.UNSUPPORTED


def test_ps4_3_b_regimen_permanente_del_transitorio_con_condensadores():
    """Misma Vm pero con los condensadores en el circuito: transitorio con fuente de 1000 V, tras 20 tau2 = 200 s (condiciones iniciales coherentes con la fuente: vC1 = 1000, vC2 = 0; solo se da el de C1: dar los dos formaria un lazo redundante de fuentes ideales y el motor falla cerrado)."""
    h = D("0.05")
    cfg = TransientConfig(method="TR", tstop=D(200), h_init=h, h_min=h, h_max=h,
                          reltol=D("1e-9"), abstol=D("1e-12"), adaptive=False)
    r = solve_transient(_rc_serie(True, ics={"C1": "1000 V"}), cfg)
    assert r.status == TransientStatus.COMPLETED, r.diagnostics
    assert abs(float(r.final_state()["m"]) - 10000 / 11) < 1e-3


def test_ps4_3_b_mutacion_invertir_las_conductividades_cambia_la_respuesta():
    """Contraejemplo: con Ra = 10 Rb (sigma_a y sigma_b intercambiadas) Vm = 1000/11 ≈ 90,9 V, no 909 V."""
    res = solve_linear_dc(_rc_serie(True, ra="10 ohm", rb="1 ohm", condensadores=False))
    assert abs(_v(res, "m") - D(1000) / D(11)) < D("1e-9")


def test_ps4_3_a_capacitancia_total_en_alta_frecuencia():
    """Impreso: Ctotal = Ca Cb/(Ca+Cb) = eps A/(2d) = Ca/2. Oraculo: serie de condensadores iguales."""
    ca = cb = sp.Rational(1)
    assert ca * cb / (ca + cb) == sp.Rational(1, 2)
    # a frecuencia muy alta |Z_C| << R: el divisor de impedancias da el mismo reparto 1/2 (oraculo cmath)
    w = 1e9
    za = 1 / (1 / 1 + 1j * w * 1.0)
    zb = 1 / (1 / 10 + 1j * w * 1.0)
    assert abs(zb / (za + zb) - 0.5) < 1e-6


def test_ps4_3_c_densidades_superficiales_de_carga():
    """Impreso: rho_fm = (eps/d) V (sigma_a/sigma_b - 1)/(sigma_a/sigma_b + 1) = 9000/11 (eps/d) ≈ 818,2 (eps/d)."""
    razon = 10
    coef = 1000 * sp.Rational(razon - 1, razon + 1)
    assert coef == sp.Rational(9000, 11) and abs(float(coef) - 818.2) < 0.05
    vm = sp.Rational(10000, 11)
    assert 2 * vm - 1000 == coef                      # rho_fm d/eps = 2 Vm - V (otra via, mismo numero)


def test_ps4_3_d_tension_inicial_y_pico_tras_cortocircuito_momentaneo():
    """Impreso: Vm0 = 409,1 V; Vp = Vm0 (10^(-1/9) - 10^(-10/9)) = 0,6968 Vm0 = 285,1 V; tau2 = 10 tau1."""
    vm0 = sp.Rational(9000, 22)
    assert abs(float(vm0) - 409.1) < 0.05
    f = float(mp.mpf(10) ** (-mp.mpf(1) / 9) - mp.mpf(10) ** (-mp.mpf(10) / 9))
    assert abs(f - 0.6968) < 5e-5 and abs(f * float(vm0) - 285.1) < 0.05


@pytest.mark.parametrize("metodo", ["TR", "BDF2"])
def test_ps4_3_d_transitorio_con_el_motor_coincide_con_la_forma_cerrada(metodo):
    """El motor (MNA transitorio, sin fuente, condensadores con condicion inicial tras el cortocircuito) debe dar
    V1(t) = Vm0 (e^{-t/tau2} - e^{-t/tau1}) con tau1 = 1, tau2 = 10 y pico 0,6968 Vm0 en t* = tau1 ln(10) 10/9."""
    vm0 = D(9000) / D(22)
    c = _rc_serie(False, ics={"C1": f"{-vm0:.12f} V", "C2": f"{vm0:.12f} V"})
    h = D("0.002")
    cfg = TransientConfig(method=metodo, tstop=D(40), h_init=h, h_min=h, h_max=h,
                          reltol=D("1e-9"), abstol=D("1e-12"), adaptive=False)
    r = solve_transient(c, cfg)
    assert r.status == TransientStatus.COMPLETED, r.diagnostics
    tr = r.node_trajectory("t")
    cota = 5e-4 if metodo == "TR" else 5e-3          # BDF2 es menos preciso con paso fijo y h = 0,002
    for i in range(0, len(r.times), 997):
        t = float(r.times[i])
        ref = float(vm0) * (math.exp(-t / 10) - math.exp(-t))
        assert abs(float(tr[i]) - ref) < cota * float(vm0), (t, float(tr[i]), ref)
    pico = max(float(v) for v in tr)
    assert abs(pico - 285.1) < 0.1                                  # impreso: ≈ 285,1 V
    t_pico = float(r.times[[float(v) for v in tr].index(pico)])
    assert abs(t_pico - math.log(10) * 10 / 9) < 0.02              # t* = ln(10) tau1 tau2/(tau2 - tau1)


def test_ps4_3_d_el_pico_es_un_maximo_global_de_la_forma_cerrada():
    """Oraculo independiente del impreso: maximizar numericamente f(t) = e^{-t/10} - e^{-t} con mpmath."""
    mp.mp.dps = 30
    t_star = mp.findroot(lambda t: -mp.exp(-t / 10) / 10 + mp.exp(-t), 2.5)
    assert abs(t_star - mp.log(10) * 10 / 9) < mp.mpf("1e-20")
    assert all(mp.exp(-t / 10) - mp.exp(-t) <= mp.exp(-t_star / 10) - mp.exp(-t_star) + mp.mpf("1e-25")
               for t in (mp.mpf(x) / 4 for x in range(0, 400)))


# --------------------------------------------------------------------------- #
# PS3: electromecanica con condensador e inductor
# --------------------------------------------------------------------------- #

def test_ps3_1_ab_fuerzas_del_condensador_con_derivadas_simbolicas():
    """f_perp = V^2 eps0 b L/(2 d^2) (hacia el otro plato); f_par = V^2 eps0 L/(2 d). Derivada de w = Q^2 d/(2 eps b L) a Q fijo."""
    Q, d, b, Lx, eps, V = sp.symbols("Q d b L eps V", positive=True)
    w = Q ** 2 * d / (2 * eps * b * Lx)
    q_v = eps * b * Lx * V / d
    f_perp = sp.simplify(sp.diff(w, d).subs(Q, q_v))
    f_par = sp.simplify((-sp.diff(w, b)).subs(Q, q_v))
    assert sp.simplify(f_perp - V ** 2 * eps * b * Lx / (2 * d ** 2)) == 0
    assert sp.simplify(f_par - V ** 2 * eps * Lx / (2 * d)) == 0


def test_ps3_1_ab_misma_fuerza_con_energia_a_tension_constante():
    """Contraste: a V constante, w' = C V^2/2 con C = eps b L/d y f = +dw'/dx da la misma magnitud (otra via)."""
    d, b, Lx, eps, V = sp.symbols("d b L eps V", positive=True)
    wp = eps * b * Lx / d * V ** 2 / 2
    assert sp.simplify(-sp.diff(wp, d) - V ** 2 * eps * b * Lx / (2 * d ** 2)) == 0
    assert sp.simplify(sp.diff(wp, b) - V ** 2 * eps * Lx / (2 * d)) == 0


def test_ps3_1_c_potencia_maxima_del_motor_electrostatico():
    """Impreso: R = 159,16 m, N = 500014, Power = 5,53e-11 Ebd^2 -> 55,3 W con Ebd = 1e6 V/m (eps0 = 8,85e-12)."""
    d, w, vol, eps0, vmax = 5e-4, 2e-3, 1e-3, 8.85e-12, 100.0
    R_exacto = vol / (8 * math.pi * d ** 2) + 4 * d
    assert abs(R_exacto - 159.16) < 0.01
    R = 159.16                                          # el impreso redondea R a 2 decimales antes de calcular N
    assert abs(2 * math.pi * R / (4 * d) - 500015.8) < 0.5   # impreso: 500015,8 -> se toma el par 500014
    potencia_por_Ebd2 = (2 * w * R - w ** 2) * 500014 * eps0 * d * vmax / (16 * R)
    assert abs(potencia_por_Ebd2 - 5.53e-11) < 5e-13
    assert abs(potencia_por_Ebd2 * 1e12 - 55.3) < 0.5


def test_ps3_2_io_tension_fuerza_y_potencia():
    """B = 1e-4 T, v = 7200 m/s, d = 3340 km, R = 1 ohm. Impreso (con V redondeado a 2,4e6): f = 801,6e6 N, P = 5,76e12 W."""
    B, v, d = 1e-4, 7200.0, 3340e3
    V = d * v * B
    assert abs(V - 2.4e6) < 0.05e6 and abs(V - 2.4048e6) < 1
    assert abs(2.4e6 * B * d - 801.6e6) < 1e3             # f = I B d con I = V/R = 2,4e6 A
    assert abs(2.4e6 ** 2 / 1.0 - 5.76e12) < 1e6
    # con la V sin redondear la potencia seria 5,78e12: la cifra impresa es una aproximacion de 3 cifras
    assert abs(V ** 2 - 5.78e12) < 0.01e12
    # coherencia: P = f v (potencia mecanica = fuerza por velocidad) con la V redondeada
    assert abs(801.6e6 * v - 5.7715e12) < 1e9 and abs(801.6e6 * v - 5.76e12) / 5.76e12 < 0.01


def test_ps3_3_alcance_del_haz_de_electrones_discrepancia_con_el_enunciado():
    """HALLAZGO: el enunciado da B = 1e-5 T, pero la solucion impresa calcula con mu0 H = 1,26e-6 * 1e-5 = 1,26e-11 T.
    Con B = 1e-5 T el alcance (no relativista) es 2R ≈ 674 m, no 5,38e8 m. Este test fija AMBAS lecturas: la impresa solo
    se reproduce con B = mu0 * 1e-5; no se corrige el PDF, se documenta la incoherencia (AGENTS.md: no maquillar)."""
    e, me, c, ek = 1.6e-19, 9.1e-31, 3e8, 1e6 * 1.6e-19            # constantes redondeadas como en el impreso
    def alcance(B, relativista):
        g = 1 + ek / (me * c ** 2) if relativista else 1.0
        v = c * math.sqrt(1 - g ** -2) if relativista else math.sqrt(2 * ek / me)
        return 2 * g * me * v / (e * B)
    assert abs(alcance(1e-5, False) - 674.5) < 0.5                   # lectura literal del enunciado
    assert abs(alcance(1.26e-6 * 1e-5, False) - 5.38e8) / 5.38e8 < 0.01   # lectura del impreso (B = mu0 H)
    g = 1 + ek / (me * c ** 2)
    assert abs(c * math.sqrt(1 - g ** -2) - 2.8e8) < 0.05e8           # impreso: v = 2,8e8 m/s
    assert abs(alcance(1.26e-6 * 1e-5, True) - 7e8) / 7e8 < 0.1       # impreso: ≈ 7e8 m (calculo propio 7,5e8)
    assert alcance(1e-5, True) > alcance(1e-5, False)                 # la relatividad aumenta el radio


def test_ps3_4_inductor_con_entrehierro_derivadas_simbolicas():
    """L = mu0 N^2 A/d; f = mu0 N^2 A i^2/(2 d^2) (a flujo concatenado fijo); V(t) = -i mu0 N^2 A/(d tau (1 + t/tau)^2)."""
    mu, N, A, d, i, t, tau, lam = sp.symbols("mu N A d i t tau lambda", positive=True)
    Lg = mu * N ** 2 * A / d
    f = sp.simplify(sp.diff(lam ** 2 / (2 * Lg), d).subs(lam, Lg * i))
    assert sp.simplify(f - mu * N ** 2 * A * i ** 2 / (2 * d ** 2)) == 0
    # via de la presion magnetica P = mu H^2/2 con H = N i/d sobre el area A
    assert sp.simplify(mu * (N * i / d) ** 2 / 2 * A - f) == 0
    dt = d * (1 + t / tau)
    v = sp.simplify(sp.diff(mu * N ** 2 * A / dt * i, t))
    assert sp.simplify(v - (-i * mu * N ** 2 * A / (d * tau * (1 + t / tau) ** 2))) == 0


def test_ps3_4_c_sin_entrehierro_y_aproximacion_del_hueco():
    """d = 0: L = mu N^2 A/D. Con hueco, circuito magnetico serie: L(d) = N^2 A/(D/mu + d/mu0); la aproximacion impresa
    L ≈ mu0 N^2 A/d tiene error relativo exacto D mu0/(mu d) (se cumple solo si mu d >> D mu0)."""
    mu0, N, A, D_ = MU0, 100.0, 1e-4, 0.5
    for kmu, d in ((1000, 1e-3), (1e5, 1e-2), (1e5, 1e-3)):
        mu = kmu * mu0
        l0 = mu * N ** 2 * A / D_
        ld = N ** 2 * A / (D_ / mu + d / mu0)
        aprox = mu0 * N ** 2 * A / d
        err = D_ * mu0 / (mu * d)
        assert ld < l0 and abs(aprox / ld - (1 + err)) < 1e-12
    # mutacion: con mu = 1000 mu0 y d = 1 mm la aproximacion del hueco sobreestima L un 50 %, no es despreciable
    assert abs(0.5 * MU0 / (1000 * MU0 * 1e-3) - 0.5) < 1e-12


# --------------------------------------------------------------------------- #
# Quiz 1 P4 y Quiz 2 P2, P3
# --------------------------------------------------------------------------- #

def test_quiz1_p4_inductor_toroidal_con_nucleo_parcial():
    """L = mu0 N^2 A/(pi D); con 1 % de la seccion rellena de hierro (mu = 1000 mu0): L' = 10,99 L."""
    mu0, N, A, D_ = MU0, 50.0, 1e-4, 0.2
    L0 = mu0 * N ** 2 * A / (math.pi * D_)
    mu_ef = 0.01 * 1000 * mu0 + 0.99 * mu0
    assert abs(mu_ef / mu0 - 10.99) < 1e-12
    assert abs(mu_ef * N ** 2 * A / (math.pi * D_) / L0 - 10.99) < 1e-12
    # contraejemplo: rellenar el 100 % daria 1000 L; el 1 % NO da 10 L (error tipico: 0,01 * 1000 sin el aire)
    assert abs(10.99 - 10) > 0.9


def test_quiz2_p2_linea_con_epsilon_complejo_amplifica():
    """eps = 9 eps0 (1 + 0,01j), 1 GHz: lambda = 10 cm y alpha = -pi/10 = -0,314 /m (la onda crece en +z: amplifica)."""
    w = 2 * math.pi * 1e9
    c = 1 / math.sqrt(MU0 * EPS0)
    assert abs(2 * math.pi / (3 * w / c) - 0.1) < 1e-3                  # lambda ≈ 0,1 m
    k = (3 * w / c) * cmath.sqrt(1 + 0.01j)                            # raiz con parte real positiva
    # V(z) = Vo e^{-j k z}: |V| = e^{Im(k) z}; el impreso escribe |V| = e^{-alpha z} -> alpha = -Im(k)
    alpha = -k.imag
    assert alpha < 0 and abs(alpha + math.pi / 10) / (math.pi / 10) < 0.01
    # tomar la otra raiz (-) daria atenuacion, pero propaga hacia -z: la que sigue en +z es la de Re(k) > 0
    assert (-k).real < 0 < k.real


def test_quiz2_p2_el_motor_rechaza_alpha_negativo_falla_cerrado():
    """Limite documentado: `PropagationConstant` exige alpha >= 0 (solo lineas pasivas); una linea con ganancia no se modela."""
    with pytest.raises(ControlError):
        L.PropagationConstant(D("-0.314"), D("62.8"))


def test_quiz2_p3_onda_tm_frecuencia_angular():
    """H = x e^{-jz - 0.6y}: kz = 1, ky = 0,6j -> ko^2 = 1 + (0,6j)^2 = 0,64 -> w = 0,8 c ≈ 2,4e8 rad/s."""
    ko2 = 1 + (0.6j) ** 2
    assert abs(ko2 - 0.64) < 1e-15
    w = math.sqrt(ko2.real) * 3e8
    assert abs(w - 2.4e8) < 1
