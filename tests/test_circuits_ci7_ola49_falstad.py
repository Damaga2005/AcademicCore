# SPDX-License-Identifier: MIT
"""CI-7 ola 49 (§18.2, D12): importar un circuito de Falstad/CircuitJS (texto).

Oráculos y sus límites:

* Las reglas (terminales, polaridad, conexión por coincidencia, tierra implícita)
  salen de **leer** el código de CircuitJS (``pfalstad/circuitjs1``, ``ts/``,
  commit ``8ac55f22a03606579b822b3dccd4dc10de1ddc5b``). **No** se ha ejecutado
  CircuitJS: compilar su herramienta sin pantalla (``cxx/tools/simtrace``) no se
  permitió en esta sesión. Es evidencia de lectura, no de ejecución.
* El OP de cada circuito importado se contrasta con la **forma cerrada** calculada a
  mano del propio texto (divisores, fuente de corriente, raíl, diodo en directa).
* **Metamórficas**: trasladar, reflejar o barajar las líneas no cambia la partición.
* **Corpus** (``external``): los 373 ejemplos de ``ts/public/circuits`` de ese commit
  (GPL-2.0, **no** se copian; ``ACORE_CIRCUITJS_CORPUS`` apunta a la copia local):
  cada uno se importa o se rehúsa con ``EntradaInvalida``, nunca otra excepción; y el
  ``voltdivide.txt`` da las tensiones de su forma cerrada.
"""

from __future__ import annotations

import os
import pathlib
import random
import subprocess
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.importa_falstad import importa_falstad
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre

CORPUS = os.environ.get("ACORE_CIRCUITJS_CORPUS", "")
COMMIT = "8ac55f22a03606579b822b3dccd4dc10de1ddc5b"

DIVISOR = """$ 1 5.0E-6 10 63 10.0 62
v 0 192 0 0 0 0 40.0 10.0 2.0
w 0 0 96 0 0
r 96 0 96 96 0 1000.0
r 96 96 96 192 0 3000.0
w 96 192 0 192 0
g 0 192 0 224 0
o 0 64 0 43 0.1 0.1 0 -1
"""


def _op(texto, **kw):
    imp = importa_falstad(texto, **kw)
    return imp, dict(corre(imp.circuito, Analisis("OP")).puntos)


def _red(imp, linea, terminal):
    return imp.redes_por_elemento[(linea, terminal)]


def test_divisor_polaridad_y_bias():
    imp, v = _op(DIVISOR)
    # V = maxVoltage + bias = 12 V con el + en (x2, y2) = (0, 0)
    assert v[_red(imp, 2, 1)] == 12 and _red(imp, 2, 0) == "0"
    # la línea 1 es «$»: la 2 es la fuente y la 5 la resistencia de abajo
    assert v[_red(imp, 5, 0)] == 9 == v[_red(imp, 4, 1)]   # 12·3000/4000
    assert imp.circuito.components[0].metadata["falstad_linea"] == 2


def test_fuente_al_reves_da_tension_negativa():
    t = DIVISOR.replace("v 0 192 0 0 0", "v 0 0 0 192 0")
    imp, v = _op(t)
    assert v[_red(imp, 5, 0)] == -9


def test_fuente_de_corriente_entrega_por_el_segundo_punto():
    t = "i 0 96 0 0 0 0.01\nr 0 0 0 96 0 1000.0\ng 0 96 0 128 0\n"
    imp, v = _op(t)
    assert v[_red(imp, 1, 1)] == 10 and _red(imp, 1, 0) == "0"
    t2 = "i 0 0 0 96 0 0.01\nr 0 0 0 96 0 1000.0\ng 0 96 0 128 0\n"
    imp2, v2 = _op(t2)
    assert v2[_red(imp2, 2, 0)] == -10


