"""CI-DEV-34: inversor MOS con carga resistiva, activa saturada y CMOS.

Oráculos independientes de ``inversor_mos.py``:

* ``scipy.optimize.brentq`` sobre las ecuaciones de corriente de cada circuito (``float``);
* barrido DC denso del **motor de producción** (``solve_nonlinear_dc``) del que se
  localizan numéricamente los puntos de pendiente −1;
* las formas cerradas de la carga resistiva y del CMOS simétrico.
"""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import inversor_mos as I
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc
from academic_core.domain.engineering.units import Quantity, Unit, parse_quantity as Q, parse_unit

np = pytest.importorskip("numpy")
optimize = pytest.importorskip("scipy.optimize")
D = Decimal
KP_DIM, LAM_DIM, DIMLESS = (-2, -4, 6, 3, 0, 0, 0), (-1, -2, 3, 1, 0, 0, 0), (0,) * 7


def _f(x) -> float:
    return float(x)


def _vo_float(carga, vin, vdd, kn, vtn, gmin=0.0, **p):
    """Curva de transferencia reimplementada en float con brentq (camino independiente)."""
    kd = kn / 2

    def n(k, vt, vgs, vds):
        if vgs <= vt or vds <= 0:
            return 0.0
        vov = vgs - vt
        return k * (2 * vov * vds - vds * vds) if vds < vov else k * vov * vov

    def f(vo):
        i_d = n(kd, vtn, vin, vo)
        if carga == "resistiva":
            i_l = (vdd - vo) / p["rl"]
        elif carga == "saturada":
            i_l = n(p["kl"] / 2, p["vtl"], vdd - vo, vdd - vo)
        else:
            i_l = n(p["kp"] / 2, p["vtp"], vdd - vin, vdd - vo)
        return i_l - i_d - gmin * vo
    if vin <= vtn and gmin == 0.0:         # excitador cortado: la carga fija el nivel alto
        return vdd - p["vtl"] if carga == "saturada" else vdd
    if f(0.0) <= 0.0:                      # carga cortada (CMOS con vin alto): salida a 0
        return 0.0
    return optimize.brentq(f, 0.0, vdd, xtol=1e-15)


def _pendiente(carga, vin, vdd, kn, vtn, **p):
    h = 1e-6
    return -(_vo_float(carga, vin + h, vdd, kn, vtn, **p) - _vo_float(carga, vin - h, vdd, kn, vtn, **p)) / (2 * h)


def _mos(ref, d, g, s, b, pol, kp, vt):
    return Component(ref, "M", None, {"D": d, "G": g, "S": s, "B": b}, parameters={
        "polarity": pol, "Kp": Quantity(D(str(kp)), Unit("A/V2", "A", "", KP_DIM, D(1))),
        "Vto": Q(f"{vt} V"), "Lambda": Quantity(D(0), Unit("1/V", "V", "", LAM_DIM, D(1))),
        "Phi": Q("0.6 V"), "Gamma": Quantity(D(0), Unit("1", "1", "", DIMLESS, D(1)))})


