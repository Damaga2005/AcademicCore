"""Puerta de la matriz trazable de Circuitos (``docs/labs/CIRCUITS_MATRIX.md``).

Falla (cierra) cuando:

* el spec tiene un ítem ``CI-<FAM>-<n>`` que no está clasificado;
* un símbolo enlazado no existe en el código;
* el documento generado no coincide con los datos;
* el recuento no cuadra (ítems = ENLAZADO + SIN_PRUEBA + SIN_ENLACE).

No exige que todos los ítems estén enlazados: los huecos se **declaran**
(``SIN_ENLACE``), no se ocultan ni se ponen como éxito.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import circuits_matriz_logica as ML  # noqa: E402
from circuits_matriz_datos import EXCLUIDOS, ITEMS  # noqa: E402


def test_todos_los_items_del_spec_estan_clasificados_y_los_simbolos_existen():
    assert ML.analiza()["errores"] == []


def test_el_inventario_coincide_con_el_spec():
    spec = set(ML.items_del_spec())
    assert spec == set(ITEMS)
    assert not (spec & set(EXCLUIDOS))


def test_el_recuento_cuadra():
    filas = ML.analiza()["filas"]
    c = Counter(f["estado"] for f in filas)
    assert sum(c.values()) == len(filas) == len(ITEMS)
    assert set(c) <= {"ENLAZADO", "SIN_PRUEBA", "SIN_ENLACE"}


def test_un_simbolo_inexistente_se_detecta(monkeypatch):
    falso = dict(ITEMS)
    falso["CI-CCE-01"] = (("c.invariantes:no_existe_este_simbolo",), "")
    monkeypatch.setattr(ML, "ITEMS", falso)
    errores = ML.analiza()["errores"]
    assert any("CI-CCE-01" in e and "no_existe_este_simbolo" in e for e in errores)


def test_un_item_nuevo_en_el_spec_sin_clasificar_se_detecta(monkeypatch):
    recortado = {k: v for k, v in ITEMS.items() if k != "CI-CT-15"}
    monkeypatch.setattr(ML, "ITEMS", recortado)
    errores = ML.analiza()["errores"]
    assert any("CI-CT-15" in e and "sin clasificar" in e for e in errores)


def test_un_modulo_inexistente_se_detecta(monkeypatch):
    falso = dict(ITEMS)
    falso["CI-CT-01"] = (("ct.no_existe_modulo:foo",), "")
    monkeypatch.setattr(ML, "ITEMS", falso)
    assert any("no existe" in e for e in ML.analiza()["errores"])


def test_el_documento_generado_esta_al_dia():
    assert ML.DESTINO.exists(), "falta docs/labs/CIRCUITS_MATRIX.md: ejecuta circuits_matriz_logica.py --write"
    assert ML.DESTINO.read_text(encoding="utf-8") == ML.renderiza(ML.analiza())


def test_el_documento_no_cuenta_mas_enlazados_que_los_medidos():
    texto = ML.DESTINO.read_text(encoding="utf-8")
    c = Counter(f["estado"] for f in ML.analiza()["filas"])
    m = re.search(r"`ENLAZADO` \(símbolo existente y referenciado por pruebas\) \| (\d+)", texto)
    assert m and int(m.group(1)) == c["ENLAZADO"]


def test_los_metodos_de_ci1_se_enlazan_por_importar_el_modulo():
    # falso negativo corregido: se invocan por nombre desde resolver_dc(metodo=...)
    assert "test_circuits_ci1.py" in ML.pruebas_de("c", "metodo_nodal", "ejecuta")


def test_un_simbolo_sin_mencion_en_pruebas_queda_sin_prueba(monkeypatch):
    # el contador de SIN_PRUEBA no puede dar por probado lo que ningún test nombra
    assert ML.pruebas_de("c", "tramos", "SimboloQueNingunaPruebaNombra") == []


def test_scanner_ast_distingue_mencion_de_invocacion():
    solo_mencion = """def test_x():
    # calcular(x)
    texto = "calcular(x)"
"""
    assert not ML._contiene_llamada(solo_mencion, "calcular")
    llamada = """def test_x():
    assert calcular(2) == 2
