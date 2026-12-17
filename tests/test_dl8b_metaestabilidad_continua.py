# SPDX-License-Identifier: MIT
"""DL-8b, 2026-12-04 (séptima tanda): tiempo de resolución de la metaestabilidad **en tiempo
continuo** (``seq.metaestabilidad.resolucion``, ``probabilidad_sin_resolver``,
``sincronizador_continuo``).

Es un **modelo propio, sin caso oficial**: t_res(Δ) = τ·ln(T0/(2|Δ|)) para |Δ| < T0/2. Lo que
se comprueba aquí, y sus límites:

- la fórmula contra ``math.log`` (200 casos) y sus bordes (|Δ| = T0/2, Δ = 0, signo de Δ);
- que reproduce la ley de los libros, P(t_res > t) = e^(−t/τ): con una rejilla determinista de
  N desplazamientos del dato, el número de fallos del sincronizador está a ±1 de N·p, con
  p = (T0/T)·e^(−(T − tcq − ts)/τ) (cuenta de puntos de rejilla en un intervalo: error ≤ 1);
- que 1/(f_dato·p) es el MTBF de ``mtbf`` (validado con casos oficiales Harris & Harris)
  con T_w = T0 y t_r = T − tcq − ts;
- que, sin fallos, la salida es una de las que enumera ``sincronizador_posibles`` con
  t_setup = t_hold = T0/2 (otro modelo del mismo módulo, discreto, escrito aparte).

Nada de esto valida el modelo contra un biestable real: solo su coherencia con la ley
exponencial y con la fórmula del MTBF.
"""

from __future__ import annotations

import math
import random
from decimal import Decimal as D
from fractions import Fraction as Fr

import pytest

from academic_core.domain.digital.seq import metaestabilidad as M
from academic_core.errors import ValidationError


def test_formula_contra_math():
    rng = random.Random(7301)
    for _ in range(200):
        tau = D(rng.randint(1, 500)) / 100
        t0 = D(rng.randint(1, 1000)) / 100
        delta = D(rng.randint(-999, 999)) / 1000 * t0 / 2
        r = M.resolucion(delta, tau, t0, 0, 1)
        if delta == 0:
            assert r.t_resolucion is None and r.valor is None and r.metaestable
            continue
        esperado = float(tau) * math.log(float(t0) / (2 * abs(float(delta))))
        assert r.metaestable
        assert math.isclose(float(r.t_resolucion), esperado, rel_tol=1e-12, abs_tol=1e-15)
        assert r.valor == (1 if delta < 0 else 0)


def test_bordes_y_valores():
    # en el borde de la ventana no hay metaestabilidad; fuera, tampoco
    for d, v in (("-1", 1), ("1", 0), ("-3", 1), ("3", 0)):
        r = M.resolucion(d, 1, 2, 0, 1)
        assert not r.metaestable and r.t_resolucion == 0 and r.valor == v
    # justo dentro: tiempo pequeño y positivo; cuanto más cerca del flanco, más tarda
    a = M.resolucion("0.999", 1, 2, 1, 0)
    b = M.resolucion("0.5", 1, 2, 1, 0)
    c = M.resolucion("-0.001", 1, 2, 1, 0)
    assert 0 < a.t_resolucion < b.t_resolucion < c.t_resolucion
    assert (a.valor, b.valor, c.valor) == (1, 1, 0)
    # simétrico en Δ y proporcional a τ
    assert M.resolucion("0.25", 3, 2, 0, 1).t_resolucion == \
        M.resolucion("-0.25", 3, 2, 0, 1).t_resolucion == 3 * M.resolucion(
            "0.25", 1, 2, 0, 1).t_resolucion
    # Δ = T0/(2e) da exactamente τ
    assert abs(M.resolucion(D(1) / D(1).exp(), 2, 2, 0, 1).t_resolucion - 2) < D("1e-25")


