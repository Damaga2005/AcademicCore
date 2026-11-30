# SPDX-License-Identifier: MIT
"""CI-15 §18.2 (2026-11-28): `.raw` de LTspice en el producto (`importa_raw.lee_raw`).

Dos bloques:

* **Sin red** (siempre): ficheros escritos aquí con el formato de LTspice (cabecera UTF-16LE;
  `real` = primera variable `float64` y las demás `float32`; `double` = todas `float64`;
  `complex` = todas `complex128`; el signo del tiempo es una marca). Prueban la lógica del lector
  con las **mismas** suposiciones de formato con que se escribió: no son evidencia independiente.
* **`external`**: nueve `.raw` binarios escritos por **LTspice real**, del corpus de pruebas de
  spicelib (GPL-3.0: no se copian al repositorio; se descargan fijados por sha256, o se leen de
  ``ACORE_LTSPICE_RAW_DIR``). Oráculos independientes del lector: la **física** de cada circuito
  (RC en transitorio, RC en AC, linealidad de la escalera resistiva, el diodo con la temperatura)
  y, para el transitorio con `.step`, las medidas `.meas` de un `.log` de LTspice de **otra**
  ejecución del mismo esquema (por eso con tolerancia de 2e-3, no de redondeo).
"""

from __future__ import annotations

import hashlib
import math
import os
import struct
import urllib.parse
import urllib.request
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits import importa_raw as R
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.math import DecimalComplex


# -- escritor de prueba (formato de LTspice) -----------------------------------------------------

def _cab(plot: str, flags: str, variables, puntos: int) -> str:
    lineas = [f"Title: * prueba", "Date: hoy", f"Plotname: {plot}", f"Flags: {flags}",
              f"No. Variables: {len(variables)}", f"No. Points: {puntos:>12}",
              "Offset:    0.0000000000000000e+00", "Command: Linear Technology Corporation LTspice",
              "Variables:"]
    lineas += [f"\t{k}\t{n}\t{t}" for k, (n, t) in enumerate(variables)]
    return "\n".join(lineas) + "\n"


def escribe(plot, flags, variables, filas, sobra=b"", bom=False) -> bytes:
    """``filas``: lista de tuplas (una por punto). Empaqueta como LTspice."""
    fl = flags.split()
    cuerpo = b""
    for fila in filas:
        for k, v in enumerate(fila):
            if "complex" in fl:
                cuerpo += struct.pack("<dd", v.real, v.imag)
            elif "double" in fl or k == 0:
                cuerpo += struct.pack("<d", v)
            else:
                cuerpo += struct.pack("<f", v)
    cab = (_cab(plot, flags, variables, len(filas)) + "Binary:\n").encode("utf-16-le")
    return (b"\xff\xfe" if bom else b"") + cab + cuerpo + sobra


TRAN_VARS = (("time", "time"), ("V(out)", "voltage"), ("I(R1)", "device_current"))


def test_transitorio_real_con_signo_del_tiempo_y_float32_corto():
    filas = [(0.0, 0.0, 1e-3), (-1e-4, 0.1, 9e-4), (2e-4, 0.25, 7.5e-4)]
    (g,) = R.lee_raw(escribe("Transient Analysis", "real forward", TRAN_VARS, filas))
    assert g.origen == "ltspice" and not g.complejo and g.puntos == 3
    assert g.serie("time") == (Decimal("0.0"), Decimal("0.0001"), Decimal("0.0002"))
    assert g.serie("V(out)") == (Decimal("0"), Decimal("0.1"), Decimal("0.25"))     # float32 más corto
    assert g.serie("I(R1)")[1] == Decimal("0.0009")
    assert struct.pack("<f", float(g.serie("I(R1)")[2])) == struct.pack("<f", 7.5e-4)


def test_double_y_complejo():
    (g,) = R.lee_raw(escribe("Transient Analysis", "real forward double", TRAN_VARS,
                             [(0.0, 1 / 3, 2 / 3)]))
    assert g.serie("V(out)")[0] == Decimal(repr(1 / 3))                              # float64 entero
    ac = (("frequency", "frequency"), ("V(out)", "voltage"))
    (g,) = R.lee_raw(escribe("AC Analysis", "complex forward log", ac, [(1 + 0j, 0.5 - 0.5j), (10 + 0j, 0.1j)]))
    assert g.complejo and g.serie("V(out)")[0] == DecimalComplex(Decimal("0.5"), Decimal("-0.5"))


