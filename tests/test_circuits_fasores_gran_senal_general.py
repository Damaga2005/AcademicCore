# SPDX-License-Identifier: MIT
"""L2 (2026-11-10, decimoctava tanda): la gran señal más allá de un seno sobre diodos
a tramos (`fasores_gran_senal.solve_gran_senal`): varias fuentes y ondas
periódicas que no son senos, Shockley y transistores, una L, varios almacenadores
y diodos, salidas que no son variables de estado, subarmónicos (en
`test_circuits_fasores_gran_senal.py`) y el tiro numérico con almacenadores.

Oráculos **independientes** del motor:

* Shockley sin almacenadores: la corriente por **Lambert W** de mpmath (forma
  cerrada) y `mpmath.quad`;
* MOSFET de fuente común: la ley cuadrática **a mano** en corte, saturación y
  tríodo (raíz de la cuadrática), con las fronteras en forma cerrada, y `quad`;
* dos senos sobre un diodo ideal y un pulso trapezoidal sobre un recortador: la
  función a mano (max/min de la entrada) con los cortes por `mpmath.findroot`;
* media onda con carga RL (libro): i = Vm/Z·[sin(φ − θ) + sin θ·e^(−φ/(ωτ))] hasta
  el ángulo de extinción β (`findroot`); dos ramas RL en paralelo (dos diodos y
  dos L) y el nudo entre el diodo y la L (salida que no es de estado);
* el tiro con Shockley y condensador: la EDO a mano integrada por `scipy` (Radau,
  rtol 10⁻¹², coma flotante) con el tiro por `brentq` sobre el mapa del periodo;
* diferencial: el muestreo contra el camino de la característica (dos caminos
  del motor) en la media onda con Vγ; metamórficas: `td` común y el orden de las
  fuentes.

No cubre: BJT y JFET (pasan por el mismo Newton de CI-9 que el MOSFET y el diodo,
sin oráculo propio aquí), la unicidad del punto de trabajo con Newton (no se
demuestra), un subarmónico verdadero (solo el inyectado), el tiro con más de un
almacenador o con transistores (se ejecuta, sin oráculo), ondas `sffm` y `am` en
estos caminos.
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
from academic_core.domain.circuits.units import Quantity, Unit
from academic_core.domain.circuits.units import parse_quantity as q


@pytest.fixture(autouse=True)
def _precision():
    with mp.workdps(50):
        yield


def _mp(x) -> mp.mpf:
    return mp.mpf(str(x))


def seno(va, f="50", vo="0", td="0"):
    return {"wave": {"type": "sine", "vo": q(f"{vo} V"), "va": q(f"{va} V"),
                     "freq": D(f), "td": D(td)}}


def ideal(ref):
    return ModeloDiodo(ref, kind="IDEAL", vgamma=F(0))


SH = {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("0.0258649 V")}


def _fourier_t(f, quiebres, per, n, tref=0):
    """(media, eficaz, [(a_k, b_k)]) de f(t) en [0, per] por `quad` con quiebres,
    φ = 2π(t − tref)/per."""
    per = mp.mpf(per)
    w = 2 * mp.pi / per
    pts = sorted({mp.mpf(0), per, *[x for x in quiebres if 0 < x < per]})
    media = mp.quad(f, pts) / per
    eficaz = mp.sqrt(mp.quad(lambda t: f(t) ** 2, pts) / per)
    arm = [(2 * mp.quad(lambda t: f(t) * mp.cos(k * w * (t - tref)), pts) / per,
            2 * mp.quad(lambda t: f(t) * mp.sin(k * w * (t - tref)), pts) / per)
           for k in range(1, n + 1)]
    return media, eficaz, arm


def _compara(r, media, eficaz, arm, tol):
    assert abs(_mp(r.media) - media) < tol, ("media", r.media, media)
    assert abs(_mp(r.eficaz) - eficaz) < tol, ("eficaz", r.eficaz, eficaz)
    assert len(r.armonicos) == len(arm)
    for h, (a, b) in zip(r.armonicos, arm):
        assert abs(_mp(h.a) - a) < tol, (h.k, "a", h.a, a)
        assert abs(_mp(h.b) - b) < tol, (h.k, "b", h.b, b)


def _raices(g, a, b, n=400):
    """Las raíces de g en (a, b): cambios de signo en una malla y `findroot`."""
    out = []
    xs = [a + (b - a) * mp.mpf(i) / n for i in range(n + 1)]
    for x0, x1 in zip(xs, xs[1:]):
        if g(x0) == 0:
            out.append(x0)
        elif g(x0) * g(x1) < 0:
            out.append(mp.findroot(g, (x0, x1), solver="anderson", tol=mp.mpf("1e-90")))
    return out


# --------------------------------------------------------------------------- #
# Sin almacenadores: Shockley y MOSFET por el Newton de CI-9
# --------------------------------------------------------------------------- #

def test_shockley_media_onda_contra_lambert_w():
    """vs = 5·sin(2π50t) → D (Shockley) → R = 1 kΩ. u = i + Is cumple
    vs + R·Is = R·u + nVt·ln(u/Is): u = (nVt/R)·W((Is·R/nVt)·e^((vs + R·Is)/nVt))."""
    c = Circuit("shockley")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, seno(5)))
    c.add(Component("D1", "D", None, {"A": "s", "K": "o"}, SH))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "o", "2": "0"}))
    r = G.solve_gran_senal(c, None, "o", 5)
    assert r.metodo == "muestreo" and not r.exacto and r.frecuencia == 50
    Is, nvt, R = mp.mpf("1e-14"), mp.mpf("0.0258649"), mp.mpf(1000)

    def vo(t):
        vs = 5 * mp.sin(2 * mp.pi * 50 * t)
        u = nvt / R * mp.lambertw(Is * R / nvt * mp.exp((vs + R * Is) / nvt)).real
        return R * (u - Is)

    # el diodo empieza a conducir hacia vs ≈ 0,5 V: quiebres suaves, en la malla
    media, eficaz, arm = _fourier_t(vo, [mp.mpf(k) / 1000 for k in range(1, 20)],
                                    mp.mpf(1) / 50, 5)
    tol = mp.mpf("1e-9")            # el Newton de CI-9 para con RTOL 10⁻⁹
    _compara(r, media, eficaz, arm, tol)
    for t in ("0.003", "0.011", "1.0174"):
        assert abs(_mp(r.evalua(F(t))) - vo(mp.mpf(t))) < tol, t
    # medido: 10⁻¹⁵ o menos (el Newton converge cuadrático); la cota es la del criterio
    assert r.error_estimado < D("1e-12")


KP_DIM, LAM_DIM, DIMLESS = (-2, -4, 6, 3, 0, 0, 0), (-1, -2, 3, 1, 0, 0, 0), (0,) * 7


def _nmos(d, g, s):
    return Component("M1", "M", None, {"D": d, "G": g, "S": s, "B": s}, {
        "polarity": "NMOS", "Kp": Quantity(D("0.002"), Unit("A/V2", "A", "", KP_DIM, D(1))),
        "Vto": q("1 V"), "Lambda": Quantity(D(0), Unit("1/V", "V", "", LAM_DIM, D(1))),
        "Phi": q("0.6 V"), "Gamma": Quantity(D(0), Unit("1", "1", "", DIMLESS, D(1)))})


def test_mosfet_fuente_comun_corte_saturacion_y_triodo_a_mano():
    """VDD = 10 V, RD = 2 kΩ, vGS = 2 + 1,5·sin φ (0,5 a 3,5 V), Kp = 2 mA/V², Vto = 1.
    Corte (vGS < 1): vD = 10. Saturación: vD = 10 − RD·Kp/2·vov² = 10 − 2·vov². Tríodo
    (vD < vov): 2·vD² − (1 + 4·vov)·vD + 10 = 0, la raíz menor. Frontera en vov = 2
    (vGS = 3)."""
    c = Circuit("cs")
    c.add(Component("V1", "V", q("10 V"), {"+": "dd", "-": "0"}))
    c.add(Component("V2", "V", q("0 V"), {"+": "g", "-": "0"}, seno("1.5", vo="2")))
    c.add(Component("R1", "R", q("2 kohm"), {"1": "dd", "2": "d"}))
    c.add(_nmos("d", "g", "0"))
    r = G.solve_gran_senal(c, {}, "d", 6)
    assert r.metodo == "muestreo"

    def vd(t):
        vov = 2 + mp.mpf("1.5") * mp.sin(2 * mp.pi * 50 * t) - 1
        if vov <= 0:
            return mp.mpf(10)
        if vov <= 2:
            return 10 - 2 * vov ** 2
        b = 1 + 4 * vov
        return (b - mp.sqrt(b * b - 80)) / 4

    per = mp.mpf(1) / 50
    quiebres = []
    for nivel in (-mp.mpf(2) / 3, mp.mpf(2) / 3):      # sin φ = −2/3 (vGS = 1), 2/3 (vGS = 3)
        a = mp.asin(nivel)
        quiebres += [mp.fmod(a + 2 * mp.pi, 2 * mp.pi) / (2 * mp.pi) * per,
                     (mp.pi - a) / (2 * mp.pi) * per]
    media, eficaz, arm = _fourier_t(vd, quiebres, per, 6)
    tol = mp.mpf("1e-9")
    _compara(r, media, eficaz, arm, tol)
    # la característica tiene quiebres de derivada segunda: el adaptativo los parte
    assert r.error_estimado < D("1e-12")


# --------------------------------------------------------------------------- #
# Sin almacenadores: varias fuentes y ondas que no son senos, diodos a tramos
# --------------------------------------------------------------------------- #

def _dos_senos(orden=("V1", "V2"), td="0"):
    c = Circuit("dos")
    fuentes = {"V1": Component("V1", "V", q("0 V"), {"+": "n1", "-": "0"}, seno(4, td=td)),
               "V2": Component("V2", "V", q("0 V"), {"+": "s", "-": "n1"},
                               seno(2, f="150", td=td))}
    for ref in orden:
        c.add(fuentes[ref])
    c.add(Component("D1", "D", None, {"A": "s", "K": "o"}))
    c.add(Component("R1", "R", q("100 ohm"), {"1": "o", "2": "0"}))
    return c, {"D1": ideal("D1")}


def test_dos_senos_sobre_un_diodo_ideal_contra_quad():
    """vo = max(v1 + v2, 0), v1 = 4·sin(2π50t), v2 = 2·sin(2π150t): fundamental 50 Hz.
    Como v(t + T/2) = −v(t), |v| solo tiene armónicos pares: los impares de vo son la
    mitad de los de v (b1 = 2, b3 = 1) y los pares, los de |v|/2."""
    c, m = _dos_senos()
    r = G.solve_gran_senal(c, m, "o", 6)
    assert r.metodo == "muestreo" and r.ref_entrada == "V1, V2" and r.frecuencia == 50
    per = mp.mpf(1) / 50

    def v(t):
        return 4 * mp.sin(2 * mp.pi * 50 * t) + 2 * mp.sin(2 * mp.pi * 150 * t)

    media, eficaz, arm = _fourier_t(lambda t: max(v(t), 0), _raices(v, 0, per), per, 6)
    tol = mp.mpf("1e-30")
    _compara(r, media, eficaz, arm, tol)
    assert abs(_mp(r.armonicos[0].b) - 2) < tol and abs(_mp(r.armonicos[2].b) - 1) < tol
    # metamórficas: el orden de las fuentes no cuenta; un td común solo corre el
    # origen de fase (los coeficientes son los mismos con φ = 2πf(t − td))
    otra = G.solve_gran_senal(_dos_senos(("V2", "V1"))[0], m, "o", 6)
    corrida = G.solve_gran_senal(_dos_senos(td="0.003")[0], m, "o", 6)
    assert corrida.td == D("0.003")
    for s in (otra, corrida):
        assert abs(s.media - r.media) < D("1e-30") and abs(s.eficaz - r.eficaz) < D("1e-30")
        for h, g in zip(s.armonicos, r.armonicos):
            assert abs(h.a - g.a) < D("1e-30") and abs(h.b - g.b) < D("1e-30")


def test_pulso_trapezoidal_sobre_un_recortador_contra_la_forma_cerrada():
    """Pulso 0 → 10 V (td 1 ms, tr = tf = 1 ms, ancho 3 ms, periodo 10 ms) → R → o, y
    D (Vγ = 0,7) de o a una V de 5 V: vo = min(vin, 5,7). Fundamental 100 Hz; el
    origen de fase es t = 0 (no es un seno)."""
    c = Circuit("pulso")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, {"wave": {
        "type": "pulse", "v1": q("0 V"), "v2": q("10 V"), "td": D("0.001"), "tr": D("0.001"),
        "tf": D("0.001"), "width": D("0.003"), "period": D("0.01")}}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "s", "2": "o"}))
    c.add(Component("D1", "D", None, {"A": "o", "K": "x"}))
    c.add(Component("V2", "V", q("5 V"), {"+": "x", "-": "0"}))
    c.add(Component("R2", "R", q("1 Mohm"), {"1": "o", "2": "0"}))
    m = {"D1": ModeloDiodo("D1", kind="VGAMMA", vgamma=F(7, 10))}
    r = G.solve_gran_senal(c, m, "o", 5)
    assert r.metodo == "muestreo" and r.frecuencia == 100 and r.td == 0
    k = mp.mpf(10 ** 6) / (10 ** 6 + 1000)            # divisor R2/(R1 + R2) en OFF
    tope = mp.mpf("5.7")
    m_up = mp.mpf(10) / mp.mpf("0.001")

    def vin(t):                                       # t en [td, td + 10 ms)
        tau = t - mp.mpf("0.001")
        if tau < 0:
            tau += mp.mpf("0.01")
        if tau < mp.mpf("0.001"):
            return m_up * tau
        if tau < mp.mpf("0.004"):
            return mp.mpf(10)
        if tau < mp.mpf("0.005"):
            return 10 - m_up * (tau - mp.mpf("0.004"))
        return mp.mpf(0)

    def vo(t):
        return min(k * vin(t), tope)

    cortes = [mp.mpf("0.001") + tope / k / m_up,
              mp.mpf("0.006") - tope / k / m_up]
    quiebres = [mp.mpf(x) / 1000 for x in (1, 2, 5, 6)] + cortes
    media, eficaz, arm = _fourier_t(vo, quiebres, mp.mpf("0.01"), 5)
    _compara(r, media, eficaz, arm, mp.mpf("1e-30"))
    # a mano: la media es 5,7·(5 ms − t_c)/10 ms, t_c = 5,7/(k·10⁴) s
    assert abs(_mp(r.media) - tope * (mp.mpf("0.005") - tope / k / m_up) / mp.mpf("0.01")) \
        < mp.mpf("1e-30")


def test_muestreo_contra_la_caracteristica_en_la_media_onda():
    """Diferencial entre dos caminos del motor: la media onda con Vγ, Rs y offset por
    las primitivas cerradas (`_sin_memoria`) y por el muestreo (`_muestreo`)."""
    c = Circuit("mo")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, seno(10, vo="1", td="0.002")))
    c.add(Component("D1", "D", None, {"A": "s", "K": "d"}))
    c.add(Component("R2", "R", q("10 ohm"), {"1": "d", "2": "o"}))
    c.add(Component("R1", "R", q("100 ohm"), {"1": "o", "2": "0"}))
    m = {"D1": ModeloDiodo("D1", kind="VGAMMA", vgamma=F(7, 10))}
    cerrada = G.solve_gran_senal(c, m, "o", 7)
    assert cerrada.metodo == "caracteristica"
    from academic_core.domain.circuits.circuits.pasos import Traza
    muestreo = G._muestreo(c, m, G._fuentes_onda(c), "o", 7, Traza())
    tol = D("1e-26")             # las rupturas de la característica van a 28 cifras
    assert abs(muestreo.media - cerrada.media) < tol
    assert abs(muestreo.eficaz - cerrada.eficaz) < tol
    for h, g in zip(muestreo.armonicos, cerrada.armonicos):
        assert abs(h.a - g.a) < tol and abs(h.b - g.b) < tol, h.k
    assert "2 cambio(s) de estado" in muestreo.traza.pasos[-1].despues


# --------------------------------------------------------------------------- #
# Con almacenadores, diodos a tramos: una L, dos ramas, salida que no es de estado
# --------------------------------------------------------------------------- #

def _rl(c, sufijo, nudo_s, L, R):
    c.add(Component(f"D{sufijo}", "D", None, {"A": nudo_s, "K": f"a{sufijo}"}))
    c.add(Component(f"L{sufijo}", "L", q(f"{L} H"), {"1": f"a{sufijo}", "2": f"b{sufijo}"}))
    c.add(Component(f"R{sufijo}", "R", q(f"{R} ohm"), {"1": f"b{sufijo}", "2": "0"}))


def _oraculo_rl(Vm, L, R, f=50):
    """i(t) de la media onda con carga RL (diodo ideal): conduce de φ = 0 a β."""
    L, R, Vm = mp.mpf(L), mp.mpf(R), mp.mpf(Vm)
    w = 2 * mp.pi * f
    Z, th = mp.sqrt(R * R + (w * L) ** 2), mp.atan(w * L / R)
    wt = w * L / R

    def on(p):
        return Vm / Z * (mp.sin(p - th) + mp.sin(th) * mp.exp(-p / wt))

    beta = mp.findroot(on, (mp.pi + mp.mpf("0.01"), 2 * mp.pi - mp.mpf("0.01")),
                       solver="anderson", tol=mp.mpf("1e-90"))
    per = mp.mpf(1) / f

    def i(t):
        p = mp.fmod(w * t, 2 * mp.pi)
        return on(p) if p <= beta else mp.mpf(0)

    return i, beta / w, per


def test_media_onda_con_carga_rl_la_corriente_y_dos_nudos():
    """Una L como almacenador (antes no probado): i_L contra el libro y el nudo b
    (R·i) por el DC del instante; el nudo a, entre el diodo y la L, se rehúsa."""
    c = Circuit("rl")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, seno(10)))
    _rl(c, "1", "s", "0.1", "10")
    m = {"D1": ideal("D1")}
    i, t_ext, per = _oraculo_rl(10, "0.1", "10")
    tol = mp.mpf("1e-25")       # t* del cambio de estado, a ~28 cifras en este camino
    r = G.solve_gran_senal(c, m, "L1", 5)
    assert r.metodo == "transitorio" and r.q == 1 and r.salida == "L1"
    _compara(r, *_fourier_t(i, [t_ext], per, 5), tol)
    rb = G.solve_gran_senal(c, m, "b1", 5)
    assert rb.metodo == "transitorio_estado"
    _compara(rb, *_fourier_t(lambda t: 10 * i(t), [t_ext], per, 5), tol * 10)

    # el nudo a, entre el diodo y la L: con el diodo OFF su tensión es la de la L,
    # L·di/dt, que el estado (i_L) no da: la red del instante no la fija y se rehúsa
    # (falla cerrado; aquí valdría 0 porque i ≡ 0, pero el motor no lo deduce)
    with pytest.raises(EntradaInvalida, match="no fija la salida a1"):
        G.solve_gran_senal(c, m, "a1", 5)
    for t in ("0.004", "0.013", "0.0195", "7.3"):
        assert abs(_mp(r.evalua(F(t))) - i(mp.mpf(t))) < tol, t
        assert abs(_mp(rb.evalua(F(t))) - 10 * i(mp.mpf(t))) < tol * 10, t


def test_dos_ramas_rl_dos_diodos_y_dos_almacenadores():
    """Dos medias ondas RL en paralelo sobre la misma fuente (D1-L1-R1, D2-L2-R2):
    dos diodos y dos L en un circuito (el transitorio con diodos general); cada
    corriente contra su libro y la diferencia de los nudos b1 − b2 (un transitorio
    por almacenador y el DC del instante)."""
    c = Circuit("dos rl")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, seno(10)))
    _rl(c, "1", "s", "0.1", "10")
    _rl(c, "2", "s", "0.02", "5")
    m = {"D1": ideal("D1"), "D2": ideal("D2")}
    i1, t1, per = _oraculo_rl(10, "0.1", "10")
    i2, t2, _ = _oraculo_rl(10, "0.02", "5")
    tol = mp.mpf("1e-24")
    _compara(G.solve_gran_senal(c, m, "L1", 3), *_fourier_t(i1, [t1], per, 3), tol)
    _compara(G.solve_gran_senal(c, m, "L2", 3), *_fourier_t(i2, [t2], per, 3), tol)
    par = G.solve_gran_senal(c, m, ("b1", "b2"), 3)
    assert par.metodo == "transitorio_estado" and par.salida == "b1−b2"
    _compara(par, *_fourier_t(lambda t: 10 * i1(t) - 5 * i2(t), [t1, t2], per, 3), tol * 10)


def test_transitorios_que_no_cierran_igual_se_rehusan(monkeypatch):
    """Con una salida que no es de estado se combinan los transitorios de cada
    almacenador: si sus bloques no coinciden (inyectado: el de L2 con otro inicio),
    falla cerrado."""
    import dataclasses
    from academic_core.domain.circuits.circuits import transitorio as T
    c = Circuit("dos rl")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, seno(10)))
    _rl(c, "1", "s", "0.1", "10")
    _rl(c, "2", "s", "0.02", "5")
    m = {"D1": ideal("D1"), "D2": ideal("D2")}
    real = T.solve_con_diodos

    def torcido(tramos, ref, modelos, estado, traza=None):
        sol = real(tramos, ref, modelos, estado, traza)
        if ref == "L2":
            cierre = sol.tramos[-1]
            b = cierre.terminos[0]
            sol.tramos[-1] = dataclasses.replace(
                cierre, terminos=(dataclasses.replace(b, inicio=b.inicio + b.periodo),))
        return sol

    monkeypatch.setattr(T, "solve_con_diodos", torcido)
    with pytest.raises(InvarianteRota, match="no cierran el mismo régimen"):
        G.solve_gran_senal(c, m, "b1", 2)


# --------------------------------------------------------------------------- #
# Shockley con condensador: tiro numérico
# --------------------------------------------------------------------------- #

def _tiro_shockley():
    c = Circuit("tiro")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, seno(5)))
    c.add(Component("D1", "D", None, {"A": "s", "K": "o"}, SH))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "o", "2": "0"}))
    c.add(Component("C1", "C", q("10 uF"), {"1": "o", "2": "0"}))
    return c


def test_tiro_shockley_con_condensador_contra_scipy():
    """C·v' = Is·(e^((vs − v)/nVt) − 1) − v/R, integrada por Radau (rtol 10⁻¹², coma
    flotante) y el tiro por `brentq` sobre P(v₀) − v₀ (otro integrador, otro tiro)."""
    import numpy as np
    from scipy.integrate import solve_ivp
    from scipy.optimize import brentq
    Is, nvt, R, C, f = 1e-14, 0.0258649, 1e3, 10e-6, 50.0
    T = 1 / f

    def rhs(t, v):
        vs = 5 * np.sin(2 * np.pi * f * t)
        return [(Is * np.expm1((vs - v[0]) / nvt) - v[0] / R) / C]

    def periodo(v0, dense=False):
        return solve_ivp(rhs, (0, T), [v0], method="Radau", rtol=1e-12, atol=1e-14,
                         dense_output=dense)

    v0 = brentq(lambda x: periodo(x).y[0, -1] - x, 0.0, 5.0, xtol=1e-14)
    sol = periodo(v0, dense=True)
    ts = np.linspace(0, T, 200001)
    vs_ = sol.sol(ts)[0]
    w = 2 * np.pi * f
    media = np.trapezoid(vs_, ts) / T
    eficaz = np.sqrt(np.trapezoid(vs_ ** 2, ts) / T)
    arm = [(2 * np.trapezoid(vs_ * np.cos(k * w * ts), ts) / T,
            2 * np.trapezoid(vs_ * np.sin(k * w * ts), ts) / T) for k in range(1, 4)]
    r = G.solve_gran_senal(_tiro_shockley(), {}, "C1", 3)
    assert r.metodo == "tiro" and not r.exacto and r.error_estimado < G.TOL_TIRO
    # el TR de 800 pasos: error O(h²), medido ~10⁻⁵ del eficaz; la estimación del
    # motor (400 contra 800 pasos) tiene que cubrir el error real
    err = max([abs(float(r.media) - media), abs(float(r.eficaz) - eficaz)]
              + [abs(float(h.a) - a) for h, (a, _b) in zip(r.armonicos, arm)]
              + [abs(float(h.b) - b) for h, (_a, b) in zip(r.armonicos, arm)]) / eficaz
    assert err < 5e-5, err
    assert err < float(r.error_estimado), (err, r.error_estimado)
    # la onda y el nudo o (= v_C): por el mismo tiro
    nudo = G.solve_gran_senal(_tiro_shockley(), {}, "o", 3)
    assert abs(nudo.media - r.media) < D("1e-30")
    assert abs(float(r.evalua(F("0.005"))) - float(sol.sol(0.005)[0])) < 1e-4


def test_tiro_con_el_periodo_desde_t_p_no_nulo_metamorfica():
    """Un pulso constante (v1 = v2 = 0, td = 5 ms, periodo 20 ms) en serie no cambia la
    señal, pero lleva el inicio del periodo a t_p = 5 ms y el origen de fase a t = 0
    (ya no son todas senos): los coeficientes tienen que ser los mismos (hasta el
    error del integrador, ~10⁻⁵, porque la malla del TR cambia)."""
    base = G.solve_gran_senal(_tiro_shockley(), {}, "C1", 3)
    c = Circuit("tiro con pulso")
    c.add(Component("V1", "V", q("0 V"), {"+": "m", "-": "0"}, seno(5)))
    c.add(Component("V9", "V", q("0 V"), {"+": "s", "-": "m"}, {"wave": {
        "type": "pulse", "v1": q("0 V"), "v2": q("0 V"), "td": D("0.005"),
        "tr": D("0.001"), "tf": D("0.001"), "width": D("0.005"), "period": D("0.02")}}))
    c.add(Component("D1", "D", None, {"A": "s", "K": "o"}, SH))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "o", "2": "0"}))
    c.add(Component("C1", "C", q("10 uF"), {"1": "o", "2": "0"}))
    r = G.solve_gran_senal(c, {}, "C1", 3)
    assert r.td == 0 and r.metodo == "tiro"
    tol = D("1e-4") * base.eficaz
    assert abs(r.media - base.media) < tol and abs(r.eficaz - base.eficaz) < tol
    for h, g in zip(r.armonicos, base.armonicos):
        assert abs(h.a - g.a) < tol and abs(h.b - g.b) < tol, h.k


def test_tiro_rechazos(monkeypatch):
    c = _tiro_shockley()
    monkeypatch.setattr(G, "ITER_TIRO", 0)
    with pytest.raises(EntradaInvalida, match="el tiro no cierra"):
        G.solve_gran_senal(c, {}, "C1", 2)
    monkeypatch.setattr(G, "ITER_TIRO", 30)
    monkeypatch.setattr(G, "TOL_TIRO", D("1e-12"))
    with pytest.raises(InvarianteRota, match="el integrador no basta"):
        G.solve_gran_senal(c, {}, "C1", 2)
    monkeypatch.setattr(G, "TOL_TIRO", D("1e-4"))
    from academic_core.domain.circuits.circuits.transitorio import EstadoInicial
    with pytest.raises(EntradaInvalida, match="'valores'"):
        G.solve_gran_senal(c, {}, "C1", 2, estado=EstadoInicial(
            "permanente", circuito_previo=c))
    with pytest.raises(InvarianteRota, match="singular"):
        G._resuelve_lineal([[D(0)]], [D(1)])
    # una órbita inestable (inyectada: no hay aquí un circuito que la dé)
    monkeypatch.setattr(G, "_norma_potencia", lambda J, k: D(2))
    with pytest.raises(EntradaInvalida, match="no es estable"):
        G.solve_gran_senal(c, {}, "C1", 2)


def test_norma_potencia_y_resuelve_lineal():
    assert G._norma_potencia([[D("0.5")]], 4) == D("0.0625")
    assert G._norma_potencia([[D(0), D(2)], [D("0.5"), D(0)]], 2) == 1     # J² = I
    x = G._resuelve_lineal([[D(0), D(2)], [D(3), D(1)]], [D(4), D(5)])
    assert x == [D(1), D(2)]


# --------------------------------------------------------------------------- #
# Rechazos y cierres inyectados del muestreo
# --------------------------------------------------------------------------- #

def test_muestreo_rechazos(monkeypatch):
    c, m = _dos_senos()
    # mezcla de diodos a tramos y de Shockley
    mix = Circuit("mix")
    for comp in c.components:
        mix.add(comp)
    mix.add(Component("D2", "D", None, {"A": "o", "K": "0"}, SH))
    with pytest.raises(EntradaInvalida, match="no se mezclan"):
        G.solve_gran_senal(mix, m, "o")
    # la cuadratura que no cierra en la profundidad máxima
    monkeypatch.setattr(G, "PROFUNDIDAD_MAX", 0)
    monkeypatch.setattr(G, "TOL_MUESTREO_TRAMOS", D("1e-60"))
    with pytest.raises(InvarianteRota, match="la cuadratura no cierra"):
        G.solve_gran_senal(c, m, "o", 2)
    monkeypatch.undo()
    # un estado de los diodos no único en un intervalo (inyectado en solve_piecewise)
    from academic_core.domain.circuits.circuits import tramos as TR
    real = TR.solve_piecewise

    def ambiguo(circ, mod, traza=None, exhaustivo=False):
        s = real(circ, mod, traza, exhaustivo)
        s.alternativas = 1
        return s

    monkeypatch.setattr(TR, "solve_piecewise", ambiguo)
    with pytest.raises(EntradaInvalida, match="no es único"):
        G.solve_gran_senal(c, m, "o", 2)
    monkeypatch.undo()
    # histéresis (inyectada: la salida con el diodo ON corrida 1 mV)
    vr = G._valor_red

    def con_salto(red, salida, t):
        # fuera de t = 0 (ahí la frontera de dos estados lo rehusaría por su cuenta)
        v = vr(red, salida, t)
        return v + D("0.001") if "D1=ON" in red.name and t != 0 else v

    monkeypatch.setattr(G, "_valor_red", con_salto)
    # con td = 3 ms los cortes no caen en un borde de panel: los localiza la bisección
    with pytest.raises(EntradaInvalida, match="salta"):
        G.solve_gran_senal(_dos_senos(td="0.003")[0], m, "o", 2)
    # y en un borde (T/2 lo es): también se ve, por los extremos del panel (antes de
    # mirarlos, este salto pasaba sin rechazo)
    with pytest.raises(EntradaInvalida, match="salta|depende de cuál"):
        G.solve_gran_senal(c, m, "o", 2)