def test_errores():
    for args in (("x", 1, 1, 0, 1), ("0.1", 0, 1, 0, 1), ("0.1", 1, -1, 0, 1),
                 ("0.1", 1, 1, 2, 1), ("0.1", 1, 1, True, 1), (0.1, 1, 1, 0, 1),
                 ("inf", 1, 1, 0, 1)):
        with pytest.raises(ValidationError):
            M.resolucion(*args)
    with pytest.raises(ValidationError):
        M.probabilidad_sin_resolver(1, 1, 3, 2)
    base = {"inicial": 0, "cambios": [], "periodo": 10, "flancos": 2, "tcq": 1, "t_setup": 1, "tau": 1, "t0": 1}
    for cambio in ({"t0": 10}, {"tcq": 5, "t_setup": 5}, {"flancos": 0},
                   {"flancos": M.MAX_FLANCOS + 1}, {"cambios": [3, 3]}, {"inicial": 2},
                   {"cambios": ["9.8", "10.2"], "t0": 1}):
        with pytest.raises(ValidationError):
            M.sincronizador_continuo(**{**base, **cambio})


@pytest.mark.parametrize(("T", "tcq", "ts", "tau", "t0"), [
    (10, 1, 1, 4, 2), (10, "0.5", "0.5", 2, 1), (8, 1, 2, 2, 4), (20, 2, 1, 3, 5)])
def test_rejilla_reproduce_la_ley_exponencial_y_el_mtbf(T, tcq, ts, tau, t0):
    T_, tcq_, ts_, tau_, t0_ = (D(str(x)) for x in (T, tcq, ts, tau, t0))
    N = 4000
    fallos = 0
    for i in range(N):
        delta = -T_ / 2 + (D(i) + D("0.5")) * T_ / N
        s = M.sincronizador_continuo(0, [T_ + delta], T_, 2, tcq_, ts_, tau_, t0_)
        fallos += 1 if s.fallos == (0,) else 0
        assert s.fallos in ((), (0,))
        assert s.salida[1] == ("X" if s.fallos else s.primera[0])
    tr = T_ - tcq_ - ts_
    p = M.probabilidad_sin_resolver(tr, tau_, t0_, T_)
    assert abs(fallos - N * p) <= 1, (fallos, N * p)
    assert fallos > 0
    # la tasa de fallos es 1/MTBF de la fórmula (con cambios cada α segundos)
    alfa = D(1000)
    m = M.mtbf(tr, tau_, t0_, 1 / T_, 1 / alfa).mtbf_s
    assert abs(alfa / p / m - 1) < D("1e-20")


def test_probabilidad_sin_resolver_es_la_ley_exponencial():
    # sobre una rejilla de Δ en la ventana, la fracción con t_res > t es e^(−t/τ) (± 1/N)
    N = 2000
    for t in ("0", "0.3", "1", "2.5"):
        cuenta = sum(1 for i in range(N)
                     if M.resolucion(-D(1) + (D(i) + D("0.5")) * 2 / N, 1, 2, 0, 1)
                     .t_resolucion > D(t))
        assert abs(D(cuenta) / N - (-D(t)).exp()) <= D(1) / N
        assert M.probabilidad_sin_resolver(t, 1, 2, 2) == (-D(t)).exp()
    assert M.probabilidad_sin_resolver(20000, 1, 1, 2) == 0


def test_sin_fallos_la_salida_es_una_de_las_posibles():
    rng = random.Random(7302)
    vistos_meta = 0
    for _ in range(300):
        T = D(rng.randint(8, 20))
        t0 = D(rng.randint(1, 30)) / 10
        flancos = rng.randint(1, 6)
        # instantes al azar, la mitad muy cerca de un flanco; separados más que T0 (como
        # mucho un cambio por ventana)
        candidatos = sorted(
            T * rng.randint(1, flancos) + D(rng.randint(-9, 9)) / 20 * t0
            if rng.random() < 0.5 else D(rng.randint(1, int(T) * (flancos + 1) * 10)) / 10
            for _ in range(rng.randint(0, 2 * flancos)))
        cambios = []
        for c in candidatos:
            if not cambios or c > cambios[-1] + t0:
                cambios.append(c)
        inicial = rng.randint(0, 1)
        s = M.sincronizador_continuo(inicial, cambios, T, flancos, 1, 1, D("0.2"), t0)
        vistos_meta += sum(1 for r in s.resoluciones if r and r.metaestable)
        pos = M.sincronizador_posibles(inicial, cambios, T, flancos, 2, t0 / 2, t0 / 2)
        if not s.fallos:
            assert s.salida in pos.trayectorias, (cambios, s, pos)
        # los flancos con metaestabilidad son las violaciones del modelo discreto
        assert tuple(k for k, r in enumerate(s.resoluciones) if r and r.metaestable) == \
            pos.violaciones
    assert vistos_meta > 50


