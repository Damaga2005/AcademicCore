"""CI-AC-39 (notch, Twin-T) y CI-AC-41 (Sallen-Key según R4/R3).

Oráculos independientes de ``analisis_filtros.py``:

* ``numpy.roots`` para los ceros y polos, ``scipy.signal.freqs`` para ``H(jω)``;
* barrido fuerza-bruta en ``float`` del mínimo de ``|H|``;
* el MNA de producción (``solve_ac``) sobre el circuito real, con op-amp ideal.
"""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.engineering.ac import magnitude, solve_ac
from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import analisis_filtros as F
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.math.trig import decimal_pi
from academic_core.domain.engineering.units import Quantity, parse_quantity as Q, parse_unit

np = pytest.importorskip("numpy")
signal = pytest.importorskip("scipy.signal")
D = Decimal


def _fl(coefs):
    return [float(c) for c in coefs]


# ---------------------------------------------------------------------------
# CI-AC-39
# ---------------------------------------------------------------------------

class TestNotchExacto:
    def test_notch_simetrico_a_mano(self):
        # (s²+ωn²)/(s²+(ωn/Q)s+ωn²), ωn = 1e4, Q = 1/4
        r = F.calc_notch(("1", "0", "100000000"), ("1", "40000", "100000000"))
        v = r.valor
        assert v["es_notch"] and v["wn"] == 10000
        assert abs(v["Q"] - D("0.25")) < D("1e-40")
        assert v["Hdc"] == 1 and v["Hinf"] == 1
        assert v["H_en_wn"] < D("1e-40")
        assert r.sello.ok

    def test_ceros_contra_numpy_roots(self):
        num = ("1", "0", "5", "0", "4")                      # (s²+1)(s²+4)
        r = F.calc_notch(num, ("1", "3", "5", "7", "1"))
        ceros = sorted(float(w) for w in r.valor["ceros_eje"])
        raices = sorted(abs(z.imag) for z in np.roots([1, 0, 5, 0, 4]) if z.imag > 1e-9)
        assert len(ceros) == 2
        for a, b in zip(ceros, raices):
            assert abs(a - b) < 1e-9
        assert r.sello.ok

    @pytest.mark.parametrize("num,den", [
        (("1",), ("1", "1")),                       # paso bajo
        (("1", "0"), ("1", "1", "1")),              # paso banda: cero en el origen
        (("1", "0", "0"), ("1", "1", "1")),         # paso alto: cero doble en el origen
        (("1", "-1", "1"), ("1", "1", "1")),        # pasa todo: ceros en el semiplano derecho
        (("1", "1", "100"), ("1", "1", "100")),     # ceros complejos con parte real
    ])
    def test_sin_rechazo_exacto(self, num, den):
        r = F.calc_notch(num, den)
        assert not r.valor["es_notch"] and r.valor["wn"] is None
        # numpy: ningún cero sobre el eje imaginario
        z = np.roots(_fl(num)) if len(num) > 1 else []
        assert not any(abs(zz.real) < 1e-9 and zz.imag > 1e-9 for zz in z)

    def test_cero_desplazado_deja_un_valle_finito(self):
        eps = "20"
        r = F.calc_notch(("1", eps, "1000000"), ("1", "2000", "1000000"))
        assert not r.valor["es_notch"]
        db = float(r.valor["profundidad_db"])
        w = np.logspace(1, 4, 400001)
        _, h = signal.freqs([1, 20, 1e6], [1, 2000, 1e6], worN=w)
        assert abs(db - 20 * math.log10(min(abs(h)))) < 1e-3
        # valle alrededor de ωn = 1e3: |H| ≈ ε·ωn/|D(jωn)| = 20·1e3/(2000·1e3) = 0,01
        assert abs(min(abs(h)) - 0.01) < 5e-4

    def test_dos_frecuencias_exactas_y_tres_se_rehusan(self):
        with pytest.raises(EntradaInvalida, match="MCD de grado"):
            F.calc_notch(("1", "0", "14", "0", "49", "0", "36"),     # (s²+1)(s²+4)(s²+9)
                         ("1", "1", "1", "1", "1", "1", "1"))

    @pytest.mark.parametrize("num,den", [
        ((), ("1", "1")), (("1",), ()), (("1", "0", "1"), ("1",)),    # vacío / impropia
        (("1",), ("0",)), (("a",), ("1", "1")), ((1.5,), ("1", "1")),
    ])
    def test_entradas_invalidas(self, num, den):
        with pytest.raises(EntradaInvalida):
            F.calc_notch(num, den)

    def test_numerador_nulo(self):
        with pytest.raises(EntradaInvalida):
            F.calc_notch(("0",), ("1", "1"))


