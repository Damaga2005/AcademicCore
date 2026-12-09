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
| R2 | Quine-McCluskey de 8 variables; 10 variables | < 1 s; < 10 s | `quine_mccluskey` de 30 funciones al azar de 8 variables y una de 10 (40 % unos, 10 % X), en un proceso aparte con tiempo máximo |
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
def _qm(n: int, semillas, cola) -> None:
    from academic_core.domain.digital.boolean.qm import quine_mccluskey
    for sd in semillas:
        rr = random.Random(sd)
        unos = [i for i in range(1 << n) if rr.random() < 0.4]
        indif = [i for i in range(1 << n) if i not in unos and rr.random() < 0.1]
        t0 = time.perf_counter()
        r = quine_mccluskey(n, unos, indif)
        cola.put((sd, time.perf_counter() - t0, r.certificado))
    cola.put(None)


def _medir_qm(n: int, semillas, plazo: float) -> list[tuple[int, float, bool]]:
    """En un proceso aparte, cortado a ``plazo`` segundos (no se espera más)."""
    ctx = mp.get_context("spawn")
    cola = ctx.Queue()
    p = ctx.Process(target=_qm, args=(n, list(semillas), cola))
    p.start()
    out, fin = [], time.monotonic() + plazo
    while True:
        try:
            x = cola.get(timeout=max(0.1, fin - time.monotonic()))
        except Exception:  # noqa: BLE001 — queue.Empty: plazo agotado
            break
        if x is None:
            break
        out.append(x)
    if p.is_alive():
        p.kill()
    p.join()
    return out


SEMILLAS_8 = range(1000, 1030)


def test_r2_quine_mccluskey_de_8_variables():
    # DL-13 corte 12 (cota lagrangiana): las 30 por debajo de 1 s (antes 28/30, máx. ≈2,5 s)
    medidas = _medir_qm(8, SEMILLAS_8, 180)
    ts = sorted(t for _sd, t, _c in medidas)
    lentas = [(sd, round(t, 2)) for sd, t, _c in medidas if t >= 1.0]
    print(f"\nR2 QM de 8 variables: {len(medidas)}/{len(SEMILLAS_8)} medidas; mediana "
          f"{ts[len(ts) // 2]:.2f} s, máximo {ts[-1]:.2f} s; ≥ 1 s: {lentas}; sin certificar: "
          f"{[sd for sd, _t, c in medidas if not c]}")
    assert len(medidas) == len(SEMILLAS_8)
    assert all(c and t < 1.0 for _sd, t, c in medidas)


@pytest.mark.xfail(strict=True, reason="DL-13 corte 12: 10 variables (semilla 10) certificada "
                   "con la cota lagrangiana, pero en ~17-20 s (≈21 600 nodos). Objetivo < 10 s")
def test_r2_quine_mccluskey_de_10_variables():
    medidas = _medir_qm(10, [10], 40)
    print(f"\nR2 QM de 10 variables: {medidas or 'más de 40 s (cortado)'}")
    assert medidas and all(c and t < 10.0 for _sd, t, c in medidas)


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


def _fps(c, tandas: int = 3) -> float:
    """Imágenes por segundo sostenidas en 60 desplazamientos seguidos; la mejor de ``tandas``
    tandas (como ``_mejor``: la carga de otros procesos solo resta). Con una sola tanda, bajo
    ``-n 4``, 1 de 4 pasadas dio 29,6 fps (DL-13 corte 10); el umbral no cambia."""
    c.grab()
    n, mejor, x0 = 60, 0.0, c.vp.pan_x
    for _ in range(tandas):
        c.vp.pan_x = x0                   # cada tanda, desde el mismo sitio y la misma vista
        t0 = time.perf_counter()
        for _ in range(n):
            c.vp.pan_x += 7
            c.repaint()
        mejor = max(mejor, n / (time.perf_counter() - t0))
    return mejor


def test_r4_desplazar_a_zoom_1(lienzo):
    lienzo.set_design(_diseno_5000())
    lienzo.vp.zoom, lienzo.vp.pan_x, lienzo.vp.pan_y = 1.0, 0.0, 0.0
    fps = _fps(lienzo)
    print(f"\nR4 desplazar 5 000 elementos a zoom 1: {fps:.1f} fps ({lienzo.painted} pintados)")
    assert fps >= 30


def test_r4_desplazar_con_todo_a_la_vista(lienzo):
    """Corte 1: 17,5 fps. Corte 3: trayectos en caché (``_pintar_simplificado``); al
    desplazar se reutiliza la caché. Si hay que rehacerla en cada imagen (valores en vivo que
    cambian), medido aparte: 28–32 fps; eso no lo comprueba esta prueba."""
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


def test_r5_avance_por_fases_de_la_cancelacion():
    """DL-13 corte 15: la barra de «Desde imagen» es de porcentaje. El avance solo sube,
    se reparte por tramos, ``parte`` avanza dentro del tramo en curso y ``estimar`` (por
    tiempo, dentro de una llamada de OCR) no llega al final del paso."""
    from academic_core.infrastructure.vision import Cancelacion
    c = Cancelacion()
    assert c.avance == 0
    c.tramo(10, 50)
    assert c.avance == 10
    c.parte(1, 4)
    assert c.avance == 20
    c.parte(0, 4)                       # no baja
    assert c.avance == 20
    c.parte(9, 4)                       # no pasa del tramo
    assert c.avance == 50
    c.tramo(30, 40)                     # un tramo anterior no lo baja
    assert c.avance == 50
    c.parte(1, 0)                       # sin pasos: nada
    c.tramo(60, 80)
    c.parte(0, 2)                       # paso 60–70
    c.estimar(100.0)                    # una llamada larguísima: no pasa del 90 % del paso
    assert c.avance == 68
    c.estimar(1.0)                      # ni baja
    assert c.avance == 68
    c.terminar()
    assert c.avance == 100


def test_r5_la_barra_avanza_durante_la_lectura():
    """En las dos imágenes de R5, el avance se muestrea mientras el hilo lee: sube sin bajar,
    pasa por valores intermedios y termina en 100."""
    import sys
    import threading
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
        c = LI.Cancelacion()
        hilo = threading.Thread(target=LI.leer_imagen, args=(png, tipo), kwargs={"cancelacion": c})
        muestras = []
        hilo.start()
        while hilo.is_alive():
            muestras.append(c.avance)
            time.sleep(0.005)
        hilo.join()
        muestras.append(c.avance)
        print(f"\nR5 avance {tipo}: {sorted(set(muestras))}")
        assert muestras == sorted(muestras)
        assert muestras[-1] == 100
        assert len({m for m in muestras if 0 < m < 100}) >= 3, sorted(set(muestras))
