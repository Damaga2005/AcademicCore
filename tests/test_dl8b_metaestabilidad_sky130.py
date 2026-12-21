# SPDX-License-Identifier: MIT
"""DL-8b, 2026-12-04 (séptima tanda, 4.ª parte): el modelo continuo de metaestabilidad
(``seq.metaestabilidad.resolucion`` y ``resolucion_con_ruido``) contra **latches simulados en
ngspice con los modelos BSIM4 del proceso SKY130** (SkyWater, 130 nm, esquina tt; subconjunto
en ``tests/spice/sky130/``, procedencia en su README). ``external``: se salta sin ngspice.

Amplía la 3.ª parte (``test_dl8b_metaestabilidad_ngspice.py``: un latch de nivel 1) en lo
que allí quedaba fuera:

1. **Seis circuitos**: latch maestro con puertas de transmisión (W mínimas, W normales, con
   resistencias y capacidades parásitas de interconexión, y con L = 0,5 µm), latch C²MOS y
   latch SR con NAND habilitado. En cada uno, Δ0 por bisección (hasta 10⁻¹⁹ s) y, a
   10⁻¹² … 10⁻¹⁶ s de Δ0 por los dos lados, el valor capturado sigue al lado
   (``resolucion``); en 10⁻¹³ … 10⁻¹⁶ el retardo sigue tcq + τ·ln(T0/2|Δ|) con una τ propia
   de cada circuito (ajustada con las décadas 13 y 16 de un lado; las otras, y las del otro
   lado, se predicen con ``resolucion``).
2. **Variación de proceso y entorno**: el latch TG con desajuste de Vth por transistor
   (fuente en serie con la puerta, σ = 15 mV, generador con semilla fija), a −40, 27, 85 y
   125 °C y con Vdd 1,62 / 1,8 / 1,98 V. Cada instancia tiene su Δ0 y su τ; la ley y el valor
   por el lado se comprueban en cada una.
3. **Ruido blanco, coloreado (lorentziano, τc = 50 ps) y 1/f** (100 MHz … 200 GHz) inyectado
   como corriente en el nodo del lazo: síntesis espectral (suma de cosenos de amplitud de
   Rayleigh y fase uniforme, gaussiana) con semilla fija. σ se ajusta por máxima
   verosimilitud y ``resolucion_con_ruido`` predice la proporción de capturas y la
   distribución de t_res en Δ0.

Tolerancias (medidas el 2026-12-04, no supuestas; véase la matriz DL8): con BSIM4 la ley no
es tan limpia como con nivel 1. En 10⁻¹³ … 10⁻¹⁶ el aumento por década varía hasta un ±5 %
entre décadas de un mismo lado y la τ del otro lado difiere hasta un 3,6 %; se exige
|predicción − medida| ≤ 15 % de una década (τ·ln 10) y |τ_otro lado / τ − 1| ≤ 4 %. Un error
del 20 % en τ ya da 0,6 décadas en 3 y no pasa. La década 10⁻¹² → 10⁻¹³ no cumple la ley
(0,83–1,13 décadas: borde de la zona de pequeña señal) y por debajo de 10⁻¹⁶ s el ruido
numérico del simulador con BSIM4 cambia el lado y añade dispersión: no se piden.

Lo que **no** es: ninguna medida de silicio real; el desajuste es solo de Vth (no de β ni
de esquinas globales ss/ff); los parásitos son estimados, no extraídos de un trazado; el ruido
es sintético (no el de los dispositivos).
"""

from __future__ import annotations

import itertools
import math
import os
import random
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.digital.seq import metaestabilidad as M

