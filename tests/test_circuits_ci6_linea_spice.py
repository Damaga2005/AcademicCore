# SPDX-License-Identifier: MIT
"""CI-6 §8.13 (2026-12-02): la línea `Z` en SPICE y contra ngspice real.

- Exportar e importar: sin pérdidas como el elemento T (con TD, o con F y NL,
  la longitud eléctrica, que antes se rehusaba); con pérdidas como el elemento O
  con su ``.MODEL LTRA`` (antes no había forma).
- Contraste con **ngspice** (`external`, otra implementación): transitorio sin
  pérdidas y con distorsión (LTRA), alterna sin y con pérdidas. El LTRA de
  ngspice no admite G > 0: esas líneas quedan sin oráculo externo (se dice
  «unsupported» con el motivo; las contrastan las pruebas con la ABCD, Nyquist y
  el caso exacto sin distorsión de `test_circuits_ci6_linea_exacta.py`).
"""

from __future__ import annotations

import shutil
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import spice
from academic_core.domain.circuits.circuits.simulacion import Analisis
from academic_core.domain.circuits.mna.linea import parametros
from academic_core.domain.circuits.units import parse_quantity as q

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_ci6_linea_exacta import _escalon_con_perdidas, red  # noqa: E402


def _z(**p) -> Circuit:
    c = Circuit("s")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("Z1", "Z", None, {"1": "a", "2": "0", "3": "b", "4": "0"},
                    {k: q(v) for k, v in p.items()}))
    c.add(Component("R1", "R", q("50 ohm"), {"1": "b", "2": "0"}))
    return c


@pytest.mark.parametrize("p", [
    {"Z0": "50 ohm", "TD": "5 ns"},
    {"Z0": "75 ohm", "F": "100 MHz", "NL": "0.5"},
    {"Z0": "75 ohm", "F": "100 MHz"},
    {"Z0": "50 ohm", "TD": "5 ns", "R": "10 ohm"},
    {"Z0": "50 ohm", "TD": "5 ns", "R": "10 ohm", "G": "1 mS"},
], ids=["td", "nl-f", "f", "rlc", "rlgc"])
def test_ida_y_vuelta(p):
    c = _z(**p)
    texto, _avisos = spice.genera_spice_informe(c)
    c2, inf = spice.parse_spice(texto)
    (z,) = [x for x in c2.components if x.type == "Z"]
    a, b = parametros(c.components[1]), parametros(z)
    for k in ("z0", "td", "r", "g"):
        assert abs(getattr(a, k) - getattr(b, k)) <= D("1e-40") * max(1, abs(getattr(a, k))), k
    assert z.ref == "Z1" and z.pins == {"1": "a", "2": "0", "3": "b", "4": "0"}
    assert ("LTRA" in texto) == a.con_perdidas


def test_t_con_f_sin_nl_toma_el_cuarto_de_onda():
    c, _inf = spice.parse_spice("* t\nV1 a 0 1\nT1 a 0 b 0 Z0=50 F=1MEG\nR1 b 0 50\n.end\n")
    (z,) = [x for x in c.components if x.type == "Z"]
    assert parametros(z).td == D("0.25") / D(10 ** 6)


def test_ltra_de_ngspice_se_lee():
    texto = ("* ltra\nV1 a 0 1\nO1 a 0 b 0 LL\nR1 b 0 50\n"
             ".model LL LTRA(R=0.5 L=250n C=100p LEN=10)\n.end\n")
    c, _inf = spice.parse_spice(texto)
    (z,) = [x for x in c.components if x.type == "Z"]
    p = parametros(z)
    assert p.z0 == 50 and abs(p.td - D("5e-8")) < D("1e-40") and p.r == 5 and p.g == 0


@pytest.mark.parametrize("modelo,motivo", [
    (".model LL LTRA(R=1 C=100p LEN=1)", "RC sin L"),
    (".model LL LTRA(R=1 L=1u C=1p NOSE=1)", "parámetro desconocido"),
])
def test_ltra_fuera_de_la_z_se_rehusa(modelo, motivo):
    c, inf = spice.parse_spice(f"* t\nV1 a 0 1\nO1 a 0 b 0 LL\nR1 b 0 50\n{modelo}\n.end\n")
    assert not any(x.type == "Z" for x in c.components), motivo
    assert inf.ignoradas


# ---------------------------------------------------------------- ngspice ----



@pytest.mark.parametrize("nombre,circuito,analisis", [
    ("tran-sin-perdidas", _escalon_con_perdidas,
     {"tipo": "TRAN", "params": {"mira": "b", "tstop": "6e-8", "h": "1e-10", "inicio": "op"}}),
    ("tran-con-distorsion", lambda: _escalon_con_perdidas(R="10 ohm"),
     {"tipo": "TRAN", "params": {"mira": "b", "tstop": "4e-8", "h": "2.5e-10", "inicio": "op",
                                 "motor": "rapido"}}),
    ("ac-sin-perdidas", lambda: red(fuente="1 V"),
     {"tipo": "AC", "params": {"f1": 1e6, "f2": 1e8, "n": 9, "fuente": "V1", "entrada": "s",
                               "salida": "b"}}),
    ("ac-con-perdidas", lambda: red(fuente="1 V", R="10 ohm"),
     {"tipo": "AC", "params": {"f1": 1e6, "f2": 1e8, "n": 9, "fuente": "V1", "entrada": "s",
                               "salida": "b", "motor": "exacto"}}),
], ids=lambda x: x if isinstance(x, str) else "")
@pytest.mark.external
@pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")
def test_contra_ngspice(nombre, circuito, analisis):
    from academic_core.application.simulacion_contraste import simula
    r = simula(circuito(), Analisis(analisis["tipo"], analisis["params"]), "contraste")
    assert r.contraste.estado == "match", (nombre, r.contraste.detalle)
    assert r.contraste.comparados >= 9


@pytest.mark.external
@pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")
def test_con_g_ngspice_no_es_oraculo_y_se_dice():
    from academic_core.application.simulacion_contraste import simula
    r = simula(red(R="10 ohm", G="1 mS"), Analisis("OP"), "contraste")
    assert r.contraste.estado == "unsupported" and "G > 0" in r.contraste.detalle
