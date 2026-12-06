# SPDX-License-Identifier: MIT
"""DL-12 §15.1: proyectos digitales con versiones, autoguardado, recuperación y comparación.

La equivalencia funcional de ``compara`` se contrasta con un oráculo escrito aquí: un
evaluador puerta a puerta del diseño plano (``_tabla``), que no pasa por las expresiones
de ``circuit_expr`` que usa el servicio. Los diseños de la comparación se construyen por
dos caminos distintos (la red de síntesis del generador y el dibujo puerta a puerta de la
expresión con ``dibujar``), y se mutan para obtener diseños distintos.
"""

from __future__ import annotations

import json
import random
import sqlite3
from datetime import UTC, datetime, timedelta

import pytest
from test_dl12_corrector import _F
from test_dl12_validacion_oficial import dibujar

from academic_core.application.digital_design import DigitalDesign
from academic_core.application.digital_ejercicios import DigitalExercisesService
from academic_core.application.digital_proyectos import (
    DigitalProjectsService,
    compara_disenos,
)
from academic_core.errors import ValidationError
from academic_core.infrastructure.database import Database
from academic_core.infrastructure.digital_store import DigitalProjectsRepository

T0 = datetime(2026, 12, 6, 10, 0, tzinfo=UTC)


@pytest.fixture
def svc(tmp_path):
    db = Database(tmp_path / "d.db")
    s = DigitalProjectsService(DigitalProjectsRepository(db))
    s.crea_proyecto("P")
    s.crea_proyecto("Q")
    return s


def _diseno(expr="A*B + C", variables="ABC") -> DigitalDesign:
    return dibujar(expr, list(variables))


def _tabla(d: DigitalDesign):
    """Oráculo: tabla de cada salida, evaluando puerta a puerta (entradas por nombre)."""
    el, wires = d.datos_planos()
    src = {(dd, p): s for s, dd, p in wires}
    entradas = sorted(k for k, e in el.items() if e["type"] == "INPUT")
    salidas = sorted(k for k, e in el.items() if e["type"] == "OUTPUT")

    def val(x, env):
        t = el[x]["type"]
        if t == "INPUT":
            return env[x]
        if t in ("CONST0", "CONST1", "CONST"):
            return int(el[x].get("value", t[-1] == "1"))
        if t == "OUTPUT":
            return val(src[(x, 0)], env)
        k = 1 if t == "NOT" else el[x]["n"]
        return _F[t]([val(src[(x, p)], env) for p in range(k)])
    n = len(entradas)
    return entradas, {o: [val(o, {v: (f >> (n - 1 - i)) & 1 for i, v in enumerate(entradas)})
                          for f in range(1 << n)] for o in salidas}


# -- proyectos y enlace a asignatura/tema ---------------------------------------------------

def test_proyecto_enlazado_y_validado(svc):
    svc.crea_proyecto("R", subject_id="subject:digital", topic_id="topic:digital:t01")
    p = {x["name"]: x for x in svc.proyectos()}["R"]
    assert (p["subject_id"], p["topic_id"]) == ("subject:digital", "topic:digital:t01")
    svc.enlaza("R", subject_id="", topic_id="")
    assert {x["name"]: x for x in svc.proyectos()}["R"]["subject_id"] == ""
    for mal in ({"subject_id": "topic:digital:t01"}, {"topic_id": "subject:digital"},
                {"subject_id": "nada"}, {"topic_id": 3}):
        with pytest.raises(ValidationError):
            svc.enlaza("R", **mal)
    for nombre in ("", "   ", "a\nb", "x" * 121, None):
        with pytest.raises(ValidationError):
            svc.crea_proyecto(nombre)
    with pytest.raises(ValidationError):
        svc.crea_proyecto("P")


def test_renombrar_y_borrar_proyecto(svc):
    svc.guarda("P", "d", _diseno())
    assert svc.renombra_proyecto("P", "P2") == "P2"
    assert svc.disenos("P2") == ["d"] and len(svc.versiones("P2", "d")) == 1
    with pytest.raises(ValidationError):
        svc.renombra_proyecto("P2", "Q")
    with pytest.raises(ValidationError):
        svc.borra_proyecto("P2")                  # tiene diseños
    svc.borra("P2", "d")
    svc.borra_proyecto("P2")
    assert [p["name"] for p in svc.proyectos()] == ["Q"]
    with pytest.raises(ValidationError):
        svc.disenos("P2")


