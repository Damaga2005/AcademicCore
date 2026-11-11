# SPDX-License-Identifier: MIT
"""L2 (2026-11-10, decimoséptima tanda): régimen permanente de **gran señal** con
diodos a tramos (`fasores_gran_senal.solve_gran_senal`): media, eficaz, armónicos
y distorsión. Antes una onda sobre un diodo se rehusaba en fasores.

Oráculos **independientes** del motor:

* las series de Fourier de libro del rectificador ideal de media onda
  (Vm/π + Vm/2·sin φ − 2Vm/π·Σ cos(kφ)/(k² − 1), k par) y de onda completa
  (2Vm/π − 4Vm/π·Σ cos(kφ)/(k² − 1)), escritas a mano;
* la función x(φ) **a mano** (divisor con Vγ, recortador de dos niveles, Zener) y
  `mpmath.quad` con sus quiebres para la media, el eficaz y cada coeficiente;
* con condensador: media onda con Rs y filtro RC resuelta **por tiro** sobre los
  dos instantes de conmutación con las formas cerradas de cada fase
  (`mpmath.findroot`; el arranque sale de un Euler en coma flotante propio) y
  `mpmath.quad`: no usa ni el transitorio ni el cierre periódico del motor;
* metamórficas: `td` no cambia los coeficientes; va → −va los multiplica por
  (−1)^k.

Desde la decimoctava tanda, con el filtro RC también una salida que no es variable
de estado (los nudos o y d contra el mismo tiro a mano) y el subarmónico como
**metamórfica** (el régimen real escrito como bloque de dos periodos: fundamental
f/2, impares nulos). Shockley, transistores, varias fuentes, pulsos, una L y
varios almacenadores están en `test_circuits_fasores_gran_senal_general.py`.

No cubre: un subarmónico verdadero (no hay aquí un circuito que lo dé), ni más
topologías que las de aquí. La histéresis y la discrepancia del segundo camino se
prueban **inyectándolas** (no hay aquí un circuito que las produzca).
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction as F

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import fasores_gran_senal as G
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.units import parse_quantity as q

TOL = mp.mpf("1e-42")


@pytest.fixture(autouse=True)
def _precision():
    with mp.workdps(50):
        yield


def _mp(x) -> mp.mpf:
    return mp.mpf(str(x))


def seno(va, f="50", vo="0", td="0", unidad="V"):
    return {"wave": {"type": "sine", "vo": q(f"{vo} {unidad}"), "va": q(f"{va} {unidad}"),
                     "freq": D(f), "td": D(td)}}


def ideal(ref):
    return ModeloDiodo(ref, kind="IDEAL", vgamma=F(0))


def vgamma(ref, vg=F(7, 10)):
    return ModeloDiodo(ref, kind="VGAMMA", vgamma=vg)


def _fourier(f, quiebres, n):
    """(media, eficaz, [(a_k, b_k)]) de f(φ) en [0, 2π] por `mp.quad` con quiebres."""
    pts = sorted({mp.mpf(0), 2 * mp.pi, *[x for x in quiebres if 0 < x < 2 * mp.pi]})
    media = mp.quad(f, pts) / (2 * mp.pi)
    eficaz = mp.sqrt(mp.quad(lambda p: f(p) ** 2, pts) / (2 * mp.pi))
    arm = [(mp.quad(lambda p: f(p) * mp.cos(k * p), pts) / mp.pi,
            mp.quad(lambda p: f(p) * mp.sin(k * p), pts) / mp.pi) for k in range(1, n + 1)]
    return media, eficaz, arm


def _compara(r, media, eficaz, arm, tol=TOL):
    assert abs(_mp(r.media) - media) < tol, ("media", r.media, media)
    assert abs(_mp(r.eficaz) - eficaz) < tol, ("eficaz", r.eficaz, eficaz)
    assert [h.k for h in r.armonicos] == list(range(1, len(arm) + 1))
    for h, (a, b) in zip(r.armonicos, arm):
        assert abs(_mp(h.a) - a) < tol and abs(_mp(h.b) - b) < tol, (h.k, h.a, a, h.b, b)


# --------------------------------------------------------------------------- #
# Sin almacenadores
# --------------------------------------------------------------------------- #

def media_onda(onda, modelo=None, rs=None):
    c = Circuit("mo")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, onda))
    if rs:
        c.add(Component("D1", "D", None, {"A": "s", "K": "d"}))
        c.add(Component("R2", "R", q(f"{rs} ohm"), {"1": "d", "2": "o"}))
    else:
        c.add(Component("D1", "D", None, {"A": "s", "K": "o"}))
    c.add(Component("R1", "R", q("100 ohm"), {"1": "o", "2": "0"}))
    return c, {"D1": modelo or ideal("D1")}


def test_media_onda_ideal_la_serie_de_libro():
    c, m = media_onda(seno(10))
    r = G.solve_gran_senal(c, m, "o", 8)
    vm = mp.mpf(10)
    arm = [((-2 * vm / (mp.pi * (k * k - 1)) if k % 2 == 0 else mp.mpf(0)),
            (vm / 2 if k == 1 else mp.mpf(0))) for k in range(1, 9)]
    _compara(r, vm / mp.pi, vm / 2, arm, mp.mpf("1e-45"))
    assert r.metodo == "caracteristica" and not r.exacto and r.ref_entrada == "V1"
    # THD a mano por Parseval: Σ_{k≥2} c_k² = 2(Vm²/4 − Vm²/π²) − Vm²/4
    thd = mp.sqrt(2 * (vm ** 2 / 4 - vm ** 2 / mp.pi ** 2) - vm ** 2 / 4) / (vm / 2)
    assert abs(_mp(r.distorsion) - thd) < mp.mpf("1e-45")
    # los dos tramos de la característica, exactos
    assert [(t[0], t[1], t[2], t[3], t[4]) for t in r.tramos] == [
        (F(-10), F(0), {"D1": "OFF"}, F(0), F(0)), (F(0), F(10), {"D1": "ON"}, F(0), F(1))]
    # la onda, no la serie: 10 V en la cresta, 0 en el semiciclo negativo
    assert abs(_mp(r.evalua(F(1, 200))) - 10) < mp.mpf("1e-45")
    assert r.evalua(F(3, 200)) == 0
    # y la serie truncada es la suma de sus términos
    t = F(1, 300)
    phi = 2 * mp.pi * 50 * mp.mpf(1) / 300
    suma = vm / mp.pi + sum(a * mp.cos(k * phi) + b * mp.sin(k * phi)
                            for k, (a, b) in enumerate(arm, 1))
    assert abs(_mp(r.serie(t)) - suma) < mp.mpf("1e-44")


def puente(onda):
    """Puente de cuatro diodos ideales; la carga entre p y n (salida diferencial)."""
    c = Circuit("puente")
    c.add(Component("V1", "V", q("0 V"), {"+": "a", "-": "0"}, onda))
    c.add(Component("D1", "D", None, {"A": "a", "K": "p"}))
    c.add(Component("D2", "D", None, {"A": "0", "K": "p"}))
    c.add(Component("D3", "D", None, {"A": "n", "K": "a"}))
    c.add(Component("D4", "D", None, {"A": "n", "K": "0"}))
    c.add(Component("R1", "R", q("50 ohm"), {"1": "p", "2": "n"}))
    return c, {f"D{i}": ideal(f"D{i}") for i in range(1, 5)}


def test_onda_completa_en_puente_la_serie_de_libro():
    c, m = puente(seno(12, f="60"))
    r = G.solve_gran_senal(c, m, ("p", "n"), 6)
    vm = mp.mpf(12)
    arm = [((-4 * vm / (mp.pi * (k * k - 1)) if k % 2 == 0 else mp.mpf(0)), mp.mpf(0))
           for k in range(1, 7)]
    _compara(r, 2 * vm / mp.pi, vm / mp.sqrt(2), arm, mp.mpf("1e-45"))
    assert r.salida == "p−n"
    # no hay fundamental: la distorsión no está definida (no se divide por ~0)
    assert abs(r.armonicos[0].amplitud) < D("1e-45")


def test_media_onda_con_vgamma_rs_offset_y_td_contra_quad():
    # x = (vi − Vγ)·R1/(R1 + R2) si vi > Vγ; vi = 2 + 5·sin φ
    c, m = media_onda(seno(5, f="1000", vo="2", td="0.0002"), vgamma("D1"), rs="25")
    r = G.solve_gran_senal(c, m, "o", 7)
    g = mp.mpf("0.7")

    def f(p):
        vi = 2 + 5 * mp.sin(p)
        return (vi - g) * 100 / 125 if vi > g else mp.mpf(0)

    a1 = mp.asin((g - 2) / 5)
    _compara(r, *_fourier(f, [a1 + 2 * mp.pi, mp.pi - a1], 7))
    assert r.td == D("0.0002")
    # la onda en el tiempo lleva td: en t = td, φ = 0 y vi = 2
    assert abs(_mp(r.evalua(F("0.0002"))) - (2 - g) * 100 / 125) < mp.mpf("1e-45")


def recortador(onda):
    """R serie y dos ramas diodo + batería: recorta en +3,7 V y −2,7 V."""
    c = Circuit("rec")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, onda))
    c.add(Component("R1", "R", q("1000 ohm"), {"1": "s", "2": "o"}))
    c.add(Component("D1", "D", None, {"A": "o", "K": "x"}))
    c.add(Component("V2", "V", q("3 V"), {"+": "x", "-": "0"}))
    c.add(Component("D2", "D", None, {"A": "y", "K": "o"}))
    c.add(Component("V3", "V", q("-2 V"), {"+": "y", "-": "0"}))
    return c, {"D1": vgamma("D1"), "D2": vgamma("D2")}


def _f_recortador(va):
    return lambda p: max(mp.mpf("-2.7"), min(mp.mpf("3.7"), va * mp.sin(p)))


def test_recortador_de_dos_niveles_contra_quad():
    c, m = recortador(seno(10))
    r = G.solve_gran_senal(c, m, "o", 9)
    a1, a2 = mp.asin(mp.mpf("0.37")), mp.asin(mp.mpf("0.27"))
    _compara(r, *_fourier(_f_recortador(10), [a1, mp.pi - a1, mp.pi + a2, 2 * mp.pi - a2], 9))
    assert len(r.tramos) == 3
    assert [t[4] for t in r.tramos] == [F(0), F(1), F(0)]     # plano, sigue, plano
    # amplitud por debajo de los dos niveles: no recorta, seno puro, distorsión 0
    c, m = recortador(seno(2))
    r = G.solve_gran_senal(c, m, "o", 4)
    assert len(r.tramos) == 1 and abs(_mp(r.armonicos[0].b) - 2) < mp.mpf("1e-45")
    assert abs(r.media) < D("1e-45") and abs(r.distorsion) < D("1e-20")


def test_zener_en_paralelo_contra_quad():
    # R serie y Zener a masa (cátodo en o): x = clamp(vi, −0,7, 5,1)
    c = Circuit("z")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, seno(8, vo="1")))
    c.add(Component("R1", "R", q("220 ohm"), {"1": "s", "2": "o"}))
    c.add(Component("D1", "D", None, {"A": "0", "K": "o"}))
    m = {"D1": ModeloDiodo("D1", "ZENER", F(7, 10), F(0), F(51, 10))}
    r = G.solve_gran_senal(c, m, "o", 6)

    def f(p):
        return max(mp.mpf("-0.7"), min(mp.mpf("5.1"), 1 + 8 * mp.sin(p)))

    a1, a2 = mp.asin(mp.mpf("4.1") / 8), mp.asin(mp.mpf("-1.7") / 8)
    _compara(r, *_fourier(f, [a1, mp.pi - a1, mp.pi - a2, 2 * mp.pi + a2], 6))
    assert [t[2]["D1"] for t in r.tramos] == ["ON", "OFF", "BRK"]


def test_fuente_de_corriente_y_salida_que_no_cruza_rupturas():
    # I1 = 2 + 1·sin φ mA sobre R ‖ (D + R): el diodo conduce siempre (una recta)
    c = Circuit("i")
    c.add(Component("I1", "I", q("0 A"), {"+": "o", "-": "0"}, seno("0.001", vo="0.002",
                                                                    unidad="A")))
    c.add(Component("R1", "R", q("1000 ohm"), {"1": "o", "2": "0"}))
    c.add(Component("D1", "D", None, {"A": "o", "K": "d"}))
    c.add(Component("R2", "R", q("1000 ohm"), {"1": "d", "2": "0"}))
    r = G.solve_gran_senal(c, {"D1": vgamma("D1")}, "o", 3)
    # ON: v/1000 + (v − 0,7)/1000 = i  →  v = 500·i + 0,35
    assert len(r.tramos) == 1 and r.tramos[0][3:] == (F(35, 100), F(500))
    assert abs(_mp(r.media) - mp.mpf("1.35")) < mp.mpf("1e-45")
    assert abs(_mp(r.armonicos[0].b) - mp.mpf("0.5")) < mp.mpf("1e-45")
    assert abs(r.armonicos[1].amplitud) < D("1e-45") and abs(r.distorsion) < D("1e-20")


def test_metamorficas_td_y_signo_de_la_amplitud():
    c0, m = recortador(seno(10))
    base = G.solve_gran_senal(c0, m, "o", 6)
    # td desplaza la onda en el tiempo; los coeficientes van en φ = 2πf(t − td)
    c1, _ = recortador(seno(10, td="0.003"))
    con_td = G.solve_gran_senal(c1, m, "o", 6)
    # va → −va es φ → φ + π: a_k y b_k por (−1)^k
    c2, _ = recortador(seno(-10))
    neg = G.solve_gran_senal(c2, m, "o", 6)
    assert abs(base.media - con_td.media) < D("1e-45") > abs(base.media - neg.media)
    assert abs(base.eficaz - neg.eficaz) < D("1e-45")
    for h0, h1, h2 in zip(base.armonicos, con_td.armonicos, neg.armonicos):
        assert abs(h0.a - h1.a) < D("1e-45") and abs(h0.b - h1.b) < D("1e-45")
        # el signo sin multiplicar: un producto de Decimal redondea a 28 cifras
        a2, b2 = (h2.a, h2.b) if h0.k % 2 == 0 else (h2.a.copy_negate(), h2.b.copy_negate())
        assert abs(h0.a - a2) < D("1e-45") and abs(h0.b - b2) < D("1e-45")
    assert abs(base.evalua(F("0.001")) - con_td.evalua(F("0.004"))) < D("1e-45")
    assert abs(base.serie(F("0.001")) - con_td.serie(F("0.004"))) < D("1e-44")
    assert abs(base.serie(F("0.001")) - con_td.serie(F("0.001"))) > D("0.1")


def test_rechazos():
    c, m = media_onda(seno(10))
    lineal = Circuit("lineal")
    lineal.add(Component("V1", "V", q("0 V"), {"+": "o", "-": "0"}, seno(1)))
    lineal.add(Component("R1", "R", q("1 ohm"), {"1": "o", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="sin diodos ni transistores"):
        G.solve_gran_senal(lineal, {}, "o")
    # (decimoctava tanda) sin modelo a tramos el diodo va por Shockley: sin Is, n, Vt
    with pytest.raises(EntradaInvalida, match="diodos sin modelo"):
        G.solve_gran_senal(c, {}, "o")
    with pytest.raises(EntradaInvalida, match="entero ≥ 1"):
        G.solve_gran_senal(c, m, "o", 0)
    with pytest.raises(EntradaInvalida, match="sin almacenadores no hay estado"):
        G.solve_gran_senal(c, m, "o", 3, estado=object())
    with pytest.raises(EntradaInvalida, match="no se resuelve|no fija"):
        G.solve_gran_senal(c, m, "no_existe", 3)
    # D1 sin modelo a tramos cuenta como Shockley: mezcla con el D9 a tramos. Desde
    # la decimonovena tanda la mezcla sin almacenadores se resuelve; aquí D1 no
    # tiene Is, n, Vt y es eso lo que se rehúsa
    with pytest.raises(EntradaInvalida, match="diodos sin modelo"):
        G.solve_gran_senal(c, {"D9": ideal("D9")}, "o")
    sin_onda, _ = media_onda({})
    with pytest.raises(EntradaInvalida, match="sin fuente con onda"):
        G.solve_gran_senal(sin_onda, m, "o")
    cero, _ = media_onda(seno(0))
    with pytest.raises(EntradaInvalida, match="amplitud 0"):
        G.solve_gran_senal(cero, m, "o")
    # (decimoctava tanda) un pulso o dos fuentes con onda ya no se rehúsan (van por
    # el muestreo: `test_circuits_fasores_gran_senal_general.py`); una onda que no se
    # repite, sí
    expo, _ = media_onda({"wave": {"type": "exp", "v1": q("0 V"), "v2": q("5 V"),
                                   "td1": D(0), "tau1": D("0.1"), "td2": D(1),
                                   "tau2": D("0.1")}})
    with pytest.raises(EntradaInvalida, match="no se repite"):
        G.solve_gran_senal(expo, m, "o")
    tr, _ = media_onda(seno(10))
    tr.add(Component("M1", "M", None, {"D": "o", "G": "s", "S": "0", "B": "0"}))
    # (decimonovena tanda) la mezcla con transistores ya no se rehúsa por serlo
    # (`test_circuits_fasores_gran_senal_mixto.py`); este M1 no tiene modelo
    with pytest.raises(Exception):
        G.solve_gran_senal(tr, m, "o")
    r = G.solve_gran_senal(c, m, "o", 2)
    with pytest.raises(EntradaInvalida, match="float"):
        r.evalua(0.1)
    with pytest.raises(EntradaInvalida, match="float"):
        r.serie(0.1)


def test_histeresis_inyectada_se_rehusa(monkeypatch):
    """Una característica que salta en una ruptura (histéresis) no es el régimen: se
    inyecta el salto en α del segundo tramo (no hay aquí un circuito que lo dé)."""
    c, m = media_onda(seno(10))
    real = G._afin

    def con_salto(circ, mod, ref, salida, est, x):
        a, b = real(circ, mod, ref, salida, est, x)
        return (a + (F(1, 1000) if est == {"D1": "ON"} else 0), b)

    monkeypatch.setattr(G, "_afin", con_salto)
    with pytest.raises(EntradaInvalida, match="salta en vi"):
        G.solve_gran_senal(c, m, "o", 3)


def test_estado_de_partida_no_unico_inyectado_se_rehusa(monkeypatch):
    from academic_core.domain.circuits.circuits import tramos as TR
    c, m = media_onda(seno(10))
    real = TR.solve_piecewise

    def ambiguo(circ, mod, *a, **k):
        s = real(circ, mod, *a, **k)
        s.alternativas = 1
        return s

    monkeypatch.setattr(TR, "solve_piecewise", ambiguo)
    with pytest.raises(EntradaInvalida, match="no es único"):
        G.solve_gran_senal(c, m, "o", 3)


def test_segundo_camino_inyectado_falla_cerrado(monkeypatch):
    """Si `solve_piecewise` decide otro estado en un punto del periodo, no se da nada."""
    from academic_core.domain.circuits.circuits import tramos as TR
    c, m = media_onda(seno(10))
    real = TR.solve_piecewise
    llamadas = []

    def otro(circ, mod, *a, **k):
        llamadas.append(1)
        s = real(circ, mod, *a, **k)
        if len(llamadas) > 1:                       # la primera fija el estado de partida
            s.estados = {"D1": "OFF"}
        return s

    monkeypatch.setattr(TR, "solve_piecewise", otro)
    with pytest.raises(InvarianteRota, match="discrepan"):
        G.solve_gran_senal(c, m, "o", 3)


# --------------------------------------------------------------------------- #
# Con almacenadores
# --------------------------------------------------------------------------- #

def test_gauss_legendre():
    for n in G.ORDENES:
        xs, ws = G._gauss_legendre(n)
        assert len(xs) == len(ws) == n and all(-1 < x < 1 for x in xs)
        with mp.workdps(60):
            assert abs(sum(_mp(w) for w in ws) - 2) < mp.mpf("1e-55")
            # exacta hasta grado 2n − 1: ∫x^(2n−2) = 2/(2n − 1), ∫x^(2n−1) = 0
            g = 2 * n - 2
            assert abs(sum(_mp(w) * _mp(x) ** g for x, w in zip(xs, ws))
                       - mp.mpf(2) / (g + 1)) < mp.mpf("1e-55")
            assert abs(sum(_mp(w) * _mp(x) ** (g + 1) for x, w in zip(xs, ws))) < mp.mpf("1e-55")
            # y no lo es en grado 2n (si lo fuera, no serían los nudos de orden n)
            assert abs(sum(_mp(w) * _mp(x) ** (g + 2) for x, w in zip(xs, ws))
                       - mp.mpf(2) / (g + 3)) > mp.mpf("1e-40")


# enteros y racionales: un `mp.mpf("0.7")` creado aquí iría a 15 cifras (la
# precisión de mpmath al importar), y el oráculo se quedaría en 10⁻¹⁷
R1, R2, CAP, VM = 1, 2, 1, 10
VG_Q, FREC_Q = F(7, 10), F(1, 2)


TD_Q = F(1, 4)


def filtro():
    """Media onda con Rs y filtro: V1 → D1 → R1 → o, C1 ‖ R2 de o a masa; T = 2 s,
    con td = 0,25 s (la referencia de fase de los coeficientes no es t = 0)."""
    c = Circuit("filtro")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, seno(VM, f="0.5", td="0.25")))
    c.add(Component("D1", "D", None, {"A": "s", "K": "d"}))
    c.add(Component("R1", "R", q(f"{R1} ohm"), {"1": "d", "2": "o"}))
    c.add(Component("C1", "C", q(f"{CAP} F"), {"1": "o", "2": "0"}))
    c.add(Component("R2", "R", q(f"{R2} ohm"), {"1": "o", "2": "0"}))
    return c, {"D1": vgamma("D1")}


@pytest.fixture(scope="module")
def cierre_filtro():
    """El transitorio con diodos del filtro, **del motor**, una sola vez (2,5 min): las
    pruebas de abajo se lo devuelven a `solve_gran_senal` por un espía que comprueba
    que lo pide con estos mismos argumentos."""
    from academic_core.domain.circuits.circuits import transitorio as T
    c, m = filtro()
    est = T.EstadoInicial("valores", valores={"C1": F(0)})
    return T.solve_con_diodos([T.Tramo(c, F(0), None)], "C1", m, est)


def _con_cierre(monkeypatch, sol):
    from academic_core.domain.circuits.circuits import transitorio as T
    vistos = []

    def espia(tramos, ref, modelos, estado, traza=None):
        vistos.append((tramos, ref, modelos, estado))
        return sol

    monkeypatch.setattr(T, "solve_con_diodos", espia)
    return vistos


def _oraculo_filtro():
    """El régimen por tiro. ON (vs − Vγ > v): C·v' = (vs − Vγ − v)/R1 − v/R2, lineal con
    seno: forma cerrada desde (t_on, v_on = vs(t_on) − Vγ). OFF: v = v_off·e^(−(t −
    t_off)/(R2·C)). Incógnitas t_on y t_off: i_D(t_off) = 0 y, un periodo después,
    la descarga llega a vs(t_on + T) − Vγ. Devuelve (v(t), t_on, t_off, T)."""
    import math
    VG = mp.mpf(VG_Q.numerator) / VG_Q.denominator
    FREC = mp.mpf(FREC_Q.numerator) / FREC_Q.denominator
    w = 2 * mp.pi * FREC
    per = 1 / FREC
    a = mp.mpf(1) / (R1 * CAP) + mp.mpf(1) / (R2 * CAP)        # v' = −a·v + (vs − Vγ)/(R1·C)
    k = mp.mpf(1) / (R1 * CAP)

    td = mp.mpf(TD_Q.numerator) / TD_Q.denominator

    def vs(t):
        return VM * mp.sin(w * (t - td))

    def particular(t):
        # de −a·v + k·(VM·sin wt − Vγ)
        x = w * (t - td)
        return k * VM * (a * mp.sin(x) - w * mp.cos(x)) / (a * a + w * w) - k * VG / a

    def v_on(t, t_on):
        return particular(t) + (vs(t_on) - VG - particular(t_on)) * mp.exp(-a * (t - t_on))

    def ecuaciones(t_on, t_off):
        v_off = v_on(t_off, t_on)
        return (vs(t_off) - VG - v_off,
                v_off * mp.exp(-(t_on + per - t_off) / (R2 * CAP)) - (vs(t_on + per) - VG))

    # arranque: Euler propio en coma flotante, 40 periodos
    h, v, t, on, cambios = 1e-4, 0.0, 0.0, False, []
    ww, pp = float(w), float(per)
    while t < 40 * pp:
        src = float(VM) * math.sin(ww * (t - float(TD_Q))) - 0.7
        ahora = src > v
        if ahora != on and t > 38 * pp:
            cambios.append((t, ahora))
        on = ahora
        v += h * ((src - v) / (R1 * CAP) * on - v / (R2 * CAP))
        t += h
    t_on0 = next(tt for tt, e in cambios if e)
    t_off0 = next(tt for tt, e in cambios if not e and tt > t_on0)
    t_on, t_off = mp.findroot(ecuaciones, (mp.mpf(t_on0), mp.mpf(t_off0)), tol=mp.mpf("1e-90"))
    v_off = v_on(t_off, t_on)

    def v(t):
        tau = t_on + mp.fmod(t - t_on, per)
        if tau < t_on:
            tau += per
        if tau <= t_off:
            return v_on(tau, t_on)
        return v_off * mp.exp(-(tau - t_off) / (R2 * CAP))

    return v, t_on, t_off, per


def test_media_onda_con_filtro_rc_contra_el_tiro(monkeypatch, cierre_filtro):
    c, m = filtro()
    vistos = _con_cierre(monkeypatch, cierre_filtro)
    r = G.solve_gran_senal(c, m, "C1", 5)
    # el transitorio se pidió como lo resolvió el fixture: un tramo sin final desde
    # 0, la ref, los modelos y reposo
    (tramos, ref, modelos, estado), = vistos
    assert len(tramos) == 1 and tramos[0].circuito is c and tramos[0].t_fin is None
    assert (ref, modelos, estado.kind, estado.valores) == ("C1", m, "valores", {"C1": F(0)})
    assert r.metodo == "transitorio" and r.salida == "C1" and r.td == D("0.25")
    assert r.error_estimado is not None and r.error_estimado < D("1e-25")
    v, t_on, t_off, per = _oraculo_filtro()
    w = 2 * mp.pi / per
    td = mp.mpf(1) / 4
    pts = [t_on, t_off, t_on + per]
    tol = mp.mpf("1e-20")              # el cierre del motor va a 10⁻²⁵ relativo
    media = mp.quad(v, pts) / per
    eficaz = mp.sqrt(mp.quad(lambda t: v(t) ** 2, pts) / per)
    arm = [(2 * mp.quad(lambda t: v(t) * mp.cos(k * w * (t - td)), pts) / per,
            2 * mp.quad(lambda t: v(t) * mp.sin(k * w * (t - td)), pts) / per)
           for k in range(1, 6)]
    _compara(r, media, eficaz, arm, tol)
    # la onda del régimen, en cualquier t (también antes del cierre y mucho después)
    for t in ("0", "0.3", "1.1", "250.7"):
        assert abs(_mp(r.evalua(F(t))) - v(mp.mpf(t))) < tol, t
    # con todos los armónicos (Parseval con el eficaz), no con los 5
    c1 = mp.sqrt(arm[0][0] ** 2 + arm[0][1] ** 2)
    thd = mp.sqrt(2 * (eficaz ** 2 - media ** 2) - c1 ** 2) / c1
    assert abs(_mp(r.distorsion) - thd) < mp.mpf("1e-18")
    # hay rizado y diodo que conmuta: no es un DC ni un seno
    assert r.distorsion > D("0.1") and D(2) < r.media < D(4)
    # un estado inicial dado llega al transitorio tal cual
    from academic_core.domain.circuits.circuits import transitorio as T
    dado = T.EstadoInicial("valores", valores={"C1": F(3)})
    G.solve_gran_senal(c, m, "C1", 1, estado=dado)
    assert vistos[-1][3] is dado


def test_la_cuadratura_que_no_cierra_se_rehusa(monkeypatch, cierre_filtro):
    c, m = filtro()
    _con_cierre(monkeypatch, cierre_filtro)
    monkeypatch.setattr(G, "ORDENES", (3, 56))
    with pytest.raises(InvarianteRota, match="la cuadratura no cierra"):
        G.solve_gran_senal(c, m, "C1", 3)


class _Desplazada:
    """Un periodo de la solución del motor corrido T hacia delante (mismo régimen)."""

    class _Tr:
        def __init__(self, tr, dt):
            self.t_ini, self.t_fin, self.estados = tr.t_ini + dt, tr.t_fin + dt, tr.estados

    def __init__(self, sol, dt):
        self.sol, self.dt = sol, dt
        self.tramos = [self._Tr(tr, dt) for tr in sol.tramos]

    def evalua(self, t):
        from academic_core.domain.circuits.circuits.transitorio import _D
        return self.sol.evalua(_D(t) - _D(self.dt))


def test_sin_cierre_periodico_se_rehusa_y_el_subarmonico_se_da(monkeypatch, cierre_filtro):
    """El transitorio que sigue bajo demanda (sin régimen demostrado) se rehúsa. El
    que cierra cada q > 1 periodos se da desde la decimoctava tanda con fundamental
    f/q: aquí, **metamórfica**, el régimen real (de periodo T) escrito como un bloque
    de q = 2 periodos (el segundo, el primero corrido T) tiene que dar fundamental
    f/2, los armónicos impares nulos y el 2k igual al k del de periodo T (no hay aquí
    un circuito con un subarmónico verdadero)."""
    import copy
    import dataclasses
    c, m = filtro()
    cierre = cierre_filtro.tramos[-1]
    bloque = cierre.terminos[0]
    _con_cierre(monkeypatch, cierre_filtro)
    uno = G.solve_gran_senal(c, m, "C1", 3)
    (s0,) = bloque.sols
    doble = dataclasses.replace(bloque, sols=(s0, _Desplazada(s0, bloque.periodo)))
    sub = copy.copy(cierre_filtro)
    sub.tramos = cierre_filtro.tramos[:-1] + [dataclasses.replace(cierre, terminos=(doble,))]
    _con_cierre(monkeypatch, sub)
    dos = G.solve_gran_senal(c, m, "C1", 6)
    assert dos.q == 2 and uno.q == 1
    assert dos.frecuencia == uno.frecuencia / 2 and dos.periodo_fuentes == uno.periodo_fuentes
    tol = D("1e-25")
    assert abs(dos.media - uno.media) < tol and abs(dos.eficaz - uno.eficaz) < tol
    for k in range(1, 7):
        h = dos.armonicos[k - 1]
        if k % 2:
            assert abs(h.a) < tol and abs(h.b) < tol, k
        else:
            u = uno.armonicos[k // 2 - 1]
            assert abs(h.a - u.a) < tol and abs(h.b - u.b) < tol, k
    for t in ("0.3", "1.1", "3.7", "250.7"):
        assert abs(dos.evalua(F(t)) - uno.evalua(F(t))) < tol, t
    # sin cierre: el último tramo no lleva un bloque que se repita
    abierto = copy.copy(cierre_filtro)
    abierto.tramos = cierre_filtro.tramos[:-1] + [dataclasses.replace(cierre, terminos=(object(),))]
    _con_cierre(monkeypatch, abierto)
    with pytest.raises(EntradaInvalida, match="no cierra un régimen periódico"):
        G.solve_gran_senal(c, m, "C1", 3)


def test_con_almacenadores_una_salida_que_no_es_de_estado(monkeypatch, cierre_filtro):
    """(Decimoctava tanda) antes se rehusaba. El nudo o es la tensión de C1 (la misma
    onda por el DC del instante: diferencial entre los dos caminos) y el nudo d, entre
    el diodo y R1, es vs − Vγ con el diodo ON y v_C con él OFF (sin corriente en R1):
    contra el tiro a mano."""
    c, m = filtro()
    vistos = _con_cierre(monkeypatch, cierre_filtro)
    estado = G.solve_gran_senal(c, m, "C1", 4)
    nudo = G.solve_gran_senal(c, m, "o", 4)
    assert nudo.metodo == "transitorio_estado" and nudo.salida == "o"
    assert [v[1] for v in vistos] == ["C1", "C1"]      # un transitorio por almacenador
    tol = D("1e-30")
    assert abs(nudo.media - estado.media) < tol and abs(nudo.eficaz - estado.eficaz) < tol
    for h, g in zip(nudo.armonicos, estado.armonicos):
        assert abs(h.a - g.a) < tol and abs(h.b - g.b) < tol
    v, t_on, t_off, per = _oraculo_filtro()
    VG = mp.mpf(VG_Q.numerator) / VG_Q.denominator
    w = 2 * mp.pi / per
    td = mp.mpf(1) / 4

    def vd(t):
        tau = t_on + mp.fmod(t - t_on, per)
        if tau < t_on:
            tau += per
        if tau <= t_off:
            return VM * mp.sin(w * (tau - td)) - VG
        return v(tau)

    pts = [t_on, t_off, t_on + per]
    media = mp.quad(vd, pts) / per
    eficaz = mp.sqrt(mp.quad(lambda t: vd(t) ** 2, pts) / per)
    arm = [(2 * mp.quad(lambda t: vd(t) * mp.cos(k * w * (t - td)), pts) / per,
            2 * mp.quad(lambda t: vd(t) * mp.sin(k * w * (t - td)), pts) / per)
           for k in range(1, 5)]
    r = G.solve_gran_senal(c, m, "d", 4)
    _compara(r, media, eficaz, arm, mp.mpf("1e-20"))
    par = G.solve_gran_senal(c, m, ("d", "o"), 4)
    for t in ("0.3", "0.9", "1.6"):
        assert abs(_mp(r.evalua(F(t))) - vd(mp.mpf(t))) < mp.mpf("1e-20"), t
        assert abs(_mp(par.evalua(F(t))) - (vd(mp.mpf(t)) - v(mp.mpf(t)))) < mp.mpf("1e-20")
    with pytest.raises(EntradaInvalida, match="no se resuelve|no fija"):
        G.solve_gran_senal(c, m, "no_existe", 2)