def test_caso_a_mano():
    # T = 10, tcq = ts = 1, τ = 1, T0 = 2: disponible 8. Dato 0 → 1 en 9.9 (Δ = −0.1:
    # t_res = ln 10 ≈ 2.30, a tiempo, resuelve a 1) y 1 → 0 en 20 + 1e-9 (t_res ≈ 20.7 > 8:
    # fallo; resuelve a 1, el viejo, pero tarde) y 0 → 1 en 30 justo (no se resuelve nunca).
    s = M.sincronizador_continuo(0, ["9.9", "20.000000001", "30"], 10, 4, 1, 1, 1, 2)
    assert s.primera == "11X1"
    assert s.fallos == (1, 2)
    assert s.salida == "01XX"
    assert abs(s.resoluciones[0].t_resolucion - D(10).ln()) < D("1e-25")
    assert s.resoluciones[3] is None


# --- séptima tanda, segunda parte: ajuste a medidas, pendiente, ruido, análisis y pestaña ----


def test_pendiente_y_t_r_nulo():
    rng = random.Random(7303)
    for _ in range(100):
        tau = D(rng.randint(1, 900)) / 1000
        args = (D(rng.randint(0, 9000)) / 1000, tau, D("1e-3"), D("1e6"), D("1e3"))
        a = M.mtbf(*args).mtbf_s
        b = M.mtbf(args[0], None, *args[2:], pendiente=1 / tau).mtbf_s
        assert abs(a / b - 1) < D("1e-22")
    assert M.mtbf(0, None, 2, 3, 5).mtbf_s == M.mtbf(0, 7, 2, 3, 5).mtbf_s
    for kw in ({"tau": 1, "pendiente": 1}, {"tau": None}):
        with pytest.raises(ValidationError):
            M.mtbf(1, kw.get("tau"), 1, 1, 1, pendiente=kw.get("pendiente"))


def test_ajuste_es_la_inversa_del_mtbf():
    rng = random.Random(7304)
    for _ in range(200):
        tau = D(rng.randint(1, 500)) / D("1e11")
        t_w = D(rng.randint(1, 999)) / D("1e12")
        fc, fd = D(rng.randint(1, 500)) * D("1e6"), D(rng.randint(1, 999)) * D("1e3")
        t1 = D(rng.randint(0, 50)) * tau / 10
        t2 = t1 + D(rng.randint(1, 80)) * tau / 10
        m1, m2 = (M.mtbf(t, tau, t_w, fc, fd).mtbf_s for t in (t1, t2))
        a = M.ajustar_mtbf(t1, m1, t2, m2, fc, fd)
        assert abs(a.tau / tau - 1) < D("1e-20") and abs(a.t_w / t_w - 1) < D("1e-20")
        assert a.pendiente * a.tau == 1 or abs(a.pendiente * a.tau - 1) < D("1e-25")
    for args in ((1, 2, 1, 3, 1, 1), (1, 3, 2, 2, 1, 1), (1, 3, 2, 1, 1, 1), (1, 3, 2, 3, 1, 1)):
        with pytest.raises(ValidationError):
            M.ajustar_mtbf(*args)


def _mc_ruido(delta, tau, t0, sigma, t, n, rng):
    """Monte Carlo independiente: sortea el ruido y aplica el modelo sin ruido."""
    nuevo = sin = 0
    for _ in range(n):
        r = M.resolucion(D(repr(float(delta) + rng.gauss(0, float(sigma)))), tau, t0, 0, 1)
        nuevo += r.valor == 1 if r.valor is not None else 0
        sin += r.t_resolucion is None or r.t_resolucion > D(t)
    return nuevo / n, sin / n


def test_ruido_contra_monte_carlo():
    rng = random.Random(7305)
    n = 4000
    for delta, sigma, t in (("0", "0.1", "0.5"), ("0.05", "0.1", "0.2"), ("-0.3", "0.2", "0"),
                            ("0.02", "0.01", "1"), ("1.5", "0.3", "0")):
        r = M.resolucion_con_ruido(delta, 1, 2, sigma, t)
        pn, ps = _mc_ruido(D(delta), 1, 2, D(sigma), t, n, rng)
        for p_mc, pd in ((pn, r.p_nuevo), (ps, r.p_sin_resolver)):
            p = float(pd)
            assert abs(p_mc - p) <= 5 * math.sqrt(p * (1 - p) / n) + 1 / n, (delta, p_mc, p)
    # Δ = 0: mitad y mitad; con σ → 0, el modelo sin ruido
    assert M.resolucion_con_ruido(0, 1, 2, "0.1").p_nuevo == 0.5
    r = M.resolucion_con_ruido("-0.1", 1, 2, "1e-9", "1")
    assert r.p_nuevo == 1.0 and r.p_sin_resolver == 1.0      # t_res = ln 10 > 1
    assert M.resolucion_con_ruido("-0.1", 1, 2, "1e-9", "3").p_sin_resolver == 0.0
    with pytest.raises(ValidationError):
        M.resolucion_con_ruido(0, 1, 2, 0)


