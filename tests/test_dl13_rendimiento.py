# SPDX-License-Identifier: MIT
"""DL-13 §16.3: los objetivos de rendimiento del laboratorio digital, medidos.

`perf`: los umbrales son los del spec y **no se relajan** para que salga en verde. Lo que se
mide es la máquina donde se ejecuta (offscreen), **no** el «portátil medio» del spec; cada
prueba imprime su cifra (``pytest -s``). Los objetivos que hoy **no se alcanzan** están
marcados ``xfail(strict=True)`` con la cifra medida: si un día se alcanzan, la prueba falla
(XPASS) y obliga a actualizar ``DIGITAL_DL13_MATRIX.md``.

| Fila | Operación (§16.3) | Objetivo | Qué se mide |
|---|---|---|---|
| R1 | Tabla de verdad de 16 variables | < 1 s | `truth_table` de una suma de 20 productos de 5 literales |
| R2 | Quine-McCluskey de 8 variables | < 1 s | `quine_mccluskey` de una función al azar (40 % unos, 10 % X), en un proceso aparte con tiempo máximo |
| R3 | Simulación de 100 000 eventos | < 2 s | `Simulador.ejecutar` de una cadena de 100 buffers con 1 000 cambios en la entrada |
| R4 | Lienzo con 5 000 elementos, desplazando | ≥ 30 fps | 60 desplazamientos con `repaint` a zoom 1 y con todo a la vista |
| R5 | Reconocimiento de imagen (local) | < 10 s | `leer_imagen` de una tabla y un mapa de Karnaugh dibujados (Tesseract) |
| R6 | Carga de un diseño de 5 000 elementos | < 1 s | `DigitalDesign.from_json` + `set_design` del lienzo |
"""

from __future__ import annotations

import multiprocessing as mp
import os
import random
import time
from decimal import Decimal

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytestmark = pytest.mark.perf


def _mejor(fun, repeticiones: int = 3) -> float:
    """El mejor de ``repeticiones`` (el ruido de la máquina solo suma)."""
    mejor = float("inf")
    for _ in range(repeticiones):
        t0 = time.perf_counter()
        fun()
        mejor = min(mejor, time.perf_counter() - t0)
    return mejor


# --------------------------------------------------------------------------------------- R1
def test_r1_tabla_de_16_variables():
    from academic_core.domain.digital.boolean import parse_expr
    from academic_core.domain.digital.boolean.truth import truth_table
    nombres = [f"x{i}" for i in range(16)]
    rnd = random.Random(1)
    productos = ["*".join(v + ("'" if rnd.random() < 0.5 else "") for v in rnd.sample(nombres, 5))
                 for _ in range(20)]
    e = parse_expr(" + ".join(productos))
    t = _mejor(lambda: truth_table(e, nombres))
    print(f"\nR1 tabla de 16 variables: {t * 1000:.1f} ms")
    assert truth_table(e, nombres).size == 1 << 16
    assert t < 1.0


# --------------------------------------------------------------------------------------- R2
def _qm(n: int, cola) -> None:
    from academic_core.domain.digital.boolean.qm import quine_mccluskey
    rr = random.Random(n)
    unos = [i for i in range(1 << n) if rr.random() < 0.4]
    indif = [i for i in range(1 << n) if i not in unos and rr.random() < 0.1]
    t0 = time.perf_counter()
    r = quine_mccluskey(n, unos, indif)
    cola.put((time.perf_counter() - t0, r.certificado))


@pytest.mark.xfail(strict=True, reason="DL-13: medido 125 s y sin certificar (el método de "
                   "Petrick llega a su tope; la absorción es cuadrática). Objetivo < 1 s")
def test_r2_quine_mccluskey_de_8_variables():
    ctx = mp.get_context("spawn")
    cola = ctx.Queue()
    p = ctx.Process(target=_qm, args=(8, cola))
    p.start()
    p.join(10)                                   # 10× el objetivo: no se espera más
    if p.is_alive():
        p.kill()
        p.join()
        print("\nR2 QM de 8 variables: más de 10 s (cortado)")
        pytest.fail("más de 10 s")
    t, certificado = cola.get(timeout=5)
    print(f"\nR2 QM de 8 variables: {t:.2f} s, certificado={certificado}")
    assert certificado and t < 1.0


