"""CI-DEV-03, 05, 06, 09, 11 y 29: física de semiconductores en circuito.

Oráculos independientes de ``semiconductores.py``: constantes de ``scipy.constants``,
fórmulas en ``float`` escritas en este fichero, ``scipy.integrate.quad`` para el exceso
de carga, ``numpy.polyfit``/``numpy.linalg.solve`` para la regresión y el sistema lineal.
El dominio no usa ``float``; estos tests sí, a propósito.
"""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits import semiconductores as S
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida

np = pytest.importorskip("numpy")
constants = pytest.importorskip("scipy.constants")
integrate = pytest.importorskip("scipy.integrate")
D = Decimal
Q_E, K_B = constants.e, constants.k


def _f(x) -> float:
    return float(x)


def _close(a, b, rel=1e-12) -> bool:
    return abs(a - b) <= rel * max(1.0, abs(a), abs(b))


# ---------------------------------------------------------------------------
# CI-DEV-03
# ---------------------------------------------------------------------------

class TestArrastreDifusion:
    ARGS = ("1350 cm2/Vs", "480 cm2/Vs", "300 K", "1e16 cm-3", "2e4 cm-3", "10 V/cm", "1e18 cm-4")

    def test_einstein_y_corriente_contra_float(self):
        r = S.calc_arrastre_difusion(*self.ARGS)
        vt = K_B * 300 / Q_E
        dn, dp = 0.135 * vt, 0.048 * vt                                  # m²/s
        j = Q_E * (1e22 * 0.135 * 1000 + dn * 1e26) + Q_E * (2e10 * 0.048 * 1000 - dp * 0)
        assert _close(_f(r.valor["V_T"]), vt)
        assert _close(_f(r.valor["Dn"]), dn)
        assert _close(_f(r.valor["J"]), j, 1e-12)
        assert _close(_f(r.valor["J_A_cm2"]) * 1e4, _f(r.valor["J"]))
        assert r.sello.ok

    def test_dn_vale_unas_35_cm2_por_s_a_300_k(self):
        r = S.calc_arrastre_difusion(*self.ARGS)
        assert 34 < _f(r.valor["Dn"]) * 1e4 < 36                         # cm²/s, libro de texto

    def test_la_trampa_de_unidades(self):
        a = S.calc_arrastre_difusion("1350 cm2/Vs", "480 cm2/Vs", "300 K", "1e16 cm-3",
                                     "0 cm-3", "10 V/cm", "0 cm-4")
        b = S.calc_arrastre_difusion("0.135 m2/Vs", "0.048 m2/Vs", "300 K", "1e22 m-3",
                                     "0 m-3", "1000 V/m", "0 m-4")
        assert a.valor["J"] == b.valor["J"] and a.valor["Dn"] == b.valor["Dn"]
        mal = S.calc_arrastre_difusion("1350 m2/Vs", "480 cm2/Vs", "300 K", "1e22 m-3",
                                       "0 m-3", "1000 V/m", "0 m-4")
        assert _close(_f(mal.valor["Jn"]) / _f(a.valor["Jn"]), 1e4)       # el error de 10⁴

    def test_campo_de_equilibrio_anula_la_corriente_de_electrones(self):
        r = S.calc_arrastre_difusion(*self.ARGS)
        e_eq = r.valor["E_equilibrio_n"]
        vt = K_B * 300 / Q_E
        assert _close(_f(e_eq), -vt * 1e26 / 1e22)                       # −V_T·(dn/dx)/n
        again = S.calc_arrastre_difusion("1350 cm2/Vs", "480 cm2/Vs", "300 K", "1e16 cm-3",
                                         "0 cm-3", f"{e_eq * 1} V/m", "1e18 cm-4")
        assert abs(_f(again.valor["Jn"])) < 1e-9 * abs(_f(r.valor["Jn"]))

    def test_sin_gradiente_no_hay_campo_de_equilibrio(self):
        r = S.calc_arrastre_difusion("1350 cm2/Vs", "480 cm2/Vs", "300 K", "1e16 cm-3",
                                     "1e4 cm-3", "10 V/cm")
        assert r.valor["E_equilibrio_n"] is None

    @pytest.mark.parametrize("mal", [
        ("1350", "480 cm2/Vs", "300 K", "1e16 cm-3", "0 cm-3", "10 V/cm"),            # sin unidad
        ("1350 furlongs", "480 cm2/Vs", "300 K", "1e16 cm-3", "0 cm-3", "10 V/cm"),
        ("-5 cm2/Vs", "480 cm2/Vs", "300 K", "1e16 cm-3", "0 cm-3", "10 V/cm"),
        ("1350 cm2/Vs", "480 cm2/Vs", "0 K", "1e16 cm-3", "0 cm-3", "10 V/cm"),
        ("1350 cm2/Vs", "480 cm2/Vs", "300 K", "-1 cm-3", "0 cm-3", "10 V/cm"),
        (1350.0, "480 cm2/Vs", "300 K", "1e16 cm-3", "0 cm-3", "10 V/cm"),              # float
    ])
    def test_entradas_invalidas(self, mal):
        with pytest.raises(EntradaInvalida):
            S.calc_arrastre_difusion(*mal)

    def test_el_mensaje_de_unidad_avisa_del_factor_1e4(self):
        with pytest.raises(EntradaInvalida, match="10⁴"):
            S.calc_arrastre_difusion("1350 X", "480 cm2/Vs", "300 K", "1e16 cm-3", "0 cm-3", "10 V/cm")


