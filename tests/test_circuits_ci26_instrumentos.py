"""CI-CCE-30 (intrusismo de instrumentos) y CI-CCE-35 (osciloscopio y generador).

Oráculos independientes del módulo: fórmulas del divisor escritas a mano, ``mpmath``
(complejos a 60 dígitos) para el osciloscopio con ``C_in`` y un barrido numérico en
``float`` de la forma de onda (el dominio no usa ``float``; el test sí, a propósito,
para no compartir el camino de cálculo).
"""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits import instrumentos as I
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida

D = Decimal
mp = pytest.importorskip("mpmath")


def _rel(a, b):
    return abs(D(a) - D(b)) / max(abs(D(a)), abs(D(b)), D(1))


class TestIntrusismo:
    def test_voltimetro_a_mano(self):
        r = I.calc_intrusismo("voltimetro", "10 V", "50k", "10M")
        assert _rel(r.valor["medida"], D(10) * D(10_000_000) / D(10_050_000)) < D("1e-25")
        assert _rel(r.valor["error_relativo"], -D(50_000) / D(10_050_000)) < D("1e-25")
        assert r.sello.ok

    def test_voltimetro_ideal_en_el_limite(self):
        r = I.calc_intrusismo("voltimetro", "10 V", "50k", "1000000000000")
        assert abs(r.valor["error_relativo"]) < D("1e-7")

    def test_la_medida_siempre_es_menor_que_la_verdadera(self):
        for rv in ("1k", "100k", "10M"):
            r = I.calc_intrusismo("voltimetro", "5 V", "20k", rv)
            assert r.valor["medida"] < r.valor["verdadero"]

    def test_amperimetro_a_mano(self):
        r = I.calc_intrusismo("amperimetro", "10 V", "1k", "50")
        assert _rel(r.valor["verdadero"], D("0.01")) < D("1e-25")
        assert _rel(r.valor["medida"], D(10) / D(1050)) < D("1e-25")
        assert _rel(r.valor["error_relativo"], -D(50) / D(1050)) < D("1e-25")

    def test_consejo_de_rango_cumple_la_tolerancia(self):
        r = I.calc_intrusismo("voltimetro", "10 V", "50k", "10M", tolerancia="0.01")
        rv = r.valor["resistencia_minima"]
        # con exactamente ese R_v el error es la tolerancia
        eps = D(50_000) / (D(50_000) + rv)
        assert _rel(eps, D("0.01")) < D("1e-40")
        a = I.calc_intrusismo("amperimetro", "10 V", "1k", "50", tolerancia="0.01")
        ra = a.valor["resistencia_maxima"]
        assert _rel(ra / (D(1000) + ra), D("0.01")) < D("1e-40")

    @pytest.mark.parametrize("sonda,f", [("x1", "1 kHz"), ("x1", "100 kHz"), ("x10", "100 kHz"),
                                         ("x10", "5 MHz")])
    def test_osciloscopio_con_cin_contra_mpmath(self, sonda, f):
        mp.mp.dps = 60
        rin, cin = I.OSCILOSCOPIO[sonda]
        fr = {"1 kHz": 1e3, "100 kHz": 1e5, "5 MHz": 5e6}[f]
        w = 2 * mp.pi * mp.mpf(fr)
        zin = 1 / (1 / mp.mpf(str(rin)) + 1j * w * mp.mpf(str(cin)))
        h = zin / (mp.mpf(100000) + zin)
        r = I.calc_intrusismo("osciloscopio", "10 V", "100k", frecuencia=f, sonda=sonda)
        assert abs(D(str(mp.nstr(abs(h) * 10, 40))) - r.valor["medida"]) < D("1e-30")
        assert r.sello.ok

    def test_en_el_corte_el_modulo_cae_raiz_de_dos(self):
        rin, cin = I.OSCILOSCOPIO["x10"]
        rp = D(100000) * rin / (D(100000) + rin)
        fc = 1 / (2 * math.pi * float(rp) * float(cin))
        r = I.calc_intrusismo("osciloscopio", "10 V", "100k", frecuencia=f"{fc!r} Hz", sonda="x10")
        dc = I.calc_intrusismo("osciloscopio", "10 V", "100k", sonda="x10")
        assert abs(float(r.valor["medida"] / dc.valor["medida"]) - 1 / math.sqrt(2)) < 1e-9

    def test_a_baja_frecuencia_coincide_con_continua(self):
        a = I.calc_intrusismo("osciloscopio", "10 V", "100k", frecuencia="0.001 Hz", sonda="x1")
        b = I.calc_intrusismo("osciloscopio", "10 V", "100k", sonda="x1")
        assert _rel(a.valor["medida"], b.valor["medida"]) < D("1e-6")

    def test_sonda_x10_carga_menos_en_continua_que_x1(self):
        a = I.calc_intrusismo("osciloscopio", "10 V", "100k", sonda="x1")
        b = I.calc_intrusismo("osciloscopio", "10 V", "100k", sonda="x10")
        assert abs(b.valor["error_relativo"]) < abs(a.valor["error_relativo"])

    @pytest.mark.parametrize("args,kw", [
        (("pinza", "10 V", "1k", "1M"), {}),
        (("voltimetro", "10 V", "0 ohm", "1M"), {}),
        (("voltimetro", "10 V", "1k", "0 ohm"), {}),
        (("voltimetro", "10 V", "1k", None), {}),
        (("voltimetro", "10 V", "1k", "1M"), {"tolerancia": "2"}),
        (("voltimetro", "10 V", "1k", "1M"), {"frecuencia": "1 kHz"}),
        (("osciloscopio", "10 V", "1k"), {"sonda": "x100"}),
        (("osciloscopio", "10 V", "1k"), {"frecuencia": "0 Hz"}),
        (("voltimetro", "10 A", "1k", "1M"), {}),
    ])
    def test_entradas_invalidas(self, args, kw):
        with pytest.raises(EntradaInvalida):
            I.calc_intrusismo(*args, **kw)

    def test_la_traza_explica_el_error(self):
        r = I.calc_intrusismo("voltimetro", "10 V", "50k", "10M")
        assert "siempre mide menos" in r.traza.texto()