class TestTwinT:
    def test_notch_en_uno_entre_rc_y_q_un_cuarto(self):
        r = F.calc_twin_t("1k", "100n")
        assert r.valor["es_notch"] and r.valor["wn"] == D("1e4")
        assert r.valor["Q"] == D("0.25")
        assert abs(r.valor["fn"] - D("1e4") / (2 * D(math.pi))) < D("1e-9")
        assert r.sello.ok

    def test_h_de_la_formula_del_spec(self):
        r = F.calc_twin_t("2k", "50n")
        rc = 2e3 * 50e-9
        # H = [(RC)²s²+1]/[(RC)²s²+4RCs+1]
        num = np.array(_fl(r.valor["num"]))
        den = np.array(_fl(r.valor["den"]))
        esp_n = np.array([rc ** 2, 0, 1]) / rc ** 2
        esp_d = np.array([rc ** 2, 4 * rc, 1]) / rc ** 2
        np.testing.assert_allclose(num / den[0], esp_n / esp_d[0], rtol=1e-12)
        np.testing.assert_allclose(den / den[0], esp_d / esp_d[0], rtol=1e-12)

    def test_contra_el_motor_en_frecuencia(self):
        r = F.calc_twin_t("1k", "100n")
        circ = F.circuito_twin_t(D(1000), D("1e-7"))
        num, den = _fl(r.valor["num"]), _fl(r.valor["den"])
        for f in (50, 500, 1591.5494309189535, 5000, 50000):
            w = 2 * math.pi * f
            _, h = signal.freqs(num, den, worN=[w])
            mna = magnitude(solve_ac(circ, Quantity(D(str(f)), parse_unit("Hz"))).voltage_of("out"))
            assert abs(float(mna) - abs(h[0])) < 1e-8

    def test_el_valle_exacto_cae_en_el_motor(self):
        circ = F.circuito_twin_t(D(1000), D("1e-7"))
        f0 = D(1) / (2 * decimal_pi() * D(1000) * D("1e-7"))      # π exacto, no el del float
        mna = magnitude(solve_ac(circ, Quantity(f0, parse_unit("Hz"))).voltage_of("out"))
        assert mna < D("1e-20")

    @pytest.mark.parametrize("delta", ["0.01", "0.05", "0.2", "-0.1", "-0.5"])
    def test_desajuste_da_valle_finito_contra_barrido_numpy(self, delta):
        r = F.calc_twin_t("1k", "100n", delta)
        assert not r.valor["es_notch"]
        num, den = _fl(r.valor["num"]), _fl(r.valor["den"])
        w = np.logspace(2, 6, 800001)
        _, h = signal.freqs(num, den, worN=w)
        esperado = 20 * math.log10(min(abs(h)))
        assert abs(float(r.valor["profundidad_db"]) - esperado) < 2e-3
        assert r.sello.ok

    def test_mas_desajuste_menos_profundidad(self):
        d = [float(F.calc_twin_t("1k", "100n", x).valor["profundidad_db"])
             for x in ("0.01", "0.05", "0.2")]
        assert d[0] < d[1] < d[2]

    @pytest.mark.parametrize("args", [("0 ohm", "100n"), ("1k", "0 F"), ("1k", "100n", "-1"),
                                      ("1k", "100n", "-2")])
    def test_invalidas(self, args):
        with pytest.raises(EntradaInvalida):
            F.calc_twin_t(*args)