def test_rail_y_etiquetas():
    t = ("R 0 0 0 -32 0 0 40.0 5.0 1.0 0.0 0.5\n"
         "207 0 0 32 0 0 vin\n"
         "207 200 0 232 0 0 vin\n"
         "r 200 0 200 96 0 2000.0\n"
         "r 200 96 200 192 0 2000.0\n"
         "207 200 96 232 96 4 mi\\snudo\n"
         "g 200 192 200 224 0\n")
    imp, v = _op(t)
    assert _red(imp, 1, 0) == _red(imp, 4, 0) == "vin" and v["vin"] == 6
    assert _red(imp, 6, 0) == "mi_nudo" and v["mi_nudo"] == 3
    raiz = [c for c in imp.circuito.components if c.metadata.get("falstad_rail")]
    assert len(raiz) == 1 and raiz[0].pins == {"+": "vin", "-": "0"}


def test_etiqueta_antigua_con_espacios():
    t = "R 0 0 0 -32 0 0 40.0 5.0 0.0\n207 0 0 32 0 0 dos palabras\nr 0 0 0 96 0 1.0\ng 0 96 0 128 0\n"
    imp = importa_falstad(t)
    assert _red(imp, 2, 0) == "dos_palabras"


def test_diodo_anodo_en_el_primer_punto():
    t = DIVISOR.replace("r 96 96 96 192 0 3000.0", "d 96 96 96 192 2 default")
    imp, v = _op(t)
    vd = v[_red(imp, 5, 0)]
    assert D("0.5") < vd < D("0.9") and _red(imp, 5, 1) == "0"
    # 2026-11-27 (CI-15): el modelo «default» es el de CircuitJS, sin aviso de modelo por defecto
    d1 = next(c for c in imp.circuito.components if c.type == "D")
    assert float(d1.parameters["Is"].value) == 1.7143528192808883e-7 and d1.parameters["n"].value == 2
    assert not any("por defecto del editor" in a for a in imp.avisos)
    t2 = DIVISOR.replace("r 96 96 96 192 0 3000.0", "d 96 192 96 96 1 0.6")
    imp2, v2 = _op(t2)
    assert v2[_red(imp2, 5, 1)] > D("11.9")             # en inversa: casi toda la tensión
    d2 = next(c for c in imp2.circuito.components if c.type == "D")   # Is de fwdrop = 0,6 V a 1 A
    assert abs(float(d2.parameters["Is"].value) - 1 / (__import__("math").exp(0.6 / (2 * 0.025865)) - 1)) < 1e-20
    t3 = DIVISOR.replace("r 96 96 96 192 0 3000.0", "d 96 96 96 192 2 ZZZ")   # ni de serie ni del texto
    assert any("modelo de CircuitJS «ZZZ»" in a for a in _op(t3)[0].avisos)


def test_sin_tierra_toma_el_menos_de_la_primera_fuente():
    t = DIVISOR.replace("g 0 192 0 224 0\n", "")
    imp, v = _op(t)
    assert _red(imp, 2, 0) == "0" and v[_red(imp, 5, 0)] == 9
    assert any("sin tierra" in a for a in imp.avisos)
    sin_nada = importa_falstad("r 0 0 0 96 0 1.0\n")
    assert any("no tiene nodo 0" in a for a in sin_nada.avisos)


def test_terminal_en_mitad_de_cable_no_se_une():
    # la resistencia de la línea 3 toca el cable de la 2 por su mitad (48, 0)
    t = "v 0 96 0 0 0 0 40.0 1.0 0.0\nw 0 0 96 0 0\nr 48 0 48 96 0 1.0\ng 0 96 0 128 0\n"
    imp = importa_falstad(t)
    assert _red(imp, 3, 0) != _red(imp, 1, 1)
    assert any("mitad de un cable" in a and "(48, 0)" in a for a in imp.avisos)


def test_separador_mas_y_valores_exactos():
    t = "v+0+96+0+0+0+0+40.0+1.0+0.0\nc+0+0+0+96+0+1.0E-5+0.0\nr 0 0 0 96 0 1.0E3\ng 0 96 0 128 0\n"
    imp = importa_falstad(t)
    vals = {c.type: c.value.to_base() for c in imp.circuito.components}
    assert vals["C"] == D("0.00001") and vals["R"] == 1000


