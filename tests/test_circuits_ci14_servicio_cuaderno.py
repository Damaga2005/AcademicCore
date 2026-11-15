# SPDX-License-Identifier: MIT
"""CI-14: servicio de tutor (niveles recordados, LLM restringido, preguntas), cuaderno (§16.7) y
pistas en la evidencia de maestría (§16.4)."""

from __future__ import annotations

import json
import zipfile
from decimal import Decimal
from io import BytesIO

import pytest

from academic_core.application.circuits_exercises import CircuitExercisesService
from academic_core.application.circuits_tutor import CircuitTutorService
from academic_core.application.mastery import MasteryService
from academic_core.domain.circuits.exercises.libro import EJEMPLOS
from academic_core.domain.circuits.tutor import cuaderno as CU
from academic_core.errors import ValidationError
from academic_core.infrastructure.academic_store import MasteryRepository, PersonalRepository
from academic_core.infrastructure.circuit_exercises import CircuitExercisesRepository
from academic_core.infrastructure.circuit_tutor import CircuitTutorRepository
from academic_core.infrastructure.database import Database
from academic_core.infrastructure.llm import LLMResponse, NullProvider, ProviderMetadata
from academic_core.infrastructure.repositories import AcademicRepository

NET = "div\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 2k\n.end\n"


class FakeLLM:
    def __init__(self, texto, disponible=True):
        self.texto, self.disponible, self.llamadas = texto, disponible, []

    def metadata(self):
        return ProviderMetadata("fake", "m", self.disponible)

    def generate(self, request):
        self.llamadas.append(request)
        return LLMResponse(self.texto, "fake", "m", 0, self.disponible, "" if self.disponible else "LLM_UNAVAILABLE")


@pytest.fixture
def db(tmp_path):
    return Database(tmp_path / "t.db")


@pytest.fixture
def svc(db):
    return CircuitTutorService(CircuitTutorRepository(db))


# -- explicar y niveles ---------------------------------------------------------------------

def test_explica_dc_y_acepta_las_tres_clases_de_traza(svc):
    r = svc.explica_dc(NET, "resumen")
    assert r["nivel"] == "resumen" and r["verificado_cifras"] and r["verificada_por_el_motor"]
    assert r["limite_de_modelo"]["depende"] is False and r["sello"].startswith("✔")
    from academic_core.domain.circuits.circuits import calc_dispositivos as D
    from academic_core.domain.execution import engineering_deep as dp
    assert svc.explica(D.calc_bjt_q("12 V", "47 kohm", "10 kohm", "2.2 kohm", "470 ohm"), "frase")["verificado_cifras"]
    assert svc.explica(dp.explica_routh("1", "1, 2, 3, 4, 5") if hasattr(dp, "explica_routh") else dp.explain_routh("1", "1, 2, 3, 4, 5"), "frase")["verificado_cifras"]
    with pytest.raises(ValidationError, match="no sé explicar"):
        svc.explica(42)
    with pytest.raises(ValidationError):
        svc.explica_dc("esto no es un netlist")
    with pytest.raises(ValidationError, match="nivel"):
        svc.explica_dc(NET, "mucho")


def test_el_nivel_se_elige_por_pregunta_y_se_recuerda_por_usuario(svc):
    assert svc.nivel_de("ana") == "pasos" and svc.nivel_de("") == "pasos"
    svc.fija_nivel("ana", "detallado")
    svc.fija_nivel("ana", "frase", "ej-1")
    assert svc.nivel_de("ana") == "detallado" and svc.nivel_de("ana", "ej-1") == "frase"
    assert svc.nivel_de("ana", "otra") == "detallado" and svc.nivel_de("luis") == "pasos"
    assert svc.explica_dc(NET, student_id="ana")["nivel"] == "detallado"
    assert svc.explica_dc(NET, student_id="ana", pregunta="ej-1")["nivel"] == "frase"
    assert svc.explica_dc(NET, nivel="resumen", student_id="ana")["nivel"] == "resumen"     # explícito manda
    svc.fija_nivel("ana", "resumen")                                                      # se actualiza
    assert svc.nivel_de("ana") == "resumen"
    for malo in (("", "pasos"), ("ana", "xx"), ("  ", "pasos")):
        with pytest.raises(ValidationError):
            svc.fija_nivel(*malo)


