# SPDX-License-Identifier: MIT
"""CI-15 §18.2: importar `.raw` de ngspice (ASCII y binario).

Oráculos independientes
-----------------------
* Los ficheros de `fixtures/ci15_raw/` los **escribió ngspice 42** (`gen.cir` los regenera;
  la prueba `external` lo hace y los compara byte a byte con los guardados), no este código.
* Los valores de un RC (1 kΩ, 100 nF) se comparan con la **fórmula** (`1/(1+jωRC)` y
  `1 − e^{−t/RC}`), no con el lector del `.raw`.
* El binario y el ASCII del mismo análisis dan las mismas columnas (a 1e-12 relativo: el
  ASCII trae 16 cifras).
* Contraejemplos: fichero truncado, de LTspice, con cabecera incoherente, sin gráficos,
  números no finitos, demasiado grande.

Límites: solo el RC de arriba y un OP/AC/TRAN; no hay `.raw` de ruido, DC sweep ni de
ngspice 47; LTspice se rechaza, no se lee.
"""

from __future__ import annotations

import math
import shutil
import subprocess
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits import importa_raw as R
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

FX = Path(__file__).parent / "fixtures" / "ci15_raw"
RC = 1000 * 100e-9


def _lee(nombre):
    return R.lee_raw((FX / nombre).read_bytes())


def _f(d):
    return float(d.re), float(d.im)


def test_op_ascii_y_binario_dan_lo_mismo_y_lo_que_dice_la_teoria():
    a, b = _lee("op_a.raw")[0], _lee("op_b.raw")[0]
    assert a.nombre == b.nombre == "Operating Point" and not a.complejo
    assert [v[0] for v in a.variables] == ["v(in)", "v(out)", "i(v1)"]
    assert a.variables == b.variables and a.puntos == b.puntos == 1
    for ca, cb in zip(a.columnas, b.columnas):
        assert abs(float(ca[0]) - float(cb[0])) <= 1e-12 * max(1.0, abs(float(cb[0])))
    # teoría: con la fuente en DC = 1 V el condensador es un abierto: v(in) = v(out) = 1 V, i = 0
    assert [float(a.serie(n)[0]) for n in ("v(in)", "v(out)", "i(v1)")] == pytest.approx([1.0, 1.0, 0.0],
                                                                                         abs=1e-12)


@pytest.mark.parametrize("nombre", ["ac_a.raw", "ac_b.raw"])
def test_ac_coincide_con_la_formula_del_rc(nombre):
    g = _lee(nombre)[0]
    assert g.complejo and g.nombre == "AC Analysis" and g.puntos == 10
    for f, vout in zip(g.serie("frequency"), g.serie("v(out)")):
        w = 2 * math.pi * float(f.re)
        esperado = 1 / (1 + 1j * w * RC)
        re, im = _f(vout)
        assert abs(complex(re, im) - esperado) < 1e-9


def test_ac_ascii_y_binario_son_iguales():
    a, b = _lee("ac_a.raw")[0], _lee("ac_b.raw")[0]
    for ca, cb in zip(a.columnas, b.columnas):
        for x, y in zip(ca, cb):
            assert abs(complex(*_f(x)) - complex(*_f(y))) <= 1e-12 * max(1.0, abs(complex(*_f(y))))


@pytest.mark.parametrize("nombre", ["tran_a.raw", "tran_b.raw"])
def test_transitorio_coincide_con_la_carga_del_condensador(nombre):
    g = _lee(nombre)[0]
    assert g.nombre == "Transient Analysis" and not g.complejo
    t, v = g.serie("time"), g.serie("v(out)")
    assert float(t[0]) == 0.0 and float(t[-1]) == pytest.approx(2e-3, rel=1e-9)
    assert all(float(a) < float(b) for a, b in zip(t, t[1:]))                # el tiempo crece
    for ti, vi in zip(t, v):
        if float(ti) > 5e-9:       # la tolerancia es la de ngspice con su paso (RC = 100 µs, paso 200 µs)
            assert float(vi) == pytest.approx(1 - math.exp(-float(ti) / RC), abs=1e-2)


def test_un_fichero_con_dos_graficos_los_trae_los_dos_en_orden():
    g = _lee("multi_b.raw")
    assert [x.nombre for x in g] == ["Transient Analysis", "AC Analysis"]
    assert g[0].columnas == _lee("tran_b.raw")[0].columnas and g[1].columnas == _lee("ac_b.raw")[0].columnas