class TestReconocimiento:
    """Reconocer el notch calculando la H(s) exacta del circuito."""

    def _rc_lp(self):
        c = Circuit("lp")
        c.add(Component("V1", "V", Q("1 V"), {"+": "in", "-": "0"}))
        c.add(Component("R1", "R", Q("1 kohm"), {"1": "in", "2": "out"}))
        c.add(Component("C1", "C", Q("100 nF"), {"1": "out", "2": "0"}))
        return c

    def _trampa_lc(self):
        # R en serie y L–C en serie a masa: un solo camino serie y, aun así, notch en 1/√(LC)
        c = Circuit("trampa")
        c.add(Component("V1", "V", Q("1 V"), {"+": "in", "-": "0"}))
        c.add(Component("R1", "R", Q("100 ohm"), {"1": "in", "2": "out"}))
        c.add(Component("L1", "L", Q("1 mH"), {"1": "out", "2": "x"}))
        c.add(Component("C1", "C", Q("1 uF"), {"1": "x", "2": "0"}))
        return c

    def test_twin_t_es_notch(self):
        r = F.reconoce_notch(F.circuito_twin_t(D(1000), D("1e-7")), "out")
        assert r.valor["es_notch"] and r.valor["wn"] == D("1e4")

    def test_rc_paso_bajo_no_es_notch(self):
        assert not F.reconoce_notch(self._rc_lp(), "out").valor["es_notch"]

    def test_trampa_lc_en_derivacion_si_es_notch(self):
        r = F.reconoce_notch(self._trampa_lc(), "out")
        assert r.valor["es_notch"]
        # ωn = 1/√(LC) = 1/√(1e-3·1e-6) = 31622,78 rad/s (independiente)
        assert abs(float(r.valor["wn"]) - 1 / math.sqrt(1e-3 * 1e-6)) < 1e-6
        circ = self._trampa_lc()
        f = D(1) / (D("1e-3") * D("1e-6")).sqrt() / (2 * decimal_pi())
        mna = magnitude(solve_ac(circ, Quantity(f, parse_unit("Hz"))).voltage_of("out"))
        assert mna < D("1e-20")

    def test_dos_fuentes_o_valor_cero_se_rechazan(self):
        c = self._rc_lp()
        c.add(Component("V2", "V", Q("1 V"), {"+": "a", "-": "0"}))
        with pytest.raises(EntradaInvalida, match="exactamente una"):
            F.h_de_circuito(c, "out")
        c0 = Circuit("cero")
        c0.add(Component("V1", "V", Q("0 V"), {"+": "in", "-": "0"}))
        c0.add(Component("R1", "R", Q("1 kohm"), {"1": "in", "2": "out"}))
        with pytest.raises(EntradaInvalida, match="0 V"):
            F.h_de_circuito(c0, "out")

    def test_h_se_normaliza_por_el_valor_de_la_fuente(self):
        a = self._rc_lp()
        b = Circuit("lp5")
        b.add(Component("V1", "V", Q("5 V"), {"+": "in", "-": "0"}))
        b.add(Component("R1", "R", Q("1 kohm"), {"1": "in", "2": "out"}))
        b.add(Component("C1", "C", Q("100 nF"), {"1": "out", "2": "0"}))
        assert F.h_de_circuito(a, "out") == F.h_de_circuito(b, "out")


# ---------------------------------------------------------------------------
# CI-AC-41
# ---------------------------------------------------------------------------

def _valor(txt: str) -> float:
    """``10k``, ``4.7n``, ``3k3``…: lectura propia del test (no la del módulo)."""
    sufijos = {"k": 1e3, "n": 1e-9, "u": 1e-6, "m": 1e-3}
    for sufijo, f in sufijos.items():
        if sufijo in txt:
            ent, dec = txt.split(sufijo)
            return float(ent + ("." + dec if dec else "")) * f
    return float(txt)


def _h_sk(r1, r2, c1, c2, k):
    return [k], [r1 * r2 * c1 * c2, c2 * (r1 + r2) + r1 * c1 * (1 - k), 1.0]


def _sk_motor(r1, r2, c1, c2, r3, r4):
    return F._circuito_sk(D(r1), D(r2), D(c1), D(c2), D(r3), D(r4))