def test_el_nivel_persiste_entre_instancias(tmp_path):
    db = Database(tmp_path / "p.db")
    CircuitTutorService(CircuitTutorRepository(db)).fija_nivel("ana", "demostracion")
    assert CircuitTutorService(CircuitTutorRepository(Database(tmp_path / "p.db"))).nivel_de("ana") == "demostracion"
    sin_repo = CircuitTutorService()
    assert sin_repo.nivel_de("ana") == "pasos"
    with pytest.raises(ValidationError):
        sin_repo.fija_nivel("ana", "pasos")


# -- preguntas y LLM restringido ---------------------------------------------------------------

def test_sin_proveedor_lo_que_no_encaja_se_dice_que_no_se_puede(svc):
    inf = svc.resuelve_dc(NET)
    r = svc.pregunta(inf, "¿cuál es la capital de Francia?")
    assert r["origen"] == "ninguno" and r["texto"].startswith("No puedo responder")
    t = svc.pregunta(inf, "¿por qué usas nodos?")
    assert t["origen"] == "plantilla" and t["paso"] == 2 and t["verificada"]


def test_llm_se_usa_solo_si_hay_proveedor_y_su_texto_pasa_el_verificador(db):
    llm = FakeLLM("La tensión de salida V(OUT) es 6.667 V según el paso 6.")
    s = CircuitTutorService(CircuitTutorRepository(db), llm)
    inf = s.resuelve_dc(NET)
    r = s.pregunta(inf, "¿y qué hay del condensador?")
    assert r["origen"] == "llm" and r["verificada"] and "6.667" in r["texto"]
    ctx = json.loads(llm.llamadas[0].context)
    assert set(ctx) == {"titulo", "metodo", "pasos", "resultados", "hipotesis"}      # solo la traza
    assert "alumno" not in llm.llamadas[0].context.lower() and "student" not in llm.llamadas[0].context.lower()
    assert "NO calculas" not in llm.llamadas[0].task and "No calculas" in llm.llamadas[0].system_policy


@pytest.mark.parametrize("texto", [
    "La tensión es 99.9 V.",                               # cifra nueva
    "Por R9 pasan 3.333 mA.",                              # componente que no existe
    "Es el valor óptimo del divisor.",                     # óptimo sin certificar
    "La corriente es 3.333 uA.",                           # cifra con otra unidad
])
def test_un_texto_del_llm_con_cifras_o_nombres_nuevos_se_descarta(db, texto):
    s = CircuitTutorService(CircuitTutorRepository(db), FakeLLM(texto))
    r = s.pregunta(s.resuelve_dc(NET), "¿qué hay del condensador?")
    assert r["origen"] == "llm-descartado" and not r["verificada"] and "⚠ no verificada" in r["texto"]
    assert texto not in r["texto"] and "No puedo responder" in r["texto"]


def test_llm_no_disponible_o_vacio_o_contexto_enorme_cae_a_no_puedo_responder(db):
    for llm in (FakeLLM("algo", disponible=False), FakeLLM("   "), NullProvider()):
        s = CircuitTutorService(CircuitTutorRepository(db), llm)
        assert s.pregunta(s.resuelve_dc(NET), "¿y el condensador?")["origen"] == "ninguno"
    llm = FakeLLM("6.667 V")
    s = CircuitTutorService(CircuitTutorRepository(db), llm)
    assert s.pregunta(s.resuelve_dc(NET), "x" * 501)["origen"] == "ninguno" and llm.llamadas == []


def test_el_llm_nunca_recibe_la_pregunta_de_otro_tipo_si_hay_plantilla(db):
    llm = FakeLLM("6.667 V")
    s = CircuitTutorService(CircuitTutorRepository(db), llm)
    assert s.pregunta(s.resuelve_dc(NET), "¿por qué usas nodos?")["origen"] == "plantilla"
    assert llm.llamadas == []


# -- modos a través del servicio -------------------------------------------------------------------