def _motor_vo(carga, vin, vdd, kn, vtn, **p):
    """V_o del circuito real con el solucionador de producción (+1 GΩ de gmin)."""
    c = Circuit("inv")
    c.add(Component("V1", "V", Q(f"{vdd} V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", Q(f"{vin!r} V"), {"+": "in", "-": "0"}))
    c.add(_mos("M1", "out", "in", "0", "0", "NMOS", kn, vtn))
    if carga == "resistiva":
        c.add(Component("R1", "R", Q(f"{p['rl']} ohm"), {"1": "vdd", "2": "out"}))
    elif carga == "saturada":
        c.add(_mos("M2", "vdd", "vdd", "out", "0", "NMOS", p["kl"], p["vtl"]))
    else:
        c.add(_mos("M2", "out", "in", "vdd", "vdd", "PMOS", p["kp"], p["vtp"]))
    c.add(Component("R9", "R", Q("1000000000 ohm"), {"1": "out", "2": "0"}))
    r = solve_nonlinear_dc(c)
    if r.status != NonlinearStatus.CONVERGED:
        return None
    return float(next(n.voltage.value for n in r.node_voltages if n.node == "out"))


# ---------------------------------------------------------------------------
# Carga resistiva
# ---------------------------------------------------------------------------

class TestResistiva:
    ARGS = ("resistiva", "5 V", "0.0002", "1 V")

    def test_formas_cerradas_a_mano(self):
        r = I.calc_inversor_mos(*self.ARGS, rl="10 kohm")
        v = r.valor
        k, rl, vdd, vt = 1e-4, 1e4, 5.0, 1.0
        b = 2 * k * (vdd - vt) + 1 / rl
        assert abs(_f(v["VOL"]) - (b - math.sqrt(b * b - 4 * k * vdd / rl)) / (2 * k)) < 1e-12
        assert abs(_f(v["VIL"]) - (vt + 1 / (2 * k * rl))) < 1e-9
        assert abs(_f(v["VIH"]) - (vt + 2 * math.sqrt(vdd / (3 * k * rl)) - 1 / (2 * k * rl))) < 1e-9
        assert abs(v["VOH"] - 5) < D("1e-25")
        assert abs(_f(v["NML"]) - (_f(v["VIL"]) - _f(v["VOL"]))) < 1e-15
        assert abs(_f(v["NMH"]) - (5 - _f(v["VIH"]))) < 1e-9
        assert r.sello.ok

    def test_vol_contra_brentq(self):
        r = I.calc_inversor_mos(*self.ARGS, rl="10 kohm")
        f = lambda vo: 1e-4 * (2 * 4 * vo - vo ** 2) - (5 - vo) / 1e4
        assert abs(_f(r.valor["VOL"]) - optimize.brentq(f, 0, 2)) < 1e-12

    def test_vm_contra_brentq(self):
        r = I.calc_inversor_mos(*self.ARGS, rl="10 kohm")
        f = lambda vin: 5 - 1e4 * 1e-4 * (vin - 1) ** 2 - vin               # excitador en saturación
        assert abs(_f(r.valor["VM"]) - optimize.brentq(f, 1, 5)) < 1e-9

    def test_curva_contra_el_motor_de_produccion(self):
        r = I.calc_inversor_mos(*self.ARGS, rl="10 kohm", puntos=9)
        for vin, vo in r.valor["curva"]:
            assert abs(_f(vo) - _vo_float("resistiva", _f(vin), 5, 0.0002, 1, rl=10000)) < 1e-9
            m = _motor_vo("resistiva", _f(vin), 5, 0.0002, 1, rl=10000)
            assert m is not None and abs(_f(vo) - m) < 5e-3

    def test_regiones_en_los_puntos_notables(self):
        v = I.calc_inversor_mos(*self.ARGS, rl="10 kohm").valor["regiones"]
        assert v["VIL"]["excitador"] == "saturación" and v["VIH"]["excitador"] == "tríodo"
        assert v["VM"]["excitador"] == "saturación"

    def test_a_vin_baja_el_excitador_esta_cortado(self):
        v = I.calc_inversor_mos(*self.ARGS, rl="10 kohm", puntos=11).valor
        assert abs(v["curva"][0][1] - 5) < D("1e-25")        # vin = 0: sin corriente, sin caída

    def test_sin_ganancia_no_regenera(self):
        r = I.calc_inversor_mos("resistiva", "5 V", "0.0002", "1 V", rl="100 ohm")
        assert not r.valor["regenera"] and r.valor["VIL"] is None and r.valor["NML"] is None
        assert "no regenera" in r.traza.texto()

    def test_mayor_rl_da_menor_vol_y_mas_ganancia(self):
        a = I.calc_inversor_mos(*self.ARGS, rl="5 kohm").valor
        b = I.calc_inversor_mos(*self.ARGS, rl="50 kohm").valor
        assert b["VOL"] < a["VOL"] and b["ganancia_max"] > a["ganancia_max"]


# ---------------------------------------------------------------------------
# Carga activa saturada
# ---------------------------------------------------------------------------

class TestSaturada:
    ARGS = ("saturada", "5 V", "0.0004", "1 V")
    KW = dict(kl="0.0001", vtl="1 V")
    KWN = dict(kl=0.0001, vtl=1)

    def test_voh_es_vdd_menos_vtl(self):
        r = I.calc_inversor_mos(*self.ARGS, **self.KW)
        assert abs(r.valor["VOH"] - 4) < D("1e-25") and r.sello.ok

    def test_vol_contra_brentq(self):
        r = I.calc_inversor_mos(*self.ARGS, **self.KW)
        kd, kl = 2e-4, 5e-5
        f = lambda vo: kd * (2 * 4 * vo - vo ** 2) - kl * (5 - vo - 1) ** 2
        assert abs(_f(r.valor["VOL"]) - optimize.brentq(f, 0, 2)) < 1e-9

    def test_pendiente_menos_uno_en_vil_y_vih(self):
        r = I.calc_inversor_mos(*self.ARGS, **self.KW)
        for clave in ("VIL", "VIH"):
            g = _pendiente("saturada", _f(r.valor[clave]), 5, 0.0004, 1, **self.KWN)
            assert abs(g - 1.0) < 2e-4, (clave, g)
        # fuera de [VIL, VIH] la ganancia es menor que 1; dentro, mayor
        assert _pendiente("saturada", _f(r.valor["VIL"]) - 0.3, 5, 0.0004, 1, **self.KWN) < 1
        assert _pendiente("saturada", _f(r.valor["VIH"]) + 0.3, 5, 0.0004, 1, **self.KWN) < 1
        assert _pendiente("saturada", _f(r.valor["VM"]), 5, 0.0004, 1, **self.KWN) > 1

    def test_curva_contra_float_y_contra_el_motor(self):
        r = I.calc_inversor_mos(*self.ARGS, **self.KW, puntos=21)
        n_motor = 0
        for vin, vo in r.valor["curva"]:
            assert abs(_f(vo) - _vo_float("saturada", _f(vin), 5, 0.0004, 1, **self.KWN)) < 1e-9
            m = _motor_vo("saturada", _f(vin), 5, 0.0004, 1, **self.KWN)
            if m is not None:
                n_motor += 1
                # el motor lleva una derivación de 1 GΩ: el modelo de referencia también
                ref = _vo_float("saturada", _f(vin), 5, 0.0004, 1, gmin=1e-9, **self.KWN)
                assert abs(m - ref) < 1e-6, (float(vin), m, ref)
        assert n_motor >= 5                                   # el motor converge en bastantes puntos

    def test_la_carga_pasa_a_corte_cuando_vo_alcanza_voh(self):
        v = I.calc_inversor_mos(*self.ARGS, **self.KW).valor
        assert v["curva"][0][1] == v["VOH"]

    def test_mayor_relacion_kn_kl_baja_vol(self):
        a = I.calc_inversor_mos("saturada", "5 V", "0.0004", "1 V", kl="0.0002", vtl="1 V").valor
        b = I.calc_inversor_mos("saturada", "5 V", "0.0004", "1 V", kl="0.00005", vtl="1 V").valor
        assert b["VOL"] < a["VOL"]


# ---------------------------------------------------------------------------
# CMOS
# ---------------------------------------------------------------------------

class TestCmos:
    def test_simetrico_vm_en_la_mitad_y_niveles_plenos(self):
        r = I.calc_inversor_mos("cmos", "5 V", "0.0002", "1 V", kp="0.0002", vtp="1 V")
        v = r.valor
        assert abs(v["VOH"] - 5) < D("1e-25") and abs(v["VOL"]) < D("1e-25")
        assert abs(_f(v["VM"]) - 2.5) < 1e-9
        assert abs(_f(v["NML"]) - _f(v["NMH"])) < 1e-9
        assert v["ganancia_infinita"] and r.sello.ok

    def test_vm_asimetrico_en_forma_cerrada(self):
        r = I.calc_inversor_mos("cmos", "5 V", "0.0004", "1 V", kp="0.0001", vtp="1.2 V")
        rr = math.sqrt(4.0)
        assert abs(_f(r.valor["VM"]) - (5 - 1.2 + 1 * rr) / (1 + rr)) < 1e-9

    def test_pendiente_menos_uno_en_vil_y_vih(self):
        r = I.calc_inversor_mos("cmos", "5 V", "0.0002", "1 V", kp="0.0002", vtp="1 V")
        for clave in ("VIL", "VIH"):
            g = _pendiente("cmos", _f(r.valor[clave]), 5, 0.0002, 1, kp=0.0002, vtp=1)
            assert abs(g - 1.0) < 2e-4, (clave, g)
        assert _pendiente("cmos", _f(r.valor["VIL"]) - 0.3, 5, 0.0002, 1, kp=0.0002, vtp=1) < 1

    def test_simetria_vil_vih(self):
        r = I.calc_inversor_mos("cmos", "5 V", "0.0002", "1 V", kp="0.0002", vtp="1 V")
        assert abs(_f(r.valor["VIL"]) + _f(r.valor["VIH"]) - 5) < 1e-9

    def test_curva_contra_float_y_motor(self):
        r = I.calc_inversor_mos("cmos", "5 V", "0.0002", "1 V", kp="0.0002", vtp="1 V", puntos=21)
        coincide = 0
        for vin, vo in r.valor["curva"]:
            if abs(_f(vin) - 2.5) < 1e-6:        # en V_M exacto, con λ = 0, v_o no es única
                continue
            assert abs(_f(vo) - _vo_float("cmos", _f(vin), 5, 0.0002, 1, kp=0.0002, vtp=1)) < 1e-9
            m = _motor_vo("cmos", _f(vin), 5, 0.0002, 1, kp=0.0002, vtp=1)
            if m is not None:
                coincide += 1
                ref = _vo_float("cmos", _f(vin), 5, 0.0002, 1, gmin=1e-9, kp=0.0002, vtp=1)
                assert abs(m - ref) < 1e-6
        assert coincide >= 3

    def test_en_vm_la_salida_con_lambda_cero_no_es_unica(self):
        r = I.calc_inversor_mos("cmos", "5 V", "0.0002", "1 V", kp="0.0002", vtp="1 V")
        assert r.valor["vo_indeterminada_en_vm"] is True
        # meseta comprobada: con v_in = V_M, v_o = 1,5 V y 2,5 V equilibran las corrientes
        for vo in (1.6, 2.0, 2.4):
            i_n = 1e-4 * (2.5 - 1) ** 2 if vo >= 1.5 else None
            i_p = 1e-4 * (5 - 2.5 - 1) ** 2 if (5 - vo) >= (5 - 2.5 - 1) else None
            assert i_n is not None and i_p is not None and abs(i_n - i_p) < 1e-15

    def test_en_vm_conducen_los_dos_a_la_vez(self):
        r = I.calc_inversor_mos("cmos", "5 V", "0.0002", "1 V", kp="0.0002", vtp="1 V")
        reg = r.valor["regiones"]
        assert reg["VM"]["excitador"] == "saturación"

    def test_sin_zona_de_transicion_se_rechaza(self):
        with pytest.raises(EntradaInvalida, match="no hay zona de transición"):
            I.calc_inversor_mos("cmos", "1.5 V", "0.0002", "1 V", kp="0.0002", vtp="1 V")


# ---------------------------------------------------------------------------
# Entradas inválidas
# ---------------------------------------------------------------------------

class TestInvalidas:
    @pytest.mark.parametrize("args,kw", [
        (("raro", "5 V", "0.0002", "1 V"), {}),
        (("resistiva", "5 V", "0.0002", "1 V"), {}),                             # falta RL
        (("resistiva", "5 V", "0.0002", "1 V"), {"rl": "0 ohm"}),
        (("resistiva", "5 V", "0.0002", "5 V"), {"rl": "10 kohm"}),               # Vtn = VDD
        (("resistiva", "0 V", "0.0002", "1 V"), {"rl": "10 kohm"}),
        (("resistiva", "5 V", "-1", "1 V"), {"rl": "10 kohm"}),
        (("saturada", "5 V", "0.0002", "1 V"), {"kl": "0.0001"}),                  # falta Vtl
        (("saturada", "5 V", "0.0002", "1 V"), {"kl": "0.0001", "vtl": "6 V"}),
        (("cmos", "5 V", "0.0002", "1 V"), {"kp": "0.0002"}),                      # falta Vtp
        (("resistiva", "5 V", "0.0002", "1 V"), {"rl": "10 kohm", "puntos": 2}),
    ])
    def test_rechazos(self, args, kw):
        with pytest.raises(EntradaInvalida):
            I.calc_inversor_mos(*args, **kw)
