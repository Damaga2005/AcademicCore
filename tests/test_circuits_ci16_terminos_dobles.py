# SPDX-License-Identifier: MIT
"""CI-16 B2: los términos dobles de §17.8 se indexan para la búsqueda.

ripple/rizado, drain/drenador, gate/puerta, source/surtidor y slew rate/velocidad de
variación. Búsquedas de Circuitos que los usan: el buscador de calculadoras (§14.4,
`calculadoras.busca`) y el cableado por teclado de la paleta «/» (pines de MOS y JFET).
La propiedad que se exige: **las dos formas dan lo mismo**.
"""

from __future__ import annotations

import importlib
import pkgutil

import pytest

import academic_core.domain.circuits.circuits as paquete
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import editor_ayudas as EA
from academic_core.domain.circuits.circuits.calculadoras import CALC, busca
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.glosario import TERMINOS_DOBLES, variantes
from academic_core.domain.circuits.units import parse_quantity as q


@pytest.fixture(scope="module", autouse=True)
def registro_completo():
    """Las calculadoras se registran al importar su módulo: se importan todos."""
    for m in pkgutil.iter_modules(paquete.__path__):
        try:
            importlib.import_module(f"{paquete.__name__}.{m.name}")
        except ImportError:          # numpy u otra dependencia opcional que no está
            pass
    assert len(CALC) > 180


def _ids(consulta):
    return sorted(c.id for c in busca(consulta))


@pytest.mark.parametrize("fila", TERMINOS_DOBLES, ids=lambda f: "/".join(f))
def test_las_formas_de_un_termino_encuentran_lo_mismo(fila):
    resultados = {forma: _ids(forma) for forma in fila}
    assert len({tuple(v) for v in resultados.values()}) == 1, resultados


@pytest.mark.parametrize("consulta, debe", [
    ("ripple", "rizado"), ("slew rate", "slew"), ("velocidad de variacion", "slew"),
    ("gate", "puerta"),
])
def test_el_termino_en_ingles_encuentra_la_calculadora_del_titulo_en_espanol(consulta, debe):
    titulos = [c.titulo.lower() for c in busca(consulta)]
    assert any(debe in tit for tit in titulos), titulos


def test_sin_tildes_ni_mayusculas():
    assert _ids("Tensión") == _ids("tension") == _ids("TENSION")


def test_la_busqueda_de_siempre_no_cambia():
    assert any(c.id == "CI-CALC-divisor" for c in busca("divisor"))
    assert any(c.id == "CI-CALC-db" for c in busca("dB"))
    assert busca("xyzzy-no-existe") == []


def test_variantes_contraejemplo_una_palabra_sin_par_no_se_expande():
    assert variantes("divisor") == {"divisor"}
    assert {"ripple del convertidor", "rizado del convertidor"} <= variantes("Ripple del convertidor")


def _fet():
    c = Circuit("fet")
    c.add(Component("M1", "M", None, {"D": "n1", "G": "n2", "S": "0", "B": "0"}, {"model": "NM"}, {}))
    c.add(Component("J1", "J", None, {"D": "n3", "G": "n2", "S": "0"}, {"model": "NJ"}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "n1", "2": "n3"}, {}, {}))
    return c


@pytest.mark.parametrize("ref", ["M1", "J1"])
@pytest.mark.parametrize("pin, formas", [
    ("D", ("D", "drenador", "drain")),
    ("G", ("G", "puerta", "gate")),
    ("S", ("S", "fuente", "surtidor", "source")),
])
def test_el_cableado_por_teclado_acepta_los_dos_nombres_del_pin(ref, pin, formas):
    c = _fet()
    for forma in formas:
        assert EA.orden_conexion(c, f"conectar {ref}.{forma} R1.1") == (
            "conectar", (ref, pin), ("R1", "1")), forma


def test_un_pin_que_no_existe_se_sigue_rechazando():
    with pytest.raises(EntradaInvalida, match="no tiene el pin"):
        EA.orden_conexion(_fet(), "conectar M1.colector R1.1")
    with pytest.raises(EntradaInvalida, match="no tiene el pin"):
        EA.orden_conexion(_fet(), "conectar R1.drain M1.D")