def test_stepped_transitorio_y_punto_de_trabajo():
    filas = [(0.0, 0, 0), (1e-3, 1, 0), (0.0, 0, 0), (1e-3, 2, 0), (2e-3, 3, 0)]
    g = R.lee_raw(escribe("Transient Analysis", "real forward stepped", TRAN_VARS, filas))
    assert [x.puntos for x in g] == [2, 3] and g[1].nombre == "Transient Analysis (paso 2)"
    op = (("vin", "voltage"), ("V(a)", "voltage"))
    g = R.lee_raw(escribe("Operating Point", "real stepped", op, [(1.0, 0.5), (2.0, 1.0), (3.0, 1.5)]))
    assert [x.puntos for x in g] == [1, 1, 1]


def test_registro_de_mas_se_ignora_con_aviso_y_el_truncado_falla():
    filas = [(0.0, 1, 2), (1e-3, 3, 4)]
    extra = struct.pack("<dff", 0.0, 0.0, 0.0)
    (g,) = R.lee_raw(escribe("Transient Analysis", "real forward", TRAN_VARS, filas, sobra=extra))
    assert g.puntos == 2 and "1 punto(s) más" in g.avisos[0]
    b = escribe("Transient Analysis", "real forward", TRAN_VARS, filas)
    with pytest.raises(EntradaInvalida, match="truncado"):
        R.lee_raw(b[:-4])
    with pytest.raises(EntradaInvalida, match="sobra"):
        R.lee_raw(b + b"\x00\x00\x00")


def test_bom_y_contraejemplos_de_cabecera():
    filas = [(0.0, 1, 2)]
    assert R.lee_raw(escribe("Transient Analysis", "real forward", TRAN_VARS, filas, bom=True))[0].puntos == 1
    b = escribe("Transient Analysis", "real forward", TRAN_VARS, filas)
    for viejo, nuevo, frag in (("real forward", "real complex", "Flags"), ("real forward", "forward", "Flags"),
                               ("real forward", "real fastaccess", "fastaccess"),
                               ("No. Variables: 3", "No. Variables: 4", "No. Variables"),
                               ("\t1\tV(out)", "\t7\tV(out)", "variable")):
        mal = b.replace(viejo.encode("utf-16-le"), nuevo.encode("utf-16-le"), 1)
        with pytest.raises(EntradaInvalida, match=frag):
            R.lee_raw(mal)
    with pytest.raises(EntradaInvalida, match="big-endian"):
        R.lee_raw(b"\xfe\xff" + "Title: x\n".encode("utf-16-be"))
    with pytest.raises(EntradaInvalida, match="Binary"):
        R.lee_raw("Title: x\n".encode("utf-16-le"))
    with pytest.raises(EntradaInvalida, match="finito"):
        R.lee_raw(escribe("Transient Analysis", "real forward", TRAN_VARS, [(0.0, float("nan"), 1)]))


def test_ascii_utf16():
    cab = _cab("Transient Analysis", "real forward", TRAN_VARS, 2) + "Values:\n"
    vals = "0\t0.000000000000000e+000\n\t1.0e+00\n\t2.0e-03\n1\t-1.0e-03\n\t2.0e+00\n\t1.0e-03\n"
    (g,) = R.lee_raw((cab + vals).encode("utf-16-le"))
    assert g.serie("time")[1] == Decimal("1.0e-03") and g.serie("V(out)")[1] == Decimal("2.0e+00")


def test_ngspice_sigue_igual():
    """El lector de ngspice no cambia: la detección de LTspice es solo por la cabecera UTF-16."""
    from tests.test_circuits_ci15_raw import ASC
    assert R.lee_raw(ASC)[0].origen == "ngspice"


# -- LTspice real (corpus de spicelib) -----------------------------------------------------------

BASE = "https://raw.githubusercontent.com/nunobrum/spicelib/main/examples/testfiles/"
SHA = {
    "AC - STEP.raw": "917816d5cb866c74f4e10ad6fd3c6d4e3208c0d526725248256191fc393735e2",
    "AC.raw": "2fe3814d0dd3d9fa0f38b82a3f588ffd1ca5ae24756f54e780fd35db11c7dec6",
    "DC op point - STEP.raw": "0f4565875d94ccccc8ec88cfe3660cb5c7f8e8de20a3ce2a79c0ff52af07392b",
    "DC sweep.raw": "5edfef5c38ba8ede2c268f7f595332d96ed60c977d920274f27736e6373600c7",
    "Noise.raw": "a86bbff17a50f700b6f37ad6fcc20b272b8a1786288b580924751db7f8ee1ece",
    "PI_Filter.raw": "21bf1f87f6c9216e5308365c80ceca045baf2c91b4d06a76ac1f4007b79af835",
    "TRAN - STEP.raw": "fa4d2e330d78bd23acca80b34ec533ce446f1594e1a651defe2a5c191e5a91ca",
    "TRAN.raw": "ae3a22bf4606c3c1e507457bc430b6178aa4a983957e6ecd1b67a2cb1919cfe7",
    "testfile.raw": "4e5f95f7c2d59d895e2493ec597a186629d8c9504c6961f0a2aefa9c12a0cc68",
}


