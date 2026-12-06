# SPDX-License-Identifier: MIT
"""DL-12 §15.1: el proyecto digital contiene, además de diseños, expresiones, bancos de
pruebas, FSM, informes y calculadoras (migración 035).

Se comprueba: cada tipo se guarda y se reabre igual (también desde otra instancia); lo
que no es válido para su tipo no se guarda; un contenido alterado en la base (sha o forma
no canónica) no se abre (falla cerrado); un banco guardado se ejecuta sobre un diseño del
proyecto con la tabla de verdad escrita a mano aquí (no con el motor); una calculadora se
recalcula; el informe de un diseño se guarda; renombrar y borrar el proyecto los arrastra.
"""

from __future__ import annotations

import pytest
from test_dl12_validacion_oficial import dibujar

from academic_core.application.digital_proyectos import TIPOS_CONTENIDO, servicio
from academic_core.application.digital_seq import Diagrama
from academic_core.errors import ValidationError
from academic_core.infrastructure.database import Database

# A·B + C, escrita a mano (no calculada con el motor)
TABLA = """A,B,C,F
0,0,0,0
0,0,1,1
0,1,0,0
0,1,1,1
1,0,0,0
1,0,1,1
1,1,0,1
1,1,1,1"""

FSM = Diagrama(tipo="moore", entradas=["X"], salidas=["Y"], inicial="S0",
               estados={"S0": {"x": 0, "y": 0, "salida": "0"},
                        "S1": {"x": 100, "y": 0, "salida": "1"}},
               arcos=[{"origen": "S0", "destino": "S1", "condicion": "X", "salida": None},
                      {"origen": "S1", "destino": "S0", "condicion": "X'", "salida": None}])


@pytest.fixture
def entorno(tmp_path):
    db = Database(tmp_path / "c.db")
    s = servicio(db)
    s.crea_proyecto("P")
    return s, db


def _banco(d, tabla=TABLA):
    out = next(k for k, e in d.elements.items() if e["type"] == "OUTPUT")
    return {"entradas": ["A", "B", "C"], "salidas": [out], "csv": tabla.replace(",F", f",{out}")}


def test_cada_tipo_se_guarda_y_se_reabre(entorno):
    s, db = entorno
    d = dibujar("A*B + C", list("ABC"))
    s.guarda("P", "d", d)
    valores = {
        "expresion": "F = A*B + C\n  G = A => B",
        "banco_pruebas": _banco(d),
        "fsm": FSM,
        "informe": {"formato": "md", "texto": "# Hola"},
        "calculadora": {"calculadora": "bases", "valores": {"numero": "0.1", "destino": 2}},
    }
    assert set(valores) == set(TIPOS_CONTENIDO)
    for t, v in valores.items():
        s.guarda_contenido("P", t, "x", v)
    otro = servicio(db)                                   # otra instancia, misma base
    assert otro.contenidos("P") == sorted((t, "x") for t in valores)
    assert otro.abre_contenido("P", "expresion", "x") == "F = A*B + C\nG = A => B"
    assert otro.abre_contenido("P", "fsm", "x").a_json() == FSM.a_json()
    assert otro.abre_contenido("P", "banco_pruebas", "x") == valores["banco_pruebas"]
    assert otro.abre_contenido("P", "informe", "x") == valores["informe"]
    assert otro.abre_contenido("P", "calculadora", "x") == valores["calculadora"]
    # sustituir con el mismo nombre no duplica
    s.guarda_contenido("P", "expresion", "x", "A")
    assert s.abre_contenido("P", "expresion", "x") == "A"
    assert len(s.contenidos("P")) == 5


@pytest.mark.parametrize("tipo,valor", [
    ("otro", "A"), ("expresion", ""), ("expresion", "A +"), ("expresion", "F = A\nF = B"),
    ("expresion", 3), ("expresion", "\n".join(["A"] * 65)),
    ("fsm", "{roto"), ("fsm", {"schema": "otro"}),
    ("banco_pruebas", {"entradas": ["A"], "salidas": ["F"]}),
    ("banco_pruebas", {"entradas": ["A"], "salidas": ["F"], "csv": "A,F"}),
    ("banco_pruebas", {"entradas": ["A"], "salidas": ["F"], "csv": "A,G\n0,1"}),
    ("banco_pruebas", {"entradas": ["A"], "salidas": ["A"], "csv": "A\n0"}),
    ("banco_pruebas", {"entradas": [], "salidas": ["F"], "csv": "F\n0"}),
    ("banco_pruebas", "A,F\n0,1"),
    ("informe", {"formato": "pdf", "texto": "x"}), ("informe", {"formato": "md", "texto": " "}),
    ("informe", {"formato": "md"}), ("informe", {"formato": "md", "texto": "x" * 524289}),
    ("calculadora", {"calculadora": "no_existe", "valores": {}}),
    ("calculadora", {"calculadora": "bases", "valores": {"nada": 1}}),
    ("calculadora", {"calculadora": "bases", "valores": {"numero": [1]}}),
    ("calculadora", {"calculadora": "bases"}),
])
def test_lo_que_no_vale_para_su_tipo_no_se_guarda(entorno, tipo, valor):
    s, _ = entorno
    with pytest.raises(ValidationError):
        s.guarda_contenido("P", tipo, "x", valor)
    assert s.contenidos("P") == []