# ---------------------------------------------------------------------------
# CI-DEV-05
# ---------------------------------------------------------------------------

class TestHall:
    def test_tipo_n_con_vh_negativa(self):
        r = S.calc_hall("1 mA", "0.1 T", "0.5 mm", "-3 mV", "0.05 ohm.m", "5 mm")
        rh = -3e-3 * 0.5e-3 / (1e-3 * 0.1)
        assert r.valor["tipo"].startswith("n")
        assert _close(_f(r.valor["R_H"]), rh)
        assert _close(_f(r.valor["concentracion"]), 1 / (Q_E * abs(rh)))
        assert _close(_f(r.valor["mu_H"]), abs(rh) / 0.05)
        assert r.sello.ok

    def test_tipo_p_con_vh_positiva(self):
        r = S.calc_hall("1 mA", "0.1 T", "0.5 mm", "3 mV")
        assert r.valor["tipo"].startswith("p") and r.valor["R_H"] > 0

    def test_invariancia_al_invertir_corriente_y_tension(self):
        a = S.calc_hall("1 mA", "0.1 T", "0.5 mm", "3 mV")
        b = S.calc_hall("-1 mA", "0.1 T", "0.5 mm", "-3 mV")
        c = S.calc_hall("1 mA", "-0.1 T", "0.5 mm", "-3 mV")
        assert a.valor["R_H"] == b.valor["R_H"] == c.valor["R_H"]
        assert a.valor["concentracion"] == b.valor["concentracion"]

    def test_la_tension_se_reconstruye(self):
        r = S.calc_hall("2 mA", "0.25 T", "0.2 mm", "-4 mV")
        assert _close(_f(r.valor["VH_reconstruida"]), -4e-3, 1e-12)

    @pytest.mark.parametrize("rho", ["0.05 ohm.m", "5 ohm.cm", "5 ohm*cm", "0.05 ohm m"])
    def test_resistividad_en_cm_o_en_m(self, rho):
        r = S.calc_hall("1 mA", "0.1 T", "0.5 mm", "3 mV", rho)
        esperado = (3e-3 * 0.5e-3 / (1e-3 * 0.1)) / 0.05
        assert _close(_f(r.valor["mu_H"]), esperado, 1e-10)

    def test_induccion_en_gauss(self):
        a = S.calc_hall("1 mA", "1000 G", "0.5 mm", "3 mV")
        b = S.calc_hall("1 mA", "0.1 T", "0.5 mm", "3 mV")
        assert a.valor["R_H"] == b.valor["R_H"]

    @pytest.mark.parametrize("args", [
        ("0 mA", "0.1 T", "0.5 mm", "3 mV"), ("1 mA", "0 T", "0.5 mm", "3 mV"),
        ("1 mA", "0.1 T", "0 mm", "3 mV"), ("1 mA", "0.1 T", "0.5 mm", "0 mV"),
        ("1 mA", "0.1 furlong", "0.5 mm", "3 mV"),
    ])
    def test_invalidas(self, args):
        with pytest.raises(EntradaInvalida):
            S.calc_hall(*args)

    def test_resistividad_no_positiva(self):
        with pytest.raises(EntradaInvalida):
            S.calc_hall("1 mA", "0.1 T", "0.5 mm", "3 mV", "-1 ohm.m")


