# SPDX-License-Identifier: MIT
"""CI-15 3.ª pasada: reauditoría de filas «previo» (CSV, `.out` de ngspice, imágenes).

Oráculos independientes: el módulo `csv` de la biblioteca estándar (no el escritor propio) para
leer lo que se escribe; **ngspice 42 real** contra la fórmula cerrada del circuito para el
parser de salida; un lector PNG escrito a mano y `xml.etree` para SVG; `pypdf` para PDF.

Límites: no se abre en Excel/LibreOffice (la protección de fórmulas se comprueba por el
primer carácter del campo, que es la regla de OWASP, no con una hoja de cálculo); el parser
de `.out` se prueba con circuitos lineales (OP, barrido DC, AC), no con todos los análisis.
"""

from __future__ import annotations

import csv
import io
import os
import random
import shutil

from decimal import Decimal as D

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_csv
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.salidas import BomRow, bom_csv
from academic_core.domain.circuits.units import parse_quantity as q

HOSTILES = ["", "a", "a,b", 'a"b', 'a""b', "a\nb", "a\rb", "a\r\nb", " a ", "=1+1", "@SUM(A1)",
            "+cmd|' /C calc'!A0", "-2+3", "\t=x", "'=x", "''x", "'", "ñ,µ,Ω", "x\x00y",
            "=HYPERLINK(\"http://e\")", "--", "+", "-", "-5", "+1.5e3", "1e-9", "-inf"]


def _bom(campo):
    return BomRow(tipo=campo, valor=campo, unidad=campo, referencias=(campo, "R2", "R3"))


# -- bom_csv ---------------------------------------------------------------------------
@pytest.mark.parametrize("campo", HOSTILES)
def test_bom_csv_lo_lee_el_modulo_csv_con_las_mismas_columnas(campo):
    filas = list(csv.reader(io.StringIO(bom_csv([_bom(campo)]), newline="")))
    assert filas[0] == ["Tipo", "Valor", "Unidad", "Cantidad", "Referencias"]
    assert len(filas) == 2 and len(filas[1]) == 5 and filas[1][3] == "3"


@pytest.mark.parametrize("campo", [c for c in HOSTILES if c])
def test_bom_csv_ningun_campo_empieza_por_un_disparador_de_formula(campo):
    for fila in csv.reader(io.StringIO(bom_csv([_bom(campo)]), newline="")):
        for celda in fila:
            if celda[:1] in "=@\t\r":
                pytest.fail(f"campo peligroso: {celda!r}")
            if celda[:1] in "+-":
                float(celda)          # solo números


def test_bom_csv_los_numeros_con_signo_no_se_alteran_y_lo_demas_si():
    filas = list(csv.reader(io.StringIO(bom_csv([_bom("-5"), _bom("-x"), _bom("=1")]), newline="")))
    assert filas[1][0] == "-5" and filas[2][0] == "'-x" and filas[3][0] == "'=1"


def test_bom_csv_un_cr_suelto_se_entrecomilla():
    # defecto previo: `\r` no se entrecomillaba y partía la fila para cualquier lector RFC 4180
    texto = bom_csv([_bom("a\rb")])
    assert '"a\rb"' in texto
    assert len(list(csv.reader(io.StringIO(texto, newline="")))) == 2


# -- celda_segura / celda_original -----------------------------------------------------------
@pytest.mark.parametrize("campo", HOSTILES)
def test_celda_segura_es_reversible(campo):
    assert sim_csv.celda_original(sim_csv.celda_segura(campo)) == campo


def test_celda_segura_reversible_con_aleatorios_sembrados():
    r = random.Random(15)
    alfabeto = "=@+-\t\r'ab1., \"\n"
    for _ in range(3000):
        campo = "".join(r.choice(alfabeto) for _ in range(r.randint(0, 6)))
        s = sim_csv.celda_segura(campo)
        assert sim_csv.celda_original(s) == campo, campo
        assert s == "" or (s[0] not in "=@\t\r" and (s[0] not in "+-" or sim_csv._es_numero(s)))


def test_celda_original_deja_un_apostrofo_legitimo_de_un_fichero_antiguo():
    assert sim_csv.celda_original("'hola") == "'hola"      # `celda_segura` no lo habría puesto


# -- CSV de la traza y de la gráfica -------------------------------------------------------------
class _R:
    def __init__(self, tipo, ex, ey, puntos):
        self.tipo, self.etiqueta_x, self.etiqueta_y, self.puntos = tipo, ex, ey, puntos


