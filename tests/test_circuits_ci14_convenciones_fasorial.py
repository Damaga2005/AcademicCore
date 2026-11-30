# SPDX-License-Identifier: MIT
"""CI-14 (2026-11-28): cambiar una convención y ver la diferencia recalculada (Anexo C), con el
adaptador del régimen sinusoidal (``desde_fasorial``) y el cuaderno.

Oráculos a mano: RL serie con V = 10 V de pico, R = 10 Ω y X_L = 2π·159,155 Hz·10 mH = 10,000 Ω
(a 5 cifras): |Z| = 10√2, |I| = 1/√2 A de pico = 0,5 A eficaz, |V_L| = |I|·X_L = 7,071 V de pico =
5 V eficaz, φ_I = −45°, y P_R = I_ef²·R = 2,5 W **con cualquier convención de amplitud** (la
potencia media no depende de cómo se expresen las amplitudes). En dB, la razón 10 son 20 dB en
amplitud (20·log) y 10 dB en potencia (10·log).
"""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from academic_core.application.circuits_tutor import CircuitTutorService
from academic_core.domain.circuits.circuits.calc_tiempo import calc_db
from academic_core.domain.circuits.circuits.fasores import solve_fasorial
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.tutor import cuaderno as CU
from academic_core.errors import ValidationError

RL = parse_spice("t\nV1 a 0 10\nR1 a b 10\nL1 b 0 10m\n.end\n")[0]
F = "159.155 Hz"
ENTRADAS = {"circuito": RL, "frecuencia": F, "amplitud": "pico"}


@pytest.fixture()
def svc():
    return CircuitTutorService()


def _cerca(texto_valor: str, esperado: float, rel=1e-4) -> bool:
    return abs(float(Decimal(texto_valor)) - esperado) <= rel * abs(esperado)


def test_adaptador_fasorial_contra_la_cuenta_a_mano(svc):
    e = svc.explicable(solve_fasorial(RL, F))
    r = {x.nombre: x.valor for x in e.resultados}
    assert _cerca(r["|I(R1)|"], 1 / math.sqrt(2)) and _cerca(r["|V(b)|"], 10 / math.sqrt(2))
    assert _cerca(r["arg I(R1)"], -math.pi / 4) and _cerca(r["P(R1)"], 2.5)
    assert dict(e.convenciones) == {"exponencial": "e^{+jwt}", "valor_efectivo": "pico"}
    assert e.verificada and e.fuente == "fasorial"
    t = svc.explica(solve_fasorial(RL, F), "resumen")["texto"]
    assert "Régimen sinusoidal" in t and "0e+0" not in t


def test_pico_a_eficaz_cambia_las_amplitudes_y_no_la_potencia(svc):
    r = svc.cambia_convencion(solve_fasorial, ENTRADAS, "amplitud", "eficaz")
    assert r["texto"].startswith("Convención valor_efectivo: pico → V_ef. Recalculado:")
    cambios = {n: (a, b) for n, a, b in r["cambios"]}
    assert cambios["|I(R1)|"] == ("707.1 mA", "500 mA") and cambios["|V(b)|"] == ("7.071 V", "5 V")
    assert not any(n.startswith("P(") or n.startswith("arg") for n in cambios)   # P y fases iguales
    assert ["valor_efectivo", "V_ef"] in r["convenciones"] and r["verificada"]


def test_db_de_amplitud_a_potencia(svc):
    r = svc.cambia_convencion(calc_db, {"modo": "amplitud", "valor": "10"}, "modo", "potencia")
    assert "db: 20log10 → 10log10" in r["texto"]
    assert dict((n, (a, b)) for n, a, b in r["cambios"])["dB"] == ("20", "10")


def test_un_parametro_que_no_es_convencion_se_rehusa(svc):
    with pytest.raises(ValidationError, match="no cambian"):
        svc.cambia_convencion(solve_fasorial, ENTRADAS, "frecuencia", "1 kHz")
    with pytest.raises(ValidationError, match="no es una entrada"):
        svc.cambia_convencion(solve_fasorial, ENTRADAS, "fasor", "e^{-jwt}")
    with pytest.raises(ValidationError, match="no declara convenciones"):
        from academic_core.domain.circuits.circuits.calc_dispositivos import calc_bjt_ps
        svc.cambia_convencion(calc_bjt_ps, {"ic": "1m", "beta": "100"}, "beta", "200")
    with pytest.raises(ValidationError):
        svc.cambia_convencion(solve_fasorial, ENTRADAS, "", "eficaz")


def test_el_cuaderno_exporta_la_diferencia(svc):
    r = svc.cambia_convencion(solve_fasorial, ENTRADAS, "amplitud", "eficaz")
    c = svc.crea_cuaderno(solve_fasorial(RL, F), diferencias=(r["texto"],))
    md = svc.exporta_cuaderno(c, "md")
    assert "## Cambio de convención (recalculado por el motor)" in md and "707.1 mA → 500 mA" in md
    assert "| valor_efectivo | pico | declarada |" in md
    sin = svc.crea_cuaderno(solve_fasorial(RL, F))
    assert sin.digest != c.digest and "Cambio de convención" not in svc.exporta_cuaderno(sin, "md")
    with pytest.raises(ValidationError):
        svc.crea_cuaderno(solve_fasorial(RL, F), diferencias="un texto suelto")


def test_el_cuaderno_con_diferencias_se_guarda_y_se_carga(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "d"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    t = app.circuit_tutor
    r = t.cambia_convencion(solve_fasorial, ENTRADAS, "amplitud", "eficaz")
    c = t.crea_cuaderno(solve_fasorial(RL, F), diferencias=(r["texto"],))
    t.guarda_cuaderno("al", c)
    c2 = t.carga_cuaderno("al", c.digest)
    assert c2 == c and c2.diferencias == (r["texto"],)


def test_un_cuaderno_antiguo_sin_diferencias_sigue_cargando():
    from academic_core.application.circuits_tutor import _cuaderno_a_dict, _cuaderno_de_dict
    svc = CircuitTutorService()
    c = svc.crea_cuaderno(solve_fasorial(RL, F))
    d = _cuaderno_a_dict(c)
    del d["diferencias"]
    assert _cuaderno_de_dict(d) == c and isinstance(c, CU.Cuaderno)


def test_el_cuaderno_con_diferencias_se_adjunta_al_proyecto():
    """Regresión (2026-11-28): el campo nuevo rompía la validación del adjunto de CI-15."""
    import json
    from academic_core.application.circuits_tutor import _cuaderno_a_dict
    from academic_core.domain.circuits.circuits import proyecto_items as PI
    svc = CircuitTutorService()
    r = svc.cambia_convencion(solve_fasorial, ENTRADAS, "amplitud", "eficaz")
    d = _cuaderno_a_dict(svc.crea_cuaderno(solve_fasorial(RL, F), diferencias=(r["texto"],)))
    PI._valida_cuaderno(json.dumps(d))
    del d["diferencias"]
    PI._valida_cuaderno(json.dumps(d))                        # el formato anterior sigue valiendo
    d["diferencias"] = [1]
    with pytest.raises(Exception, match="diferencias"):
        PI._valida_cuaderno(json.dumps(d))