_NGSPICE = shutil.which("ngspice")
pytestmark = [pytest.mark.external,
              pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")]

_DECK = Path(__file__).resolve().parent / "spice" / "sky130" / "sky130_min.spice"
_N = "sky130_fd_pr__nfet_01v8"
_P = "sky130_fd_pr__pfet_01v8"
_RELOJ = "0.5*{vdd}*(1{s}tanh((time-1.025e-9)/2e-11))"

_COMUN = """.include "{deck}"
.temp {temp}
vdd vdd 0 {vdd}
bd dsrc 0 v=0.5*{vdd}*(1+tanh((time-{{tc}})/2e-11))
rdat dsrc d 100
{{extra}}
.options num_threads=1 reltol=1e-8 abstol=1e-15 vntol=1e-10 chgtol=1e-18 method=gear
.tran 1p {tfin} 0 1p
.control
run
meas tran fin find v({sal}) at={tmed}
meas tran tbaja when v({sal})={v10} fall=last
meas tran tsube when v({sal})={v90} rise=last
.endc
.end
"""


def _relojes(sube=True, complementario=True):
    s = "+" if sube else "-"
    t = f"bclk clks 0 v={_RELOJ.format(vdd='{vdd}', s=s)}\nrclk clks clk 50\n"
    if complementario:
        t += f"bclkb clkbs 0 v={_RELOJ.format(vdd='{vdd}', s='-' if sube else '+')}\n"
        t += "rclkb clkbs clkb 50\n"
    return t


def _tg(wn=1, wp=2, l=0.15, parasitos=False):
    """Latch maestro con puertas de transmisión: transparente con clk = 0. Sale Y = no X;
    el valor nuevo (D sube) es Y = 0."""
    i = "i" if parasitos else ""
    c = f"""* latch TG
x1 d clkb x 0 {_N} w={wn} l={l}
x2 d clk x vdd {_P} w={wp} l={l}
x3 y{i} x 0 0 {_N} w={wn} l={l}
x4 y{i} x vdd vdd {_P} w={wp} l={l}
x5 z y 0 0 {_N} w={wn} l={l}
x6 z y vdd vdd {_P} w={wp} l={l}
x7 z{i} clk x 0 {_N} w={wn} l={l}
x8 z{i} clkb x vdd {_P} w={wp} l={l}
cx x 0 2f
cy y 0 2f
"""
    if parasitos:
        c += "ry yi y 300\nrz z zi 300\ncyi yi 0 1f\nczi zi 0 1f\ncz z 0 1.5f\n"
    return _relojes() + c, "y", False


def _c2mos():
    """Latch C²MOS: inversor de entrada habilitado con clk = 0, realimentación con clk = 1.
    Sale Y = no X; el nuevo es Y = 1."""
    c = f"""* latch C2MOS
x1 a1 d vdd vdd {_P} w=2 l=0.15
x2 x clk a1 vdd {_P} w=2 l=0.15
x3 x clkb b1 0 {_N} w=1 l=0.15
x4 b1 d 0 0 {_N} w=1 l=0.15
x5 y x 0 0 {_N} w=1 l=0.15
x6 y x vdd vdd {_P} w=2 l=0.15
x7 a2 y vdd vdd {_P} w=2 l=0.15
x8 x clkb a2 vdd {_P} w=2 l=0.15
x9 x clk b2 0 {_N} w=1 l=0.15
x10 b2 y 0 0 {_N} w=1 l=0.15
cx x 0 2f
cy y 0 2f
"""
    return _relojes() + c, "y", True


def _nand():
    """Latch SR de NAND habilitado (latch D): transparente con clk = 1, captura al bajar el
    reloj. Sale Q; el nuevo es Q = 1."""
    def nd(nom, a, b, o):
        return (f"x{nom}p1 {o} {a} vdd vdd {_P} w=1 l=0.15\n"
                f"x{nom}p2 {o} {b} vdd vdd {_P} w=1 l=0.15\n"
                f"x{nom}n1 {o} {a} m{nom} 0 {_N} w=1 l=0.15\n"
                f"x{nom}n2 m{nom} {b} 0 0 {_N} w=1 l=0.15\n")
    c = (f"* latch NAND\nxi1 dn d 0 0 {_N} w=0.65 l=0.15\nxi2 dn d vdd vdd {_P} w=1 l=0.15\n"
         + nd("s", "d", "clk", "sn") + nd("r", "dn", "clk", "rn") + nd("q", "sn", "qn", "q")
         + nd("qb", "rn", "q", "qn") + "cq q 0 2f\ncqn qn 0 2f\n")
    return _relojes(sube=False, complementario=False) + c, "q", True


_CIRCUITOS = {
    "tg": (_tg, {}, "3n"),
    "tg_w_minimas": (_tg, {"wn": 0.42, "wp": 0.84}, "3n"),
    "tg_parasitos": (_tg, {"parasitos": True}, "3n"),
    "tg_l_0,5": (_tg, {"wn": 1, "wp": 2, "l": 0.5}, "8n"),
    "c2mos": (_c2mos, {}, "3n"),
    "nand": (_nand, {}, "3n"),
}

_INSTANCIA = re.compile(rf"^(x\w+) (\S+) (\S+) (\S+) (\S+) ({_N}|{_P}) ", re.MULTILINE)


def _con_desajuste(cuerpo: str, sigma_v: float, semilla: int) -> str:
    """Desajuste de Vth: una fuente de tensión gaussiana (desviación ``sigma_v``) en serie
    con la puerta de cada transistor (equivale a desplazar su Vth), más 10 Ω en serie: con
    la fuente ideal sola el integrador de ngspice se para («Timestep too small» en la rama
    de la fuente), como con los relojes sin resistencia."""
    rng = random.Random(semilla)
    fuentes = []

    def cambia(m):
        nom, dren, puerta = m.group(1), m.group(2), m.group(3)
        fuentes.append(f"vm_{nom} g_{nom} r_{nom} dc {rng.gauss(0, sigma_v)!r}")
        fuentes.append(f"rm_{nom} r_{nom} {puerta} 10")
        return f"{nom} {dren} g_{nom} {m.group(4)} {m.group(5)} {m.group(6)} "
    return _INSTANCIA.sub(cambia, cuerpo) + "\n".join(fuentes) + "\n"


class _Latch:
    def __init__(self, nombre, *, vdd=1.8, temp=27, desajuste=None):
        fab, kw, tfin = _CIRCUITOS[nombre]
        cuerpo, sal, nuevo_alto = fab(**kw)
        if desajuste is not None:
            cuerpo = _con_desajuste(cuerpo, *desajuste)
        cuerpo = cuerpo.replace("{vdd}", repr(vdd))
        tmed = f"{float(tfin[:-1]) - 0.1:g}n"
        # la primera línea de un circuito SPICE es el título: no puede ser un elemento
        self.texto = f"* {nombre}\n" + cuerpo + _COMUN.format(deck=_DECK, temp=temp, vdd=repr(vdd), tfin=tfin,
                                            sal=sal, tmed=tmed, v10=repr(0.1 * vdd),
                                            v90=repr(0.9 * vdd))
        self.vdd, self.nuevo_alto = vdd, nuevo_alto

    def simula(self, td: float, extra: str = ""):
        """(1 si captura el valor nuevo, instante en que la salida llega a nivel o None)."""
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "l.cir")
            with open(ruta, "w", encoding="utf-8") as fh:
                fh.write(self.texto.format(tc=repr(td), extra=extra))
            out = subprocess.run([_NGSPICE, "-b", ruta], capture_output=True, text=True,
                                 timeout=600, check=False, cwd=d,
                                 env={**os.environ, "OMP_NUM_THREADS": "1"}).stdout
        v = {}
        for linea in out.splitlines():
            s = linea.split()
            if len(s) >= 3 and s[0] in ("fin", "tbaja", "tsube") and s[1] == "=":
                v[s[0]] = float(s[2])
        assert "fin" in v, out[-2000:]
        alto = v["fin"] > self.vdd / 2
        return int(alto == self.nuevo_alto), v.get("tsube" if alto else "tbaja")

    def equilibrio(self, extra=""):
        lo, hi = 0.5e-9, 1.5e-9
        assert self.simula(lo, extra)[0] == 1 and self.simula(hi, extra)[0] == 0
        while hi - lo > 1e-19:
            m = (lo + hi) / 2
            lo, hi = (m, hi) if self.simula(m, extra)[0] == 1 else (lo, m)
        return lo, hi