def test_avisos_de_estado_inicial_y_medidores():
    t = DIVISOR + "c 96 0 96 96 0 1.0E-6 5.0 5.0\nl 96 96 96 192 0 0.1 0.2\nO 96 96 128 96 1\n"
    imp = importa_falstad(t)
    texto = " | ".join(imp.avisos)
    assert "línea 9: tensión inicial del condensador ignorada" in texto
    assert "línea 10: corriente inicial de la bobina ignorada" in texto
    assert "medidores ignorados" in texto and "salida (línea 11)" in texto


@pytest.mark.parametrize("linea, msg", [
    ("t 0 0 32 0 0 1 0 0 100", "«t» no se importa"),
    ("s 0 0 32 0 0 true false", "«s» no se importa"),
    ("v 0 0 32 0 0 1 40.0 5.0 0.0", "forma de onda 1"),
    ("R 0 0 32 0 0 2 40.0 5.0 0.0", "forma de onda 2"),
    ("172 0 0 32 0 0 6 5.0 5.0 0.0 0.0 0.5 Voltage", "«172» no se importa"),
    ("38 0 F1 0 1 101 -1 Resistance", "deslizante"),
    (". sub 1 2 3", "subcircuito"),
    ("! model", "modelo"),
    ("c 0 0 32 0 4 1.0E-6 0.0 0.0 10.0", "resistencia serie"),
    ("l 0 0 32 0 0 0.1 0 0 0.3", "saturación"),
    ("r 0 0 32 0 0 0.0", "tiene que ser > 0"),
    ("r 0 0 32 0 0 abc", "no es un número"),
    ("r 0 0 32 0 0 Infinity", "no es finito"),
])
def test_lo_que_no_se_importa_falla_cerrado(linea, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        importa_falstad(DIVISOR + linea + "\n")
    imp = importa_falstad(DIVISOR + linea + "\n", parcial=True)
    assert imp.avisos[0].startswith("fuera: ")
    assert len(imp.circuito.components) == 3


@pytest.mark.parametrize("texto, msg", [
    ('<cir f="1"><r x="0 0 32 0"/></cir>', "XML"),
    ("r 0 0 x 0 0 1.0\n", "enteros"),
    ("r 0 0 32\n", "enteros"),
    ("r 0 0 32 0 0\n", "de menos"),
    ("207 0 0 32 0 0\n", "sin texto"),
    ("R 0 0 32 0 0 0\n", "raíl sin"),
    ("$ 1 5.0E-6 10 63 10.0 62\n", "ningún componente"),
])
def test_formato_que_se_rehusa(texto, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        importa_falstad(texto)


def _particion(imp) -> set:
    grupos: dict = {}
    lineas = {}
    for (n, k), red in imp.redes_por_elemento.items():
        lineas[(n, k)] = red
    for clave, red in lineas.items():
        grupos.setdefault(red, set()).add(clave)
    return {(red if red == "0" or not red.startswith("n") else "", frozenset(v))
            for red, v in grupos.items()}


def _mapea(texto, f):
    out = []
    for linea in texto.splitlines():
        t = linea.split()
        if t and t[0] not in ("$", "o", "38") and len(t) >= 6:
            (a, b), (c, d) = f(int(t[1]), int(t[2])), f(int(t[3]), int(t[4]))
            t[1:5] = [str(a), str(b), str(c), str(d)]
        out.append(" ".join(t))
    return "\n".join(out)


ESCALERA = """v 0 192 0 0 0 0 40.0 10.0 0.0
w 0 0 96 0 0
r 96 0 192 0 0 1000.0
r 96 0 96 96 0 2000.0
r 192 0 192 96 0 3000.0
w 96 96 192 96 0
r 96 96 96 192 0 4000.0
w 96 192 0 192 0
207 192 96 224 96 0 medio
i 288 96 192 96 0 0.001
r 288 96 288 192 0 500.0
g 288 192 288 224 0
w 288 192 96 192 0
"""


@pytest.mark.parametrize("f", [lambda x, y: (x + 160, y - 48), lambda x, y: (-x, y),
                               lambda x, y: (y, -x), lambda x, y: (2 * x, 3 * y)])
def test_cambiar_las_coordenadas_no_cambia_las_redes(f):
    base = importa_falstad(ESCALERA)
    otra = importa_falstad(_mapea(ESCALERA, f))
    assert _particion(otra) == _particion(base)
    assert dict(corre(otra.circuito, Analisis("OP")).puntos)["medio"] == \
        dict(corre(base.circuito, Analisis("OP")).puntos)["medio"]


def test_la_escalera_contra_su_forma_cerrada():
    imp, v = _op(ESCALERA)
    # nudos: a = 10 V (fuente), medio = m, retorno = 0; R1 (a–b, 1k), R2 (a–m, 2k), R3 (b–m, 3k),
    # R4 (m–0, 4k); la fuente de corriente (línea 10) entrega 1 mA por su segundo punto,
    # el nudo medio, y lo saca de «x», que vuelve a tierra por 500 Ω
    from fractions import Fraction as F
    # KCL en m: (10−m)/2000 + (10−m)/4000 − m/4000 + 0,001 = 0  (R1+R3 en serie = 4k)
    m = (F(10, 2000) + F(10, 4000) + F(1, 1000)) / (F(1, 2000) + F(1, 4000) + F(1, 4000))
    assert m == F(17, 2) and v["medio"] == D("8.5")
    assert v[_red(imp, 10, 0)] == D("-0.5")           # −1 mA por 500 Ω


def test_barajar_las_lineas_no_cambia_las_redes():
    lineas = ESCALERA.strip().splitlines()
    base = importa_falstad(ESCALERA)
    for semilla in range(5):
        orden = list(range(len(lineas)))
        random.Random(semilla).shuffle(orden)
        otra = importa_falstad("\n".join(lineas[k] for k in orden))
        # los números de línea cambian: se comparan por el texto de la línea
        def por_texto(imp, numeracion):
            g: dict = {}
            for (n, k), red in imp.redes_por_elemento.items():
                g.setdefault(red, set()).add((lineas[numeracion[n - 1]], k))
            return {frozenset(x) for x in g.values()}
        assert por_texto(otra, orden) == por_texto(base, list(range(len(lineas))))


# -- corpus de CircuitJS (external) -----------------------------------------------------------
def _corpus() -> pathlib.Path:
    raiz = pathlib.Path(CORPUS)
    if not CORPUS or not (raiz / "ts" / "public" / "circuits").is_dir():
        pytest.skip("sin ACORE_CIRCUITJS_CORPUS (copia local de circuitjs1)")
    try:
        head = subprocess.run(["git", "-C", str(raiz), "rev-parse", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("no se puede comprobar el commit del corpus")
    if head != COMMIT:
        pytest.skip(f"circuitjs1 en {head}, la prueba se fijó con {COMMIT}")
    return raiz / "ts" / "public" / "circuits"


@pytest.mark.external
def test_corpus_se_importa_o_se_rehusa_sin_otras_excepciones():
    ficheros = sorted(_corpus().glob("*.txt"))
    assert len(ficheros) == 373
    importados = []
    for f in ficheros:
        for parcial in (False, True):
            try:
                importa_falstad(f.read_bytes(), f.stem, parcial=parcial)
                if not parcial:
                    importados.append(f.name)
            except EntradaInvalida:
                pass
    assert importados == ["coupled1.txt", "coupled2.txt", "coupled3.txt", "voltdivide.txt"]


@pytest.mark.external
def test_voltdivide_del_corpus():
    imp = importa_falstad((_corpus() / "voltdivide.txt").read_bytes())
    v = corre(imp.circuito, Analisis("OP")).puntos
    assert sorted(x for _n, x in v) == [0, D("2.5"), 5, 5, D("7.5"), 10]
    assert any("sin tierra" in a for a in imp.avisos)


def test_editor_importa_falstad(qtbot, tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    import academic_core.ui.circuits as ui
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    core.engineering.create_project("P")
    panel = ui.EngineeringPanel(core)
    qtbot.addWidget(panel)
    assert not panel.btn_import_falstad.isEnabled()
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    assert panel.btn_import_falstad.isEnabled()
    mensajes = []
    monkeypatch.setattr(ui, "information", lambda _p, titulo, texto: mensajes.append((titulo, texto)))
    ruta = tmp_path / "divisor.txt"
    ruta.write_text(DIVISOR)
    panel._importar_falstad(str(ruta))
    panel._importar_falstad(str(ruta))
    assert set(core.engineering.repo.circuits_of("P")) >= {"divisor", "divisor (2)"}
    assert mensajes[-1][0] == "Falstad importado"
    c = core.engineering.repo.load_circuit("P", "divisor")
    assert sorted(x.type for x in c.components) == ["R", "R", "V"]
    malo = tmp_path / "malo.txt"
    malo.write_text(DIVISOR + "t 0 0 32 0 0 1 0 0 100\n")
    errores = []
    monkeypatch.setattr(ui, "show_ui_error", lambda _p, e, t: errores.append(str(e)))
    panel._importar_falstad(str(malo))
    assert errores and "«t» no se importa" in errores[-1]
    assert "malo" not in core.engineering.repo.circuits_of("P")


def test_rail_sin_tierra_no_toma_el_menos_de_la_fuente():
    # con un raíl ya hay tierra (la del raíl): la fuente flotante no se ata a 0
    t = ("R 0 0 0 -32 0 0 40.0 5.0 0.0\n"
         "v 0 0 96 0 0 0 40.0 1.0 0.0\n"
         "r 96 0 0 0 0 1000.0\n")
    imp, v = _op(t)
    assert v[_red(imp, 2, 1)] == 6 and v[_red(imp, 2, 0)] == 5
    assert not any("sin tierra" in a for a in imp.avisos)


def test_etiqueta_escapada_y_antigua_son_la_misma_red():
    t = ("R 0 0 0 -32 0 0 40.0 5.0 0.0\n207 0 0 32 0 4 a\\sb\n"
         "207 200 0 232 0 0 a b\nr 200 0 200 96 0 1.0\ng 200 96 200 128 0\n")
    imp = importa_falstad(t)
    assert _red(imp, 2, 0) == _red(imp, 3, 0) == "a_b"


def test_etiquetas_que_chocan_al_limpiarlas():
    t = ("R 0 0 0 -32 0 0 40.0 5.0 0.0\n207 0 0 32 0 0 a b\n"
         "R 200 0 200 -32 0 0 40.0 3.0 0.0\n207 200 0 232 0 0 a_b\n"
         "r 0 0 0 96 0 1.0\nr 200 0 200 96 0 1.0\ng 0 96 0 128 0\nw 0 96 200 96 0\n")
    imp, v = _op(t)
    redes = {_red(imp, 2, 0), _red(imp, 4, 0)}
    assert redes == {"a_b", "a_b_2"} and v["a_b"] != v["a_b_2"]
    assert any("chocaban" in a for a in imp.avisos)



def test_modelo_de_diodo_del_texto_34():
    """2026-11-27 (CI-15): una línea «34 nombre flags Is Rs N BV» define un modelo (``DiodeModel.undump``)
    y el diodo que lo nombra lo usa, aunque la línea venga después; mal formada, falla cerrado."""
    t = DIVISOR.replace("r 96 96 96 192 0 3000.0", "d 96 96 96 192 2 mio") + "34 mio 0 2e-12 3.5 1.7 0\n"
    imp = importa_falstad(t)
    d1 = next(c for c in imp.circuito.components if c.type == "D")
    assert float(d1.parameters["Is"].value) == 2e-12 and float(d1.parameters["n"].value) == 1.7
    assert any(c.metadata.get("falstad_rs") and float(c.value.value) == 3.5 for c in imp.circuito.components)
    with pytest.raises(EntradaInvalida, match="mal formado"):
        importa_falstad(DIVISOR + "34 mio 0 x\n")