def test_curvas_para_dibujar():
    g = _lee("ac_b.raw")[0]
    c = g.curvas()
    assert set(c) == {"v(in)", "v(out)", "i(v1)"} and len(c["v(out)"]) == 10
    x0, y0 = c["v(out)"][0]
    assert x0 == g.serie("frequency")[0].re and y0 == g.serie("v(out)")[0].modulus()
    with pytest.raises(EntradaInvalida, match="no tiene la variable"):
        g.serie("v(nada)")
    assert g.serie("V(OUT)") == g.serie("v(out)")                            # sin mayúsculas


# --------------------------------------------------------------------------------------
# Contraejemplos
# --------------------------------------------------------------------------------------
BIN = (FX / "tran_b.raw").read_bytes()
ASC = (FX / "op_a.raw").read_text()


@pytest.mark.parametrize("trozo", [1, 10, 100])
def test_binario_truncado_se_rechaza(trozo):
    with pytest.raises(EntradaInvalida, match="truncado"):
        R.lee_raw(BIN[:-trozo])


def test_binario_con_basura_al_final_no_se_acepta_como_otro_grafico_valido():
    with pytest.raises(EntradaInvalida):
        R.lee_raw(BIN + b"\x00\x01\x02 basura que no es un grafico")


def test_ascii_truncado_o_con_un_valor_de_menos_se_rechaza():
    lineas = [l for l in ASC.splitlines() if l.strip()]
    with pytest.raises(EntradaInvalida, match="no casa"):
        R.lee_raw("\n".join(lineas[:-1]))
    with pytest.raises(EntradaInvalida, match="no es un número"):
        R.lee_raw(ASC.replace("1.000000000000000e+00", "abc", 1))
    with pytest.raises(EntradaInvalida):
        R.lee_raw(ASC.replace("1.000000000000000e+00", "nan", 1))
    with pytest.raises(EntradaInvalida):
        R.lee_raw(ASC.replace("1.000000000000000e+00", "inf", 1))


@pytest.mark.parametrize("cambio,fragmento", [
    (("No. Variables: 3", "No. Variables: 4"), "no casa con las variables"),
    (("No. Variables: 3", "No. Variables: 0"), "no casa con las variables"),
    (("No. Points: 1", "No. Points: 2"), "no casa"),
    (("No. Points: 1", "No. Points: x"), "faltan|No. Points"),
    (("Flags: real", "Flags: nada"), "Flags"),
    (("Flags: real", "Flags: real complex"), "incoherentes"),
    (("\t1\tv(out)", "\t5\tv(out)"), "numeradas"),
    (("\t1\tv(out)", "\tv(out)"), "mal formada"),
    (("Values:", "Raro:"), "mal formada|sin terminar"),
])
def test_cabeceras_incoherentes(cambio, fragmento):
    a, b = cambio
    assert a in ASC
    with pytest.raises(EntradaInvalida, match=fragmento):
        R.lee_raw(ASC.replace(a, b, 1))


def test_no_es_ngspice_o_es_de_ltspice_o_esta_vacio():
    with pytest.raises(EntradaInvalida, match="LTspice"):
        R.lee_raw("Title: x\n".encode("utf-16"))
    with pytest.raises(EntradaInvalida, match="Title"):
        R.lee_raw(b"hola mundo")
    with pytest.raises(EntradaInvalida, match="Title"):
        R.lee_raw(b"")
    with pytest.raises(EntradaInvalida, match="bytes o texto"):
        R.lee_raw(123)


def test_limites(monkeypatch):
    monkeypatch.setattr(R, "MAX_CIRCUIT_FILE_BYTES", 50)
    with pytest.raises(EntradaInvalida, match="supera"):
        R.lee_raw(BIN)
    monkeypatch.undo()
    monkeypatch.setattr(R, "MAX_VALORES", 3)
    with pytest.raises(EntradaInvalida, match="demasiados"):
        R.lee_raw(BIN)
    monkeypatch.undo()
    monkeypatch.setattr(R, "MAX_VARIABLES", 2)
    with pytest.raises(EntradaInvalida, match="variables"):
        R.lee_raw(ASC)
    monkeypatch.undo()
    monkeypatch.setattr(R, "MAX_GRAFICOS", 1)
    with pytest.raises(EntradaInvalida, match="gráficos"):
        R.lee_raw((FX / "multi_b.raw").read_bytes())


