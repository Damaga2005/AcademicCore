"""Puerta del inventario de familias C-01 a C-13 de Circuitos.

Falla (cierra) cuando:

* una viñeta de ``COVERAGE_CATALOG.md`` §4 no está clasificada, o sobra una;
* una referencia no existe (ítem ``CI-*`` fuera de la matriz, módulo o símbolo
  inexistente);
* una viñeta ``PARCIAL`` o ``SIN_ENLACE`` no declara su motivo;
* ``docs/labs/CIRCUITS_INVENTARIO_FAMILIAS.md`` no coincide con los datos;
* el recuento no cuadra.

No exige que todas las viñetas estén enlazadas: los huecos se declaran.
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import circuits_inventario_familias_logica as IL  # noqa: E402
from circuits_inventario_familias_datos import INVENTARIO  # noqa: E402


def _copia():
    return {f: dict(v) for f, v in INVENTARIO.items()}


def test_todas_las_vinetas_estan_clasificadas_y_las_referencias_existen():
    assert IL.analiza()["errores"] == []


def test_el_inventario_coincide_con_el_catalogo():
    cat = IL.vinetas_del_catalogo()
    assert list(cat) == [f"C-{n:02d}" for n in range(1, 14)]
    for fam, (_, vinetas) in cat.items():
        assert vinetas, fam
        assert set(vinetas) == set(INVENTARIO[fam]), fam


def test_el_recuento_cuadra():
    filas = IL.analiza()["filas"]
    total = sum(len(v) for _, v in IL.vinetas_del_catalogo().values())
    c = Counter(f["estado"] for f in filas)
    assert sum(c.values()) == len(filas) == total
    assert set(c) <= set(IL.ESTADOS)


def test_el_documento_esta_al_dia():
    assert IL.main(["--check"]) == 0


def test_una_vineta_sin_clasificar_se_detecta(monkeypatch):
    falso = _copia()
    del falso["C-01"]["KCL/KVL"]
    monkeypatch.setattr(IL, "INVENTARIO", falso)
    assert any("KCL/KVL" in e and "sin clasificar" in e for e in IL.analiza()["errores"])


def test_una_vineta_inventada_se_detecta(monkeypatch):
    falso = _copia()
    falso["C-02"]["viñeta que no existe"] = (("CI-CCE-09",), False, "")
    monkeypatch.setattr(IL, "INVENTARIO", falso)
    assert any("no está en el catálogo" in e for e in IL.analiza()["errores"])


def test_un_id_fuera_de_la_matriz_se_detecta(monkeypatch):
    falso = _copia()
    falso["C-01"]["KCL/KVL"] = (("CI-CCE-999",), False, "")
    monkeypatch.setattr(IL, "INVENTARIO", falso)
    assert any("CI-CCE-999" in e for e in IL.analiza()["errores"])


def test_un_simbolo_inexistente_se_detecta(monkeypatch):
    falso = _copia()
    falso["C-01"]["MNA"] = (("c.metodo_mna:no_existe_este_simbolo",), False, "")
    monkeypatch.setattr(IL, "INVENTARIO", falso)
    assert any("no_existe_este_simbolo" in e for e in IL.analiza()["errores"])


def test_un_modulo_inexistente_se_detecta(monkeypatch):
    falso = _copia()
    falso["C-01"]["MNA"] = (("c.modulo_que_no_existe:ejecuta",), False, "")
    monkeypatch.setattr(IL, "INVENTARIO", falso)
    assert any("no existe" in e for e in IL.analiza()["errores"])


def test_parcial_o_sin_enlace_sin_motivo_se_detecta(monkeypatch):
    falso = _copia()
    falso["C-01"]["MNA"] = (("c.metodo_mna:ejecuta",), True, "")
    falso["C-01"]["Millman"] = ((), False, "")
    monkeypatch.setattr(IL, "INVENTARIO", falso)
    errores = IL.analiza()["errores"]
    assert any("parcial sin motivo" in e for e in errores)
    assert any("SIN_ENLACE sin motivo" in e for e in errores)


def test_un_simbolo_sin_pruebas_da_sin_prueba(monkeypatch):
    # energia_almacenada existe y ninguna prueba la nombra (comprobado el 2026-12-08)
    falso = _copia()
    falso["C-03"]["energía"] = (("c.transitorio_metricas:energia_almacenada",), False, "")
    monkeypatch.setattr(IL, "INVENTARIO", falso)
    fila = next(f for f in IL.analiza()["filas"]
                if f["familia"] == "C-03" and f["vineta"] == "energía")
    assert fila["estado"] == "SIN_PRUEBA"


def test_los_huecos_se_declaran_y_no_se_cuentan_como_enlazados(monkeypatch):
    filas = {(f["familia"], f["vineta"]): f for f in IL.analiza()["filas"]}
    assert filas[("C-09", "MOSFET")]["estado"] == "ENLAZADO"
    assert filas[("C-12", "cables")]["estado"] == "PARCIAL"
    # Comprueba además que un SIN_ENLACE real nunca se promociona a ENLAZADO
    falso = _copia()
    falso["C-09"]["límites"] = ((), False, "hueco sintético de prueba")
    monkeypatch.setattr(IL, "INVENTARIO", falso)
    filas_f = {(f["familia"], f["vineta"]): f for f in IL.analiza()["filas"]}
    assert filas_f[("C-09", "límites")]["estado"] == "SIN_ENLACE"
