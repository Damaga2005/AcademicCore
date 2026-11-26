# SPDX-License-Identifier: MIT
"""CI-16 §19.3: los objetivos de rendimiento que no se habían medido (matriz CI-16, F).

`perf`: se lanza a mano (``pytest -m perf -s``); los umbrales son los del spec y no se
relajan para que salga en verde. Lo que se mide es la máquina donde se ejecuta, **no** el
«equipo de referencia» del spec; cada prueba imprime su cifra para el registro.

| Fila | Operación (§19.3) | Objetivo | Qué se mide aquí |
|---|---|---|---|
| F6 | Solver con pasos explicados de 8 nodos | < 300 ms | `resolver_dc` (clasifica, elige, ejecuta, segundo camino, sello) en dos redes de 8 nudos |
| F7 | Traza y render de la explicación | < 500 ms | resolver + `CircuitTutorService.explica` en cada nivel + el Markdown en un `QTextBrowser` |
| F11 | Carta de Smith con 10 000 puntos | < 100 ms | trayectoria del motor (`trayectoria_smith`) + `SmithPlot.fijar` (con la comprobación de ROE) + pintado |
| F12 | Carga de un diseño de 5 000 elementos | < 1 s | lectura de la base (`repo.load_circuit`), importación `circuits/1` y `SchematicView.set_circuit` |
| F14 | Ejercicio generado con verificación | < 1 s | `templates.genera` en **todas** las plantillas, los 5 niveles y 3 semillas |
| F15 | Corrección de un esquema entregado (OP+AC+tran) | < 3 s | `corrige` de una pregunta `circuito` con continua, 5 frecuencias y transitorio |

F8 (transformación de modo) y F13 (calculadoras) se miden con las entradas de las pruebas
existentes: ``tools/ci16_mide_calculadoras.py`` y ``tools/ci16_mide_transformaciones.py``.
"""

from __future__ import annotations

import os
import time
from decimal import Decimal as D

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q

pytestmark = pytest.mark.perf


def _mejor(fun, repeticiones: int = 3) -> float:
    """El mejor de ``repeticiones`` (el ruido de la máquina solo suma)."""
    mejor = float("inf")
    for _ in range(repeticiones):
        t0 = time.perf_counter()
        fun()
        mejor = min(mejor, time.perf_counter() - t0)
    return mejor


# --------------------------------------------------------------------------------------- F6
def _escalera_8() -> Circuit:
    """8 nudos sin la referencia: n1…n8."""
    c = Circuit("escalera8")
    c.add(Component("V1", "V", q("10 V"), {"+": "n1", "-": "0"}))
    for i in range(1, 8):
        c.add(Component(f"R{i}", "R", q("1 kohm"), {"1": f"n{i}", "2": f"n{i + 1}"}))
        c.add(Component(f"R{10 + i}", "R", q("2 kohm"), {"1": f"n{i + 1}", "2": "0"}))
    return c


def _rejilla_8() -> Circuit:
    """Rejilla de 2×4 nudos con dos fuentes (una de corriente): mallas acopladas."""
    c = Circuit("rejilla8")
    nudo = {(f, k): f"m{f}{k}" for f in range(2) for k in range(4)}
    c.add(Component("V1", "V", q("5 V"), {"+": "m00", "-": "0"}))
    c.add(Component("I1", "I", q("1 mA"), {"+": "0", "-": "m13"}))
    n = 0
    for (f, k), a in nudo.items():
        if k < 3:
            n += 1
            c.add(Component(f"R{n}", "R", q("1 kohm"), {"1": a, "2": nudo[(f, k + 1)]}))
        if f == 0:
            n += 1
            c.add(Component(f"R{n}", "R", q("3.3 kohm"), {"1": a, "2": nudo[(1, k)]}))
        if f == 1:
            n += 1
            c.add(Component(f"R{n}", "R", q("4.7 kohm"), {"1": a, "2": "0"}))
    return c


@pytest.mark.parametrize("hace", [_escalera_8, _rejilla_8], ids=["escalera", "rejilla"])
def test_f6_solver_con_pasos_8_nudos(hace):
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    c = hace()
    assert len({n for comp in c.components for n in comp.pins.values()} - {"0"}) == 8
    informe = resolver_dc(c)
    assert informe.traza.pasos and informe.sello is not None
    t = _mejor(lambda: resolver_dc(c))
    print(f"\nF6 {c.name}: resolver_dc {t * 1000:.1f} ms, método {informe.metodo}, "
          f"{len(informe.traza.pasos)} pasos (objetivo < 300 ms)")
    assert t < 0.300


