# SPDX-License-Identifier: MIT
"""Fase 2, tanda 1: campo ``latex`` en el paso común, traza 1.2 y adaptadores.

Qué cubre y con qué evidencia:

- ``Step.latex`` y ``Trace.add(latex=…)``: valor por defecto, tipo, límite de
  longitud y caracteres que rompen el formato clave-valor.
- Compatibilidad 1.1 ↔ 1.2. La evidencia **independiente** es una copia congelada
  del lector 1.1 (``tests/fixtures/pasos_latex/mathlab_trace_v1_1.py``, el
  ``trace.py`` del commit anterior a la tanda). Lee las trazas 1.2 con su propio
  código, no con el nuevo.
- Adaptadores de ``pasos_comunes`` con objetos reales de cada modelo: ningún
  campo con contenido se pierde y no se inventa LaTeX.

Qué no cubre: ningún productor emite todavía ``latex=`` (eso empieza en la tanda
de MathLab), y la vista KaTeX se prueba aparte (``test_latex_view.py``).
"""

from __future__ import annotations

import dataclasses
import importlib.util
import pathlib
import sys
from decimal import Decimal

import pytest

from academic_core.domain.circuits import pasos_comunes as PC
from academic_core.domain.circuits.mathlab import trace as TR
from academic_core.errors import ValidationError

FIXTURE_V11 = pathlib.Path(__file__).parent / "fixtures" / "pasos_latex" / "mathlab_trace_v1_1.py"

#: LaTeX con todo lo que el formato escapa (\, =, |, salto de línea) y lo que
#: KaTeX trata como especial ({, }, _, ^, &, %, #)
LATEX_DURO = r"\frac{a|b}{c} = \sqrt{x_1^2} \\ 50\,\% \& \#" + "\nsegunda línea\r"


def _lector_v11():
    spec = importlib.util.spec_from_file_location("mathlab_trace_v1_1", FIXTURE_V11)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # las dataclasses buscan su módulo en sys.modules
    spec.loader.exec_module(mod)
    assert mod.TRACE_VERSION == "1.1", "la copia congelada tiene que ser el lector 1.1"
    return mod


# --------------------------------------------------------------------------
# el campo
# --------------------------------------------------------------------------


def test_latex_vacio_por_defecto_es_no_migrado():
    t = TR.Trace()
    t.regla("r", "una regla", before="x^2", after="2x")
    assert t.steps[0].latex == ""


def test_add_guarda_el_latex_explicito():
    t = TR.Trace()
    t.regla("derivada.potencia", "regla de la potencia", before="x^2", after="2*x",
            latex=r"\frac{d}{dx}x^2 = 2x")
    assert t.steps[0].latex == r"\frac{d}{dx}x^2 = 2x"


def test_latex_que_no_es_texto_se_rechaza():
    t = TR.Trace()
    with pytest.raises(ValidationError, match="BAD_STEP"):
        t.regla("r", "una regla", latex=None)
    with pytest.raises(ValidationError, match="BAD_STEP"):
        t.regla("r", "una regla", latex=b"x")
    assert len(t) == 0


def test_latex_tiene_el_mismo_techo_que_los_demas_campos():
    t = TR.Trace()
    t.regla("r", "justo en el límite", latex="x" * TR.MAX_FIELD)
    with pytest.raises(ValidationError, match="EXPRESSION_LIMIT"):
        t.regla("r", "uno de más", latex="x" * (TR.MAX_FIELD + 1))
    assert len(t) == 1


def test_extend_conserva_el_latex():
    a, b = TR.Trace(), TR.Trace()
    a.regla("r1", "uno")
    b.regla("r2", "dos", latex=r"\alpha")
    a.extend(b)
    assert [s.latex for s in a] == ["", r"\alpha"]


def test_el_texto_plano_de_la_traza_no_cambia_con_latex():
    """``render`` es la vista de texto: el LaTeX no se cuela en ella."""
    con, sin = TR.Trace(), TR.Trace()
    con.regla("r", "regla", before="a", after="b", latex=r"\frac{1}{2}")
    sin.regla("r", "regla", before="a", after="b")
    for nivel in TR.LEVELS:
        assert con.render(nivel) == sin.render(nivel)


# --------------------------------------------------------------------------
# serialización 1.2
# --------------------------------------------------------------------------


def test_version_de_la_traza_es_1_2():
    assert TR.TRACE_VERSION == "1.2"