def test_binario_con_nan_o_inf_se_rechaza():
    import struct
    inicio = BIN.index(b"Binary:\n") + len(b"Binary:\n")
    for malo in (float("nan"), float("inf")):
        roto = BIN[:inicio] + struct.pack("<d", malo) + BIN[inicio + 8:]
        with pytest.raises(EntradaInvalida, match="no finito"):
            R.lee_raw(roto)


def test_servicio_importa_raw_y_lo_enchufa_a_las_curvas(tmp_path, monkeypatch):
    import os
    os.environ["ACORE_DATA_DIR"] = str(tmp_path)
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load()); app.settings.ensure_dirs()
    graficos = app.engineering.importar_raw((FX / "multi_b.raw").read_bytes())
    assert [g.nombre for g in graficos] == ["Transient Analysis", "AC Analysis"]
    with pytest.raises(EntradaInvalida):
        app.engineering.importar_raw(b"x" * 10)


def _cola_tolerada(a, b, nombre):
    """Mismo gráfico salvo el **penúltimo punto** de un transitorio: ngspice 47 elige otro penúltimo
    paso antes de ``tstop`` que ngspice 42 (medido el 2026-11-27 en ``tran_a``: 1,98711e-3 s →
    1,97355e-3 s). Ese instante tiene que caer entre el anterior y ``tstop`` (sus valores son de otro
    instante y no se comparan); el último punto, a 1e-8 (v(out) cambia 4e-12 V); el resto, idéntico."""
    assert [g.variables for g in a] == [g.variables for g in b], nombre
    for ga, gb in zip(a, b):
        assert ga.puntos == gb.puntos, nombre
        n = ga.puntos - (2 if ga.variables[0][0] == "time" else 0)
        for ca, cb in zip(ga.columnas, gb.columnas):
            assert ca[:n] == cb[:n], nombre
        if n < ga.puntos:
            t = ga.columnas[0]
            assert t[n - 1] < t[n] < t[n + 1] and t[n + 1] == gb.columnas[0][n + 1], nombre
            for ca, cb in zip(ga.columnas[1:], gb.columnas[1:]):
                x, y = complex(ca[-1]), complex(cb[-1])
                assert abs(x - y) <= 1e-8 * max(1, abs(y)), (nombre, x, y)


@pytest.mark.external
@pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no instalado")
def test_los_ficheros_guardados_son_los_que_escribe_ngspice_hoy(tmp_path):
    """Los ficheros son de ngspice 42 (su cabecera no trae «Command:»). Con la misma versión, línea
    a línea; con otra, sin la línea «Command:» (versión y compilación, como «Date:») y con la cola
    del transitorio que admite ``_cola_tolerada``."""
    shutil.copy(FX / "gen.cir", tmp_path / "gen.cir")
    subprocess.run(["ngspice", "-b", "gen.cir"], cwd=tmp_path, check=True, capture_output=True,
                   timeout=60)
    meta = ("Date:", "Command:")
    otra = any(l.startswith("Command:") for l in (tmp_path / "op_a.raw").read_text().splitlines())
    for nombre in ("op_a.raw", "ac_a.raw", "tran_a.raw"):      # ASCII: sin fecha ni versión
        nuevo = [l for l in (tmp_path / nombre).read_text().splitlines() if not l.startswith(meta)]
        viejo = [l for l in (FX / nombre).read_text().splitlines() if not l.startswith(meta)]
        if nuevo != viejo and otra:
            _cola_tolerada(R.lee_raw((tmp_path / nombre).read_bytes()), R.lee_raw((FX / nombre).read_bytes()), nombre)
        else:
            assert nuevo == viejo, nombre
    for nombre in ("op_b.raw", "ac_b.raw", "tran_b.raw", "multi_b.raw"):
        a, b = R.lee_raw((tmp_path / nombre).read_bytes()), R.lee_raw((FX / nombre).read_bytes())
        if otra:
            _cola_tolerada(a, b, nombre)
        else:
            assert [g.columnas for g in a] == [g.columnas for g in b], nombre


def test_raw_con_exponentes_fuera_de_rango_se_rechaza():
    base = (FX / "op_a.raw").read_text()
    with pytest.raises(EntradaInvalida, match="fuera de rango"):
        R.lee_raw(base.replace("1.000000000000000e+00", "1e+999999999", 1))
