# SPDX-License-Identifier: MIT
"""DL-8b, 2026-12-04 (séptima tanda, 3.ª parte): el modelo continuo de metaestabilidad
(``seq.metaestabilidad.resolucion`` y ``resolucion_con_ruido``) contra un **latch CMOS
simulado a nivel de transistor en ngspice** (``external``; se salta si no hay ngspice).

Circuito: el latch maestro de un biestable D con puertas de transmisión (transparente con el
reloj a 0; al subir el reloj se abre la entrada y se cierra la realimentación de dos
inversores). Transistores MOS de nivel 1 genéricos (no son de ninguna tecnología real) y
10 fF en los dos nodos del lazo. El dato sube de 0 a 1,8 V en 50 ps; el reloj sube en
1,000–1,050 ns. Se mide cuándo el nodo Y (= no X) llega al 10 % o al 90 % de la tensión.

Es una evidencia **independiente** del modelo (ecuaciones de un circuito, no la fórmula
τ·ln(T0/2|Δ|)), pero **no** es un biestable real: transistores de nivel 1, sin parásitos de
trazado, una sola geometría. Lo que se comprueba:

1. Sin ruido. Δ0 (el instante del dato que deja el latch en equilibrio) por bisección. A
   10⁻¹³ … 10⁻²⁰ s de Δ0, a los dos lados: el latch captura el valor nuevo si el dato llega
   antes de Δ0 y el viejo si llega después (como ``resolucion``), y el retardo sigue
   tcq + τ·ln(T0/(2|Δ|)) con **una sola τ para los dos lados** (ajustada con las décadas 13 y
   20 de un lado; los otros 14 puntos se predicen con ``resolucion``; tolerancia 0,5 ps, un
   1,6 % de lo que añade una década). Fuera de ese rango la ley no se cumple y no se pide:
   a 10⁻¹² s el latch ya no está en su zona lineal (la década añade 31,7 ps y no 31,2) y a
   10⁻²² s aparece el límite numérico del simulador (32,0 ps).
2. Con ruido (corriente en el nodo X: muestras gaussianas de 1 µA cada 1 ps, interpoladas,
   como ``trnoise`` pero generadas aquí con semilla fija, porque la de ``trnoise`` no se
   puede fijar en ngspice 42): 60 simulaciones en cada uno de cinco Δ. σ (en tiempo) se ajusta por máxima
   verosimilitud a la proporción de capturas del valor nuevo; luego, con esa σ y la τ y T0
   del punto 1, ``resolucion_con_ruido`` predice esa proporción en los cinco puntos y la
   **distribución de los tiempos de resolución** en Δ0, un dato que no se usó para ajustar.
   Tolerancia: 4 desviaciones binomiales más 1/60 en cada punto, y para la proporción de
   capturas un contraste conjunto (desviación binomial < 23,51, χ² de 4 grados al 0,9999).
"""

from __future__ import annotations

import math
import os
import random
import shutil
import subprocess
import tempfile
import textwrap
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal as D

import pytest

from academic_core.domain.digital.seq import metaestabilidad as M