# -- guardar, versiones con nota, abrir ---------------------------------------------------

def test_guardar_versiona_solo_si_cambia(svc):
    d = _diseno()
    assert svc.guarda("P", "d", d, nota="primera") == 1
    assert svc.guarda("P", "d", d) is None                  # igual: sin versión
    assert svc.guarda("P", "d", d, nota="revisado") == 2    # con nota sí
    d2 = _diseno("A + B*C")
    assert svc.guarda("P", "d", d2.to_json()) == 3
    vs = svc.versiones("P", "d")
    assert [(v.version, v.etiqueta, v.nota) for v in vs] == \
        [(3, "manual", ""), (2, "manual", "revisado"), (1, "manual", "primera")]
    assert svc.abre("P", "d").to_json() == d2.to_json()
    assert svc.abre_version("P", "d", 1).to_json() == d.to_json()
    assert svc.anota("P", "d", "hito") == 4
    with pytest.raises(ValidationError):
        svc.guarda("P", "d", d, nota="x" * 2001)
    with pytest.raises(ValidationError):
        svc.guarda("NO", "d", d)


def test_contenido_ilegible_no_se_guarda(svc):
    for malo in ("{no es json", json.dumps({"schema": "otra"}), 42):
        with pytest.raises(ValidationError):
            svc.guarda("P", "d", malo)
    assert svc.disenos("P") == [] and svc.versiones("P", "d") == []


def test_version_alterada_falla_cerrado(svc, tmp_path):
    svc.guarda("P", "d", _diseno())
    cx = sqlite3.connect(tmp_path / "d.db")
    cx.execute("UPDATE digital_design_versions SET contenido = contenido || ' '")
    cx.commit()
    with pytest.raises(ValidationError, match="alterada"):
        svc.abre_version("P", "d", 1)
    with pytest.raises(ValidationError):
        svc.restaura("P", "d", 1)
    cx.execute("UPDATE digital_designs SET contenido = '{roto'")
    cx.commit()
    cx.close()
    with pytest.raises(ValidationError):
        svc.abre("P", "d")


def test_restaurar_no_reescribe_el_historial(svc):
    a, b = _diseno(), _diseno("A + B*C")
    svc.guarda("P", "d", a)
    svc.guarda("P", "d", b)
    assert svc.restaura("P", "d", 1) == 3
    assert svc.abre("P", "d").to_json() == a.to_json()
    assert [(v.version, v.etiqueta) for v in svc.versiones("P", "d")][:1] == [(3, "restaurada")]
    assert svc.abre_version("P", "d", 2).to_json() == b.to_json()
    with pytest.raises(ValidationError):
        svc.restaura("P", "d", 9)


# -- autoguardado y recuperación ----------------------------------------------------------

def test_autoguardado_intervalo_y_limite(svc):
    exprs = ["A*B + C", "A + B*C", "A*B*C", "A + B + C", "A*(B + C)", "(A + B)*C"]
    assert svc.autoguarda("P", "d", _diseno(exprs[0]), ahora=T0) == 1
    # cambia, pero no ha pasado el intervalo: escribe el estado actual sin versión
    assert svc.autoguarda("P", "d", _diseno(exprs[1]), ahora=T0 + timedelta(seconds=30)) is None
    assert svc.abre("P", "d").to_json() == _diseno(exprs[1]).to_json()
    assert svc.autoguarda("P", "d", _diseno(exprs[1]), ahora=T0 + timedelta(seconds=61)) == 2
    # sin cambios: nada aunque pase el tiempo
    assert svc.autoguarda("P", "d", _diseno(exprs[1]), ahora=T0 + timedelta(hours=1)) is None
    for k, e in enumerate(exprs[2:], start=2):
        svc.autoguarda("P", "d", _diseno(e), ahora=T0 + timedelta(minutes=10 * k), keep=3)
    vs = svc.versiones("P", "d")
    assert [v.version for v in vs] == [6, 5, 4]           # solo las 3 últimas automáticas
    assert all(v.etiqueta == "autoguardado" for v in vs)
    # las manuales no se podan
    svc.guarda("P", "d", _diseno("A"), nota="mía")
    svc.autoguarda("P", "d", _diseno("B"), ahora=T0 + timedelta(hours=5), keep=1)
    assert [(v.version, v.etiqueta) for v in svc.versiones("P", "d")] == \
        [(8, "autoguardado"), (7, "manual")]


