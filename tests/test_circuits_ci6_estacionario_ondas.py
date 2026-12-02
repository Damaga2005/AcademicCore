# SPDX-License-Identifier: MIT
"""CI-6 §8.13 (2026-12-02): régimen permanente con excitaciones que acaban
siendo periódicas (`sim_transitorio.regimen_periodico`).

Antes solo se admitían continua, `pulse` y `sine` sin retardo e interruptores;
el resto se rehusaba. Ahora:

- `sine` con retardo y `am`: este motor desplaza la fase con td (no la apaga),
  así que son periódicas desde t = 0; `sffm` con fc y fs que caben en el periodo;
- `pulse` con retardo, `pwl` con repetición o sin ella, `step`: periódicas (o
  constantes) desde un instante; el régimen se da en [k·T, (k + 1)·T];
- `exp` y `dsine` amortiguado: constantes en el límite; su régimen es el de su
  valor límite;
- `noise`: aleatoria, sin régimen: se rehúsa.

Oráculos (otro camino que el disparo):

- **fasores** del RC para el seno con retardo y para los tres tonos de la AM;
- **fuerza bruta** (diez periodos desde reposo, τ = T/10, el mismo integrador y paso,
  sin Newton) para el pulso con retardo, la PWL que se repite y la SFFM;
- el **valor límite** exacto para la PWL sin repetición, la exponencial y el
  seno amortiguado (el condensador acaba cargado a ese valor).
"""

from __future__ import annotations

import cmath
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_transitorio as ST
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q

F = D(1000)
T = 1 / F
RC = 1e-4


def rc(onda) -> Circuit:
    c = Circuit("rc")
    c.add(Component("V1", "V", q("0 V"), {"+": "i", "-": "0"}, {"wave": onda}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "out"}))
    c.add(Component("C1", "C", q("100 nF"), {"1": "out", "2": "0"}))
    return c


def _pss(onda, div=400):
    return corre(rc(onda), Analisis("TRAN", {"mira": "out", "estacionario": str(T),
                                             "h": str(T / div)}))


def _h(f):
    return 1 / (1 + 1j * 2 * math.pi * f * RC)


def test_seno_con_retardo_contra_fasores():
    td = 3e-4
    r = _pss({"type": "sine", "vo": q("2 V"), "va": q("1 V"), "freq": F, "td": D(repr(td))})
    assert r.puntos[0][0] == 0                              # periódico desde t = 0
    h, w = _h(1000), 2 * math.pi * 1000
    peor = max(abs(float(v) - (2 + abs(h) * math.sin(w * (float(t) - td) + cmath.phase(h))))
               for t, v in r.puntos)
    assert peor < 1e-5, peor                                # error del trapecio, h = T/400


def test_am_contra_tres_tonos():
    td = 1e-4
    r = _pss({"type": "am", "va": q("1 V"), "oc": D(2), "fm": F, "fc": F * 4,
              "td": D(repr(td))}, div=4000)
    wm, wc = 2 * math.pi * 1000, 2 * math.pi * 4000

    def ref(t):
        tau = t - td
        out = 2 * abs(_h(4000)) * math.sin(wc * tau + cmath.phase(_h(4000)))
        for f, signo in ((3000, 1), (5000, -1)):
            hh = _h(f)
            out += signo * 0.5 * abs(hh) * math.cos(2 * math.pi * f * tau + cmath.phase(hh))
        return out
    peor = max(abs(float(v) - ref(float(t))) for t, v in r.puntos)
    assert peor < 1e-5, peor
    del wm


def _bruta(onda, desde, div=400):
    c = rc(onda)
    h = T / div
    # τ = RC = T/10: diez periodos dejan e^(−100) del transitorio
    larga = ST.integra(c, tstop=desde + T * 10, h=h)
    i = larga["tiempos"].index(desde + T * 10)
    return larga["nudos"]["out"][i]


