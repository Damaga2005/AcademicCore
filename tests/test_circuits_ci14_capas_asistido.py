# SPDX-License-Identifier: MIT
"""CI-14 (2026-11-28): capas del paso sobre el esquema (§16.3), modo asistido y pista graduada en
la interfaz (§16.4) y PDF del cuaderno (§16.7).

Oráculos: las sustituciones esperadas se escriben a mano a partir de la teoría (en superposición
una fuente de tensión anulada es un cortocircuito y una de corriente un abierto; en Thévenin se
anulan todas las independientes y se conservan las dependientes); las tensiones del modo asistido
se calculan aparte con ``Fraction`` (nudos a mano), no con el motor.
"""

from __future__ import annotations

import os
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.tutor import esquema as ES
from academic_core.domain.circuits.tutor.explicable import PasoE, desde_informe_dc

NET = "t\nV1 A 0 10\nR1 A B 1k\nR2 B 0 2k\nI1 0 B 1m\nR3 B C 1k\nR4 C 0 1k\n.end\n"
REFS = ["V1", "R1", "R2", "I1", "R3", "R4"]
NUDOS = ["0", "A", "B", "C"]


def _paso(**kw):
    base = dict(n=1, fase="SOLVE", metodo="X", regla="r")
    base.update(kw)
    return PasoE(**base)


def _explicable(metodo, objetivo="DC_OP", puerto=None):
    c = parse_spice(NET)[0]
    return desde_informe_dc(resolver_dc(c, objetivo, puerto, metodo))


# -- dominio --------------------------------------------------------------------------------

def test_superposicion_cada_subcircuito_anula_la_otra_fuente():
    e = _explicable("SUPERPOSICION")
    subs = [ES.capas_de_paso(p, REFS, NUDOS) for p in e.pasos if p.regla.startswith("subcircuito")]
    assert len(subs) == 2
    por_activa = {("I1" if "solo I1" in p.antes else "V1"): c
                  for p, c in zip([p for p in e.pasos if p.regla.startswith("subcircuito")], subs)}
    assert por_activa["I1"].sustituciones == {"V1": ES.CORTO_V}
    assert por_activa["I1"].roles["V1"] == "removed" and por_activa["I1"].roles["I1"] == "focus"
    assert por_activa["V1"].sustituciones == {"I1": ES.ABIERTO_I}
    assert por_activa["V1"].roles["I1"] == "removed"


def test_thevenin_anula_todas_las_independientes_y_conserva_las_dependientes():
    c = parse_spice("t\nV1 A 0 10\nR1 A B 1k\nI1 0 B 1m\nR2 B 0 1k\nE1 D 0 B 0 2\nR4 D C 1k\n"
                    "R5 C 0 1k\n.end\n")[0]
    e = desde_informe_dc(resolver_dc(c, "THEVENIN", ("C", "0"), None))
    p = next(p for p in e.pasos if "anuladas" in p.antes)
    capas = ES.capas_de_paso(p, ["V1", "R1", "I1", "R2", "E1", "R4", "R5"], ["0", "A", "B", "C", "D"])
    assert capas.sustituciones == {"V1": ES.CORTO_V, "I1": ES.ABIERTO_I}
    assert "E1" not in capas.sustituciones


def test_tipos_explicitos_mandan_sobre_la_letra_de_la_referencia():
    p = _paso(antes="fuentes independientes anuladas, dependientes conservadas")
    capas = ES.capas_de_paso(p, ["Vin", "Ibias", "Rx"], [], {"Vin": "I", "Ibias": "V"})
    assert capas.sustituciones == {"Vin": ES.ABIERTO_I, "Ibias": ES.CORTO_V}


def test_pequena_senal_fuentes_a_tierra_y_condensadores_en_corto():
    p = _paso(despues="Vcc y las fuentes DC a tierra AC; condensadores de acoplo y de desacoplo en "
                      "cortocircuito a la frecuencia de señal; el BJT por su modelo")
    capas = ES.capas_de_paso(p, ["VCC", "C1", "C2", "R1", "Q1"], ["b", "c"])
    assert capas.sustituciones == {"VCC": ES.TIERRA_AC, "C1": ES.CORTO_SENAL, "C2": ES.CORTO_SENAL}
    assert "R1" not in capas.roles