# ---------------------------------------------------------------------------
# CI-DEV-06
# ---------------------------------------------------------------------------

class TestDifusionMinoritarios:
    def test_longitud_y_perfil_largo(self):
        r = S.calc_difusion_minoritarios("35 cm2/s", "1 us", "1e14 cm-3", ["0 um", "59.16 um"])
        L = math.sqrt(35e-4 * 1e-6)
        assert _close(_f(r.valor["L"]), L)
        assert _close(_f(r.valor["perfil"][0][1]), 1e20)
        assert _close(_f(r.valor["perfil"][1][1]), 1e20 * math.exp(-59.16e-6 / L))
        assert r.sello.ok

    def test_en_x_igual_a_l_cae_a_1_entre_e(self):
        L = math.sqrt(35e-4 * 1e-6)
        r = S.calc_difusion_minoritarios("35 cm2/s", "1 us", "1e14 cm-3", [f"{L} m"])
        assert _close(_f(r.valor["perfil"][0][1]), 1e20 / math.e, 1e-12)

    def test_carga_en_exceso_contra_quad(self):
        r = S.calc_difusion_minoritarios("35 cm2/s", "1 us", "1e14 cm-3", ["0 um"])
        L = math.sqrt(35e-4 * 1e-6)
        q, _ = integrate.quad(lambda x: 1e20 * math.exp(-x / L), 0, 60 * L)
        assert _close(_f(r.valor["carga_exceso"]), q, 1e-9)

    def test_diodo_corto_contra_quad_y_limites(self):
        L = math.sqrt(35e-4 * 1e-6)
        W = 20e-6
        r = S.calc_difusion_minoritarios("35 cm2/s", "1 us", "1e14 cm-3", ["0 um", "10 um"],
                                         "corto", "20 um")
        q, _ = integrate.quad(lambda x: 1e20 * math.sinh((W - x) / L) / math.sinh(W / L), 0, W)
        assert _close(_f(r.valor["carga_exceso"]), q, 1e-9)
        assert _close(_f(r.valor["perfil"][0][1]), 1e20)
        # W ≪ L: perfil lineal Δn0·(1 − x/W)
        c = S.calc_difusion_minoritarios("35 cm2/s", "1 us", "1e14 cm-3", ["5 um"], "corto", "10 um")
        w2 = 10e-6
        lineal = 1e20 * (1 - 5e-6 / w2)
        assert abs(_f(c.valor["perfil"][0][1]) - lineal) / lineal < 0.01
        # W ≫ L: coincide con el largo
        g = S.calc_difusion_minoritarios("35 cm2/s", "1 us", "1e14 cm-3", ["30 um"], "corto", "1000 um")
        lg = S.calc_difusion_minoritarios("35 cm2/s", "1 us", "1e14 cm-3", ["30 um"])
        assert _close(_f(g.valor["perfil"][0][1]), _f(lg.valor["perfil"][0][1]), 1e-9)

    def test_d_en_m2_y_en_cm2_dan_lo_mismo(self):
        a = S.calc_difusion_minoritarios("35 cm2/s", "1 us", "1e14 cm-3", ["10 um"])
        b = S.calc_difusion_minoritarios("0.0035 m2/s", "1 us", "1e20 m-3", ["10 um"])
        assert a.valor["L"] == b.valor["L"] and a.valor["perfil"] == b.valor["perfil"]

    @pytest.mark.parametrize("args", [
        ("0 cm2/s", "1 us", "1e14 cm-3", ["0 um"]), ("35 cm2/s", "0 s", "1e14 cm-3", ["0 um"]),
        ("35 cm2/s", "1 us", "-1 cm-3", ["0 um"]), ("35 cm2/s", "1 us", "1e14 cm-3", []),
        ("35 cm2/s", "1 us", "1e14 cm-3", ["-1 um"]),
        ("35 cm2/s", "1 us", "1e14 cm-3", ["0 um"], "medio"),
        ("35 cm2/s", "1 us", "1e14 cm-3", ["0 um"], "corto"),                       # sin W
        ("35 cm2/s", "1 us", "1e14 cm-3", ["30 um"], "corto", "20 um"),             # x > W
    ])
    def test_invalidas(self, args):
        with pytest.raises(EntradaInvalida):
            S.calc_difusion_minoritarios(*args)


