# SPDX-License-Identifier: MIT
"""Oleada 6 (validacion externa, regla 11): catalogo trazable ejecutado
a traves del motor, conteos separados (coinciden/difieren/no soportados),
oraculos metamorficos independientes y puerta que falla cerrada si un
caso oficial difiere."""

from __future__ import annotations

import dataclasses

import pytest

from academic_core.domain.circuits.physics import calcular
from academic_core.domain.circuits.physics import validacion_externa as VE


def test_informe_coincide_en_todos_los_casos_en_alcance():
    inf = VE.ejecutar_validacion_externa()
    assert (inf["en_alcance"], inf["coinciden"], inf["difieren"],
            inf["sin_valor_o_error"], inf["no_soportados"]) == (280, 280, 0, 0, 5)
    for fila in inf["detalle"]:
        assert fila["estado"] == "coincide", fila
        assert fila["motor"] is not None and fila["fuente"] and fila["operacion"]
        assert abs(fila["motor"] - fila["esperado"]) <= fila["tol_abs"] + fila["tol_rel"] * abs(fila["esperado"]), fila


def test_catalogo_trazable_y_clasificado():
    ids = [c.id for c in VE.CASOS_VALIDACION]
    assert len(ids) == len(set(ids)) == 280
    por_tipo = {}
    for c in VE.CASOS_VALIDACION:
        assert c.fuente and c.cantidad and c.nota_tolerancia and (c.tol_rel > 0 or c.tol_abs > 0)
        por_tipo[c.tipo] = por_tipo.get(c.tipo, 0) + 1
    assert por_tipo == {"oficial": 274, "analitico": 2, "experimental": 4}


def test_no_soportados_declarados_nunca_cuentan_como_resueltos():
    ids_ns = {c["id"] for c in VE.CASOS_NO_SOPORTADOS}
    assert ids_ns == {"OpenStax 2:4.1", "OpenStax 2:4.9", "OpenStax 2:16.1", "OpenStax 3:11.6",
                      "OpenStax 1:11.27"}
    for c in VE.CASOS_NO_SOPORTADOS:
        assert any(k in c["motivo"] for k in ("PARCIAL", "SIN", "FUERA"))
    ids_ok = {f["id"] for f in VE.ejecutar_validacion_externa()["detalle"]}
    assert ids_ns.isdisjoint(ids_ok)


def test_oraculo_metamorfico_linealidad_en_esferas():
    # Propiedad fisica independiente del motor: en electrostatica lineal,
    # duplicar todas las cargas duplica potenciales y cargas inducidas.
    base = {"radios_m": [0.02, 0.05, 0.06], "carga_Q1_C": 10.0e-9,
            "carga_Q2_C": 30.0e-9, "accion_tierra": "tierra_interior"}
    r1 = calcular({"operacion": "calculadora_conductors_i_capacitat_general",
                   "entrada": dict(base)})
    doble = dict(base, carga_Q1_C=20.0e-9, carga_Q2_C=60.0e-9)
    r2 = calcular({"operacion": "calculadora_conductors_i_capacitat_general",
                   "entrada": doble})
    assert r1.ok and r2.ok
    assert r2.valores["Q1_final_C"] == pytest.approx(
        2.0 * r1.valores["Q1_final_C"], rel=1e-9)
    assert r2.valores["energia_final_J"] == pytest.approx(
        4.0 * r1.valores["energia_final_J"], rel=1e-9)


def test_oraculo_metamorfico_kepler_tercera_ley():
    # Propiedad independiente (tercera ley): T escala como a^(3/2).
    def periodo(a):
        r = calcular({"operacion": "calculadora_gravitacio_kepler_orbites",
                      "entrada": {"masa_central_kg": 1.989e30,
                                  "masa_satelite_kg": 5.972e24,
                                  "r_eval_m": a, "r_periapsis_m": a,
                                  "r_apoapsis_m": a}})
        assert r.ok
        return r.valores["periodo_orbital_s"]

    t1 = periodo(1.496e11)
    t8 = periodo(8.0 * 1.496e11)
    assert t8 / t1 == pytest.approx(8.0 ** 1.5, rel=1e-9)


def test_un_mismatch_hace_fallar_el_informe(monkeypatch):
    # Puerta que falla cerrada: si un caso difiere, el informe lo registra
    # como difiere (y el primer test exige difieren == 0).
    alterados = tuple(
        dataclasses.replace(c, esperado=c.esperado * 1.5)
        if c.id == "V02" else c for c in VE.CASOS_VALIDACION)
    monkeypatch.setattr(VE, "CASOS_VALIDACION", alterados)
    inf = VE.ejecutar_validacion_externa()
    assert inf["difieren"] == 1 and inf["coinciden"] == 279
    fila = next(f for f in inf["detalle"] if f["id"] == "V02")
    assert fila["estado"] == "difiere"

def test_no01_resuelto_directo_con_a_en_perfil():
    # NO01 cerrado: el enunciado da rho = a*r^n y el motor lo acepta tal
    # cual dentro de «perfil», sin reparametrizar a rho_0 en el test.
    entrada = {"simetria": "esferica", "radio_exterior_m": 0.08,
               "radio_interior_m": 0.0,
               "perfil": {"tipo": "potencia", "n": 2.0, "a": 5.0},
               "r_eval_m": 0.08}
    r = calcular({"operacion": "calculadora_electrostatica_continua_simetries",
                  "entrada": entrada})
    assert r.ok
    assert r.valores["carga_total_Q"] == pytest.approx(4.1177e-5, rel=1e-3)
    # La forma con «a» en la raíz da el mismo resultado (equivalencia)
    r2 = calcular({"operacion": "calculadora_electrostatica_continua_simetries",
                   "entrada": {"simetria": "esferica", "radio_exterior_m": 0.08,
                               "radio_interior_m": 0.0, "a": 5.0, "n": 2.0,
                               "r_eval_m": 0.08}})
    assert r2.ok
    assert r2.valores["carga_total_Q"] == pytest.approx(
        r.valores["carga_total_Q"], rel=1e-12)


def test_la_masa_de_relleno_ntnu_no_cambia_lo_pedido():
    from academic_core.domain.circuits.physics.calculadoras import calcular
    from academic_core.domain.circuits.physics.validacion_examenes_ntnu import CASOS

    _, _, op, datos, esperados, _ = CASOS[0]
    valores = calcular({"operacion": op, "entrada": {**datos, "m": 7.3 * datos["m"]}}).valores
    for magnitud, oficial, _, tol in esperados:
        assert abs(valores[magnitud] - oficial) <= tol * abs(oficial)


def test_la_entrada_con_ni_exige_cada_dato():
    import pytest

    from academic_core.domain.circuits.physics.calculadoras import calcular
    from academic_core.domain.circuits.physics.validacion_examenes_dispositivos import CASOS

    for _, _, op, datos, _, _ in (CASOS[0], CASOS[3], CASOS[-1]):
        for clave in datos:
            resto = {k: v for k, v in datos.items() if k != clave}
            with pytest.raises(Exception):
                calcular({"operacion": op, "entrada": resto})


def test_los_indices_de_relleno_no_cambian_la_densidad():
    from academic_core.domain.circuits.physics.calculadoras import calcular
    from academic_core.domain.circuits.physics.validacion_examenes_dispositivos import CASOS

    _, _, op, datos, ((magnitud, oficial, _, tol),), _ = next(c for c in CASOS if c[0] == "D09")
    valores = calcular({"operacion": op, "entrada": {**datos, "h": 3, "k": 2, "l": 1}}).valores
    assert abs(valores[magnitud] - oficial) <= tol * oficial
