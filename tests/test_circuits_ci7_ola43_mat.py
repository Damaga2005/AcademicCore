# SPDX-License-Identifier: MIT
"""CI-7 ola 43 (§8.9.3, «Exportación … MAT opcional»).

Oráculo: ``scipy.io.loadmat`` (otra implementación, solo en las pruebas, D11)
lee lo que escribe ``domain/circuits/circuits/mat5.py`` y lo que exporta la gráfica; los
valores se comparan con ``float`` de los ``Decimal`` originales (MAT guarda IEEE
doble: se dice que no son los datos exactos). Además se comprueba la cabecera a
mano contra la especificación del formato (116 bytes de texto, versión 0x0100,
«IM» = little endian).
"""

from __future__ import annotations

import io
import os
import random
import struct
from decimal import Decimal as D

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

sio = pytest.importorskip("scipy.io")

from academic_core.domain.circuits.circuits import mat5


def _lee(datos: bytes) -> dict:
    # los char de MATLAB son unidades UTF-16; scipy usa por defecto el códec del sistema
    return {k: v for k, v in sio.loadmat(io.BytesIO(datos), uint16_codec="utf-16").items()
            if not k.startswith("__")}


def test_cabecera():
    c = mat5.cabecera()
    assert len(c) == 128 and c.startswith(b"MATLAB 5.0 MAT-file")
    assert struct.unpack("<H", c[124:126]) == (0x0100,) and c[126:128] == b"IM"


def test_matrices_aleatorias_contra_scipy():
    r = random.Random(43)
    for _ in range(60):
        filas, cols = r.randint(0, 9), r.randint(1, 4)
        datos = [[r.uniform(-1e6, 1e6) * 10 ** r.randint(-12, 3) for _ in range(cols)]
                 for _ in range(filas)]
        f = mat5.fichero([mat5.matriz_double("a", datos), mat5.matriz_char("t", "Vout µ — Ω")])
        leido = _lee(f)
        if filas:
            assert leido["a"].shape == (filas, cols)
            assert leido["a"].tolist() == datos
        else:
            assert leido["a"].size == 0
        assert str(leido["t"][0]) == "Vout µ — Ω"


def test_no_finitos_y_nombres():
    f = mat5.fichero([mat5.matriz_double("x", [[float("inf"), float("nan")], [-0.0, 1]])])
    a = _lee(f)["x"]
    assert a[0, 0] == float("inf") and a[0, 1] != a[0, 1] and a[1, 1] == 1
    usados = set()
    assert mat5.nombre_variable("V(out)", usados) == "V_out"
    assert mat5.nombre_variable("v_out", usados) == "v_out_2"        # MATLAB distingue, aquí no
    assert mat5.nombre_variable("3 dB", usados) == "c_3_dB"
    assert mat5.nombre_variable("", usados) == "curva"
    assert mat5.nombre_variable("ñ", usados) == "curva_2"
    largo = mat5.nombre_variable("a" * 100, usados)
    assert len(largo) == 63
    assert len(mat5.nombre_variable("a" * 100, usados)) == 63
    with pytest.raises(ValueError):
        mat5.matriz_double("1a", [[1]])
    with pytest.raises(ValueError):
        mat5.matriz_double("a", [[1, 2], [3]])


