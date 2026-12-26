# SPDX-License-Identifier: MIT
"""CI-15 §18.1: etiqueta de laboratorio, adjuntos del proyecto (cuadernos, ejercicios
resueltos, informes y bancos de medida) y verificación al abrir el proyecto.

Oráculos independientes: SQL directo sobre `engineering_projects.lab` y
`circuit_project_items`; el sha256 se recalcula en el test con `hashlib`; el banco de medida
es una sesión `f8n-lab/1` escrita por el serializador propio del laboratorio virtual (no por el
código de adjuntos); los cuadernos y los intentos los escriben sus servicios de CI-13/CI-14.

Límites: los adjuntos son **copias** (editar el original no actualiza la copia); la
interfaz de selección está en `test_circuits_ci15_archivos.py`.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3

import pytest

from academic_core.domain.circuits.circuits import proyecto_bundle as PB
from academic_core.domain.circuits.circuits import proyecto_items as PI
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.simulacion import Analisis
from academic_core.domain.circuits.units import parse_quantity as q


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


@pytest.fixture()
def svc(core):
    s = core.engineering
    s.create_project("P")
    c = Circuit("div")
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    s.save_circuit("P", c)
    return s


def _sql(svc, consulta, *args):
    cx = sqlite3.connect(svc.repo.db.path)
    try:
        return cx.execute(consulta, args).fetchall()
    finally:
        cx.close()


def _cuaderno_json() -> str:
    from academic_core.application.circuits_tutor import _cuaderno_a_dict
    from academic_core.domain.circuits.tutor import cuaderno as CU
    cu = CU.Cuaderno("Divisor", "Calcula Vout", "", "pasos", "Vout = 10/3 V", "sello-x",
                     (("Vout", "3.33 V"),), (("R ideales", "supuesto"),),
                     (("signo", "pasivo", True),), "nota", "traza", True)
    return json.dumps(_cuaderno_a_dict(cu), sort_keys=True)


def _dibujo_json() -> str:
    from academic_core.application.circuit_examples import example
    text, sketch, asks = example("divisor")
    return json.dumps({"version": 1, "text": text, "sketch": sketch.to_dict(), "asks": [asks]})


def _banco_json() -> str:
    from f8n_lab_common import add_ok, new_session, op_definition, voltmeter
    from academic_core.domain.circuits.lab import MeasurementSpec, VoltageProbe, run_experiment
    from academic_core.domain.circuits.lab.run import execute_run
    from academic_core.domain.circuits.lab.serialize import dumps_session, experiment_id
    s = new_session()
    d = op_definition(probes=(("v", VoltageProbe("out", "0")),),
                      instruments=(voltmeter("m", "v"),),
                      measurements=(("mx", MeasurementSpec("dc_value", "v")),))
    s = add_ok(s, d)
    s, run = run_experiment(s, experiment_id(d, s.circuit))
    pay = {}
    for rec in s.records:
        for r in rec.runs:
            idx = int(r.run_id.split("#")[1])
            pay[r.run_id] = execute_run(s.circuit, d, r.experiment_id, idx, s.session_id)[1]
    return dumps_session(s, pay)


def _ejercicio_json() -> str:
    return json.dumps({"digest": "d1", "correccion_digest": "c1", "plantilla": "divisor",
                       "nivel": 2, "veredicto": "correcto", "puntos": "3", "total": "3",
                       "errores": ["e1"], "pasos_fallados": []}, sort_keys=True)


CONTENIDOS = {"cuaderno": _cuaderno_json, "ejercicio": _ejercicio_json,
              "informe": lambda: "# Informe\nVout = 3.33 V\n", "banco_medida": _banco_json, "dibujo": _dibujo_json}


# ---------------------------------------------------------------------------------------
# Etiqueta de laboratorio (migración 031)
# ---------------------------------------------------------------------------------------
def test_todo_proyecto_nuevo_lleva_la_etiqueta_circuits(svc):
    assert svc.etiqueta_de("P") == "circuits"
    assert _sql(svc, "SELECT lab FROM engineering_projects WHERE name='P'") == [("circuits",)]
    assert svc.repo.projects_of_lab("circuits") == ["P"]
    assert svc.repo.projects_of_lab("otro") == []
    with pytest.raises(ValueError):
        svc.etiqueta_de("no existe")


def test_la_etiqueta_sobrevive_a_renombrar_duplicar_e_importar(svc):
    svc.rename_project("P", "P2")
    svc.duplicate_project("P2", "P3")
    texto = svc.exportar_proyecto("P2")
    svc.importar_proyecto(texto, "P4")
    for n in ("P2", "P3", "P4"):
        assert _sql(svc, "SELECT lab FROM engineering_projects WHERE name=?", n) == [("circuits",)]


# ---------------------------------------------------------------------------------------
# Adjuntos
# ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("clase", PI.CLASES)
def test_cada_clase_se_adjunta_se_lee_y_su_sha_es_el_de_hashlib(svc, clase):
    contenido = CONTENIDOS[clase]()
    assert svc.adjunta("P", clase, "ref-1", "título", contenido) is True
    (it,) = svc.adjuntos("P", clase)
    assert it["contenido"] == contenido
    assert it["sha"] == hashlib.sha256(contenido.encode()).hexdigest()
    assert _sql(svc, "SELECT kind, ref, sha FROM circuit_project_items") == \
        [(clase, "ref-1", it["sha"])]
    assert svc.verifica_adjuntos("P") == {(clase, "ref-1"): "OK"}


def test_el_dominio_sin_el_lector_del_laboratorio_rehusa_un_banco_de_medida(svc):
    """Regla de dependencias: el dominio de Circuitos no importa `lab`; el lector del banco lo
    inyecta la aplicación y **sin él se rehúsa** (falla cerrado, no se acepta a ciegas)."""
    banco = _banco_json()
    with pytest.raises(EntradaInvalida, match="no hay lector"):
        PI.valida("banco_medida", "r", "t", banco)
    assert PI.valida("banco_medida", "r", "t", banco, {"banco_medida": lambda c: None})["sha"]
    svc.adjunta("P", "banco_medida", "r", "t", banco)
    texto = svc.exportar_proyecto("P")
    with pytest.raises(EntradaInvalida, match="no hay lector"):
        PB.lee(texto)                                    # el dominio solo, sin lector inyectado
    assert PB.lee(texto, None, {"banco_medida": lambda c: None})["items"]
    assert svc.importar_proyecto(texto, "Q")["adjuntos"] == 1         # el servicio sí lo inyecta
    # y un banco que NO carga, aunque su sha y la huella del fichero estén bien recalculados
    from academic_core.domain.circuits.circuits import formato as F
    doc = json.loads(texto)
    doc["items"][0]["contenido"] = json.dumps({"schema": "f8n-lab/9"})
    doc["items"][0]["sha"] = PI.sha_de(doc["items"][0]["contenido"])
    doc.pop("digest")
    doc["digest"] = F.digest_de(doc)
    with pytest.raises(EntradaInvalida, match="banco de medida"):
        svc.importar_proyecto(F.json_canonico(doc), "Z")
    assert svc.repo.get_project("Z") is None


def test_el_mismo_ref_reemplaza_y_otro_ref_no(svc):
    assert svc.adjunta("P", "informe", "r", "t", "uno") is True
    assert svc.adjunta("P", "informe", "r", "t", "dos") is False
    assert svc.adjunta("P", "informe", "s", "t", "tres") is True
    assert [i["contenido"] for i in svc.adjuntos("P", "informe")] == ["dos", "tres"]
    assert svc.quita_adjunto("P", "informe", "r") is True
    assert svc.quita_adjunto("P", "informe", "r") is False


@pytest.mark.parametrize("clase,contenido", [
    ("cuaderno", "no es json"), ("cuaderno", "[]"), ("cuaderno", "{}"),
    ("cuaderno", json.dumps({"titulo": 1})),
    ("ejercicio", "no es json"), ("ejercicio", "{}"),
    ("ejercicio", json.dumps({"digest": "d", "correccion_digest": "c", "plantilla": "p",
                              "nivel": "2", "veredicto": "v", "puntos": "1", "total": "1",
                              "errores": [], "pasos_fallados": []})),
    ("ejercicio", json.dumps({"digest": "d", "correccion_digest": "c", "plantilla": "p",
                              "nivel": True, "veredicto": "v", "puntos": "1", "total": "1",
                              "errores": [], "pasos_fallados": []})),
    ("ejercicio", json.dumps({"digest": "d", "correccion_digest": "c", "plantilla": "p",
                              "nivel": 1, "veredicto": "v", "puntos": "1", "total": "1",
                              "errores": [1], "pasos_fallados": []})),
    ("informe", ""), ("informe", "   \n"), ("informe", "a\x00b"),
    ("banco_medida", "no es json"), ("banco_medida", "{}"), ("dibujo", "{}"), ("dibujo", '{"version": 1, "text": "", "sketch": []}'),
    ("banco_medida", json.dumps({"schema": "f8n-lab/9"})),
])
def test_un_contenido_invalido_se_rechaza_sin_guardar_nada(svc, clase, contenido):
    with pytest.raises(EntradaInvalida):
        svc.adjunta("P", clase, "r", "t", contenido)
    assert svc.adjuntos("P") == []


@pytest.mark.parametrize("campo,valor", [
    ("kind", "otra"), ("ref", ""), ("ref", "x" * 201), ("ref", "a\nb"),
    ("titulo", "x" * 201), ("titulo", "a\tb"),
])
def test_clase_referencia_y_titulo_se_validan(svc, campo, valor):
    args = {"kind": "informe", "ref": "r", "titulo": "t"}
    args[campo] = valor
    with pytest.raises(EntradaInvalida):
        svc.adjunta("P", args["kind"], args["ref"], args["titulo"], "texto")
    assert svc.adjuntos("P") == []


def test_contenido_demasiado_grande_y_proyecto_inexistente(svc):
    with pytest.raises(EntradaInvalida):
        svc.adjunta("P", "informe", "r", "t", "x" * (PI.MAX_CONTENIDO + 1))
    with pytest.raises(ValueError):
        svc.adjunta("nada", "informe", "r", "t", "texto")
    with pytest.raises(ValueError):
        svc.adjuntos("P", "otra")


def test_desde_el_cuaderno_y_el_intento_guardados_por_ci13_y_ci14(core, svc):
    from academic_core.domain.circuits.tutor import cuaderno as CU
    cu = CU.Cuaderno("Divisor", "enun", "", "pasos", "expl", "sello", (("Vout", "3 V"),), (),
                     (), "nota", "traza", True)
    core.circuit_tutor.guarda_cuaderno("alumno", cu)
    assert svc.adjunta_cuaderno_guardado("P", "alumno", cu.digest) is True
    (it,) = svc.adjuntos("P", "cuaderno")
    assert it["ref"] == cu.digest and json.loads(it["contenido"])["titulo"] == "Divisor"
    core.circuit_exercises.repo.registra_intento("alumno", "dg", "cd", "divisor", 2, "correcto",
                                                  "3", "3", ["e1"], [])
    assert svc.adjunta_intento_guardado("P", "alumno", "dg", "cd") is True
    (ej,) = svc.adjuntos("P", "ejercicio")
    d = json.loads(ej["contenido"])
    assert d["nivel"] == 2 and d["errores"] == ["e1"] and ej["ref"] == "dg:cd"
    with pytest.raises(ValueError):
        svc.adjunta_cuaderno_guardado("P", "otro-alumno", cu.digest)
    with pytest.raises(ValueError):
        svc.adjunta_intento_guardado("P", "alumno", "dg", "no")


# ---------------------------------------------------------------------------------------
# El fichero de proyecto lleva los adjuntos
# ---------------------------------------------------------------------------------------
def _con_todo(svc):
    for clase in PI.CLASES:
        svc.adjunta("P", clase, f"r-{clase}", f"t {clase}", CONTENIDOS[clase]())


def test_exportar_e_importar_conserva_los_adjuntos_byte_a_byte(svc):
    _con_todo(svc)
    texto = svc.exportar_proyecto("P")
    assert json.loads(texto)["items"]
    res = svc.importar_proyecto(texto, "Q")
    assert res["adjuntos"] == len(PI.CLASES)
    assert svc.adjuntos("Q") == svc.adjuntos("P")
    assert json.loads(svc.exportar_proyecto("Q"))["items"] == json.loads(texto)["items"]


def test_un_proyecto_sin_adjuntos_no_lleva_la_clave_y_su_formato_no_cambia(svc):
    texto = svc.exportar_proyecto("P")
    assert "items" not in json.loads(texto)
    assert PB.lee(texto)["items"] == []
    # el digest de siempre: un fichero anterior (sin `items`) sigue siendo válido
    assert json.loads(texto)["digest"]


def test_la_copia_y_el_renombrado_llevan_los_adjuntos_y_borrar_se_niega(svc):
    _con_todo(svc)
    svc.duplicate_project("P", "D")
    assert svc.adjuntos("D") == svc.adjuntos("P")
    svc.rename_project("D", "E")
    assert len(svc.adjuntos("E")) == len(PI.CLASES) and svc.adjuntos("D") == []
    from academic_core.infrastructure.repositories import IntegrityError
    svc.delete_circuit("P", "div")
    with pytest.raises(IntegrityError, match="attachments"):
        svc.repo.delete_project("P")
    for clase in PI.CLASES:
        svc.quita_adjunto("P", clase, f"r-{clase}")
    svc.repo.delete_project("P")


@pytest.mark.parametrize("cambio", [
    lambda d: d["items"][0].__setitem__("contenido", "otro"),            # sha no casa
    lambda d: d["items"][0].__setitem__("sha", "0" * 64),
    lambda d: d["items"].append(dict(d["items"][0])),                    # repetido
    lambda d: d["items"][0].__setitem__("kind", "otra"),
    lambda d: d["items"][0].pop("sha"),
    lambda d: d.__setitem__("items", "no es lista"),
    lambda d: d["items"][0].__setitem__("extra", 1),
])
def test_adjuntos_alterados_en_el_fichero_se_rechazan_aunque_la_huella_se_recalcule(svc, cambio):
    from academic_core.domain.circuits.circuits import formato as F
    svc.adjunta("P", "informe", "r", "t", "texto")
    doc = json.loads(svc.exportar_proyecto("P"))
    cambio(doc)
    doc.pop("digest")
    doc["digest"] = F.digest_de(doc)                    # el atacante recalcula la huella
    with pytest.raises(EntradaInvalida):
        PB.lee(F.json_canonico(doc))
    assert svc.repo.get_project("X") is None


def test_el_fichero_con_adjuntos_alterado_sin_recalcular_la_huella_se_rechaza(svc):
    svc.adjunta("P", "informe", "r", "t", "texto")
    texto = svc.exportar_proyecto("P").replace("texto", "otro!")
    with pytest.raises(EntradaInvalida):
        PB.lee(texto)


# ---------------------------------------------------------------------------------------
# Abrir un proyecto verifica las huellas
# ---------------------------------------------------------------------------------------
def test_abrir_verifica_resultados_y_adjuntos_y_solo_coincide_da_limpio(svc):
    r = svc.abre_proyecto("P")
    assert r["etiqueta"] == "circuits" and r["limpio"] is True and r["resultados"] == {}
    g = svc.guarda_resultado("P", "div", Analisis("OP"))
    svc.adjunta("P", "informe", "r", "t", "texto")
    r = svc.abre_proyecto("P")
    assert r["resultados"] == {"COINCIDE": 1} and r["adjuntos"] == 1 and r["limpio"] is True
    assert r["detalle"][g.digest].coincide


def test_abrir_detecta_un_adjunto_alterado_en_la_base(svc):
    svc.adjunta("P", "informe", "r", "t", "texto")
    cx = sqlite3.connect(svc.repo.db.path)
    cx.execute("UPDATE circuit_project_items SET contenido='manipulado'"); cx.commit(); cx.close()
    r = svc.abre_proyecto("P")
    assert r["limpio"] is False and r["adjuntos_alterados"] == [("informe", "r")]
    assert svc.verifica_adjuntos("P")[("informe", "r")].startswith("ALTERADO")


def test_abrir_un_resultado_con_el_circuito_cambiado_no_es_limpio(svc):
    svc.guarda_resultado("P", "div", Analisis("OP"))
    nuevo = Circuit("div")
    nuevo.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    nuevo.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    nuevo.add(Component("R2", "R", q("9 kohm"), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    svc.save_circuit("P", nuevo)
    r = svc.abre_proyecto("P")
    assert r["resultados"] == {"CIRCUITO_CAMBIADO": 1} and r["limpio"] is False


def test_abrir_un_resultado_alterado_no_es_limpio(svc):
    svc.guarda_resultado("P", "div", Analisis("OP"))
    cx = sqlite3.connect(svc.repo.db.path)
    cx.execute("UPDATE circuit_results SET payload=replace(payload,'tipo','tipX')")
    cx.commit(); cx.close()
    r = svc.abre_proyecto("P")
    assert r["resultados"] == {"ALTERADO": 1} and r["limpio"] is False


def test_abrir_un_proyecto_que_no_existe_falla(svc):
    with pytest.raises(ValueError):
        svc.abre_proyecto("nada")


# ---------------------------------------------------------------------------------------
# Etiqueta `engcalc/6.0` (lo guardado con etiquetas anteriores se lee siempre)
# ---------------------------------------------------------------------------------------
def test_un_calculo_guardado_con_engcalc_6_0_se_lee_y_viaja_en_el_proyecto(svc):
    cx = sqlite3.connect(svc.repo.db.path)
    cx.execute("INSERT INTO calculations(digest, project, circuit, name, equation, inputs,"
               " value, unit, engine, timestamp) VALUES (?,?,?,?,?,?,?,?,?,?)",
               ("d" * 64, "P", "div", "Vout", "V*R2/(R1+R2)", "{}", "10/3", "V",
                "engcalc/6.0", "2026-01-01T00:00:00+00:00"))
    cx.commit(); cx.close()
    assert svc.repo.calculations_of("P")[0]["engine"] == "engcalc/6.0"
    texto = svc.exportar_proyecto("P")
    svc.importar_proyecto(texto, "Q")
    assert _sql(svc, "SELECT engine FROM calculations WHERE project='Q'") == []   # por digest
    otra = _sql(svc, "SELECT engine FROM calculations WHERE digest=?", "d" * 64)
    assert otra == [("engcalc/6.0",)]
    assert json.loads(texto)["calculations"][0]["engine"] == "engcalc/6.0"
