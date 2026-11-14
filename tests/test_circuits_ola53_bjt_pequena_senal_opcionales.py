# SPDX-License-Identifier: MIT
"""Ola 53 (§9.4.2): opcionales del BJT en el incremental dibujado.

- «El dibujo da "equivalente en T" e "híbrido-π" conmutables».
- «ro opcional con VA» (``ro = VA/IC``).
- «rb: rbb′ — opcional».

VA y rbb′ se dan como opciones de la transformación, por pieza
(``va={"Q1": "50 V"}``): el Ebers-Moll del motor exige sus siete parámetros
exactos y no admite otros en la pieza.

Oráculo: la ganancia **analítica** de un emisor común con la entrada ideal en
la base, ``Av = −gm·(RC ∥ ro)·rπ/(rπ + rbb′)``, con ``gm`` y ``rπ`` del punto
Q del motor. La entrada llega por un condensador de 1 F (0,16 mΩ a 1 kHz): la
base ve la fuente casi ideal (error relativo < 1e-7). El incremental se resuelve en AC con el motor de alterna (otro
camino que la fórmula). El modelo en T, además, debe dar **lo mismo** que el
híbrido-π en todos los nudos (es el mismo circuito visto desde fuera).

Lo que no se prueba: un punto Q con Early (el Ebers-Moll del motor no lo
tiene; ``ro`` se añade sobre el punto sin Early, como en los libros).
"""

from __future__ import annotations

import os
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import dibujo as B
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q

RC = D(1000)


def emisor_comun():
    c = Circuit("ec")
    c.add(Component("V1", "V", q("0 V"), {"+": "i", "-": "0"},
                    {"ac_mag": q("1 mV"), "ac_phase": D(0)}))
    c.add(Component("C1", "C", q("1 F"), {"1": "i", "2": "b"}))   # 0,16 mΩ a 1 kHz
    c.add(Component("V3", "V", q("2 V"), {"+": "bb", "-": "0"}))
    c.add(Component("R3", "R", q("100 kohm"), {"1": "bb", "2": "b"}))
    c.add(Component("V2", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "vcc", "2": "c"}))
    params = {"polarity": "NPN", "Is": q("1e-14 A"), "Bf": q("100"), "Br": q("1"),
              "Nf": q("1"), "Nr": q("1"), "Vt": q("25.85 mV")}
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"}, params))
    return c


def _ac(circuito, f="1 kHz"):
    from academic_core.domain.circuits.ac.solver import solve_ac
    exc = Circuit(circuito.name + "_ac")
    for c in circuito.components:
        ac = (c.parameters or {}).get("ac_mag")
        if c.type.upper() in ("V", "I") and ac is not None:
            c = Component(c.ref, c.type, ac, dict(c.pins), dict(c.parameters), dict(c.metadata or {}))
        exc.add(c)
    sol = solve_ac(exc, f)
    out = {}
    for v in sol.node_voltages:
        z = getattr(v, "value", getattr(v, "phasor", None))
        re_ = z.re if isinstance(z.re, D) else D(z.re.numerator) / D(z.re.denominator)
        im_ = z.im if isinstance(z.im, D) else D(z.im.numerator) / D(z.im.denominator)
        out[v.node] = complex(float(re_), float(im_))
    return out


def _q1(tr):
    pq = tr.datos["punto_q"]
    return pq


def _gm_rpi(circuito):
    from academic_core.domain.circuits.ac.small_signal import solve_small_signal_ac
    p = solve_small_signal_ac(circuito, "1 kHz").bjt_parameters[0]
    return float(p.g_m), float(p.r_pi), float(abs(p.i_c0))


def test_pi_sin_extras_igual_que_antes():
    tr = B.transformacion(emisor_comun(), "pequena_senal")
    assert tr.aplicable and not tr.datos["comprobado_sin_extras"]
    gm, rpi, _ic = _gm_rpi(emisor_comun())
    av = _ac(tr.circuito)["c"] / 1e-3
    assert av.real == pytest.approx(-gm * float(RC), rel=1e-6)


def test_modelo_en_t_da_lo_mismo_en_todos_los_nudos():
    pi = B.transformacion(emisor_comun(), "pequena_senal")
    t = B.transformacion(emisor_comun(), "pequena_senal", modelo_bjt="T")
    assert t.aplicable, t.motivo_no
    a, b = _ac(pi.circuito), _ac(t.circuito)
    for n in a:
        assert abs(a[n] - b[n]) <= 1e-9 * max(1e-9, abs(a[n])), n
    q1 = next(s for s in t.sustituciones if s.ref == "Q1")
    assert "equivalente en T" in q1.despues and q1.regla == "TR-SS-5-Q-T"
    gm, rpi, _ic = _gm_rpi(emisor_comun())
    re_ = next(c for c in t.circuito.components if c.ref == q1.destinos[0])
    alfa = gm * rpi / (gm * rpi + 1)
    assert float(re_.value.value) == pytest.approx(alfa / gm, rel=1e-12)


def test_ro_con_va_contra_la_formula():
    va = 50
    c = emisor_comun()
    tr = B.transformacion(c, "pequena_senal", va={"Q1": f"{va} V"})
    assert tr.aplicable, tr.motivo_no
    assert tr.datos["comprobado_sin_extras"]
    gm, rpi, ic = _gm_rpi(c)
    ro = va / ic
    av = _ac(tr.circuito)["c"] / 1e-3
    assert av.real == pytest.approx(-gm * (1000 * ro / (1000 + ro)), rel=1e-6)
    assert any("ro = VA/IC" in h for h in tr.datos["hipotesis_bjt"])