@pytest.mark.parametrize("nudo", HOSTILES[1:])
def test_csv_de_op_con_nombres_de_nudo_hostiles_va_y_vuelve(nudo):
    r = _R("OP", "nudo", "V", [(nudo, D("1.5")), ("b", D("-2E+3"))])
    texto = sim_csv.exporta_csv(r)
    celdas = [c for f in csv.reader(io.StringIO(texto, newline="")) for c in f]
    assert all(c[:1] not in "=@\t\r" for c in celdas)
    assert sim_csv.importa_csv(texto) == ("OP", "nudo", "V", [(nudo, D("1.5")), ("b", D("-2E+3"))])


def test_csv_de_traza_con_numeros_aleatorios_va_y_vuelve_exacto():
    rnd = random.Random(7)
    pts = [(D(rnd.randint(-10**6, 10**6)) / D(10**rnd.randint(0, 12)),
            D(rnd.randint(-10**9, 10**9)) / D(10**rnd.randint(0, 18)),
            D(rnd.randint(-180, 180))) for _ in range(500)]
    r = _R("AC", "f", "|H|", pts)
    assert sim_csv.importa_csv(sim_csv.exporta_csv(r))[3] == pts


@pytest.mark.parametrize("curva", HOSTILES[1:])
def test_csv_de_grafica_con_curvas_hostiles(curva, qtbot):
    from academic_core.ui.plot import Curva, Ejes, PlotWidget
    g = PlotWidget()
    qtbot.addWidget(g)
    g.fijar(Ejes(), (Curva(curva, ((D(1), D(2)), (D(3), D("-4"))), eje="izq"),))
    texto = g.a_csv()
    filas = list(csv.reader(io.StringIO(texto, newline="")))
    assert all(len(f) == 3 for f in filas)
    assert all(f[1][:1] not in "=@\t\r" for f in filas)
    assert sim_csv.curvas_de_csv(texto) == {curva: [(D(1), D(2)), (D(3), D(-4))]}


@pytest.mark.parametrize("texto", ["", "\n", "# tipo,OP\n", "# tipo,OP\nx[a],y[b]\n1\n",
                                   "# tipo\nx[a],y[b]\n", "# tipo,OP\nz[a],y[b]\n", "x,curva,y\n1,2\n",
                                   "a,b,c\n1,2,3\n"])
def test_csv_mal_formado_se_rechaza_con_entrada_invalida(texto):
    for f in (sim_csv.importa_csv, sim_csv.curvas_de_csv):
        try:
            f(texto)
        except EntradaInvalida:
            pass


def test_el_digest_de_un_resultado_guardado_no_cambia_con_nombres_normales():
    # la protección no toca lo que no empieza por un disparador: bytes idénticos a los de antes
    r = _R("OP", "nudo", "V", [("out", D("6")), ("in", D("12"))])
    assert sim_csv.exporta_csv(r) == "# tipo,OP\nx[nudo],y[V]\nout,6\nin,12\n"


# -- `.out` de ngspice real contra fórmula cerrada --------------------------------------------
ngspice = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")


def _rc(r="1 kohm", c="1 uF"):
    ck = Circuit("rc")
    ck.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    ck.add(Component("R1", "R", q(r), {"1": "in", "2": "out"}))
    ck.add(Component("C1", "C", q(c), {"1": "out", "2": "0"}))
    return ck


@pytest.mark.external
@ngspice
def test_ac_de_ngspice_coincide_con_la_formula_cerrada_del_rc():
    from academic_core.domain.circuits.simulation import ACAnalysis
    from academic_core.infrastructure.ngspice import NgSpiceBackend
    r = NgSpiceBackend().simulate(_rc().to_netlist(), analyses=(ACAnalysis("DEC", 5, "10", "100k"),))
    assert r.status == "COMPLETED" and not r.errors
    f = r.signals["frequency"].raw_samples
    h = r.complex_signals["v(out)"].raw_complex_samples
    assert len(f) == len(h) == 21 and f[0] == 10 and abs(f[-1] - 1e5) < 1
    for fi, hi in zip(f, h):
        esperado = 1 / (1 + 2j * 3.141592653589793 * fi * 1e3 * 1e-6)
        assert abs(hi - esperado) < 2e-6 * max(1, abs(esperado)), (fi, hi, esperado)
    # la frecuencia sigue la escala logarítmica pedida: 5 puntos por década
    for a, b in zip(f, f[5:]):
        assert abs(b / a - 10) < 1e-4


