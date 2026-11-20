# SPDX-License-Identifier: MIT
"""CI-15 §19.1 sobre los importadores que **ya existían** (SPICE, `.lib`, KiCad, LTspice,
Falstad): la misma mutación sembrada que se aplica a los importadores nuevos.

Qué se comprueba: partiendo de ficheros válidos, con semillas fijas, 400 variantes por
importador (cortes, cambios de byte y de bit, inserciones, duplicados, borrados); cada variante
tiene que **devolver algo o lanzar `EntradaInvalida`/`ValueError`**. Cualquier otra excepción
es un defecto del importador. Lo devuelto se vuelve a escribir (netlist) sin error.

Límites: no es una búsqueda guiada por cobertura; las semillas son fijas; no se contrasta la
**corrección** de lo importado (eso lo hacen las pruebas de cada importador: ola 46 KiCad,
48 LTspice, 49 Falstad, CI-4 SPICE/`.lib`), solo que un fichero dañado no rompe la aplicación.
"""

from __future__ import annotations

import random

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

ACEPTADAS = (EntradaInvalida, ValueError)
VARIANTES = 400

SPICE = """* divisor y mas
.param rv=2k
V1 in 0 DC 5
R1 in out 1k
R2 out 0 {rv}
C1 out 0 100n
L1 out x 10m
R3 x 0 50
I1 0 y DC 1m
R4 y 0 1k
D1 out z DX
R5 z 0 1k
Q1 c b e QX
R6 c 0 1k
R7 b 0 10k
R8 e 0 100
M1 d g s s MX
R9 d 0 1k
R10 g 0 1k
R11 s 0 1k
K1 L1 L2 0.5
L2 w 0 10m
R12 w 0 1k
.model DX D(IS=1e-14 N=1)
.model QX NPN(BF=100 IS=1e-14)
.model MX NMOS(VTO=1 KP=1m)
.subckt sub a b
R1 a b 1k
.ends
X1 in out2 sub
R13 out2 0 1k
.op
.end
"""

LIB = """* modelos de prueba
.model DX D(IS=1n N=1.5 CJO=2p)
.model QX NPN(BF=100 IS=1e-14 VAF=80)
.subckt amp in out vcc
R1 in out 1k
.ends amp
"""


def _mutantes(base: bytes, semilla: int, n: int = VARIANTES):
    rng = random.Random(semilla)
    for _ in range(n):
        b = bytearray(base)
        for _ in range(rng.choice((1, 1, 2, 4))):
            if not b:
                break
            op = rng.choice(("corta", "byte", "bit", "inserta", "duplica", "borra"))
            i = rng.randrange(len(b))
            if op == "corta":
                del b[i:]
            elif op == "byte":
                b[i] = rng.randrange(256)
            elif op == "bit":
                b[i] ^= 1 << rng.randrange(8)
            elif op == "inserta":
                b[i:i] = bytes(rng.randrange(256) for _ in range(rng.randrange(1, 8)))
            elif op == "duplica":
                j = min(len(b), i + rng.randrange(1, 40))
                b[i:i] = b[i:j]
            else:
                del b[i:i + rng.randrange(1, 20)]
        yield bytes(b)


def _como_texto(b: bytes) -> str:
    return b.decode("utf-8", "replace")


def _recorre(importa, base: str, semilla: int, reescribe=None):
    aceptadas = rechazadas = 0
    for m in _mutantes(base.encode("utf-8"), semilla):
        try:
            r = importa(_como_texto(m))
        except ACEPTADAS:
            rechazadas += 1
            continue
        aceptadas += 1
        if reescribe is not None:
            reescribe(r)
    assert aceptadas + rechazadas == VARIANTES
    return aceptadas, rechazadas


def test_spice_con_ficheros_danados_solo_se_rechaza_con_errores_declarados():
    from academic_core.domain.circuits.circuits.spice import parse_spice
    base_ok, _ = parse_spice(SPICE, "base")                # la base es válida de verdad
    assert len(base_ok.components) >= 10
    a, r = _recorre(lambda t: parse_spice(t, "m"), SPICE, 1,
                    reescribe=lambda res: res[0].to_netlist())
    assert a > 300                  # SPICE es tolerante: lo que no entiende va a `ignoradas`


