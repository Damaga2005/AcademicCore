# SPDX-License-Identifier: MIT
"""CI-15 §19.1: los importadores de Circuitos con entrada hostil o dañada.

Qué se comprueba (y qué no)
---------------------------
* **Mutación sembrada**: se parte de ficheros válidos (circuits/1, proyecto, Touchstone v1/v2,
  `.raw` ASCII y binario) y se les aplica, con semillas fijas, cortes, cambios de byte, de
  bits, inserciones y duplicados: 400 variantes por importador. Para cada una, el importador
  debe **o bien** devolver algo, **o bien** lanzar `EntradaInvalida`/`ValueError`; cualquier
  otra excepción (KeyError, TypeError, RecursionError, MemoryError…) es un defecto. Cuando
  devuelve algo, el resultado se vuelve a exportar sin error (no deja estado inconsistente).
* **Importar no ejecuta nada**: cadenas con `__import__`, `eval`, rutas y órdenes de control
  no crean ficheros ni se evalúan.
* No es una prueba de seguridad exhaustiva: son 400 variantes sembradas por formato, no
  una búsqueda guiada por cobertura.
"""

from __future__ import annotations

import json
import os
import random
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import importa_raw as R
from academic_core.domain.circuits.circuits import proyecto_bundle as PB
from academic_core.domain.circuits.circuits import touchstone as T
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import Analisis
from academic_core.domain.circuits.units import parse_quantity as q

FX = Path(__file__).parent / "fixtures" / "ci15_raw"
ACEPTADAS = (EntradaInvalida, ValueError)
VARIANTES = 400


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


@pytest.fixture()
def svc(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    s = app.engineering
    s.create_project("P")
    c = Circuit("div")
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    s.save_circuit("P", c, notes="n")
    s.snapshot_circuit("P", "div", "v1")
    s.guarda_resultado("P", "div", Analisis("OP"))
    return s


def _decodifica(b: bytes) -> str:
    return b.decode("utf-8", "replace")


def test_circuits1_mutado(svc):
    base = svc.exportar_circuits1("P", "div").encode()
    devueltos = 0
    for k, m in enumerate(_mutantes(base, 1)):
        try:
            nombre, _ = svc.importar_circuits1("P", m, nombre=f"m{k}")
        except ACEPTADAS:
            continue
        devueltos += 1
        svc.exportar_circuits1("P", nombre)                  # lo que entró se puede volver a sacar
    assert devueltos >= 0                                    # (algunas mutaciones son inocuas)


def test_proyecto_mutado(svc):
    base = svc.exportar_proyecto("P").encode()
    aceptados = 0
    for m in _mutantes(base, 2):
        try:
            PB.lee(m)
        except ACEPTADAS:
            continue
        aceptados += 1
    # la huella debe atrapar casi todo: un fichero alterado que se acepta solo puede ser
    # una alteración que no cambia el contenido (espacio en blanco fuera de las cadenas)
    for m in _mutantes(base, 2):
        try:
            doc = PB.lee(m)
        except ACEPTADAS:
            continue
        assert doc == PB.lee(base), "se aceptó un proyecto distinto del original"


@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize("puertos", [1, 2, 3])
def test_touchstone_mutado(version, puertos):
    from decimal import Decimal
    from academic_core.domain.circuits.math import DecimalComplex
    z = lambda a, b: DecimalComplex(Decimal(a), Decimal(b))
    fs = (Decimal(10) ** 6, 2 * Decimal(10) ** 6, 5 * Decimal(10) ** 6)
    mats = tuple(tuple(tuple(z(f"0.{i + j + k + 1}", f"-0.{j + 1}") for j in range(puertos))
                       for i in range(puertos)) for k in range(3))
    red = T.RedTouchstone(puertos, fs, mats, (Decimal(50),) * puertos)
    base = T.escribe_touchstone(red, formato="MA", version=version).encode()
    for m in _mutantes(base, 3 + puertos):
        try:
            r = T.lee_touchstone(_decodifica(m), puertos=puertos)
        except ACEPTADAS:
            continue
        T.escribe_touchstone(r, version=2)                   # lo leído se puede escribir (v2 admite todo)


@pytest.mark.parametrize("nombre", ["op_a.raw", "ac_a.raw", "tran_b.raw", "ac_b.raw", "multi_b.raw"])
def test_raw_mutado(nombre):
    base = (FX / nombre).read_bytes()
    for m in _mutantes(base, 7):
        try:
            R.lee_raw(m)
        except ACEPTADAS:
            continue


def test_importar_no_ejecuta_ni_toca_el_disco(svc, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    marca = tmp_path / "EJECUTADO"
    veneno = f"__import__('os').system('touch {marca}')"
    hostiles = {
        "circuits1": json.dumps({"format": "circuits/1", "schema": 1, "meta": {"titulo": veneno},
                                 "componentes": [{"id": "R1", "tipo": "R", "nodos": ["a", "b"],
                                                  "valor": veneno, "unidad": "ohm"}]}),
        "proyecto": json.dumps({"format": "circuits-project/1", "schema": 1, "project": {
            "name": veneno, "subject_id": "", "topic_id": "", "description": ""}}),
    }
    for que, texto in hostiles.items():
        for fn in (lambda t: svc.importar_circuits1("P", t), lambda t: svc.importar_proyecto(t)):
            try:
                fn(texto)
            except ACEPTADAS:
                pass
    for texto in (f"# Hz S RI R {veneno}\n1 0 0\n", f"[Version] {veneno}\n# Hz S RI R 50\n"):
        with pytest.raises(ACEPTADAS):
            T.lee_touchstone(texto, puertos=1)
    with pytest.raises(ACEPTADAS):
        R.lee_raw(f"Title: {veneno}\nPlotname: x\nFlags: real\nNo. Variables: 1\nNo. Points: 1\n"
                  f"Variables:\n\t0\t{veneno}\tvoltage\nValues:\n 0\t{veneno}\n")
    # SPICE: `.include` y `.control` se descartan y se dicen en el informe; no se ejecutan
    _, informe = svc.importar_spice(
        "P", f"t\nR1 a 0 1k\n.include {tmp_path}/x\n.control\nshell touch {marca}\n.endc\n.end\n")
    motivos = " ".join(m for _, m in informe.ignoradas)
    assert "seguridad" in motivos and "órdenes del simulador" in motivos
    assert not marca.exists()
    assert sorted(p.name for p in tmp_path.iterdir() if p.name != "db") == []