def test_servicio_modos(svc):
    inf = svc.resuelve_dc(NET)
    s = svc.sesion_estudio(inf, 3)
    assert s.actual.id == "metodo"
    assert svc.pista(inf, 2)["penalizacion"] == "0.5" and svc.factor_maestria([1]) == "0.8"
    q = svc.que_pasaria_si(NET, "R2", factor=2, observable="OUT")
    assert q["sensibilidad_normalizada"].startswith("0.3333") and q["y_nuevo"].startswith("8")
    assert svc.compara_metodos(NET)["elegido_por_el_motor"] == "SERIE_PARALELO"
    assert svc.desafio_error(inf, 3).error_id
    assert svc.discrepancia("5.45", "5.4545", 3)["causa"] == "redondeo"
    for llamada in (lambda: svc.pista(inf, 9), lambda: svc.que_pasaria_si(NET, "R9", factor=2),
                    lambda: svc.factor_maestria([7]), lambda: svc.sesion_estudio(inf, 0),
                    lambda: svc.discrepancia("x", "1")):
        with pytest.raises(ValidationError):
            llamada()


# -- cuaderno -------------------------------------------------------------------------------------

def test_cuaderno_guardar_listar_cargar_borrar(svc):
    inf = svc.resuelve_dc(NET)
    c = svc.crea_cuaderno(inf, enunciado="Un divisor.", esquema=NET, nivel="detallado", notas="ojo con R2")
    assert svc.guarda_cuaderno("ana", c) == {"id": c.digest, "nuevo": True}
    assert svc.guarda_cuaderno("ana", c)["nuevo"] is False and len(svc.cuadernos("ana")) == 1
    assert svc.cuadernos("luis") == []
    assert svc.carga_cuaderno("ana", c.digest) == c
    with pytest.raises(ValidationError):
        svc.carga_cuaderno("luis", c.digest)
    assert svc.borra_cuaderno("ana", c.digest) and not svc.borra_cuaderno("ana", c.digest)
    c2 = svc.crea_cuaderno(inf, enunciado="Otro", notas="n")
    assert c2.digest != c.digest


def test_cuaderno_incluye_las_convenciones_en_cabecera_y_marca_las_supuestas(svc):
    inf = svc.resuelve_dc(NET)
    c = svc.crea_cuaderno(inf, convenciones=(("amplitud", "eficaz"), ("temperatura", "290 K")))
    md = svc.exporta_cuaderno(c, "md")
    assert md.index("## Convenciones declaradas") < md.index("## Enunciado") < md.index("## Resolución (nivel")
    assert "| amplitud | eficaz | declarada |" in md and "| temperatura | 290 K | declarada |" in md
    assert "| fasor | e^{+jωt} | supuesta (por defecto) |" in md
    assert dict((k, d) for k, _v, d in c.convenciones)["amplitud"] is True


def test_cuaderno_exporta_los_cuatro_formatos_y_rehusa_los_demas(svc):
    c = svc.crea_cuaderno(svc.resuelve_dc(NET), enunciado="Un divisor.", esquema=NET, notas="mis notas")
    md, html, tex = (svc.exporta_cuaderno(c, f) for f in ("md", "html", "latex"))
    assert "Mis" not in md and "mis notas" in md and "```spice" in md and "V(OUT) = 6.667 V" in md
    assert html.lstrip().lower().startswith("<!doctype html") or "<html" in html.lower()
    assert "mis notas" in html and "\\begin{document}" in tex or "\\documentclass" in tex
    docx = svc.exporta_cuaderno(c, "docx")
    assert isinstance(docx, bytes) and zipfile.is_zipfile(BytesIO(docx))
    with zipfile.ZipFile(BytesIO(docx)) as z:
        xml = z.read("word/document.xml").decode()
    assert "Convenciones declaradas" in xml and "mis notas" in xml
    with pytest.raises(ValidationError, match="formatos"):
        svc.exporta_cuaderno(c, "pdf")
    assert svc.exporta_cuaderno(c, "md") == svc.exporta_cuaderno(c, "md")              # determinista
    assert svc.exporta_cuaderno(c, "docx") == svc.exporta_cuaderno(c, "docx")


