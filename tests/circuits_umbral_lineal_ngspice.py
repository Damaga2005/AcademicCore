# SPDX-License-Identifier: MIT
"""Umbral lineal del squegging en ngspice (gate CI9-49): utilidades de las pruebas.

El arranque desde cero pasa por una sobreoscilación de hasta 3 veces la
amplitud de régimen, así que la horquilla «converge / da ráfagas» que se
mide así es la frontera de la cuenca y no el umbral lineal. Aquí se mide el
polo lento de la envolvente en el régimen:

1. **CE variable** con un multiplicador de capacidad: `CE0` real más
   `k(t)·CU` (`EY` copia v(e), `VS` mide la corriente de `CU` y `BK` inyecta
   `k(t)·i(VS)`). `k` sube despacio de 0 a `(CE − CE0)/CU`, de modo que el
   oscilador sigue al régimen desde un CE estable (sin arranque).
2. Una **patada** opcional (pulso de corriente en la base) excita el modo de
   la envolvente.
3. **Envolvente** ciclo a ciclo: la amplitud del primer armónico en ventanas
   de un periodo real (interpolación lineal sobre la salida uniforme de
   `linearize`).
4. **Ajuste** de `c + A·e^{σt}·cos(Ωt + φ)` (mínimos cuadrados, `scipy`): σ es
   la tasa del par lento y Ω/2π su frecuencia. El umbral lineal es donde σ
   cruza cero (interpolación entre dos CE a ambos lados).

Límites: σ depende de la ventana si la amplitud de la patada no es pequeña
(se usan perturbaciones < 1 % del régimen) o si la envolvente ya está en un
ciclo límite (en el lado inestable, lejos del umbral, el ajuste deja de ser
lineal: se exige un residuo pequeño).
"""

from __future__ import annotations

import math
import os
import subprocess
import tempfile

import numpy as np

T_C = 27.0                  # ngspice: 300.15 K
CU = 1e-9


def ce_variable(ce0: float, ce1: float, t0: float, t1: float) -> str:
    """CE = ce0 (real) + k(t)·CU, con k de 0 a (ce1 − ce0)/CU entre t0 y t1."""
    k = (ce1 - ce0) / CU
    # Nudos propios (`cmy`, `cmz`): el cristal del Pierce ya usa `y`.
    return (f"CE e 0 {ce0}\nEY cmy 0 e 0 1\nVS cmy cmz 0\nCU cmz 0 {CU}\n"
            f"BK e 0 I = {k}*min(max((time-{t0})/({t1}-{t0}),0),1)*i(VS)")


def transistor(par: dict | None) -> str:
    """`Q1` con los parásitos del gate CI9-52: `rbb` de la base exterior a la
    interna `bi` (resistencia explícita, no el RB del modelo) y Cπ, Cμ
    constantes (condensadores lineales, no CJE/CJC) en la base interna."""
    if not par:
        return "Q1 c b e qn"
    lineas = [f"RBB b bi {par['rbb']}" if par.get("rbb") else "RBB b bi 1e-9"]
    lineas.append("Q1 c bi e qn")
    if par.get("cpi"):
        lineas.append(f"CPI bi e {par['cpi']}")
    if par.get("cmu"):
        lineas.append(f"CMU bi c {par['cmu']}")
    return "\n".join(lineas)


def corre(texto: str, timeout: int = 3000) -> np.ndarray:
    """Ejecuta el netlist (con @D@ donde va el fichero de datos) y lee la tabla."""
    from shutil import which
    ng = which("ngspice_con") or which("ngspice")
    with tempfile.TemporaryDirectory() as d:
        ruta, datos = os.path.join(d, "o.cir"), os.path.join(d, "o.dat")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto.replace("@D@", datos))
        subprocess.run([ng, "-b", "-o", os.path.join(d, "o.log"), ruta],
                       capture_output=True, text=True, timeout=timeout)
        return np.loadtxt(datos, ndmin=2)


def frecuencia(t: np.ndarray, v: np.ndarray) -> float:
    y = v - v.mean()
    k = np.where((y[:-1] < 0) & (y[1:] >= 0))[0]
    tc = t[k] - y[k] * (t[k + 1] - t[k]) / (y[k + 1] - y[k])
    return (len(tc) - 1) / (tc[-1] - tc[0])


def envolvente(t: np.ndarray, v: np.ndarray, f: float, m: int = 256) -> np.ndarray:
    """Amplitud del primer armónico en ventanas consecutivas de 1/f."""
    periodo = 1 / f
    n = int((t[-1] - t[0]) / periodo) - 1
    th = np.arange(m) / m
    c, s = np.cos(2 * np.pi * th), np.sin(2 * np.pi * th)
    out = np.empty(n)
    for j in range(n):
        vv = np.interp(t[0] + (j + th) * periodo, t, v)
        out[j] = np.hypot(2 * np.mean(vv * c), 2 * np.mean(vv * s))
    return out


