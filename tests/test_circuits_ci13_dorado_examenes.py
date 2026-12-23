# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Conjunto dorado de exámenes reales transcritos (CI-13 §15.8 y Anexo E).

Cada fixture en ``tests/fixtures/circuits_exams/`` transcribe el enunciado y la
respuesta oficial de un examen real resuelto (sin PDF incrustado ni datos
personales, conforme a §19.1 / D9 / D17) y ejecuta el cálculo a través del
punto de entrada público del motor de Circuitos.
"""

from __future__ import annotations

import importlib
import json
from decimal import Decimal
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "circuits_exams"


def _resuelve_op(nombre_op: str):
    mod_name, fn_name = nombre_op.split(".", 1)
    mod = importlib.import_module(f"academic_core.domain.circuits.circuits.{mod_name}")
    return getattr(mod, fn_name)


def _casos_examenes():
    casos = []
    for path in sorted(FIXTURES_DIR.rglob("*.json")):
        if path.name == "errata.json":
            continue
        doc = json.loads(path.read_text(encoding="utf-8"))
        for caso in doc["casos"]:
            casos.append(pytest.param(doc, caso, id=caso["id"]))
    return casos


def _casos_errata():
    path = FIXTURES_DIR / "errata.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    return [pytest.param(caso, id=caso["id"]) for caso in doc["casos"]]


@pytest.mark.parametrize(("doc", "caso"), _casos_examenes())
def test_examen_oficial_coincide_con_el_motor(doc, caso):
    fn = _resuelve_op(caso["operacion"])
    res = fn(**caso["entrada"])
    assert res.sello.ok, f"Sello inválido en {caso['id']} ({doc['fuente']}): {res.sello}"
    assert res.traza and len(res.traza.pasos) >= 1
    tol_map = caso.get("tolerancia_rel", {})
    for clave, esperado in caso["oficial"].items():
        obtenido = res.valor[clave]
        if isinstance(esperado, (bool, int, list)):
            assert obtenido == esperado, (
                f"{caso['id']}.{clave}: motor={obtenido!r} != oficial={esperado!r}"
            )
        elif isinstance(esperado, str) and clave in tol_map:
            esp_d = Decimal(esperado)
            obt_d = Decimal(str(obtenido))
            tol = Decimal(tol_map[clave])
            err_rel = abs(obt_d - esp_d) / (abs(esp_d) if esp_d != 0 else Decimal("1"))
            assert err_rel <= tol, (
                f"{caso['id']}.{clave}: motor={obt_d} oficial={esp_d} "
                f"err_rel={err_rel:.4g} > tol={tol} ({caso.get('motivo_tolerancia', '')})"
            )
        else:
            assert str(obtenido) == str(esperado), (
                f"{caso['id']}.{clave}: motor={obtenido!r} != oficial={esperado!r}"
            )


@pytest.mark.parametrize("caso", _casos_errata())
def test_errata_anexo_e_resuelta_por_el_motor(caso):
    fn = _resuelve_op(caso["operacion"])
    res = fn(**caso["entrada"])
    assert res.sello.ok
    for clave, esperado in caso["esperado_motor"].items():
        obt_d = Decimal(str(res.valor[clave]))
        esp_d = Decimal(esperado)
        err_d = Decimal(caso["errata_tipica"][clave])
        tol = Decimal("1e-6") * max(Decimal("1"), abs(esp_d))
        assert abs(obt_d - esp_d) <= tol
        assert abs(obt_d - err_d) > Decimal("1e-3")


def test_errata_e03_superposicion_con_fuente_dependiente():
    """Anexo E E-03: anular una fuente dependiente al superponer da un resultado distinto al MNA."""
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.units import parse_quantity as q

    # Circuito: V1=10V en n1, R1=1k entre n1 y n2, R2=1k entre n2 y 0,
    # VCVS E1 (ganancia 2 controlada por V(n2)-0) en serie con R3=1k hacia n2.
    # MNA exacto: (V2-10)/1k + V2/1k + (V2 - 2*V2)/1k = 0 -> V2 = 10 V.
    # Errata (anular E1 a 0 V): (V2-10)/1k + V2/1k + V2/1k = 0 -> V2 = 10/3 V.
    c = Circuit(name="Anexo E E-03")
    c.add(Component("V1", "V", q("10 V"), {"+": "n1", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "n1", "2": "n2"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "n2", "2": "0"}))
    c.add(Component("E1", "E", q("2"), {"+": "n3", "-": "0"}, {"cp": "n2", "cn": "0"}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "n3", "2": "n2"}))
    res = resolver_dc(c)
    v_n2 = Decimal(str(res.solucion.tensiones["n2"]))
    assert abs(v_n2 - Decimal("10")) < Decimal("1e-9")
    assert abs(v_n2 - Decimal("10") / Decimal("3")) > Decimal("1")