def test_lib_con_ficheros_danados_solo_se_rechaza_con_errores_declarados():
    from academic_core.domain.circuits.circuits.importa_lib import importa_lib
    lib, _ = importa_lib(LIB, "m.lib", "prueba")
    assert lib is not None
    a, r = _recorre(lambda t: importa_lib(t, "m.lib", "prueba"), LIB, 2)
    assert a + r == VARIANTES and a > 20


def test_kicad_con_ficheros_danados_solo_se_rechaza_con_errores_declarados():
    from test_circuits_ci7_ola46_kicad import _divisor
    from academic_core.domain.circuits.circuits.importa_kicad import importa_kicad
    base = _divisor()
    assert importa_kicad(base, "b").circuito.components
    a, r = _recorre(lambda t: importa_kicad(t, "m"), base, 3,
                    reescribe=lambda imp: imp.circuito.to_netlist())
    assert a + r == VARIANTES and r > 20


def test_ltspice_con_ficheros_danados_solo_se_rechaza_con_errores_declarados():
    from test_circuits_ci7_ola48_ltspice import _divisor
    from academic_core.domain.circuits.circuits.importa_ltspice import importa_ltspice
    base = _divisor()
    assert importa_ltspice(base, "b").circuito.components
    a, r = _recorre(lambda t: importa_ltspice(t, "m"), base, 4,
                    reescribe=lambda imp: imp.circuito.to_netlist())
    assert a > 20 and r > 20


def test_falstad_con_ficheros_danados_solo_se_rechaza_con_errores_declarados():
    from test_circuits_ci7_ola49_falstad import DIVISOR
    from academic_core.domain.circuits.circuits.importa_falstad import importa_falstad
    assert importa_falstad(DIVISOR, "b").circuito.components
    a, r = _recorre(lambda t: importa_falstad(t, "m"), DIVISOR, 5,
                    reescribe=lambda imp: imp.circuito.to_netlist())
    assert a > 20 and r > 20


@pytest.mark.parametrize("hostil", [
    "R1 a b 1k\n.include /etc/passwd\n.end\n",
    ".lib /etc/passwd\nR1 a b 1k\n.end\n",
    "R1 a b {__import__('os').system('x')}\n.end\n",
    ".control\nshell touch /tmp/ci15_pwn\n.endc\nR1 a b 1k\n.end\n",
    ".param x={open('/tmp/ci15_pwn','w')}\nR1 a b {x}\n.end\n",
])
def test_importar_spice_no_ejecuta_nada_ni_toca_el_disco(hostil, tmp_path):
    import os
    from academic_core.domain.circuits.circuits.spice import parse_spice
    marca = "/tmp/ci15_pwn"
    existia = os.path.exists(marca)
    try:
        parse_spice(hostil, "h")
    except ACEPTADAS:
        pass
    assert os.path.exists(marca) == existia


# --------------------------------------------------------------------------------------
# Regresiones de los defectos hallados en importadores previos (sin esta fase fallaban con
# IndexError/TypeError sueltos) y borrado sistemático de cada pieza del fichero
# --------------------------------------------------------------------------------------
@pytest.mark.parametrize("linea,ref", [("Q1 c b e", "Q1"), ("M1 d g s s", "M1"),
                                        ("M1 d g s s ", "M1"), ("Q1 c b e  ", "Q1")])
def test_spice_un_transistor_sin_modelo_entra_con_aviso_no_revienta(linea, ref):
    """Regresión: `Q1 c b e` y `M1 d g s s` (sin nombre de modelo) daban `IndexError` dentro de
    `_semi`. Ahora entran como un diodo con modelo no declarado: sin parámetros y con aviso."""
    from academic_core.domain.circuits.circuits.spice import parse_spice
    c, inf = parse_spice(f"* t\nR1 a 0 1k\n{linea}\n.end\n", "t")
    assert ref in [x.ref for x in c.components]
    assert any(f"{ref}: sin modelo" in a for a in inf.avisos)