_NGSPICE = shutil.which("ngspice")
pytestmark = [pytest.mark.external,
              pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")]

_RED = """* latch maestro con puertas de transmisión
.model nm nmos level=1 vto=0.5 kp=200u lambda=0.05
.model pm pmos level=1 vto=-0.5 kp=80u lambda=0.05
vdd vdd 0 1.8
vclk clk 0 pwl(0 0 1n 0 1.05n 1.8)
vclkb clkb 0 pwl(0 1.8 1n 1.8 1.05n 0)
vd d 0 pwl(0 0 {td} 0 {td2} 1.8)
mn1 d clkb x 0 nm w=1u l=0.2u
mp1 d clk x vdd pm w=2u l=0.2u
mn2 y x 0 0 nm w=1u l=0.2u
mp2 y x vdd vdd pm w=2u l=0.2u
mn3 z y 0 0 nm w=1u l=0.2u
mp3 z y vdd vdd pm w=2u l=0.2u
mn4 z clk x 0 nm w=1u l=0.2u
mp4 z clkb x vdd pm w=2u l=0.2u
cx x 0 10f
cy y 0 10f
{ruido}
.options reltol=1e-9 abstol=1e-18 vntol=1e-12 chgtol=1e-20 method=gear
.tran 1p {tfin} 0 1p
.control
run
meas tran yfin find v(y) at={tmed}
meas tran tbaja when v(y)=0.18 fall=last
meas tran tsube when v(y)=1.62 rise=last
.endc
.end
"""


def _ruido_pwl(amplitud: float, semilla: int) -> str:
    """Corriente de ruido en X: muestras gaussianas independientes (desviación ``amplitud``)
    cada 1 ps hasta 2,5 ns, interpoladas linealmente, como ``trnoise`` de ngspice. Se genera
    aquí con ``random.Random(semilla)`` porque ngspice 42 no deja fijar la semilla de
    ``trnoise`` (ni con ``set rndseed``, ``.options seed``, ``.spiceinit`` ni ``setseed``:
    probado el 2026-12-04) y la prueba no sería reproducible."""
    rng = random.Random(semilla)
    pares = " ".join(f"{k}p {rng.gauss(0, amplitud)!r}" for k in range(2501))
    return "inz 0 x pwl(" + textwrap.fill(pares, 100, break_long_words=False,
                                         subsequent_indent="+ ") + ")"


def _simula(td: float, ruido: float = 0.0, semilla: int = 1):
    """(valor capturado, instante en que Y llega a nivel o None). Valor 1: el nuevo."""
    corto = bool(ruido)       # con ruido basta hasta 2,5 ns (resuelve mucho antes)
    texto = _RED.format(td=repr(td), td2=repr(td + 50e-12),
                        ruido=_ruido_pwl(ruido, semilla) if ruido else "",
                        tfin="2.5n" if corto else "8n", tmed="2.4n" if corto else "7.9n")
    with tempfile.TemporaryDirectory() as d:
        ruta = os.path.join(d, "l.cir")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)
        out = subprocess.run([_NGSPICE, "-b", ruta], capture_output=True, text=True,
                             timeout=300, check=False).stdout
    v = {}
    for linea in out.splitlines():
        s = linea.split()
        if len(s) >= 3 and s[0] in ("yfin", "tbaja", "tsube") and s[1] == "=":
            v[s[0]] = float(s[2])
    assert "yfin" in v, out[-1500:]
    nuevo = int(v["yfin"] < 0.9)
    return nuevo, v.get("tbaja" if nuevo else "tsube")


def _equilibrio():
    lo, hi = 0.95e-9, 0.97e-9
    assert _simula(lo)[0] == 1 and _simula(hi)[0] == 0
    for _ in range(60):
        m = (lo + hi) / 2
        if m in (lo, hi):
            break
        lo, hi = (m, hi) if _simula(m)[0] == 1 else (lo, m)
    return lo, hi


@pytest.fixture(scope="module")
def latch():
    lo, hi = _equilibrio()
    ks = range(13, 21)
    antes = {k: _simula(lo - 10.0 ** -k) for k in ks}
    despues = {k: _simula(hi + 10.0 ** -k) for k in ks}
    return lo, hi, antes, despues


def _d(x: float) -> D:
    return D(repr(x))