def test_cuaderno_con_explicacion_no_verificada_lo_avisa(svc, monkeypatch):
    from academic_core.domain.circuits.tutor import niveles as NV
    monkeypatch.setattr(NV, "_frase", lambda e: "Es 12345 V.")
    c = svc.crea_cuaderno(svc.resuelve_dc(NET), nivel="frase")
    assert not c.verificado_cifras
    md = svc.exporta_cuaderno(c, "md")
    assert "no pasó el verificador de cifras" in md and "[traza cruda]" in md and "Es 12345 V" not in md


def test_cuaderno_limites():
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.circuits.spice import parse_spice
    from academic_core.domain.circuits.tutor import explicable as X
    e = X.desde_informe_dc(resolver_dc(parse_spice(NET)[0]))
    for kw in (dict(titulo="x" * 201), dict(enunciado="x" * (CU.MAX_ENUNCIADO + 1)),
               dict(notas="x" * (CU.MAX_NOTAS + 1)), dict(esquema=5), dict(notas=None)):
        with pytest.raises(CU.CuadernoInvalido):
            CU.crea(e, **kw)
    with pytest.raises(Exception):
        CU.crea(e, nivel="mucho")


# -- pistas y maestría --------------------------------------------------------------------------

@pytest.fixture
def mundo(tmp_path):
    db = Database(tmp_path / "m.db")
    ac, pe = AcademicRepository(db), PersonalRepository(db)
    ej = CircuitExercisesService(CircuitExercisesRepository(db))
    ej.registra_conceptos(ac, pe)
    return MasteryService(repo=MasteryRepository(db), academic=ac, personal=pe), ej


LIBRO = next(e for e in EJEMPLOS if e["id"] == "libro/divisor-sin-carga")


def test_pista_3_no_da_evidencia_ni_a_favor_ni_en_contra(mundo):
    m, ej = mundo
    ok = ej.evidencia(LIBRO, {"vo": "4.95 V"}, student_id="a", session_id="s1", assessment_id="q", pistas={"vo": 3})
    mal = ej.evidencia(LIBRO, {"vo": "1 V"}, student_id="a", session_id="s2", assessment_id="q", pistas={"vo": 3})
    for ev in (ok, mal):
        assert ev.items[0].is_correct is None and ev.items[0].reason == "hint_level_3" and ev.items[0].ratio == 0
        assert m.apply_evidence(ev)["applied"] == 0


def test_pista_2_un_acierto_deja_de_contar_y_un_fallo_sigue_contando(mundo):
    m, ej = mundo
    ok = ej.evidencia(LIBRO, {"vo": "4.95 V"}, student_id="a", session_id="s1", assessment_id="q", pistas={"vo": 2})
    assert ok.items[0].is_correct is None and ok.items[0].ratio == Decimal("0.5") and m.apply_evidence(ok)["applied"] == 0
    mal = ej.evidencia(LIBRO, {"vo": "1 V"}, student_id="a", session_id="s2", assessment_id="q", pistas={"vo": 2})
    assert mal.items[0].is_correct is False and m.apply_evidence(mal)["applied"] == 1


def test_pista_1_mantiene_el_veredicto_y_escala_la_puntuacion(mundo):
    m, ej = mundo
    ok = ej.evidencia(LIBRO, {"vo": "4.95 V"}, student_id="a", session_id="s1", assessment_id="q", pistas={"vo": 1})
    assert ok.items[0].is_correct is True and ok.items[0].score == Decimal("0.8") and ok.items[0].ratio == Decimal("0.8")
    assert m.apply_evidence(ok)["applied"] == 1


def test_sin_pistas_todo_igual_y_pistas_invalidas_se_rehusan(mundo):
    _m, ej = mundo
    a = ej.evidencia(LIBRO, {"vo": "4.95 V"}, student_id="a", session_id="s", assessment_id="q")
    b = ej.evidencia(LIBRO, {"vo": "4.95 V"}, student_id="a", session_id="s", assessment_id="q", pistas={"vo": 0})
    assert a.items[0].is_correct is True and a == b
    for malo in ({"nope": 1}, {"vo": 4}, {"vo": "2"}, {"vo": True}):
        with pytest.raises(ValidationError):
            ej.evidencia(LIBRO, {"vo": "4.95 V"}, student_id="a", session_id="s", assessment_id="q", pistas=malo)
