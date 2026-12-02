# SPDX-License-Identifier: MIT
"""CI-6 §8.13: la línea de transmisión ideal sin pérdidas (tipo `Z`, el
elemento T de SPICE) en el motor rápido.

Oráculos (otro camino que el motor):

- **diagrama de rebotes** en forma cerrada para terminaciones resistivas y
  cualquier fuente: ``V_L(t) = (1+Γ_L)·Z0/(Z0+R_g)·Σ_k (Γ_L·Γ_g)^k·v_s(t−(2k+1)TD)``.
  Con TD múltiplo del paso y la fuente con sus quiebros en la rejilla, el
  modelo de Branin no interpola: coincide al redondeo;
- **carga RC con fuente adaptada** (R_g = Z0): lo reflejado se absorbe en la
  fuente, así que la carga ve el Thévenin (v_s(t−TD), Z0): una exponencial
  cerrada (el error es el del trapecio en la C);
- AC: **Zin** de la línea cargada y la transferencia por la matriz ABCD
  escrita aquí (numpy no; complejos de Python); la cascada de dos líneas por
  el producto de sus ABCD;
- metamórficas: dos líneas en serie con la misma Z0 = una con TD1 + TD2;
  cortar el transitorio en más trozos o cortarlo y reanudarlo no cambia nada;
- el segundo camino de `corre` en AC (el equivalente en π por el motor de CA
  exacto) se comprueba aparte contra la fórmula.

Límites: líneas de dos conductores sin pérdidas, sin dispersión; TD no
múltiplo del paso se interpola linealmente (se mide que el error baja con h,
no se acota); el motor exacto, el OP y los demás análisis la rehúsan.
"""

from __future__ import annotations

import cmath
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_control as SC
from academic_core.domain.circuits.circuits import simulacion as S
from academic_core.domain.circuits.circuits import spice
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.sim_control import Control, SimulacionCancelada
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.mna.errors import InvalidCircuitError
from academic_core.domain.circuits.mna.problem import validate_line
from academic_core.domain.circuits.units import parse_quantity as q

TD = 5e-9
PWL = [(0.0, 0.0), (1e-9, 1.0), (12e-9, 1.0), (14e-9, -0.5)]


def _fuente(c, pwl=PWL):
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"},
                    {"wave": {"type": "pwl",
                              "points": [(D(repr(t)), q(f"{v} V")) for t, v in pwl]}}, {}))


def _u(ref, a, ra, b, rb, z0=50, td="5e-9"):
    return Component(ref, "Z", None, {"1": a, "2": ra, "3": b, "4": rb},
                     {"Z0": q(f"{z0} ohm"), "TD": q(f"{td} s")})


def linea(rg, rl, z0=50, td="5e-9", pwl=PWL):
    c = Circuit("linea")
    _fuente(c, pwl)
    c.add(Component("R1", "R", q(f"{rg} ohm"), {"1": "s", "2": "a"}))
    c.add(_u("Z1", "a", "0", "b", "0", z0, td))
    c.add(Component("R2", "R", q(f"{rl} ohm"), {"1": "b", "2": "0"}))
    return c


def vs(t, pwl=PWL):
    if t <= pwl[0][0]:
        return pwl[0][1]
    for (ta, va), (tb, vb) in zip(pwl, pwl[1:]):
        if t <= tb:
            return va + (vb - va) * (t - ta) / (tb - ta)
    return pwl[-1][1]


def rebotes(t, rg, rl, z0=50.0, td=TD):
    gl, gg = (rl - z0) / (rl + z0), (rg - z0) / (rg + z0)
    return (1 + gl) * z0 / (z0 + rg) * sum((gl * gg) ** k * vs(t - (2 * k + 1) * td)
                                           for k in range(60))


def _tran(c, tstop="6e-8", h="1e-10", **kw):
    return corre(c, Analisis("TRAN", {"mira": "b", "tstop": tstop, "h": h, **kw}))


