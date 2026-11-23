# SPDX-License-Identifier: MIT
"""CI-16 §19.2, filas E7 y E9: tamaño de fichero importado (20 MB) y longitud de una expresión (4 096).

Decisión del 2026-11-23 (opción A): el código se ajusta al spec.
- **E7:** antes había cinco topes de fichero importado: 16 MiB (`formato`), 20 MiB (SPICE), 2 MiB
  (`.lib` y ejercicios B.2) y 1 MB (biblioteca de componentes). Ahora hay **uno**,
  `formato.MAX_CIRCUIT_FILE_BYTES` = 20 MiB, que cumple «20 MB» con las dos lecturas (10⁶ o 2²⁰).
- **E9:** las expresiones de usuario (`.param`, valores `{…}` del editor y de `.MODEL`) pasan todas
  por `spice_expr.evalua`, que antes cortaba en 2 000 caracteres y ahora en 4 096.

Fronteras: justo en el tope se acepta, uno más se rechaza **por tamaño**, y una entrada entre el tope
viejo y el nuevo ya no se rechaza por tamaño (si falla, es por su contenido).

Qué **no** cubre: el tope de 256 caracteres de `symbolic/expr.py`, el motor simbólico que comparte
MathLab. Cambiarlo afectaría a otro laboratorio y queda fuera de alcance (matriz E9). Tampoco el
tiempo de importar un fichero de 20 MiB, que no se ha medido.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuits import biblioteca_componentes as BC
from academic_core.domain.circuits.circuits import formato as F
from academic_core.domain.circuits.circuits import importa_lib as IL
from academic_core.domain.circuits.circuits import parametros as P
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits import spice_expr as SE
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.exercises import importa as EJ

MIB = 1024 * 1024


def test_un_solo_tope_de_fichero_y_cumple_los_20_mb_del_spec():
    tope = F.MAX_CIRCUIT_FILE_BYTES
    assert tope == 20 * MIB and tope >= 20 * 10**6
    assert SP.MAX_BYTES == IL.MAX_BYTES == BC.MAX_BYTES == EJ.MAX_BYTES == tope


_POR_TAMANO = ("supera", "más de", "de más de", "demasiado")


def _rechazo_por_tamano(fn, texto) -> bool:
    try:
        fn(texto)
    except Exception as exc:           # noqa: BLE001 — se mira el motivo, no el tipo
        msg = str(exc).lower()
        return any(p in msg for p in _POR_TAMANO) and ("byte" in msg or "mb" in msg)
    return False


IMPORTADORES = {
    "biblioteca de componentes": BC.ComponentLibrary.from_json,
    "lib de fabricante": lambda t: IL.importa_lib(t, "x.lib", "prueba"),
    "ejercicios B.2": EJ.importa_json,
}


@pytest.mark.parametrize("nombre", sorted(IMPORTADORES))
def test_frontera_de_tamano_de_cada_importador(nombre):
    fn = IMPORTADORES[nombre]
    assert _rechazo_por_tamano(fn, " " * (F.MAX_CIRCUIT_FILE_BYTES + 1)), "uno más: por tamaño"
    # entre el tope viejo (≤ 2 MiB) y el nuevo: ya no se rechaza por tamaño
    assert not _rechazo_por_tamano(fn, " " * (3 * MIB))


def test_un_fichero_de_17_mib_ya_no_se_rechaza_por_tamano_en_formato():
    """El tope viejo de `formato` (16 MiB) cubría Touchstone, `.raw`, `circuits/1` y proyecto."""
    texto = "{" + " " * (17 * MIB) + "}"
    try:
        F.lee_json_limitado(texto)
    except EntradaInvalida as exc:
        assert "supera" not in str(exc), exc
    with pytest.raises(EntradaInvalida, match="supera"):
        F.lee_json_limitado(" " * (F.MAX_CIRCUIT_FILE_BYTES + 1))


def _expr(longitud: int) -> tuple[str, Decimal]:
    """«10+1+1…» de exactamente `longitud` caracteres y su valor (calculado aparte)."""
    unos = (longitud - 2) // 2
    cabeza = "1" * (longitud - 2 * unos)
    return cabeza + "+1" * unos, Decimal(cabeza) + unos


@pytest.mark.parametrize("n", [4095, 4096])
def test_una_expresion_de_hasta_4096_caracteres_se_evalua(n):
    texto, valor = _expr(n)
    assert len(texto) == n
    assert SE.evalua(texto) == valor
    assert SE.evalua("{" + texto + "}") == valor            # las llaves no cuentan
    assert P.entorno({"a": texto})["a"] == valor             # vía `.param`


def test_una_expresion_de_4097_caracteres_se_rechaza():
    texto, _ = _expr(4097)
    with pytest.raises(EntradaInvalida, match="demasiado larga"):
        SE.evalua(texto)
    with pytest.raises(EntradaInvalida, match="demasiado larga"):
        P.entorno({"a": texto})


def test_el_tope_viejo_de_2000_ya_no_corta():
    texto, valor = _expr(3000)
    assert SE.evalua(texto) == valor
    c, inf = SP.parse_spice(f"t\n.param RA={{{texto}}}\nV1 a 0 1\nR1 a 0 {{RA}}\n.end\n")
    assert not inf.ignoradas, inf.ignoradas
    assert next(x for x in c.components if x.ref == "R1").value.to_base() == valor