def test_ida_y_vuelta_con_latex_duro():
    t = TR.Trace()
    t.regla("r", "con latex", before="a=b", after="c|d", latex=LATEX_DURO)
    t.regla("r2", "sin latex")
    vuelta = TR.Trace.from_text(t.to_text())
    assert [s.latex for s in vuelta] == [LATEX_DURO, ""]
    assert vuelta.steps == t.steps


def test_un_paso_sin_latex_se_serializa_igual_que_en_1_1():
    """Sin LaTeX no aparece la clave: el cuerpo es idéntico al del escritor 1.1."""
    v11 = _lector_v11()
    nuevo, viejo = TR.Trace(), v11.Trace()
    for tr in (nuevo, viejo):
        tr.regla("derivada.producto", "regla del producto", before="a", after="b")
        tr.metodo("m", "método", why="porque sí", detail="paso")      # el nivel por defecto de un método ya no es el de 1.1 (POR_TIPO)
    cuerpo_nuevo = nuevo.to_text().split("\n", 1)[1]
    cuerpo_viejo = viejo.to_text().split("\n", 1)[1]
    assert cuerpo_nuevo == cuerpo_viejo
    assert "latex" not in cuerpo_nuevo


def test_el_lector_1_2_lee_trazas_1_1_escritas_por_el_codigo_1_1():
    v11 = _lector_v11()
    viejo = v11.Trace()
    viejo.regla("r", "regla", before="x=1", after="y|2", conditions=("x != 0",))
    viejo.hipotesis("h", "f continua", "se cumple")
    texto = viejo.to_text()
    assert texto.startswith("mathlab.trace 1.1")
    vuelta = TR.Trace.from_text(texto)
    assert [s.latex for s in vuelta] == ["", ""]
    assert [(s.rule, s.before, s.after, s.conditions) for s in vuelta] == \
        [(s.rule, s.before, s.after, s.conditions) for s in viejo]


def test_el_lector_1_1_lee_trazas_1_2_e_ignora_el_latex():
    """Compatibilidad hacia atrás real: lo comprueba el código 1.1, no el nuevo."""
    v11 = _lector_v11()
    t = TR.Trace()
    t.regla("r", "con latex", before="a", after="b", latex=LATEX_DURO)
    t.regla("r2", "sin latex", before="c", after="d")
    vuelta = v11.Trace.from_text(t.to_text())
    assert [(s.rule, s.label, s.before, s.after) for s in vuelta] == \
        [(s.rule, s.label, s.before, s.after) for s in t]
    assert not hasattr(vuelta.steps[0], "latex")


def test_una_traza_de_version_mayor_distinta_se_sigue_rechazando():
    with pytest.raises(ValidationError, match="VERSION_MISMATCH"):
        TR.Trace.from_text("mathlab.trace 2.0\n-\n")


# --------------------------------------------------------------------------
# adaptadores al modelo común
# --------------------------------------------------------------------------


def _textos_del_comun(s: TR.Step) -> str:
    partes = [s.rule, s.label, s.before, s.after, s.piece, s.why, *s.conditions]
    for m, r in s.alternatives:
        partes += [m, r]
    return "\n".join(partes)


def _sin_perdida(origen, comun: TR.Step, ignorar=(), latex=""):
    """Cada campo de texto con contenido del origen aparece en el paso común.

    ``latex``: el único LaTeX admitido. Es ``""`` para todos los adaptadores salvo el
    de E0.1, que desde la tanda MathLab-A traduce el texto del propio paso con
    ``latex_e01.paso`` (una tabla fija, no una invención).
    """
    todo = _textos_del_comun(comun)
    for f in dataclasses.fields(origen):
        if f.name in ignorar:
            continue
        v = getattr(origen, f.name)
        if isinstance(v, str) and v:
            assert v in todo, f"se pierde {f.name}={v!r}"
    assert comun.latex == latex, "un adaptador no inventa LaTeX"


def test_desde_symbolic_con_una_derivada_real():
    from academic_core.domain.circuits.symbolic import derive as SD
    from academic_core.domain.circuits.symbolic import expr as SP
    from academic_core.domain.circuits.symbolic.steps import StepLog

    log = StepLog()
    SD.differentiate(SP.parse("x^2*sin(x)"), "x", log)
    assert log.steps, "la derivada tiene que dejar pasos"
    comunes = [PC.desde_symbolic(s) for s in log.steps]
    from academic_core.domain.circuits.mathlab import latex_pasos_symbolic as latex_e01

    for s, c in zip(log.steps, comunes):
        _sin_perdida(s, c, latex=latex_e01.paso(s))
        assert c.index == s.index and c.uses == s.uses
        assert c.rule == f"e01.{s.rule}"


