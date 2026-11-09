# SPDX-License-Identifier: MIT
"""(2026-11-09) Una clave desconocida en una fuente V/I se rehúsa, en todos los motores.

Antes se ignoraba sin aviso: con un diodo, ``ac_magnitude`` (por ``ac_mag``) daba una
pequeña señal de 0 V. La lista (`mna.claves_fuente.CLAVES_FUENTE`) es el esquema del
Lab más las claves de frecuencia de `ac/problem` y las internas del lector SPICE y de
los trozos de una onda; se contrasta aquí con el esquema del Lab (otra lista,
mantenida aparte) y con las claves que leen los motores.

No cubre: claves desconocidas en componentes que no son fuentes (R, C, L... tienen
sus propias comprobaciones o ninguna), la UI.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import fasores as FA
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits.dc_completo import resuelve_dc_completo
from academic_core.domain.circuits.lab import serialize as S
from academic_core.domain.circuits.mna import claves_fuente as K
from academic_core.domain.circuits.mna.errors import InvalidCircuitError
from academic_core.domain.circuits.mna.transient import TransientConfig, solve_transient
from academic_core.domain.circuits.units import parse_quantity as q


def red(par, diodo=False, c_=False):
    c = Circuit("x")
    c.add(Component("V1", "V", q("10 V"), {"+": "s", "-": "0"}, par))
    c.add(Component("R1", "R", q("2 ohm"), {"1": "s", "2": "e"}))
    if diodo:
        c.add(Component("D1", "D", None, {"A": "e", "K": "0"},
                        {"Is": q("1e-14 A"), "Vt": q("0.025 V"), "n": q("1")}))
    elif c_:
        c.add(Component("C1", "C", q("1 uF"), {"1": "e", "2": "0"}))
    else:
        c.add(Component("R2", "R", q("2 ohm"), {"1": "e", "2": "0"}))
    return c


CASOS = {
    "dc": lambda p: resuelve_dc_completo(red(p)),
    "fasorial": lambda p: FA.solve_fasorial(red(p), "1 Hz"),
    "multi_no_lineal": lambda p: FA.solve_fasorial_multi(red(p, diodo=True), {"V1": "1 Hz"}),
    "pequena_senal": lambda p: FA.solve_fasorial(red(p, diodo=True), "1 Hz"),
    "laplace": lambda p: LC.tension_en_s(red(p), "e"),
    "transitorio": lambda p: solve_transient(red(p, c_=True), TransientConfig(
        method="BE", tstop=Decimal("1e-6"), h_init=Decimal("1e-7"), h_min=Decimal("1e-7"),
        h_max=Decimal("1e-7"), reltol=Decimal("1e-3"), abstol=Decimal("1e-6"), adaptive=False)),
}


@pytest.mark.parametrize("motor", sorted(CASOS))
@pytest.mark.parametrize("errata,buena", [("ac_magnitude", "ac_mag"), ("fase", "phase"),
                                         ("wav", "wave")])
def test_una_errata_se_rehusa_y_sugiere_la_buena(motor, errata, buena):
    try:
        r = CASOS[motor]({errata: q("1 V")})
    except Exception as exc:  # noqa: BLE001
        texto = str(exc)
    else:
        # `solve_transient` devuelve un estado en vez de lanzar: no puede ser éxito
        assert r.status.value == "invalid", r.status
        texto = " ".join(r.diagnostics)
    assert errata in texto and f"¿{buena!r}?" in texto, texto


def test_las_claves_validas_siguen_pasando():
    resuelve_dc_completo(red({"phase": Decimal(30), "phase_unit": "deg"}))
    FA.solve_fasorial(red({"frequency": "1 Hz"}), "1 Hz")
    FA.solve_fasorial(red({"ac_mag": q("1 V"), "ac_phase": Decimal(0)}, diodo=True), "1 Hz")


def test_la_lista_contiene_el_esquema_del_lab_y_las_de_frecuencia():
    from academic_core.domain.circuits.ac.problem import _FREQ_METADATA_KEYS
    assert S._VI_KEYS <= K.CLAVES_FUENTE
    assert set(_FREQ_METADATA_KEYS) <= K.CLAVES_FUENTE


def test_comprueba_ignora_lo_que_no_es_fuente():
    K.comprueba_claves_fuente(Component("R1", "R", q("1 ohm"), {"1": "a", "2": "b"}, {}))
    with pytest.raises(InvalidCircuitError, match="desconocida"):
        K.comprueba_claves_fuente(Component("I1", "I", q("1 A"), {"+": "a", "-": "b"},
                                            {"zzz": 1}))