# ---------------------------------------------------------------------------
# CI-CCE-35
# ---------------------------------------------------------------------------

def _onda(forma, vp, off, ph):
    if forma == "seno":
        return off + vp * math.sin(2 * math.pi * ph)
    if forma == "cuadrada":
        return off + (vp if ph < 0.5 else -vp)
    if ph < 0.25:
        return off + vp * 4 * ph
    if ph < 0.75:
        return off + vp * (2 - 4 * ph)
    return off + vp * (4 * ph - 4)


def _barrido(forma, vp, off, ac=False, n=200000):
    xs = [_onda(forma, vp, off, (k + 0.5) / n) for k in range(n)]
    if ac:
        m = sum(xs) / n
        xs = [x - m for x in xs]
    return sum(xs) / n, math.sqrt(sum(x * x for x in xs) / n), max(xs) - min(xs)


class TestSenal:
    @pytest.mark.parametrize("forma", ["seno", "triangular", "cuadrada"])
    @pytest.mark.parametrize("acop", ["DC", "AC"])
    @pytest.mark.parametrize("off", ["0 V", "1 V", "-2.5 V"])
    def test_contra_barrido_independiente(self, forma, acop, off):
        r = I.calc_senal_osciloscopio(forma, "2 V", "1 kHz", off, acop)
        m, rms, pp = _barrido(forma, 2.0, float(D(off.split()[0])), ac=(acop == "AC"))
        assert abs(float(r.valor["media"]) - m) < 1e-5
        assert abs(float(r.valor["Vrms"]) - rms) < 1e-4
        assert abs(float(r.valor["Vpp"]) - pp) < 0.02
        assert r.sello.ok

    def test_valores_a_mano(self):
        r = I.calc_senal_osciloscopio("seno", "311 V", "50 Hz")
        assert _rel(r.valor["Vrms"], D(311) / D(2).sqrt()) < D("1e-25")
        assert r.valor["T"] == D("0.02")
        assert r.valor["Vpp"] == 622
        t = I.calc_senal_osciloscopio("triangular", "3 V", "100 Hz")
        assert _rel(t.valor["Vrms"], D(3) / D(3).sqrt()) < D("1e-25")
        c = I.calc_senal_osciloscopio("cuadrada", "3 V", "100 Hz")
        assert c.valor["Vrms"] == 3

    def test_acoplamiento_ac_elimina_el_offset(self):
        a = I.calc_senal_osciloscopio("seno", "2 V", "1 kHz", "1 V", "DC")
        b = I.calc_senal_osciloscopio("seno", "2 V", "1 kHz", "1 V", "AC")
        assert a.valor["media"] == 1 and b.valor["media"] == 0
        assert b.valor["Vmax"] == 2 and b.valor["Vmin"] == -2
        assert a.valor["Vmax"] == 3 and a.valor["Vmin"] == -1
        assert _rel(a.valor["Vrms"] ** 2, 1 + b.valor["Vrms"] ** 2) < D("1e-25")

    @pytest.mark.parametrize("forma", ["seno", "triangular"])
    @pytest.mark.parametrize("nivel", ["-1.9 V", "-1 V", "0 V", "0.5 V", "1.99 V"])
    def test_disparo_contra_busqueda_numerica(self, forma, nivel):
        r = I.calc_senal_osciloscopio(forma, "2 V", "1 kHz", "0 V", "DC", nivel)
        L = float(D(nivel.split()[0]))
        n = 400000
        prev = _onda(forma, 2.0, 0.0, (-1 / n) % 1)       # fin del periodo anterior
        t_num = None
        for k in range(0, n + 1):
            cur = _onda(forma, 2.0, 0.0, (k / n) % 1)
            if prev < L <= cur:
                t_num = (k - 0.5) / n * 1e-3 if k else 0.0
                break
            prev = cur
        assert t_num is not None
        assert abs(float(r.valor["t_disparo"]) - t_num) < 2e-9

    def test_cuadrada_dispara_en_cero(self):
        r = I.calc_senal_osciloscopio("cuadrada", "2 V", "1 kHz", "0 V", "DC", "0.3 V")
        assert r.valor["t_disparo"] == 0

    def test_nivel_fuera_de_la_senal_no_dispara(self):
        r = I.calc_senal_osciloscopio("seno", "2 V", "1 kHz", "0 V", "DC", "2.5 V")
        assert r.valor["dispara"] is False and r.valor["t_disparo"] is None
        assert "no dispara" in r.traza.texto()

    def test_con_acoplamiento_ac_el_nivel_es_relativo_a_cero(self):
        # offset de 1 V pero visto en AC: el nivel 0,5 V se mide sobre el eje centrado
        r = I.calc_senal_osciloscopio("seno", "2 V", "1 kHz", "1 V", "AC", "0.5 V")
        s = I.calc_senal_osciloscopio("seno", "2 V", "1 kHz", "0 V", "DC", "0.5 V")
        assert r.valor["t_disparo"] == s.valor["t_disparo"]

    @pytest.mark.parametrize("args", [
        ("diente", "2 V", "1 kHz"), ("seno", "0 V", "1 kHz"), ("seno", "2 V", "0 Hz"),
        ("seno", "2 V", "1 kHz", "0 V", "RF"), ("seno", "2 A", "1 kHz"),
    ])
    def test_invalidas(self, args):
        with pytest.raises(EntradaInvalida):
            I.calc_senal_osciloscopio(*args)