# --------------------------------------------------------------------------------------- R3
def test_r3_simulacion_de_100000_eventos():
    from academic_core.domain.digital.digital2 import motor as M
    c = M.Circuito()
    c.red("in", "0")
    prev = "in"
    for k in range(100):
        c.red(f"n{k}", "U")
        c.puerta(M.Puerta(f"g{k}", "BUF", (prev,), f"n{k}", Decimal(1), Decimal(1)))
        prev = f"n{k}"
    c.estimulo(M.Estimulo("e", "in", tuple((Decimal(200 * (i + 1)), "1" if i % 2 == 0 else "0")
                                          for i in range(1000))))
    eventos = []

    def sim():
        s = M.Simulador(c)
        traza = s.ejecutar()
        eventos.append(s._procesados)
        return traza
    t = _mejor(sim, 2)
    print(f"\nR3 simulación: {eventos[-1]} eventos en {t:.2f} s")
    assert eventos[-1] >= 100_000
    assert t < 2.0


# ---------------------------------------------------------------------------- R4 y R6 (lienzo)
def _diseno_5000():
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign("grande")
    prev = d.add_input(0, 0)
    for k in range(4999):
        g = d.add_gate("NOT", 6 * (k % 70), 3 * (k // 70))
        d.connect(prev, g, 0)
        prev = g
    assert len(d.elements) == 5000
    return d


@pytest.fixture(scope="module")
def lienzo(qapp):
    from academic_core.application.digital_service import DigitalAnalysisService
    from academic_core.ui.digital_editor import DigitalEditorPage
    p = DigitalEditorPage(DigitalAnalysisService())
    p.resize(1200, 700)
    p.show()
    qapp.processEvents()
    yield p.canvas
    p.close()


def _fps(c) -> float:
    c.grab()
    n = 60
    t0 = time.perf_counter()
    for _ in range(n):
        c.vp.pan_x += 7
        c.repaint()
    return n / (time.perf_counter() - t0)


def test_r4_desplazar_a_zoom_1(lienzo):
    lienzo.set_design(_diseno_5000())
    lienzo.vp.zoom, lienzo.vp.pan_x, lienzo.vp.pan_y = 1.0, 0.0, 0.0
    fps = _fps(lienzo)
    print(f"\nR4 desplazar 5 000 elementos a zoom 1: {fps:.1f} fps ({lienzo.painted} pintados)")
    assert fps >= 30


@pytest.mark.xfail(strict=True, reason="DL-13: medido 17,5 fps con los 5 000 elementos a la "
                   "vista (dibujo simplificado). Objetivo ≥ 30 fps")
def test_r4_desplazar_con_todo_a_la_vista(lienzo):
    lienzo.set_design(_diseno_5000())
    lienzo.fit()
    fps = _fps(lienzo)
    print(f"\nR4 desplazar con los 5 000 a la vista: {fps:.1f} fps ({lienzo.painted} pintados)")
    assert lienzo.painted == 5000
    assert fps >= 30


def test_r6_cargar_un_diseno_de_5000(lienzo, qapp):
    from academic_core.application.digital_design import DigitalDesign
    texto = _diseno_5000().to_json()

    def carga():
        lienzo.set_design(DigitalDesign.from_json(texto))
        qapp.processEvents()
    t = _mejor(carga)
    print(f"\nR6 cargar un diseño de 5 000 elementos: {t:.2f} s")
    assert t < 1.0


# --------------------------------------------------------------------------------------- R5
def test_r5_reconocimiento_de_imagen():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))
    from test_dl11_karnaugh import _funcion
    from test_dl11_karnaugh_imagen import _mapa
    from test_dl11_vision import FUENTES, _hace_falta, _tabla, _tabla_al_azar

    from academic_core.application import digital_lectura_imagen as LI
    _hace_falta(FUENTES["sans"])
    rnd = random.Random(3)
    casos = [("tabla", _tabla(*_tabla_al_azar(rnd, 3), "rejilla"))]
    letras, valores = _funcion(4, rnd)
    casos.append(("karnaugh", _mapa(sorted(letras), valores, "fuera", FUENTES["sans"], rnd)))
    for tipo, png in casos:
        t0 = time.perf_counter()
        b = LI.leer_imagen(png, tipo)
        t = time.perf_counter() - t0
        print(f"\nR5 reconocer {tipo}: {t:.2f} s")
        assert b.lectura.tabla is not None, b.lectura.error
        assert t < 10.0