def test_spice_un_diodo_sin_modelo_se_informa_como_linea_ignorada_no_en_silencio():
    from academic_core.domain.circuits.circuits.spice import parse_spice
    c, inf = parse_spice("* t\nR1 a 0 1k\nD1 a b\n.end\n", "t")
    assert [x.ref for x in c.components] == ["R1"]
    assert any(l.startswith("D1 a b") for l, _ in inf.ignoradas)


def _formas(texto: str):
    """(inicio, fin) de cada forma `( … )` balanceada, fuera de cadenas entre comillas."""
    pila, en_cadena, salida = [], False, []
    for i, ch in enumerate(texto):
        if ch == '"':
            en_cadena = not en_cadena
        elif not en_cadena and ch == "(":
            pila.append(i)
        elif not en_cadena and ch == ")" and pila:
            salida.append((pila.pop(), i + 1))
    return salida


def test_kicad_quitar_cualquier_forma_del_esquema_no_revienta():
    """Exhaustivo sobre el divisor: se borra **cada** forma `( … )` (cientos) una a una.

    Regresión: sin `(at …)` o sin hijos daba `TypeError` en `_xy`/`_hijos`."""
    from test_circuits_ci7_ola46_kicad import _divisor
    from academic_core.domain.circuits.circuits.importa_kicad import importa_kicad
    base = _divisor()
    formas = _formas(base)
    assert len(formas) > 100
    rechazadas = 0
    for a, b in formas:
        try:
            importa_kicad(base[:a] + base[b:], "m")
        except ACEPTADAS:
            rechazadas += 1
    assert rechazadas > 10          # y el resto se importa o se rehúsa, nunca revienta


def test_kicad_los_hijos_que_faltan_dan_error_declarado():
    from academic_core.domain.circuits.circuits.importa_kicad import importa_kicad
    for texto in ('(kicad_sch (symbol (lib_id "Device:R")))',
                  '(kicad_sch (wire (pts (xy 1))))', '(kicad_sch (wire))',
                  '(kicad_sch (junction))', '(kicad_sch (label "a"))'):
        try:
            importa_kicad(texto, "m")
        except ACEPTADAS:
            pass


@pytest.mark.parametrize("nombre", ["ltspice", "falstad"])
def test_borrar_cada_linea_y_cada_palabra_no_revienta(nombre):
    if nombre == "ltspice":
        from test_circuits_ci7_ola48_ltspice import _divisor
        from academic_core.domain.circuits.circuits.importa_ltspice import importa_ltspice as f
        base = _divisor()
    else:
        from test_circuits_ci7_ola49_falstad import DIVISOR as base
        from academic_core.domain.circuits.circuits.importa_falstad import importa_falstad as f
    lineas = base.split("\n")
    for i in range(len(lineas)):
        for variante in ("\n".join(lineas[:i] + lineas[i + 1:]),
                         "\n".join(lineas[:i] + [" ".join(lineas[i].split()[:-1])] + lineas[i + 1:]),
                         "\n".join(lineas[:i] + [" ".join(lineas[i].split()[1:])] + lineas[i + 1:])):
            try:
                f(variante, "m")
            except ACEPTADAS:
                pass