@pytest.mark.parametrize("nombre,onda,desde", [
    ("pulse-td", {"type": "pulse", "v1": q("1 V"), "v2": q("2 V"), "td": D("2.5e-3"),
                  "tr": D("1e-5"), "tf": D("1e-5"), "width": D("4e-4"), "period": T},
     D("2e-3")),       # el último pulso que «falta» acaba en 1,92 ms
    ("pwl-r", {"type": "pwl", "points": [(D(0), q("1 V")), (D("1e-3"), q("2 V")),
                                         (D("1.5e-3"), q("1 V")), (D("2e-3"), q("2 V"))],
               "r": D("1e-3")}, D("1e-3")),
    ("sffm", {"type": "sffm", "vo": q("1 V"), "va": q("1 V"), "fc": F * 2, "mdi": D(1),
              "fs": F}, D(0)),
], ids=lambda x: x if isinstance(x, str) else "")
def test_periodicas_desde_un_instante_contra_fuerza_bruta(nombre, onda, desde):
    r = _pss(onda)
    assert r.puntos[0][0] == desde, nombre                  # el régimen en [k·T, (k+1)·T]
    if desde:
        assert any("periódicas desde" in p.regla for p in r.traza.pasos)
    estado = r.medidas["estacionario"]["estado"]["C1"]
    assert abs(estado - _bruta(onda, desde)) < D("1e-9"), nombre


@pytest.mark.parametrize("nombre,onda,limite", [
    ("pwl-sin-r", {"type": "pwl", "points": [(D(0), q("1 V")), (D("1e-3"), q("3 V"))]}, 3),
    ("exp", {"type": "exp", "v1": q("2 V"), "v2": q("5 V"), "td1": D("1e-4"),
             "tau1": D("1e-4"), "td2": D("5e-4"), "tau2": D("2e-4")}, 2),
    ("dsine", {"type": "dsine", "vo": q("2 V"), "va": q("1 V"), "freq": F, "td": D(0),
               "theta": D(100), "phase": D(0)}, 2),
    ("step", {"type": "step", "v1": q("0 V"), "v2": q("4 V"), "t0": D("1.5e-3")}, 4),
], ids=lambda x: x if isinstance(x, str) else "")
def test_constantes_en_el_limite(nombre, onda, limite):
    r = _pss(onda)
    assert max(abs(v - limite) for _t, v in r.puntos) < D("1e-12"), nombre
    if nombre in ("exp", "dsine"):
        assert any("tiende a" in p.regla for p in r.traza.pasos)


def test_ruido_no_tiene_regimen():
    with pytest.raises(EntradaInvalida, match="aleatoria"):
        _pss({"type": "noise", "vo": q("0 V"), "na": q("1 V"), "nt": D("1e-5"),
              "seed": D(1)})


@pytest.mark.parametrize("onda,motivo", [
    ({"type": "sine", "vo": q("0 V"), "va": q("1 V"), "freq": D(1500), "td": D(0)},
     "no cabe"),
    ({"type": "pulse", "v1": q("0 V"), "v2": q("1 V"), "td": D(0), "tr": D("1e-6"),
      "tf": D("1e-6"), "width": D("3e-4"), "period": D("7e-4")}, "no divide"),
    ({"type": "pwl", "points": [(D(0), q("0 V")), (D("1e-3"), q("1 V")),
                                (D("1.7e-3"), q("0 V"))], "r": D("1e-3")}, "no divide"),
], ids=["seno-otra-f", "pulse-otro-periodo", "pwl-otro-periodo"])
def test_periodos_que_no_casan_se_rehusan(onda, motivo):
    with pytest.raises(EntradaInvalida, match=motivo):
        ST.regimen_periodico(rc(onda), T)


@pytest.mark.parametrize("td,desde", [(D("6e-4"), D(0)), (D("8e-4"), D("1e-3")),
                                      (D("2.5e-3"), D("2e-3"))])
def test_pulso_con_retardo_desde_el_ultimo_pulso_que_falta(td, desde):
    """Antes de td el pulso vale v1, como su patrón salvo el último pulso que
    «falta» (td − periodo … td − periodo + tr + w + tf): coincide desde ahí."""
    onda = {"type": "pulse", "v1": q("1 V"), "v2": q("2 V"), "td": td, "tr": D("1e-5"),
            "tf": D("1e-5"), "width": D("3e-4"), "period": T}
    _c, d, _n = ST.regimen_periodico(rc(onda), T)
    assert d == desde