@pytest.mark.parametrize("rg,rl", [(50, 50), (25, 100), (10, 1e6), (100, 1), (50, 1e6),
                                   (1, 10)])
def test_diagrama_de_rebotes(rg, rl):
    r = _tran(linea(rg, rl))
    assert r.medidas.get("motor", "rapido") == "rapido" or "rápido" in r.traza.pasos[1].motivo
    err = max(abs(float(y) - rebotes(float(t), rg, rl)) for t, y in r.puntos)
    assert err < 1e-12, err
    assert len(r.puntos) == 601


def _integra_b(c, h, **kw):
    from academic_core.domain.circuits.circuits.sim_transitorio import integra
    base = dict(tstop=D("6e-8"), metodo="TR", adaptativo=False, inicio="reposo", ic={},
                reltol=D("1e-3"), abstol=D("1e-12"), motor="rapido", h=D(h))
    r = integra(c, **{**base, **kw})
    return [float(t) for t in r["tiempos"]], [float(v) for v in r["nudos"]["b"]], r


def test_td_no_multiplo_del_paso_con_quiebros_retrasados():
    # los quiebros de la PWL retrasados k·TD son cortes: la historia tiene un
    # punto en cada uno y entre dos la onda es afín (interpolar es exacto)
    td = "4.33e-9"
    r = _tran(linea(25, 100, td=td))
    err = max(abs(float(y) - rebotes(float(t), 25, 100, td=float(td))) for t, y in r.puntos)
    assert err < 1e-12, err
    ts = {float(t) for t, _y in r.puntos}
    assert any(abs(t - (1e-9 + 4.33e-9)) < 1e-20 for t in ts)          # 1 ns + TD


def _seno(c, f):
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"},
                    {"wave": {"type": "sine", "vo": q("0 V"), "va": q("1 V"),
                              "freq": D(repr(f)), "td": D(0)}}, {}))


def test_onda_suave_interpola_con_error_de_segundo_orden():
    f, td = 1.3e8, 4.33e-9
    errs = []
    for h in ("1e-10", "5e-11"):
        c = Circuit("seno")
        _seno(c, f)
        c.add(Component("R1", "R", q("25 ohm"), {"1": "s", "2": "a"}))
        c.add(_u("Z1", "a", "0", "b", "0", td=repr(td)))
        c.add(Component("R2", "R", q("100 ohm"), {"1": "b", "2": "0"}))
        ts, ys, _r = _integra_b(c, h, tstop=D("4e-8"))
        gl, gg = 1 / 3, -1 / 3

        def ex(t):
            return (1 + gl) * 50 / 75 * sum(
                (gl * gg) ** k * (math.sin(2 * math.pi * f * (t - (2 * k + 1) * td))
                                  if t > (2 * k + 1) * td else 0.0) for k in range(30))
        errs.append(max(abs(y - ex(t)) for t, y in zip(ts, ys)))
    # h²: la mitad de paso, la cuarta parte del error
    assert 3.5 < errs[0] / errs[1] < 4.5 and errs[1] < 1e-3, errs


def test_carga_rc_con_fuente_adaptada_es_una_exponencial():
    c = Circuit("rc")
    _fuente(c, [(0.0, 0.0), (1e-10, 1.0)])
    c.add(Component("R1", "R", q("50 ohm"), {"1": "s", "2": "a"}))
    c.add(_u("Z1", "a", "0", "b", "0"))
    c.add(Component("R2", "R", q("200 ohm"), {"1": "b", "2": "0"}))
    c.add(Component("C1", "C", q("20 pF"), {"1": "b", "2": "0"}))
    r = _tran(c, tstop="3e-8", h="1e-11")
    # Thévenin visto por la carga: 2·(v_s/2) = v_s(t − TD) tras Z0 = 50 Ω
    rp = 50 * 200 / 250
    tau = rp * 20e-12

    def exacta(t):
        # rampa de 0,1 ns: convolución de la rampa con la exponencial (cerrada)
        g = 200 / 250
        x = t - TD
        if x <= 0:
            return 0.0
        tr = 1e-10

        def rampa(x):
            return (x - tau * (1 - math.exp(-x / tau))) / tr
        return g * (rampa(x) - (rampa(x - tr) if x > tr else 0.0))
    err = max(abs(float(y) - exacta(float(t))) for t, y in r.puntos)
    assert err < 2e-4, err


