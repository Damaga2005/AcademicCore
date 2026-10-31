# SPDX-License-Identifier: MIT
"""ngspice con el BJT de Gummel–Poon nativo (gate CI9-53): utilidades de las pruebas.

A diferencia de `circuits_umbral_lineal_ngspice.transistor` (rbb, Cπ y Cμ
como elementos lineales explícitos), aquí todo va en el `.model`: `RB`,
`RBM`, `IRB` (resistencia de base de ngspice, `gx` con la corriente de base
estática), `CJE`/`VJE`/`MJE`, `CJC`/`VJC`/`MJC`, `FC` y `TF`. Sin `VAF` ni
`IKF` (`qb = 1`, como el dominio). La fuente del emisor es `I·(1 + 1/β)`:
el dominio fija la corriente media de **colector** `I`.

Medidas:
* `amplitud`: régimen con CE fijo (estable): la fundamental de
  `v(b) − v(e)` (exteriores) y la frecuencia, en los últimos ciclos.
* `polo`: el polo lento de la envolvente tras la rampa de CE (método del
  CI9-49: `circuits_umbral_lineal_ngspice.ajusta`).
"""

from __future__ import annotations

import math

import numpy as np

import circuits_umbral_lineal_ngspice as U

_CLAVES = {"is_": "IS", "tf": "TF", "cje": "CJE", "vje": "VJE", "mje": "MJE", "cjc": "CJC",
           "vjc": "VJC", "mjc": "MJC", "fc": "FC", "rb": "RB", "rbm": "RBM", "irb": "IRB",
           "xtf": "XTF", "itf": "ITF"}


def modelo(par: dict, beta: float) -> str:
    """`.model qn npn(...)` con los parámetros de `ModeloGP` (sin `vcb`, `cpi`, `cmu`)."""
    trozos = [f"BF={beta:g}"]
    for k, v in par.items():
        if k in _CLAVES and v is not None:
            trozos.append(f"{_CLAVES[k]}={v}")
    return "qn npn(" + " ".join(trozos) + ")"


def colpitts(ce: float, *, par: dict, beta: float, i: float = 1e-3, l: float = U.L,
             c1: float = U.C1, c2: float = U.C2, rc: float = U.RC, vcc: float = 15.0,
             rb_ext: float = 1000.0, ce_fijo: bool = True, ce0: float = 3e-7,
             rampa: int = 4000, tk: int = 6000, ciclos: int = 8000, patada: float = 0.0,
             ppc: int = 100, desde: int | None = None) -> tuple:
    """(t, v(b), v(e), v(c)) del Colpitts del squegging con el BJT de Gummel–Poon."""
    per = 2 * math.pi * math.sqrt(l * c1 * c2 / (c1 + c2))
    cap = (f"CE e 0 {ce}" if ce_fijo else U.ce_variable(ce0, ce, 0, rampa * per))
    desde = (tk - 600) if desde is None else desde
    texto = f"""colpitts gp
.model {modelo(par, beta)}
VCC vcc 0 {vcc}
R1 vcc c {rc}
C1 c 0 {c1}
C2 b 0 {c2}
L1 c m {l}
CB m b 100e-9
RB b 0 {rb_ext}
Q1 c b e qn
IE e vee {i * (1 + 1 / beta)}
VEE vee 0 -5
{cap}
IK 0 b pulse(0 1e-4 0 1n 1n 20n 1)
IK2 0 b pulse(0 {patada} {tk * per} 1n 1n {per / 4} 1)
.options temp={U.T_C} tnom={U.T_C} reltol=1e-7 abstol=1e-15 vntol=1e-10
.tran {per / ppc} {ciclos * per} {desde * per} {per / ppc}
.control
run
linearize
wrdata @D@ v(b) v(e) v(c)
.endc
.end
"""
    m = U.corre(texto)
    return m[:, 0], m[:, 1], m[:, 3], m[:, 5]


def vcb_colpitts(i: float, beta: float, rc: float = U.RC, vcc: float = 15.0,
                 rb_ext: float = 1000.0) -> float:
    """V_C − V_B exteriores en continua: R lleva I, RB lleva I/β."""
    return (vcc - rc * i) - (-rb_ext * i / beta)


def fundamental(t: np.ndarray, v: np.ndarray, ciclos: int = 200, m: int = 512) -> tuple:
    """(|V1|, f, ⟨v⟩, deriva relativa de |V1| entre las dos mitades) en los últimos ciclos."""
    f = U.frecuencia(t[-int(len(t) / 4):], v[-int(len(t) / 4):])
    per = 1 / f
    t0 = t[-1] - ciclos * per
    th = np.arange(ciclos * m) / m * per + t0
    vv = np.interp(th, t, v)
    c = np.exp(-2j * np.pi * np.arange(ciclos * m) / m)
    a1 = 2 * np.mean(vv * c)
    mitad = ciclos * m // 2
    a1a = 2 * np.mean(vv[:mitad] * c[:mitad])
    a1b = 2 * np.mean(vv[mitad:] * c[mitad:])
    return abs(a1), f, float(np.mean(vv)), abs(abs(a1b) / abs(a1a) - 1)


def polo(ce: float, f_guess: float, **kw) -> tuple:
    """(σ, f_env, residuo) del polo lento de la envolvente tras la rampa de CE."""
    t, vb, _ve, _vc = colpitts(ce, ce_fijo=False, ciclos=kw.pop("ciclos", 16000), **kw)
    f = U.frecuencia(t, vb)
    e = U.envolvente(t, vb, f)
    tt = np.arange(len(e)) / f
    s, fe, r = U.ajusta(tt[::5], e[::5], f_guess)
    return s, fe, r