def test_marca_de_tiempo_rota_o_futura_no_bloquea(svc, tmp_path):
    svc.autoguarda("P", "d", _diseno(), ahora=T0)
    cx = sqlite3.connect(tmp_path / "d.db")
    cx.execute("UPDATE digital_design_versions SET creado='rota'")
    cx.commit()
    cx.close()
    assert svc.autoguarda("P", "d", _diseno("A + B"), ahora=T0) == 2
    # reloj hacia atrás: la marca previa queda en el futuro y no bloquea para siempre
    assert svc.autoguarda("P", "d", _diseno("A"), ahora=T0 - timedelta(days=1)) == 3


def test_borrar_y_recuperar(svc):
    d = _diseno()
    svc.guarda("P", "d", d)
    svc.guarda("P", "d", _diseno("A + B"))
    svc.borra("P", "d")
    assert svc.disenos("P") == [] and svc.borrados_recuperables("P") == ["d"]
    assert svc.versiones("P", "d")[0].etiqueta == "antes de borrar"
    assert svc.recupera("P", "d").to_json() == _diseno("A + B").to_json()
    assert svc.borrados_recuperables("P") == []
    with pytest.raises(ValidationError):
        svc.recupera("P", "d")                    # ya vive: no se pisa
    with pytest.raises(ValidationError):
        svc.recupera("P", "nunca")
    with pytest.raises(ValidationError):
        svc.borra("P", "nunca")


# -- duplicar, renombrar, mover -----------------------------------------------------------

def test_duplicar_renombrar_mover(svc):
    svc.guarda("P", "d", _diseno())
    svc.guarda("P", "d", _diseno("A + B"))
    assert svc.duplica("P", "d", "copia") == "copia"
    assert svc.abre("P", "copia").name == "copia"
    assert [v.version for v in svc.versiones("P", "copia")] == [1]   # historial propio
    assert svc.compara("P", "copia", 1).funcional == "equivalentes"
    svc.duplica("P", "d", "d", to_project="Q")
    assert svc.disenos("Q") == ["d"]
    with pytest.raises(ValidationError):
        svc.duplica("P", "d", "copia")
    svc.renombra("P", "d", "e")
    assert svc.disenos("P") == ["copia", "e"] and len(svc.versiones("P", "e")) == 2
    assert svc.versiones("P", "d") == []
    with pytest.raises(ValidationError):
        svc.renombra("P", "e", "copia")
    svc.renombra("P", "e", "d")
    with pytest.raises(ValidationError):           # Q ya tiene «d»
        svc.mueve("P", "d", "Q")
    svc.borra("Q", "d")
    with pytest.raises(ValidationError):           # Q conserva el historial de «d»
        svc.mueve("P", "d", "Q")
    svc.mueve("P", "copia", "Q")
    assert svc.disenos("Q") == ["copia"] and len(svc.versiones("Q", "copia")) == 1
    with pytest.raises(ValidationError):
        svc.mueve("P", "d", "NO")


def test_transaccion_atomica(tmp_path):
    """Un fallo dentro de la transacción no deja nada a medias."""
    repo = DigitalProjectsRepository(Database(tmp_path / "d.db"))
    repo.put_project("P", "", "", "", "t")
    with pytest.raises(RuntimeError), repo._tx() as cx:
        cx.execute("UPDATE digital_projects SET description='cambiada'")
        raise RuntimeError("corte")
    assert repo.get_project("P")["description"] == ""
    # versión duplicada: nada se escribe
    with pytest.raises(sqlite3.IntegrityError), repo._tx() as cx:
        cx.execute("INSERT INTO digital_designs VALUES ('P','d','{}','','t')")
        for _ in range(2):
            cx.execute("INSERT INTO digital_design_versions VALUES"
                       " ('P','d',1,'{}','s','manual','','t')")
    assert repo.get_design("P", "d") is None