def test_desde_symbolic_coincide_con_el_mapeo_que_ya_usa_mathlab():
    """``calculators.py`` copia los pasos E0.1 con ``Trace.regla``; el adaptador da lo mismo."""
    from academic_core.domain.circuits.symbolic import derive as SD
    from academic_core.domain.circuits.symbolic import expr as SP
    from academic_core.domain.circuits.symbolic.steps import StepLog

    log = StepLog()
    SD.differentiate(SP.parse("x^3+x"), "x", log)
    t = TR.Trace()
    for step in log.steps:  # copia literal del bucle de mathlab/calculators.py
        t.regla(f"e01.{step.rule}", step.explanation or step.rule,
                before=step.before, after=step.after, piece=step.substitution,
                uses=step.uses)
    for a, b in zip(t.steps, (PC.desde_symbolic(s) for s in log.steps)):
        assert (a.kind, a.rule, a.label, a.before, a.after, a.piece, a.uses) == \
            (b.kind, b.rule, b.label, b.before, b.after, b.piece, b.uses)


def test_desde_paso_circuito_real():
    from academic_core.domain.circuits.circuits.latex_pasos import paso_a_latex
    from academic_core.domain.circuits.circuits.pasos import Hipotesis, Traza

    tz = Traza()
    tz.anade("ASSUME", "nodal", "diodo.on", antes="Vd = ?", despues="Vd = 0.7 V",
             sustitucion="Is = 1e-14", motivo="corriente positiva",
             motivo_no="mallas: más incógnitas", hipotesis=(Hipotesis("Id > 0"),),
             comprobacion="Id = 2 mA > 0", unidades="V")
    tz.anade("SOLVE", "nodal", "kcl", antes="G v = i", despues="v = 3 V")
    comunes = [PC.desde_paso_circuito(p, i) for i, p in enumerate(tz.pasos)]
    for p, c in zip(tz.pasos, comunes):
        _sin_perdida(p, c, latex=paso_a_latex(p))
    assert comunes[0].kind == TR.HIPOTESIS and comunes[1].kind == TR.REGLA
    assert any("Id > 0" in x for x in comunes[0].conditions)


def test_desde_paso_tutor_real():
    from academic_core.domain.circuits.circuits.latex_pasos import paso_a_latex
    from academic_core.domain.circuits.tutor.explicable import PasoE

    p = PasoE(3, "SOLVE", "nodal", "kcl", antes="a", despues="b", sustitucion="s",
              motivo="m", motivo_no="no", hipotesis=(("Id > 0", "CONFIRMADA"),),
              comprobacion="ok", unidades="A")
    c = PC.desde_paso_tutor(p)
    _sin_perdida(p, c, latex=paso_a_latex(p))
    assert c.index == 3
    assert "hipótesis: Id > 0 [CONFIRMADA]" in c.conditions


def test_desde_locus_real_conserva_datos_y_estado():
    from academic_core.domain.circuits.control import locus as LOC
    from academic_core.domain.circuits.control import tf as TF

    res = LOC.locus_steps(TF.make_tf((Decimal(1),), (Decimal(1), Decimal(3), Decimal(2), Decimal(0))))
    assert res.steps
    comunes = [PC.desde_locus(s, i) for i, s in enumerate(res.steps)]
    for s, c in zip(res.steps, comunes):
        # el estado no se pierde: va en ``kind`` (y en ``conditions`` si no es completed)
        _sin_perdida(s, c, ignorar=("status",))
        for k, v in s.datos.items():
            assert f"{k} = {v}" in c.conditions
        completo = getattr(s.status, "value", s.status) == "completed"
        assert (c.kind == TR.REGLA) == completo


def test_desde_locus_no_esconde_una_regla_no_producida():
    from academic_core.domain.circuits.control.errors import ControlStatus
    from academic_core.domain.circuits.control.locus import LocusStep

    c = PC.desde_locus(LocusStep("asintotas", "no hay asíntotas", {}, ControlStatus.UNSUPPORTED), 0)
    assert c.kind == TR.AVISO
    assert "estado: unsupported" in c.conditions


def test_desde_textos_y_a_comunes():
    lineas = ["Vbi = 0,7 V", "W = 1 µm"]
    assert [s.label for s in PC.desde_textos(lineas)] == lineas
    mezcla = PC.a_comunes(["uno", TR.Step(0, TR.REGLA, "r", "dos")])
    assert [s.label for s in mezcla] == ["uno", "dos"]


def test_a_comunes_rechaza_un_tipo_desconocido():
    with pytest.raises(TypeError, match="desconocido"):
        PC.a_comunes([object()])