def test_dos_lineas_en_serie_igual_que_una():
    c = Circuit("dos")
    _fuente(c)
    c.add(Component("R1", "R", q("25 ohm"), {"1": "s", "2": "a"}))
    c.add(_u("Z1", "a", "0", "m", "0", td="2e-9"))
    c.add(_u("Z2", "m", "0", "b", "0", td="3e-9"))
    c.add(Component("R2", "R", q("100 ohm"), {"1": "b", "2": "0"}))
    a, b = _tran(c), _tran(linea(25, 100))
    assert max(abs(float(y1) - float(y2)) for (_t, y1), (_u2, y2) in zip(a.puntos, b.puntos)) \
        < 1e-12


@pytest.mark.parametrize("td", ["5e-9", "4.33e-9"])
def test_mas_trozos_no_cambian_nada(td):
    # cortes de `checkpoints` fuera de los quiebros: la historia pasa de un trozo a
    # otro y el resultado sigue en el oráculo. Desde el 2026-12-02 los cortes de
    # control caen en la rejilla del paso fijo, así que no añaden instantes nuevos
    # (con TD = 5 ns la rejilla es la misma; con 4,33 ns los quiebros retrasados sí)
    c = linea(25, 100, td=td)
    t1, y1, r1 = _integra_b(c, "1e-10", checkpoints=1)
    t7, y7, r7 = _integra_b(c, "1e-10", checkpoints=7)
    assert len(r7["limites"]) > len(r1["limites"])
    assert all((x / D("1e-10")) == (x / D("1e-10")).to_integral_value()
               for x in set(r7["limites"]) - set(r1["limites"]))
    for ts, ys in ((t1, y1), (t7, y7)):
        assert max(abs(y - rebotes(t, 25, 100, td=float(td))) for t, y in zip(ts, ys)) < 1e-12


@pytest.mark.parametrize("corte", [2, 9])
def test_cortado_y_reanudado_igual_que_entero(corte):
    a = Analisis("TRAN", {"mira": "b", "tstop": "6e-8", "h": "1e-10"})
    entero = corre(linea(25, 100), a)
    vistos, ctl = [], Control()

    def progreso(e, h, n):
        if e.startswith("TRAN: trozo"):
            vistos.append(h)
            if len(vistos) == corte:
                ctl.cancelar.set()
    ctl.progreso = progreso
    with pytest.raises(SimulacionCancelada):
        corre(linea(25, 100), a, control=ctl)
    est = next(iter(ctl.reanudacion.values()))
    assert isinstance(est, SC.EstadoTran) and "Z1" in est.ics      # la historia viaja
    otra = corre(linea(25, 100), a, control=Control(reanudacion=dict(ctl.reanudacion)))
    assert otra.puntos == entero.puntos and otra.digest == entero.digest


# ------------------------------------------------------------------- AC ----