def test_ley_logaritmica_y_valor_por_el_lado(latch):
    lo, hi, antes, despues = latch
    assert 0.95e-9 < lo < hi < 0.97e-9 and hi - lo < 1e-24
    # el valor: el nuevo si el dato llega antes de Δ0, el viejo si después (como el modelo)
    for k in antes:
        assert antes[k][0] == M.resolucion(_d(-10.0 ** -k), 1, 1, 0, 1).valor == 1
        assert despues[k][0] == M.resolucion(_d(10.0 ** -k), 1, 1, 0, 1).valor == 0
    # una τ (de las décadas 13 y 20 de antes) y T0 = 2·10⁻¹³ (t_res = 0 a 10⁻¹³ de Δ0);
    # el tcq de cada lado es su propio retardo a 10⁻¹³
    tau = (antes[20][1] - antes[13][1]) / math.log(1e7)
    assert 10e-12 < tau < 20e-12
    for lado, sign in ((antes, -1), (despues, 1)):
        tcq = lado[13][1]
        for k, (_, t) in lado.items():
            r = M.resolucion(_d(sign * 10.0 ** -k), _d(tau), D("2e-13"), 0, 1)
            pred = tcq + float(r.t_resolucion)
            assert abs(pred - t) <= 0.5e-12, (sign, k, (pred - t) * 1e15)
    # y la τ del otro lado, ajustada aparte, es la misma (1 %)
    tau_d = (despues[20][1] - despues[13][1]) / math.log(1e7)
    assert abs(tau_d / tau - 1) < 0.01


def _ml_sigma(cuentas, n):
    """σ de máxima verosimilitud para P(nuevo | Δ) = Φ(−Δ/σ) (búsqueda en rejilla)."""
    def logv(s):
        tot = 0.0
        for off, c in cuentas.items():
            p = min(max(0.5 * math.erfc(off / s / math.sqrt(2)), 1e-12), 1 - 1e-12)
            tot += c * math.log(p) + (n - c) * math.log(1 - p)
        return tot
    return max((x * 1e-16 for x in range(10, 2001)), key=logv)


def test_ruido_contra_resolucion_con_ruido(latch):
    lo, _hi, antes, despues = latch
    tau = (antes[20][1] - antes[13][1]) / math.log(1e7)
    n = 60
    offs = (-4e-14, -2e-14, 0.0, 2e-14, 4e-14)
    with ThreadPoolExecutor(4) as ex:
        res = {o: list(ex.map(lambda s, o=o: _simula(lo + o, 1e-6, s), range(1, n + 1)))
               for o in offs}
    cuentas = {o: sum(v for v, _ in r) for o, r in res.items()}
    sigma = _ml_sigma(cuentas, n)
    assert 1e-15 < sigma < 1e-13
    # 1) la proporción de capturas del nuevo en cada Δ: cada punto a 4 desviaciones
    #    binomiales y, en conjunto, la desviación (deviance) binomial frente al modelo
    #    saturado por debajo del cuantil 0,9999 de χ² con 4 grados de libertad (5 puntos − σ):
    #    23,51. El contraste conjunto es el que distingue σ de 2σ con 60 simulaciones.
    dev = 0.0
    for o in offs:
        p = float(M.resolucion_con_ruido(_d(o), _d(tau), D("2e-13"), _d(sigma)).p_nuevo)
        c = cuentas[o]
        assert abs(c / n - p) <= 4 * math.sqrt(p * (1 - p) / n) + 1 / n, (o, cuentas)
        p = min(max(p, 1e-12), 1 - 1e-12)
        dev += 2 * sum(k * math.log(k / (m * q)) for k, q, m in ((c, p, n), (n - c, 1 - p, n))
                       if k)
    assert dev < 23.51, (dev, cuentas, sigma)
    # 2) en Δ0 siempre se resuelve, y la distribución de t_res es la del modelo (no se usó
    #    para ajustar σ). t_res de cada simulación = instante − tcq de su lado (10⁻¹³).
    tcq = {1: antes[13][1], 0: despues[13][1]}
    trs = sorted(t - tcq[v] for v, t in res[0.0])
    assert all(t is not None for _, t in res[0.0])
    for q in (0.1, 0.25, 0.5, 0.75, 0.9):
        t = trs[int(q * n)]
        p = float(M.resolucion_con_ruido(0, _d(tau), D("2e-13"), _d(sigma), _d(max(t, 0)))
                  .p_sin_resolver)
        frac = sum(x > t for x in trs) / n
        assert abs(frac - p) <= 4 * math.sqrt(p * (1 - p) / n) + 1 / n, (q, frac, p)