def test_el_ruido_no_cambia_el_mtbf():
    # promediado sobre Δ uniforme en un periodo que contiene la ventana con holgura, la
    # probabilidad de no resolverse en t es la misma con ruido que sin él
    # (rejilla de paso T/N = 0,01: varias muestras por σ, regla del punto medio)
    T, N = D(10), 1000
    for sigma in ("0.05", "0.3"):
        for t in ("0", "0.5", "2"):
            media = sum(M.resolucion_con_ruido(-T / 2 + (D(i) + D("0.5")) * T / N, 1, 2, sigma,
                                               t).p_sin_resolver for i in range(N)) / N
            assert abs(media / M.probabilidad_sin_resolver(t, 1, 2, T) - 1) < D("1e-3")


def _red_sinc(rng):
    from academic_core.domain.digital.seq import sta as S
    T = rng.randint(6, 30)
    rel = [S.reloj("P", T, 0, Fr(T, 2))]
    fl = rng.choice(("asc", "desc"))
    f1 = S.ff("F1", 0, rng.randint(0, 3), rng.randint(0, 2), 0, "P", fl)
    seg = [S.ff(f"F2{i}", 0, 1, rng.randint(0, 4), 0, "P", fl) for i in range(rng.randint(1, 3))]
    otros = [S.comb("G", 1, rng.randint(1, 3)), S.ff("F3", 0, 1, 1, 0, "P", fl)]
    cons = [("A", "F1")] + [("F1", s_.nombre) for s_ in seg] + [("F1", "G"), ("G", "F3")]
    u = Fr(rng.randint(0, 4), 2)
    return S.crear_red(rel, [f1, *seg, *otros], ["A"], cons, incertidumbre=u), seg


def test_resolucion_disponible_es_la_holgura_de_setup():
    """t_r = T − tpd − ts₂ − u es, en un sincronizador, la holgura de setup F1 → F2 que da
    ``analizar`` por su propio camino (ventanas, capturas)."""
    from academic_core.domain.digital.seq import sta as S
    rng = random.Random(7306)
    for _ in range(300):
        red, seg = _red_sinc(rng)
        esc = Fr(rng.randint(2, 8), 4)
        inf = S.analizar(red, esc)
        holg = min(p.holgura for p in inf.setup if p.origen == "F1"
                   and p.destino in {s_.nombre for s_ in seg})
        assert S.resolucion_disponible(red, "F1", esc) == max(Fr(0), holg)
        assert S.resolucion_disponible(red, "F3") is None
        assert S.resolucion_disponible(red, seg[0].nombre) is None
    # una «segunda etapa» de otro flanco no cuenta (su ts no limita la resolución)
    rel = [S.reloj("P", 10, 0, 5)]
    red = S.crear_red(rel, [S.ff("F1", 0, 1, 0, 0, "P"), S.ff("F2", 0, 1, 1, 0, "P"),
                            S.ff("F2b", 0, 1, 4, 0, "P", "desc")], ["A"],
                      [("A", "F1"), ("F1", "F2"), ("F1", "F2b")])
    assert S.resolucion_disponible(red, "F1") == 8