def _ac_circ(rg, rl, z0=50, td="5e-9", ret="0"):
    c = Circuit("ac")
    c.add(Component("V1", "V", q("1 V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q(f"{rg} ohm"), {"1": "s", "2": "a"}))
    c.add(_u("Z1", "a", "0", "b", ret, z0, td))
    c.add(Component("R2", "R", q(f"{rl} ohm"), {"1": "b", "2": ret}))
    if ret != "0":
        c.add(Component("R3", "R", q("1 kohm"), {"1": ret, "2": "0"}))
    return c


def abcd(z0, th):
    return ((math.cos(th), 1j * z0 * math.sin(th)), (1j * math.sin(th) / z0, math.cos(th)))


def _por(m1, m2):
    (a, b), (c, d) = m1
    (e, f), (g, h) = m2
    return ((a * e + b * g, a * f + b * h), (c * e + d * g, c * f + d * h))


def h_abcd(m, rg, rl):
    """V(b)/V(s) con R_g delante y R_L detrás de la red ABCD `m`."""
    (a, b), (c, d) = m
    v2 = 1.0
    i2 = v2 / rl
    v1, i1 = a * v2 + b * i2, c * v2 + d * i2
    return v2 / (v1 + rg * i1)


AC = {"f1": 1e6, "f2": 1e9, "n": 41, "fuente": "V1", "entrada": "s", "salida": "b"}


@pytest.mark.parametrize("rg,rl,z0", [(25, 100, 50), (50, 50, 50), (10, 1e5, 75), (75, 3, 50)])
def test_ac_igual_que_la_abcd_y_que_zin(rg, rl, z0):
    r = corre(_ac_circ(rg, rl, z0), Analisis("AC", AC))
    for f, m in r.puntos:
        th = 2 * math.pi * float(f) * TD
        h = h_abcd(abcd(z0, th), rg, rl)
        assert abs(float(m) - 20 * math.log10(abs(h))) < 1e-9
        # Zin por la fórmula de la línea cargada: V(a)/V(s) = Zin/(Zin + R_g)
        t = math.tan(th)
        zin = z0 * (rl + 1j * z0 * t) / (z0 + 1j * rl * t)
        va = zin / (zin + rg)
        assert abs(va - h * (math.cos(th) + 1j * z0 / rl * math.sin(th))) < 1e-9
    fases = dict(r.medidas["fase"])
    f0 = r.puntos[7][0]
    th = 2 * math.pi * float(f0) * TD
    assert abs(float(fases[f0]) - math.degrees(cmath.phase(h_abcd(abcd(z0, th), rg, rl)))) < 1e-7
    assert r.segundo == "residuo en el sistema del motor de CA (f media)"


def test_ac_cascada_de_dos_lineas_es_el_producto_de_abcd():
    c = Circuit("casc")
    c.add(Component("V1", "V", q("1 V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q("30 ohm"), {"1": "s", "2": "a"}))
    c.add(_u("Z1", "a", "0", "m", "0", 50, "2e-9"))
    c.add(_u("Z2", "m", "0", "b", "0", 90, "3.7e-9"))
    c.add(Component("R2", "R", q("120 ohm"), {"1": "b", "2": "0"}))
    r = corre(c, Analisis("AC", AC))
    for f, m in r.puntos:
        w = 2 * math.pi * float(f)
        h = h_abcd(_por(abcd(50, w * 2e-9), abcd(90, w * 3.7e-9)), 30, 120)
        assert abs(float(m) - 20 * math.log10(abs(h))) < 1e-9


def test_cuarto_de_onda_adapta():
    # Z0 = √(50·200) = 100 Ω a f0 = 1/(4·TD): toda la potencia llega a la carga
    f0 = 1 / (4 * TD)
    c = _ac_circ(50, 200, z0=100)
    r = corre(c, Analisis("AC", {**AC, "f1": f0, "f2": f0, "n": 1}))
    ((_f, m),) = r.puntos
    # adaptado: P_L = |V_s|²/(4·R_g), así que |V_L| = √(R_L·|V_s|²/(4·R_g)) = 1 V
    vl = math.sqrt(200 / (4 * 50))
    assert abs(10 ** (float(m) / 20) - vl) < 1e-9


def test_equivalente_pi_contra_la_abcd():
    f = D("37e6")
    pi = S.equivalente_pi(_ac_circ(25, 100), f)
    assert not any(c.type == "Z" for c in pi.components)
    from academic_core.domain.circuits.ac.response import (
        Endpoint, ResponseDefinition, frequency_response,
    )
    from academic_core.domain.circuits.circuits.sim_ac import _a_decimal_complex
    d = ResponseDefinition("transfer", (Endpoint("voltage", "s", "0"),
                                        Endpoint("voltage", "b", "0"), "V1"))
    (p,) = frequency_response(pi, d, [S._f_hz(f)]).points
    z = _a_decimal_complex(p.value.value)
    h = h_abcd(abcd(50, 2 * math.pi * float(f) * TD), 25, 100)
    assert abs(complex(float(z.re), float(z.im)) - h) < 1e-12


def test_equivalente_pi_rehusa_retornos_distintos_y_theta_degenerado():
    with pytest.raises(EntradaInvalida, match="retornos"):
        S.equivalente_pi(_ac_circ(25, 100, ret="r"), D("37e6"))
    with pytest.raises(EntradaInvalida, match="degenera"):
        S.equivalente_pi(_ac_circ(25, 100), D(1) / (2 * D(TD)))       # θ = π


def test_ac_con_retornos_distintos_ya_se_contrasta():
    """2026-12-02: antes fallaba cerrado (el π es de tres terminales); ahora el
    segundo camino es el residuo en `ac.problem`, que tiene la línea entera."""
    r = corre(_ac_circ(25, 100, ret="r"), Analisis("AC", AC))
    assert r.segundo == "residuo en el sistema del motor de CA (f media)"
    assert r.medidas["residuo_contraste"] <= S.RESIDUO_AC_RAPIDO


def test_ac_en_theta_k_pi_ya_se_contrasta():
    # todas las frecuencias en θ = kπ, donde el π degeneraba (antes fallaba cerrado)
    fs = [D(k) / (2 * D(TD)) for k in (1, 2)]
    r = corre(_ac_circ(25, 100), Analisis("AC", {**AC, "f1": fs[0], "f2": fs[1], "n": 2}))
    assert r.medidas["residuo_contraste"] <= S.RESIDUO_AC_RAPIDO


# ------------------------------------------------- validación y rehúsos ----

@pytest.mark.parametrize("params,error", [
    ({"Z0": q("50 ohm")}, "missing line parameter TD"),
    ({"TD": q("1 ns")}, "missing line parameter Z0"),
    ({"Z0": q("-50 ohm"), "TD": q("1 ns")}, "finite and > 0"),
    ({"Z0": q("50 ohm"), "TD": q("0 s")}, "finite and > 0"),
    ({"Z0": q("50 V"), "TD": q("1 ns")}, "wrong dimension"),
    ({"Z0": q("50 ohm"), "TD": q("1 ns"), "F": q("1 MHz")}, "TD or NL/F"),
    ({"Z0": q("50 ohm"), "TD": q("1 ns"), "X": q("1 MHz")}, "unknown line parameters"),
])
def test_parametros_de_la_linea(params, error):
    c = Component("Z1", "Z", None, {"1": "a", "2": "0", "3": "b", "4": "0"}, params)
    with pytest.raises(Exception, match=error):
        validate_line(c)


def test_con_valor_se_rehusa():
    c = Component("Z1", "Z", q("50 ohm"), {"1": "a", "2": "0", "3": "b", "4": "0"},
                  {"Z0": q("50 ohm"), "TD": q("1 ns")})
    with pytest.raises(InvalidCircuitError, match="no value"):
        validate_line(c)


def test_op_usa_la_linea_en_continua():
    """2026-12-02: antes OP, DC, MC, WORST y PARAM rehusaban la línea; ahora es su
    equivalente en continua (las pruebas de cada uno, en
    `test_circuits_ci6_linea_exacta.py`)."""
    r = corre(linea(25, 100), Analisis("OP"))
    assert any("en continua" in p.regla for p in r.traza.pasos)


def test_motor_exacto_y_bdf2_la_simulan():
    """2026-12-02: antes solo el motor rápido; ahora el exacto por Branin."""
    rapido = _tran(linea(25, 100))
    exacto = _tran(linea(25, 100), motor="exacto")
    assert exacto.medidas["motor"] == "exacto" and rapido.medidas["motor"] == "rapido"
    assert max(abs(float(a[1]) - float(b[1]))
               for a, b in zip(exacto.puntos, rapido.puntos)) < 1e-12
    gear = _tran(linea(25, 100), metodo="BDF2")
    assert gear.medidas["motor"] == "exacto"


def test_el_mna_de_los_motores_exactos_la_rehusa():
    from academic_core.domain.circuits.mna.errors import UnsupportedElementError
    from academic_core.domain.circuits.mna.problem import build_mna_problem
    with pytest.raises(UnsupportedElementError, match="'Z'"):
        build_mna_problem(_ac_circ(25, 100))
    # con la opción (solo el motor rápido), en continua es el transformador n = 1
    p = build_mna_problem(_ac_circ(25, 100), allow_lines=True)
    assert {"Z1:1", "Z1:2"} <= set(p.vsource_index)


def test_en_continua_es_un_hilo():
    from academic_core.domain.circuits.mna import rapido as R
    sis = R.ensambla(_ac_circ(25, 100))
    x = R.op(sis)
    assert abs(sis.tension(x, "b") - 100 / 125) < 1e-15
    assert abs(sis.tension(x, "a") - sis.tension(x, "b")) < 1e-15


# ------------------------------------------------------------- SPICE ----

def test_spice_ida_y_vuelta():
    texto, avisos = spice.genera_spice_informe(_ac_circ(25, 100))
    assert "TZ1 a 0 b 0 Z0=50 TD=0.000000005" in texto or "TZ1 a 0 b 0 Z0=50 TD=" in texto
    c2, inf = spice.parse_spice(texto)
    (u,) = [c for c in c2.components if c.type == "Z"]
    assert u.ref == "Z1" and u.pins == {"1": "a", "2": "0", "3": "b", "4": "0"}
    assert validate_line(u) == (D(50), D("5E-9"))
    assert any("línea ideal" in a for a in inf.avisos)


@pytest.mark.parametrize("linea_t", ["T1 a 0 b 0 Z0=50 TD=1n NL=0.25", "T1 a 0 b 0 TD=1n",
                                     "T1 a 0 b", "T1 a 0 b 0 Z0=50 NL=0.25"])
def test_spice_rehusa_otras_formas_de_t(linea_t):
    c, inf = spice.parse_spice(f"* t\nV1 a 0 1\n{linea_t}\nR1 b 0 50\n.end\n")
    assert not any(x.type == "Z" for x in c.components)
    assert inf.ignoradas and inf.ignoradas[0][0] == linea_t


def test_spice_t_con_espacios_y_minusculas():
    c, _inf = spice.parse_spice("* t\nV1 a 0 1\nT5 a 0 b 0 z0 = 75 td = 2.5n\nR1 b 0 50\n.end\n")
    (u,) = [x for x in c.components if x.type == "Z"]
    assert validate_line(u) == (D(75), D("2.5E-9"))


def test_simbolo_y_paleta():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from academic_core.ui import schematic as UI
    assert "Z" in UI.SHORT and any("Z" in g for _n, g in UI.GROUPS)
    assert not UI.symbol_icon("Z", QColor("black")).isNull()


def test_el_contraste_detecta_un_motor_rapido_que_se_equivoca(monkeypatch):
    from academic_core.domain.circuits.mna import rapido as R
    real = R.matriz_ac

    def otra_z0(sis, f):
        mal = [(*ln[:7], ln[7] * 51 / 50, ln[8]) for ln in sis.lineas]
        import dataclasses
        return real(dataclasses.replace(sis, lineas=mal), f)
    monkeypatch.setattr(R, "matriz_ac", otra_z0)
    with pytest.raises(InvarianteRota, match="no resuelve el sistema"):
        corre(_ac_circ(25, 100), Analisis("AC", AC))


def test_trozo_mas_corto_que_el_paso_tras_el_corte():
    # dos quiebros a 0,03 ns: el trozo entre ellos da un paso de 0,03 ns y su
    # consulta a t − TD cae entre dos puntos de la rejilla, en la rampa que
    # llega a la carga: hace falta el punto anterior al corte en la historia
    pwl = [(0.0, 0.0), (1e-9, 1.0), (10.5e-9, 1.0), (10.53e-9, 1.0)]
    r = _tran(linea(25, 100, pwl=pwl), tstop="3e-8")
    ts = [float(t) for t, _y in r.puntos]
    assert any(abs(t - 10.53e-9) < 1e-18 for t in ts)
    err = max(abs(float(y) - _rebotes_pwl(float(t), pwl)) for t, y in r.puntos)
    assert err < 1e-12, err


def _rebotes_pwl(t, pwl, rg=25, rl=100, z0=50.0, td=TD):
    gl, gg = (rl - z0) / (rl + z0), (rg - z0) / (rg + z0)
    return (1 + gl) * z0 / (z0 + rg) * sum((gl * gg) ** k * vs(t - (2 * k + 1) * td, pwl)
                                           for k in range(60))


def test_cascada_con_td_no_multiplos_del_paso():
    # 2,17 + 2,83 = 5 ns: los quiebros retrasados por cada TD y por su suma
    c = Circuit("dos")
    _fuente(c)
    c.add(Component("R1", "R", q("25 ohm"), {"1": "s", "2": "a"}))
    c.add(_u("Z1", "a", "0", "m", "0", td="2.17e-9"))
    c.add(_u("Z2", "m", "0", "b", "0", td="2.83e-9"))
    c.add(Component("R2", "R", q("100 ohm"), {"1": "b", "2": "0"}))
    r = _tran(c)
    assert max(abs(float(y) - rebotes(float(t), 25, 100)) for t, y in r.puntos) < 1e-12


def test_paso_mayor_que_td_se_rehusa():
    from academic_core.domain.circuits.mna import rapido as R
    sis = R.ensambla(linea(25, 100, td="5e-11"))
    with pytest.raises(R.NoSoportado, match="> TD"):
        R.transitorio(sis, 1e-10, 10)
    # por `corre`, los quiebros retrasados cortan en trozos ≤ TD: no llega a pasar
    r = _tran(linea(25, 100, td="5e-11"), tstop="3e-9", h="1e-10")
    assert max(abs(float(y) - rebotes(float(t), 25, 100, td=5e-11)) for t, y in r.puntos) < 1e-12


# ------------------------------------------- versión del formato (§B.1) ----

def test_un_circuito_con_linea_es_engcircuit_7_y_sin_ella_sigue_en_6():
    from academic_core.domain.circuits.circuit import CircuitError
    con = _ac_circ(25, 100)
    assert con.to_netlist().splitlines()[0] == "* ac [engcircuit/7.0]"
    sin = Circuit("ac")
    for c in con.components:
        if c.type != "Z":
            sin.add(c)
    assert sin.to_netlist().splitlines()[0] == "* ac [engcircuit/6.0]"
    # el lector acepta las dos: ida y vuelta con los parámetros de la línea
    otra = Circuit.from_storage(con.to_storage(), "ac")
    assert otra.to_storage() == con.to_storage()
    (z,) = [c for c in otra.components if c.type == "Z"]
    assert validate_line(z) == (D(50), D("5E-9"))
    texto, _av = spice.genera_spice_informe(con)
    assert texto.splitlines()[0] == "* ac [engcircuit/7.0]"
    # la letra U ya no es la línea (se alineó con la especificación: Z)
    with pytest.raises(CircuitError):
        Component("U1", "U", None, {"1": "a", "2": "0", "3": "b", "4": "0"},
                  {"Z0": q("50 ohm"), "TD": q("1 ns")})