# ---------------------------------------------------------------------------
# CI-DEV-09
# ---------------------------------------------------------------------------

def _tabla_cv(N, vbi, area, vr, eps_r=11.7, ruido=0.0, semilla=1):
    eps = eps_r * 8.8541878128e-12
    estado = semilla
    out = []
    for v in vr:
        c = area * math.sqrt(Q_E * eps * N / (2 * (vbi + v)))
        estado = (1103515245 * estado + 12345) % 2 ** 31
        c *= 1 + ruido * ((estado / 2 ** 31) - 0.5) * 2
        out.append((f"{v} V", f"{c!r} F"))
    return out


class TestCvDopaje:
    AREA, N, VBI = 1e-6, 1e22, 0.7

    def test_recupera_n_y_vbi(self):
        tabla = _tabla_cv(self.N, self.VBI, self.AREA, (0, 1, 2, 4, 6, 8))
        r = S.calc_cv_dopaje(tabla, "1e-6 m2")
        assert _close(_f(r.valor["N"]), self.N, 1e-9)
        assert _close(_f(r.valor["Vbi"]), self.VBI, 1e-9)
        assert r.valor["uniforme"] and r.sello.ok

    def test_contra_numpy_polyfit(self):
        tabla = _tabla_cv(self.N, self.VBI, self.AREA, (0.2, 1, 2.5, 4, 7), ruido=0.01)
        r = S.calc_cv_dopaje(tabla, "1e-6 m2")
        v = [float(t[0].split()[0]) for t in tabla]
        y = [1 / float(t[1].split()[0]) ** 2 for t in tabla]
        b, a = np.polyfit(v, y, 1)
        assert _close(_f(r.valor["pendiente"]), b, 1e-9)
        assert _close(_f(r.valor["corte"]), a, 1e-9)
        eps = 11.7 * 8.8541878128e-12
        assert _close(_f(r.valor["N"]), 2 / (Q_E * eps * self.AREA ** 2 * b), 1e-9)
        assert _close(_f(r.valor["Vbi"]), a / b, 1e-9)

    def test_con_ruido_se_recupera_con_error_acotado(self):
        tabla = _tabla_cv(self.N, self.VBI, self.AREA, (0, 0.5, 1, 2, 3, 4, 6, 8, 10), ruido=0.005)
        r = S.calc_cv_dopaje(tabla, "1e-6 m2")
        assert abs(_f(r.valor["N"]) / self.N - 1) < 0.05
        assert abs(_f(r.valor["Vbi"]) - self.VBI) < 0.2

    def test_el_perfil_local_da_n_en_cada_tramo(self):
        tabla = _tabla_cv(self.N, self.VBI, self.AREA, (0, 1, 2, 4, 6, 8))
        r = S.calc_cv_dopaje(tabla, "1e-6 m2")
        for p in r.valor["perfil"]:
            assert _close(_f(p["N"]), self.N, 1e-6)
            assert _f(p["W"]) > 0
        w = [_f(p["W"]) for p in r.valor["perfil"]]
        assert w == sorted(w)                  # más tensión inversa → menos C → más ancho W

    def test_union_gradual_se_marca_no_uniforme(self):
        # C ∝ (V_bi + V)^(−1/3): 1/C² no es una recta
        eps = 11.7 * 8.8541878128e-12
        tabla = [(f"{v} V", f"{1e-9 * (0.7 + v) ** (-1 / 3)!r} F") for v in (0, 1, 2, 4, 8, 16, 30)]
        r = S.calc_cv_dopaje(tabla, "1e-6 m2")
        assert not r.valor["uniforme"]
        assert "no parece uniforme" in r.traza.texto()
        assert eps > 0

    def test_ecuaciones_normales_coinciden(self):
        tabla = _tabla_cv(self.N, self.VBI, self.AREA, (0, 1, 3, 5, 9), ruido=0.003)
        assert S.calc_cv_dopaje(tabla, "1e-6 m2").sello.ok

    @pytest.mark.parametrize("area,tabla", [
        ("1e-6 m2", [("0 V", "1 nF"), ("1 V", "0.9 nF")]),                      # < 3 puntos
        ("1e-6 m2", [("1 V", "1 nF")] * 3),                                     # V iguales
        ("1e-6 m2", [("0 V", "1 nF"), ("1 V", "0 F"), ("2 V", "1 nF")]),        # C = 0
        ("0 m2", [("0 V", "1 nF"), ("1 V", "0.9 nF"), ("2 V", "0.8 nF")]),
        ("1e-6 m2", [("0 V", "1 nF"), ("1 V", "1.1 nF"), ("2 V", "1.2 nF")]),   # C crece con V_R
        ("1e-6 m2", [("0 V", "1 nF", "x"), ("1 V", "0.9 nF"), ("2 V", "0.8 nF")]),
    ])
    def test_invalidas(self, area, tabla):
        with pytest.raises(EntradaInvalida):
            S.calc_cv_dopaje(tabla, area)