# --------------------------------------------------------------------------------------
# §19.1: tope de tamaño **antes de leer** también en los importadores previos de la interfaz
# --------------------------------------------------------------------------------------
def test_lee_fichero_acotado_rehusa_lo_grande_sin_leerlo_y_lo_que_crece(tmp_path, monkeypatch):
    from academic_core.application import circuits_archivos as CA
    f = tmp_path / "x.bin"
    f.write_bytes(b"x" * 100)
    assert CA.lee_fichero_acotado(f, 100) == b"x" * 100
    with pytest.raises(ValueError, match="supera 99 bytes"):
        CA.lee_fichero_acotado(f, 99)
    # por defecto el tope es el de los formatos de Circuitos
    from academic_core.domain.circuits.circuits import formato as F
    monkeypatch.setattr(F, "MAX_CIRCUIT_FILE_BYTES", 50)
    with pytest.raises(ValueError):
        CA.lee_fichero_acotado(f)
    # un fichero que crece entre el `stat` y la lectura tampoco pasa
    from pathlib import Path

    class Mentiroso(type(Path())):
        def stat(self, **k):                       # dice 10 bytes; en disco hay 100
            return type("S", (), {"st_size": 10})()
    monkeypatch.setattr(CA, "Path", Mentiroso)
    with pytest.raises(ValueError, match="supera 50 bytes"):
        CA.lee_fichero_acotado(f, 50)
    monkeypatch.undo()
    with pytest.raises(OSError):
        CA.lee_fichero_acotado(tmp_path)          # una carpeta: el error de siempre, sin ruta propia


@pytest.mark.parametrize("metodo,args", [
    ("_importar_kicad", ()), ("_importar_ltspice", ()), ("_importar_falstad", ())])
def test_los_importadores_previos_de_la_interfaz_rehusan_ficheros_enormes(
        qtbot, tmp_path, monkeypatch, metodo, args):
    import os as _os
    _os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    _os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load()); app.settings.ensure_dirs()
    app.engineering.create_project("P")
    from academic_core.ui.circuits import EngineeringPanel
    panel = EngineeringPanel(app)
    qtbot.addWidget(panel)
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    mensajes = []
    from academic_core.ui import circuits as UC
    monkeypatch.setattr(UC, "show_ui_error", lambda parent, e, titulo: mensajes.append((titulo, str(e))))
    from academic_core.domain.circuits.circuits import formato as F
    monkeypatch.setattr(F, "MAX_CIRCUIT_FILE_BYTES", 1000)
    grande = tmp_path / "grande.txt"
    grande.write_bytes(b"x" * 1001)
    getattr(panel, metodo)(str(grande))
    assert len(mensajes) == 1 and "supera 1000 bytes" in mensajes[0][1]
    assert str(tmp_path) not in mensajes[0][1]
    assert app.engineering.repo.circuits_of("P") == []


def test_importar_lib_y_ejercicios_tambien_rehusan_ficheros_enormes(qtbot, tmp_path, monkeypatch):
    import os as _os
    _os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db2")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load()); app.settings.ensure_dirs()
    app.engineering.create_project("P")
    from academic_core.ui.circuits import EngineeringPanel
    panel = EngineeringPanel(app)
    qtbot.addWidget(panel)
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    from academic_core.ui import circuits as UC
    mensajes = []
    monkeypatch.setattr(UC, "show_ui_error", lambda parent, e, titulo: mensajes.append((titulo, str(e))))
    from academic_core.domain.circuits.circuits import formato as F
    monkeypatch.setattr(F, "MAX_CIRCUIT_FILE_BYTES", 1000)
    grande = tmp_path / "g.lib"
    grande.write_bytes(b"*" * 1001)
    assert panel._importar_lib_fabricante(str(grande), "origen") == []
    assert len(mensajes) == 1 and "supera 1000 bytes" in mensajes[0][1]
    # ejercicios (B.2): el panel lo dice en su línea de estado, sin ruta
    from academic_core.ui import circuits_ejercicios as CE
    monkeypatch.setattr(CE.QFileDialog, "getOpenFileName",
                        staticmethod(lambda *a, **k: (str(grande), "")))
    ep = CE.EjerciciosPanel(app.circuit_exercises)
    qtbot.addWidget(ep)
    ep.importar_fichero()
    assert "No se pudo leer el fichero: demasiado grande o no es texto UTF-8" in ep.estado.text()
    assert str(tmp_path) not in ep.estado.text()
    ok = tmp_path / "ok.json"
    ok.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(CE.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(ok), "")))
    ep.importar_fichero()                      # un fichero pequeño sí llega al importador
    assert "No se pudo leer el fichero" not in ep.estado.text()