_KS = range(12, 17)
_LEY = range(13, 17)


def _estudio(latch: _Latch):
    lo, hi = latch.equilibrio()
    antes = {k: latch.simula(lo - 10.0 ** -k) for k in _KS}
    despues = {k: latch.simula(hi + 10.0 ** -k) for k in _KS}
    return lo, hi, antes, despues


def _d(x: float) -> D:
    return D(repr(x))


def _tau(lado):
    return (lado[16][1] - lado[13][1]) / math.log(1e3)


def _comprueba_ley(est, donde):
    """Valor por el lado en 10⁻¹² … 10⁻¹⁶ y ley logarítmica en 10⁻¹³ … 10⁻¹⁶ con una τ
    (décadas 13 y 16 de antes de Δ0) y T0 = 2·10⁻¹³ (t_res = 0 a 10⁻¹³ de Δ0; tcq de cada
    lado = su retardo a 10⁻¹³). La década 10⁻¹² → 10⁻¹³ no se pide: es el borde de la zona
    de pequeña señal (añade entre 0,83 y 1,13 décadas según la instancia)."""
    lo, hi, antes, despues = est
    assert hi - lo <= 1e-19, donde
    for k in _KS:
        assert antes[k][0] == M.resolucion(_d(-10.0 ** -k), 1, 1, 0, 1).valor == 1, (donde, k)
        assert despues[k][0] == M.resolucion(_d(10.0 ** -k), 1, 1, 0, 1).valor == 0, (donde, k)
    tau = _tau(antes)
    decada = tau * math.log(10)
    for lado, signo in ((antes, -1), (despues, 1)):
        tcq = lado[13][1]
        for k in _LEY:
            t = lado[k][1]
            r = M.resolucion(_d(signo * 10.0 ** -k), _d(tau), D("2e-13"), 0, 1)
            pred = tcq + float(r.t_resolucion)
            assert abs(pred - t) <= 0.15 * decada, (donde, signo, k, (pred - t) / decada)
    tau_d = _tau(despues)
    assert abs(tau_d / tau - 1) <= 0.04, (donde, tau, tau_d)
    return tau


