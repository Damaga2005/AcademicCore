# SPDX-License-Identifier: MIT
"""CI-7 ola 48 (§18.2, D12): importar un esquema de LTspice (``.asc``).

Oráculos:

* **LTspice de verdad**, de forma indirecta: los ``.asc`` de ejemplo de
  ``spicelib`` (commit ``d8f8ecceeb361741f1f660f03b03ac49697f8700``) y de
  ``PyLTSpice`` (``d187f88a4890028e2863429c0c7ca49174f1624a``) traen al lado la
  netlist ``.net`` que escribió LTspice (la cabecera nombra el ``.asc``). Se
  compara la partición de pines en redes (biyección de nombres; los de las
  banderas, iguales). Esos repositorios son GPL-3.0: **no se copian** aquí; la
  prueba lee una copia local (``ACORE_LTSPICE_CORPUS`` con ``spicelib/`` y
  ``PyLTSpice/`` dentro) y se salta sin ella (marca ``external``).
* **Metamórficas**: girar todo el esquema 90° (o reflejarlo) no cambia las redes;
  fija ``R180`` y ``M180`` como composiciones a partir de ``R90`` y ``M0``.
* El OP del circuito importado contra la forma cerrada (divisor, diodo).
"""

from __future__ import annotations

import os
import pathlib
import subprocess
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.importa_ltspice import (
    ORIENTACIONES, decodifica, importa_ltspice, redes_ltspice, valor_spice,
)
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre

CORPUS = os.environ.get("ACORE_LTSPICE_CORPUS", "")
COMMITS = {"spicelib": "d8f8ecceeb361741f1f660f03b03ac49697f8700",
           "PyLTSpice": "d187f88a4890028e2863429c0c7ca49174f1624a"}
#: pares .asc/.net escritos por LTspice (la cabecera del .net nombra el .asc)
PARES = [("spicelib", "examples/testfiles/AC.asc"),
         ("spicelib", "examples/testfiles/AC - STEP.asc"),
         ("spicelib", "examples/testfiles/Batch_Test.asc"),
         ("spicelib", "examples/testfiles/DC op point.asc"),
         ("spicelib", "examples/testfiles/DC sweep.asc"),
         ("spicelib", "examples/testfiles/Noise.asc"),
         ("spicelib", "examples/testfiles/TRAN.asc"),
         ("spicelib", "examples/testfiles/top_circuit.asc"),
         ("PyLTSpice", "examples/testfiles/testfile.asc")]
_PINES_NET = {"R": ["1", "2"], "C": ["1", "2"], "L": ["1", "2"], "V": ["+", "-"], "D": ["A", "K"]}