def ajusta(tt: np.ndarray, e: np.ndarray, f_guess: float) -> tuple:
    """(σ, Ω/2π, residuo relativo) de c + A·e^{σt}·cos(Ωt + φ)."""
    from scipy.optimize import curve_fit
    tt = tt - tt[0]

    def modelo(t, c, a, s, w, ph):
        return c + a * np.exp(s * t) * np.cos(w * t + ph)
    mejor = None
    for ph in np.linspace(0, 2 * np.pi, 8, endpoint=False):
        try:
            p, _ = curve_fit(modelo, tt, e, p0=[e.mean(), np.ptp(e) / 2, 0.0,
                                                 2 * np.pi * f_guess, ph], maxfev=20000)
        except RuntimeError:
            continue
        r = math.sqrt(np.mean((modelo(tt, *p) - e) ** 2)) / np.std(e)
        if mejor is None or r < mejor[1]:
            mejor = (p, r)
    p, r = mejor
    return float(p[2]), abs(float(p[3])) / (2 * np.pi), r


def cruce_cero(c_a: float, s_a: float, c_b: float, s_b: float) -> float:
    assert s_a < 0 < s_b, (s_a, s_b)
    return c_a + (c_b - c_a) * (-s_a) / (s_b - s_a)


# -- Colpitts del squegging (L 10 µH, C1 1 nF, C2 4 nF, R 1 kΩ, CB 100 nF, RB 1 kΩ) --

L, C1, C2, RC = 10e-6, 1e-9, 4e-9, 1000.0
F0_COLPITTS = 1 / (2 * math.pi * math.sqrt(L * C1 * C2 / (C1 + C2)))


def colpitts(ce: float, *, i: float | None = None, re: float | None = None, vee: float = -5,
             ce0: float = 3e-7, rampa: int = 4000, tk: int = 6000, ciclos: int = 16000,
             patada: float = 0.0, ppc: int = 100, ce_fijo: bool = False,
             l: float = L, c1: float = C1, c2: float = C2, par: dict | None = None,
             rc: float = RC) -> tuple:
    """(t, v(b), v(c)) desde el ciclo `tk − 600`. Fuente `i` o `re` a `vee`."""
    per = 1 / (1 / (2 * math.pi * math.sqrt(l * c1 * c2 / (c1 + c2))))
    emisor = f"IE e vee {i}" if re is None else f"RE e vee {re}"
    # rampa = 0: el multiplicador ya está entero desde t = 0 (para compararlo con CE fijo).
    cap = (f"CE e 0 {ce}" if ce_fijo else
           ce_variable(ce0, ce, -2 * per, -per) if rampa == 0 else
           ce_variable(ce0, ce, 0, rampa * per))
    texto = f"""colpitts
.model qn npn(IS=1e-15 BF=1e5 VAF=1e9)
VCC vcc 0 15
R1 vcc c {rc}
C1 c 0 {c1}
C2 b 0 {c2}
L1 c m {l}
CB m b 100e-9
RB b 0 1000
{transistor(par)}
{emisor}
VEE vee 0 {vee}
{cap}
IK 0 b pulse(0 1e-4 0 1n 1n 20n 1)
IK2 0 b pulse(0 {patada} {tk * per} 1n 1n {per / 4} 1)
.options temp={T_C} tnom={T_C} reltol=1e-7 abstol=1e-15 vntol=1e-10
.tran {per / ppc} {ciclos * per} {(tk - 600) * per} {per / ppc}
.control
run
linearize
wrdata @D@ v(b) v(c)
.endc
.end
"""
    m = corre(texto)
    return m[:, 0], m[:, 1], m[:, 3]


def polo_colpitts(ce: float, f_guess: float, *, salto: int | None = None, **kw) -> tuple:
    """(σ, f_env, residuo, I media de colector) tras la rampa, sin patada; o, con
    `salto` (y una `patada`), desde `salto` ciclos después de la patada."""
    t, vb, vc = colpitts(ce, **kw)
    f = frecuencia(t, vb)
    if salto is not None:
        l, c1, c2 = kw.get("l", L), kw.get("c1", C1), kw.get("c2", C2)
        per = 2 * math.pi * math.sqrt(l * c1 * c2 / (c1 + c2))
        tras = t > (kw.get("tk", 6000) + salto) * per
        t, vb = t[tras], vb[tras]
    e = envolvente(t, vb, f)
    tt = np.arange(len(e)) / f
    s, fe, r = ajusta(tt[::5], e[::5], f_guess)
    return s, fe, r, float((15 - vc.mean()) / kw.get("rc", RC))


# -- Hartley de la ola 37 (10 µH, 5 µH, M 2 µH, 1 nF, R 1 kΩ, 0,1 mA, VCC 30 V) --