# ---------------------------------------------------------------------------
# CI-DEV-11
# ---------------------------------------------------------------------------

def _vd_float(i, is1, t1, t, n=1.0, eg=1.11, xti=3.0):
    vt = K_B * t / Q_E
    is_t = is1 * (t / t1) ** (xti / n) * math.exp(eg * Q_E / (n * K_B) * (1 / t1 - 1 / t))
    return n * vt * math.log(i / is_t + 1)


class TestDiodoTemperatura:
    def test_vd_contra_float_y_deriva(self):
        r = S.calc_diodo_temperatura("1 mA", "1e-14 A", "300 K", "350 K")
        v1, v2 = _vd_float(1e-3, 1e-14, 300, 300), _vd_float(1e-3, 1e-14, 300, 350)
        assert _close(_f(r.valor["VD1"]), v1, 1e-10) and _close(_f(r.valor["VD2"]), v2, 1e-10)
        assert _close(_f(r.valor["dV_dT"]), (v2 - v1) / 50, 1e-9)
        assert r.valor["VD2"] < r.valor["VD1"]
        assert r.sello.ok

    def test_derivada_analitica_contra_diferencias_finitas(self):
        r = S.calc_diodo_temperatura("1 mA", "1e-14 A", "300 K", "310 K")
        h = 1e-3
        num = (_vd_float(1e-3, 1e-14, 300, 300 + h) - _vd_float(1e-3, 1e-14, 300, 300 - h)) / (2 * h)
        assert _close(_f(r.valor["dV_dT_T1"]), num, 1e-6)

    def test_ronda_los_menos_2_mv_por_k(self):
        r = S.calc_diodo_temperatura("1 mA", "1e-14 A", "300 K", "330 K")
        assert -2.4 < _f(r.valor["mV_por_K"]) < -1.6 and r.valor["regla_2mV"]

    @pytest.mark.parametrize("n", ["1", "1.5", "2"])
    def test_con_otro_factor_de_idealidad(self, n):
        r = S.calc_diodo_temperatura("1 mA", "1e-12 A", "300 K", "340 K", n=n)
        assert _close(_f(r.valor["VD2"]), _vd_float(1e-3, 1e-12, 300, 340, float(n)), 1e-10)
        assert r.sello.ok

    def test_temperatura_menor_sube_vd(self):
        r = S.calc_diodo_temperatura("1 mA", "1e-14 A", "300 K", "250 K")
        assert r.valor["VD2"] > r.valor["VD1"] and r.valor["dV_dT"] < 0

    def test_misma_corriente_en_ambas_temperaturas_segun_el_motor(self):
        assert S.calc_diodo_temperatura("5 mA", "1e-13 A", "280 K", "380 K").sello.ok

    @pytest.mark.parametrize("args", [
        ("0 A", "1e-14 A", "300 K", "350 K"), ("1 mA", "0 A", "300 K", "350 K"),
        ("1 mA", "1e-14 A", "300 K", "300 K"), ("1 mA", "1e-14 A", "0 K", "350 K"),
        ("1 mA", "1e-14 A", "300 K", "350 K", "0"),
    ])
    def test_invalidas(self, args):
        with pytest.raises(EntradaInvalida):
            S.calc_diodo_temperatura(*args)


