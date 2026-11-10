# SPDX-License-Identifier: MIT
"""L14 (2026-11-10, decimonovena tanda): recuperación de la saturación con retardo.

`sintesis_opamp.transitorio_con_recuperacion`: al dejar de estar sobreexcitado, el
O sigue en su Vsat durante `t_rec` y después se suelta. Se contrasta con formas
cerradas a mano de un comparador en lazo abierto (A0 = 1000, GBW = 10⁶ rad/s:
τ = A0/GBW = 1 ms; Vsat = ±10 V):

    sin límite      c' = (A0·v_in − c)/τ
    v_in = +1 V     c = 1000·(1 − e^{−t/τ}) hasta 10 V en t₁ = τ·ln(1000/990)
    v_in → −1 V     (en t_s) c sigue en 10 V hasta t_s + t_rec; después
                    c = −1000 + 1010·e^{−(t − t_s − t_rec)/τ} hasta −10 V

y, con una carga R2-C2 a la salida, la tensión de C2 por su EDO a mano (comprueba
que el estado de los demás almacenadores pasa bien por la espera).

No prueba: slew rate, `polo2`, `rin` o `rout` junto a la recuperación (el modelo
los admite; sin oráculo aquí), varios O, ni que `t_rec` sea el de ninguna hoja de
datos: es un dato de quien llama.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction as F

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sintesis_opamp as SO
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q



def _tau():
    """A la precisión en curso: una constante de módulo se quedaría a 15 cifras."""
    return mp.mpf("0.001")

A0, GBW, VSAT = 1000, 10 ** 6, 10
TOL = mp.mpf(10) ** -40        # (potencia de 10: no depende de las cifras en curso)


@pytest.fixture(autouse=True)
def _dps():
    previa = mp.mp.dps
    mp.mp.dps = 60
    yield
    mp.mp.dps = previa


def _comparador(onda, carga=False):
    c = Circuit("cmp")
    c.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"}, {"wave": onda}))
    c.add(Component("O1", "O", None, {"+": "in", "-": "0", "o": "out"}))
    if carga:
        c.add(Component("R2", "R", q("1 kohm"), {"1": "out", "2": "n"}))
        c.add(Component("C2", "C", q("0.5 uF"), {"1": "n", "2": "0"}))
    else:
        c.add(Component("R1", "R", q("1 kohm"), {"1": "out", "2": "0"}))
    return c


ESCALON = {"type": "step", "v1": q("1 V"), "v2": q("-1 V"), "t0": D("0.002")}


def _t1():
    return _tau() * mp.log(mp.mpf(1000) / 990)


def _t_sube():
    """De un Vsat al otro tras soltarse."""
    return _tau() * mp.log(mp.mpf(1010) / 990)



def _salida_escalon(t, t_rec):
    t = mp.mpf(t)
    suelta = mp.mpf("0.002") + t_rec
    if t < _t1():
        return 1000 * (1 - mp.exp(-t / _tau()))
    if t < suelta:
        return mp.mpf(10)
    return max(-1000 + 1010 * mp.exp(-(t - suelta) / _tau()), mp.mpf(-10))


@pytest.fixture(scope="module")
def escalon():
    return SO.transitorio_con_recuperacion(_comparador(ESCALON), "O1", F(3, 1000), A0, GBW,
                                           vsat=VSAT, t_rec=F(1, 2000))


def test_el_evento_y_la_espera(escalon):
    assert escalon.eventos == ((F(1, 500), "O1", F(10), F(1, 400)),)
    assert "1 salida(s)" in escalon.comprobaciones[-1]


@pytest.mark.parametrize("t", ["0", "0.000005", "0.00001", "0.001", "0.002", "0.0022",
                               "0.00249", "0.0025", "0.00251", "0.00252", "0.0029", "0.003"])
def test_la_salida_contra_la_forma_cerrada(escalon, t):
    esperado = _salida_escalon(t, mp.mpf("0.0005"))
    assert abs(mp.mpf(str(escalon.evalua(D(t)))) - esperado) < TOL, (t, esperado)


def test_sin_retardo_la_salida_baja_medio_milisegundo_antes(escalon):
    """t_rec = 0 es `transitorio_con_limites`, y la curva tras soltarse es la misma
    desplazada t_rec (metamórfica y diferencial con el camino de siempre)."""
    sin = SO.transitorio_con_recuperacion(_comparador(ESCALON), "O1", F(3, 1000), A0, GBW,
                                          vsat=VSAT, t_rec=0)
    assert sin.eventos == ()
    _m, viejo = SO.transitorio_con_limites(_comparador(ESCALON), "O1", F(3, 1000), A0, GBW,
                                           vsat=VSAT)
    for t in ("0.001", "0.00201", "0.0021"):
        assert sin.evalua(D(t)) == viejo.evalua(D(t))
        assert abs(mp.mpf(str(sin.evalua(D(t)))) - _salida_escalon(t, 0)) < TOL
    for dt in ("0.000003", "0.00001", "0.000019"):
        a = sin.evalua(D("0.002") + D(dt))
        b = escalon.evalua(D("0.0025") + D(dt))
        assert abs(a - b) < D("1e-40")
    # y difieren donde deben: a 2,2 ms sin retardo ya está en −10 V; con él, en +10 V
    assert sin.evalua(D("0.0022")) == -10 and escalon.evalua(D("0.0022")) == 10


def test_el_estado_de_la_carga_pasa_por_la_espera():
    """v de C2 (R2 = 1 kΩ, C2 = 0,5 µF: τ₂ = 0,5 ms) por su EDO a mano, fase a fase."""
    r = SO.transitorio_con_recuperacion(_comparador(ESCALON, carga=True), "O1", F(3, 1000),
                                        A0, GBW, vsat=VSAT, t_rec=F(1, 2000),
                                        observa=["C2"])
    tau2 = mp.mpf("0.0005")
    suelta = mp.mpf("0.0025")
    # (inicio, K, A, α): la salida vale K + A·e^{−α·(t − inicio)} en la fase
    fases = [(mp.mpf(0), mp.mpf(1000), mp.mpf(-1000), 1 / _tau()),
             (_t1(), mp.mpf(10), mp.mpf(0), mp.mpf(0)),
             (suelta, mp.mpf(-1000), mp.mpf(1010), 1 / _tau()),
             (suelta + _t_sube(), mp.mpf(-10), mp.mpf(0), mp.mpf(0))]

    def vn(t):
        t = mp.mpf(t)
        v = mp.mpf(0)
        for k, (ini, kk, a, al) in enumerate(fases):
            fin = fases[k + 1][0] if k + 1 < len(fases) else None
            hasta = t if fin is None or t < fin else fin
            dt = hasta - ini
            part = a / (1 - al * tau2)
            v = kk + part * mp.exp(-al * dt) + (v - kk - part) * mp.exp(-dt / tau2)
            if fin is None or t < fin:
                return v
    for t in ("0.000008", "0.0004", "0.0019", "0.0023", "0.0025", "0.00251", "0.0026", "0.003"):
        assert abs(mp.mpf(str(r.evalua(D(t), "C2"))) - vn(t)) < TOL, t
    # la salida es la misma que sin carga (la E de salida aísla)
    assert abs(mp.mpf(str(r.evalua(D("0.00251")))) - _salida_escalon("0.00251", mp.mpf("0.0005"))) < TOL
    with pytest.raises(EntradaInvalida, match="no se pidió"):
        SO.transitorio_con_recuperacion(_comparador(ESCALON), "O1", F(1, 1000), A0, GBW,
                                        vsat=VSAT, t_rec=F(1, 2000)).evalua(D("0.0005"), "C2")


def test_dos_salidas_una_de_cada_limite():
    """Pulso +1 → −1 V en 1 ms y de vuelta en 2,5 ms: espera en +10 V hasta 1,5 ms,
    baja a −10 V, espera en −10 V desde 2,5 hasta 3 ms y vuelve a subir."""
    onda = {"type": "pulse", "v1": q("1 V"), "v2": q("-1 V"), "td": D("0.001"), "tr": D(0),
            "tf": D(0), "width": D("0.0015"), "period": D(1)}
    r = SO.transitorio_con_recuperacion(_comparador(onda), "O1", F(32, 10000), A0, GBW,
                                        vsat=VSAT, t_rec=F(1, 2000))
    assert r.eventos == ((F(1, 1000), "O1", F(10), F(3, 2000)),
                         (F(5, 2000), "O1", F(-10), F(3, 1000)))

    def mano(t):
        t = mp.mpf(t)
        if t < _t1():
            return 1000 * (1 - mp.exp(-t / _tau()))
        if t < mp.mpf("0.0015"):
            return mp.mpf(10)
        if t < mp.mpf("0.003"):
            return max(-1000 + 1010 * mp.exp(-(t - mp.mpf("0.0015")) / _tau()), mp.mpf(-10))
        return min(1000 - 1010 * mp.exp(-(t - mp.mpf("0.003")) / _tau()), mp.mpf(10))
    for t in ("0.0012", "0.0015", "0.00151", "0.002", "0.0027", "0.003", "0.00301", "0.0031"):
        assert abs(mp.mpf(str(r.evalua(D(t)))) - mano(t)) < TOL, t


def test_si_la_entrada_vuelve_durante_la_espera_la_salida_no_se_mueve():
    """Un hueco de 0,2 ms (más corto que t_rec) en la sobreexcitación: con retardo
    la salida no deja el Vsat; sin él, cae hasta −10 V."""
    onda = {"type": "pulse", "v1": q("1 V"), "v2": q("-1 V"), "td": D("0.001"), "tr": D(0),
            "tf": D(0), "width": D("0.0002"), "period": D(1)}
    con = SO.transitorio_con_recuperacion(_comparador(onda), "O1", F(2, 1000), A0, GBW,
                                          vsat=VSAT, t_rec=F(1, 2000))
    assert len(con.eventos) == 1
    for t in ("0.00101", "0.0011", "0.0012", "0.0013", "0.0015", "0.0019"):
        assert con.evalua(D(t)) == 10
    sin = SO.transitorio_con_recuperacion(_comparador(onda), "O1", F(2, 1000), A0, GBW,
                                          vsat=VSAT, t_rec=0)
    assert sin.evalua(D("0.0011")) == -10


def test_rechazos():
    red = _comparador(ESCALON)
    with pytest.raises(EntradaInvalida, match="t_rec ≥ 0"):
        SO.transitorio_con_recuperacion(red, "O1", F(1, 1000), A0, GBW, vsat=VSAT, t_rec=-1)
    with pytest.raises(EntradaInvalida, match="t_fin > 0"):
        SO.transitorio_con_recuperacion(red, "O1", 0, A0, GBW, vsat=VSAT, t_rec=1)
    with pytest.raises(EntradaInvalida, match="exige GBW"):
        SO.transitorio_con_recuperacion(red, "O1", F(1, 1000), A0, None, vsat=VSAT, t_rec=1)
    with pytest.raises(EntradaInvalida, match="no es un O"):
        SO.transitorio_con_recuperacion(red, "O9", F(1, 1000), A0, GBW, vsat=VSAT, t_rec=1)
    with pytest.raises(EntradaInvalida, match="observa"):
        SO.transitorio_con_recuperacion(red, "O1", F(1, 1000), A0, GBW, vsat=VSAT, t_rec=1,
                                        observa=["C77"])
    with pytest.raises(EntradaInvalida, match="condición inicial"):
        SO.transitorio_con_recuperacion(red, "O1", F(1, 1000), A0, GBW, vsat=VSAT, t_rec=1,
                                        iniciales={"L5": 1})


def test_el_macromodelo_en_espera_quita_la_c_y_los_dos_diodos():
    m = SO.con_limites(_comparador(ESCALON), A0, GBW, vsat=VSAT)
    nudo, c_sujeta, pareja = m.sujeciones["O1"]
    assert nudo == "O1_c" and c_sujeta == m.polos["O1"]
    assert [v for _d, v in pareja] == [F(10), F(-10)]
    circ, modelos = SO._en_espera(m, {"O1": (F(1), F(-10))})
    refs = {c.ref for c in circ.components}
    assert c_sujeta not in refs and not ({d for d, _v in pareja} & refs)
    assert modelos == {}
    fuente = next(c for c in circ.components if c.type == "V" and c.pins["+"] == "O1_c")
    assert fuente.value.to_base() == -10
    # sin nadie en espera, el circuito es el mismo objeto
    assert SO._en_espera(m, {})[0] is m.circuito