def test_contenido_alterado_falla_cerrado(entorno):
    s, db = entorno
    s.guarda_contenido("P", "expresion", "x", "A*B")
    cx = db.connect()
    cx.execute("UPDATE digital_project_items SET contenido='A+B'")
    cx.close()
    with pytest.raises(ValidationError, match="alterado"):
        s.abre_contenido("P", "expresion", "x")
    # sha coherente, pero no es la forma canónica (espacios de más)
    import hashlib
    t = "  A + B  "
    cx = db.connect()
    cx.execute("UPDATE digital_project_items SET contenido=?, sha=?",
               (t, hashlib.sha256(t.encode()).hexdigest()))
    cx.close()
    with pytest.raises(ValidationError, match="canónico"):
        s.abre_contenido("P", "expresion", "x")
    with pytest.raises(ValidationError):
        s.abre_contenido("P", "fsm", "nada")
    with pytest.raises(ValidationError):
        s.guarda_contenido("NO", "expresion", "x", "A")


def test_banco_guardado_se_ejecuta_sobre_un_diseno(entorno):
    s, _ = entorno
    bien, mal = dibujar("A*B + C", list("ABC")), dibujar("A + C", list("ABC"))
    s.guarda("P", "bien", bien)
    s.guarda("P", "mal", mal)
    s.guarda_contenido("P", "banco_pruebas", "tabla", _banco(bien))
    r = s.prueba("P", "tabla", "bien")
    assert (r.pasan, r.fallan) == (8, 0)
    s.guarda_contenido("P", "banco_pruebas", "tabla_mal", _banco(mal))
    r = s.prueba("P", "tabla_mal", "mal")
    # A + C difiere de A·B + C solo en A=1, B=0, C=0 (fila 4, contando desde 0)
    assert r.fallan == 1 and r.primer_fallo.vector.env == {"A": 1, "B": 0, "C": 0}


def test_calculadora_e_informe(entorno):
    s, _ = entorno
    s.guarda_contenido("P", "calculadora", "c",
                       {"calculadora": "bases", "valores": {"numero": "10", "origen": 10,
                                                            "destino": 2}})
    r = s.recalcula("P", "c")
    assert r.valor == "1010"
    d = dibujar("A*B + C", list("ABC"))
    s.guarda("P", "d", d)
    n = s.guarda_informe("P", "d", "md")
    assert n == "d.md"
    inf = s.abre_contenido("P", "informe", n)
    assert inf["formato"] == "md" and "Informe del circuito" in inf["texto"]
    with pytest.raises(ValidationError):
        s.guarda_informe("P", "no_existe")
    # una calculadora sobre el circuito usa el diseño del proyecto (A·B + C: 2 puertas de
    # 2 entradas, contadas a mano)
    s.guarda_contenido("P", "calculadora", "k", {"calculadora": "costes", "valores": {}})
    assert s.recalcula("P", "k", "d").valor.startswith("2 puertas, 4 entradas")
    with pytest.raises(ValidationError):
        s.recalcula("P", "k")                     # sin diseño no se puede
    assert s.recalcula("P", "c", "d").valor == "1010"     # la que no lo usa lo ignora


def test_renombrar_y_borrar_el_proyecto_arrastra_los_contenidos(entorno):
    s, db = entorno
    s.guarda_contenido("P", "expresion", "x", "A")
    s.renombra_proyecto("P", "Q")
    assert s.contenidos("Q") == [("expresion", "x")]
    with pytest.raises(ValidationError, match="contenidos"):
        s.borra_proyecto("Q")
    s.borra_contenido("Q", "expresion", "x")
    with pytest.raises(ValidationError):
        s.borra_contenido("Q", "expresion", "x")
    s.borra_proyecto("Q")
    cx = db.connect()
    assert cx.execute("SELECT COUNT(*) FROM digital_project_items").fetchone()[0] == 0
    cx.close()