def test_referencia_con_en_cortocircuito_o_abierto():
    p = _paso(despues="C1 en cortocircuito; L2 en abierto; R10 en abierto")
    capas = ES.capas_de_paso(p, ["C1", "L2", "R1"], [])
    assert capas.sustituciones == {"C1": ES.CORTO, "L2": ES.ABIERTO}   # R10 no es R1


def test_sin_frase_reconocida_no_se_inventa_nada():
    p = _paso(despues="se aplica KCL en B: (V(B)-V(A))/R1 + V(B)/R2 = 0")
    capas = ES.capas_de_paso(p, REFS, NUDOS)
    assert capas.sustituciones == {} and set(capas.roles.values()) == {"focus"}
    assert set(capas.roles) == {"R1", "R2"} and set(capas.nudos) == {"A", "B"}


def test_referencia_que_no_esta_en_el_esquema_no_se_dibuja():
    p = _paso(antes="solo I9 activa; V9 se anula: 0 V es un cortocircuito")
    assert ES.capas_de_paso(p, REFS, NUDOS).sustituciones == {}


def test_hipotesis_del_paso_marcadas_por_estado():
    p = _paso(hipotesis=(("diodo en directa", "CONFIRMADA"), ("BJT en activa", "REFUTADA"),
                         ("linealidad", "SUPUESTA")))
    h = ES.capas_de_paso(p, [], []).hipotesis
    assert h == ("✔ diodo en directa", "✘ ⚠ BJT en activa", "⚠ supuesta: linealidad")


def test_texto_enorme_no_revienta():
    p = _paso(despues="V1 se anula: 0 V es un cortocircuito " + "x" * 100_000)
    assert ES.capas_de_paso(p, ["V1"], []).sustituciones == {"V1": ES.CORTO_V}


def test_servicio_capas_del_paso_valida_el_indice():
    from academic_core.application.circuits_tutor import CircuitTutorService
    from academic_core.errors import ValidationError
    svc = CircuitTutorService()
    inf = svc.resuelve_dc(NET, metodo=None)
    with pytest.raises(ValidationError):
        svc.capas_del_paso(inf, 0, REFS, NUDOS)
    with pytest.raises(ValidationError):
        svc.capas_del_paso(inf, True, REFS, NUDOS)
    d = svc.capas_del_paso(inf, 1, REFS, NUDOS)
    assert set(d) == {"roles", "sustituciones", "nudos", "hipotesis"}


# -- interfaz -------------------------------------------------------------------------------