class TestSallenKey:
    @pytest.mark.parametrize("vals", [
        ("10k", "10k", "10n", "10n", "10k", "5k"),
        ("10k", "22k", "10n", "4.7n", "10k", "3k3"),
        ("1k", "3.3k", "100n", "47n", "2k", "1k"),
    ])
    def test_h_contra_scipy_y_motor(self, vals):
        r = F.calc_sallen_key(*vals)
        num, den = _fl(r.valor["num"]), _fl(r.valor["den"])
        r1, r2, c1, c2, r3, r4 = (_valor(v) for v in vals)
        k = 1 + r4 / r3
        n_ref, d_ref = _h_sk(r1, r2, c1, c2, k)
        np.testing.assert_allclose(den, d_ref, rtol=1e-12)
        w0 = float(r.valor["w0"])
        circ = _sk_motor(r1, r2, c1, c2, r3, r4)
        for m in (0.1, 0.5, 1.0, 2.0, 10.0):
            w = m * w0
            _, h = signal.freqs(num, den, worN=[w])
            mna = magnitude(solve_ac(circ, Quantity(D(w / (2 * math.pi)), parse_unit("Hz"))
                                     ).voltage_of("out"))
            assert abs(float(mna) - abs(h[0])) < 1e-6 * max(1, abs(h[0]))
        assert r.sello.ok

    @pytest.mark.parametrize("rel,Q_esperado,tipo", [
        ("0", 0.5, "crítico"), ("0.5", 1 / 1.5, "sin pico"), ("1", 1.0, "con pico"),
        ("1.5", 2.0, "con pico"),
    ])
    def test_q_igual_a_uno_entre_tres_menos_k(self, rel, Q_esperado, tipo):
        rr = D(rel) * D(10000)
        r = F.calc_sallen_key("10k", "10k", "10n", "10n", "10k", f"{rr} ohm")
        assert abs(float(r.valor["Q"]) - Q_esperado) < 1e-12
        assert tipo in r.valor["tipo"]
        assert r.valor["estable"]

    def test_polos_contra_numpy(self):
        r = F.calc_sallen_key("10k", "10k", "10n", "10n", "10k", "15k")        # K = 2,5
        polos = sorted([complex(float(re), float(im)) for re, im in r.valor["polos"]],
                       key=lambda z: z.imag)
        ref = sorted(np.roots(_fl(r.valor["den"])), key=lambda z: z.imag)
        for a, b in zip(polos, ref):
            assert abs(a - b) < 1e-6 * abs(b)

    def test_amortiguamiento_critico_da_polo_doble_real(self):
        r = F.calc_sallen_key("10k", "10k", "10n", "10n", "10k", "0 ohm")
        (p1, i1), (p2, i2) = r.valor["polos"]
        assert i1 == i2 == 0 and abs(p1 - p2) < D("1e-20")
        assert abs(float(p1) + float(r.valor["w0"])) < 1e-6

    @pytest.mark.parametrize("r4,estable", [("19999 ohm", True), ("20001 ohm", False)])
    def test_frontera_de_estabilidad_en_r4_r3_igual_2(self, r4, estable):
        r = F.calc_sallen_key("10k", "10k", "10n", "10n", "10k", r4)
        assert r.valor["estable"] is estable
        raices = np.roots(_fl(r.valor["den"]))
        assert bool(max(z.real for z in raices) < 0) is estable      # oráculo: numpy

    def test_en_el_umbral_es_oscilador_marginal(self):
        r = F.calc_sallen_key("10k", "10k", "10n", "10n", "10k", "20k")
        assert r.valor["a1"] == 0 and "marginal" in r.valor["tipo"]
        assert r.sello.ok                                               # verifica fuera de ω₀

    def test_pico_contra_barrido_numpy(self):
        r = F.calc_sallen_key("10k", "10k", "10n", "10n", "10k", "15k")        # Q = 2
        num, den = _fl(r.valor["num"]), _fl(r.valor["den"])
        w = np.logspace(2, 6, 400001)
        _, h = signal.freqs(num, den, worN=w)
        i = int(np.argmax(abs(h)))
        assert abs(float(r.valor["pico"]["w"]) - w[i]) / w[i] < 1e-4
        assert abs(float(r.valor["pico"]["ganancia"]) - abs(h[i])) < 1e-4 * abs(h[i])
        # la desviación del Bode real sobre la asíntota en ω₀ es 20·log10(Q)
        _, h0 = signal.freqs(num, den, worN=[float(r.valor["w0"])])
        assert abs(20 * math.log10(abs(h0[0]) / float(r.valor["K"]))
                   - float(r.valor["pico"]["sobre_asintota_db"])) < 1e-9

    @pytest.mark.parametrize("args", [
        ("0 ohm", "10k", "10n", "10n", "10k", "5k"), ("10k", "10k", "0 F", "10n", "10k", "5k"),
        ("10k", "10k", "10n", "10n", "0 ohm", "5k"), ("10k", "10k", "10n", "10n", "10k", "-1 ohm"),
    ])
    def test_invalidas(self, args):
        with pytest.raises(EntradaInvalida):
            F.calc_sallen_key(*args)


class TestSallenKeyRelacion:
    def test_mucho_mayor_y_mucho_menor_que_uno(self):
        r = F.calc_sallen_key_relacion("10k", "10n", ["0.01", "1", "2", "10", "100"])
        f = {x["relacion"]: x for x in r.valor["filas"]}
        assert f[D("0.01")]["estable"] and "sin pico" in f[D("0.01")]["tipo"]       # ≪ 1
        assert not f[D("10")]["estable"] and "inestable" in f[D("10")]["tipo"]      # ≫ 1
        assert not f[D("100")]["estable"]
        assert "marginal" in f[D("2")]["tipo"]
        assert r.valor["umbral_oscilacion"] == 2 and r.sello.ok

    def test_q_teorico_coincide_con_el_calculado(self):
        r = F.calc_sallen_key_relacion("10k", "10n", ["0.2", "0.8", "1.5"])
        for fila in r.valor["filas"]:
            assert abs(fila["Q"] - fila["Q_teorico"]) < D("1e-40")

    def test_q_crece_con_la_relacion_hasta_infinito(self):
        r = F.calc_sallen_key_relacion("10k", "10n", ["0.5", "1.0", "1.9", "1.99"])
        qs = [f["Q"] for f in r.valor["filas"]]
        assert qs == sorted(qs)

    @pytest.mark.parametrize("rel", [[], ["-1"], ["a"]])
    def test_invalidas(self, rel):
        with pytest.raises(EntradaInvalida):
            F.calc_sallen_key_relacion("10k", "10n", rel)