# -- comparación ---------------------------------------------------------------------------

def test_comparacion_estructural(svc):
    a = _diseno("A*B + C")
    b = DigitalDesign.from_json(a.to_json())
    gates = [k for k, e in b.elements.items() if e["type"] == "AND"]
    b.move(gates[0], 5, 7)
    o = b.add_output()
    b.connect("A", o, 0)
    c = compara_disenos(a, b)
    assert c.elementos_anadidos == (o,) and c.elementos_quitados == ()
    assert c.elementos_cambiados == ((gates[0], ("x", "y")),)
    assert c.cables_anadidos == (("A", o, 0),) and c.cables_quitados == ()
    assert not c.iguales
    assert c.funcional == "sin_verificar" and "salidas" in c.motivo
    assert compara_disenos(a, a).iguales and compara_disenos(a, a).funcional == "equivalentes"


@pytest.mark.parametrize("plantilla", ["solo_nand", "solo_nor", "implementar"])
def test_equivalencia_frente_al_oraculo(plantilla):
    """La red del generador frente al dibujo de su expresión (dos caminos): equivalentes
    según el oráculo y según ``compara``; con una puerta cambiada, lo que diga el oráculo,
    y el contraejemplo es una fila en la que el oráculo ve la diferencia."""
    svc = DigitalExercisesService()
    rng = random.Random(7)
    vistos = {"equivalentes": 0, "distintos": 0}
    for s in range(15):
        c = svc.genera(plantilla, s, 1 + s % 2)
        red = svc.solucion_como_diseno(c)
        otro = dibujar(c["solucion"]["expresion"], c["variables"])
        (o,) = [k for k, e in otro.elements.items() if e["type"] == "OUTPUT"]
        otro.rename(o, "F")
        ea, ta = _tabla(red)
        eb, tb = _tabla(otro)
        assert ea == eb and ta == tb                          # el oráculo: iguales
        r = compara_disenos(red, otro)
        assert r.funcional == "equivalentes", (plantilla, s, r.motivo)
        vistos["equivalentes"] += 1
        # mutante: cambia el tipo de una puerta de dos o más entradas
        m = DigitalDesign.from_json(otro.to_json())
        gs = [k for k, e in m.elements.items() if e["type"] in ("AND", "OR", "NAND", "NOR")]
        if not gs:
            continue
        g = rng.choice(gs)
        m.elements[g]["type"] = {"AND": "OR", "OR": "AND", "NAND": "NOR", "NOR": "NAND"}[
            m.elements[g]["type"]]
        _e, tm = _tabla(m)
        r = compara_disenos(otro, m)
        if tm == tb:
            assert r.funcional == "equivalentes"
            continue
        assert r.funcional == "distintos"
        vistos["distintos"] += 1
        env, dif = r.contraejemplo
        n = len(ea)
        fila = sum(v << (n - 1 - ea.index(k)) for k, v in env)
        assert dif == (("F", tb["F"][fila], tm["F"][fila]),) and tb["F"][fila] != tm["F"][fila]
        # primera fila que difiere
        assert fila == min(f for f in range(1 << n) if tb["F"][f] != tm["F"][f])
    assert vistos["distintos"] >= 5


def test_equivalencia_sin_verificar(svc):
    a = _diseno("A*B")
    b = _diseno("A*C", "AC")
    assert compara_disenos(a, b).funcional == "sin_verificar"      # entradas distintas
    seq = DigitalDesign("s")
    x, clk = seq.add_input(), seq.add_input()
    seq.rename(x, "A")
    seq.rename(clk, "B")
    ff = seq.add_gate("DFF")
    seq.connect("A", ff, 0)
    seq.connect("B", ff, 1)
    o = seq.add_output()
    seq.connect(ff, o, 0)
    r = compara_disenos(a, seq)
    assert (r.funcional, r.motivo) == ("sin_verificar", "uno es secuencial y el otro no")
    abierto = _diseno("A*B")
    (o,) = [k for k, e in abierto.elements.items() if e["type"] == "OUTPUT"]
    abierto.disconnect(o, 0)
    assert compara_disenos(a, abierto).funcional == "sin_verificar"  # DRC