PySide6 = pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def core(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "d"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


@pytest.fixture()
def panel(qapp, core):
    from academic_core.ui.circuits_tutor import TutorPanel
    c = parse_spice(NET)[0]
    capas = []
    p = TutorPanel(core.circuit_tutor, lambda: NET, referencias=lambda: [x.ref for x in c.components],
                   nudos=lambda: sorted(c.nets), capas=capas.append,
                   tipos=lambda: {x.ref: x.type for x in c.components})
    p.capas_recibidas = capas
    return p


def _tensiones_a_mano():
    """Nudos a mano: A = 10; B y C con KCL (G en mS): B: (B-10)/1 + B/2 + (B-C)/1 = 1;
    C: (C-B)/1 + C/1 = 0 → C = B/2 → B·(1 + 1/2 + 1/2) = 11 → B = 11/2, C = 11/4."""
    return {"V(A)": Fraction(10), "V(B)": Fraction(11, 2), "V(C)": Fraction(11, 4)}


def _dec(f: Fraction) -> str:
    """Las fracciones de la prueba tienen desarrollo decimal finito (denominadores 2ᵃ·5ᵇ)."""
    from decimal import Decimal
    return str(Decimal(f.numerator) / Decimal(f.denominator))


def test_cada_paso_entrega_sus_capas_al_lienzo(panel):
    panel.btn_explica.click()
    assert panel.capas_recibidas and set(panel.capas_recibidas[-1]) == {"roles", "sustituciones",
                                                                       "nudos", "hipotesis"}


def test_modo_asistido_metodo_incognitas_y_desvio(panel):
    panel.btn_explica.click()
    assert not panel.btn_asistido_ok.isEnabled()
    panel.btn_asistido.click()
    panel.asistido_metodo.setCurrentIndex(panel.asistido_metodo.findData("NODAL"))
    panel.btn_asistido_metodo.click()
    assert "✔ Válido: NODAL" in panel.asistido_out.toPlainText()
    ref = _tensiones_a_mano()
    vistos = 0
    for _ in range(20):                                   # tope: un fallo no cuelga la prueba
        if panel.asistida.siguiente is None:
            break
        k = panel.asistida.siguiente
        if k in ref:
            panel.asistido_valor.setText("1234")          # mal a propósito: se avisa y no avanza
            panel.btn_asistido_ok.click()
            assert f"Te desvías en {k}" in panel.asistido_out.toPlainText() and panel.asistida.siguiente == k
            panel.asistido_valor.setText(_dec(ref[k]))
            vistos += 1
        else:                                              # corrientes: del motor, no del oráculo
            panel.asistido_valor.setText(_dec(panel.asistida._ref[k]))
        panel.btn_asistido_ok.click()
    assert vistos == 3 and "Terminado" in panel.asistido_q.text() and "3 desvíos" in panel.asistido_q.text()
    assert not panel.btn_asistido_ok.isEnabled()


def test_modo_asistido_sin_circuito(qapp, core):
    from academic_core.ui.circuits_tutor import TutorPanel
    p = TutorPanel(core.circuit_tutor, lambda: None)
    p.empieza_asistido()
    assert "abre antes un circuito" in p.estado.text() and p.asistida is None


def test_pista_graduada_tres_niveles_y_penalizacion(panel):
    panel.btn_explica.click()
    factores = []
    for k in (1, 2, 3):
        panel.btn_pista.click()
        t = panel.asistido_out.toPlainText().splitlines()[-1]
        assert t.startswith(f"Pista {k}:")
        factores.append(t.rsplit("× ", 1)[1].rstrip(")"))
    assert factores == ["0.8", "0.5", "0"]
    assert "5.5" in panel.asistido_out.toPlainText()        # la pista 3 da la solución (V(B) = 11/2)
    assert not panel.btn_pista.isEnabled()
    panel.btn_explica.click()                               # otra explicación: pistas a cero
    assert panel.btn_pista.isEnabled() and panel.pistas_usadas == []


def test_cuaderno_a_pdf(panel, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    panel.btn_explica.click()
    panel.notas.setPlainText("notas para el PDF")
    ruta = tmp_path / "c.pdf"
    panel.exporta_a(str(ruta), "pdf")
    assert ruta.read_bytes()[:5] == b"%PDF-", panel.estado.text()
    import re
    texto = re.sub(r"\s+", " ", " ".join(pg.extract_text() for pg in pypdf.PdfReader(str(ruta)).pages))
    assert "notas para el PDF" in texto and "Convenciones declaradas" in texto
    assert panel.formato.findData("pdf") >= 0


def test_en_el_laboratorio_el_lienzo_recibe_roles_y_sustituciones(qtbot, core):
    from academic_core.ui.circuits import EngineeringPanel
    core.engineering.create_project("P")
    c = parse_spice(NET)[0]
    c.name = "sup"
    core.engineering.save_circuit("P", c)
    page = EngineeringPanel(core)
    qtbot.addWidget(page)
    page.resize(1300, 800)
    page.show()
    page.refresh_projects()
    page.projects.setCurrentRow(0)
    page.circuits.setCurrentRow(0)
    page.btn_tutor.click()
    d = page._dialogo_tutor
    d.panel.btn_explica.click()
    lienzo = page.schematic.canvas
    vistos = []
    for k in range(1, d.panel._n_pasos() + 1):
        d.panel.ve_paso(k)
        vistos.append((dict(lienzo.highlights), dict(lienzo.capas.get("sustitucion", {}))))
        esperado = {r.upper(): rol for r, rol in d.panel.ultimas_capas["roles"].items()}
        assert lienzo.highlights == esperado
    assert any(h for h, _s in vistos)                 # algún paso cita piezas
    if d.panel.informe.metodo == "SUPERPOSICION":     # el motor elige el método: solo si aplica
        assert any(s == {"V1": ES.CORTO_V} for _h, s in vistos)
    lienzo.grab()                                     # pinta con las capas puestas sin reventar
    d.close()


# -- reejecución fuera de DC lineal (§16.3) ----------------------------------------------------

def test_propaga_calculadora_bjt_pequena_senal():
    """gm = IC/VT: con IC doble, gm y |Av| se duplican (Av ∝ gm con ro ≫ RC… no exactamente: con ro
    = VA/IC finito, Av = −gm·(RC‖ro)). Oráculo a mano con Fraction y VT del motor (25,85 mV)."""
    from academic_core.application.circuits_tutor import CircuitTutorService
    from academic_core.domain.circuits.circuits.calc_dispositivos import calc_bjt_ps
    svc = CircuitTutorService()
    r = svc.propaga_calculo(calc_bjt_ps, {"ic": "1m", "beta": "100"}, {"ic": "2m"})
    nombres = {n for n, _a, _b in r["cambios"]}
    assert {"gm", "rpi", "ro", "Av"} <= nombres and r["verificada"]
    assert r["texto"].startswith("Con ic = 2m:")
    from decimal import Decimal
    from academic_core.domain.circuits.tutor.explicable import desde_resultado
    nuevo = {x.nombre: Decimal(x.valor) for x in desde_resultado(calc_bjt_ps("2m", "100")).resultados}
    vt = Decimal("0.02585")
    assert abs(nuevo["gm"] - Decimal("0.002") / vt) / nuevo["gm"] < Decimal("1e-3")   # VT del motor ±0,1 %
    rc, ro = Decimal(1000), Decimal(100) / Decimal("0.002")
    av = -(Decimal("0.002") / vt) * (rc * ro / (rc + ro))
    assert abs(nuevo["Av"] - av) / abs(av) < Decimal("1e-3")


def test_propaga_traza_e0_routh():
    """s⁴+2s³+3s²+4s+5: fila s¹ = (2·3−4)/2 = 1, s⁰… la columna 1, 2, 1, −6, 5 tiene 2 cambios
    (inestable). s³+2s²+3s+4: 2·3 = 6 > 4 → estable. Routh a mano, no el motor."""
    from academic_core.application.circuits_tutor import CircuitTutorService
    from academic_core.domain.execution import engineering_deep
    svc = CircuitTutorService()
    r = svc.propaga_calculo(engineering_deep.explain_routh, {"numerator": "1", "denominator": "1, 2, 3, 4, 5"},
                            {"denominator": "1, 2, 3, 4"})
    assert len(r["cambios"]) == 1
    n, antes, despues = r["cambios"][0]
    assert antes.startswith("UNSTABLE: 2") and despues.startswith("STABLE: 0")


def test_propaga_productor_rehusa_lo_que_no_es_entrada_y_lo_que_el_motor_no_resuelve():
    from academic_core.application.circuits_tutor import CircuitTutorService
    from academic_core.domain.circuits.circuits.calc_dispositivos import calc_bjt_ps
    from academic_core.errors import ValidationError
    svc = CircuitTutorService()
    with pytest.raises(ValidationError, match="no es una entrada"):
        svc.propaga_calculo(calc_bjt_ps, {"ic": "1m"}, {"vt": "26m"})
    with pytest.raises(ValidationError, match="el motor no resuelve"):
        svc.propaga_calculo(calc_bjt_ps, {"ic": "1m"}, {"ic": "-1m"})
    with pytest.raises(ValidationError, match="no se reproduce"):
        svc.propaga_calculo(calc_bjt_ps, {"ic": "x"}, {"ic": "1m"})
    with pytest.raises(ValidationError):
        svc.propaga_calculo("calc_bjt_ps", {"ic": "1m"}, {"ic": "2m"})
    with pytest.raises(ValidationError):
        svc.propaga_calculo(calc_bjt_ps, {"ic": "1m"}, {})
    r = svc.propaga_calculo(calc_bjt_ps, {"ic": "1m"}, {"ic": "1m"})
    assert r["cambios"] == [] and "ningún resultado cambia" in r["texto"]
