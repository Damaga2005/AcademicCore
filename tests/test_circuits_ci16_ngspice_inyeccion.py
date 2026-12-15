# SPDX-License-Identifier: MIT
"""CI-16 D4 (§19.1): nada de lo que escriba el usuario llega a ngspice como orden.

**Defecto demostrado el 2026-11-23 con ngspice 42 real.** Un nombre de red con saltos de línea,
`"a 0 1\\n.control\\nshell touch MARCA\\n.endc\\n*"`, pasaba por `Circuit.to_netlist()` sin
escaparse, y `NgSpiceBackend.run` lo ejecutaba: ngspice creó el fichero `MARCA`, es decir, ejecutó
una orden del sistema. Ese nombre puede llegar por un fichero importado o por la base de datos.
El título del circuito tenía el mismo hueco.

Arreglo en dos capas:
1. **Modelo** (`circuit.py`): el título, los nombres de red y la hoja de un bloque no admiten
   caracteres de control;
2. **Frontera** (`NgSpiceBackend.run` → `deck_prohibido`): se rechaza cualquier netlist con
   caracteres de control o con una línea `.control`, `.endc`, `.include`, `.inc`, `.lib` o `.exec`.
   El netlist de salud del programa se admite; las pruebas de plazo y cancelación de F7-A, que usan
   un `.control` propio, van por el método interno `_ejecuta`.

El importador SPICE ya rechazaba `.INCLUDE`/`.LIB` siempre y descartaba los bloques `.control`
(`test_circuits_spice.py`). Aquí se fija, además, que eso sigue así.

Qué **no** cubre: órdenes que el propio ngspice lea de un `.spiceinit` del usuario (fuera del
programa), ni los motores externos que no son ngspice.
"""

from __future__ import annotations

import shutil

import pytest

from academic_core.domain.circuits.circuit import Circuit, CircuitError, Component
from academic_core.domain.circuits.units import parse_quantity as q
from academic_core.infrastructure.ngspice import (
    HEALTH_NETLIST,
    NgSpiceBackend,
    deck_prohibido,
)

INYECCIONES = ["a 0 1\n.control\nshell touch MARCA\n.endc\n*", "a\r.control", "a\x00b",
               "a\x0bb", "a .control", "a\x85b"]


@pytest.mark.parametrize("red", INYECCIONES)
def test_el_modelo_no_admite_nombres_de_red_con_control(red):
    with pytest.raises(CircuitError, match="caracteres de control"):
        Component("R1", "R", q("1 kohm"), {"1": red, "2": "0"})


def test_ni_en_un_bloque():
    with pytest.raises(CircuitError, match="caracteres de control"):
        Component("X1", "X", None, {"a": "n\n.control"},
                  {"sheet": "h", "pins": [["a", "l"]]})
    with pytest.raises(CircuitError, match="caracteres de control"):
        Component("X1", "X", None, {"a": "n"}, {"sheet": "h\n.control", "pins": [["a", "l"]]})


def test_ni_en_el_titulo_del_circuito():
    with pytest.raises(CircuitError, match="caracteres de control"):
        Circuit("t\n.control\nshell x\n.endc")


def test_los_nombres_de_siempre_siguen_valiendo():
    c = Circuit("Divisor (v2) · Ω")
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out_1"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "out_1", "2": "0"}))
    assert "R1 in out_1" in c.to_netlist()


@pytest.mark.parametrize("deck, motivo", [
    ("* t\nV1 a 0 1\n.control\nshell x\n.endc\n.end\n", ".control"),
    ("* t\n  .INCLUDE /etc/passwd\n.end\n", ".include"),
    ("* t\n.inc x.lib\n.end\n", ".inc"),
    ("* t\n.lib modelos.lib tt\n.end\n", ".lib"),
    ("* t\r.control\r.end\r", ".control"),
    ("* t\nR1 a\x0b0 1\n.end\n", "caracteres de control"),
])
def test_la_frontera_rechaza_ordenes_y_ficheros(deck, motivo):
    assert motivo in deck_prohibido(deck)
    with pytest.raises(ValueError, match="rechazado por seguridad"):
        NgSpiceBackend("").run(deck)


def test_la_frontera_deja_pasar_lo_normal():
    assert deck_prohibido(HEALTH_NETLIST) == ""
    assert deck_prohibido("* t\nV1 a 0 DC 1 AC 1\nR1 a 0 1k ; .control en comentario\n"
                          ".op\n.print dc v(a)\n.end\n") == ""


def test_el_importador_spice_sigue_rechazando_include_y_control():
    from academic_core.domain.circuits.circuits import spice as SP
    c, inf = SP.parse_spice("t\nV1 a 0 1\nR1 a 0 1k\n.include /etc/passwd\n.lib x\n"
                            ".control\nshell touch MARCA\n.endc\n.end\n", "t")
    motivos = " ".join(m for _l, m in inf.ignoradas)
    assert "seguridad" in motivos and ".control" in motivos
    assert "shell" not in c.to_netlist()


@pytest.mark.external
@pytest.mark.skipif(shutil.which("ngspice_con") is None and shutil.which("ngspice") is None, reason="ngspice no está instalado")
def test_con_ngspice_real_la_orden_inyectada_ya_no_se_ejecuta(tmp_path):
    """El ataque de 2026-11-23, contra la frontera y con el modelo esquivado a propósito."""
    marca = tmp_path / "MARCA"
    import os as _os
    _cmd = f"mkdir {marca}" if _os.name == "nt" else f"touch {marca}"
    red = f"a 0 1\n.control\nshell {_cmd}\n.endc\n*"
    deck = f"* t\nV1 {red} 0 1V\nR9 a 0 1k\n.op\n.end\n"     # lo que daba to_netlist antes
    with pytest.raises(ValueError, match="rechazado por seguridad"):
        NgSpiceBackend("").run(deck)
    assert not marca.exists()
    # control: por la vía sin filtro (solo para el programa) la orden sí se ejecuta, así que la
    # prueba de arriba no pasa por no saber ejecutar
    NgSpiceBackend("")._ejecuta(deck)
    assert marca.exists()