# -- ejercicio asociado ----------------------------------------------------------------------

def test_ejercicio_asociado_y_corregido(svc):
    ex = DigitalExercisesService()
    c = ex.genera("solo_nand", 4, 1)
    svc.guarda("P", "sol", ex.solucion_como_diseno(c))
    svc.asocia_ejercicio("P", "sol", c)
    assert svc.ejercicio("P", "sol") == c
    assert svc.corrige("P", "sol")["veredicto"] == "correcto"
    # sigue asociado tras guardar otra versión, renombrar y duplicar
    svc.guarda("P", "sol", _diseno("A", "ABC"))
    assert svc.corrige("P", "sol")["veredicto"] in ("incorrecto", "incumple", "ilegible")
    svc.renombra("P", "sol", "s2")
    svc.duplica("P", "s2", "s3")
    assert svc.ejercicio("P", "s3") == c
    with pytest.raises(ValidationError):
        svc.asocia_ejercicio("P", "s2", ex.genera("reducir_sop", 1, 1))   # se entrega texto
    with pytest.raises(ValidationError):
        svc.asocia_ejercicio("P", "s2", {"esquema": "otro"})
    svc.asocia_ejercicio("P", "s2", None)
    with pytest.raises(ValidationError):
        svc.corrige("P", "s2")


def test_renombrar_sobre_un_borrado_con_historial_no_mezcla(svc):
    """Un nombre borrado sigue teniendo historial recuperable: renombrar otro diseño con ese
    nombre mezclaría los dos historiales y la recuperación devolvería el diseño equivocado."""
    svc.guarda("P", "viejo", _diseno("A"))
    svc.borra("P", "viejo")
    svc.guarda("P", "nuevo", _diseno("B"))
    with pytest.raises(ValidationError):
        svc.renombra("P", "nuevo", "viejo")
    assert [v.version for v in svc.versiones("P", "viejo")] == [2, 1]
    assert svc.recupera("P", "viejo").to_json() == _diseno("A").to_json()


def test_recuperacion_tras_cierre_desde_otra_instancia(tmp_path):
    """Cierre inesperado: lo autoguardado lo lee una instancia nueva sobre el mismo fichero
    (otra conexión, ningún estado en memoria compartido)."""
    ruta = tmp_path / "x.db"
    a = DigitalProjectsService(DigitalProjectsRepository(Database(ruta)))
    a.crea_proyecto("P")
    a.autoguarda("P", "d", _diseno(), ahora=T0)
    a.autoguarda("P", "d", _diseno("A + B"), ahora=T0 + timedelta(seconds=5))  # sin versión
    del a
    b = DigitalProjectsService(DigitalProjectsRepository(Database(ruta)))
    assert b.abre("P", "d").to_json() == _diseno("A + B").to_json()
    assert [v.version for v in b.versiones("P", "d")] == [1]


def test_enlace_con_asignatura_y_tema_existentes(tmp_path):
    from academic_core.infrastructure.academic_store import PersonalRepository
    from academic_core.infrastructure.repositories import AcademicRepository
    db = Database(tmp_path / "a.db")
    ac = AcademicRepository(db)
    s = DigitalProjectsService(DigitalProjectsRepository(db), academic=ac)
    with pytest.raises(ValidationError, match="no existe la asignatura"):
        s.crea_proyecto("P", subject_id="subject:digital")
    DigitalExercisesService().registra_conceptos(ac, PersonalRepository(db))
    s.crea_proyecto("P", subject_id="subject:digital", topic_id="topic:digital:t02")
    with pytest.raises(ValidationError, match="no es de la asignatura"):
        s.enlaza("P", subject_id="subject:digital", topic_id="topic:digital:t99")
    with pytest.raises(ValidationError, match="junto con su asignatura"):
        s.enlaza("P", topic_id="topic:digital:t01")
    s.enlaza("P", subject_id="subject:digital")
    assert {p["name"]: p for p in s.proyectos()}["P"]["topic_id"] == ""


