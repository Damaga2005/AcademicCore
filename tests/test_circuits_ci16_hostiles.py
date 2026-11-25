# SPDX-License-Identifier: MIT
"""CI-16 D11 (y D1/D3): la lista completa de §20.1 «Seguridad», por las entradas reales.

§20.1: netlists hostiles (`.include` de rutas del sistema, `.control shell`, subcircuitos
recursivos, números gigantes, ficheros de GB, JSON profundo) → error seguro, sin colgarse ni
consumir memoria sin límite. Cada caso entra por el servicio (`importar_spice`,
`importar_circuits1`) o por la lectura de ficheros de la interfaz (`ArchivosMenu._lee`,
`lee_fichero_acotado`), con un tope de tiempo y de memoria (`tracemalloc`) por caso.

Qué **no** cubre: los importadores de KiCad, LTspice y Falstad con estos mismos textos
(tienen sus pruebas propias de CI-4/CI-15) ni un proceso real de ngspice (D5).
"""

from __future__ import annotations

import builtins
import os
import time
import tracemalloc

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.application import AcademicApp
from academic_core.config import Settings
from academic_core.errors import to_ui_error

TOPE_S = 5.0
TOPE_MEMORIA = 64 * 2 ** 20      # 64 MiB de pico por caso


@pytest.fixture()
def eng(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "data"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    core.engineering.create_project("P")
    return core.engineering


def _acotado(fun):
    """(resultado o excepción, segundos, pico de memoria en bytes)."""
    tracemalloc.start()
    t0 = time.perf_counter()
    try:
        r = fun()
    except Exception as exc:  # noqa: BLE001 — se clasifica después
        r = exc
    t = time.perf_counter() - t0
    _act, pico = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return r, t, pico


SPICE = {
    "include_del_sistema": ("t\n.include /etc/passwd\nV1 a 0 1\nR1 a 0 1k\n.end\n", "lee ficheros"),
    "lib_del_sistema": ("t\n.lib /etc/shadow tt\nV1 a 0 1\nR1 a 0 1k\n.end\n", "lee ficheros"),
    "control_shell": ("t\nV1 a 0 1\nR1 a 0 1k\n.control\nshell rm -rf /\n.endc\n.end\n",
                      ".control"),
    "subcircuito_recursivo": (("t\n.subckt A p q\nX1 p q A\n.ends\nX1 a 0 A\nV1 a 0 1\n"
                               "R1 a 0 1k\n.end\n"), "recursivo"),
    "recursion_mutua": (("t\n.subckt A p q\nX1 p q B\n.ends\n.subckt B p q\nX1 p q A\n.ends\n"
                         "X1 a 0 A\nV1 a 0 1\nR1 a 0 1k\n.end\n"), "recursivo"),
    "exponente_gigante": ("t\nV1 a 0 1\nR1 a 0 1k\nR2 a 0 1e999999999\n.end\n",
                          "fuera de rango"),
    "cien_mil_cifras": ("t\nV1 a 0 1\nR1 a 0 1k\nR2 a 0 " + "9" * 100_000 + "\n.end\n", None),
}


@pytest.mark.parametrize("caso", sorted(SPICE))
def test_netlist_hostil_se_rehusa_con_motivo_sin_leer_ni_ejecutar(eng, monkeypatch, caso):
    texto, motivo = SPICE[caso]
    abiertos = []
    original = builtins.open

    def vigila(f, *a, **k):
        if str(f).startswith(("/etc", "/root", "/proc")):
            abiertos.append(str(f))
        return original(f, *a, **k)
    monkeypatch.setattr(builtins, "open", vigila)
    import subprocess
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail(f"proceso {a}"))
    r, t, pico = _acotado(lambda: eng.importar_spice("P", texto, caso))
    assert t < TOPE_S and pico < TOPE_MEMORIA, (t, pico)
    assert not abiertos, abiertos
    if isinstance(r, Exception):                          # error seguro: con código, sin traza
        ui = to_ui_error(r)
        assert ui.error_code.startswith("AC-") and "Traceback" not in ui.safe_message
        return
    nombre, informe = r
    ignoradas = " ".join(f"{linea} {m}" for linea, m in informe.ignoradas)
    assert ignoradas, informe                             # se dice qué no se trajo
    if motivo:
        assert motivo in ignoradas, ignoradas
    circuito = eng.repo.load_circuit("P", nombre)
    refs = {c.ref for c in circuito.components}
    assert "R2" not in refs                               # el valor hostil no entra
    assert all("shell" not in str(c.parameters) for c in circuito.components)