def _corpus(repo: str) -> pathlib.Path:
    raiz = pathlib.Path(CORPUS) / repo
    if not CORPUS or not raiz.is_dir():
        pytest.skip("sin ACORE_LTSPICE_CORPUS (copia local de spicelib y PyLTSpice)")
    try:
        head = subprocess.run(["git", "-C", str(raiz), "rev-parse", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        pytest.skip(f"{raiz}: no se puede comprobar el commit")
    if head != COMMITS[repo]:
        pytest.skip(f"{repo} en {head}, la prueba se fijó con {COMMITS[repo]}")
    return raiz


def _net_de_ltspice(texto: str) -> dict:
    out, dentro = {}, False
    for linea in texto.splitlines():
        baja = linea.lower()
        if baja.startswith(".subckt"):
            dentro = True
        elif baja.startswith(".ends"):
            dentro = False
        elif not dentro and linea[:1].upper() in _PINES_NET:
            t = linea.split()
            for pin, red in zip(_PINES_NET[linea[0].upper()], t[1:3]):
                out[(t[0], pin)] = red
    return out


@pytest.mark.external
@pytest.mark.parametrize("repo, rel", PARES)
def test_redes_como_la_netlist_que_escribio_ltspice(repo, rel):
    asc = _corpus(repo) / rel
    net = decodifica(asc.with_suffix(".net").read_bytes())
    # la escribió LTspice desde un .asc (en AC y AC - STEP, desde una copia «AC_1.asc»)
    assert net.splitlines()[0].startswith("* ") and net.splitlines()[0].rstrip().endswith(".asc")
    ref, mio = _net_de_ltspice(net), redes_ltspice(asc.read_bytes())
    assert set(ref) == set(mio)                   # mismos pines de R, C, L, V y D
    ida, vuelta = {}, {}
    for k in ref:
        assert ida.setdefault(mio[k], ref[k]) == ref[k], k
        assert vuelta.setdefault(ref[k], mio[k]) == mio[k], k
    for nuestro, suyo in ida.items():
        if not nuestro.startswith("N0"):          # redes con bandera: mismo nombre
            assert nuestro == suyo


@pytest.mark.external
def test_el_corpus_cubre_las_orientaciones_que_se_dan_por_contrastadas():
    vistas = set()
    for repo, rel in PARES:
        for linea in decodifica((_corpus(repo) / rel).read_bytes()).splitlines():
            t = linea.split()
            if t[:1] == ["SYMBOL"] and t[1] in ("res", "cap", "ind", "voltage", "diode"):
                vistas.add(t[-1])
    assert {"R0", "R90", "R270", "M0"} <= vistas


@pytest.mark.external
def test_dc_op_point_del_corpus_se_importa_y_resuelve():
    imp = importa_ltspice((_corpus("spicelib") / "examples/testfiles/DC op point.asc").read_bytes())
    c = imp.circuito
    r = {x.ref: x.value.to_base() for x in c.components if x.type == "R"}
    v = next(x.value.to_base() for x in c.components if x.type == "V")
    salida = dict(corre(c, Analisis("OP")).puntos)
    assert any("Vin → V1" in a for a in imp.avisos)
    r1, r2 = (r[k] for k in sorted(r))
    assert abs(salida["out"] - v * r2 / (r1 + r2)) < D("1e-30") or \
        abs(salida["out"] - v * r1 / (r1 + r2)) < D("1e-30")


# -- esquemas propios -------------------------------------------------------------------------
def _divisor(orient_v="R0", extra=""):
    return f"""Version 4
SHEET 1 880 680
WIRE 96 96 96 48
WIRE 208 48 96 48
WIRE 208 64 208 48
WIRE 208 160 208 144
WIRE 208 256 208 240
WIRE 96 256 96 176
WIRE 208 256 96 256
FLAG 96 256 0
FLAG 208 160 out
SYMBOL voltage 96 80 {orient_v}
SYMATTR InstName V1
SYMATTR Value 10
SYMBOL res 192 48 R0
SYMATTR InstName R1
SYMATTR Value 3k
SYMBOL res 192 144 R0
SYMATTR InstName R2
SYMATTR Value 1k
TEXT 64 300 Left 2 !.op
{extra}"""


def _particion(redes: dict) -> set:
    """Las redes como conjuntos de pines; las que tienen bandera, con su nombre."""
    grupos: dict = {}
    for pin, red in redes.items():
        grupos.setdefault(red, set()).add(pin)
    return {(red if not red.startswith("N0") else "", frozenset(p)) for red, p in grupos.items()}


def test_divisor_se_importa_y_resuelve():
    imp = importa_ltspice(_divisor(), "div")
    out = dict(corre(imp.circuito, Analisis("OP")).puntos)
    assert out["out"] == D("2.5") and out[imp.redes_por_pin[("V1", "+")]] == 10
    assert imp.redes_por_pin[("V1", "-")] == "0"
    assert any("directivas no importadas: .op" in a for a in imp.avisos)
    c = {x.ref: x for x in imp.circuito.components}
    assert c["R1"].metadata["ltspice_symbol"] == "res" and c["R1"].value.to_base() == 3000


def _transforma(texto: str, f, orient: dict) -> str:
    """Aplica ``f`` a todas las coordenadas y ``orient`` a las orientaciones."""
    out = []
    for linea in texto.splitlines():
        t = linea.split()
        if t[:1] == ["WIRE"]:
            (a, b), (c, d) = f(int(t[1]), int(t[2])), f(int(t[3]), int(t[4]))
            linea = f"WIRE {a} {b} {c} {d}"
        elif t[:1] == ["FLAG"]:
            a, b = f(int(t[1]), int(t[2]))
            linea = f"FLAG {a} {b} {t[3]}"
        elif t[:1] == ["SYMBOL"]:
            a, b = f(int(t[2]), int(t[3]))
            linea = f"SYMBOL {t[1]} {a} {b} {orient[t[4]]}"
        out.append(linea)
    return "\n".join(out)


_GIRA = {"R0": "R90", "R90": "R180", "R180": "R270", "R270": "R0", "M0": "M90", "M180": "M270"}


def _escalera():
    """Una escalera con piezas en R0, R90, R180 y R270 (y una bandera por nudo)."""
    return """Version 4
SHEET 1 880 680
WIRE 0 16 0 -32
WIRE 0 -32 64 -32
WIRE 144 -32 160 -32
WIRE 176 -16 160 -32
WIRE 176 -16 176 0
WIRE 176 80 176 112
WIRE 176 112 0 112
WIRE 0 112 0 96
WIRE 160 -32 240 -32
WIRE 336 -32 320 -32
WIRE 336 -32 336 48
FLAG 0 112 0
FLAG 160 -32 a
FLAG 336 48 b
SYMBOL voltage 0 0 R0
SYMATTR InstName V1
SYMATTR Value 5
SYMBOL res 48 -16 R270
SYMATTR InstName R1
SYMATTR Value 1k
SYMBOL res 160 -16 R0
SYMATTR InstName R2
SYMATTR Value 2k
SYMBOL res 336 -48 R90
SYMATTR InstName R3
SYMATTR Value 3k
SYMBOL cap 352 112 R180
SYMATTR InstName C1
SYMATTR Value 1n
"""


def test_la_escalera_tiene_las_redes_de_su_construccion():
    redes = redes_ltspice(_escalera())
    # R270 en (48,−16): pines (64,−32) y (144,−32); R90 en (336,−48): (320,−32) y (240,−32)
    assert redes[("R1", "1")] == redes[("V1", "+")]
    assert redes[("R1", "2")] == "a" == redes[("R2", "1")] == redes[("R3", "2")]
    assert redes[("R3", "1")] == "b" and redes[("R2", "2")] == "0" == redes[("V1", "-")]
    # C1 en R180 en (352,112): pines (336,112) y (336,48)
    assert redes[("C1", "2")] == "b" and redes[("C1", "1")] not in ("0", "a", "b")


@pytest.mark.parametrize("veces", [1, 2, 3])
def test_girar_todo_el_esquema_no_cambia_las_redes(veces):
    base = redes_ltspice(_escalera())
    texto = _escalera()
    for _ in range(veces):
        texto = _transforma(texto, lambda x, y: (-y, x), _GIRA)        # R90 sobre (0, 0)
    assert _particion(redes_ltspice(texto)) == _particion(base)


def test_reflejar_todo_el_esquema_no_cambia_las_redes():
    # sin piezas en R90/R270 (su espejo es M90/M270, que se rehúsa): M0 = espejo de R0,
    # M180 = espejo de R180, y el espejo de M0 vuelve a R0
    texto = _divisor(extra="SYMBOL cap 400 400 R180\nSYMATTR InstName C1\nSYMATTR Value 1n\n"
                           "SYMBOL res 500 400 M0\nSYMATTR InstName R3\nSYMATTR Value 1k\n")
    base = redes_ltspice(texto)
    espejo = _transforma(texto, lambda x, y: (-x, y),
                         {"R0": "M0", "R180": "M180", "M0": "R0", "M180": "R180"})
    assert _particion(redes_ltspice(espejo)) == _particion(base)
    assert _particion(redes_ltspice(_transforma(espejo, lambda x, y: (-x, y),
                                                {"R0": "M0", "R180": "M180", "M0": "R0",
                                                 "M180": "R180"}))) == _particion(base)


def test_orientaciones_son_un_grupo_coherente():
    p = (16, 96)
    r90 = ORIENTACIONES["R90"]
    assert ORIENTACIONES["R180"](*p) == r90(*r90(*p))
    assert ORIENTACIONES["R270"](*p) == r90(*r90(*r90(*p)))
    m0 = ORIENTACIONES["M0"]
    assert ORIENTACIONES["M180"](*p) == m0(*ORIENTACIONES["R180"](*p)) == \
        ORIENTACIONES["R180"](*m0(*p))


@pytest.mark.parametrize("orient", ["M90", "M270", "R45", "X"])
def test_orientaciones_sin_comprobar_se_rehusan(orient):
    with pytest.raises(EntradaInvalida, match="orientación"):
        importa_ltspice(_divisor(orient_v=orient))


def test_punto_en_el_interior_de_un_cable_se_rehusa():
    # el pin superior de R2 cae en mitad del cable 208,144 → 208,160 alargado
    t = _divisor().replace("WIRE 208 160 208 144", "WIRE 208 176 208 128")
    with pytest.raises(EntradaInvalida, match="interior de un cable"):
        importa_ltspice(t)
    with pytest.raises(EntradaInvalida, match="interior de un cable"):
        redes_ltspice(t)
    # un cable en T sin partir: también
    t2 = _divisor() + "WIRE 150 48 150 0\nFLAG 150 0 x\n"
    with pytest.raises(EntradaInvalida, match=r"\(150, 48\)"):
        importa_ltspice(t2)


def test_simbolo_desconocido_falla_cerrado_y_parcial_lo_deja_fuera():
    extra = "SYMBOL npn 400 400 R0\nSYMATTR InstName Q1\n"
    with pytest.raises(EntradaInvalida, match="«npn» no se importa"):
        importa_ltspice(_divisor(extra=extra))
    imp = importa_ltspice(_divisor(extra=extra), parcial=True)
    assert {c.ref for c in imp.circuito.components} == {"V1", "R1", "R2"}
    assert imp.avisos[0].startswith("fuera: Q1: el símbolo «npn»")


@pytest.mark.parametrize("texto, tipo, esperado", [
    ("1k", "R", "1000"), ("4.7K", "R", "4700"), ("1Meg", "R", "1000000"),
    ("1MEG", "R", "1000000"), ("1M", "R", "0.001"), ("1m", "R", "0.001"),
    ("10µ", "C", "0.00001"), ("10μ", "C", "0.00001"), ("2.2uF", "C", "2.2E-6"),
    ("100n", "C", "1E-7"), ("1p", "C", "1E-12"), ("3f", "C", "3E-15"), ("1kohm", "R", "1000"),
    ("10Ω", "R", "10"), ("1e3", "R", "1000"), (".5", "L", "0.5"), ("1uH", "L", "1E-6"),
    ("5V", "V", "5"), ("DC 5", "V", "5"), ("-12", "V", "-12"), ("2G", "R", "2E+9"),
    ("1T", "R", "1E+12"),
])
def test_valores_spice(texto, tipo, esperado):
    assert valor_spice(texto, tipo) == D(esperado)


@pytest.mark.parametrize("texto, tipo", [
    ("4k7", "R"), ("1x", "R"), ("10Ω", "C"), ("1uF", "R"), ("", "R"), ("-1k", "R"),
    ("0", "C"), ("1 k", "R"), ("abc", "V"), ("1mil", "R"),
])
def test_valores_que_se_rehusan(texto, tipo):
    with pytest.raises(EntradaInvalida):
        valor_spice(texto, tipo)


@pytest.mark.parametrize("valor", ["{R}", "{2*R}", "PULSE(0 1 1n)", "SINE(0 1 1k)"])
def test_parametros_y_ondas_se_rehusan(valor):
    t = _divisor().replace("SYMATTR Value 3k", f"SYMATTR Value {valor}")
    with pytest.raises(EntradaInvalida, match="parámetro o forma de onda"):
        importa_ltspice(t)
    t2 = _divisor().replace("SYMATTR Value 10", f"SYMATTR Value {valor}")
    with pytest.raises(EntradaInvalida, match="parámetro o forma de onda"):
        importa_ltspice(t2)


def test_avisos_de_lo_que_se_ignora():
    t = _divisor().replace("SYMATTR Value 10\n", 'SYMATTR Value ""\nSYMATTR Value2 AC 1 0\n')
    t = t.replace("SYMATTR Value 1k\n", "SYMATTR Value 1k\nSYMATTR SpiceLine tol=1% pwr=0.1\n")
    imp = importa_ltspice(t)
    v1 = next(c for c in imp.circuito.components if c.ref == "V1")
    assert v1.value.to_base() == 0
    texto = " | ".join(imp.avisos)
    assert "fuente sin valor DC, se toma 0 V" in texto and "V1.Value2 = «AC 1 0»" in texto
    assert "R2.SpiceLine = «tol=1% pwr=0.1»" in texto


def test_renombra_y_rehusa_referencias():
    t = _divisor().replace("InstName V1", "InstName Vin").replace("InstName R2", "InstName Rload")
    imp = importa_ltspice(t)
    refs = {c.ref: c.metadata["ltspice_inst"] for c in imp.circuito.components}
    assert refs == {"V1": "Vin", "R1": "R1", "R2": "Rload"}
    assert ("Vin", "+") in imp.redes_por_pin
    assert any("Vin → V1" in a and "Rload → R2" in a for a in imp.avisos)
    with pytest.raises(EntradaInvalida, match="no empieza por R"):
        importa_ltspice(_divisor().replace("InstName R2", "InstName X2"))
    with pytest.raises(EntradaInvalida):
        importa_ltspice(_divisor().replace("InstName R2", "InstName R1"))   # repetida


def test_banderas_tierra_y_nombres():
    t = _divisor().replace("FLAG 96 256 0", "FLAG 96 256 GND")
    imp = importa_ltspice(t)
    assert imp.redes_por_pin[("R2", "2")] == "0" and any("«GND»" in a for a in imp.avisos)
    # dos banderas con el mismo nombre unen dos redes sin cable
    t2 = _divisor().replace("WIRE 208 64 208 48\n", "").replace(
        "FLAG 208 160 out", "FLAG 208 160 out\nFLAG 208 64 top\nFLAG 96 48 top")
    r = redes_ltspice(t2)
    assert r[("R1", "1")] == r[("V1", "+")] == "top"
    # una red sin bandera se llama N001…
    t3 = _divisor().replace("FLAG 208 160 out\n", "")
    r3 = redes_ltspice(t3)                     # numeradas por la posición de las piezas
    assert r3[("V1", "+")] == r3[("R1", "1")] == "N001" and r3[("R1", "2")] == "N002"


def test_sin_tierra_avisa():
    imp = importa_ltspice(_divisor().replace("FLAG 96 256 0\n", ""))
    assert any("no hay tierra" in a for a in imp.avisos)


def test_diodo_con_parametros_por_defecto_y_polaridad():
    t = _divisor().replace("SYMBOL res 192 144 R0\nSYMATTR InstName R2\nSYMATTR Value 1k",
                           "SYMBOL diode 192 160 R0\nSYMATTR InstName D1\nSYMATTR Value 1N4148")
    t = t.replace("WIRE 208 160 208 144\n", "WIRE 208 160 208 144\n").replace(
        "WIRE 208 256 208 240", "WIRE 208 256 208 224")
    imp = importa_ltspice(t)
    assert imp.redes_por_pin[("D1", "A")] == "out" and imp.redes_por_pin[("D1", "K")] == "0"
    assert any("D1 (modelo «1N4148»)" in a for a in imp.avisos)
    r = corre(imp.circuito, Analisis("OP"))
    vd = dict(r.puntos)["out"]
    assert D("0.5") < vd < D("0.8")                  # directa: ánodo a out, cátodo a tierra


@pytest.mark.parametrize("codifica", [
    lambda t: t.encode("latin-1"),
    lambda t: t.encode("utf-8"),
    lambda t: t.encode("utf-16-le"),
    lambda t: b"\xff\xfe" + t.encode("utf-16-le"),
])
def test_codificaciones(codifica):
    t = _divisor().replace("SYMBOL res 192 48 R0\nSYMATTR InstName R1\nSYMATTR Value 3k",
                           "SYMBOL res 192 48 R0\nSYMATTR InstName R1\nSYMATTR Value 3k\n"
                           "SYMBOL cap 400 400 R0\nSYMATTR InstName C1\nSYMATTR Value 10µ")
    imp = importa_ltspice(codifica(t))
    c1 = next(c for c in imp.circuito.components if c.ref == "C1")
    assert c1.value.to_base() == D("0.00001")


@pytest.mark.parametrize("cambio, msg", [
    (lambda t: t.replace("Version 4", "Version 3"), "Version 4"),
    (lambda t: t.replace("Version 4\n", ""), "Version 4"),
    (lambda t: t + "BUSTAP 1 2 3 4\n", "BUSTAP"),
    (lambda t: t + "FOO 1 2\n", "«FOO» no se conoce"),
    (lambda t: t + "WIRE 1 2 3\n", "WIRE mal formado"),
    (lambda t: t + "FLAG 1 x y\n", "FLAG mal formado"),
    (lambda t: t + "SYMBOL res 1\n", "SYMBOL mal formado"),
    (lambda t: "Version 4\nSYMATTR InstName R1\n", "SYMATTR sin SYMBOL"),
    (lambda t: "Version 4\nSHEET 1 880 680\n", "ningún componente"),
])
def test_formato_que_se_rehusa(cambio, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        importa_ltspice(cambio(_divisor()))


def test_version_4_1_y_lineas_de_dibujo_se_aceptan():
    t = _divisor().replace("Version 4", "Version 4.1") + \
        "LINE Normal 0 0 10 10\nRECTANGLE Normal 0 0 10 10\nWINDOW 0 1 2 Left 2\nIOPIN 208 160 Out\n"
    assert importa_ltspice(t).redes_por_pin[("R2", "1")] == "out"


def test_editor_importa_ltspice(qtbot, tmp_path, monkeypatch):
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
    assert not panel.btn_import_ltspice.isEnabled()
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    assert panel.btn_import_ltspice.isEnabled()
    mensajes = []
    monkeypatch.setattr(ui, "information", lambda _p, titulo, texto: mensajes.append((titulo, texto)))
    ruta = tmp_path / "divisor.asc"
    ruta.write_bytes(_divisor().encode("utf-16-le"))
    panel._importar_ltspice(str(ruta))
    panel._importar_ltspice(str(ruta))
    assert set(core.engineering.repo.circuits_of("P")) >= {"divisor", "divisor (2)"}
    assert mensajes[-1][0] == "LTspice importado" and "directivas" in mensajes[-1][1]
    c = core.engineering.repo.load_circuit("P", "divisor")
    assert {x.ref for x in c.components} == {"V1", "R1", "R2"}
    malo = tmp_path / "malo.asc"
    malo.write_text(_divisor(extra="SYMBOL npn 0 0 R0\nSYMATTR InstName Q1\n"))
    errores = []
    monkeypatch.setattr(ui, "show_ui_error", lambda _p, e, t: errores.append(str(e)))
    panel._importar_ltspice(str(malo))
    assert errores and "«npn» no se importa" in errores[-1]
    assert "malo" not in core.engineering.repo.circuits_of("P")


def test_dos_banderas_en_la_misma_red():
    # «0» gana a cualquier nombre; entre nombres, el menor en orden alfabético
    t = _divisor().replace("FLAG 96 256 0", "FLAG 96 256 zz\nFLAG 208 256 0").replace(
        "FLAG 208 160 out", "FLAG 208 160 zeta\nFLAG 208 144 alfa")
    r = redes_ltspice(t)
    assert r[("R2", "2")] == "0" and r[("R2", "1")] == "alfa"
    t2 = t.replace("FLAG 208 144 alfa", "FLAG 208 144 omega")
    assert redes_ltspice(t2)[("R2", "1")] == "omega"
