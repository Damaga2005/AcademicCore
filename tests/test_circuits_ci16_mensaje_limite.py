# SPDX-License-Identifier: MIT
"""CI-16 E11 (§19.2): al llegar a un límite, el usuario lee **qué** límite y qué hacer.

**Defecto corregido (2026-11-25).** Los límites de E1–E8 ya rechazaban a tiempo y su excepción
decía el número y qué hacer («el límite de la simulación es 2000: simula una parte…»), pero ese
texto no llegaba nunca a la pantalla: `to_ui_error` (que no deja pasar `str(exc)`, para no filtrar
rutas ni trazas) convertía todos en «El valor no es válido. Revisa el campo resaltado…», sin campo
resaltado y sin decir qué pasaba. Ahora cada sitio marca su excepción con
`errors.limite_superado` y `to_ui_error` da `AC-LIM-001` con el mensaje del límite (sin nada que
parezca una ruta, hasta 400 caracteres) y una acción.

Qué comprueba, por cada límite, **con su punto de entrada real** (el que ya prueban
`test_circuits_ci16_limites.py` en la frontera), y con la excepción del tipo de siempre:
- el código es `AC-LIM-001`, el aviso es WARNING y el texto dice el número del límite;
- lo que no es un límite (un JSON roto, un nombre vacío) sigue con el aviso genérico;
- la excepción conserva su tipo y su `code` (`LabConfigError` sigue con el suyo);
- en la interfaz, `show_ui_error` enseña ese texto en el diálogo;
- lo que parece una ruta se quita del mensaje.

Qué **no** cubre: los límites que no son una excepción sino un **estado** del resultado (el
transitorio que se para en `MAX_STEPS` con el diagnóstico «step budget» y el Monte Carlo nativo
de 100 001 iteraciones): los enseña cada vista a su manera; el plazo de 60 s (`AC-SIM-003`, ya
tenía mensaje propio); el tope de 256 del motor simbólico (MathLab, fuera de alcance, E9).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from test_circuits_ci16_limites import _cadena_de_hojas, _escalera, _expr, _hz

from academic_core.errors import LIMITE_SUPERADO, limite_superado, to_ui_error


def _lanza(fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        return e
    raise AssertionError("no se rechazó")


def _mna(n_comp, paralelo):
    from academic_core.domain.circuits.mna.problem import check_size
    return lambda: check_size(_escalera(n_comp, paralelo=paralelo))


def _pasos():
    from academic_core.domain.circuits.mna.problem import MAX_NODES_STEPS, check_size
    return lambda: check_size(_escalera(301), MAX_NODES_STEPS)


def _fichero():
    from academic_core.domain.circuits.circuits import formato as F
    return lambda: F.lee_json_limitado(b"{}" * 10, max_bytes=5)


def _json_hondo():
    from academic_core.domain.circuits.circuits import formato as F
    return lambda: F.lee_json_limitado('{"a":' * 70 + "1" + "}" * 70)


def _touchstone(monkeypatch):
    from academic_core.domain.circuits.circuits import touchstone as T
    monkeypatch.setattr(T, "MAX_CIRCUIT_FILE_BYTES", 10)
    return lambda: T.lee_touchstone("# Hz S RI R 50\n" * 3)


def _raw(monkeypatch):
    from academic_core.domain.circuits.circuits import importa_raw as R
    monkeypatch.setattr(R, "MAX_CIRCUIT_FILE_BYTES", 10)
    return lambda: R.lee_raw(b"Title: t\n" * 3)


def _lee_acotado(tmp_path):
    from academic_core.application.circuits_archivos import lee_fichero_acotado
    ruta = tmp_path / "grande.json"
    ruta.write_bytes(b"x" * 100)
    return lambda: lee_fichero_acotado(ruta, 10)


def _barrido_ac():
    from academic_core.domain.circuits.ac import response as R
    return lambda: R._normalize_frequencies(_hz(100_001))


def _rejilla_bode():
    from academic_core.domain.circuits.ac.bode import log_frequencies
    return lambda: log_frequencies("1 mHz", 10_000, 100_001)


def _barrido_lab():
    from academic_core.domain.circuits.lab.model import AnalysisKind, AnalysisSpec
    return lambda: AnalysisSpec(AnalysisKind.AC_SWEEP.value, frequencies=tuple(_hz(100_001)),
                                input_source="V1", output_p="b")


def _mc():
    from academic_core.domain.circuits.circuits.mc_config import ConfigMC
    return lambda: ConfigMC(iteraciones=100_001)


def _gum():
    from academic_core.domain.circuits.metrology import o7_montecarlo as O7
    return lambda: O7.simular_gum(None, {}, semilla=1, muestras=O7.MAX_MUESTRAS_GUM + 1,
                                  resultado=None)


def _expresion():
    from academic_core.domain.circuits.circuits import spice_expr as SE
    return lambda: SE.evalua(_expr(4097)[0])


def _profundidad():
    from academic_core.domain.circuits.circuits.bloques import aplanar
    top, bib = _cadena_de_hojas(17)
    return lambda: aplanar(top, bib)


def _editor(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    core.engineering.create_project("P")
    c = _escalera(5000, paralelo=True)                  # fuente + 5 000 R = 5 001 componentes
    return lambda: core.engineering.save_circuit("P", c)


#: límite → (cómo dispararlo, el número que tiene que salir en el mensaje)
CASOS = {
    "E1 componentes de la simulación": (lambda **_: _mna(2001, True), "2000"),
    "E1 componentes del editor": (lambda tmp_path, monkeypatch, **_: _editor(tmp_path, monkeypatch), "5000"),
    "E2 nodos de la simulación": (lambda **_: _mna(2001, False), "2000"),
    "E2 nodos con pasos": (lambda **_: _pasos(), "300"),
    "E3 barrido AC": (lambda **_: _barrido_ac(), "100\u00a0000"),
    "E3 rejilla de Bode": (lambda **_: _rejilla_bode(), "100\u00a0000"),
    "E3 barrido del laboratorio": (lambda **_: _barrido_lab(), "100\u00a0000"),
    "E6 Monte Carlo de tolerancias": (lambda **_: _mc(), "100000"),
    "E6 Monte Carlo del GUM": (lambda **_: _gum(), "1000000"),
    "E7 fichero circuits/proyecto": (lambda **_: _fichero(), "5 bytes"),
    "E7 fichero en disco": (lambda tmp_path, **_: _lee_acotado(tmp_path), "10 bytes"),
    "E7 Touchstone": (lambda monkeypatch, **_: _touchstone(monkeypatch), "10 bytes"),
    "E7 .raw": (lambda monkeypatch, **_: _raw(monkeypatch), "10 bytes"),
    "E7 JSON anidado": (lambda **_: _json_hondo(), "64"),
    "E8 profundidad de bloques": (lambda **_: _profundidad(), "16"),
    "E9 longitud de una expresión": (lambda **_: _expresion(), "4096"),
}


@pytest.mark.parametrize("caso", sorted(CASOS))
def test_cada_limite_llega_con_su_mensaje(caso, tmp_path, monkeypatch):
    dispara, numero = CASOS[caso]
    exc = _lanza(dispara(tmp_path=tmp_path, monkeypatch=monkeypatch))
    ui = to_ui_error(exc)
    assert ui.error_code == LIMITE_SUPERADO, (caso, type(exc).__name__, ui)  # antes: AC-VAL-001
    assert ui.severity == "WARNING" and ui.user_action
    assert numero in ui.safe_message, ui.safe_message
    assert "campo resaltado" not in ui.safe_message


def test_lo_que_no_es_un_limite_sigue_con_el_aviso_generico():
    from academic_core.domain.circuits.circuits import formato as F
    for fn in (lambda: F.lee_json_limitado("{roto"), lambda: F.valida_nombre("  ", "nombre")):
        ui = to_ui_error(_lanza(fn))
        assert ui.error_code != LIMITE_SUPERADO and "límite" not in ui.safe_message


def test_la_excepcion_conserva_su_tipo_y_su_codigo():
    from academic_core.domain.circuits.lab.model import INVALID_ANALYSIS, LabConfigError
    exc = _lanza(_barrido_lab())
    assert isinstance(exc, LabConfigError) and exc.code == INVALID_ANALYSIS
    assert to_ui_error(exc).safe_message.startswith("Se alcanzó un límite: el barrido supera")
    assert INVALID_ANALYSIS not in to_ui_error(exc).safe_message


def test_no_deja_pasar_rutas():
    ui = to_ui_error(limite_superado(ValueError("no cabe /home/alguien/secreto.cir ni C:\\u\\x.cir")))
    assert "/home" not in ui.safe_message and "C:\\" not in ui.safe_message
    assert "no cabe" in ui.safe_message
    ui = to_ui_error(limite_superado(ValueError("H = 1/s, 2 000 puntos")))
    assert "1/s" in ui.safe_message                     # una barra dentro de una palabra se queda


def test_la_interfaz_lo_ensena(qtbot, monkeypatch):
    from academic_core.ui import dialogs
    from academic_core.ui.errors import show_ui_error
    vistos = []
    monkeypatch.setattr(dialogs, "show_message", lambda parent, nivel, titulo, cuerpo:
                        vistos.append((nivel, cuerpo)))
    show_ui_error(None, _lanza(_mna(2001, True)), "Simular")
    ((nivel, cuerpo),) = vistos
    assert nivel == "warning"
    assert "límite de la simulación es 2000" in cuerpo and "simula una parte" in cuerpo
