"""Los dos observadores del paso a paso recogen lo mismo; el de 3.12+ no pierde pasos en bucles largos."""

import copy
import sys

import pytest

from academic_core.domain.circuits.physics import guia, simbolos_nombres, sustituciones
from academic_core.domain.circuits.physics.calculadoras import OPERACIONES, calcular
from academic_core.domain.circuits.physics.contrato import Trace, normalizar_entradas
from academic_core.domain.circuits.physics.muestras import MUESTRAS


def _pasos(op, umbral):
    entrada = normalizar_entradas(copy.deepcopy(MUESTRAS[op]))
    recogidos = sustituciones._observar(OPERACIONES[op], entrada, Trace(), umbral)
    return [(p["nombre"], p["expresion"], p["resultado"], p["latex"]) for p in recogidos]


@pytest.mark.skipif(not hasattr(sys, "monitoring"), reason="sys.monitoring es de Python 3.12")
def test_con_monitoring_salen_los_mismos_pasos_que_con_settrace():
    for op in MUESTRAS:
        viejo, nuevo = _pasos(op, 0), _pasos(op, None)
        siguientes = iter(nuevo)
        # settrace se rinde a las 20 000 líneas: ahí monitoring puede dar pasos de más, nunca de menos
        assert all(p in siguientes for p in viejo), op


def test_las_comprobaciones_van_aparte_y_los_indices_se_sustituyen():
    def desarrollo(op):
        return calcular({"operacion": op, "entrada": copy.deepcopy(MUESTRAS[op])}).desarrollo().steps

    pasos = {s.label: s for s in desarrollo("integrar_aceleracion_1d")}
    assert "Cálculo de a" in pasos and "Cálculo de v" not in pasos  # v ya sale en la fórmula del motor
    assert not [p for p in pasos if "vuelta" in p]                  # las cuentas de dentro de la comprobación no son del problema
    # a es resultado; el paso h y la aceleración numérica solo sirven al sello
    etiquetas = [s.label for s in desarrollo("dinamica_inversa_analitica")]
    assert not [e for e in etiquetas if e.startswith("Cálculo de h")]
    assert {"Comprobación: cálculo de h paso", "Comprobación: cálculo de aₙᵤₘ"} <= set(etiquetas)
    assert etiquetas.index("Cálculo de a") < etiquetas.index("Comprobación: cálculo de h paso")
    # ts[-1] - ts[0] se escribe con sus números
    delta = next(s for s in desarrollo("analisis_datos_discretos_1d") if s.label == "Cálculo de Δtₜₒₜ")
    assert "10 - 0" in delta.latex


@pytest.mark.parametrize("op", sorted(MUESTRAS))
def test_las_sustituciones_no_ensenan_codigo_ni_nombres_internos(op):
    res = calcular({"operacion": op, "entrada": copy.deepcopy(MUESTRAS[op])})
    for paso in res.desarrollo().steps:
        if paso.rule != "fisica.guia.sustitucion":
            continue
        assert paso.before == "" and paso.latex, paso.label
        assert "_" not in paso.label and "_" not in paso.after, paso.label


def test_la_pantalla_pliega_la_comprobacion(qtbot, monkeypatch):
    monkeypatch.setenv("ACORE_NO_WEBENGINE", "1")
    from academic_core.ui.physics_lab import VisorTrazaFisica

    op = "dinamica_inversa_analitica"
    traza = calcular({"operacion": op, "entrada": copy.deepcopy(MUESTRAS[op])}).desarrollo()
    visor = VisorTrazaFisica()
    qtbot.addWidget(visor)
    visor.actualizar_traza(traza)
    plegados = [p.label for p in visor.pasos]
    assert not any(e.startswith("Comprobación: ") for e in plegados) and "Cálculo de a" in plegados
    assert visor.lista.count() < len(traza.steps)
    visor.comprobacion.setChecked(True)
    assert visor.lista.count() == len(traza.steps)


@pytest.mark.parametrize(("clave", "unidad"), [
    ("calor_latente_J_kg", "J/kg"), ("m_caliente_kg_s", "kg/s"), ("viscosidad_dinamica_pa_s", "Pa·s"),
    ("conductividad_S_m", "S/m"), ("Nd_m3", "1/m^3"), ("volumen_V1_m3", "m^3"), ("mu1_H_m", "H/m"),
    ("altura_H_m", "m"), ("altura_1_m", "m"), ("B_T", "T"), ("temperatura_condensador_C", "°C"),
    ("T_H", ""), ("T_C", ""), ("C_A", ""), ("R_T", ""), ("delta_T", ""),
])
def test_unidad_escrita_en_el_nombre_de_la_clave(clave, unidad):
    assert simbolos_nombres.unidad_de_clave(clave)[1] == unidad


def test_texto_del_motor_no_convierte_nombres_en_potencias():
    assert simbolos_nombres.bonito("m1=2 kg, m2=3 kg; 9.8 m/s2") == "m₁=2 kg, m₂=3 kg; 9.8 m/s²"
    assert simbolos_nombres.bonito("T=inf, valida=False") == "T=∞, valida=no"
    assert simbolos_nombres.latex("d2r_dt2") == r"\ddot{r}"


def test_registros_largos_en_varias_lineas_y_sin_unidades_falsas():
    registro = {f"etapa_{i}": {"temperatura": 300.0 + i, "presion": 1e5} for i in range(4)}
    tex = guia._tabla([("estados", registro, "varias"), ("factor", 0.5, "-")])[0]
    assert r"\begin{array}" in tex
    assert "varias" not in tex
    assert r"\mathrm{-}" not in tex


@pytest.mark.parametrize("nombre, escrito", [
    ("R_GAS", "R"), ("K_COULOMB", "k_{e}"), ("C_LIGHT", "c"), ("EPSILON_0", r"\varepsilon_{0}"),
    ("MU_0", r"\mu_{0}"), ("hbar", r"\hbar"), ("TH", "T_{H}"), ("vx", "v_{x}"),
    ("Ez_aprox", r"E_{z,\mathrm{aprox}}"), ("dx", r"\mathrm{dx}"), ("M_0", "M_{0}"),
])
def test_constantes_y_nombres_pegados_se_escriben_como_en_fisica(nombre, escrito):
    assert simbolos_nombres.latex(nombre) == escrito


def test_el_nombre_completo_se_conserva_si_dos_chocan():
    largos = simbolos_nombres.sin_choques({"TH", "T_H"})
    assert largos == {"TH", "T_H"}
    assert simbolos_nombres.latex("TH", abreviar=False) != simbolos_nombres.latex("T_H", abreviar=False)


def test_el_paso_a_paso_no_ensena_nombres_de_constantes_del_codigo():
    texto = "".join(p.latex or "" for p in calcular({"operacion": "ciclo_carnot", "entrada": MUESTRAS["ciclo_carnot"]}).desarrollo().steps)
    assert r"\mathrm{GAS}" not in texto and r"\mathrm{TH}" not in texto
    assert "Q_{H} = n\\, R\\, T_{H}" in texto


@pytest.mark.parametrize("frase, escrita", [
    ("T_H=600 K, T_C=300 K", "TH=600 K, TC=300 K"), ("Q_H=3458 J", "QH=3458 J"),
    ("T_H_Kelvin = 600", "TH Kelvin = 600"), ("v_x = 2", "vₓ = 2"), ("suma_F = 3", "suma F = 3"),
])
def test_texto_del_motor_no_parte_un_subindice_sin_unicode(frase, escrita):
    assert simbolos_nombres.bonito(frase) == escrita