def _real(nombre: str) -> bytes:
    d = os.environ.get("ACORE_LTSPICE_RAW_DIR")
    if d and (Path(d) / nombre).exists():
        datos = (Path(d) / nombre).read_bytes()
    else:
        try:
            with urllib.request.urlopen(BASE + urllib.parse.quote(nombre), timeout=30) as r:
                datos = r.read()
        except OSError as e:
            pytest.skip(f"sin acceso al corpus de spicelib: {e}")
    assert hashlib.sha256(datos).hexdigest() == SHA[nombre], f"{nombre} ya no es el fichero contrastado"
    return datos


def _f(x) -> float:
    return float(x.re) if isinstance(x, DecimalComplex) else float(x)


def _c(x) -> complex:
    return complex(float(x.re), float(x.im))


@pytest.mark.external
def test_real_todos_se_leen():
    pasos = {}
    for n in SHA:
        g = R.lee_raw(_real(n))
        assert all(x.origen == "ltspice" for x in g)
        pasos[n] = [x.puntos for x in g]
    assert pasos["TRAN.raw"] == [23] and pasos["AC.raw"] == [51] and pasos["Noise.raw"] == [334]
    assert pasos["PI_Filter.raw"] == [481] and pasos["AC - STEP.raw"] == [101, 101]
    assert pasos["TRAN - STEP.raw"] == [45, 48, 13, 14] and len(pasos["testfile.raw"]) == 8
    assert pasos["DC op point - STEP.raw"] == [1] * 10


@pytest.mark.external
def test_real_transitorio_rc_contra_la_exponencial():
    """Vin = PWL(0 0 10n 1), R = 1k, C = 1µ: V(out) = 1 − e^{−(t−5 ns)/1 ms} (la rampa de 10 ns,
    por su punto medio). LTspice guarda V(out) en float32 y con su tolerancia: 1e-4 absoluto."""
    (g,) = R.lee_raw(_real("TRAN.raw"))
    t = [_f(x) for x in g.serie("time")]
    assert t == sorted(t) and t[0] == 0 and abs(t[-1] - 5e-3) < 1e-12
    for ti, v in zip(t, g.serie("V(out)")):
        assert abs(_f(v) - (1 - math.exp(-max(ti - 5e-9, 0) / 1e-3))) < 1e-4, ti
    for ti, i_r, v in zip(t, g.serie("I(R1)"), g.serie("V(out)")):
        if ti > 1e-8:
            assert abs(_f(i_r) - (1 - _f(v)) / 1000) < 1e-7          # ley de Ohm en R1


@pytest.mark.external
def test_real_ac_rc_contra_h_de_jw():
    """R = 100 Ω, C = 10 µF: H = 1/(1 + jωRC). LTspice en AC es exacto a precisión doble."""
    (g,) = R.lee_raw(_real("AC.raw"))
    for f, vo in zip(g.serie("frequency"), g.serie("V(out)")):
        w = 2 * math.pi * _f(f)
        assert abs(_c(vo) - 1 / (1 + 1j * w * 100 * 10e-6)) < 1e-12
    fs = [_f(x) for x in g.serie("frequency")]
    assert abs(fs[0] - 1) < 1e-12 and abs(fs[-1] - 1e5) < 1e-6
    razones = {round(b / a, 9) for a, b in zip(fs, fs[1:])}
    assert len(razones) == 1                                       # 10 por década exactos


@pytest.mark.external
def test_real_ac_con_step():
    """R1 ∈ {1k, 10k}, C = 159,1549 µF: polo en 1/(2πR1C) = 1 Hz y 0,1 Hz."""
    g = R.lee_raw(_real("AC - STEP.raw"))
    for paso, r in zip(g, (1e3, 1e4)):
        for f, vo in zip(paso.serie("frequency"), paso.serie("V(out)")):
            h = 1 / (1 + 1j * 2 * math.pi * _f(f) * r * 159.1549e-6)
            assert abs(_c(vo) - h) < 1e-9