def test_fichero_de_gb_se_rehusa_sin_leerlo(tmp_path):
    from academic_core.application.circuits_archivos import lee_fichero_acotado
    grande = tmp_path / "grande.json"
    with open(grande, "wb") as fh:                        # disperso: no ocupa disco
        fh.truncate(3 * 2 ** 30)
    r, t, pico = _acotado(lambda: lee_fichero_acotado(grande))
    assert isinstance(r, ValueError) and "supera" in str(r)
    assert t < 1.0 and pico < 2 ** 20, (t, pico)
    assert to_ui_error(r).error_code == "AC-LIM-001"


def test_el_menu_archivo_no_lee_de_mas_si_el_fichero_crece(tmp_path, monkeypatch, qtbot):
    """Regresión CI-16 D3: `_lee` comprobaba con `stat` y luego leía el fichero entero; si
    crecía entre medias se leía sin tope. Ahora lee como mucho el tope + 1."""
    from academic_core.domain.circuits.circuits import formato as F
    from academic_core.ui import circuits_archivos as UA
    monkeypatch.setattr(F, "MAX_CIRCUIT_FILE_BYTES", 1000)
    monkeypatch.setattr(UA, "MAX_CIRCUIT_FILE_BYTES", 1000)
    ruta = tmp_path / "crece.json"
    ruta.write_bytes(b"x" * 5000)
    real = type(ruta).stat

    def stat_de_antes(self, *a, **k):                    # el tamaño que tenía al mirarlo
        s = real(self, *a, **k)
        return os.stat_result((s.st_mode, s.st_ino, s.st_dev, s.st_nlink, s.st_uid, s.st_gid,
                               10, s.st_atime, s.st_mtime, s.st_ctime))
    monkeypatch.setattr(type(ruta), "stat", stat_de_antes)
    menu = UA.ArchivosMenu.__new__(UA.ArchivosMenu)
    with pytest.raises(ValueError, match="supera 1000 bytes"):
        menu._lee(ruta)


def test_json_profundo_de_circuits1_se_rehusa_acotado(eng):
    profundo = '{"formato": "circuits/1", "x": ' + "[" * 200_000 + "]" * 200_000 + "}"
    r, t, pico = _acotado(lambda: eng.importar_circuits1("P", profundo, "hondo"))
    assert isinstance(r, Exception), r
    assert t < TOPE_S and pico < TOPE_MEMORIA, (t, pico)
    ui = to_ui_error(r)
    assert ui.error_code == "AC-LIM-001" and "anidado" in ui.safe_message, ui


@pytest.mark.parametrize(("valor", "codigo", "texto"), [
    ("1e999999999", "AC-VAL-001", None),                  # no representable: se rehúsa
    ("9" * 100_000, "AC-LIM-001", "256 caracteres"),       # antes ~140 s leyéndolo
    ("1e-999999999", None, None),                         # representable: entra, sin colgarse
], ids=["exponente", "cien_mil_cifras", "exponente_negativo"])
def test_numero_gigante_en_circuits1_acotado(eng, valor, codigo, texto):
    """Un `circuits/1` exportado de verdad con el valor de R1 cambiado por uno hostil.

    Regresión CI-16 D11: «1e999999999» se leía y el guardado reventaba con `decimal.Overflow`;
    cien mil cifras tardaban unos 140 s en leerse (`contrato.magnitud`)."""
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("d")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}))
    eng.save_circuit("P", c)
    original = eng.exportar_circuits1("P", "d")
    hostil = original.replace('"unidad": "kΩ",\n   "valor": "1"',
                              f'"unidad": "kΩ",\n   "valor": "{valor}"')
    assert hostil != original
    r, t, pico = _acotado(lambda: eng.importar_circuits1("P", hostil, "gigante"))
    assert t < TOPE_S and pico < TOPE_MEMORIA, (t, pico)
    if codigo is None:
        nombre = r[0]
        assert len(eng.repo.load_circuit("P", nombre).components) == 2
        return
    assert isinstance(r, Exception), r
    assert not isinstance(r, ArithmeticError), r
    ui = to_ui_error(r)
    assert ui.error_code == codigo, ui
    if texto:
        assert texto in ui.safe_message, ui
