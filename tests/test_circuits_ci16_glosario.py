# SPDX-License-Identifier: MIT
"""CI-16 B1 (§17.8): el glosario de Circuitos, en lo que se lee y en lo que se ve.

Qué comprueba:
- el lector de pantalla (`editor_ayudas.describe_componente`, A5) lee el pin S de MOS y JFET
  como «surtidor», el término de §17.8, y no «fuente», que es también la fuente de tensión o
  de corriente (defecto hallado al hacer B2; con el código anterior fallan las dos primeras
  pruebas);
- los nombres de pin de los FET son la columna española de `glosario.TERMINOS_DOBLES`;
- el cableado por teclado sigue aceptando «fuente» (lo que se leía antes) para no romper la
  costumbre de quien ya cableaba así;
- la gráfica I-V dice «punto de trabajo» (término de §17.8), no «punto de operación»;
- «nodo», no «nudo» (2026-11-24, por decisión del usuario): ni en los textos visibles de las
  páginas ni en ninguna cadena de texto o comentario del código de Circuitos (`ui`, `application`
  y `domain/circuits/{circuits,mna,exercises,tutor,lab,ac}`); con el código anterior había 542;
- en los textos visibles de las tres páginas de Circuitos (el mismo recorrido que la prueba de
  literales C1/C2) no aparece ninguno de los **sinónimos fuera del glosario** de una lista
  cerrada: «capacitor», «inductor», «punto de operación», «compuerta», «drenaje», «ábaco de
  Smith», «anchura de banda».

Qué **no** demuestra:
- que no haya otros sinónimos: la lista es cerrada, no un analizador de vocabulario;
- los diálogos que se abren al pulsar (salvo la gráfica I-V), el texto de los resultados de las
  calculadoras ni los mensajes de error;
- en el código de Circuitos, «nudo» sigue en **identificadores** (`nudo`, `_resuelve_nudo`) y en
  **claves** de datos (`"nudo"`, `"nudos"`: diccionarios de resultados, la columna x del CSV
  guardado, que la verificación de §18.1 compara byte a byte); no se ven como texto, salvo la
  cabecera de ese CSV;
- el laboratorio de Física (`domain/circuits/physics`) queda fuera de esta prueba;
- «claves en un único sitio» (§17.8): los textos siguen repartidos por los módulos.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")   # también si se ejecuta sola

import re

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import editor_ayudas as EA
from academic_core.domain.circuits.circuits.glosario import TERMINOS_DOBLES

FUERA_DEL_GLOSARIO = ("capacitor", "inductor", "punto de operación", "punto de operacion",
                      "compuerta", "drenaje", "ábaco de Smith", "anchura de banda", "nudo", "nudos")
PATRON_FUERA = re.compile(r"(?i)(?<!\w)(" + "|".join(map(re.escape, FUERA_DEL_GLOSARIO)) + r")(?!\w)")


def _fet():
    c = Circuit("fet")
    c.add(Component("M1", "M", None, {"D": "n1", "G": "n2", "S": "0", "B": "0"}, {"model": "NM"}, {}))
    c.add(Component("J1", "J", None, {"D": "n3", "G": "n2", "S": "n4"}, {"model": "NJ"}, {}))
    return c


def test_el_lector_de_pantalla_dice_surtidor():
    d = {x.ref: EA.describe_componente(x) for x in _fet().components}
    assert d["M1"] == ("Transistor MOSFET M1, modelo NM, drenador en n1, puerta en n2, "
                       "surtidor en GND, sustrato en GND")
    assert d["J1"] == "Transistor JFET J1, modelo NJ, drenador en n3, puerta en n2, surtidor en n4"
    assert all("fuente" not in t for t in d.values())


def test_los_pines_de_los_fet_son_los_del_glosario():
    espanol = {fila[0] for fila in TERMINOS_DOBLES}
    for tipo in ("M", "J"):
        for pin in ("D", "G", "S"):
            assert EA.NOMBRE_PIN[tipo][pin] in espanol, (tipo, pin)


def test_ningun_nombre_leido_de_pin_o_tipo_esta_fuera_del_glosario():
    leidos = list(EA.NOMBRE_TIPO.values())
    leidos += [n for pines in EA.NOMBRE_PIN.values() for n in pines.values()]
    assert [t for t in leidos if PATRON_FUERA.search(t)] == []
    assert EA.NOMBRE_TIPO["C"] == "Condensador" and EA.NOMBRE_TIPO["L"] == "Bobina"


@pytest.mark.parametrize("forma", ["S", "surtidor", "source", "fuente", "Surtidor"])
def test_el_cableado_sigue_aceptando_fuente(forma):
    c = _fet()
    c.add(Component("R1", "R", None, {"1": "n1", "2": "n3"}, {}, {}))
    assert EA.orden_conexion(c, f"conectar M1.{forma} R1.1") == ("conectar", ("M1", "S"), ("R1", "1"))


def test_el_error_de_pin_lista_surtidor():
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    with pytest.raises(EntradaInvalida, match=r"S \(surtidor\)"):
        EA.orden_conexion(_fet(), "conectar M1.colector J1.D")


def test_la_busqueda_detecta_lo_que_dice_que_detecta():
    """Contraejemplos: la lista salta en las formas prohibidas y no en las del glosario."""
    malos = ["Capacitor C1", "el inductor L1", "Punto de operación", "punto de operacion",
             "compuerta", "Drenaje", "ábaco de Smith", "Anchura de banda", "el Nudo 3",
             "tres nudos"]
    assert all(PATRON_FUERA.search(t) for t in malos)
    buenos = ["Condensador C1", "Bobina L1", "inductancia", "Punto de trabajo", "puerta",
              "drenador", "carta de Smith", "ancho de banda", "capacitancia", "nodo", "a menudo"]
    assert [t for t in buenos if PATRON_FUERA.search(t)] == []


def test_la_grafica_i_v_dice_punto_de_trabajo(qtbot):
    from academic_core.domain.circuits.circuits.tramos import SolucionCaracteristica
    from academic_core.ui.iv import IvPlot
    w = IvPlot()
    qtbot.addWidget(w)
    w.fijar(SolucionCaracteristica("I1", "a", status="SOLVED"))
    assert w.etiqueta_operacion.accessibleName() == "Punto de trabajo"
    assert w.etiqueta_operacion.text().startswith("punto de trabajo")
    assert not PATRON_FUERA.search(w.etiqueta_operacion.text())


@pytest.fixture(scope="module")
def win(qapp, tmp_path_factory):
    import os
    os.environ["ACORE_DATA_DIR"] = str(tmp_path_factory.mktemp("db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    w = AcademicMainWindow(core)
    w.resize(1440, 900)
    w.show()
    yield w
    w.close()


@pytest.mark.parametrize("ruta", ["engineering/circuits", "engineering/analysis", "engineering/lab"])
def test_las_paginas_no_usan_sinonimos_fuera_del_glosario(win, qapp, ruta):
    pytest.importorskip("PySide6")
    from tests.test_circuits_ci16_literales import _pagina, textos_de
    win.navigate_to(ruta)
    qapp.processEvents()
    textos = textos_de(_pagina(win, ruta))
    assert len(textos) > 50, "la página no se construyó: la prueba no miraría nada"
    assert [t[:80] for t in textos if PATRON_FUERA.search(t)] == []


def test_el_formulario_de_componente_dice_surtidor(tmp_path, monkeypatch):
    """El formulario «Añadir componente» ya decía «Surtidor»: ahora lo leído coincide con él."""
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    for tipo in ("M", "J"):
        etiquetas = dict(app.engineering.component_spec(tipo).pins)
        assert etiquetas["S"] == "Surtidor"
        assert etiquetas["S"].lower() == EA.NOMBRE_PIN[tipo]["S"]


RAICES_CIRCUITOS = ("ui", "application", "domain/circuits/circuits", "domain/circuits/mna",
                    "domain/circuits/exercises", "domain/circuits/tutor", "domain/circuits/lab",
                    "domain/circuits/ac")


def _textos_con_nudo(fuente: str) -> list[str]:
    """Cadenas (salvo claves de una palabra) y comentarios del código que dicen «nudo»."""
    import ast
    import io
    import tokenize
    patron = re.compile(r"(?i)\bnudos?\b")
    malos = []
    for t in tokenize.generate_tokens(io.StringIO(fuente).readline):
        if t.type == tokenize.STRING:
            try:
                v = ast.literal_eval(t.string)
            except (ValueError, SyntaxError):
                v = None
            if isinstance(v, str) and re.fullmatch(r"\w+", v):
                continue                     # clave de datos: formato guardado, no texto
        elif t.type not in (tokenize.COMMENT, getattr(tokenize, "FSTRING_MIDDLE", -1)):
            continue
        if t.string == '"nudos?"':
            continue                     # la unidad de velocidad náutica (statement_text), no un nodo
        if patron.search(t.string):
            malos.append(t.string[:80])
    return malos


def test_el_codigo_de_circuitos_dice_nodo():
    from pathlib import Path

    import academic_core
    raiz = Path(academic_core.__file__).parent
    malos = []
    for sub in RAICES_CIRCUITOS:
        for p in sorted((raiz / sub).rglob("*.py")):
            malos += [f"{p.relative_to(raiz)}: {t}" for t in _textos_con_nudo(p.read_text(encoding="utf-8"))]
    assert malos == []


def test_la_busqueda_de_nudo_no_es_ciega():
    fuente = ('x = "el nudo de salida"  # dos nudos\n'
              'y = d["nudo"]\n'
              'nudo = 1\n'
              'z = f"en el nudo {nudo}"\n')
    assert len(_textos_con_nudo(fuente)) == 3      # cadena, comentario y f-string; no la clave ni el nombre


# -- CI-16 B1 (2026-11-25): la lista cerrada en **todo** texto visible del código de Circuitos --
# Diálogos, resultados de calculadoras, motivos de los pasos, enunciados y mensajes de error son
# cadenas del código: se recorren todas (no los docstrings ni las claves de una palabra).
#: fuera, con su motivo: mensajes internos en inglés que `to_ui_error` nunca enseña, y Física
EXCLUIDOS_B1 = {
    "domain/circuits/models.py": "mensajes internos en inglés (no se muestran: to_ui_error)",
    "domain/circuits/lab/instruments.py": "mensajes internos en inglés",
    "domain/circuits/mna": "motor MNA: mensajes internos en inglés",
    "domain/circuits/physics": "Física: fuera del alcance de CI-16",
}
RAICES_B1 = ("domain/circuits", "application", "ui")
PATRON_B1 = re.compile(r"(?i)(?<!\w)(capacitor(es)?|inductor(es)?|punto de operaci[oó]n|compuertas?|"
                       r"drenajes?|[áa]baco de Smith|anchura de banda)(?!\w)")


def _cadenas_visibles(fuente: str) -> list[tuple[int, str]]:
    import ast
    arbol = ast.parse(fuente)
    docstrings = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) \
                and nodo.body and isinstance(nodo.body[0], ast.Expr) \
                and isinstance(nodo.body[0].value, ast.Constant):
            docstrings.add(id(nodo.body[0].value))
    salida = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str) \
                and id(nodo) not in docstrings and " " in nodo.value.strip():
            salida.append((nodo.lineno, nodo.value))
    return salida


def _fuera_del_glosario_en(raiz, rel_raices) -> list[str]:
    malos = []
    for sub in rel_raices:
        for p in sorted((raiz / sub).rglob("*.py")):
            rel = str(p.relative_to(raiz)).replace("\\", "/")
            if sub == "application" and "circuits" not in rel and "simula" not in rel \
                    and "lab_service" not in rel and "ci9" not in rel:
                continue                           # en `ui` todo: hoy no aparece en ningún lab
            if any(rel == e or rel.startswith(e + "/") for e in EXCLUIDOS_B1):
                continue
            for linea, texto in _cadenas_visibles(p.read_text(encoding="utf-8")):
                m = PATRON_B1.search(texto)
                if m:
                    malos.append(f"{rel}:{linea}: «{m.group(0)}» en {texto[:60]!r}")
    return malos


def test_ningun_texto_visible_de_circuitos_sale_del_glosario():
    from pathlib import Path

    import academic_core
    raiz = Path(academic_core.__file__).parent
    assert _fuera_del_glosario_en(raiz, RAICES_B1) == []


def test_la_busqueda_del_glosario_en_el_codigo_no_es_ciega(tmp_path):
    (tmp_path / "domain" / "circuits").mkdir(parents=True)
    (tmp_path / "domain" / "circuits" / "x.py").write_text(
        '"""El inductor del docstring no cuenta."""\n'
        'A = "la corriente del inductor"\n'
        'B = "CI-CALC-inductor"\n'
        'C = f"punto de operación {1}"\n', encoding="utf-8")
    malos = _fuera_del_glosario_en(tmp_path, ("domain/circuits",))
    assert len(malos) == 2, malos                  # A y C; no el docstring ni la clave