def test_rbb_contra_la_formula():
    c = emisor_comun()
    tr = B.transformacion(c, "pequena_senal", rbb={"q1": "200 ohm"})      # sin distinguir mayúsculas
    assert tr.aplicable, tr.motivo_no
    gm, rpi, _ic = _gm_rpi(c)
    av = _ac(tr.circuito)["c"] / 1e-3
    assert av.real == pytest.approx(-gm * 1000 * rpi / (rpi + 200), rel=1e-6)


def test_los_tres_a_la_vez():
    c = emisor_comun()
    tr = B.transformacion(c, "pequena_senal", modelo_bjt="T", va={"Q1": "80 V"},
                          rbb={"Q1": q("150 ohm")})
    assert tr.aplicable, tr.motivo_no
    gm, rpi, ic = _gm_rpi(c)
    ro = 80 / ic
    av = _ac(tr.circuito)["c"] / 1e-3
    # en T, ro va de colector a emisor igual: Av = −gm·(RC∥ro)·rπ/(rπ + rbb′)
    # (la equivalencia T ↔ π deja igual la red vista desde fuera)
    assert av.real == pytest.approx(-gm * (1000 * ro / (1000 + ro)) * rpi / (rpi + 150), rel=1e-6)


def test_sin_opciones_no_se_anade_nada():
    tr = B.transformacion(emisor_comun(), "pequena_senal", va={}, rbb=None)
    assert tr.aplicable
    assert tr.datos["hipotesis_bjt"] == () and not tr.datos["comprobado_sin_extras"]
    refs = [c.ref for c in tr.circuito.components]
    assert len([r for r in refs if r.startswith("R9")]) == 1          # solo rπ
    assert not any(n.endswith("_bi") for c in tr.circuito.components for n in c.pins.values())


@pytest.mark.parametrize(("kw", "msg"), [
    ({"modelo_bjt": "h"}, "modelo del BJT"),
    ({"va": {"Q1": "-5 V"}}, "VA"),
    ({"va": {"Q1": "0 V"}}, "VA"),
    ({"rbb": {"Q1": "0 ohm"}}, "rbb"),
    ({"va": {"Q7": "50 V"}}, "no es un BJT"),
    ({"rbb": {"R2": "50 ohm"}}, "no es un BJT"),
])
def test_entradas_malas(kw, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        B.transformacion(emisor_comun(), "pequena_senal", **kw)


def test_numero_sin_unidad_se_entiende_en_la_unidad_base():
    a = B.transformacion(emisor_comun(), "pequena_senal", va={"Q1": 50})
    b = B.transformacion(emisor_comun(), "pequena_senal", va={"Q1": "50 V"})
    assert a.circuito.to_storage() == b.circuito.to_storage()


def test_el_paso_a_paso_llega_al_mismo_circuito():
    c = emisor_comun()
    kw = {"modelo_bjt": "T", "va": {"Q1": "50 V"}, "rbb": {"Q1": "200 ohm"}}
    ps = B.pasos(c, "pequena_senal", **kw)
    tr = B.transformacion(c, "pequena_senal", **kw)
    assert ps[-1].circuito.to_storage() == tr.circuito.to_storage()
    hip = " ".join(ps[-1].capas.get("hipotesis") or ())
    assert "sin ro ni rbb′" in hip


def test_la_correspondencia_sigue_cuadrando():
    from academic_core.domain.circuits.circuits.correspondencia import correspondencia
    c = emisor_comun()
    ps = B.pasos(c, "pequena_senal", modelo_bjt="T", va={"Q1": "50 V"}, rbb={"Q1": "200 ohm"})
    corr = correspondencia(ps)
    destinos = {f.destino for f in corr.desde("Q1")}
    assert len(destinos) == 4                                 # rbb′, re, gm, ro


# --- el diálogo de la página ----------------------------------------------

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from tests.test_circuits_ci3_ui import core  # noqa: E402,F401,F811  (fixture)

def test_el_dialogo_pide_modelo_va_y_rbb_por_bjt(qtbot, core, monkeypatch):
    from tests.test_circuits_ci3_ui import _panel
    panel = _panel(qtbot, core)
    monkeypatch.setattr(panel, "_current_circuit", emisor_comun)
    visto = {}

    def falso(_parent, _titulo, campos, **_kw):
        visto["claves"] = [c[0] for c in campos]
        return {"f": "2 kHz", "simplificar": "si", "modelo_bjt": "T", "va:Q1": "50 V",
                "rbb:Q1": ""}

    monkeypatch.setattr("academic_core.ui.circuits.prompt_form", falso)
    params = panel._ask_transform_params("pequena_senal")
    assert visto["claves"] == ["f", "simplificar", "modelo_bjt", "va:Q1", "rbb:Q1"]
    assert params == {"f": "2 kHz", "simplificar": True, "modelo_bjt": "T",
                      "va": {"Q1": "50 V"}, "rbb": {}}
    tr = B.transformacion(emisor_comun(), "pequena_senal", **params)
    assert tr.aplicable, tr.motivo_no


def test_sin_bjt_el_dialogo_pide_frecuencia_y_simplificar(qtbot, core, monkeypatch):
    from tests.test_circuits_ci3_ui import _panel
    panel = _panel(qtbot, core)
    visto = {}

    def falso(_parent, _titulo, campos, **_kw):
        visto["claves"] = [c[0] for c in campos]
        return {"f": "", "simplificar": "no"}

    monkeypatch.setattr("academic_core.ui.circuits.prompt_form", falso)
    sin_q = Circuit("x")
    sin_q.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}))
    monkeypatch.setattr(panel, "_current_circuit", lambda: sin_q)
    assert panel._ask_transform_params("pequena_senal") == {"f": "1 kHz"}
    assert visto["claves"] == ["f", "simplificar"]