# ---------------------------------------------------------------------------
# CI-DEV-29
# ---------------------------------------------------------------------------

class TestEstabilidadTermica:
    def test_s_a_mano(self):
        r = S.calc_estabilidad_termica("100", "10k", "1k", "40", "1 uA")
        s = (1 + 100) * (10e3 + 1e3) / (10e3 + 101 * 1e3)
        assert _close(_f(r.valor["S"]), s)
        assert _close(_f(r.valor["SV"]), -100 / (10e3 + 101 * 1e3))
        assert r.sello.ok

    def test_delta_ic_contra_numpy_linalg(self):
        beta, rb, re, vth = 100.0, 10e3, 1e3, 3.0
        r = S.calc_estabilidad_termica("100", "10k", "1k", "40", "1 uA", vth="3 V")

        def ic(icbo, vbe):
            a = np.array([[rb, 0, re], [beta, -1, 0], [1, 1, -1]])
            return np.linalg.solve(a, [vth - vbe, -(1 + beta) * icbo, 0])[1]
        ic1 = ic(1e-6, 0.7)
        ic2 = ic(1e-6 * 2 ** 4, 0.7 + (-0.002) * 40)
        assert _close(_f(r.valor["IC1"]), ic1, 1e-9)
        assert _close(_f(r.valor["IC2"]), ic2, 1e-9)
        assert _close(_f(r.valor["dIC"]), ic2 - ic1, 1e-8)

    def test_limites_de_s(self):
        # R_B ≪ R_E → S → 1 ; R_E → 0 → S → 1 + β
        casi_1 = S.calc_estabilidad_termica("100", "1", "100k", "10", "1 uA")
        assert abs(_f(casi_1.valor["S"]) - 1) < 1e-3
        maximo = S.calc_estabilidad_termica("100", "100k", "0 ohm", "10", "1 uA")
        assert _close(_f(maximo.valor["S"]), 101)

    def test_s_decrece_al_aumentar_re(self):
        s = [_f(S.calc_estabilidad_termica("100", "10k", f"{re} ohm", "10", "1 uA").valor["S"])
             for re in (100, 500, 1000, 5000)]
        assert s == sorted(s, reverse=True)

    def test_icbo_se_duplica_cada_diez_grados(self):
        r = S.calc_estabilidad_termica("100", "10k", "1k", "30", "1 uA")
        assert r.valor["ICBO2"] == 8 * D("1e-6")
        n = S.calc_estabilidad_termica("100", "10k", "1k", "5", "1 uA")
        assert _close(_f(n.valor["ICBO2"]), 1e-6 * 2 ** 0.5, 1e-12)

    def test_sin_variacion_de_temperatura_no_cambia_nada(self):
        r = S.calc_estabilidad_termica("100", "10k", "1k", "0", "1 uA")
        assert r.valor["dIC"] == 0 and r.valor["dICBO"] == 0

    def test_la_deriva_de_vbe_sube_la_corriente(self):
        r = S.calc_estabilidad_termica("100", "10k", "1k", "40", "0 A")
        assert r.valor["dIC"] > 0 and r.valor["dICBO"] == 0                     # solo V_BE

    @pytest.mark.parametrize("args", [
        ("0", "10k", "1k", "40", "1 uA"), ("100", "-1 ohm", "1k", "40", "1 uA"),
        ("100", "0 ohm", "0 ohm", "40", "1 uA"), ("100", "10k", "1k", "40", "-1 uA"),
    ])
    def test_invalidas(self, args):
        with pytest.raises(EntradaInvalida):
            S.calc_estabilidad_termica(*args)

    def test_t_dup_invalido(self):
        with pytest.raises(EntradaInvalida):
            S.calc_estabilidad_termica("100", "10k", "1k", "40", "1 uA", t_dup="0")