@pytest.mark.external
def test_real_transitorio_con_step_contra_la_fisica_y_el_log():
    """Pasos (Vin, R1) = (1, 1k), (10, 1k), (1, 10k), (10, 10k), C = 1 µF. V(out) a t = 1…5 ms
    contra Vin·(1 − e^{−t/RC}) (5e-3 relativo: LTspice muestrea poco, 13 puntos en el paso 3, y se
    interpola linealmente) y contra las medidas del `.log` de otra ejecución (5e-3 relativo)."""
    log = {1: (0.632016, 0.864411, 0.950097, 0.981639, 0.993262),
           2: (6.31901, 8.64432, 9.50098, 9.81665, 9.93262),
           3: (0.094948, 0.180818, 0.258697, 0.329238, 0.393469),
           4: (0.950013, 1.81244, 2.58607, 3.28877, 3.93469)}
    g = R.lee_raw(_real("TRAN - STEP.raw"))
    for k, (paso, (vin, r)) in enumerate(zip(g, ((1, 1e3), (10, 1e3), (1, 1e4), (10, 1e4))), start=1):
        t = [_f(x) for x in paso.serie("time")]
        v = [_f(x) for x in paso.serie("V(out)")]
        for j, tm in enumerate((1e-3, 2e-3, 3e-3, 4e-3, 5e-3)):
            i = next(n for n in range(1, len(t)) if t[n] >= tm - 1e-15)
            vi = v[i - 1] + (v[i] - v[i - 1]) * (tm - t[i - 1]) / (t[i] - t[i - 1])
            fis = vin * (1 - math.exp(-tm / (r * 1e-6)))
            assert abs(vi - fis) <= 5e-3 * fis, (k, tm, vi, fis)
            assert abs(vi - log[k][j]) <= 5e-3 * log[k][j], (k, tm, vi, log[k][j])


@pytest.mark.external
def test_real_punto_de_trabajo_con_step_es_lineal():
    """Escalera resistiva con Vin = 1…10 V: en una red lineal cada tensión es proporcional a Vin
    (invariante; no se conoce la topología exacta, se comprueba la proporcionalidad)."""
    g = R.lee_raw(_real("DC op point - STEP.raw"))
    vin = [_f(x.serie("vin")[0]) for x in g]
    assert vin == [float(k) for k in range(1, 11)]
    for var in ("V(in)", "V(b1)", "V(b4)", "V(out)", "I(R1)"):
        k0 = _f(g[0].serie(var)[0]) / vin[0]
        for paso, vi in zip(g, vin):
            assert abs(_f(paso.serie(var)[0]) - k0 * vi) <= 1e-6 * max(1.0, abs(k0 * vi))


@pytest.mark.external
def test_real_barrido_dc_con_step_registro_de_mas_y_paso_incompleto():
    """`.dc Vin 1 10 9` con `.step temp 0 100 50`: 3 pasos de 2 puntos = 6 registros. LTspice
    declara 5 y deja un 6.º todo ceros; el primer paso sale con un solo punto. Se lee tal cual, con
    aviso, sin inventar el punto que falta. La tensión del diodo baja al subir la temperatura."""
    g = R.lee_raw(_real("DC sweep.raw"))
    assert [x.puntos for x in g] == [1, 2, 2] and "más de los 5 declarados" in g[0].avisos[0]
    v1 = [_f(x.serie("V(out)")[0]) for x in g]
    assert v1[0] > v1[1] > v1[2] > 0


@pytest.mark.external
def test_real_ruido_y_filtro_pi():
    (n,) = R.lee_raw(_real("Noise.raw"))
    assert all(_f(x) > 0 for x in n.serie("V(onoise)")) and n.nombre.startswith("Noise Spectral Density")
    (p,) = R.lee_raw(_real("PI_Filter.raw"))
    fs = [_f(x) for x in p.serie("frequency")]
    assert fs == sorted(fs) and p.complejo and len(p.variables) == 10
    # sin el esquema del filtro PI no se comprueba ninguna relación entre corrientes (no se inventa
    # la topología): solo el eje de frecuencias, logarítmico con razón constante
    razones = [fs[k + 1] / fs[k] for k in range(len(fs) - 1)]
    assert max(razones) - min(razones) < 1e-9