@pytest.fixture(scope="module")
def circuitos():
    with ThreadPoolExecutor(4) as ex:
        return dict(zip(_CIRCUITOS, ex.map(lambda n: _estudio(_Latch(n)), _CIRCUITOS),
                        strict=True))


def test_ley_logaritmica_en_seis_latches_sky130(circuitos):
    taus = {n: _comprueba_ley(e, n) for n, e in circuitos.items()}
    # cada circuito tiene su τ (20–300 ps) y no todas iguales: el modelo no impone una
    assert all(20e-12 < t < 300e-12 for t in taus.values()), taus
    assert max(taus.values()) / min(taus.values()) > 5, taus
    # L = 0,5 µm: más capacidad y menos gm → τ mucho mayor que con L mínima
    assert taus["tg_l_0,5"] > 4 * taus["tg"]


#: (semilla del desajuste, temperatura °C, Vdd V)
_PVT = [(11, 27, 1.8), (12, 27, 1.8), (13, -40, 1.8), (14, 125, 1.8),
        (15, 85, 1.62), (16, 27, 1.98), (17, -40, 1.98), (18, 125, 1.62)]


@pytest.fixture(scope="module")
def variaciones():
    def uno(p):
        s, temp, vdd = p
        return _estudio(_Latch("tg", vdd=vdd, temp=temp, desajuste=(0.015, s)))
    with ThreadPoolExecutor(4) as ex:
        return dict(zip(_PVT, ex.map(uno, _PVT), strict=True))


def test_ley_logaritmica_con_desajuste_temperatura_y_tension(variaciones, circuitos):
    taus = {p: _comprueba_ley(e, p) for p, e in variaciones.items()}
    # la variación es efectiva: Δ0 y τ cambian de una instancia a otra (y respecto al nominal)
    d0 = [e[0] for e in variaciones.values()] + [circuitos["tg"][0]]
    assert max(d0) - min(d0) > 1e-12, d0
    assert max(taus.values()) / min(taus.values()) > 1.2, taus
    # tendencias de esta simulación (no del modelo): a 1,8 V, τ crece al enfriar (−40 °C >
    # 27 °C > 125 °C) y baja al subir Vdd
    assert taus[(13, -40, 1.8)] > taus[(11, 27, 1.8)] > taus[(14, 125, 1.8)], taus
    assert taus[(15, 85, 1.62)] > taus[(16, 27, 1.98)], taus


# --- ruido -------------------------------------------------------------------------------

_NC = 32
_FREQS = [10 ** (8 + 3.3 * k / (_NC - 1)) for k in range(_NC)]      # 100 MHz … 200 GHz


def _espectro(tipo, f):
    if tipo == "blanco":
        return 1.0
    if tipo == "coloreado":                      # lorentziano, τc = 50 ps
        return 1 / (1 + (f * 2 * math.pi * 50e-12) ** 2)
    return 1 / f                                 # 1/f


