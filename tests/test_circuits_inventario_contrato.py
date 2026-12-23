"""Puerta de la pasada automática del contrato §2 sobre las viñetas de Circuitos.

Falla cuando el documento generado no coincide, cuando una viñeta pierde un
punto medido, cuando un punto no medido deja de declararse NO_REVISADO o cuando
la heurística deja de distinguir un caso conocido.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import circuits_inventario_contrato_logica as CL  # noqa: E402


def _fila(res, familia, vineta):
    return next(f for f in res["filas"] if f["familia"] == familia and f["vineta"] == vineta)


def test_el_documento_esta_al_dia():
    assert CL.main(["--check"]) == 0


def test_cada_vineta_tiene_todos_los_puntos_medidos():
    res = CL.analiza()
    assert res["errores"] == []
    for f in res["filas"]:
        assert set(f["punto"]) == set(CL.MEDIDOS), f["vineta"]


def test_los_21_puntos_del_contrato_estan_y_los_no_medidos_se_declaran():
    assert list(CL.CRITERIOS) == list(range(4, 25))
    for k, (_, como) in CL.CRITERIOS.items():
        if k not in CL.MEDIDOS:
            assert como.startswith("NO_REVISADO"), k
    texto = CL.renderiza(CL.analiza())
    assert "NO_REVISADO en todas las viñetas: 4, 5, 6, 7, 8, 9, 10, 15, 17, 18" in texto


def test_la_ci_nunca_sale_como_hecha():
    assert all(f["punto"][23] in {"no", "—"} for f in CL.analiza()["filas"])


def test_sin_enlace_no_inventa_puntos(monkeypatch):
    import circuits_inventario_familias_logica as IL  # noqa: PLC0415
    falso = {fam: dict(vs) for fam, vs in IL.INVENTARIO.items()}
    falso["C-09"]["límites"] = ((), False, "hueco sintético de prueba")
    monkeypatch.setattr(IL, "INVENTARIO", falso)
    f = _fila(CL.analiza(), "C-09", "límites")
    assert f["estado"] == "SIN_ENLACE"
    assert {f["punto"][k] for k in (11, 12, 13, 14, 16, 19, 20, 21, 22)} == {"—"}


def test_casos_conocidos():
    res = CL.analiza()
    # calc_divisor: calculadora con traza (t.anade) y segundo camino por MNA
    f = _fila(res, "C-03", "divisores")
    assert f["punto"][16] == "sí"
    assert f["punto"][13] == "sí"
    assert f["punto"][14] == "sí"
    # calc_reciprocidad: calculadora con traza y segundo camino
    f = _fila(res, "C-01", "reciprocidad")
    assert f["punto"][13] == "sí"
    assert f["punto"][16] == "sí"
    # los métodos de CI-1 los verifica la tubería solver.resolver_dc
    assert _fila(res, "C-01", "nodos")["punto"][14] == "tubería"


def test_la_heuristica_de_traza_distingue(monkeypatch):
    sin = "c.calc_dc:calc_divisor"
    CL._cache_fuente.pop(sin, None)
    texto_original = CL._fuente(sin)
    fn, mod, nodo = texto_original
    monkeypatch.setitem(CL._cache_fuente, sin, ("def f(): return 1", "x = 1", nodo))
    assert CL._nivel(sin, CL.PAT_PASOS) == "no"
    monkeypatch.setitem(CL._cache_fuente, sin, ("def f(): return 1", "traza = 1", nodo))
    assert CL._nivel(sin, CL.PAT_PASOS) == "módulo"
