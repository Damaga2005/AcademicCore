# SPDX-License-Identifier: MIT
"""CI-13 ola 11: pregunta ``circuito`` con entrega como esquema ``circuits/1`` y con
dispositivos no lineales en continua (§15.4.3).

Oráculo independiente del Newton del laboratorio: el punto fijo de Shockley
I = (Vin − V)/R = Is·(e^(V/Vt) − 1) resuelto por bisección en ``float``.
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.circuits.schematic import SchematicDoc
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.exercises import EjercicioInvalido, carga, corrige

# Vt de la importación SPICE = kT/q a 27 °C con las constantes de ngspice 42 (CODATA 2014:
# 1,38064852e-23 · 300,15 / 1,6021766208e-19), medidas el 2026-12-10; antes, SI 2019
VT, IS = 0.025864917007157467, 1e-14
CLIP = "R1 IN OUT 1k\nD1 OUT 0 DM\n.MODEL DM D"


def _ej(**o):
    obj = {"id": "c", "tipo": "circuito", "puntos": 4, "referencia": CLIP,
           "tipos": ["R", "D"]}
    obj.update(o)
    return {"format": "circuits-exercise/1", "id": "NL", "datos": {}, "objetivos": [obj]}


def _paso(crudo, red):
    return corrige(carga(crudo), {"c": red}).por_paso[0]


def shockley(vin: float, r: float = 1000.0) -> float:
    lo, hi = min(0.0, vin), max(0.0, vin)
    if vin < 0:                               # en inversa V ≈ vin
        lo, hi = vin, 0.0
    for _ in range(300):
        m = (lo + hi) / 2
        f = (vin - m) / r - IS * (math.exp(m / VT) - 1)
        lo, hi = (m, hi) if f > 0 else (lo, m)
    return (lo + hi) / 2


def test_la_referencia_no_lineal_contra_shockley():
    ent = carga(_ej()).objetivos[0].entradas
    assert [float(v) for v, _ in ent] == [-2, -0.5, 0.5, 2]
    for vin, ref in ent:
        assert float(ref) == pytest.approx(shockley(float(vin)), abs=1e-9), vin


def test_entradas_propias_y_veredictos():
    c = _ej(entradas=["1 V", "3 V", "5 V"])
    assert _paso(c, CLIP).estado == "correcto"
    assert _paso(c, "R1 IN OUT 1k\nD1 OUT 0 DM\n.MODEL DM D").estado == "correcto"
    # un diodo con otro modelo (Is mayor) cambia el codo: ~0,5 V en vez de ~0,66 V
    otro = "R1 IN OUT 1k\nD1 OUT 0 DX\n.MODEL DX D(Is=1e-10)"
    assert _paso(c, otro).estado == "incorrecto"
    # sin diodo (solo R a masa) no es la misma red
    r = _paso(c, "R1 IN OUT 1k\nR2 OUT 0 1k")
    assert r.estado == "incorrecto"
    # diodo al revés: en directa no conduce
    assert _paso(c, "R1 IN OUT 1k\nD1 0 OUT DM\n.MODEL DM D").estado == "incorrecto"


def test_contraejemplo_con_la_entrada_y_el_nudo():
    c = _ej(entradas=["2 V"])
    r = _paso(c, "R1 IN OUT 1k\nD1 0 OUT DM\n.MODEL DM D")
    assert any("contraejemplo en Vin = 2 V, nodo OUT" in n for n in r.notas), r.notas


def test_restricciones_con_dispositivos():
    c = _ej(entradas=["2 V"], max_componentes=2)
    r = _paso(c, "R1 IN OUT 1k\nD1 OUT 0 DM\nD2 OUT 0 DM\n.MODEL DM D")
    assert r.estado == "incorrecto" and any("3 componentes; como mucho 2" in n for n in r.notas)
    c = _ej(entradas=["2 V"], tipos=["R", "D"], referencia="R1 IN OUT 1k\nR2 OUT 0 1k")
    assert _paso(c, "R1 IN OUT 1k\nR2 OUT 0 1k").estado == "correcto"      # sin diodos tampoco hay problema


@pytest.mark.parametrize("o, motivo", [
    ({"tipos": ["R"]}, "modelos no admitidos"),                     # referencia con diodo, tipos sin D
    ({"entradas": ["1 A"]}, "tensiones en V"),
    ({"entradas": []}, "tensiones en V"),
    ({"entradas": ["x"]}, "entradas"),
    ({"frecuencias": ["1 kHz"]}, "solo se compara"),
    ({"dc": True}, "solo se compara"),
    ({"tipos": ["R", "Z"]}, "tipos admitidos"),
])
def test_invalidos(o, motivo):
    with pytest.raises(EjercicioInvalido, match=motivo):
        carga(_ej(**o))


def test_entradas_sin_dispositivos_no_lineales():
    with pytest.raises(EjercicioInvalido, match="entradas solo vale"):
        carga(_ej(referencia="R1 IN OUT 1k\nR2 OUT 0 1k", tipos=["R"], entradas=["1 V"]))


def test_esperado_lista_las_entradas():
    assert "Vin = 2 V" in carga(_ej()).objetivos[0].corrige("", {}).esperado


def test_diodo_y_transitorio_conjuntos():
    c = _ej(entradas=["2 V"], transitorio={"tstop": "1 ms"})
    r = _paso(c, CLIP)
    assert r.estado in ("correcto", "no_verificado"), r.notas


# ---------------------------------------------------------------------------
# entrega como esquema circuits/1
# ---------------------------------------------------------------------------

def _esquema(netlist: str) -> str:
    c, _ = parse_spice("t\n" + netlist + "\n")
    return SchematicDoc.from_circuit(c, "x").to_json()


RC = "R1 IN OUT 1k\nC1 OUT 0 1u"


def _rc(**o):
    obj = {"id": "c", "tipo": "circuito", "puntos": 2, "referencia": RC, "frecuencias": ["1 kHz"]}
    obj.update(o)
    return {"format": "circuits-exercise/1", "id": "E", "datos": {}, "objetivos": [obj]}


def test_esquema_equivalente_correcto_y_distinto_no():
    ok = _paso(_rc(), _esquema("R1 IN OUT 2k\nC1 OUT 0 0.5u"))
    assert ok.estado == "correcto"
    assert _paso(_rc(), _esquema("R1 IN OUT 1k\nC1 OUT 0 2u")).estado == "incorrecto"


def test_el_esquema_y_el_netlist_dan_el_mismo_veredicto():
    for red in ("R1 IN OUT 1k\nC1 OUT 0 1u", "R1 IN OUT 1k\nC1 OUT 0 3u", "R1 IN OUT 5k\nR2 OUT 0 5k"):
        a = _paso(_rc(), red)
        b = _paso(_rc(), _esquema(red))
        assert a.estado == b.estado and a.puntos == b.puntos, red


def test_esquema_con_transitorio():
    assert _paso(_rc(transitorio={"tstop": "5 ms"}), _esquema("R1 IN OUT 2k\nC1 OUT 0 0.5u")).estado == "correcto"


@pytest.mark.parametrize("texto, motivo", [
    ("{", "ilegible"),
    ('{"format": "otro"}', "ilegible"),
    ("{" + '"x":' * 3 + "}", "ilegible"),
    ("{" + " " * 200001 + "}", "larga"),
], ids=["llave-sola", "otro-formato", "json-roto", "demasiado-largo"])   # en Windows un id largo no cabe en el entorno
def test_esquema_ilegible(texto, motivo):
    r = _paso(_rc(), texto)
    assert r.estado == "ilegible" and motivo in " ".join(r.notas), r.notas


def test_esquema_con_fuente_o_sin_puertos_se_rehusa():
    r = _paso(_rc(), _esquema("V1 IN 0 5\nR1 IN OUT 1k\nC1 OUT 0 1u"))
    assert r.estado == "ilegible" and "fuentes independientes" in " ".join(r.notas)
    r = _paso(_rc(), _esquema("R1 A B 1k\nC1 B 0 1u"))
    assert r.estado == "ilegible" and "falta el nodo" in " ".join(r.notas)


def test_la_referencia_tambien_puede_ser_un_esquema():
    ej = carga(_rc(referencia=_esquema(RC)))
    assert corrige(ej, {"c": RC}).por_paso[0].estado == "correcto"


# ---------------------------------------------------------------------------
# bordes y estados del motor (mutaciones vivas de la primera pasada)
# ---------------------------------------------------------------------------

def test_borde_exacto_la_misma_red_con_tolerancia_cero():
    # |a − r| = 0 ≤ 0: la comparación es «mayor que», no «mayor o igual»
    c = _ej(entradas=["2 V"], tol="0%", tol_abs="0 V")
    assert _paso(c, CLIP).estado == "correcto"
    t = _rc(transitorio={"tstop": "5 ms"}, tol="0%", tol_abs="0 V")
    assert _paso(t, RC).estado == "correcto"


def test_el_motor_no_converge_o_no_resuelve(monkeypatch):
    from academic_core.domain.circuits.mna import nonlinear as NL
    from academic_core.domain.circuits.mna import transient as TR
    ej = carga(_ej(entradas=["2 V"]))
    real = NL.solve_nonlinear_dc

    class R:
        status = NL.NonlinearStatus.MAX_ITERATIONS
        node_voltages = ()
    monkeypatch.setattr(NL, "solve_nonlinear_dc", lambda c: R())
    r = corrige(ej, {"c": CLIP}).por_paso[0]
    assert r.estado == "no_verificado" and "no converge" in " ".join(r.notas)
    monkeypatch.setattr(NL, "solve_nonlinear_dc", real)

    ej = carga(_rc(transitorio={"tstop": "5 ms"}))

    class T:
        def __init__(self, st):
            self.status, self.diagnostics = st, ("x",)
    monkeypatch.setattr(TR, "solve_transient", lambda c, cfg: T(TR.TransientStatus.UNSUPPORTED))
    r = corrige(ej, {"c": RC}).por_paso[0]
    assert r.estado == "no_verificado"
    monkeypatch.setattr(TR, "solve_transient", lambda c, cfg: T(TR.TransientStatus.DIVERGED))
    r = corrige(ej, {"c": RC}).por_paso[0]
    assert r.estado == "incorrecto" and "no tiene solución" in " ".join(r.notas)