def test_metaestabilidad_en_el_informe():
    from academic_core.application import digital_seq as Q
    base = """reloj P periodo=10 subida=0 bajada=5
entradas: A
ff F1 tcd=1 tpd=1 ts=1 th=0 reloj=P
ff F2 tcd=1 tpd=1 ts=2 th=0 reloj=P
A -> F1
F1 -> F2
"""
    sin = Q.temporizacion(base)
    assert "tiempo de resolución disponible t_r = T − tpd − ts de la 2.ª etapa = 7" in sin
    assert "MTBF" in sin and "P(un cambio" not in sin
    out = Q.temporizacion(base + "metaestabilidad tau=0.5 t0=1 intervalo=1000")
    p = M.probabilidad_sin_resolver(7, "0.5", 1, 10)
    m = M.mtbf_periodos(10, "0.5", 1, 1000, 7).mtbf_s
    assert f"= {p:.4E}; MTBF = {m:.4E}" in out
    # con incertidumbre y con otro periodo
    out = Q.temporizacion(base + "incertidumbre 1\nmetaestabilidad tau=0.5 t0=1 intervalo=1000",
                          "20")
    assert "de la 2.ª etapa − u = 16" in out
    # sin sincronizador
    out = Q.temporizacion(base.replace("F1 -> F2", "A -> F2")
                         + "metaestabilidad tau=1 t0=1 intervalo=9")
    assert "no hay ningún sincronizador" in out
    # T0 mayor que el periodo: lo dice en vez de inventar
    out = Q.temporizacion(base + "metaestabilidad tau=1 t0=20 intervalo=9")
    assert "sin estimación (la ventana T0 no puede ser mayor que el periodo)" in out
    for malo in ("metaestabilidad tau=1 t0=1", "metaestabilidad tau=1 t0=1 intervalo=1 x=2",
                 "metaestabilidad tau=1 t0=1 intervalo",
                 "metaestabilidad tau=1 t0=1 intervalo=1\nmetaestabilidad tau=1 t0=1 intervalo=1"):
        with pytest.raises(ValidationError):
            Q.temporizacion(base + malo)


def test_metaestabilidad_en_el_lienzo():
    from academic_core.application import digital_seq as Q
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    a = d.add_input(0, 40)
    clk = d.add_input(0, 0)
    f1, f2 = d.add_gate("DFF", 100, 0), d.add_gate("DFF", 200, 0)
    for f in (f1, f2):
        d.connect(clk, f, 1)
    d.connect(a, f1, 0)
    d.connect(f1, f2, 0)
    o = d.plano().origen
    out = Q.temporizacion_lienzo(d, "20", "1", "0", metaestabilidad="tau=2, t0=1 intervalo=100")
    # periodo 20, retardo 1, ts 1: t_r = 18
    assert f"{o.get(f1, f1)}: tiempo de resolución disponible" in out and "= 18" in out
    p = M.probabilidad_sin_resolver(18, 2, 1, 20)
    assert f"= {p:.4E}; MTBF" in out
    assert "P(un cambio" not in Q.temporizacion_lienzo(d, "20", "1", "0")


def test_servicio_sincronizador_continuo():
    from academic_core.application import digital_seq as Q
    out = Q.sincronizador_continuo("0", "9.9, 20.000000001, 30", "10", "4", "1", "1", "1", "2")
    assert "Flanco 1: Δ = -0.1, metaestable, t_res = 2.30259, resuelve a 1 ✔ a tiempo" in out
    assert "Flanco 3: Δ = 0, metaestable, t_res = nunca (Δ = 0), resuelve a — ✘" in out
    assert "1.ª etapa tras cada flanco: 11X1" in out and "(salida) tras cada flanco: 01XX" in out
    assert "Modelo propio, sin caso oficial" in out and "con ruido" not in out
    out = Q.sincronizador_continuo("0", "30", "10", "4", "1", "1", "1", "2", "0.01")
    assert "con ruido σ = 0.01: P(resuelve al nuevo) = 0.5000" in out
    # P(sin resolver a tiempo) con el tiempo disponible T − tcq − ts = 8, no en el flanco
    rr = M.resolucion_con_ruido(0, 1, 2, "0.01", 8)
    assert f"P(sin resolver a tiempo) = {rr.p_sin_resolver:.4E}" in out
    with pytest.raises(ValidationError):
        Q.sincronizador_continuo("0", "30", "10", "cuatro", "1", "1", "1", "2")


def test_erfc_propia_contra_math():
    # la erfc en Decimal (el paquete digital no usa float) contra math.erfc en [−8, 8]
    for i in range(-800, 801):
        r = math.erfc(i / 100)
        assert math.isclose(float(M._erfc(D(i) / 100)), r, rel_tol=1e-13, abs_tol=1e-300)
    assert M._erfc(D(200)) == 0 and M._erfc(D(-200)) == 2
    assert M._erfc(D(0)) == 1