_ESCRITOR = r"""
import sys, itertools
sys.path.insert(0, sys.argv[2])
from test_dl12_validacion_oficial import dibujar
from academic_core.application.digital_proyectos import DigitalProjectsService
from academic_core.infrastructure.database import Database
from academic_core.infrastructure.digital_store import DigitalProjectsRepository
s = DigitalProjectsService(DigitalProjectsRepository(Database(sys.argv[1])))
if not s.proyectos():
    s.crea_proyecto("P")
exprs = ["A*B + C", "A + B*C", "A*B*C", "A + B + C", "(A + B)*C", "A*(B + C)"]
print("listo", flush=True)
for k in itertools.count():
    d = dibujar(exprs[k % len(exprs)], list("ABC"))
    s.guarda("P", "d", d, nota=f"n{k}")
    s.autoguarda("P", "d", d, intervalo_s=0)
    s.borra("P", "d")
    s.recupera("P", "d")
"""


def test_recuperacion_tras_matar_el_proceso_a_mitad(tmp_path):
    """Cierre inesperado de verdad: un proceso escribe sin parar (guardar, autoguardar,
    borrar, recuperar) y se mata con SIGKILL en instantes al azar. Tras cada muerte, otra
    instancia abre la base: integridad de SQLite correcta, cada versión con su sha256 y el
    diseño (si existe) uno de los escritos. Es un muestreo de instantes, no todos."""
    import os
    import pathlib
    import signal
    import subprocess
    import sys
    import time
    ruta = tmp_path / "k.db"
    validos = {dibujar(e, list("ABC")).to_json() for e in
               ["A*B + C", "A + B*C", "A*B*C", "A + B + C", "(A + B)*C", "A*(B + C)"]}
    rng = random.Random(5)
    env = {**os.environ, "PYTHONPATH": str(pathlib.Path(__file__).resolve().parents[1] / "src")}
    vistos = 0
    for _ in range(8):
        p = subprocess.Popen([sys.executable, "-c", _ESCRITOR, str(ruta),
                              str(pathlib.Path(__file__).parent)],
                             stdout=subprocess.PIPE, env=env)
        assert p.stdout.readline().strip() == b"listo"
        time.sleep(rng.uniform(0.05, 0.6))
        p.send_signal(signal.SIGKILL)
        p.wait()
        cx = sqlite3.connect(ruta)
        assert cx.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        cx.close()
        s = DigitalProjectsService(DigitalProjectsRepository(Database(ruta)))
        for v in s.versiones("P", "d"):
            assert s.abre_version("P", "d", v.version).to_json() in validos
        if "d" in s.disenos("P"):
            assert s.abre("P", "d").to_json() in validos
        else:                        # muerto entre borrar y recuperar: se recupera
            assert s.borrados_recuperables("P") == ["d"]
            assert s.recupera("P", "d").to_json() in validos
        vistos += len(s.versiones("P", "d"))
    assert vistos > 8


def test_equivalencia_con_buses():
    """Los buses se comparan por bits (el esquema se aplana: A_0, A_1, S_0, S_1). Esperado
    a mano: S_0 = A_0·A_1 frente a A_0 + A_1 difieren primero en A_0=0, A_1=1."""
    from test_dl3_esquema import _inp
    els = {"A": _inp(width=2), "sp": {"type": "SPLIT", "width": 2},
           "g": {"type": "AND", "n": 2}, "j": {"type": "JOIN", "width": 2},
           "k": {"type": "CONST1"}, "S": {"type": "OUTPUT", "width": 2}}
    w = [("A", "sp", 0), ("sp.0", "g", 0), ("sp.1", "g", 1), ("g", "j", 0), ("k", "j", 1),
         ("j", "S", 0)]
    a, b = DigitalDesign(), DigitalDesign()
    a.elements, a.wires = {k: dict(v) for k, v in els.items()}, list(w)
    b.elements, b.wires = {k: dict(v) for k, v in els.items()}, list(w)
    assert (compara_disenos(a, b).funcional, compara_disenos(a, b).metodo) == \
        ("equivalentes", "tabla completa")
    b.elements["g"]["type"] = "OR"
    r = compara_disenos(a, b)
    assert r.funcional == "distintos"
    assert r.contraejemplo == ((("A_0", 0), ("A_1", 1)), (("S_0", 0, 1),))