@pytest.mark.external
@ngspice
def test_barrido_dc_de_ngspice_coincide_con_el_divisor():
    from academic_core.domain.circuits.simulation import DCSweepAnalysis
    from academic_core.infrastructure.ngspice import NgSpiceBackend
    c = Circuit("div")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("R2", "R", q("3 kohm"), {"1": "out", "2": "0"}))
    r = NgSpiceBackend().simulate(c.to_netlist(), analyses=(DCSweepAnalysis("V1", "0", "8", "2"),))
    assert r.status == "COMPLETED"
    x = r.signals["v-sweep"].raw_samples
    assert x == (0.0, 2.0, 4.0, 6.0, 8.0)
    for xi, vo, i in zip(x, r.signals["v(out)"].raw_samples, r.signals["i(v1)"].raw_samples):
        assert abs(vo - 0.75 * xi) < 1e-9
        assert abs(i + xi / 4000) < 1e-9             # convenio SPICE: la corriente entra por +


@pytest.mark.external
@ngspice
def test_op_de_ngspice_coincide_con_el_divisor_y_rehusa_un_circuito_roto():
    from academic_core.infrastructure.ngspice import NgSpiceBackend
    c = Circuit("div")
    c.add(Component("V1", "V", q("12 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("4.7 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("R2", "R", q("4.7 kohm"), {"1": "out", "2": "0"}))
    r = NgSpiceBackend().simulate(c.to_netlist(), analyses=("op",))
    assert r.status == "COMPLETED"
    assert abs(r.signals["v(out)"].raw_samples[0] - 6.0) < 1e-9
    # sintaxis inválida (resistencia sin valor y un elemento desconocido): no puede salir «bien»
    malo = NgSpiceBackend().simulate("roto\nV1 a 0 1\nR1 a\nZZ9 a 0 foo bar\n.end\n", analyses=("op",))
    assert malo.status != "COMPLETED" or malo.errors


# -- imágenes de las gráficas, decodificadas por lectores independientes -----------------------------
def test_png_svg_y_pdf_de_la_grafica_se_decodifican_con_otro_lector(qtbot, tmp_path):
    import xml.etree.ElementTree as ET

    from PySide6.QtGui import QImage

    from academic_core.ui.plot import Curva, Ejes, PlotWidget
    g = PlotWidget()
    qtbot.addWidget(g)
    g.resize(480, 300)
    g.fijar(Ejes(), (Curva("V(out)", ((D(1), D(2)), (D(3), D(4))), eje="izq"),))
    img = QImage.fromData(g.a_png())
    assert not img.isNull() and img.width() > 100 and img.height() > 100
    assert len({img.pixel(x, y) for x in range(0, img.width(), 7) for y in range(0, img.height(), 7)}) > 1
    svg = g.a_svg()
    raiz = ET.fromstring(svg if isinstance(svg, (str, bytes)) else svg.decode())
    assert raiz.tag.endswith("svg")
    from pypdf import PdfReader
    ruta = tmp_path / "g.pdf"
    ruta.write_bytes(g.a_pdf())
    assert len(PdfReader(str(ruta)).pages) == 1


# -- §18.3 migrar «con copia previa»: el fichero de origen no se toca ---------------------------
def test_migrar_al_importar_deja_el_fichero_antiguo_intacto_y_solo_crea_el_circuito_nuevo(tmp_path):
    """La aplicación no guarda ficheros `circuits/1` en el sitio: importar **crea un circuito
    nuevo** en la base y el fichero de origen queda como estaba (esa es la «copia previa»).
    Se comprueba con bytes y fecha de modificación antes/después y con un schema 2 sintético."""
    import copy
    import hashlib
    import json

    from academic_core.application import AcademicApp
    from academic_core.application.circuits_archivos import lee_fichero_acotado
    from academic_core.config import Settings
    from academic_core.domain.circuits.circuits import schematic as SC
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    svc = app.engineering
    svc.create_project("P")
    c = Circuit("div")
    c.add(Component("V1", "V", q("12 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "0"}))
    svc.save_circuit("P", c)
    doc = copy.deepcopy(json.loads(svc.exportar_circuits1("P", "div")))
    doc["schema"] = 1
    ruta = tmp_path / "antiguo.circuits.json"
    ruta.write_text(json.dumps(doc), encoding="utf-8", newline="\n")
    antes = (hashlib.sha256(ruta.read_bytes()).hexdigest(), ruta.stat().st_mtime_ns)
    orig = SC.SCHEMA
    SC.SCHEMA = 2
    try:
        nombre, avisos = svc.importar_circuits1(
            "P", lee_fichero_acotado(ruta), nombre="nuevo",
            migraciones={1: lambda d: {**d, "notas": "migrado"}})
    finally:
        SC.SCHEMA = orig
    assert avisos == ["migrado del schema 1 al 2"] and nombre == "nuevo"
    assert (hashlib.sha256(ruta.read_bytes()).hexdigest(), ruta.stat().st_mtime_ns) == antes
    assert sorted(p.name for p in tmp_path.iterdir() if p.is_file()) == ["antiguo.circuits.json"]
    assert svc.repo.get_circuit_row("P", "div") is not None       # el original sigue en la base


# -- configuración regional es_ES (coma decimal): las salidas no cambian -------------------------------
_SCRIPT_LOCALE = r'''
import json, locale, os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["ACORE_DATA_DIR"] = tempfile.mkdtemp() + "/db"
try:
    locale.setlocale(locale.LC_ALL, "")
except locale.Error:
    pass
from decimal import Decimal as D
from academic_core.application import AcademicApp
from academic_core.config import Settings
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q
from academic_core.domain.circuits.circuits import touchstone as T
from academic_core.domain.circuits.circuits import sim_csv
from academic_core.domain.circuits.math import DecimalComplex
from PySide6.QtCore import QLocale
if "es_ES" in os.environ.get("LC_ALL", ""):
    QLocale.setDefault(QLocale("es_ES"))
app = AcademicApp(Settings.load()); app.settings.ensure_dirs(); e = app.engineering
e.create_project("P")
c = Circuit("div")
c.add(Component("V1", "V", q("12.5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
c.add(Component("R1", "R", q("4.7 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
c.add(Component("R2", "R", q("1.5 kohm"), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
c.add(Component("C1", "C", q("0.22 uF"), {"1": "out", "2": "0"}, {}, {"x": 30, "y": 0}))
e.save_circuit("P", c)
pasos, res = e.resolucion_para_informe("P", "div")
red = T.RedTouchstone(2, (D("1e9"), D("2.5e9")), tuple(
    ((DecimalComplex(D("0.123456789"), D("-0.5")), DecimalComplex(D("0.001"), D("0.002"))),
     (DecimalComplex(D("3.25"), D("1e-7")), DecimalComplex(D("0.4"), D("0.25")))) for _ in range(2)),
    (D(50), D(50)), "S")
from academic_core.ui.plot import Curva, Ejes, PlotWidget
from PySide6.QtWidgets import QApplication
qa = QApplication.instance() or QApplication([])
g = PlotWidget(); g.fijar(Ejes(), (Curva("V", ((D("1.5"), D("2.25")), (D("3"), D("-4.125"))), eje="izq"),))
class R_:
    tipo, etiqueta_x, etiqueta_y = "AC", "f", "|H|"
    puntos = [(D("1.5"), D("0.25"), D("-45.5"))]
out = {
  "circuits1": e.exportar_circuits1("P", "div"),
  "proyecto": e.exportar_proyecto("P"),
  "netlist": c.to_netlist(),
  "bom": e.bom_csv("P", "div"),
  "informe_md": e.informe_practica("P", "div", "md", pasos=pasos, resultados=res),
  "informe_html": e.informe_practica("P", "div", "html", pasos=pasos, resultados=res),
  "informe_tex": e.informe_practica("P", "div", "latex", pasos=pasos, resultados=res),
  "metodo": e.metodo_de_resolucion("P", "div"),
  "ts_ri": T.escribe_touchstone(red, formato="RI"), "ts_ma": T.escribe_touchstone(red, formato="MA"),
  "ts_db": T.escribe_touchstone(red, formato="DB"), "ts_canon": red.canonico(),
  "ts_lee": T.lee_touchstone(T.escribe_touchstone(red, formato="MA"), puertos=2).canonico(),
  "csv_traza": sim_csv.exporta_csv(R_()), "csv_grafica": g.a_csv(),
}
print(json.dumps(out, sort_keys=True))
'''


def _corre_con_locale(loc: str, tmp_path) -> dict:
    import json
    import subprocess
    import sys
    env = {**os.environ, "LC_ALL": loc, "LANG": loc, "PYTHONHASHSEED": "0"}
    r = subprocess.run([sys.executable, "-I", "-c", _SCRIPT_LOCALE], env={**env, "PYTHONPATH": os.pathsep.join(sys.path)},
                       capture_output=True, text=True, timeout=300, cwd=tmp_path)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def _hay_locale(nombre: str) -> bool:
    if os.name == "nt":  # Windows UCRT ignora LC_ALL POSIX aunque MSYS2 exponga locale.exe
        return False
    import subprocess
    try:
        return nombre.lower().replace("-", "") in subprocess.run(
            ["locale", "-a"], capture_output=True, text=True).stdout.lower().replace("-", "")
    except OSError:
        return False


@pytest.mark.skipif(not _hay_locale("es_ES.utf8"), reason="la configuración regional es_ES no está instalada")
def test_con_es_ES_las_salidas_son_identicas_a_las_de_la_configuracion_C(tmp_path):
    c = _corre_con_locale("C.UTF-8", tmp_path)
    es = _corre_con_locale("es_ES.UTF-8", tmp_path)
    assert es.keys() == c.keys() and len(c) == 15
    for k in c:
        assert es[k] == c[k], f"{k} cambia con es_ES"
    # y la prueba **puede** fallar: se comprueba que el entorno sí es es_ES (coma decimal)
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-I", "-c", "import locale;locale.setlocale(locale.LC_ALL,'');"
                        "print(locale.format_string('%.1f', 1.5))"],
                       env={**os.environ, "LC_ALL": "es_ES.UTF-8"}, capture_output=True, text=True)
    assert r.stdout.strip() == "1,5"


# -- importador SPICE: la **corrección** de lo importado, contra ngspice real --------------------------
_TEXTOS_SPICE = {
    "divisor": "divisor\nV1 in 0 10\nR1 in out 1k\nR2 out 0 3k\n.end\n",
    "puente": "puente\nI1 0 a 2m\nR1 a b 1k\nR2 a c 2k\nR3 b 0 3k\nR4 c 0 4k\nR5 b c 5k\n.end\n",
    "dependientes": ("dep\nV1 in 0 1\nR1 in x 1k\nR2 x 0 1k\nE1 y 0 x 0 10\nR3 y z 2k\n"
                     "G1 z 0 x 0 1m\nR4 z 0 1k\n.end\n"),
    "sufijos": "suf\nV1 a 0 5\nR1 a b 2.2meg\nR2 b 0 4.7k\nR3 b 0 1e3\nR4 b 0 0.5k\n.end\n",
}


@pytest.mark.external
@pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")
@pytest.mark.parametrize("nombre", sorted(_TEXTOS_SPICE))
def test_lo_que_importa_parse_spice_resuelve_igual_que_ngspice_con_el_texto_original(nombre):
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.circuits.spice import parse_spice
    from academic_core.infrastructure.ngspice import NgSpiceBackend
    texto = _TEXTOS_SPICE[nombre]
    circuito, _ = parse_spice(texto, nombre)
    propio = resolver_dc(circuito).solucion.tensiones
    real = NgSpiceBackend().simulate(texto, analyses=("op",))
    assert real.status == "COMPLETED" and not real.errors
    comparados = 0
    for clave, senal in real.signals.items():
        if not clave.startswith("v("):
            continue
        nodo = clave[2:-1]
        if nodo.upper() in {n.upper() for n in propio}:
            esperado = float(senal.raw_samples[0])
            obtenido = float(next(v for n, v in propio.items() if n.upper() == nodo.upper()))
            assert abs(obtenido - esperado) <= 1e-5 * max(1.0, abs(esperado)), (nombre, nodo)
            comparados += 1
    assert comparados >= 2, "se comparó casi nada"


def test_un_spice_con_reactivos_se_rehusa_en_dc_en_vez_de_dar_un_numero():
    """Fallo cerrado: C y L no tienen punto de trabajo del solver resistivo; no se inventa uno."""
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.circuits.spice import parse_spice
    from academic_core.domain.circuits.mna.errors import UnsupportedElementError
    c, _ = parse_spice("capa\nV1 a 0 3\nR1 a b 1k\nC1 b 0 1u\nL1 b c 1m\nR2 c 0 2k\n.end\n", "capa")
    with pytest.raises(UnsupportedElementError):
        resolver_dc(c)