def test_la_grafica_exporta_mat(qtbot, tmp_path):
    from academic_core.ui.plot import Curva, Ejes, PlotWidget
    g = PlotWidget()
    qtbot.addWidget(g)
    c1 = Curva("V(out)", tuple((D(k) / 1000, D("0.1") * k) for k in range(50)))
    c2 = Curva("V(out)", ((D("1e-3"), D("1.00000000000000000001")),), eje="der")
    c3 = Curva("vacía", ())
    g.fijar(Ejes(etiqueta_x="t", unidad_x="s", etiqueta_izq="v", unidad_izq="V"), (c1, c2, c3))
    ruta = tmp_path / "g.mat"
    g.exportar(ruta)
    m = _lee(ruta.read_bytes())
    assert str(m["eje_x"][0]) == "t (s)" and str(m["eje_izq"][0]) == "v (V)"
    assert m["eje_der"].size == 0
    assert m["V_out"].tolist() == [[float(x), float(y)] for x, y in c1.puntos]
    assert str(m["V_out_nombre"][0]) == "V(out)" and str(m["V_out_eje"][0]) == "izq"
    assert m["V_out_2"].tolist() == [[0.001, 1.0]]                   # doble: se pierde la cifra 21
    assert str(m["V_out_2_eje"][0]) == "der"
    assert m["vac_a"].size == 0 and str(m["vac_a_nombre"][0]) == "vacía"
    acciones = [a.text() for a in g.menu_exportar().actions()]
    assert "Exportar MAT (MATLAB/Octave)…" in acciones


def test_nombre_que_choca_con_un_companero(qtbot):
    from academic_core.ui.plot import Curva, Ejes, PlotWidget
    g = PlotWidget()
    qtbot.addWidget(g)
    g.fijar(Ejes(), (Curva("a_nombre", ((D(1), D(2)),)), Curva("a", ((D(3), D(4)),)),
                     Curva("eje_x", ((D(5), D(6)),))))
    m = _lee(g.a_mat())
    datos = {str(m[k + "_nombre"][0]): m[k].tolist() for k in m
             if k + "_nombre" in m}
    assert datos == {"a_nombre": [[1.0, 2.0]], "a": [[3.0, 4.0]], "eje_x": [[5.0, 6.0]]}
    assert m["eje_x"].size == 0                                      # el rótulo (vacío) no se pisa


def test_texto_vacio_es_0x0_en_los_bytes():
    # dimensiones: tras la cabecera del miMATRIX (8) y las banderas (16) va el
    # elemento de dimensiones: tipo, largo y las dos int32
    b = mat5.matriz_char("t", "")
    assert struct.unpack("<IIii", b[24:40]) == (mat5.MI_INT32, 8, 0, 0)
    b = mat5.matriz_char("t", "µΩ")
    assert struct.unpack("<IIii", b[24:40]) == (mat5.MI_INT32, 8, 1, 2)
    b = mat5.matriz_char("t", "a😀")                 # fuera del plano básico: 2 unidades
    assert struct.unpack("<IIii", b[24:40]) == (mat5.MI_INT32, 8, 1, 3)


def test_octave_lee_la_exportacion(qtbot, tmp_path):
    """Segundo lector independiente: GNU Octave (si está instalado)."""
    import shutil
    import subprocess
    if shutil.which("octave-cli") is None:
        pytest.skip("GNU Octave no está instalado")
    from academic_core.ui.plot import Curva, Ejes, PlotWidget
    g = PlotWidget()
    qtbot.addWidget(g)
    g.fijar(Ejes(etiqueta_x="f", unidad_x="Hz"),
            (Curva("|H| µΩ", ((D(1), D("0.5")), (D(10), D("-2.25")), (D(100), D("1e-30")))),))
    ruta = tmp_path / "g.mat"
    g.exportar(ruta)
    guion = (f"s = load('{ruta}'); disp(size(s.H)); printf('%.17g\\n', s.H);"
             "printf('%s\\n', s.eje_x); printf('%s\\n', s.H_nombre); disp(fieldnames(s)');")
    r = subprocess.run(["octave-cli", "--no-gui", "--quiet", "--eval", guion],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    lineas = r.stdout.split()
    assert lineas[:2] == ["3", "2"]
    assert [float(v) for v in lineas[2:8]] == [1, 10, 100, 0.5, -2.25, 1e-30]
    assert "f (Hz)" in r.stdout and "|H| µΩ" in r.stdout          # sin cortar (con miUTF8 se cortaba)