L1H, L2H, CH, MH = 10e-6, 5e-6, 1e-9, 2e-6
F0_HARTLEY = 1 / (2 * math.pi * math.sqrt((L1H + L2H + 2 * MH) * CH))


def hartley(ce: float, *, ce0: float = 5e-9, rampa: int = 1500, tk: int = 2500,
            ciclos: int = 4500, patada: float = 2e-5, ppc: int = 100, i: float = 1e-4,
            par: dict | None = None) -> tuple:
    """(t, vbe) desde el ciclo `tk − 300`."""
    per = 1 / F0_HARTLEY
    texto = f"""hartley
.model qn npn(IS=1e-15 BF=1e5 VAF=1e9)
VCC vcc 0 30
R1 vcc c 1000
L2 b 0 {L2H}
L1 vcc c {L1H}
K1 L2 L1 {MH / math.sqrt(L1H * L2H)}
C1 b c {CH}
{transistor(par)}
IE e vee {i}
VEE vee 0 -5
{ce_variable(ce0, ce, 0, rampa * per)}
IK 0 b pulse(0 1e-4 0 1n 1n 20n 1)
IK2 0 b pulse(0 {patada} {tk * per} 1n 1n {per / 4} 1)
.options temp={T_C} tnom={T_C} reltol=1e-7 abstol=1e-15 vntol=1e-10
.tran {per / ppc} {ciclos * per} {(tk - 300) * per} {per / ppc}
.control
run
linearize
wrdata @D@ v(b) v(e)
.endc
.end
"""
    m = corre(texto)
    return m[:, 0], m[:, 1] - m[:, 3]


def polo_hartley(ce: float, f_guess: float = 42e3, tk: int = 2500, **kw) -> tuple:
    """(σ, f_env, residuo, ptp de la envolvente antes de la patada / media)."""
    t, v = hartley(ce, tk=tk, **kw)
    per = 1 / F0_HARTLEY
    antes = t < (tk - 5) * per
    f = frecuencia(t[antes], v[antes])
    tras = t > (tk + 3) * per
    e = envolvente(t[tras], v[tras], f)
    e0 = envolvente(t[antes], v[antes], f)[:-5]
    s, fe, r = ajusta(np.arange(len(e)) / f, e, f_guess)
    return s, fe, r, float(np.ptp(e0) / e0.mean())


# -- Pierce con BJT (gate CI9-50: Ls 25 mH, Cs 1 pF, C0 5 pF, Rs 160 Ω; C1 = C2 = 100 pF) --

LS, CS, C0, RS = 25e-3, 1e-12, 5e-12, 160.0
F0_PIERCE = 1 / (2 * math.pi * math.sqrt(LS * CS))


def pierce(ce: float, *, i: float = 4e-5, c1: float = 100e-12, c2: float = 100e-12,
           ce0: float = 1e-8, arranque: int = 3000, rampa: int = 3000, tk: int = 7000,
           ciclos: int = 12000, patada: float = 2e-7, ppc: int = 100,
           par: dict | None = None) -> tuple:
    """(t, vbe) desde el ciclo `tk − 300`. Arranque con `ce0`, rampa de CE y patada."""
    per = 1 / F0_PIERCE
    texto = f"""pierce
.model qn npn(IS=1e-15 BF=1e5 VAF=1e9)
VCC vcc 0 10
R1 vcc c 2000
C1 b 0 {c1}
C2 c 0 {c2}
C0 b c {C0}
LS b x {LS}
RS x y {RS}
CS y c {CS}
RB b 0 1e6
{transistor(par)}
IE e vee {i}
VEE vee 0 -5
{ce_variable(ce0, ce, arranque * per, (arranque + rampa) * per)}
IK 0 b pulse(0 1e-5 0 1n 1n 100n 1)
IK2 0 b pulse(0 {patada} {tk * per} 1n 1n {per / 4} 1)
.options temp={T_C} tnom={T_C} reltol=1e-7 abstol=1e-15 vntol=1e-10
.tran {per / ppc} {ciclos * per} {(tk - 300) * per} {per / ppc}
.control
run
linearize
wrdata @D@ v(b) v(e)
.endc
.end
"""
    m = corre(texto)
    return m[:, 0], m[:, 1] - m[:, 3]


def polo_pierce(ce: float, f_guess: float = 3300, tk: int = 7000, salto: int = 600,
                **kw) -> tuple:
    """(σ, f_env, residuo) tras la patada. Se descartan `salto` ciclos: la patada
    excita también el modo real rápido (~1e4 1/s), que el ajuste no modela."""
    t, v = pierce(ce, tk=tk, **kw)
    per = 1 / F0_PIERCE
    antes = t < (tk - 5) * per
    f = frecuencia(t[antes], v[antes])
    tras = t > (tk + salto) * per
    e = envolvente(t[tras], v[tras], f)
    s, fe, r = ajusta(np.arange(len(e))[::4] / f, e[::4], f_guess)
    return s, fe, r