def _fuente_ruido(tipo: str, amplitud: float, semilla: int, nodo: str = "x") -> str:
    """Corriente gaussiana de desviación ``amplitud`` en ``nodo``: suma de 32 cosenos con
    frecuencias logarítmicas, potencia de cada una según el espectro × su ancho de banda,
    amplitud de Rayleigh y fase uniforme (``random.Random(semilla)``: reproducible)."""
    rng = random.Random(semilla)
    bordes = ([_FREQS[0] / math.sqrt(1.15)]
              + [math.sqrt(a * b) for a, b in itertools.pairwise(_FREQS)]
              + [_FREQS[-1] * 1.07])
    pesos = [_espectro(tipo, f) * (bordes[i + 1] - bordes[i]) for i, f in enumerate(_FREQS)]
    norma = sum(pesos)
    terminos = []
    for f, w in zip(_FREQS, pesos, strict=True):
        a = amplitud * math.sqrt(w / norma) * math.sqrt(-2 * math.log(1 - rng.random()))
        terminos.append(f"{a!r}*cos({2 * math.pi * f!r}*time+{rng.uniform(0, 2 * math.pi)!r})")
    lineas, actual = [], f"bnz 0 {nodo} i="
    for t in terminos:
        if len(actual) > 90:
            lineas.append(actual)
            actual = "+ "
        # el «+ » de continuación lo quita ngspice: el operador suma tiene que ir aparte
        actual += ("" if actual.endswith("=") else "+") + t
    lineas.append(actual)
    return "\n".join(lineas)


def _ml_sigma(cuentas, n):
    """σ de máxima verosimilitud para P(nuevo | Δ) = Φ(−Δ/σ) (rejilla de 1 fs)."""
    def logv(s):
        tot = 0.0
        for off, c in cuentas.items():
            p = min(max(0.5 * math.erfc(off / s / math.sqrt(2)), 1e-12), 1 - 1e-12)
            tot += c * math.log(p) + (n - c) * math.log(1 - p)
        return tot
    return max((x * 1e-15 for x in range(1, 2001)), key=logv)


#: amplitud de la corriente (A) de cada espectro, elegida para que σ quede en 20–60 fs
_RUIDOS = {"blanco": 1e-6, "coloreado": 3e-7, "1/f": 3e-7}


@pytest.mark.parametrize("tipo", list(_RUIDOS))
def test_ruido_contra_resolucion_con_ruido(circuitos, tipo):
    lo, _hi, antes, despues = circuitos["tg"]
    tau = _tau(antes)
    latch = _Latch("tg")
    n = 40
    offs = (-8e-14, -4e-14, 0.0, 4e-14, 8e-14)
    trabajos = [(o, s) for o in offs for s in range(1, n + 1)]
    with ThreadPoolExecutor(4) as ex:
        sal = list(ex.map(lambda p: latch.simula(lo + p[0],
                                                 _fuente_ruido(tipo, _RUIDOS[tipo], p[1])),
                          trabajos))
    res = {o: [r for (oo, _), r in zip(trabajos, sal, strict=True) if oo == o] for o in offs}
    cuentas = {o: sum(v for v, _ in r) for o, r in res.items()}
    sigma = _ml_sigma(cuentas, n)
    assert 5e-15 < sigma < 2e-13, (sigma, cuentas)
    print(f"\n[{tipo}] σ = {sigma:.3g} s; capturas del nuevo: {cuentas}")
    dev = 0.0
    for o in offs:
        p = float(M.resolucion_con_ruido(_d(o), _d(tau), D("2e-13"), _d(sigma)).p_nuevo)
        c = cuentas[o]
        assert abs(c / n - p) <= 4 * math.sqrt(p * (1 - p) / n) + 1 / n, (o, cuentas, sigma)
        p = min(max(p, 1e-12), 1 - 1e-12)
        dev += 2 * sum(k * math.log(k / (m * q)) for k, q, m in ((c, p, n), (n - c, 1 - p, n))
                       if k)
    assert dev < 23.51, (dev, cuentas, sigma)
    tcq = {1: antes[13][1], 0: despues[13][1]}
    assert all(t is not None for _, t in res[0.0])
    trs = sorted(t - tcq[v] for v, t in res[0.0])
    for q in (0.1, 0.25, 0.5, 0.75, 0.9):
        t = trs[int(q * n)]
        p = float(M.resolucion_con_ruido(0, _d(tau), D("2e-13"), _d(sigma), _d(max(t, 0)))
                  .p_sin_resolver)
        frac = sum(x > t for x in trs) / n
        assert abs(frac - p) <= 4 * math.sqrt(p * (1 - p) / n) + 1 / n, (q, frac, p, sigma)