# --------------------------------------------------------------------------------------- F7
def test_f7_traza_y_explicacion(qtbot):
    from PySide6.QtWidgets import QTextBrowser

    from academic_core.application.circuits_tutor import CircuitTutorService
    from academic_core.domain.circuits.tutor import niveles as NV
    svc = CircuitTutorService()
    vista = QTextBrowser()
    qtbot.addWidget(vista)
    c = _rejilla_8()
    peor, peor_nivel = 0.0, ""
    for nivel in NV.NIVELES:
        def una(nivel=nivel):
            informe = svc.resuelve_dc(c)
            r = svc.explica(informe, nivel)
            vista.setMarkdown(r["texto"])
            vista.document().size()          # obliga a maquetar el texto
        t = _mejor(una)
        if t > peor:
            peor, peor_nivel = t, nivel
    print(f"\nF7 rejilla de 8 nudos: peor nivel «{peor_nivel}» {peor * 1000:.1f} ms "
          f"de {len(NV.NIVELES)} niveles (objetivo < 500 ms)")
    assert peor < 0.500


# -------------------------------------------------------------------------------------- F11
def _gamma():
    from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
    return DecimalComplex(D("0.3"), D("0.4"))


def test_f11_carta_de_smith_10000_puntos(qtbot):
    from academic_core.domain.circuits.circuits.smith import trayectoria_smith
    from academic_core.ui.smith import SmithPlot
    w = SmithPlot()
    qtbot.addWidget(w)
    w.resize(640, 640)
    tiempos = {}

    def dibuja():
        t0 = time.perf_counter()
        camino = trayectoria_smith(_gamma(), D(180), pasos=10_000)
        tiempos["motor"] = time.perf_counter() - t0
        assert len(camino) == 10_000
        w.fijar(_gamma(), "carga", camino)
        w.grab()                               # pinta de verdad (paintEvent)
    # Desde el 2026-11-24 (recurrencia del giro) el tiempo incluye la trayectoria del motor.
    t = _mejor(dibuja, 10)     # el ruido solo suma: el mejor de 10 (con 3 fallaba al azar)
    print(f"\nF11 Smith 10 000 puntos: motor + fijar + pintar {t * 1000:.1f} ms (objetivo "
          f"< 100 ms); el motor, en la última vuelta: {tiempos['motor'] * 1000:.0f} ms")
    assert t < 0.100