"""
    assert ML._contiene_llamada(llamada, "calcular")
    atributo = """def test_x(obj):
    obj.calcular(2)
"""
    assert ML._contiene_llamada(atributo, "calcular")


def test_scanner_reconoce_dispatch_literal_de_metodo_ci1():
    texto = """from academic_core.domain.circuits.circuits import metodo_nodal
from academic_core.domain.circuits.circuits import solver as S
def test_nodal():
    resultado = S.resolver_dc(circuito(), metodo="NODAL")
    assert resultado.sello.ok
"""
    assert ML._despacha_metodo(texto, "metodo_nodal")
    assert not ML._despacha_metodo(texto, "metodo_mallas")
    # CI-1 llama con literal a MALLAS; NODAL lo pasa parametrizado y el escáner no lo ve
    assert "test_circuits_ci1.py" in ML.pruebas_que_invocan("metodo_mallas")


def test_scanner_no_confunde_mencion_textual_con_dispatch():
    texto = """def test_x():
    texto = 'resolver_dc(metodo="NODAL") metodo_nodal'
"""
    assert not ML._despacha_metodo(texto, "metodo_nodal")


def test_evidencia_ast_exige_import_del_modulo_correcto_y_asercion_local():
    correcto = """from academic_core.domain.circuits.circuits.invariantes import kcl as comprobar
def test_kcl():
    resultado = comprobar(circuito)
    assert resultado.ok
"""
    incorrecto = """from academic_core.domain.circuits.rf.margins import kcl
def test_kcl():
    resultado = kcl(circuito)
    assert resultado.ok
"""
    hallazgos = ML._evidencia_en_test(
        correcto, "academic_core.domain.circuits.circuits.invariantes", "kcl")
    assert hallazgos == [{
        "test": "test_kcl",
        "invocacion": "directa",
        "asercion_en_funcion": True,
    }]
    assert ML._evidencia_en_test(
        incorrecto, "academic_core.domain.circuits.circuits.invariantes", "kcl") == []


def test_evidencia_ast_reconoce_alias_de_modulo():
    texto = """from academic_core.domain.circuits.circuits import invariantes as inv
def test_kvl():
    assert inv.kvl(circuito).ok
"""
    hallazgos = ML._evidencia_en_test(
        texto, "academic_core.domain.circuits.circuits.invariantes", "kvl")
    assert hallazgos and hallazgos[0]["invocacion"] == "directa"
    assert hallazgos[0]["asercion_en_funcion"] is True


def test_analiza_expone_evidencia_separada_del_estado_heuristico():
    fila = next(f for f in ML.analiza()["filas"] if f["id"] == "CI-CCE-05")
    assert "evidencia_invocacion" in fila
    assert "pruebas_invocadas" in fila
    assert "pruebas_con_asercion" in fila
    # ENLAZADO conserva el significado histórico; no se renombra como verificado.
    assert fila["estado"] in {"ENLAZADO", "SIN_PRUEBA", "SIN_ENLACE"}


def test_evidencia_ast_reconoce_metodo_ci1_despachado_por_solver():
    texto = """from academic_core.domain.circuits.circuits import metodo_nodal
from academic_core.domain.circuits.circuits import solver as S
def test_nodal():
    resultado = S.resolver_dc(circuito(), metodo="NODAL")
    assert resultado.sello.ok
"""
    hallazgos = ML._evidencia_en_test(
        texto,
        "academic_core.domain.circuits.circuits.metodo_nodal",
        "ejecuta",
    )
    assert hallazgos == [{
        "test": "test_nodal",
        "invocacion": "dispatch",
        "asercion_en_funcion": True,
    }]


def test_evidencia_ci1_no_acepta_solver_homonimo_ajeno():
    texto = """from academic_core.domain.circuits.circuits import metodo_nodal
from unrelated.package import solver as S
def test_nodal():
    resultado = S.resolver_dc(circuito(), metodo="NODAL")
    assert resultado.sello.ok
"""
    hallazgos = ML._evidencia_en_test(
        texto,
        "academic_core.domain.circuits.circuits.metodo_nodal",
        "ejecuta",
    )
    assert hallazgos == []