# --------------------------------------------------------------------------------------
# §18.3: fin de línea `\n` también en las exportaciones previas que se habían quedado atrás
# --------------------------------------------------------------------------------------
def test_exportar_una_grafica_en_texto_fija_el_fin_de_linea(qtbot, tmp_path, monkeypatch):
    """Regresión: `Path.write_text` sin `newline` escribe `\\r\\n` en Windows (§18.3 pide `\\n`).
    Aquí (Linux) no se puede observar el `\\r\\n`; se comprueba que la llamada fija `newline`."""
    from pathlib import Path
    from test_circuits_ci7_ola30_exportar import CURVAS, EJES
    from academic_core.ui.plot import PlotWidget
    g = PlotWidget()
    qtbot.addWidget(g)
    g.fijar(EJES, CURVAS)
    llamadas = []
    original = Path.write_text

    def espia(self, *a, **k):
        llamadas.append(k)
        return original(self, *a, **k)
    monkeypatch.setattr(Path, "write_text", espia)
    for ext in (".csv", ".tex"):
        g.exportar(tmp_path / f"g{ext}")
    assert len(llamadas) == 2 and all(k.get("newline") == "\n" for k in llamadas)
    assert b"\r" not in (tmp_path / "g.csv").read_bytes()


def test_exportar_un_cuaderno_en_texto_fija_el_fin_de_linea(tmp_path, monkeypatch):
    import builtins
    from test_circuits_ci14_ui import ALUMNO, TutorPanel  # noqa: F401
    abiertas = []
    real = builtins.open

    def espia(ruta, modo="r", *a, **k):
        abiertas.append((str(ruta), modo, k.get("newline")))
        return real(ruta, modo, *a, **k)
    from academic_core.ui import circuits_tutor as CT

    class Falso:
        estado = type("E", (), {"setText": lambda self, t: None})()
        cuaderno_out = type("E", (), {"setText": lambda self, t: None})()
        svc = type("S", (), {"exporta_cuaderno": lambda self, c, f: "línea 1\nlínea 2\n"})()
        _crea_cuaderno = lambda self: None  # noqa: E731
        _error = lambda self, e: None  # noqa: E731
    monkeypatch.setattr(builtins, "open", espia)
    CT.TutorPanel.exporta_a(Falso(), str(tmp_path / "c.md"), "md")
    monkeypatch.setattr(builtins, "open", real)
    md = [a for a in abiertas if a[0].endswith("c.md")]
    assert md == [(str(tmp_path / "c.md"), "w", "\n")]
    assert (tmp_path / "c.md").read_bytes() == "línea 1\nlínea 2\n".encode()


def test_guardar_la_sesion_del_laboratorio_virtual_fija_el_fin_de_linea(tmp_path, monkeypatch):
    """Regresión: `f8n-lab/1` se guardaba sin `newline` (en Windows saldría con `\\r\\n`)."""
    from pathlib import Path
    from academic_core.ui import virtual_lab as VL
    ruta = tmp_path / "sesion.json"
    monkeypatch.setattr(VL.QFileDialog, "getSaveFileName",
                        staticmethod(lambda *a, **k: (str(ruta), "")))
    mensajes = []

    class Falso:
        session = object()
        lab = type("L", (), {"save_text": lambda self, s: '{"schema":"f8n-lab/1"}\n'})()
        _render = lambda self, t: mensajes.append(t)  # noqa: E731
    llamadas = []
    original = Path.write_text
    monkeypatch.setattr(Path, "write_text",
                        lambda self, *a, **k: (llamadas.append(k), original(self, *a, **k))[1])
    VL.VirtualLabPanel._save(Falso())
    assert llamadas == [{"encoding": "utf-8", "newline": "\n"}]
    assert ruta.read_bytes() == b'{"schema":"f8n-lab/1"}\n' and mensajes