# -------------------------------------------------------------------------------------- F12
def _diseno(n: int) -> Circuit:
    c = Circuit("grande")
    val = q("1 kohm")
    cols = int(n ** 0.5) + 1
    for i in range(n):
        c.add(Component(f"R{i + 1}", "R", val,
                        {"1": f"a{i}", "2": f"a{i + 1}" if i % 3 else "0"}, {},
                        {"x": (i % cols) * 6, "y": (i // cols) * 6, "rot": 0}))
    return c


@pytest.fixture()
def nucleo(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", _diseno(5000))
    return core


def test_f12_abrir_un_diseno_guardado_de_5000(nucleo):
    eng = nucleo.engineering
    t = _mejor(lambda: eng.repo.load_circuit("P", "grande"))
    assert len(eng.repo.load_circuit("P", "grande").components) == 5000
    print(f"\nF12 lectura de la base, 5 000 elementos: {t * 1000:.0f} ms (objetivo < 1 s)")
    assert t < 1.0


def test_f12_importar_circuits1_de_5000(nucleo):
    eng = nucleo.engineering
    texto = eng.exportar_circuits1("P", "grande")
    nombres = []
    t = _mejor(lambda: nombres.append(eng.importar_circuits1("P", texto)[0]))
    assert len(eng.repo.load_circuit("P", nombres[-1]).components) == 5000
    print(f"\nF12 importación circuits/1 ({len(texto) / 1e6:.1f} MB), 5 000 elementos: "
          f"{t * 1000:.0f} ms, con la escritura en la base (objetivo < 1 s)")
    assert t < 1.0


def test_f12_mostrar_en_el_lienzo_5000(nucleo, qtbot):
    from academic_core.ui.schematic import SchematicView
    v = SchematicView()
    qtbot.addWidget(v)
    v.resize(1400, 900)
    c = nucleo.engineering.repo.load_circuit("P", "grande")

    def muestra():
        v.set_circuit(c, fit=True)
        v.grab()
    t = _mejor(muestra)
    print(f"\nF12 set_circuit + primer pintado, 5 000 elementos: {t * 1000:.0f} ms "
          f"(objetivo < 1 s, sin pantalla)")
    assert t < 1.0


# -------------------------------------------------------------------------------------- F14
def test_f14_genera_cada_plantilla_con_verificacion():
    from academic_core.domain.circuits.exercises import templates as TP
    plantillas = sorted(TP.PLANTILLAS)
    assert plantillas
    tiempos, fallos = {}, []
    for p in plantillas:
        for nivel in TP.NIVELES:
            for semilla in range(3):
                t0 = time.perf_counter()
                try:
                    TP.genera(p, semilla, nivel)
                except Exception as exc:  # noqa: BLE001 — se cuenta y se informa, no se oculta
                    fallos.append((p, nivel, semilla, type(exc).__name__))
                    continue
                dt = time.perf_counter() - t0
                tiempos[(p, nivel, semilla)] = dt
    lentas = sorted(((dt, k) for k, dt in tiempos.items() if dt >= 1.0), reverse=True)
    peor = max(tiempos.items(), key=lambda kv: kv[1])
    print(f"\nF14 {len(plantillas)} plantillas × {len(TP.NIVELES)} niveles × 3 semillas = "
          f"{len(plantillas) * len(TP.NIVELES) * 3}; generadas {len(tiempos)}, "
          f"rehusadas {len(fallos)}; peor {peor[1] * 1000:.0f} ms en {peor[0]}; "
          f"≥ 1 s: {len(lentas)} {lentas[:10]}")
    if fallos:
        print(f"F14 rehusadas: {fallos[:20]}")
    assert not lentas


# -------------------------------------------------------------------------------------- F15
_REF = "\n".join(
    [f"R{i} N{i} N{i + 1} 1k" for i in range(1, 8)]
    + [f"C{i} N{i + 1} 0 100n" for i in range(1, 8)]
).replace("N1 ", "IN ", 1).replace("N8", "OUT")


def test_f15_corrige_un_esquema_entregado():
    from academic_core.domain.circuits.exercises import carga, corrige
    crudo = {"format": "circuits-exercise/1", "id": "F15", "datos": {}, "objetivos": [
        {"id": "c", "tipo": "circuito", "puntos": 4, "referencia": _REF,
         "dc": True, "transitorio": {"tstop": "5 ms"}}]}
    ej = carga(crudo)
    entregado = _REF.replace("100n", "0.1u")     # la misma red escrita de otra forma
    r = corrige(ej, {"c": entregado}).por_paso[0]
    assert r.estado == "correcto", r.notas
    t = _mejor(lambda: corrige(ej, {"c": entregado}))
    print(f"\nF15 RC de 7 secciones (8 nudos), continua + 5 frecuencias + transitorio: "
          f"{t * 1000:.0f} ms (objetivo < 3 s)")
    assert t < 3.0


# --------------------------------------------------------------------------------------- F8
@pytest.mark.parametrize("modo, kw", [
    ("continua", {}),
    ("thevenin", {"polo_a": "m13", "polo_b": "0"}),
])
def test_f8_transformacion_de_la_rejilla_por_paso(modo, kw):
    """Complementa ``tools/ci16_mide_transformaciones.py`` (circuitos de las pruebas, pequeños)
    con la rejilla de 8 nudos."""
    from academic_core.domain.circuits.circuits import dibujo as DB
    c = _rejilla_8()
    pasos = DB.pasos(c, modo, **kw)
    n = max(1, len(pasos) - 1)
    t = _mejor(lambda: DB.pasos(c, modo, **kw))
    print(f"\nF8 {modo} en la rejilla de 8 nudos: {t * 1000:.1f} ms en {n} pasos = "
          f"{t / n * 1000:.1f} ms por paso (objetivo < 200 ms por paso)")
    assert t / n < 0.200
